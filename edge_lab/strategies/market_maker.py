"""Experimento de microtransacciones: creador de mercado (market making) en papel.

Idea: poner a la vez una orden de compra en el mejor precio de compra (bid) y otra de venta en el mejor precio
de venta (ask). Si se ejecutan las dos, se gana la diferencia (el spread) menos dos comisiones de maker
(0,02 % + 0,02 %). Solo tiene sentido en contratos donde el spread supera ese 0,04 %: monedas medianas con
el precio "atascado" en el tamaño mínimo de salto (tick), como ADA, WLD o PI en OKX.

El riesgo es la "selección adversa": te compran cuando el precio va a bajar y te venden cuando va a subir.
Por eso este experimento no se puede probar con datos históricos y se mide en vivo.

Simulación conservadora (modelo de cola):

- Al poner la orden nos colocamos al FINAL de la cola de ese precio (detrás de todo lo que ya había).
- Solo nos ejecutan si (a) una operación imprime a un precio PEOR que el nuestro, o (b) se negocia a nuestro
  precio, del lado contrario, más volumen que toda la cola que teníamos delante más nuestro tamaño.
- Las cancelaciones de otros no nos adelantan en la cola (en la realidad sí: aquí somos pesimistas).
- Inventario máximo: un lote. Con inventario solo se pone la orden que lo cierra. Si no se cierra en
  3 minutos, o el precio se mueve 0,3 % en contra, se cierra a mercado pagando comisión de taker.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

from ..ledger import Ledger
from ..market import MarketState, Trade
from ..metrics import trade_stats
from .common import FundingSettler, utc_day

log = logging.getLogger(__name__)

NAME = "market_maker"

# Reglas de éxito fijadas antes de ver resultados (README)
MIN_DAYS = 30
MIN_TRIPS = 200


@dataclass(frozen=True)
class MMConfig:
    min_spread_bp: float = 4.5  # por debajo, las dos comisiones de maker (4 pb) se comen el spread
    max_hold_secs: float = 180.0
    stop_bp: float = 30.0
    lot_fraction: float = 0.9  # parte del capital de cada moneda que se usa por lote (sin apalancamiento)
    max_quote_age: float = 5.0
    kill_drawdown: float = 0.20  # si la cuenta cae un 20 %, deja de operar


@dataclass
class MMOrder:
    side: str  # buy | sell
    px: float
    qty: float  # en moneda
    placed_ts: float
    queue: float  # contratos por delante al colocarla
    traded: float = 0.0  # contratos negociados a nuestro precio desde entonces


def _same(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(abs(a), abs(b), 1e-12)


class MarketMakerStrategy:
    def __init__(self, ledger: Ledger, state: MarketState, instruments: tuple[str, ...], capital: float,
                 maker_fee: float, taker_fee: float, config: MMConfig = MMConfig(),
                 notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.state = state
        self.instruments = instruments
        self.maker_fee = maker_fee
        self.taker_fee = taker_fee
        self.cfg = config
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.account.allow_short = True
        self.funding = FundingSettler(ledger, state, self.account, NAME)
        self.ct_val: dict[str, float] = {}  # tamaño de contrato; sin dato se usa 1 (sobrestima nuestra cola)
        self.orders: dict[str, dict[str, MMOrder]] = {i: {} for i in instruments}
        self.inv: dict = ledger.kv_get(f"{NAME}.inv", {}) or {}  # inst -> datos de la entrada
        self.counters: dict = ledger.kv_get(f"{NAME}.counters", {}) or {}
        if ledger.kv_get(f"{NAME}.halt_fix") is None:
            # Corrección única (14-12-2026): un fallo valoraba la cuenta sin precios al reiniciar y la detenía
            # con una "caída" falsa. Se quita esa parada y cualquier punto de equity imposible.
            ledger.kv_set(f"{NAME}.halted", False)
            with ledger.conn:
                ledger.conn.execute("DELETE FROM equity WHERE strategy=? AND equity < ?", (NAME, capital * 0.5))
                ledger.forget_equity(NAME)
            ledger.kv_set(f"{NAME}.halt_fix", True)
        self.halted = bool(ledger.kv_get(f"{NAME}.halted", False))
        self.last_prices: dict[str, float] = {}
        self._dirty = False
        state.subscribe_trades(self.on_trade)

    # --- utilidades ------------------------------------------------------------
    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.inv", self.inv)
        self.ledger.kv_set(f"{NAME}.counters", self.counters)
        self.ledger.save_account(self.account)
        self._dirty = False

    def _event(self, msg: str, ts: float | None = None, notify: bool = False, level: str = "info") -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event(level, NAME, msg, ts)
        if notify:
            self.notify(f"🔁 {msg}")

    def _count(self, key: str, n: float = 1) -> None:
        self.counters[key] = self.counters.get(key, 0) + n

    def _contracts(self, inst: str, qty: float) -> float:
        return qty / self.ct_val.get(inst, 1.0)

    def _lot(self, inst: str, mid: float) -> float:
        per_inst = self.account.start_capital / len(self.instruments)
        return per_inst * self.cfg.lot_fraction / mid

    # --- bucle de 1 s ------------------------------------------------------------
    def tick(self, now: float) -> None:
        self.funding.check(now)
        if not self.halted:
            self._check_kill(now)
        for inst in self.instruments:
            q = self.state.quote(inst, max_age=self.cfg.max_quote_age, now=now)
            if q is None or q.bid <= 0 or q.ask <= q.bid:
                self.orders[inst].clear()  # sin datos fiables no se cotiza
                continue
            self.last_prices[inst] = q.mid
            pos = self.account.positions.get(inst, 0.0)
            spread_bp = (q.ask - q.bid) / q.mid * 1e4
            if pos == 0:
                if self.halted or spread_bp < self.cfg.min_spread_bp:
                    self.orders[inst].clear()
                    continue
                self._count(f"quoted_secs.{inst}")
                lot = self._lot(inst, q.mid)
                self._maintain(inst, "buy", q.bid, q.bid_sz, lot, q, now)
                self._maintain(inst, "sell", q.ask, q.ask_sz, lot, q, now)
            else:
                inv = self.inv.get(inst)
                closing = "sell" if pos > 0 else "buy"
                self.orders[inst].pop("buy" if pos > 0 else "sell", None)
                held = now - (inv["entry_ts"] if inv else now)
                adverse = (q.bid < inv["entry_px"] * (1 - self.cfg.stop_bp / 1e4) if pos > 0
                           else q.ask > inv["entry_px"] * (1 + self.cfg.stop_bp / 1e4)) if inv else False
                if held > self.cfg.max_hold_secs or adverse or self.halted:
                    reason = "stop" if adverse else ("halt" if self.halted else "timeout")
                    self._taker_close(inst, q, now, reason)
                    continue
                px, sz = (q.ask, q.ask_sz) if closing == "sell" else (q.bid, q.bid_sz)
                self._maintain(inst, closing, px, sz, abs(pos), q, now)
        if self._dirty or int(now) % 60 == 0:
            self._save()

    def _maintain(self, inst: str, side: str, best_px: float, best_sz: float, qty: float, q, now: float) -> None:
        o = self.orders[inst].get(side)
        if o is not None:
            if _same(o.px, best_px):
                o.qty = qty
                return
            # El mejor precio ya no incluye nuestro nivel porque se vació: seguimos ahí, primeros de la cola.
            behind = best_px < o.px if side == "buy" else best_px > o.px
            other = q.ask if side == "buy" else q.bid
            if behind and (o.px < other if side == "buy" else o.px > other):
                o.queue = 0.0
                o.qty = qty
                return
        self.orders[inst][side] = MMOrder(side, best_px, qty, now, queue=best_sz)

    # --- ejecuciones -------------------------------------------------------------
    def on_trade(self, t: Trade) -> None:
        orders = self.orders.get(t.inst)
        if not orders:
            return
        for side, o in list(orders.items()):
            if t.ts < o.placed_ts:
                continue
            if side == "buy":
                through = t.px < o.px
                at = _same(t.px, o.px) and t.side == "sell"
            else:
                through = t.px > o.px
                at = _same(t.px, o.px) and t.side == "buy"
            if at:
                o.traded += t.sz
            if through or (at and o.traded >= o.queue + self._contracts(t.inst, o.qty)):
                orders.pop(side)
                self._fill(t.inst, o, t.ts)
                return

    def _fill(self, inst: str, o: MMOrder, ts: float) -> None:
        pos = self.account.positions.get(inst, 0.0)
        fee = self.account.apply_fill(o.side, inst, o.qty, o.px, self.maker_fee)
        self.ledger.record_fill(NAME, inst, o.side, o.qty, o.px, fee, "maker", ts)
        if pos == 0:
            q = self.state.quote(inst)
            spread = (q.ask - q.bid) / q.mid if q else None
            self.inv[inst] = {"side": "long" if o.side == "buy" else "short", "qty": o.qty, "entry_px": o.px,
                              "entry_ts": ts, "fee": fee, "spread": spread}
            self._count("opens")
            other = self.orders[inst].get("sell" if o.side == "buy" else "buy")
            if other is not None:
                other.qty = o.qty  # la orden contraria pasa a ser la que cierra
        else:
            self._close_trip(inst, o.px, ts, fee, "maker")
        self._dirty = True

    def _taker_close(self, inst: str, q, now: float, reason: str) -> None:
        pos = self.account.positions.get(inst, 0.0)
        side, px = ("sell", q.bid) if pos > 0 else ("buy", q.ask)
        self.orders[inst].clear()
        fee = self.account.apply_fill(side, inst, abs(pos), px, self.taker_fee)
        self.ledger.record_fill(NAME, inst, side, abs(pos), px, fee, "taker", now, note=reason)
        self._close_trip(inst, px, now, fee, f"taker-{reason}")
        self._count(f"taker.{reason}")
        self._dirty = True

    def _close_trip(self, inst: str, px: float, ts: float, fee: float, how: str) -> None:
        inv = self.inv.pop(inst, None)
        if inv is None:
            return
        sign = 1 if inv["side"] == "long" else -1
        notional = inv["qty"] * inv["entry_px"]
        gross = sign * (px / inv["entry_px"] - 1)
        net = (sign * inv["qty"] * (px - inv["entry_px"]) - inv["fee"] - fee) / notional
        self.ledger.record_round_trip(
            strategy=NAME, inst=inst, day=utc_day(ts), status="closed", entry_ts=inv["entry_ts"],
            entry_px=inv["entry_px"], exit_ts=ts, exit_px=px, qty=inv["qty"], gross_ret=gross, net_ret=net,
            fees=inv["fee"] + fee, ideal_ret=inv.get("spread"), note=f"{inv['side']} {how}",
        )
        self._count("trips")

    def _check_kill(self, now: float) -> None:
        prices = self.prices()
        if any(inst not in prices for inst in self.account.positions):
            return  # sin precio de alguna posición (p. ej. justo al arrancar) no se puede valorar la cuenta
        eq = self.account.equity(prices)
        if eq < self.account.start_capital * (1 - self.cfg.kill_drawdown):
            self.halted = True
            self.ledger.kv_set(f"{NAME}.halted", True)
            self._event(f"detenido: la cuenta ha caído un {1 - eq / self.account.start_capital:.0%}", now,
                        notify=True, level="error")

    def prices(self) -> dict[str, float]:
        out = {}
        for inst in self.account.positions:
            q = self.state.quote(inst)
            if q is not None:
                out[inst] = q.mid
            elif inst in self.last_prices:
                out[inst] = self.last_prices[inst]
        return out

    # --- panel -------------------------------------------------------------------
    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        maker_exits = sum(1 for t in trips if (t.get("note") or "").endswith("maker"))
        spreads = [t["ideal_ret"] for t in trips if t["ideal_ret"] is not None]
        gross = [t["gross_ret"] for t in trips]
        created = self.ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (NAME,)).fetchone()
        days = (now - float(created["created_ts"])) / 86400 if created else 0.0
        account_ret = self.account.equity(self.prices()) / self.account.start_capital - 1
        quoted = {i.split("-")[0]: round(self.counters.get(f"quoted_secs.{i}", 0) / 3600, 1) for i in self.instruments}
        by_inst = {}
        for i in self.instruments:
            r = [t["net_ret"] for t in trips if t["inst"] == i]
            by_inst[i.split("-")[0]] = {"n": len(r), "avg": sum(r) / len(r) if r else None}
        return {
            "title": "🔁 Microtransacciones (market making)",
            "subtitle": "Compra en el bid y vende en el ask de " + ", ".join(i.split("-")[0] for i in self.instruments)
                        + " · gana el spread si no le pillan a contrapié",
            "trades": stats,
            "avg_spread": sum(spreads) / len(spreads) if spreads else None,
            "avg_gross": sum(gross) / len(gross) if gross else None,
            "maker_exit_rate": maker_exits / len(trips) if trips else None,
            "quoted_hours": quoted,
            "by_inst": by_inst,
            "inventory": self.inv,
            "halted": self.halted,
            "round_trips": trips[:30],
            "criteria": [
                {"label": f"≥ {MIN_DAYS} días funcionando", "ok": days >= MIN_DAYS, "value": round(days, 1)},
                {"label": f"≥ {MIN_TRIPS} operaciones completas", "ok": len(trips) >= MIN_TRIPS, "value": len(trips)},
                {"label": "Gana después de comisiones", "ok": len(trips) > 0 and account_ret > 0, "value": account_ret},
            ],
        }


__all__ = ["MarketMakerStrategy", "MMConfig", "MMOrder"]
