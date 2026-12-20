"""v12: la v10 con freno de volatilidad (idea mm-v12-freno, RESULTS §55)."""
import asyncio

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.strategies.market_maker_v2 import MarketMakerV10, MarketMakerV12, SpreadScanner

T0 = 1_797_000_000.0  # múltiplo de 60
X = "A-USDT-SWAP"


class FakeRest:
    async def swap_specs(self):
        return {X: {"ct": 1.0, "tick": 0.01}}

    async def swap_tickers(self):
        return [{"inst": X, "bid": 100.0, "ask": 100.2, "vol_usd": 10e6}]


def setup(tmp_path):
    ledger, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    sc = SpreadScanner(ledger)
    asyncio.run(sc.scan(FakeRest(), T0))
    assert sc.selected == [X]
    v12 = MarketMakerV12(ledger, market, sc, 100.0, 0.0002, 0.0005)
    v10 = MarketMakerV10(ledger, market, sc, 100.0, 0.0002, 0.0005)
    market.on_quote(Quote(X, 100.0, 100.2, 1.0, 1.0, T0 + 5))
    return v12, v10


def calm(t0, n=31):
    return [(int(t0) - 60 * i, 100.5, 100.0) for i in range(1, n)]  # 0,5 % por minuto


def test_v12_needs_bars_and_stops_when_agitated(tmp_path):
    v12, v10 = setup(tmp_path)
    now = T0 + 5
    assert v12.name == "market_maker_v12" and v12.cfg.vol_brake_range == 0.03 and v12.cfg.size_by_active
    assert v10.braked(X, now) is None                     # la v10 no tiene freno
    v12.tick(now); v10.tick(now)
    assert not v12.orders.get(X) and v10.orders.get(X)    # sin velas, la v12 no abre
    assert v12.counters.get("brake_secs.sin-datos") == 1
    v12.seed_bars(X, calm(T0), now)
    v12.tick(now + 1)
    assert set(v12.orders[X]) == {"buy", "sell"}          # calma: cotiza como la v10
    # un minuto con rango del 3 % hace 20 min: frena; la vela del minuto en curso no cuenta
    v12.seed_bars(X, calm(T0) + [(int(T0) - 1200, 103.0, 100.0)], now + 2)
    assert v12.braked(X, now + 2) == "agitada"
    v12.tick(now + 2)
    assert not v12.orders.get(X) and v12.counters["brake_secs.agitada"] == 1
    v12.seed_bars(X, [(int(T0), 110.0, 100.0)], now + 3)
    assert v12.braked(X, T0 + 30) == "agitada"            # la de hace 20 min sigue dentro de la ventana
    # pasada la media hora, la vela agitada sale de la ventana
    v12.bars[X] = {int(T0) - 1200: (103.0, 100.0)}
    v12.bars_ts[X] = T0 - 1200 + 1800 + 60
    assert v12.braked(X, T0 - 1200 + 1800 + 60) is None
    # datos viejos (más de 3 min): no abre
    assert v12.braked(X, T0 - 1200 + 1800 + 60 + 181) == "sin-datos"
