"""v13: la v10 exigiendo spread ≥ 12 pb + 2·σ de 60 s (idea mm-sim-historia, RESULTS §98-§99)."""
import asyncio
import math

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.strategies.market_maker_v2 import MarketMakerV10, MarketMakerV13, SpreadScanner

T0 = 1_797_000_000.0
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
    v13 = MarketMakerV13(ledger, market, sc, 100.0, 0.0002, 0.0005)
    v10 = MarketMakerV10(ledger, market, sc, 100.0, 0.0002, 0.0005)
    return v13, v10, market


def feed(v13, v10, market, mids, t0):
    for k, m in enumerate(mids):
        t = t0 + k
        market.on_quote(Quote(X, m - 0.1, m + 0.1, 1.0, 1.0, t))
        v13.tick(t); v10.tick(t)
    return t0 + len(mids) - 1


def test_v13_config_and_needs_data(tmp_path):
    v13, v10, market = setup(tmp_path)
    assert v13.name == "market_maker_v13" and v13.cfg.vol_widen_k == 2.0 and v13.cfg.size_by_active
    t = feed(v13, v10, market, [100.1] * 5, T0 + 1)
    assert v13.too_narrow(X, 18.0, t) == "sin-datos-vol"      # menos de 30 s de datos: no abre
    assert v10.too_narrow(X, 18.0, t) is None and v10.orders.get(X)
    assert not v13.orders.get(X)


def test_v13_quiet_quotes_agitated_waits(tmp_path):
    v13, v10, market = setup(tmp_path)
    t = feed(v13, v10, market, [100.1] * 61, T0 + 1)          # quieta: σ = 0, exige 12 pb y hay ~18
    assert v13.vol_bp(X, t) == 0.0 and v13.orders.get(X)
    wild = [100.1 * (1.003 if k % 2 else 1.0) for k in range(61)]   # ±30 pb cada segundo: exige ~72 pb
    t = feed(v13, v10, market, wild, t + 1)
    assert v13.vol_bp(X, t) > 20 and v13.too_narrow(X, 18.0, t) == "spread-vol"
    assert not v13.orders.get(X) and v10.orders.get(X)


def test_v13_gaps_repeat_last_mid(tmp_path):
    v13, _, _ = setup(tmp_path)
    v13.note_mid(X, 100.0, T0)
    v13.note_mid(X, 101.0, T0 + 40)                          # 39 s sin datos: repiten 100
    sec, xs = v13.mids[X]
    assert sec == int(T0 + 40) and len(xs) == 41 and xs[-2] == 100.0
    sg = v13.vol_bp(X, T0 + 40)
    r = math.log(1.01) * 1e4
    assert abs(sg - math.sqrt(r * r / 40 - (r / 40) ** 2)) < 1e-6
