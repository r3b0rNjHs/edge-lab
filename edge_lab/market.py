"""Estado de mercado compartido en memoria: mejores precios y flujo de operaciones."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable


@dataclass(frozen=True)
class Quote:
    inst: str
    bid: float
    ask: float
    bid_sz: float
    ask_sz: float
    ts: float  # segundos epoch

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2


@dataclass(frozen=True)
class Trade:
    inst: str
    px: float
    sz: float
    side: str  # lado del agresor: "buy" o "sell"
    ts: float
    trade_id: str = ""


@dataclass(frozen=True)
class Liquidation:
    inst: str
    side: str
    pos_side: str
    px: float
    sz: float
    ts: float


@dataclass(frozen=True)
class Funding:
    inst: str
    rate: float
    next_ts: float
    ts: float


@dataclass
class MarketState:
    quotes: dict[str, Quote] = field(default_factory=dict)
    funding: dict[str, Funding] = field(default_factory=dict)
    last_message_ts: float = 0.0
    messages: int = 0
    connected: bool = False
    # retraso entre la hora de la operación en el exchange y su llegada aquí (segundos), últimas 5.000
    trade_lags: deque = field(default_factory=lambda: deque(maxlen=5000))  # solo OKX
    venue_lags: dict = field(default_factory=dict)  # lo mismo, por exchange ("OKX", "HL", "KRAKEN"…)
    last_trade_ts: dict = field(default_factory=dict)  # hora de la última operación real de cada instrumento
    venue_status: dict = field(default_factory=dict)  # estado que anuncia cada exchange ("online", "maintenance"…)
    # suma de tamaños en los 5 primeros niveles de cada lado (canal books5 de OKX, monedas del escáner): inst → (bid5, ask5, ts)
    depth5: dict = field(default_factory=dict)
    _trade_listeners: list[Callable[[Trade], None]] = field(default_factory=list)
    _quote_listeners: list[Callable[[Quote], None]] = field(default_factory=list)
    _liq_listeners: list[Callable[[Liquidation], None]] = field(default_factory=list)
    _funding_listeners: list[Callable[[Funding], None]] = field(default_factory=list)

    def subscribe_trades(self, fn: Callable[[Trade], None]) -> None:
        self._trade_listeners.append(fn)

    def subscribe_quotes(self, fn: Callable[[Quote], None]) -> None:
        self._quote_listeners.append(fn)

    def subscribe_liquidations(self, fn: Callable[[Liquidation], None]) -> None:
        self._liq_listeners.append(fn)

    def subscribe_funding(self, fn: Callable[[Funding], None]) -> None:
        self._funding_listeners.append(fn)

    def _touch(self) -> None:
        self.last_message_ts = time.time()
        self.messages += 1

    def on_quote(self, q: Quote) -> None:
        self._touch()
        self.quotes[q.inst] = q
        for fn in self._quote_listeners:
            fn(q)

    def recent_lag(self, venue: str, n: int = 5) -> float | None:
        """Retraso actual con el que llegan los datos de un exchange: mediana de los n últimos (llegada − hora de la bolsa)."""
        lags = self.venue_lags.get(venue)
        if not lags:
            return None
        last = sorted(list(lags)[-n:])
        return last[len(last) // 2]

    def on_trade(self, t: Trade) -> None:
        self._touch()
        if t.ts > self.last_trade_ts.get(t.inst, 0.0):
            self.last_trade_ts[t.inst] = t.ts
        lag = self.last_message_ts - t.ts
        if -1 < lag < 60:
            venue = t.inst.split(":", 1)[0] if ":" in t.inst else "OKX"
            if venue == "OKX":
                self.trade_lags.append(lag)
            self.venue_lags.setdefault(venue, deque(maxlen=2000)).append(lag)
        for fn in self._trade_listeners:
            fn(t)

    def on_liquidation(self, liq: Liquidation) -> None:
        self._touch()
        for fn in self._liq_listeners:
            fn(liq)

    def on_funding(self, f: Funding) -> None:
        self._touch()
        self.funding[f.inst] = f
        for fn in self._funding_listeners:
            fn(f)

    def quote(self, inst: str, max_age: float | None = None, now: float | None = None) -> Quote | None:
        q = self.quotes.get(inst)
        if q is None:
            return None
        if max_age is not None and (now if now is not None else time.time()) - q.ts > max_age:
            return None
        return q
