"""Comprar las que caen de más cuando BTC se desploma, en papel (idea `btc-caida-minutos`, RESULTS §236; usuario 02-01-2027:
«Ponerla en papel», porque empató y los empates van a papel).

Regla (la de §236, sin tocar): cuando el cierre de BTC-USDT-SWAP queda un 1,5 % o más por debajo del de 15 minutos antes (primer
minuto; después 6 h sin sucesos), se mira cada una de las 19 monedas de cazar mechas (OKX global). Su exceso = su caída en esos 15 min
menos beta × la de BTC, con la beta de las 720 horas anteriores (velas de 1 h cerradas, ≥ 600 horas). Se compran a mercado las que
caen al menos un 1 % más de lo que les toca, a partes iguales (como mucho un tercio del capital cada una; entre todas, 1×), y se
venden a mercado a los 60 min (`btc_caida_60`) o a las 4 h (`btc_caida_240`). Solo velas cerradas.
"""
from __future__ import annotations

import asyncio
import logging
import math
import time

import httpx

from ..ledger import Ledger
from .common import utc_day
from .wick_hunter import COINS, OKX, SLIP

log = logging.getLogger(__name__)

DROP, WIN, COOL = -0.015, 15, 6 * 3600
EXCESS = -0.01
BETA_H, BETA_MIN, BETA_EVERY = 720, 600, 3600
MAX_W = 1 / 3
ALTS = [c for c in COINS if c != "BTC"]


def beta_from(btc: dict[int, float], alt: dict[int, float]) -> float | None:
    """Beta de los retornos logarítmicos de 1 h (claves = apertura en s) con ≥ BETA_MIN horas comunes."""
    keys = sorted(k for k in alt if k in btc and (k - 3600) in alt and (k - 3600) in btc)[-BETA_H:]
    if len(keys) < BETA_MIN:
        return None
    x = [math.log(btc[k] / btc[k - 3600]) for k in keys]
    y = [math.log(alt[k] / alt[k - 3600]) for k in keys]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    v = sum((a - mx) ** 2 for a in x)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / v if v > 0 else None


class BtcDropHunter:
    """Una cuenta de papel. `process_minute` es la regla pura (testeable); `run` trae las velas de OKX."""

    NAME = "btc_caida_60"
    TITLE = "Caída de BTC: comprar las que caen de más (60 min)"
    VENUE = "okx"
    HOLD_MIN = 60
    TAKER = 0.0005

    def __init__(self, ledger: Ledger, http: httpx.AsyncClient | None, capital: float, coins: list[str] | None = None,
                 notify=None):
        self.ledger = ledger
        self.http = http
        self.coins = coins or list(ALTS)
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(self.NAME, capital)
        self.st: dict = ledger.kv_get(f"{self.NAME}.state", {}) or {}
        self.st.setdefault("closes", {})    # moneda -> {apertura del minuto (s): cierre}, últimos ~20 minutos
        self.st.setdefault("beta", {})      # moneda -> beta
        self.st.setdefault("beta_ts", 0)
        self.st.setdefault("last_event", 0)
        self.st.setdefault("events", [])    # [{ts, btc, comprados}]
        self.st.setdefault("open", {})      # moneda -> {ts, exit_ts, px, qty, w}
        self.st.setdefault("last", {})      # moneda -> último cierre
        self.hold = False

    def inst(self, coin: str) -> str:
        return f"{self.VENUE}:{coin}"

    def equity(self) -> float:
        return self.account.equity({self.inst(c): px for c, px in self.st["last"].items()})

    def prices(self) -> dict[str, float]:
        return {self.inst(c): self.st["last"][c] for c in self.st["open"] if c in self.st["last"]}

    # --- regla pura ---
    def add_close(self, coin: str, ts: int, close: float) -> None:
        c = self.st["closes"].setdefault(coin, {})
        c[str(ts)] = close
        for k in sorted(c, key=int)[:-(WIN + 5)]:
            del c[k]
        self.st["last"][coin] = close

    def _r15(self, coin: str, ts: int) -> float | None:
        c = self.st["closes"].get(coin) or {}
        a, b = c.get(str(ts)), c.get(str(ts - WIN * 60))
        return a / b - 1 if a and b else None

    def process_minute(self, ts: int, now: float) -> list[str]:
        """Tras meter los cierres del minuto ts (apertura en s) de BTC y las monedas: vende lo que toca y mira si hay suceso."""
        acts = []
        for coin, op in list(self.st["open"].items()):
            if ts >= op["exit_ts"] and coin in self.st["last"]:
                self._sell(coin, self.st["last"][coin], now, f"{self.HOLD_MIN} min")
                acts.append(f"sell:{coin}")
        rb = self._r15("BTC", ts)
        if rb is None or rb > DROP or ts - self.st["last_event"] < COOL:
            return acts
        self.st["last_event"] = ts
        picks = []
        for coin in self.coins:
            b, r = self.st["beta"].get(coin), self._r15(coin, ts)
            if b is None or r is None or coin in self.st["open"]:
                continue
            if r - b * rb <= EXCESS:
                picks.append((r - b * rb, coin))
        self.st["events"] = (self.st["events"] + [{"ts": ts, "btc": rb, "comprados": [c for _, c in picks]}])[-50:]
        if self.hold or not picks:
            self._event(f"BTC cae un {rb:.2%} en 15 min: {'ninguna moneda cae de más' if not picks else 'en pausa'}", now)
            return acts
        eq = self.equity()
        w = min(MAX_W, 1.0 / len(picks))
        for e, coin in sorted(picks):
            notional = min(w * eq, self.account.cash / (1 + self.TAKER))
            if notional <= 0:
                break
            px = self.st["last"][coin] * (1 + SLIP)
            qty = notional / px
            fee = self.account.apply_fill("buy", self.inst(coin), qty, px, self.TAKER)
            self.ledger.record_fill(self.NAME, self.inst(coin), "buy", qty, px, fee, "taker", now,
                                    note=f"BTC {rb:.2%} en 15 min; exceso {e:.2%}")
            self.st["open"][coin] = {"ts": now, "exit_ts": ts + self.HOLD_MIN * 60, "px": px, "qty": qty, "w": w}
            acts.append(f"buy:{coin}")
        self._event(f"BTC cae un {rb:.2%} en 15 min: compra {', '.join(c for _, c in sorted(picks))} "
                    f"({w:.0%} del capital cada una), venta a los {self.HOLD_MIN} min", now)
        return acts

    def _sell(self, coin: str, close: float, now: float, why: str) -> None:
        op = self.st["open"].pop(coin)
        px = close * (1 - SLIP)
        fee = self.account.apply_fill("sell", self.inst(coin), op["qty"], px, self.TAKER)
        self.ledger.record_fill(self.NAME, self.inst(coin), "sell", op["qty"], px, fee, "taker", now, note=why)
        gross = px / op["px"] - 1
        self.ledger.record_round_trip(
            strategy=self.NAME, inst=coin, day=utc_day(op["ts"]), status="closed", entry_ts=op["ts"], exit_ts=now,
            entry_px=op["px"], exit_px=px, qty=op["qty"], gross_ret=gross, net_ret=gross - 2 * self.TAKER,
            fees=2 * self.TAKER * op["qty"] * op["px"], ideal_ret=close / op["px"] - 1, note=f"caída de BTC · {why}")
        self._event(f"{coin}: venta tras {why} ({gross - 2 * self.TAKER:+.2%})", now)

    def close_all(self, now: float, why: str) -> int:
        n = 0
        for coin in list(self.st["open"]):
            self._sell(coin, self.st["last"].get(coin, self.st["open"][coin]["px"]), now, why)
            n += 1
        self._save()
        return n

    def summary(self, now: float) -> dict:
        return {"abiertas": len(self.st["open"]), "sucesos": len(self.st["events"]),
                "ultimo": self.st["events"][-1] if self.st["events"] else None}

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", self.NAME, msg)
        self.ledger.event("info", self.NAME, msg, ts)
        self.notify(f"📉 {self.TITLE}: {msg}")

    def _save(self) -> None:
        self.ledger.kv_set(f"{self.NAME}.state", self.st)
        self.ledger.save_account(self.account)

    # --- datos (OKX global, público) ---
    async def _candles(self, coin: str, bar: str, limit: int, after: int | None = None) -> list[tuple[int, float]]:
        p = {"instId": f"{coin}-USDT-SWAP", "bar": bar, "limit": str(limit)}
        if after:
            p["after"] = str(after * 1000)
        r = await self.http.get(f"{OKX}/market/{'history-candles' if after else 'candles'}", params=p, timeout=15)
        r.raise_for_status()
        return sorted((int(c[0]) // 1000, float(c[4])) for c in r.json()["data"] if c[8] == "1")

    async def _hours(self, coin: str) -> dict[int, float]:
        out: dict[int, float] = {}
        after = None
        for _ in range(8):  # 100 velas por página en el historial
            rows = await self._candles(coin, "1H", 100, after)
            if not rows:
                break
            out.update(rows)
            after = rows[0][0]
            if len(out) > BETA_H + 1:
                break
            await asyncio.sleep(0.2)
        return out

    async def refresh_betas(self, now: float) -> None:
        btc = await self._hours("BTC")
        for coin in self.coins:
            try:
                b = beta_from(btc, await self._hours(coin))
            except Exception as e:  # noqa: BLE001
                log.warning("[%s] beta de %s: %s", self.NAME, coin, e)
                continue
            if b is not None:
                self.st["beta"][coin] = b
        self.st["beta_ts"] = now

    async def step(self, now: float) -> None:
        newest = 0
        for coin in ["BTC", *self.coins]:
            try:
                for ts, close in await self._candles(coin, "1m", 20):
                    self.add_close(coin, ts, close)
                    newest = max(newest, ts) if coin == "BTC" else newest
            except Exception as e:  # noqa: BLE001
                log.warning("[%s] velas de %s: %s", self.NAME, coin, e)
        if newest:
            self.process_minute(newest, now)
        self._save()

    async def beta_loop(self) -> None:
        """Las betas, cada hora y aparte: tardan ~1 min y no deben retrasar la mirada de cada minuto."""
        while True:
            if time.time() - self.st["beta_ts"] >= BETA_EVERY:
                try:
                    await self.refresh_betas(time.time())
                except Exception:  # noqa: BLE001
                    log.exception("[%s] betas", self.NAME)
            await asyncio.sleep(60)

    async def run(self) -> None:
        asyncio.get_running_loop().create_task(self.beta_loop())
        while True:
            now = time.time()
            await asyncio.sleep(60 - now % 60 + 4)  # 4 s después de cerrar cada minuto
            try:
                await self.step(time.time())
            except Exception:  # noqa: BLE001
                log.exception("[%s] error", self.NAME)


class BtcDropHunter240(BtcDropHunter):
    """La misma compra, vendida a las 4 h (en §236, a 240 min salía más fuerte: +0,77 % neto)."""

    NAME = "btc_caida_240"
    TITLE = "Caída de BTC: comprar las que caen de más (4 h)"
    HOLD_MIN = 240
