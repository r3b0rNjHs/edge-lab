"""Cazar mechas en papel (idea cazar-mechas, RESULTS §205-206; decisión del usuario 31-12-2026).

Regla (la de §206, sin tocar): en cada moneda grande hay una compra «solo maker» a −3 % del cierre del minuto anterior, renovada cada
minuto. Se llena si el mínimo del minuto queda POR DEBAJO del límite (no basta con tocarlo) y se compra al precio límite. Se vende a
mercado al cierre del minuto 60 después. Cada llenado usa el 10 % del capital, y el nocional abierto entre todas no pasa de 1×.

Tres sitios en papel con las mismas reglas: OKX (20 perpetuos USDT), X-Perps de OKX Europe (11, la vía legal) y Hyperliquid (20).
Lee las velas de 1 minuto ya cerradas por REST cada minuto: la decisión solo usa velas cerradas.
"""
from __future__ import annotations

import asyncio
import logging
import time

import httpx

from ..ledger import Ledger
from .common import utc_day

log = logging.getLogger(__name__)

K, HOLD_MIN, FRACTION = 0.03, 60, 0.10
SLIP = 0.0002  # deslizamiento supuesto en la venta a mercado (el de §205)
COINS = "BTC ETH SOL XRP DOGE BNB ADA SUI LINK AVAX LTC WIF PEPE TRX DOT NEAR AAVE ARB OP APT".split()
XP_COINS = "BTC ETH SOL XRP DOGE SUI LINK AVAX DOT NEAR ARB".split()
OKX = "https://www.okx.com/api/v5"
EEA = "https://eea.okx.com/api/v5"
HL = "https://api.hyperliquid.xyz/info"


class WickHunter:
    """Una cuenta de papel por sitio. `process` es la regla pura (testeable); `run` trae las velas."""

    NAME = "cazar_mechas"
    TITLE = "Cazar mechas"
    VENUE = "okx"
    MAKER, TAKER = 0.0002, 0.0005
    FRACTION = FRACTION  # parte del capital por compra
    BRAKE = 0  # freno de mercado (§208): no abrir si ya hay BRAKE compras en los últimos 60 min (0 = sin freno)

    def __init__(self, ledger: Ledger, http: httpx.AsyncClient | None, capital: float, coins: list[str] | None = None,
                 notify=None):
        self.ledger = ledger
        self.http = http
        self.coins = coins or list(COINS)
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(self.NAME, capital)
        self.st: dict = ledger.kv_get(f"{self.NAME}.state", {}) or {}
        self.st.setdefault("prev", {})  # moneda -> [ts del minuto, cierre]
        self.st.setdefault("open", {})  # moneda -> {"ts", "exit_ts", "px", "qty"}
        self.st.setdefault("last", {})  # moneda -> último cierre visto (para valorar)
        self.st.setdefault("fills", 0)
        self.st.setdefault("recent", [])  # horas de las últimas compras (para el freno)
        self.st.setdefault("braked", 0)
        self.inst_ids: dict[str, str] = {}

    # --- regla pura ---
    def equity(self) -> float:
        return self.account.equity({self.inst(c): px for c, px in self.st["last"].items()})

    def inst(self, coin: str) -> str:
        return f"{self.VENUE}:{coin}"

    def process(self, coin: str, ts: int, low: float, close: float, now: float) -> str | None:
        """Una vela de 1 min ya cerrada (ts = apertura en s). Devuelve "buy", "sell" o None."""
        prev = self.st["prev"].get(coin)
        self.st["prev"][coin] = [ts, close]
        self.st["last"][coin] = close
        op = self.st["open"].get(coin)
        if op:
            if ts >= op["exit_ts"]:
                px = close * (1 - SLIP)
                fee = self.account.apply_fill("sell", self.inst(coin), op["qty"], px, self.TAKER)
                self.ledger.record_fill(self.NAME, self.inst(coin), "sell", op["qty"], px, fee, "taker", now, note="60 min")
                gross = px / op["px"] - 1
                net = gross - self.MAKER - self.TAKER
                self.ledger.record_round_trip(
                    strategy=self.NAME, inst=coin, day=utc_day(op["ts"]), status="closed", entry_ts=op["ts"], exit_ts=now,
                    entry_px=op["px"], exit_px=px, qty=op["qty"], gross_ret=gross, net_ret=net,
                    fees=(self.MAKER + self.TAKER) * op["qty"] * op["px"], ideal_ret=close / op["px"] - 1,
                    note=f"mecha −{K:.0%} · {self.VENUE}")
                del self.st["open"][coin]
                self._event(f"{coin}: venta a {px:.6g} tras 60 min ({net:+.2%})", now)
                return "sell"
            return None
        if not prev or ts - prev[0] != 60:
            return None  # hace falta el minuto anterior seguido, como en la prueba
        limit = prev[1] * (1 - K)
        if low >= limit:
            return None
        self.st["recent"] = [x for x in self.st["recent"] if x > ts - 3600]
        if self.BRAKE and len(self.st["recent"]) >= self.BRAKE:
            self.st["braked"] += 1
            self._event(f"{coin}: sin comprar (freno: ya hay {len(self.st['recent'])} compras en la última hora)", now)
            return None
        eq = self.equity()
        w = min(self.FRACTION, max(0.0, 1.0 - self.FRACTION * len(self.st["open"])))
        cash = self.account.cash
        notional = min(w * eq, cash / (1 + self.MAKER))
        if notional <= 0:
            return None
        qty = notional / limit
        fee = self.account.apply_fill("buy", self.inst(coin), qty, limit, self.MAKER)
        self.ledger.record_fill(self.NAME, self.inst(coin), "buy", qty, limit, fee, "maker", now, note=f"mecha −{K:.0%}")
        self.st["open"][coin] = {"ts": now, "exit_ts": ts + HOLD_MIN * 60, "px": limit, "qty": qty}
        self.st["fills"] += 1
        self.st["recent"].append(ts)
        self._event(f"{coin}: compra a {limit:.6g} (mínimo del minuto {low:.6g}, −{K:.0%} del cierre anterior {prev[1]:.6g})", now)
        return "buy"

    def prices(self) -> dict[str, float]:
        return {self.inst(c): self.st["last"][c] for c in self.st["open"] if c in self.st["last"]}

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", self.NAME, msg)
        self.ledger.event("info", self.NAME, msg, ts)
        self.notify(f"🕯️ {self.TITLE}: {msg}")

    def _save(self) -> None:
        self.ledger.kv_set(f"{self.NAME}.state", self.st)
        self.ledger.save_account(self.account)

    # --- datos ---
    async def candles(self, coin: str, now: float) -> list[tuple[int, float, float]]:
        """Velas de 1 min CERRADAS más recientes: (apertura en s, mínimo, cierre), de la más antigua a la más nueva."""
        r = await self.http.get(f"{OKX}/market/candles", params={"instId": f"{coin}-USDT-SWAP", "bar": "1m", "limit": "5"}, timeout=15)
        r.raise_for_status()
        return sorted((int(c[0]) // 1000, float(c[3]), float(c[4])) for c in r.json()["data"] if c[8] == "1")

    async def step(self, now: float) -> None:
        for coin in self.coins:
            try:
                rows = await self.candles(coin, now)
            except Exception as e:  # noqa: BLE001
                log.warning("[%s] velas de %s: %s", self.NAME, coin, e)
                continue
            seen = (self.st["prev"].get(coin) or [0])[0]
            for ts, low, close in rows:
                if ts > seen:
                    self.process(coin, ts, low, close, now)
        self._save()

    async def run(self) -> None:
        while True:
            now = time.time()
            await asyncio.sleep(60 - now % 60 + 3)  # 3 s después de cerrar cada minuto
            try:
                await self.step(time.time())
            except Exception:  # noqa: BLE001
                log.exception("[%s] error", self.NAME)


class WickHunterXPerp(WickHunter):
    """La misma regla en las X-Perps de OKX Europe (la vía regulada desde España): 11 de las 20 monedas."""

    NAME = "cazar_mechas_xp"
    TITLE = "Cazar mechas en X-Perps"
    VENUE = "xp"

    def __init__(self, *a, **kw):
        kw.setdefault("coins", list(XP_COINS))
        super().__init__(*a, **kw)

    async def candles(self, coin: str, now: float) -> list[tuple[int, float, float]]:
        if coin not in self.inst_ids:
            r = await self.http.get(f"{EEA}/public/instruments", params={"instType": "FUTURES"}, timeout=15)
            r.raise_for_status()
            for i in r.json()["data"]:
                fam = i.get("instFamily", "")
                if fam.endswith("-USD_UM_XPERP") and i.get("state") == "live":
                    c = fam.split("-")[0]
                    if c not in self.inst_ids or i["instId"] < self.inst_ids[c]:
                        self.inst_ids[c] = i["instId"]
        r = await self.http.get(f"{EEA}/market/candles", params={"instId": self.inst_ids[coin], "bar": "1m", "limit": "5"}, timeout=15)
        r.raise_for_status()
        return sorted((int(c[0]) // 1000, float(c[3]), float(c[4])) for c in r.json()["data"] if c[8] == "1")


class WickHunterXPerpHalf(WickHunterXPerp):
    """X-Perps con el 5 % por compra (§206: +24 %/año, caída −11 %), para elegir el tamaño del dinero real (petición del usuario 31-12)."""

    NAME = "cazar_mechas_xp_5"
    TITLE = "Cazar mechas en X-Perps (5 % por compra)"
    FRACTION = 0.05


class WickHunterXPerpBrake(WickHunterXPerp):
    """X-Perps con el 10 % por compra y el freno de 5 compras por hora (§208: riesgo a la mitad, ~40 % menos de ganancia)."""

    NAME = "cazar_mechas_xp_freno"
    TITLE = "Cazar mechas en X-Perps (con freno)"
    BRAKE = 5


class WickHunterHL(WickHunter):
    """La misma regla en Hyperliquid (comisiones del nivel base: 0,015 % maker, 0,045 % taker)."""

    NAME = "cazar_mechas_hl"
    TITLE = "Cazar mechas en Hyperliquid"
    VENUE = "hl"
    MAKER, TAKER = 0.00015, 0.00045

    async def candles(self, coin: str, now: float) -> list[tuple[int, float, float]]:
        name = "kPEPE" if coin == "PEPE" else coin
        body = {"type": "candleSnapshot", "req": {"coin": name, "interval": "1m", "startTime": int((now - 360) * 1000),
                                                    "endTime": int(now * 1000)}}
        r = await self.http.post(HL, json=body, timeout=15)
        r.raise_for_status()
        return sorted((int(c["t"]) // 1000, float(c["l"]), float(c["c"])) for c in r.json() if c["T"] < now * 1000)
