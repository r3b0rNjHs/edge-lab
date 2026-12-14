"""Ruptura de volatilidad (Larry Williams) en perpetuos de BTC y ETH.

Regla (la misma del backtest de research/breakout.py, fijada el 14-12-2026):

- Cada día UTC se calcula un nivel: apertura de hoy + 0,6 × (máximo − mínimo de ayer).
- Solo se opera si el cierre de ayer está por encima de su media de 20 días (filtro de tendencia).
- Si el precio alcanza el nivel, se compra a mercado (al ask, comisión de taker).
- La posición se cierra a mercado al acabar el día UTC (00:00 UTC = 01:00 en la península y 00:00 en Canarias en invierno; una hora más en verano).
- Como mucho una entrada por día y moneda. Capital repartido a partes iguales, sin apalancamiento.

Además del resultado neto se mide el deslizamiento real de la entrada (precio pagado frente al nivel), que es
lo que más pesa en esta estrategia: con el doble de costes el backtest casi no gana.
"""

from __future__ import annotations

import logging
from typing import Callable

from ..ledger import Ledger
from ..market import MarketState
from ..metrics import trade_stats
from .common import FundingSettler, utc_day, utc_midnight

log = logging.getLogger(__name__)

NAME = "breakout"
K = 0.6
SMA_DAYS = 20
MAX_QUOTE_AGE = 5.0

# Reglas de éxito fijadas antes de ver resultados (README)
MIN_DAYS = 60
MAX_AVG_SLIPPAGE = 0.0005  # 0,05 %


def compute_plan(candles: list[tuple[int, float, float, float, float, bool]], k: float = K,
                 sma_days: int = SMA_DAYS) -> dict | None:
    """Nivel de entrada de hoy a partir de las velas diarias (la última, la de hoy sin cerrar).

    Devuelve None si no hay historial suficiente.
    """
    closed = [c for c in candles if c[5]]
    today = [c for c in candles if not c[5]]
    if len(closed) < sma_days or not today:
        return None
    t_open = today[-1][1]
    y = closed[-1]
    sma = sum(c[4] for c in closed[-sma_days:]) / sma_days
    rng = y[2] - y[3]
    return {
        "day_ts": today[-1][0] / 1000,
        "open": t_open,
        "range": rng,
        "level": t_open + k * rng,
        "prev_close": y[4],
        "sma": sma,
        "trend_ok": y[4] > sma,
    }


class BreakoutStrategy:
    def __init__(self, ledger: Ledger, state: MarketState, instruments: tuple[str, ...], capital: float,
                 taker_fee: float, notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.state = state
        self.instruments = instruments
        self.taker_fee = taker_fee
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.funding = FundingSettler(ledger, state, self.account, NAME)
        # plan del día: {"day": "YYYY-MM-DD", "alloc": USDT por moneda, "insts": {inst: plan}}
        self.plan: dict = ledger.kv_get(f"{NAME}.plan", {}) or {}
        # posiciones abiertas: {inst: {day, entry_px, entry_ts, qty, fee, level}}
        self.open: dict = ledger.kv_get(f"{NAME}.open", {}) or {}
        self.last_prices: dict[str, float] = {}

    # --- persistencia --------------------------------------------------------
    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.plan", self.plan)
        self.ledger.kv_set(f"{NAME}.open", self.open)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float | None = None, notify: bool = False, level: str = "info") -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event(level, NAME, msg, ts)
        if notify:
            self.notify(f"⚡ {msg}")

    # --- plan diario (asíncrono: necesita REST) -------------------------------
    def needs_plan(self, now: float) -> bool:
        return self.plan.get("day") != utc_day(now)

    async def prepare_day(self, rest, now: float) -> None:
        day = utc_day(now)
        insts = {}
        for inst in self.instruments:
            p = compute_plan(await rest.daily_candles(inst, SMA_DAYS + 5))
            if p is None or utc_day(p["day_ts"]) != day:
                raise ValueError(f"{inst}: sin vela de hoy o historial insuficiente")
            p["entered"] = False
            insts[inst] = p
        if self.open:
            return  # primero hay que cerrar lo de ayer (tick lo hace); se reintenta en el siguiente ciclo
        equity = self.account.cash
        self.plan = {"day": day, "alloc": equity / len(self.instruments), "insts": insts}
        self._save()
        parts = []
        for inst, p in insts.items():
            coin = inst.split("-")[0]
            parts.append(f"{coin} nivel {p['level']:.6g}" if p["trend_ok"] else f"{coin} sin operar (bajo su media)")
        self._event("plan de hoy: " + "; ".join(parts), now)

    # --- bucle de 1 s ---------------------------------------------------------
    def tick(self, now: float) -> None:
        self.funding.check(now)
        today = utc_day(now)
        for inst in list(self.open):
            if self.open[inst]["day"] != today:
                self._exit(inst, now)
        if self.plan.get("day") != today:
            return
        for inst, p in self.plan["insts"].items():
            if p["entered"] or not p["trend_ok"] or inst in self.open:
                continue
            q = self.state.quote(inst, max_age=MAX_QUOTE_AGE, now=now)
            if q is None:
                continue
            self.last_prices[inst] = q.mid
            if q.ask >= p["level"]:
                self._enter(inst, p, q.ask, now)

    def _enter(self, inst: str, p: dict, px: float, now: float) -> None:
        budget = min(self.plan["alloc"], self.account.cash) / (1 + self.taker_fee)
        p["entered"] = True
        if budget < 1.0:
            self._save()
            return
        qty = budget / px
        fee = self.account.apply_fill("buy", inst, qty, px, self.taker_fee)
        self.ledger.record_fill(NAME, inst, "buy", qty, px, fee, "taker", now)
        self.open[inst] = {"day": utc_day(now), "entry_px": px, "entry_ts": now, "qty": qty, "fee": fee,
                           "level": p["level"]}
        self._save()
        slip = px / p["level"] - 1
        self._event(f"compra {inst.split('-')[0]} a {px:.6g} (nivel {p['level']:.6g}, deslizamiento {slip:+.3%})",
                    now, notify=True)

    def _exit(self, inst: str, now: float) -> None:
        q = self.state.quote(inst, max_age=MAX_QUOTE_AGE, now=now)
        if q is None:
            return  # sin precio fiable: se reintenta en el siguiente segundo
        o = self.open.pop(inst)
        px = q.bid
        fee = self.account.apply_fill("sell", inst, o["qty"], px, self.taker_fee)
        self.ledger.record_fill(NAME, inst, "sell", o["qty"], px, fee, "taker", now)
        gross = px / o["entry_px"] - 1
        notional = o["qty"] * o["entry_px"]
        net = (o["qty"] * (px - o["entry_px"]) - o["fee"] - fee) / notional
        self.ledger.record_round_trip(
            strategy=NAME, inst=inst, day=o["day"], status="closed", entry_ts=o["entry_ts"], entry_px=o["entry_px"],
            exit_ts=now, exit_px=px, qty=o["qty"], gross_ret=gross, net_ret=net, fees=o["fee"] + fee,
            ideal_ret=q.mid / o["level"] - 1, note=f"slip={o['entry_px'] / o['level'] - 1:.6f}",
        )
        self.last_prices[inst] = q.mid
        self._save()
        self._event(f"venta {inst.split('-')[0]} a {px:.6g}: {net:+.2%} neto", now, notify=True)

    def prices(self) -> dict[str, float]:
        out = {}
        for inst in self.account.positions:
            q = self.state.quote(inst)
            if q is not None:
                out[inst] = q.mid
            elif inst in self.last_prices:
                out[inst] = self.last_prices[inst]
        return out

    # --- panel ----------------------------------------------------------------
    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        closed = [t for t in trips if t["status"] == "closed"]
        slips = []
        for t in closed:
            note = t.get("note") or ""
            if note.startswith("slip="):
                slips.append(float(note[5:]))
        avg_slip = sum(slips) / len(slips) if slips else None
        stats = trade_stats([t["net_ret"] for t in reversed(closed)])
        created = self.ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (NAME,)).fetchone()
        days = (now - float(created["created_ts"])) / 86400 if created else 0.0
        account_ret = self.account.equity(self.prices()) / self.account.start_capital - 1
        return {
            "title": "⚡ Ruptura de volatilidad",
            "subtitle": "BTC y ETH · compra si el precio rompe apertura + 0,6 × rango de ayer · cierra a las 00:00 UTC",
            "trades": stats,
            "avg_slippage": avg_slip,
            "plan": self.plan,
            "open": self.open,
            "round_trips": trips[:30],
            "criteria": [
                {"label": f"≥ {MIN_DAYS} días funcionando", "ok": days >= MIN_DAYS, "value": round(days, 1)},
                {"label": "Gana después de comisiones y funding", "ok": days >= 1 and account_ret > 0,
                 "value": account_ret},
                {"label": f"Deslizamiento medio de entrada ≤ {MAX_AVG_SLIPPAGE:.2%}",
                 "ok": avg_slip is not None and avg_slip <= MAX_AVG_SLIPPAGE, "value": avg_slip},
            ],
        }


__all__ = ["BreakoutStrategy", "compute_plan", "utc_midnight"]
