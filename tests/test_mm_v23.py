"""v23: la v16 con seguro contra desplomes (idea mm-cortar-largos-sacudon, RESULTS §158-§160)."""
import asyncio

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.strategies.market_maker_v2 import MarketMakerV16, MarketMakerV23, SpreadScanner

T0 = 1_797_000_000.0
X = "A-USDT-SWAP"


class FakeRest:
    async def swap_specs(self):
        return {X: {"ct": 1.0, "tick": 0.01}}

    async def swap_tickers(self):
        return [{"inst": X, "bid": 100.0, "ask": 100.2, "vol_usd": 10e6}]


def setup(tmp_path, side):
    ledger, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    sc = SpreadScanner(ledger)
    asyncio.run(sc.scan(FakeRest(), T0))
    ms = [MarketMakerV23(ledger, market, sc, 100.0, 0.0002, 0.0005), MarketMakerV16(ledger, market, sc, 100.0, 0.0002, 0.0005)]
    for m in ms:
        q = 0.3 if side == "long" else -0.3
        m.account.positions[X] = q
        m.account.cash -= q * 100.1  # como si se hubiera llenado a 100,1 (si no, el freno ve una pérdida falsa)
        m.inv[X] = {"side": side, "qty": 0.3, "entry_px": 100.1, "entry_ts": T0, "fee": 0.0, "target": 100.4 if q > 0 else 99.8,
                    "spread": 0.003}
    return ms, market


def feed(ms, market, mids, t0):
    for k, mid in enumerate(mids):
        t = t0 + k
        market.on_quote(Quote(X, mid - 0.1, mid + 0.1, 1.0, 1.0, t))
        for m in ms:
            m.tick(t)
    return t0 + len(mids)


def test_v23_is_v16_and_wired():
    from edge_lab import compare, director, registry, summary
    assert issubclass(MarketMakerV23, MarketMakerV16) and MarketMakerV23.DEFAULT_CFG == MarketMakerV16.DEFAULT_CFG
    assert "market_maker_v23" in compare.VERSIONS and "market_maker_v23" in director.META
    assert "market_maker_v23" in summary.LABELS
    assert any("market_maker_v23" in v for v in vars(registry).values() if isinstance(v, dict))


def test_v23_closes_long_5min_after_crash_v16_holds(tmp_path):
    (v23, v16), market = setup(tmp_path, "long")
    t = feed((v23, v16), market, [100.1] * 30, T0 + 1)
    t = feed((v23, v16), market, [100.1 - k * 1.0 for k in range(1, 7)], t)    # −6 % en 6 s
    assert "shock_t" in v23.inv[X] and X in v23.account.positions and v23.account.positions[X] > 0
    t = feed((v23, v16), market, [94.0] * 290, t)                              # aún no han pasado 300 s
    assert v23.account.positions.get(X, 0.0) > 0
    feed((v23, v16), market, [94.0] * 20, t)
    assert not v23.account.positions.get(X) and X not in v23.inv
    assert v16.account.positions.get(X, 0.0) > 0                              # la v16 lo aparca
    assert v23.counters["taker.sacudon"] == 1


def test_v23_holds_shorts_and_small_dips(tmp_path):
    (v23, _), market = setup(tmp_path, "long")
    t = feed((v23,), market, [100.1] * 30, T0 + 1)
    feed((v23,), market, [100.1 - k * 0.5 for k in range(1, 7)] + [97.1] * 400, t)   # −3 %: no salta
    assert v23.account.positions.get(X, 0.0) > 0 and "shock_t" not in v23.inv[X]
    (tmp_path / "b").mkdir()
    (v23, _), market = setup(tmp_path / "b", "short")
    t = feed((v23,), market, [100.1] * 30, T0 + 1)
    feed((v23,), market, [100.1 + k * 1.0 for k in range(1, 7)] + [106.0] * 400, t)  # corto tras una subida brusca: se aguanta
    assert v23.account.positions.get(X, 0.0) < 0 and "taker.sacudon" not in v23.counters
