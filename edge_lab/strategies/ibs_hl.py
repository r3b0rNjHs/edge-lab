"""IBS del Nasdaq-100 ejecutado en el perpetuo xyz:XYZ100 de Hyperliquid (operable con 100 €).

Base: RESULTS §21 (IBS en QQQ, aprobado en el escáner) y §22 (el perpetuo replica el índice de cierre a cierre
con correlación 0,999; con las comisiones del "modo crecimiento" conserva +15 % anual de los +17 %).

Es la versión que se operaría con dinero real, así que se simula como se haría en vivo:
- A las 15:58:30 de Nueva York se calcula el IBS de la sesión con las velas de 1 minuto de QQQ (máximo, mínimo y
  último precio): el cierre oficial aún no existe.
- Se ejecuta en el perpetuo contra el mejor precio real del libro en ese momento (se compra al precio de venta y
  se vende al de compra), con la comisión vigente: 0,009 % si el modo crecimiento sigue activo según la API, 0,09 %
  si no (se avisa si cambia).
- Al cerrar cada operación se cobra el funding real pagado durante la posición (historial de Hyperliquid).
- Se comprueba, con el cierre oficial, si la señal de las 15:58 coincidió con la del cierre (la de la §21).
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, time as dtime
from typing import Callable
from zoneinfo import ZoneInfo

from ..ledger import Ledger
from ..metrics import trade_stats

log = logging.getLogger(__name__)

NAME = "ibs_hl"
COIN = "xyz:XYZ100"
INST = "HL:" + COIN
SIGNAL_SYM = "QQQ"
NY = ZoneInfo("America/New_York")
THR = 0.3
DECIDE_AT = dtime(15, 58, 30)
FEE_GROWTH, FEE_NORMAL = 0.00009, 0.0009
MIN_TRADES = 30
MAX_DD = -0.25
MIN_AGREEMENT = 0.9
MAX_ORACLE_DEV = 0.01  # igual que el freno de precio del módulo de dinero real
INFO = "https://api.hyperliquid.xyz/info"


def next_decision(now: float) -> float:
    """Próximo día laborable a las 15:58:30 de Nueva York posterior a `now`."""
    d = datetime.fromtimestamp(now, NY).date()
    for k in range(8):
        day = d + timedelta(days=k)
        if day.weekday() < 5:
            t = datetime.combine(day, DECIDE_AT, NY).timestamp()
            if t > now:
                return t
    raise RuntimeError("sin día laborable")


def session_ibs(bars: list, now: float) -> tuple[str, float] | None:
    """IBS de la sesión en curso con velas de 1 minuto; None si no hay sesión hoy o los datos no son recientes."""
    day = datetime.fromtimestamp(now, NY).date()
    start = datetime.combine(day, dtime(9, 30), NY).timestamp()
    s = [b for b in bars if start <= b[0] <= now]
    if not s or now - s[-1][0] > 5 * 60:
        return None
    h = max(b[2] for b in s)
    l = min(b[3] for b in s)
    if h <= l:
        return None
    return day.isoformat(), (s[-1][4] - l) / (h - l)


class IbsHlStrategy:
    NAME = NAME
    COIN = COIN
    INST = INST
    SIGNAL_SYM = SIGNAL_SYM
    LABEL = "Nasdaq-100 (perpetuo)"
    TITLE = "📊 IBS Nasdaq-100 en Hyperliquid"
    THR = THR
    SIG = "IBS"
    MIN_TRADES = MIN_TRADES
    MAX_DD = MAX_DD
    DD_HIST = "−16 %"
    TRADES_HINT = "~4 meses"
    OFFICIAL_RNG = "3mo"  # velas diarias para la señal oficial
    # filtro de seguro por resultados (§189, decisión del usuario 30-12): no compra si la empresa presenta resultados hoy o la
    # siguiente sesión (las posiciones duran 1-2 días; los resultados salen casi siempre al cierre). Solo en acciones sueltas.
    EARNINGS_GUARD = False
    # filtro de nervios (§200, decisión del usuario 31-12): solo compra si la volatilidad de 20 días supera su mediana del año
    # anterior. Lo llevan solo las gemelas «_vol» (VOL_TWINS), en papel junto a las originales.
    VOL_FILTER = False

    async def calm_today(self, now: float) -> str | None:
        """Texto con la volatilidad si hoy el mercado está en calma (no compra); None si está nervioso, sin filtro o si falla."""
        if not self.VOL_FILTER:
            return None
        try:
            minute = await self.yahoo.bars(self.SIGNAL_SYM, interval="1m", rng="1d")
            daily = await self.yahoo.bars(self.SIGNAL_SYM, interval="1d", rng="2y")
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] velas para el filtro de nervios: %s", self.NAME, e)
            return None
        day = datetime.fromtimestamp(now, NY).date()
        closes = [b[4] for b in daily if datetime.fromtimestamp(b[0], NY).date() < day]
        v = vol_nervous(closes, minute[-1][4]) if minute else None
        if v is None or v[0]:
            return None
        return f"volatilidad de 20 días {v[1]:.2%} ≤ mediana del año {v[2]:.2%}"

    async def earnings_soon(self, now: float) -> str | None:
        """Fecha de resultados (AAAA-MM-DD) si cae hoy o en el siguiente día laborable de Nueva York; None si no o si falla."""
        if not self.EARNINGS_GUARD:
            return None
        try:
            dates = await self.yahoo.earnings_dates(self.SIGNAL_SYM)
        except Exception as e:  # noqa: BLE001
            self.st["earnings_err"] = self.st.get("earnings_err", 0) + 1
            log.warning("[%s] fecha de resultados no leída: %s", self.NAME, e)
            return None
        today = datetime.fromtimestamp(now, NY).date()
        nxt = today + timedelta(days=1)
        while nxt.weekday() >= 5:
            nxt += timedelta(days=1)
        for ts in dates:
            d = datetime.fromtimestamp(ts, NY).date()
            if today <= d <= nxt:
                return d.isoformat()
        return None

    # --- señal (se redefine en las variantes) ---
    def wants(self, x: float) -> bool:
        """¿La señal x pide estar comprado?"""
        return x < self.THR

    async def live_signal(self, now: float) -> tuple[str, float] | None:
        return session_ibs(await self.yahoo.bars(self.SIGNAL_SYM, interval="1m", rng="1d"), now)

    def official_signals(self, bars: list) -> dict[str, float]:
        """Señal oficial por día con las velas diarias (cierre real)."""
        out = {}
        for ts, _o, h, l, c in bars:
            if h > l:
                out[datetime.fromtimestamp(ts, NY).date().isoformat()] = (c - l) / (h - l)
        return out

    def __init__(self, ledger: Ledger, market, yahoo, http, capital: float,
                 notify: Callable[[str], None] | None = None, executor=None):
        self.ledger = ledger
        self.executor = executor  # módulo de dinero real (ensayo o real); None = solo papel
        self.market = market
        self.yahoo = yahoo
        self.http = http
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(self.NAME, capital)
        self.st: dict = ledger.kv_get(f"{self.NAME}.state", {}) or {}
        self.st.setdefault("open", None)  # {"day", "px", "qty", "ts", "fee"}
        self.st.setdefault("signals", {})  # día -> IBS a las 15:58
        self.st.setdefault("checked", {})  # día -> IBS oficial al cierre
        self.st.setdefault("growth", None)
        self.st.setdefault("last", None)
        self.st.setdefault("funding_paid", 0.0)

    def _save(self) -> None:
        self.ledger.kv_set(f"{self.NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", self.NAME, msg)
        self.ledger.event("info", self.NAME, msg, ts)
        self.notify(f"📊 {msg}")

    def prices(self) -> dict[str, float]:
        q = self.market.quote(self.INST)
        return {self.INST: q.mid} if q and self.INST in self.account.positions else {}

    # --- datos ---
    async def _post(self, body: dict):
        r = await self.http.post(INFO, json=body, timeout=20)
        r.raise_for_status()
        return r.json()

    async def growth_mode(self) -> bool | None:
        try:
            meta = await self._post({"type": "meta", "dex": "xyz"})
            for a in meta["universe"]:
                if a["name"] == self.COIN:
                    return a.get("growthMode") == "enabled"
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] modo crecimiento: %s", self.NAME, e)
        return None

    async def book(self, now: float) -> tuple[float, float] | None:
        q = self.market.quote(self.INST, max_age=30, now=now)
        if q:
            return q.bid, q.ask
        try:
            d = await self._post({"type": "l2Book", "coin": self.COIN})
            return float(d["levels"][0][0]["px"]), float(d["levels"][1][0]["px"])
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] libro: %s", self.NAME, e)
            return None

    async def oracle(self) -> float | None:
        try:
            meta, ctxs = await self._post({"type": "metaAndAssetCtxs", "dex": "xyz"})
            for a, c in zip(meta["universe"], ctxs):
                if a["name"] == self.COIN:
                    return float(c["oraclePx"])
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] oráculo: %s", self.NAME, e)
        return None

    async def funding_rate_sum(self, since: float) -> float:
        rows = await self._post({"type": "fundingHistory", "coin": self.COIN, "startTime": int(since * 1000)})
        return sum(float(r["fundingRate"]) for r in rows)

    # --- bucle ---
    async def run(self) -> None:
        while True:
            t = next_decision(time.time())
            await asyncio.sleep(max(0.0, t - time.time()))
            try:
                await self.decide(time.time())
            except Exception:  # noqa: BLE001
                log.exception("[%s] error en la decisión", self.NAME)

    async def current_fee(self, now: float) -> float:
        """Comisión taker vigente: la del modo crecimiento de Hyperliquid si sigue activo (se avisa si cambia)."""
        g = await self.growth_mode()
        if g is not None and g != self.st["growth"]:
            if self.st["growth"] is not None:
                self._event(f"modo crecimiento de {self.COIN}: {'activado' if g else 'DESACTIVADO (comisión ×10)'}", now)
            self.st["growth"] = g
        return FEE_GROWTH if self.st["growth"] is not False else FEE_NORMAL

    def size(self, ask: float, fee: float) -> float:
        """Cantidad a comprar con todo el efectivo."""
        return self.account.cash / ask / (1 + fee)

    async def decide(self, now: float) -> None:
        await self.check_official()
        fee = await self.current_fee(now)
        sig = await self.live_signal(now)
        if sig is None:
            log.info("[%s] sin sesión de Nueva York hoy (festivo o datos sin actualizar)", self.NAME)
            return
        bk = await self.book(now)
        if bk is None:
            return
        orc = await self.oracle()
        if orc and abs((bk[0] + bk[1]) / 2 / orc - 1) > MAX_ORACLE_DEV:
            # mismo freno que el dinero real: con el perpetuo descolgado de su referencia no se opera
            self.st["skipped"] = self.st.get("skipped", 0) + 1
            self._event(f"{self.LABEL}: sin operar hoy: el perpetuo ({(bk[0] + bk[1]) / 2:,.2f}) está a "
                        f"{(bk[0] + bk[1]) / 2 / orc - 1:+.1%} de su referencia ({orc:,.2f})", now)
            self._save()
            return
        funding = None
        if self.st["open"] and not self.wants(sig[1]):
            funding = await self.funding_rate_sum(self.st["open"]["ts"])
        earn = await self.earnings_soon(now) if self.st["open"] is None and self.wants(sig[1]) else None
        calm = await self.calm_today(now) if self.st["open"] is None and self.wants(sig[1]) and not earn else None
        act = self.apply(sig[0], sig[1], bk[0], bk[1], fee, now, funding, earnings=earn, calm=calm)
        if act and self.executor is not None:
            await self.executor.order(self.NAME, self.COIN, act == "buy", bk[0], bk[1],
                                      paper_px=bk[1] if act == "buy" else bk[0], close=act == "sell")

    def apply(self, day: str, x: float, bid: float, ask: float, fee: float, now: float,
              funding_rate: float | None = None, earnings: str | None = None, calm: str | None = None) -> str | None:
        """Decisión de papel. Devuelve "buy", "sell" o None. Con `earnings` (fecha de resultados cercana) o `calm` (mercado en
        calma, filtro de nervios) no compra."""
        act = None
        self.st["signals"][day] = x
        self.st["last"] = {"day": day, "ibs": x, "bid": bid, "ask": ask, "fee": fee}
        op = self.st["open"]
        if op is None and self.wants(x) and earnings:
            self.st.setdefault("earnings_skips", []).append([day, earnings, x])
            self._event(f"{self.LABEL}: sin comprar hoy ({self.SIG} {x:.2f}): presenta resultados el {earnings} (filtro de seguro, §189)", now)
        elif op is None and self.wants(x) and calm:
            self.st.setdefault("calm_skips", []).append([day, x])
            self._event(f"{self.LABEL}: sin comprar hoy ({self.SIG} {x:.2f}): mercado en calma, {calm} (filtro de nervios, §200)", now)
        elif op is None and self.wants(x):
            qty = self.size(ask, fee)
            paid = self.account.apply_fill("buy", self.INST, qty, ask, fee)
            self.ledger.record_fill(self.NAME, self.INST, "buy", qty, ask, paid, "taker", now, note="15:58 NY")
            self.st["open"] = {"day": day, "px": ask, "qty": qty, "ts": now, "fee": fee}
            self._event(f"{self.LABEL}: compra a {ask:,.2f}; {self.SIG} {x:.2f} a las 15:58", now)
            act = "buy"
        elif op is not None and not self.wants(x):
            paid = self.account.apply_fill("sell", self.INST, op["qty"], bid, fee)
            self.ledger.record_fill(self.NAME, self.INST, "sell", op["qty"], bid, paid, "taker", now, note="15:58 NY")
            fr = funding_rate or 0.0
            fund_cost = fr * op["qty"] * (op["px"] + bid) / 2
            self.account.charge(fund_cost)
            self.st["funding_paid"] += fund_cost
            gross = bid / op["px"] - 1
            net = gross - op["fee"] - fee - fr
            self.ledger.record_round_trip(
                strategy=self.NAME, inst=self.LABEL, day=op["day"], status="closed", entry_ts=op["ts"],
                exit_ts=now, entry_px=op["px"], exit_px=bid, qty=op["qty"], gross_ret=gross, net_ret=net,
                fees=(op["fee"] + fee) * op["qty"] * op["px"], ideal_ret=gross,
                note=f"{self.SIG} {x:.2f} · funding {fr:+.3%}")
            self.st["open"] = None
            self._event(f"{self.LABEL}: venta a {bid:,.2f} ({net:+.2%}, funding {fr:+.3%}); {self.SIG} {x:.2f}", now)
            act = "sell"
        self._save()
        return act

    async def check_official(self) -> None:
        """Señal oficial (velas diarias) de los días ya decididos, para medir si la señal de las 15:58 acierta."""
        pending = [d for d in self.st["signals"] if d not in self.st["checked"]]
        if not pending:
            return
        try:
            bars = await self.yahoo.bars(self.SIGNAL_SYM, interval="1d", rng=self.OFFICIAL_RNG)
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] velas diarias: %s", self.NAME, e)
            return
        self.record_official(bars)

    def record_official(self, bars: list, today: str | None = None) -> None:
        today = today or datetime.now(NY).date().isoformat()
        for d, x in self.official_signals(bars).items():
            if d in self.st["signals"] and d < today:
                self.st["checked"][d] = x

    def agreement(self) -> tuple[int, float | None]:
        both = [d for d in self.st["checked"] if d in self.st["signals"]]
        if not both:
            return 0, None
        same = sum(self.wants(self.st["signals"][d]) == self.wants(self.st["checked"][d]) for d in both)
        return len(both), same / len(both)

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(self.NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        eq = self.ledger.equity_series(self.NAME)
        peak, dd = 0.0, 0.0
        for _, v in eq:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1) if peak else dd
        n_chk, agree = self.agreement()
        last = self.st["last"] or {}
        g = self.st["growth"]
        return {
            "title": self.TITLE,
            "subtitle": f"Señal a las 15:58 de Nueva York ({self.SIGNAL_SYM}); ejecución en el perpetuo {self.COIN} al precio real del libro, "
                        f"con funding real · comisión: {'modo crecimiento (0,009 %)' if g is not False else 'normal (0,09 %)'}",
            "trades": stats,
            "holding": [self.LABEL] if self.st["open"] else [],
            "signal": {"15:58": {"day": last.get("day"), "ibs": last.get("ibs"), "name": self.SIG,
                                 "thr": self.THR}} if last else {},
            "funding_paid": self.st["funding_paid"],
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {self.MIN_TRADES} operaciones completas ({self.TRADES_HINT})", "ok": stats["n"] >= self.MIN_TRADES,
                 "value": stats["n"], "fmt": "num"},
                {"label": "Gana después de comisiones y funding (media por operación > 0)",
                 "ok": stats["expectancy"] is not None and stats["expectancy"] > 0, "value": stats["expectancy"]},
                {"label": f"Peor caída mejor que {self.MAX_DD:.0%} (histórica {self.DD_HIST})".replace("-", "−"),
                 "ok": dd > self.MAX_DD, "value": dd},
                {"label": f"Señal de las 15:58 igual a la del cierre ≥ 90 % ({n_chk} días comprobados)",
                 "ok": agree is not None and n_chk >= 20 and agree >= MIN_AGREEMENT, "value": agree},
            ],
        }


class IbsHlKoreaStrategy(IbsHlStrategy):
    """IBS de Corea: señal con el ETF EWY (Nueva York) y ejecución en el perpetuo xyz:EWY (RESULTS §23)."""
    NAME = "ibs_hl_ewy"
    COIN = "xyz:EWY"
    INST = "HL:xyz:EWY"
    SIGNAL_SYM = "EWY"
    LABEL = "Corea EWY (perpetuo)"
    TITLE = "📊 IBS Corea en Hyperliquid"


class IbsHlSemisStrategy(IbsHlStrategy):
    """IBS < 0,3 en semiconductores: señal con el ETF SMH y ejecución en el perpetuo xyz:SMH (RESULTS §24, §40)."""
    NAME = "ibs_hl_smh"
    COIN = "xyz:SMH"
    INST = "HL:xyz:SMH"
    SIGNAL_SYM = "SMH"
    LABEL = "Semiconductores SMH (perpetuo)"
    TITLE = "📊 IBS semiconductores en Hyperliquid"
    MIN_TRADES = 30
    MAX_DD = -0.35
    DD_HIST = "−21 %"
    TRADES_HINT = "~7 meses; unas 52 al año"


def vol_nervous(closes: list[float], last: float, window: int = 20, year: int = 252) -> tuple[bool, float, float] | None:
    """¿Está hoy el valor nervioso? Volatilidad de los últimos `window` rendimientos diarios (hoy incluido, con `last`) frente a la
    mediana de esa misma volatilidad en los `year` días anteriores (sin hoy), como `nervioso` en research/contra_mantener.py.
    Devuelve (nervioso, vol de hoy, mediana) o None si faltan datos."""
    px = list(closes) + [last]
    if len(px) < window + year + 1:
        return None
    r = [px[i] / px[i - 1] - 1 for i in range(1, len(px))]

    def sd(xs: list[float]) -> float:
        m = sum(xs) / len(xs)
        return (sum((v - m) ** 2 for v in xs) / (len(xs) - 1)) ** 0.5

    vols = [sd(r[i - window:i]) for i in range(len(r) - year, len(r) + 1)]
    today, past = vols[-1], sorted(vols[:-1])
    med = (past[len(past) // 2] + past[(len(past) - 1) // 2]) / 2
    return today > med, today, med


def reversal_z(closes: list[float], last: float, window: int = 20) -> float | None:
    """Rentabilidad de hoy (último precio frente al cierre de ayer) en desviaciones de las últimas `window`
    rentabilidades diarias, hoy incluida (igual que `reversal` en research/scanner/strategies.py)."""
    px = list(closes[-window:]) + [last]
    if len(px) < window + 1:
        return None
    r = [px[i] / px[i - 1] - 1 for i in range(1, len(px))]
    m = sum(r) / len(r)
    sd = (sum((v - m) ** 2 for v in r) / (len(r) - 1)) ** 0.5
    return r[-1] / sd if sd > 0 else None


class IbsHlIntelStrategy(IbsHlStrategy):
    """IBS < 0,1 en Intel: señal con la acción INTC y ejecución en el perpetuo xyz:INTC (RESULTS §24)."""
    NAME = "ibs_hl_intc"
    COIN = "xyz:INTC"
    INST = "HL:xyz:INTC"
    SIGNAL_SYM = "INTC"
    LABEL = "Intel (perpetuo)"
    TITLE = "📊 IBS Intel en Hyperliquid"
    THR = 0.1
    MIN_TRADES = 20
    MAX_DD = -0.45
    DD_HIST = "−37 %"
    TRADES_HINT = "~9 meses; unas 27 al año"
    EARNINGS_GUARD = True  # filtro de seguro por resultados (§189)


class ReversalHlTeslaStrategy(IbsHlStrategy):
    """Reversión de 1 día en Tesla: compra si hoy cae más de 1,5 desviaciones (de las últimas 20 sesiones) y
    vende al cierre siguiente salvo que vuelva a cumplirse. Señal con TSLA y ejecución en xyz:TSLA (RESULTS §24)."""
    NAME = "rev_hl_tsla"
    COIN = "xyz:TSLA"
    INST = "HL:xyz:TSLA"
    SIGNAL_SYM = "TSLA"
    LABEL = "Tesla (perpetuo)"
    TITLE = "↩️ Reversión Tesla en Hyperliquid"
    THR = -1.5
    SIG = "caída en σ"
    MIN_TRADES = 12
    MAX_DD = -0.25
    DD_HIST = "−14 %"
    TRADES_HINT = "~10 meses; unas 14 al año"
    EARNINGS_GUARD = True  # filtro de seguro por resultados (§189)

    def wants(self, x: float) -> bool:
        return x < self.THR

    async def live_signal(self, now: float) -> tuple[str, float] | None:
        day = datetime.fromtimestamp(now, NY).date()
        minute = await self.yahoo.bars(self.SIGNAL_SYM, interval="1m", rng="1d")
        if session_ibs(minute, now) is None:  # sin sesión hoy o datos viejos
            return None
        last = minute[-1][4]
        daily = await self.yahoo.bars(self.SIGNAL_SYM, interval="1d", rng="3mo")
        closes = [b[4] for b in daily if datetime.fromtimestamp(b[0], NY).date() < day]
        z = reversal_z(closes, last)
        return (day.isoformat(), z) if z is not None else None

    def official_signals(self, bars: list) -> dict[str, float]:
        out, closes = {}, []
        for ts, _o, _h, _l, c in bars:
            z = reversal_z(closes, c)
            if z is not None:
                out[datetime.fromtimestamp(ts, NY).date().isoformat()] = z
            closes.append(c)
        return out


class IbsHlSoxlStrategy(IbsHlStrategy):
    """IBS < 0,1 en SOXL (semiconductores ×3): señal con el ETF SOXL y ejecución en xyz:SOXL (RESULTS §41)."""
    NAME = "ibs_hl_soxl"
    COIN = "xyz:SOXL"
    INST = "HL:xyz:SOXL"
    SIGNAL_SYM = "SOXL"
    LABEL = "SOXL ×3 (perpetuo)"
    TITLE = "📊 IBS SOXL en Hyperliquid"
    THR = 0.1
    MIN_TRADES = 20
    MAX_DD = -0.6
    DD_HIST = "−43 %"
    TRADES_HINT = "~9 meses; unas 26 al año"


class IbsHlBabaStrategy(IbsHlStrategy):
    """IBS < 0,2 en Alibaba solo con el cierre sobre su media de 200 sesiones: señal con BABA y ejecución en
    xyz:BABA (RESULTS §41). Fuera de la tendencia la señal vale 1 (no compra)."""
    NAME = "ibs_hl_baba"
    COIN = "xyz:BABA"
    INST = "HL:xyz:BABA"
    SIGNAL_SYM = "BABA"
    LABEL = "Alibaba (perpetuo)"
    TITLE = "📊 IBS Alibaba en Hyperliquid"
    THR = 0.2
    SMA = 200
    MIN_TRADES = 12
    MAX_DD = -0.2
    DD_HIST = "−11 %"
    TRADES_HINT = "~9 meses; unas 16 al año"
    OFFICIAL_RNG = "2y"

    def filtered(self, x: float, closes: list[float], last: float) -> float | None:
        if len(closes) < self.SMA - 1:
            return None
        sma = (sum(closes[-(self.SMA - 1):]) + last) / self.SMA
        return x if last > sma else 1.0

    async def live_signal(self, now: float) -> tuple[str, float] | None:
        minute = await self.yahoo.bars(self.SIGNAL_SYM, interval="1m", rng="1d")
        s = session_ibs(minute, now)
        if s is None:
            return None
        daily = await self.yahoo.bars(self.SIGNAL_SYM, interval="1d", rng="2y")
        closes = [b[4] for b in daily if datetime.fromtimestamp(b[0], NY).date().isoformat() < s[0]]
        x = self.filtered(s[1], closes, minute[-1][4])
        return (s[0], x) if x is not None else None

    def official_signals(self, bars: list) -> dict[str, float]:
        out, closes = {}, []
        for ts, _o, h, l, c in bars:
            if h > l:
                x = self.filtered((c - l) / (h - l), closes, c)
                if x is not None:
                    out[datetime.fromtimestamp(ts, NY).date().isoformat()] = x
            closes.append(c)
        return out


def vix_ratio(closes: list[float], last: float, n: int = 10) -> float | None:
    """VIX de ahora entre su media de n cierres (hoy incluido), como `vix_spike` en research/scanner/strategies.py."""
    px = list(closes[-(n - 1):]) + [last]
    if len(px) < n:
        return None
    return last / (sum(px) / n)


class VixHlStrategy(IbsHlStrategy):
    """«VIX alto»: comprado mientras el VIX esté más de k por encima de su media de 10 días (miedo que suele
    revertir). Señal con el VIX a las 15:58 y ejecución en el perpetuo (RESULTS §41)."""
    SIGNAL_SYM = "^VIX"
    SIG = "VIX/media 10 d"

    def wants(self, x: float) -> bool:
        return x > self.THR

    async def live_signal(self, now: float) -> tuple[str, float] | None:
        minute = await self.yahoo.bars(self.SIGNAL_SYM, interval="1m", rng="1d")
        s = session_ibs(minute, now)  # solo para saber si hay sesión hoy con datos recientes
        if s is None:
            return None
        daily = await self.yahoo.bars(self.SIGNAL_SYM, interval="1d", rng="3mo")
        closes = [b[4] for b in daily if datetime.fromtimestamp(b[0], NY).date().isoformat() < s[0]]
        r = vix_ratio(closes, minute[-1][4])
        return (s[0], r) if r is not None else None

    def official_signals(self, bars: list) -> dict[str, float]:
        out, closes = {}, []
        for ts, _o, _h, _l, c in bars:
            r = vix_ratio(closes, c)
            if r is not None:
                out[datetime.fromtimestamp(ts, NY).date().isoformat()] = r
            closes.append(c)
        return out


class VixHlSoxlStrategy(VixHlStrategy):
    NAME = "vix_hl_soxl"
    COIN = "xyz:SOXL"
    INST = "HL:xyz:SOXL"
    LABEL = "SOXL ×3 con VIX alto (perpetuo)"
    TITLE = "😨 VIX alto → SOXL en Hyperliquid"
    THR = 1.1
    MIN_TRADES = 12
    MAX_DD = -0.6
    DD_HIST = "−54 %"
    TRADES_HINT = "~10 meses; unas 15 al año"


class VixHlLiteStrategy(VixHlStrategy):
    NAME = "vix_hl_lite"
    COIN = "xyz:LITE"
    INST = "HL:xyz:LITE"
    LABEL = "Lumentum con VIX alto (perpetuo)"
    TITLE = "😨 VIX alto → Lumentum en Hyperliquid"
    THR = 1.2
    MIN_TRADES = 10
    MAX_DD = -0.25
    DD_HIST = "−14 %"
    TRADES_HINT = "~17 meses; unas 7 al año"


def vol_twin(base: type) -> type:
    """Gemela en papel de una de las 7 de acciones con el filtro de nervios (§200, decisión del usuario 31-12-2026)."""
    return type(base.__name__ + "Vol", (base,), {
        "__doc__": f"{base.__doc__}\nCon filtro de nervios: solo compra con la volatilidad de 20 días sobre su mediana del año (§200).",
        "NAME": base.NAME + "_vol", "TITLE": base.TITLE + " (solo con nervios)", "VOL_FILTER": True,
        "TRADES_HINT": base.TRADES_HINT + "; con el filtro, la mitad"})


VOL_TWINS = [vol_twin(c) for c in (IbsHlStrategy, IbsHlKoreaStrategy, IbsHlSemisStrategy, IbsHlIntelStrategy, IbsHlSoxlStrategy,
                                   IbsHlBabaStrategy, ReversalHlTeslaStrategy)]
