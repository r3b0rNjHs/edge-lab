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
    TIERS: tuple = ()  # escalera (§209b): ((profundidad, parte del capital), ...); vacío = un solo tramo a −3 % con FRACTION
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
        self.hold = False  # el mando del dinero real (edge_lab/real_control.py): no compra nada nuevo; lo abierto se vende a su hora

    # --- regla pura ---
    def equity(self) -> float:
        return self.account.equity({self.inst(c): px for c, px in self.st["last"].items()})

    def inst(self, coin: str) -> str:
        return f"{self.VENUE}:{coin}"

    def tiers(self) -> tuple[tuple[float, float], ...]:
        """(profundidad, parte del capital) de cada tramo; la base es uno solo: −3 % con FRACTION."""
        return self.TIERS or ((K, self.FRACTION),)

    def process(self, coin: str, ts: int, low: float, close: float, now: float) -> str | None:
        """Una vela de 1 min ya cerrada (ts = apertura en s). Devuelve "buy", "sell" (o varias, separadas por comas) o None."""
        prev = self.st["prev"].get(coin)
        self.st["prev"][coin] = [ts, close]
        self.st["last"][coin] = close
        acts = []
        for k, frac in self.tiers():
            key = coin if (k, frac) == self.tiers()[0] else f"{coin}@{k:g}"  # el primer tramo usa la moneda (estado ya guardado)
            a = self._tier(coin, key, k, frac, prev, ts, low, close, now)
            if a:
                acts.append(a)
        return ",".join(acts) or None

    def _tier(self, coin, key, k, frac, prev, ts, low, close, now) -> str | None:
        op = self.st["open"].get(key)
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
                    note=f"mecha −{k:.0%} · {self.VENUE}")
                del self.st["open"][key]
                self._event(f"{coin}: venta a {px:.6g} tras 60 min (tramo −{k:.0%}, {net:+.2%})", now)
                return "sell"
            return None
        if not prev or ts - prev[0] != 60:
            return None  # hace falta el minuto anterior seguido, como en la prueba
        if self.hold:
            return None
        limit = prev[1] * (1 - k)
        if low >= limit:
            return None
        self.st["recent"] = [x for x in self.st["recent"] if x > ts - 3600]
        if self.BRAKE and len(self.st["recent"]) >= self.BRAKE:
            self.st["braked"] += 1
            self._event(f"{coin}: sin comprar (freno: ya hay {len(self.st['recent'])} compras en la última hora)", now)
            return None
        eq = self.equity()
        used = sum(o.get("w", self.FRACTION) for o in self.st["open"].values())
        w = min(frac, max(0.0, 1.0 - used))  # el nocional abierto entre todas no pasa de 1×
        cash = self.account.cash
        notional = min(w * eq, cash / (1 + self.MAKER))
        if notional <= 0:
            return None
        qty = notional / limit
        fee = self.account.apply_fill("buy", self.inst(coin), qty, limit, self.MAKER)
        self.ledger.record_fill(self.NAME, self.inst(coin), "buy", qty, limit, fee, "maker", now, note=f"mecha −{k:.0%}")
        self.st["open"][key] = {"ts": now, "exit_ts": ts + HOLD_MIN * 60, "px": limit, "qty": qty, "w": w, "coin": coin}
        self.st["fills"] += 1
        self.st["recent"].append(ts)
        self._event(f"{coin}: compra a {limit:.6g} con el {w:.0%} del capital (tramo −{k:.0%}; mínimo del minuto {low:.6g}, "
                    f"cierre anterior {prev[1]:.6g})", now)
        return "buy"

    def close_all(self, now: float, why: str) -> int:
        """Vende a mercado todo lo abierto (el mando: parar y cerrar, o encender el espejo desde cero)."""
        n = 0
        for key, op in list(self.st["open"].items()):
            coin = op.get("coin", key)
            close = self.st["last"].get(coin, op["px"])
            px = close * (1 - SLIP)
            fee = self.account.apply_fill("sell", self.inst(coin), op["qty"], px, self.TAKER)
            self.ledger.record_fill(self.NAME, self.inst(coin), "sell", op["qty"], px, fee, "taker", now, note=why)
            gross = px / op["px"] - 1
            self.ledger.record_round_trip(
                strategy=self.NAME, inst=coin, day=utc_day(op["ts"]), status="closed", entry_ts=op["ts"], exit_ts=now,
                entry_px=op["px"], exit_px=px, qty=op["qty"], gross_ret=gross, net_ret=gross - self.MAKER - self.TAKER,
                fees=(self.MAKER + self.TAKER) * op["qty"] * op["px"], ideal_ret=close / op["px"] - 1, note=f"mando: {why}")
            del self.st["open"][key]
            n += 1
        self._save()
        return n

    def prices(self) -> dict[str, float]:
        coins = {o.get("coin", key) for key, o in self.st["open"].items()}
        return {self.inst(c): self.st["last"][c] for c in coins if c in self.st["last"]}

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


class WickHunterXPerpEspejo(WickHunterXPerp):
    """El espejo en papel de cazar mechas con dinero real (petición del usuario 1-1-2027): mismo capital (50 $) y misma regla,
    para ver si papel y real hacen lo mismo y cuánto se separan (llenados, comisiones, deslizamiento)."""

    NAME = "cazar_mechas_xp_espejo"
    TITLE = "Cazar mechas en X-Perps (espejo en papel del dinero real)"

    def summary(self, now: float) -> dict:
        return {"abiertas": len(self.st["open"]), "compras": self.st["fills"]}  # como la de dinero real, para compararlas


class WickHunterXPerpBrake(WickHunterXPerp):
    """X-Perps con el 10 % por compra y el freno de 5 compras por hora (§208: riesgo a la mitad, ~40 % menos de ganancia)."""

    NAME = "cazar_mechas_xp_freno"
    TITLE = "Cazar mechas en X-Perps (con freno)"
    BRAKE = 5


class WickHunterXPerpLadder(WickHunterXPerp):
    """X-Perps con escalera: 5 % a −3 %, 10 % a −5 %, 20 % a −8 % (§209b: más aciertos y más ganancia en las mechas hondas;
    2025-26: +4/+28 %, caída −14 %, peor día −9 %). Cada tramo va por su lado y vende a los 60 min (petición del usuario 31-12)."""

    NAME = "cazar_mechas_xp_escalera"
    TITLE = "Cazar mechas en X-Perps (escalera)"
    TIERS = ((0.03, 0.05), (0.05, 0.10), (0.08, 0.20))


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


class WickHunterXPerpLever(WickHunterXPerp):
    """X-Perps con apalancamiento solo en calma (RESULTS §212; petición del usuario 31-12-2026).

    Cada compra lleva un margen aislado del 50 % del capital que se opera. Si hay calma, el nocional es 3 veces el margen; si no, 1 vez.
    Calma, con velas ya cerradas: BTC no bajó más de un 1 % en los 15 min anteriores y ninguna otra moneda tuvo una mecha en los
    30 min anteriores. Liquidación (solo con 3×): si un mínimo antes de la venta baja de compra × (1 − 1/3 + 0,5 %), se vende a
    compra × (1 − 1/3) y se pierde el margen entero, como en la prueba. Trinquete: cada vez que el capital que se opera se duplica,
    la mitad de lo ganado se aparta y ya no se arriesga. La suma de márgenes nunca pasa del capital que se opera.
    """

    NAME = "cazar_mechas_xp_apal"
    TITLE = "Cazar mechas en X-Perps (calma a 3×)"
    FRACTION, LEVER, MMR = 0.50, 3, 0.005
    CALM_BTC, CALM_SEC = -0.01, 1800

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.st.setdefault("btc", {})  # apertura del minuto (texto) -> cierre de BTC, últimos 20 min
        self.st.setdefault("wicks", [])  # [apertura del minuto, moneda] de cada mecha vista (para la calma)
        self.st.setdefault("safe", 0.0)
        self.st.setdefault("base", self.account.cash)
        self.st.setdefault("liqs", 0)

    def process(self, coin: str, ts: int, low: float, close: float, now: float) -> str | None:
        if coin == "BTC":
            self.st["btc"][str(ts)] = close
            self.st["btc"] = {t: c for t, c in self.st["btc"].items() if int(t) > ts - 1200}
        return super().process(coin, ts, low, close, now)

    def calm(self, coin: str, ts: int) -> bool:
        a, b = self.st["btc"].get(str(ts - 60)), self.st["btc"].get(str(ts - 960))
        if not a or not b or a / b - 1 <= self.CALM_BTC:
            return False  # sin datos de BTC se toma como «sin calma» (va a 1×)
        return not any(c != coin and ts - self.CALM_SEC <= t < ts for t, c in self.st["wicks"])

    def _tier(self, coin, key, k, frac, prev, ts, low, close, now) -> str | None:
        op = self.st["open"].get(key)
        if op and op.get("liq") and ts < op["exit_ts"] and low <= op["liq"]:
            px = op["px"] * (1 - 1 / op["L"])
            fee = self.account.apply_fill("sell", self.inst(coin), op["qty"], px, self.TAKER)
            self.ledger.record_fill(self.NAME, self.inst(coin), "sell", op["qty"], px, fee, "taker", now, note="liquidación")
            gross = px / op["px"] - 1
            self.ledger.record_round_trip(
                strategy=self.NAME, inst=coin, day=utc_day(op["ts"]), status="closed", entry_ts=op["ts"], exit_ts=now,
                entry_px=op["px"], exit_px=px, qty=op["qty"], gross_ret=gross, net_ret=gross - self.MAKER - self.TAKER,
                fees=(self.MAKER + self.TAKER) * op["qty"] * op["px"], ideal_ret=gross, note=f"liquidada a {op['L']}× · {self.VENUE}")
            del self.st["open"][key]
            self.st["liqs"] += 1
            self._event(f"{coin}: LIQUIDADA a {px:.6g} (mínimo {low:.6g}); se pierde el margen de {op['margin']:.2f}", now)
            return "sell"
        if op:
            return super()._tier(coin, key, k, frac, prev, ts, low, close, now)
        if not prev or ts - prev[0] != 60:
            return None
        limit = prev[1] * (1 - k)
        if low >= limit:
            return None
        calm = self.calm(coin, ts)
        self.st["wicks"] = [w for w in self.st["wicks"] if w[0] > ts - self.CALM_SEC] + [[ts, coin]]
        eq = self.equity() - self.st["safe"]
        if eq >= 2 * self.st["base"]:
            take = (eq - self.st["base"]) / 2
            self.st["safe"] += take; eq -= take; self.st["base"] = eq
            self._event(f"trinquete: se apartan {take:.2f} (apartado {self.st['safe']:.2f}; se opera con {eq:.2f})", now)
        used = sum(o.get("margin", 0.0) for o in self.st["open"].values())
        margin = min(frac * eq, eq - used)
        if margin <= 0:
            return None
        L = self.LEVER if calm else 1
        qty = margin * L / limit
        fee = self.account.apply_fill("buy", self.inst(coin), qty, limit, self.MAKER)
        self.ledger.record_fill(self.NAME, self.inst(coin), "buy", qty, limit, fee, "maker", now, note=f"mecha −{k:.0%} a {L}×")
        self.st["open"][key] = {"ts": now, "exit_ts": ts + HOLD_MIN * 60, "px": limit, "qty": qty, "w": margin * L / eq, "coin": coin,
                                "margin": margin, "L": L, "liq": limit * (1 - 1 / L + self.MMR) if L > 1 else None}
        self.st["fills"] += 1
        self._event(f"{coin}: compra a {limit:.6g} a {L}× ({'calma' if calm else 'sin calma'}; margen {margin:.2f}, "
                    f"nocional {margin * L:.2f}; mínimo del minuto {low:.6g})", now)
        return "buy"


class LighterCandles:
    """Velas de Lighter (idea lighter-coste-cero, §213): comisión 0 y las 20 monedas. El REST de Lighter admite 60 peticiones por
    minuto y por IP, así que se piden las velas cada 3 minutos (las 6 últimas cerradas) y se comparten entre las estrategias del
    proceso. La regla no cambia: solo usa velas cerradas, en orden; el retraso solo mueve la hora a la que se apunta cada compra."""

    VENUE = "lt"
    MAKER, TAKER = 0.0, 0.0
    EVERY_MIN = 3
    _cache: dict = {}  # (moneda, minuto) -> velas

    def __init__(self, *a, **kw):
        kw.setdefault("coins", list(COINS))
        super().__init__(*a, **kw)
        from ..lighter import LighterRest
        self.lt = LighterRest(self.http)

    async def candles(self, coin: str, now: float) -> list[tuple[int, float, float]]:
        key = (coin, int(now // 60))
        if key not in LighterCandles._cache:
            LighterCandles._cache = {k: v for k, v in LighterCandles._cache.items() if k[1] >= key[1] - 1}
            LighterCandles._cache[key] = await self.lt.candles_1m(coin, now, n=6)
        return LighterCandles._cache[key]

    async def step(self, now: float) -> None:
        if int(now // 60) % self.EVERY_MIN == 0:
            await super().step(now)


class WickHunterLighter(LighterCandles, WickHunter):
    """La regla de §206 en Lighter: 20 monedas, compra «solo maker» a −3 %, venta a los 60 min, comisión 0."""

    NAME = "cazar_mechas_lt"
    TITLE = "Cazar mechas en Lighter"


class WickHunterLighterLever(LighterCandles, WickHunterXPerpLever):
    """La versión de calma a 3× (§212) en Lighter. Margen de mantenimiento del 6 % (el más alto de sus monedas, para no ser
    optimistas con la liquidación)."""

    NAME = "cazar_mechas_lt_apal"
    TITLE = "Cazar mechas en Lighter (calma a 3×)"
    MMR = 0.06
