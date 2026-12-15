"""Bot de rejilla (grid) en ETH-USDT al contado en OKX, para compararlo con el proveedor de liquidez.

Cómo funciona: se reparte el rango ±20 % alrededor del precio en 20 escalones (~1,8 % entre uno y otro). Por
debajo del precio hay órdenes de compra y por encima, de venta. Cada compra ejecutada pone una venta un escalón
más arriba, y cada venta, una compra un escalón más abajo: se gana un escalón (~1,8 %) menos dos comisiones de
maker (0,08 % + 0,08 %) cada vez que el precio sube y baja entre dos escalones.

Es casi lo mismo que ser proveedor de liquidez con rango ±20 % (lp_wide): gana en mercados laterales y pierde
cuando el precio se va en una dirección. Por eso se usa el mismo rango y la misma regla de recolocación
(1 h seguida fuera del rango), para compararlos en igualdad de condiciones.

Simulación conservadora: una orden límite solo se ejecuta si una operación real imprime a un precio PEOR que el
suyo (la atraviesa). La recolocación cierra o abre lo necesario a mercado (comisión de taker).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

from ..ledger import Ledger
from ..market import MarketState, Trade
from ..metrics import trade_stats
from .common import utc_day

log = logging.getLogger(__name__)

NAME = "grid"
MIN_DAYS = 60


@dataclass(frozen=True)
class GridConfig:
    inst: str = "ETH-USDT"
    width: float = 0.20
    levels: int = 20
    rebalance_after: float = 3600.0
    max_quote_age: float = 10.0


def grid_prices(p: float, width: float, levels: int) -> list[float]:
    lo, hi = p / (1 + width), p * (1 + width)
    r = (hi / lo) ** (1 / levels)
    return [lo * r**i for i in range(levels + 1)]


class GridStrategy:
    def __init__(self, ledger: Ledger, market: MarketState, capital: float, maker_fee: float, taker_fee: float,
                 cfg: GridConfig = GridConfig(), notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.market = market
        self.cfg = cfg
        self.maker_fee = maker_fee
        self.taker_fee = taker_fee
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        # {"prices": [...], "qty": ETH por escalón, "orders": {"i": {"side", "entry"}}, "out_since", "rebuilds"}
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.last_px: float | None = None
        market.subscribe_trades(self.on_trade)

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)

    # --- montaje de la rejilla ---------------------------------------------------------
    def _build(self, q, now: float) -> None:
        p = q.mid
        prices = grid_prices(p, self.cfg.width, self.cfg.levels)
        equity = self.account.equity({self.cfg.inst: p})
        qty = equity / (self.cfg.levels * p)  # tamaño por escalón, en ETH
        above = [i for i, lp in enumerate(prices) if lp > p * 1.0005]
        below = [i for i, lp in enumerate(prices) if lp < p / 1.0005]
        want_eth = qty * len(above)
        have = self.account.positions.get(self.cfg.inst, 0.0)
        diff = want_eth - have
        if abs(diff) * p > 0.5:
            side, px = ("buy", q.ask) if diff > 0 else ("sell", q.bid)
            fee = self.account.apply_fill(side, self.cfg.inst, abs(diff), px, self.taker_fee)
            self.ledger.record_fill(NAME, self.cfg.inst, side, abs(diff), px, fee, "taker", now, note="montaje")
        orders = {str(i): {"side": "sell", "entry": None} for i in above}
        orders.update({str(i): {"side": "buy", "entry": None} for i in below})
        self.st.update(prices=prices, qty=qty, orders=orders, out_since=None,
                       rebuilds=self.st.get("rebuilds", -1) + 1, built_px=p)
        self._save()
        self._event(f"rejilla montada en {prices[0]:.0f}-{prices[-1]:.0f} ({self.cfg.levels} escalones, "
                    f"{qty:.5f} ETH cada uno)", now)

    def tick(self, now: float) -> None:
        q = self.market.quote(self.cfg.inst, max_age=self.cfg.max_quote_age, now=now)
        if q is None:
            return
        self.last_px = q.mid
        if not self.st.get("prices"):
            self._build(q, now)
            return
        lo, hi = self.st["prices"][0], self.st["prices"][-1]
        if lo <= q.mid <= hi:
            if self.st.get("out_since"):
                self.st["out_since"] = None
                self._save()
            return
        if not self.st.get("out_since"):
            self.st["out_since"] = now
            self._save()
        elif now - self.st["out_since"] >= self.cfg.rebalance_after:
            self._event("el precio lleva 1 h fuera del rango: se recoloca la rejilla", now)
            self._build(q, now)

    # --- ejecuciones -------------------------------------------------------------------
    def on_trade(self, t: Trade) -> None:
        if t.inst != self.cfg.inst or not self.st.get("orders"):
            return
        prices, qty, orders = self.st["prices"], self.st["qty"], self.st["orders"]
        changed = False
        for key in sorted(orders, key=int):
            o = orders.get(key)
            if o is None:
                continue
            i = int(key)
            px = prices[i]
            if o["side"] == "buy" and t.px < px and self.account.cash >= qty * px * (1 + self.maker_fee):
                fee = self.account.apply_fill("buy", self.cfg.inst, qty, px, self.maker_fee)
                self.ledger.record_fill(NAME, self.cfg.inst, "buy", qty, px, fee, "maker", t.ts, note=f"escalón {i}")
                del orders[key]
                if i + 1 < len(prices):
                    orders[str(i + 1)] = {"side": "sell", "entry": px, "entry_ts": t.ts}
                changed = True
            elif o["side"] == "sell" and t.px > px and self.account.positions.get(self.cfg.inst, 0.0) >= qty * 0.999:
                sold = min(qty, self.account.positions.get(self.cfg.inst, 0.0))
                fee = self.account.apply_fill("sell", self.cfg.inst, sold, px, self.maker_fee)
                self.ledger.record_fill(NAME, self.cfg.inst, "sell", sold, px, fee, "maker", t.ts, note=f"escalón {i}")
                del orders[key]
                if i - 1 >= 0:
                    orders[str(i - 1)] = {"side": "buy", "entry": None}
                if o.get("entry"):
                    gross = px / o["entry"] - 1
                    self.ledger.record_round_trip(
                        strategy=NAME, inst=self.cfg.inst, day=utc_day(t.ts), status="closed", entry_ts=o.get("entry_ts"),
                        entry_px=o["entry"], exit_ts=t.ts, exit_px=px, qty=qty, gross_ret=gross,
                        net_ret=gross - self.maker_fee * (1 + px / o["entry"]), fees=None, ideal_ret=None,
                        note=f"escalón {i - 1}→{i}",
                    )
                changed = True
        if changed:
            self._save()

    def prices(self) -> dict[str, float]:
        q = self.market.quote(self.cfg.inst)
        if q is not None:
            return {self.cfg.inst: q.mid}
        return {self.cfg.inst: self.last_px} if self.last_px else {}

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        created = self.ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (NAME,)).fetchone()
        days = (now - float(created["created_ts"])) / 86400 if created else 0.0
        prices = self.prices()
        equity = self.account.equity(prices) if prices else self.account.start_capital
        orders = self.st.get("orders") or {}
        px = prices.get(self.cfg.inst)
        return {
            "title": "📊 Rejilla (grid) ETH",
            "subtitle": f"OKX contado · rango ±{self.cfg.width:.0%} en {self.cfg.levels} escalones · "
                        "se compara con la liquidez ±20 %",
            "trades": stats,
            "range": [self.st["prices"][0], self.st["prices"][-1]] if self.st.get("prices") else None,
            "price": px,
            "open_buys": sum(1 for o in orders.values() if o["side"] == "buy"),
            "open_sells": sum(1 for o in orders.values() if o["side"] == "sell"),
            "rebuilds": max(self.st.get("rebuilds", 0), 0),
            "round_trips": trips[:20],
            "criteria": [
                {"label": f"≥ {MIN_DAYS} días funcionando", "ok": days >= MIN_DAYS, "value": round(days, 1)},
                {"label": "Gana después de comisiones", "ok": days >= 1 and equity > self.account.start_capital,
                 "value": equity / self.account.start_capital - 1},
                {"label": "Gana más que la liquidez ±20 % en el mismo periodo",
                 "ok": None, "value": None, "compare": "lp_wide"},
            ],
        }
