"""Deriva nocturna en micro futuros del CME: comprado de 16:00 a 9:30 (hora de Nueva York), cada día de bolsa.

Base: Cliff, Cooper y Gulen (2008), Kelly y Clark (2011). Verificado en research/indices.py con 20-25 años de
datos (QQQ, IWM y GLD; ver research/RESULTS.md, sección 12): de cierre a apertura sube casi todo, la sesión
de día no aporta. Cartera a partes iguales en Nasdaq-100 (MNQ), Russell 2000 (M2K) y oro (MGC): +8,8 % anual
neto desde 2005, Sharpe 0,9 y peor caída −20 % (comprar y mantener: −39 %).

Simulación en papel con datos de Yahoo (retraso de ~10-15 min): cuando la vela ya está publicada se anota la
compra al cierre de la vela de 15:55-16:00 y la venta a la apertura de la de 9:30. Coste por operación completa
de un micro futuro en Interactive Brokers: 0,0075 % (comisiones y un tick de spread).

Como en 2-3 meses no hay noches suficientes para confirmar estadísticamente una ventaja de ~0,035 % por noche,
el papel valida la **ejecución**: que lo anotado coincida con lo que dice el backtest para esas mismas noches
(referencia: los ETF equivalentes, del mismo proveedor).
"""

from __future__ import annotations

import logging
from datetime import datetime, time as dtime, timedelta
from typing import Callable
from zoneinfo import ZoneInfo

from ..ledger import Ledger
from ..metrics import trade_stats

log = logging.getLogger(__name__)

NAME = "overnight"
NY = ZoneInfo("America/New_York")
COST = 0.000075  # ida y vuelta
MIN_NIGHTS = 60
MAX_TRACKING = 0.0002  # diferencia media permitida con la referencia (0,02 % por noche)
ROLL_GAP = 0.004  # si futuro y ETF difieren más de 0,4 % en una noche, es un cambio de contrato
PUBLISH_DELAY = 20 * 60  # esperar 20 min a que Yahoo publique la vela

# futuro (Yahoo) -> (micro futuro, ETF de referencia)
LEGS = {"NQ=F": ("MNQ", "QQQ"), "RTY=F": ("M2K", "IWM"), "GC=F": ("MGC", "GLD")}
CALENDAR = "QQQ"  # define qué días hay sesión en Nueva York


def ny(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, NY)


def at(day: str, hh: int, mm: int) -> float:
    d = datetime.strptime(day, "%Y-%m-%d").date()
    return datetime.combine(d, dtime(hh, mm), NY).timestamp()


def bar_at(bars: list, ts: float):
    for b in bars:
        if abs(b[0] - ts) < 1:
            return b
    return None


def sessions(bars: list) -> list[str]:
    """Días con sesión de bolsa completa (hay vela de 9:30)."""
    days = sorted({ny(b[0]).strftime("%Y-%m-%d") for b in bars})
    return [d for d in days if bar_at(bars, at(d, 9, 30)) is not None]


class OvernightStrategy:
    def __init__(self, ledger: Ledger, yahoo, capital: float, notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.yahoo = yahoo
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.st.setdefault("open", None)  # {"day", "entries": {sym: px}, "refs": {etf: px}, "qty": {sym: q}}
        self.st.setdefault("last_px", {})
        self.st.setdefault("tracking", [])  # diferencias noche a noche con la referencia
        self.st.setdefault("done_days", [])

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float, notify: bool = False, level: str = "info") -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event(level, NAME, msg, ts)
        if notify:
            self.notify(f"🌃 {msg}")

    def prices(self) -> dict[str, float]:
        return {s: p for s, p in self.st["last_px"].items() if s in self.account.positions}

    async def fetch(self) -> dict[str, list]:
        out = {}
        for sym in list(LEGS) + [etf for _, etf in LEGS.values()]:
            out[sym] = await self.yahoo.bars(sym)
        return out

    async def step(self, now: float) -> None:
        self.process(await self.fetch(), now)

    def process(self, bars: dict[str, list], now: float) -> None:
        for sym in LEGS:
            if bars.get(sym):
                self.st["last_px"][sym] = bars[sym][-1][4]
        days = sessions(bars.get(CALENDAR, []))
        op = self.st["open"]
        if op is not None:
            later = [d for d in days if d > op["day"]]
            if later and now >= at(later[0], 9, 30) + PUBLISH_DELAY:
                self._exit(op, later[0], bars, now)
        if self.st["open"] is None and days:
            day = days[-1]
            close_bar_ts = at(day, 15, 55)
            if (day not in self.st["done_days"] and now >= close_bar_ts + 300 + PUBLISH_DELAY
                    and (not op or op["day"] != day)):
                self._enter(day, bars, now)
        self._save()

    def _enter(self, day: str, bars: dict, now: float) -> None:
        entries, refs = {}, {}
        for sym, (_, etf) in LEGS.items():
            b, e = bar_at(bars.get(sym, []), at(day, 15, 55)), bar_at(bars.get(etf, []), at(day, 15, 55))
            if b is None or e is None:
                continue
            entries[sym], refs[etf] = b[4], e[4]
        if not entries:
            return
        eq = self.account.equity(self.prices())
        qty = {}
        for sym, px in entries.items():
            q = eq / len(LEGS) / px / (1 + COST / 2)  # deja sitio para la comisión: el efectivo no queda negativo
            fee = self.account.apply_fill("buy", sym, q, px, COST / 2)
            self.ledger.record_fill(NAME, sym, "buy", q, px, fee, "taker", at(day, 16, 0), note="cierre NY")
            qty[sym] = q
        self.st["open"] = {"day": day, "entries": entries, "refs": refs, "qty": qty}
        self.st["done_days"] = (self.st["done_days"] + [day])[-30:]
        self._event(f"compra al cierre de {day}: " + ", ".join(LEGS[s][0] for s in entries), now)

    def _exit(self, op: dict, day: str, bars: dict, now: float) -> None:
        parts = []
        for sym, entry in op["entries"].items():
            micro, etf = LEGS[sym]
            b, e = bar_at(bars.get(sym, []), at(day, 9, 30)), bar_at(bars.get(etf, []), at(day, 9, 30))
            if b is None:
                b = bars[sym][-1] if bars.get(sym) else None
            if b is None:
                return  # sin datos: se reintenta
            fut_ret = b[1] / entry - 1
            ref_entry = op["refs"].get(etf)
            ref_ret = e[1] / ref_entry - 1 if e is not None and ref_entry else None
            note = f"{micro} noche"
            px = b[1]
            if ref_ret is not None and abs(fut_ret - ref_ret) > ROLL_GAP:
                px = entry * (1 + ref_ret)  # cambio de contrato del continuo de Yahoo: se usa la referencia
                note += " (cambio de contrato: ref. ETF)"
            q = op["qty"][sym]
            fee = self.account.apply_fill("sell", sym, q, px, COST / 2)
            self.ledger.record_fill(NAME, sym, "sell", q, px, fee, "taker", at(day, 9, 30), note="apertura NY")
            gross = px / entry - 1
            net = gross - COST
            self.ledger.record_round_trip(
                strategy=NAME, inst=micro, day=op["day"], status="closed", entry_ts=at(op["day"], 16, 0),
                entry_px=entry, exit_ts=at(day, 9, 30), exit_px=px, qty=q, gross_ret=gross, net_ret=net,
                fees=COST * q * entry, ideal_ret=ref_ret, note=note,
            )
            if ref_ret is not None:
                self.st["tracking"] = (self.st["tracking"] + [gross - ref_ret])[-500:]
            parts.append(f"{micro} {net:+.2%}")
        self.st["open"] = None
        self._event(f"venta en la apertura de {day}: " + ", ".join(parts), now)

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        nights = len({t["day"] for t in trips})
        tr = self.st["tracking"]
        track = sum(tr) / len(tr) if tr else None
        prices = self.prices()
        complete = all(i in prices for i in self.account.positions)
        account_ret = self.account.equity(prices) / self.account.start_capital - 1 if complete else None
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
            "title": "🌃 Deriva nocturna (CME)",
            "subtitle": "Comprado de 16:00 a 9:30 de Nueva York en micro futuros: Nasdaq, Russell 2000 y oro",
            "trades": stats,
            "nights": nights,
            "holding": self.st["open"]["day"] if self.st["open"] else None,
            "tracking": track,
            "by_inst": {k: {"n": v["n"], "avg": v["sum"] / v["n"]} for k, v in by.items()},
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {MIN_NIGHTS} noches operadas", "ok": nights >= MIN_NIGHTS, "value": nights, "fmt": "num"},
                {"label": "Ejecución fiel al backtest (diferencia media ≤ 0,02 %)",
                 "ok": track is not None and abs(track) <= MAX_TRACKING, "value": track},
                {"label": "Peor caída mejor que −25 % (la histórica fue −20 %)", "ok": dd > -0.25, "value": dd},
            ],
            "account_ret": account_ret,
        }
