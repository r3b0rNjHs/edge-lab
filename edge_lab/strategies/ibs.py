"""IBS en EE. UU.: comprar al cierre cuando el índice cierra cerca del mínimo del día.

Base: escáner universal, ronda 2 (research/scanner, RESULTS §21). IBS = (cierre − mínimo) / (máximo − mínimo).
Si al cierre IBS < 0,3, se compra al cierre y se mantiene hasta el cierre siguiente; si ese día vuelve a cerrar
con IBS < 0,3, se sigue comprado; si no, se vende al cierre. Anomalía publicada (Pagonidis, 2013).
Validación (40 % final de 1999/2000-2026): Nasdaq-100 (QQQ) Sharpe 1,30 (mantener 0,80), +18 % anual;
semiconductores (SMH) 1,33 (0,94), +29 %. Positivos en los tres subperiodos y con costes triplicados.

Papel: velas diarias de Yahoo, 30 min después del cierre de Nueva York; mitad del capital por mercado.
Coste por lado: 0,01 % (ETF).

Limitación declarada: desde España un particular no puede comprar estos ETFs de EE. UU. (normativa PRIIPs).
En real: micro futuro del Nasdaq-100 (MNQ) para QQQ; para SMH, CFD o el equivalente UCITS, que cotiza en
horario europeo (no al cierre de Nueva York). Esto se resolverá antes de pasar a dinero real.
"""

from __future__ import annotations

import logging
from datetime import datetime, time as dtime
from typing import Callable
from zoneinfo import ZoneInfo

from ..ledger import Ledger
from ..metrics import trade_stats

log = logging.getLogger(__name__)

NAME = "ibs"
NY = ZoneInfo("America/New_York")
SYMS = {"QQQ": "Nasdaq-100", "SMH": "Semiconductores"}
THR = 0.3
COST_SIDE = 0.0001
PUBLISH_DELAY = 30 * 60
SESSION_SECS = 6.5 * 3600  # sesión regular de Nueva York, 9:30-16:00
MAX_AGE = 16 * 3600  # nunca se opera a posteriori un cierre de hace más de 16 h
MIN_TRADES = 30
MAX_DD = -0.25


def ibs_value(h: float, l: float, c: float) -> float | None:
    if h is None or l is None or c is None or h <= l:
        return None
    return (c - l) / (h - l)


def close_ts(day: str) -> float:
    return datetime.combine(datetime.strptime(day, "%Y-%m-%d").date(), dtime(16, 0), NY).timestamp()


class IbsStrategy:
    def __init__(self, ledger: Ledger, yahoo, capital: float, notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.yahoo = yahoo
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.st.setdefault("open", {})  # sym -> {"day", "px", "qty"}
        self.st.setdefault("last_day", {})  # sym -> último día evaluado
        self.st.setdefault("last_px", {})
        self.st.setdefault("signal", {})  # sym -> {"day", "ibs"}
        self.st.setdefault("final", {})  # sym -> {"day", "px"}: cierre con el que se decidió ese día

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)
        self.notify(f"📊 {msg}")

    def prices(self) -> dict[str, float]:
        return {s: p for s, p in self.st["last_px"].items() if s in self.account.positions}

    def _mark(self, sym: str, day: str, c: float, ct: float, now: float) -> None:
        """Precio para valorar la posición abierta.

        Fuera del horario de la bolsa Yahoo a veces devuelve durante unas horas una vela diaria con un cierre
        que no es el oficial (el 14-12-2026 la curva subió un 2 % de madrugada y volvió al cierre real por la
        mañana). Por eso: un día ya decidido se valora siempre con el cierre con el que se decidió, y una vela
        de una sesión que aún no ha abierto se ignora.
        """
        fin = self.st["final"].get(sym)
        if fin and fin["day"] == day:
            self.st["last_px"][sym] = fin["px"]
        elif now >= ct - SESSION_SECS:
            self.st["last_px"][sym] = c

    async def step(self, now: float) -> None:
        bars = {}
        for sym in SYMS:
            try:
                bars[sym] = await self.yahoo.bars(sym, interval="1d", rng="10d")
            except Exception as e:  # noqa: BLE001 — un mercado caído no para el otro
                log.warning("[%s] %s: %s", NAME, sym, e)
        self.process(bars, now)

    def process(self, bars: dict[str, list], now: float) -> None:
        for sym, name in SYMS.items():
            b = bars.get(sym)
            if not b:
                continue
            ts, _o, h, l, c = b[-1]
            day = datetime.fromtimestamp(ts, NY).strftime("%Y-%m-%d")
            ct = close_ts(day)
            self._mark(sym, day, c, ct, now)
            if not (ct + PUBLISH_DELAY <= now <= ct + MAX_AGE) or day <= self.st["last_day"].get(sym, ""):
                continue
            x = ibs_value(h, l, c)
            if x is None:
                continue
            self.st["last_day"][sym] = day
            self.st["signal"][sym] = {"day": day, "ibs": x}
            self.st["final"][sym] = {"day": day, "px": c}
            self.st["last_px"][sym] = c
            op = self.st["open"].get(sym)
            if op is None and x < THR:
                free = [s for s in SYMS if s not in self.st["open"]]
                qty = self.account.cash / max(1, len(free)) / c / (1 + COST_SIDE)
                fee = self.account.apply_fill("buy", sym, qty, c, COST_SIDE)
                self.ledger.record_fill(NAME, sym, "buy", qty, c, fee, "taker", ct, note="cierre NY")
                self.st["open"][sym] = {"day": day, "px": c, "qty": qty}
                self._event(f"{name}: compra al cierre de {day} ({c:.2f}); IBS {x:.2f}", now)
            elif op is not None and x >= THR:
                fee = self.account.apply_fill("sell", sym, op["qty"], c, COST_SIDE)
                self.ledger.record_fill(NAME, sym, "sell", op["qty"], c, fee, "taker", ct, note="cierre NY")
                gross = c / op["px"] - 1
                net = gross - 2 * COST_SIDE
                self.ledger.record_round_trip(
                    strategy=NAME, inst=name, day=op["day"], status="closed", entry_ts=close_ts(op["day"]),
                    exit_ts=ct, entry_px=op["px"], exit_px=c, qty=op["qty"], gross_ret=gross, net_ret=net,
                    fees=2 * COST_SIDE * op["qty"] * op["px"], ideal_ret=gross, note=f"IBS {x:.2f}")
                del self.st["open"][sym]
                self._event(f"{name}: venta al cierre de {day} ({net:+.2%}); IBS {x:.2f}", now)
        self._save()

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        eq = self.ledger.equity_series(NAME)
        peak, dd = 0.0, 0.0
        for _, v in eq:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1) if peak else dd
        by: dict = {}
        for t in trips:
            b = by.setdefault(t["inst"], {"n": 0, "sum": 0.0})
            b["n"] += 1
            b["sum"] += t["net_ret"] or 0
        return {
            "title": "📊 IBS EE. UU.",
            "subtitle": "Compra al cierre si el índice cierra en el 30 % bajo del rango del día; vende al primer cierre fuera",
            "trades": stats,
            "holding": [SYMS[s] for s in self.st["open"]],
            "signal": {SYMS[s]: v for s, v in self.st["signal"].items()},
            "by_inst": {k: {"n": v["n"], "avg": v["sum"] / v["n"]} for k, v in by.items()},
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {MIN_TRADES} operaciones completas (~3-4 meses)", "ok": stats["n"] >= MIN_TRADES,
                 "value": stats["n"], "fmt": "num"},
                {"label": "Gana después de costes (media por operación > 0)",
                 "ok": stats["expectancy"] is not None and stats["expectancy"] > 0, "value": stats["expectancy"]},
                {"label": "Peor caída mejor que −25 % (histórica −15 % a −20 %)", "ok": dd > MAX_DD, "value": dd},
            ],
        }
