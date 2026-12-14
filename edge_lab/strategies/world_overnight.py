"""Deriva nocturna internacional: comprado de cierre a apertura en DAX, IBEX 35, Nikkei 225 y Hang Seng.

Base: escáner universal (research/scanner, RESULTS §20). Con 20-50 años de datos diarios y validación en el
40 % final, la deriva nocturna de estos cuatro índices pasó la corrección por pruebas múltiples, con Sharpe de
0,67-0,87 en validación (mantener el índice: 0,09-0,51) y positiva en los tres subperiodos (antes de 2010,
2010-17 y 2018+).

Papel: cada mercado por su lado y a su hora local. Tras el cierre de la sesión se anota la compra al cierre
oficial del día (vela diaria de Yahoo) y, tras la apertura siguiente, la venta a la apertura oficial. Una
cuarta parte del capital por mercado. Coste de ida y vuelta: 0,006 % (micro futuros: Eurex FDXS, MEFF mini
IBEX, OSE/CME Nikkei micro, HKEX mini Hang Seng).

Limitación declarada: se opera al precio del índice. Con futuros, la ejecución real (base y horario) solo se
podrá validar con datos de Interactive Brokers; aquí se valida que la deriva continúa y que el bot funciona.
"""

from __future__ import annotations

import logging
from datetime import datetime, time as dtime
from typing import Callable
from zoneinfo import ZoneInfo

from ..ledger import Ledger
from ..metrics import trade_stats

log = logging.getLogger(__name__)

NAME = "world_overnight"
COST = 0.00006  # ida y vuelta
MIN_NIGHTS = 60  # noches por mercado, de media
MAX_DD = -0.30
PUBLISH_DELAY = 45 * 60  # el cierre oficial (subasta) tarda en aparecer en Yahoo

# símbolo de Yahoo -> (nombre, instrumento, zona horaria, apertura, cierre)
MARKETS = {
    "^GDAXI": ("DAX", "FDXS", "Europe/Berlin", (9, 0), (17, 30)),
    "^IBEX": ("IBEX 35", "MEFF mini", "Europe/Madrid", (9, 0), (17, 30)),
    "^N225": ("Nikkei 225", "Nikkei micro", "Asia/Tokyo", (9, 0), (15, 30)),
    "^HSI": ("Hang Seng", "HSI mini", "Asia/Hong_Kong", (9, 30), (16, 10)),
}


def local_ts(day: str, hm: tuple[int, int], tz: str) -> float:
    d = datetime.strptime(day, "%Y-%m-%d").date()
    return datetime.combine(d, dtime(*hm), ZoneInfo(tz)).timestamp()


def daily(bars: list, tz: str) -> dict[str, tuple[float, float]]:
    """Velas diarias de Yahoo -> {día local: (apertura, cierre)}."""
    out = {}
    for ts, o, _h, _l, c in bars:
        out[datetime.fromtimestamp(ts, ZoneInfo(tz)).strftime("%Y-%m-%d")] = (o, c)
    return out


class WorldOvernightStrategy:
    def __init__(self, ledger: Ledger, yahoo, capital: float, notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.yahoo = yahoo
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.st.setdefault("open", {})  # sym -> {"day", "px", "qty"}
        self.st.setdefault("done", {})  # sym -> último día comprado
        self.st.setdefault("last_px", {})

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)
        self.notify(f"🌏 {msg}")

    def prices(self) -> dict[str, float]:
        return {s: p for s, p in self.st["last_px"].items() if s in self.account.positions}

    async def step(self, now: float) -> None:
        bars = {}
        for sym in MARKETS:
            try:
                bars[sym] = await self.yahoo.bars(sym, interval="1d", rng="10d")
            except Exception as e:  # noqa: BLE001 — un mercado caído no para los demás
                log.warning("[%s] %s: %s", NAME, sym, e)
        self.process(bars, now)

    def process(self, bars: dict[str, list], now: float) -> None:
        for sym, (name, inst, tz, t_open, t_close) in MARKETS.items():
            if not bars.get(sym):
                continue
            days = daily(bars[sym], tz)
            self.st["last_px"][sym] = bars[sym][-1][4]
            op = self.st["open"].get(sym)
            if op:  # venta en la primera apertura posterior
                later = sorted(d for d in days if d > op["day"])
                if later and now >= local_ts(later[0], t_open, tz) + PUBLISH_DELAY:
                    self._exit(sym, op, later[0], days[later[0]][0], now)
            if sym not in self.st["open"]:
                # solo la noche en curso: entre el cierre (+ retraso de publicación) y 16 h después, antes de la
                # siguiente apertura; nunca se anota a posteriori una noche ya pasada
                finished = [d for d in days
                            if local_ts(d, t_close, tz) + PUBLISH_DELAY <= now <= local_ts(d, t_close, tz) + 16 * 3600]
                if finished:
                    day = max(finished)
                    if self.st["done"].get(sym, "") < day and day == max(days):
                        self._enter(sym, day, days[day][1], now)
        self._save()

    def _enter(self, sym: str, day: str, px: float, now: float) -> None:
        name, inst, tz, _o, t_close = MARKETS[sym]
        free = [s for s in MARKETS if s not in self.st["open"]]
        cash_share = self.account.cash / max(1, len(free))
        qty = cash_share / px / (1 + COST / 2)
        fee = self.account.apply_fill("buy", sym, qty, px, COST / 2)
        self.ledger.record_fill(NAME, sym, "buy", qty, px, fee, "taker", local_ts(day, t_close, tz), note=f"cierre {name}")
        self.st["open"][sym] = {"day": day, "px": px, "qty": qty}
        self.st["done"][sym] = day
        self._event(f"{name}: compra al cierre de {day} ({px:,.1f})", now)

    def _exit(self, sym: str, op: dict, day: str, px: float, now: float) -> None:
        name, inst, tz, t_open, _c = MARKETS[sym]
        fee = self.account.apply_fill("sell", sym, op["qty"], px, COST / 2)
        self.ledger.record_fill(NAME, sym, "sell", op["qty"], px, fee, "taker", local_ts(day, t_open, tz), note=f"apertura {name}")
        gross = px / op["px"] - 1
        net = gross - COST
        self.ledger.record_round_trip(
            strategy=NAME, inst=name, day=op["day"], status="closed", entry_ts=local_ts(op["day"], MARKETS[sym][4], tz),
            entry_px=op["px"], exit_ts=local_ts(day, t_open, tz), exit_px=px, qty=op["qty"], gross_ret=gross,
            net_ret=net, fees=COST * op["qty"] * op["px"], ideal_ret=gross, note=f"{inst} noche")
        del self.st["open"][sym]
        self._event(f"{name}: venta en la apertura de {day} ({net:+.2%})", now)

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        by: dict = {}
        for t in trips:
            b = by.setdefault(t["inst"], {"n": 0, "sum": 0.0})
            b["n"] += 1
            b["sum"] += t["net_ret"] or 0
        nights = len(trips) / len(MARKETS)
        eq = self.ledger.equity_series(NAME)
        peak, dd = 0.0, 0.0
        for _, v in eq:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1) if peak else dd
        avg = stats.get("expectancy")
        return {
            "title": "🌏 Deriva nocturna internacional",
            "subtitle": "Comprado de cierre a apertura en DAX, IBEX 35, Nikkei 225 y Hang Seng (micro futuros)",
            "trades": stats,
            "nights": nights,
            "holding": [MARKETS[s][0] for s in self.st["open"]],
            "by_inst": {k: {"n": v["n"], "avg": v["sum"] / v["n"]} for k, v in by.items()},
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {MIN_NIGHTS} noches por mercado", "ok": nights >= MIN_NIGHTS, "value": round(nights, 1), "fmt": "num"},
                {"label": "Gana después de costes (media por noche > 0)",
                 "ok": avg is not None and avg > 0, "value": avg},
                {"label": "Peor caída mejor que −30 % (histórica: −17 % a −34 %)", "ok": dd > MAX_DD, "value": dd},
            ],
        }
