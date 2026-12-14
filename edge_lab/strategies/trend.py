"""Cartera de tendencia multi-activo con control de volatilidad (contado, solo largos).

Misma lógica que el backtest de research/multi_asset_trend.py:
- puntuación de tendencia por moneda = media de (cierre > media móvil de 20, 50, 100 y 200 días)
- peso = puntuación × (volatilidad objetivo / volatilidad de 60 días) / nº de monedas disponibles
- filtro de régimen: si BTC está por debajo de su media de 200 días, peso 0 en altcoins
- sin apalancamiento: si la suma de pesos supera 1, se normaliza
- rebalanceo semanal (lunes) o si algún peso se desvía más de 10 puntos
"""

from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timezone
from typing import Callable

import pandas as pd

from ..ledger import Ledger
from ..okx import OkxRest

log = logging.getLogger(__name__)

NAME = "trend"
LOOKBACKS = (20, 50, 100, 200)
MIN_HISTORY = 200


def target_weights(
    closes: pd.DataFrame,
    lookbacks: tuple[int, ...] = LOOKBACKS,
    vol_target: float = 0.5,
    regime_asset: str | None = "BTC",
) -> pd.Series:
    """Pesos objetivo para el último día de `closes` (índice diario, columnas = monedas)."""
    closes = closes.sort_index()
    last = closes.iloc[-1]
    history = closes.notna().sum()
    avail = last.notna() & (history >= MIN_HISTORY)
    score = sum((closes > closes.rolling(n).mean()).astype(float) for n in lookbacks) / len(lookbacks)
    vol = closes.pct_change(fill_method=None).rolling(60).std() * math.sqrt(365)
    w = (score.iloc[-1] * (vol_target / vol.iloc[-1])).where(avail, 0.0).fillna(0.0)
    n = max(int(avail.sum()), 1)
    w = w / n
    if regime_asset and regime_asset in closes:
        btc = closes[regime_asset]
        if not (btc.iloc[-1] > btc.rolling(200).mean().iloc[-1]):
            w[[c for c in w.index if c != regime_asset]] = 0.0
    total = w.sum()
    if total > 1:
        w = w / total
    return w.clip(lower=0.0)


class TrendStrategy:
    def __init__(
        self,
        ledger: Ledger,
        rest: OkxRest,
        universe: tuple[str, ...],
        capital: float,
        fee: float,
        notify: Callable[[str], None] | None = None,
        rebalance_weekday: int = 0,
        drift_band: float = 0.10,
        min_trade: float = 1.0,
    ):
        self.ledger = ledger
        self.rest = rest
        self.universe = universe
        self.fee = fee
        self.notify = notify or (lambda msg: None)
        self.rebalance_weekday = rebalance_weekday
        self.drift_band = drift_band
        self.min_trade = min_trade
        self.account = ledger.account(NAME, capital)
        self.last_prices: dict[str, float] = ledger.kv_get(f"{NAME}.prices", {}) or {}

    @staticmethod
    def inst(coin: str) -> str:
        return f"{coin}-USDT"

    async def load_closes(self, days: int = 260) -> pd.DataFrame:
        cols = {}
        for coin in self.universe:
            rows = await self.rest.daily_closes(self.inst(coin), days)
            if rows:
                cols[coin] = pd.Series({pd.Timestamp(ts, unit="ms"): px for ts, px in rows})
        return pd.DataFrame(cols).sort_index()

    def current_weights(self, prices: dict[str, float]) -> pd.Series:
        eq = self.account.equity(prices)
        w = {c: self.account.positions.get(self.inst(c), 0.0) * prices.get(self.inst(c), 0.0) / eq for c in self.universe}
        return pd.Series(w)

    async def run_daily(self, now: float | None = None, force: bool = False) -> dict:
        """Calcula pesos con las velas diarias cerradas y rebalancea si toca."""
        now = now or time.time()
        closes = await self.load_closes()
        targets = target_weights(closes)
        prices: dict[str, float] = {}
        quotes = {}
        for coin in self.universe:
            q = await self.rest.quote(self.inst(coin))
            quotes[coin] = q
            prices[self.inst(coin)] = q.mid
        self.last_prices = prices
        self.ledger.kv_set(f"{NAME}.prices", prices)
        current = self.current_weights(prices)
        drift = float((targets.reindex(current.index).fillna(0) - current).abs().max())
        weekday = datetime.fromtimestamp(now, timezone.utc).weekday()
        do_rebalance = force or weekday == self.rebalance_weekday or drift > self.drift_band
        snapshot = {
            "ts": now,
            "targets": {k: round(float(v), 4) for k, v in targets.items() if v > 0},
            "cash_target": round(1 - float(targets.sum()), 4),
            "drift": round(drift, 4),
            "last_close_day": str(closes.index[-1].date()),
            "rebalanced": False,
        }
        if do_rebalance:
            self._rebalance(targets, quotes, prices, now)
            snapshot["rebalanced"] = True
        self.ledger.kv_set(f"{NAME}.last_run", snapshot)
        self.ledger.save_account(self.account)
        return snapshot

    def _rebalance(self, targets: pd.Series, quotes: dict, prices: dict[str, float], now: float) -> None:
        equity = self.account.equity(prices)
        trades = []
        # primero ventas (liberan efectivo), luego compras
        for phase in ("sell", "buy"):
            for coin in self.universe:
                inst = self.inst(coin)
                q = quotes[coin]
                held_val = self.account.positions.get(inst, 0.0) * q.mid
                diff = float(targets.get(coin, 0.0)) * equity - held_val
                if abs(diff) < self.min_trade:
                    continue
                if phase == "sell" and diff < 0:
                    qty = min(-diff / q.bid, self.account.positions.get(inst, 0.0))
                    if qty * q.bid < self.min_trade:
                        continue
                    fee = self.account.apply_fill("sell", inst, qty, q.bid, self.fee)
                    self.ledger.record_fill(NAME, inst, "sell", qty, q.bid, fee, "taker", now, "rebalanceo")
                    trades.append(f"vende {coin} {qty * q.bid:.2f}$")
                elif phase == "buy" and diff > 0:
                    spend = min(diff, self.account.cash / (1 + self.fee))
                    if spend < self.min_trade:
                        continue
                    qty = spend / q.ask
                    fee = self.account.apply_fill("buy", inst, qty, q.ask, self.fee)
                    self.ledger.record_fill(NAME, inst, "buy", qty, q.ask, fee, "taker", now, "rebalanceo")
                    trades.append(f"compra {coin} {spend:.2f}$")
        msg = "rebalanceo: " + (", ".join(trades) if trades else "sin cambios")
        if not targets.sum():
            msg += " (todo en efectivo: mercado bajista según el filtro)"
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, now)
        if trades:
            self.notify(f"📈 {msg}")

    def prices(self) -> dict[str, float]:
        return self.last_prices
