"""Estrategia de la "hora mágica": largo en perpetuos de 21:00 a 23:00 UTC.

Base: estacionalidad intradía publicada (Quantpedia, Padysak y Vojtko 2022) y verificada fuera de muestra
en 2023-2025 con datos de Binance (ver research/RESULTS.md). Solo es viable con comisión de maker (~0,02%),
así que se opera con órdenes límite post-only. La simulación es conservadora:

- Una orden límite de compra solo se considera ejecutada si una operación posterior imprime POR DEBAJO de su
  precio (y la de venta, POR ENCIMA). Imprimir justo a nuestro precio no cuenta: no sabemos nuestra posición en
  la cola.
- Si no hay ejecución en la ventana de entrada (15 min), ese día se registra como "missed" (con lo que habría
  ganado la versión ideal, para medir cuánto cuesta la ejecución real).
- Si la venta límite no se ejecuta en 10 min, se cierra a mercado (al bid) pagando comisión de taker.

Entre las 21:00 y las 23:00 UTC no hay liquidación de funding (OKX liquida a las 00, 08 y 16 UTC).
"""

from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Callable

from ..ledger import Ledger
from ..market import MarketState, Trade

log = logging.getLogger(__name__)

NAME = "night_hour"


def utc_midnight(ts: float) -> float:
    d = datetime.fromtimestamp(ts, timezone.utc)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()


def utc_day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


@dataclass
class SimOrder:
    side: str  # "buy" | "sell"
    px: float
    qty: float
    placed_ts: float

    def fills_on(self, t: Trade) -> bool:
        if t.ts < self.placed_ts:
            return False
        return t.px < self.px if self.side == "buy" else t.px > self.px


@dataclass
class Leg:
    inst: str
    day: str
    phase: str  # entering | holding | exiting | missed | done
    entry_deadline: float
    exit_start: float
    exit_deadline: float
    order: dict | None = None
    qty: float = 0.0
    entry_px: float = 0.0
    entry_ts: float = 0.0
    entry_fee: float = 0.0
    ideal_entry: float | None = None
    ideal_exit: float | None = None
    reprices: int = 0

    def sim_order(self) -> SimOrder | None:
        return SimOrder(**self.order) if self.order else None


@dataclass(frozen=True)
class NightHourConfig:
    entry_hour: int = 21
    exit_hour: int = 23
    entry_window: int = 15 * 60
    exit_window: int = 10 * 60
    reprice_secs: int = 60
    max_quote_age: float = 5.0


class NightHourStrategy:
    def __init__(
        self,
        ledger: Ledger,
        state: MarketState,
        instruments: tuple[str, ...],
        capital: float,
        maker_fee: float,
        taker_fee: float,
        config: NightHourConfig = NightHourConfig(),
        notify: Callable[[str], None] | None = None,
    ):
        self.ledger = ledger
        self.state = state
        self.instruments = instruments
        self.maker_fee = maker_fee
        self.taker_fee = taker_fee
        self.cfg = config
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.legs: dict[str, Leg] = {
            inst: Leg(**d) for inst, d in (ledger.kv_get(f"{NAME}.legs", {}) or {}).items()
        }
        state.subscribe_trades(self.on_trade)

    # --- persistencia --------------------------------------------------------
    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.legs", {i: asdict(l) for i, l in self.legs.items()})
        self.ledger.save_account(self.account)

    def _event(self, msg: str, level: str = "info", ts: float | None = None, notify: bool = False) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event(level, NAME, msg, ts)
        if notify:
            self.notify(f"🌙 {msg}")

    # --- ciclo principal (llamar ~1 vez por segundo) -----------------------
    def tick(self, now: float | None = None) -> None:
        now = now or time.time()
        for inst in self.instruments:
            self._tick_inst(inst, now)

    def _budget(self) -> float:
        busy = sum(1 for l in self.legs.values() if l.phase in ("entering", "holding", "exiting"))
        free_slots = max(1, len(self.instruments) - busy)
        # el efectivo comprometido en órdenes de compra pendientes no está disponible
        reserved = sum(
            l.order["px"] * l.order["qty"] * (1 + self.maker_fee)
            for l in self.legs.values()
            if l.phase == "entering" and l.order
        )
        return max(0.0, self.account.cash - reserved) / free_slots

    def _tick_inst(self, inst: str, now: float) -> None:
        cfg = self.cfg
        midnight = utc_midnight(now)
        entry_start = midnight + cfg.entry_hour * 3600
        q = self.state.quote(inst, max_age=cfg.max_quote_age, now=now)
        leg = self.legs.get(inst)
        today = utc_day(now)

        # Nueva pierna: dentro de la ventana de entrada y sin haber operado hoy
        if (leg is None or leg.phase == "done") and (leg is None or leg.day != today):
            if entry_start <= now < entry_start + cfg.entry_window and q is not None:
                budget = self._budget()
                if budget < 1.0:
                    return
                exit_start = midnight + cfg.exit_hour * 3600
                order = SimOrder("buy", q.bid, budget / q.bid / (1 + self.maker_fee), now)
                leg = Leg(
                    inst, today, "entering", entry_start + cfg.entry_window, exit_start, exit_start + cfg.exit_window,
                    order=asdict(order), ideal_entry=q.mid,
                )
                self.legs[inst] = leg
                self._event(f"{inst}: orden límite de compra {order.qty:.6f} @ {order.px}", ts=now)
                self._save()
            return
        if leg is None:
            return

        if leg.phase == "entering":
            if now >= leg.entry_deadline:
                leg.phase, leg.order = "missed", None
                self._event(f"{inst}: compra sin ejecutar en la ventana; día perdido", "warn", now, notify=True)
                self._save()
            elif q is not None:
                o = leg.sim_order()
                if now - o.placed_ts >= cfg.reprice_secs and q.bid > o.px:
                    o.px, o.placed_ts = q.bid, now
                    o.qty = (o.qty * leg.order["px"]) / q.bid  # mismo nominal
                    leg.order, leg.reprices = asdict(o), leg.reprices + 1
                    self._save()

        elif leg.phase == "holding":
            if now >= leg.exit_start and q is not None:
                order = SimOrder("sell", q.ask, leg.qty, now)
                leg.order, leg.phase, leg.ideal_exit = asdict(order), "exiting", q.mid
                self._event(f"{inst}: orden límite de venta @ {order.px}", ts=now)
                self._save()

        elif leg.phase == "exiting":
            if now >= leg.exit_deadline:
                if q is not None:
                    self._close(leg, q.bid, now, liquidity="taker")
            elif q is not None:
                o = leg.sim_order()
                if now - o.placed_ts >= cfg.reprice_secs and q.ask < o.px:
                    o.px, o.placed_ts = q.ask, now
                    leg.order, leg.reprices = asdict(o), leg.reprices + 1
                    self._save()

        elif leg.phase == "missed":
            if now >= leg.exit_start:
                ideal_exit = q.mid if q else None
                ideal = (ideal_exit / leg.ideal_entry - 1) if (ideal_exit and leg.ideal_entry) else None
                self.ledger.record_round_trip(
                    strategy=NAME, inst=inst, day=leg.day, status="missed", ideal_ret=ideal,
                    note="compra límite no ejecutada",
                )
                leg.phase = "done"
                self._save()

    # --- ejecuciones -----------------------------------------------------------
    def on_trade(self, t: Trade) -> None:
        leg = self.legs.get(t.inst)
        if leg is None or leg.order is None or leg.phase not in ("entering", "exiting"):
            return
        o = leg.sim_order()
        if not o.fills_on(t):
            return
        if leg.phase == "entering":
            fee = self.account.apply_fill("buy", t.inst, o.qty, o.px, self.maker_fee)
            self.ledger.record_fill(NAME, t.inst, "buy", o.qty, o.px, fee, "maker", t.ts, f"reprecios={leg.reprices}")
            leg.qty, leg.entry_px, leg.entry_ts, leg.entry_fee = o.qty, o.px, t.ts, fee
            leg.phase, leg.order = "holding", None
            self._event(f"{t.inst}: comprado {o.qty:.6f} @ {o.px}", ts=t.ts, notify=True)
            self._save()
        else:
            self._close(leg, o.px, t.ts, liquidity="maker")

    def _close(self, leg: Leg, px: float, ts: float, liquidity: str) -> None:
        fee_rate = self.maker_fee if liquidity == "maker" else self.taker_fee
        fee = self.account.apply_fill("sell", leg.inst, leg.qty, px, fee_rate)
        self.ledger.record_fill(NAME, leg.inst, "sell", leg.qty, px, fee, liquidity, ts)
        cost = leg.qty * leg.entry_px + leg.entry_fee
        proceeds = leg.qty * px - fee
        net = proceeds / cost - 1
        gross = px / leg.entry_px - 1
        ideal = (leg.ideal_exit / leg.ideal_entry - 1) if (leg.ideal_exit and leg.ideal_entry) else None
        self.ledger.record_round_trip(
            strategy=NAME, inst=leg.inst, day=leg.day, status="closed", entry_ts=leg.entry_ts, exit_ts=ts,
            entry_px=leg.entry_px, exit_px=px, qty=leg.qty, gross_ret=gross, net_ret=net, fees=leg.entry_fee + fee,
            ideal_ret=ideal, note=f"salida {liquidity}",
        )
        leg.phase, leg.order = "done", None
        self._event(
            f"{leg.inst}: vendido @ {px} ({liquidity}) → neto {net * 100:+.3f}% (ideal {ideal * 100 if ideal is not None else float('nan'):+.3f}%)",
            ts=ts, notify=True,
        )
        self._save()

    # --- panel -----------------------------------------------------------
    def prices(self) -> dict[str, float]:
        out = {}
        for inst in self.instruments:
            q = self.state.quote(inst)
            if q:
                out[inst] = q.mid
        return out
