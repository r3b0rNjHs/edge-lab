"""RSI(2) en el S&P 500: comprar tras dos días de caída fuerte en mercado alcista; vender al rebotar.

Base: escáner universal (research/scanner, RESULTS §20). Regla de Connors: al cierre, si el RSI de 2 días es
menor que 10 y el S&P 500 está por encima de su media de 200 días, comprar; vender al cierre en que el RSI
supera 70. En validación (2010-2026): +4,9 % anual estando invertido solo el 19 % del tiempo, Sharpe 0,72
(mantener: 0,71) y peor caída −10 % (mantener: −34 %).

Papel: con las velas diarias de SPY en Yahoo, 30 min después del cierre de Nueva York se calcula la señal con el
cierre del día y se ejecuta a ese cierre (en real: orden "al cierre" con el micro futuro MES o el ETF).
Coste por lado: 0,003 % (micro futuro).
"""

from __future__ import annotations

import logging
from datetime import datetime, time as dtime
from typing import Callable
from zoneinfo import ZoneInfo

from ..ledger import Ledger
from ..metrics import trade_stats

log = logging.getLogger(__name__)

NAME = "rsi2"
SYM = "SPY"
NY = ZoneInfo("America/New_York")
COST_SIDE = 0.00003
ENTRY, EXIT, SMA = 10, 70, 200
PUBLISH_DELAY = 30 * 60
MIN_TRADES = 10
MAX_DD = -0.15


def rsi2(closes: list[float]) -> float | None:
    """RSI de 2 días con media exponencial de Wilder (igual que research/scanner/strategies.py)."""
    if len(closes) < 3:
        return None
    up = dn = 0.0
    a = 0.5
    first = True
    for prev, cur in zip(closes, closes[1:]):
        d = cur - prev
        u, l = max(d, 0.0), max(-d, 0.0)
        if first:
            up, dn, first = u, l, False
        else:
            up, dn = up + a * (u - up), dn + a * (l - dn)
    if dn == 0:
        return 100.0
    return 100 - 100 / (1 + up / dn)


class Rsi2Strategy:
    def __init__(self, ledger: Ledger, yahoo, capital: float, notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.yahoo = yahoo
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.st.setdefault("open", None)  # {"day", "px", "qty"}
        self.st.setdefault("last_day", "")
        self.st.setdefault("last_px", None)
        self.st.setdefault("last_signal", None)

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def prices(self) -> dict[str, float]:
        return {SYM: self.st["last_px"]} if self.st["last_px"] and SYM in self.account.positions else {}

    async def step(self, now: float) -> None:
        self.process(await self.yahoo.bars(SYM, interval="1d", rng="2y"), now)

    def process(self, bars: list, now: float) -> None:
        if not bars:
            return
        self.st["last_px"] = bars[-1][4]
        days = [(datetime.fromtimestamp(b[0], NY).strftime("%Y-%m-%d"), b[4]) for b in bars]
        day, close = days[-1]
        close_ts = datetime.combine(datetime.strptime(day, "%Y-%m-%d").date(), dtime(16, 0), NY).timestamp()
        if now < close_ts + PUBLISH_DELAY or day <= self.st["last_day"]:
            self._save()
            return
        closes = [c for _, c in days]
        # el RSI se calcula con toda la historia disponible (la media exponencial se estabiliza en pocos días)
        r = rsi2(closes)
        sma = sum(closes[-SMA:]) / SMA if len(closes) >= SMA else None
        self.st["last_signal"] = {"day": day, "rsi": r, "close": close, "sma200": sma}
        self.st["last_day"] = day
        op = self.st["open"]
        if op is None and r is not None and sma is not None and r < ENTRY and close > sma:
            qty = self.account.cash / close / (1 + COST_SIDE)
            fee = self.account.apply_fill("buy", SYM, qty, close, COST_SIDE)
            self.ledger.record_fill(NAME, SYM, "buy", qty, close, fee, "taker", close_ts, note="cierre NY")
            self.st["open"] = {"day": day, "px": close, "qty": qty}
            self._event(f"compra S&P 500 al cierre de {day} ({close:.2f}); RSI(2) {r:.1f}", now)
        elif op is not None and r is not None and r > EXIT:
            fee = self.account.apply_fill("sell", SYM, op["qty"], close, COST_SIDE)
            self.ledger.record_fill(NAME, SYM, "sell", op["qty"], close, fee, "taker", close_ts, note="cierre NY")
            gross = close / op["px"] - 1
            net = gross - 2 * COST_SIDE
            entry_ts = datetime.combine(datetime.strptime(op["day"], "%Y-%m-%d").date(), dtime(16, 0), NY).timestamp()
            self.ledger.record_round_trip(
                strategy=NAME, inst="S&P 500", day=op["day"], status="closed", entry_ts=entry_ts, exit_ts=close_ts,
                entry_px=op["px"], exit_px=close, qty=op["qty"], gross_ret=gross, net_ret=net,
                fees=2 * COST_SIDE * op["qty"] * op["px"], ideal_ret=gross, note=f"RSI(2) {r:.0f}")
            self.st["open"] = None
            self._event(f"venta S&P 500 al cierre de {day} ({net:+.2%}); RSI(2) {r:.1f}", now)
        self._save()

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)
        self.notify(f"📉 {msg}")

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        eq = self.ledger.equity_series(NAME)
        peak, dd = 0.0, 0.0
        for _, v in eq:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1) if peak else dd
        sig = self.st["last_signal"] or {}
        return {
            "title": "📉 RSI(2) S&P 500",
            "subtitle": "Compra tras 2 días de caída fuerte (RSI-2 < 10) en mercado alcista; vende con RSI-2 > 70",
            "trades": stats,
            "holding": self.st["open"]["day"] if self.st["open"] else None,
            "signal": sig,
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {MIN_TRADES} operaciones completas (~9-12 meses)", "ok": stats["n"] >= MIN_TRADES,
                 "value": stats["n"], "fmt": "num"},
                {"label": "Gana después de costes (media por operación > 0)",
                 "ok": stats["expectancy"] is not None and stats["expectancy"] > 0, "value": stats["expectancy"]},
                {"label": "Peor caída mejor que −15 % (histórica −10 %)", "ok": dd > MAX_DD, "value": dd},
            ],
        }
