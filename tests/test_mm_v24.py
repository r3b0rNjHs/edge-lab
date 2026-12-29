"""v24: la v16 con un umbral de spread propio de cada moneda (idea mm-escaner-por-moneda, RESULTS §169)."""
import asyncio

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState
from edge_lab.strategies.market_maker_v2 import CoinScanner, MarketMakerV16, MarketMakerV24, SpreadScanner

T0 = 1_797_000_000.0
A, B = "A-USDT-SWAP", "B-USDT-SWAP"


class FakeRest:
    async def swap_specs(self):
        return {A: {"ct": 1.0, "tick": 0.001}, B: {"ct": 1.0, "tick": 0.001}}

    async def swap_tickers(self):  # las dos con ~11 pb por dentro: no llegan a 12, sí a 10
        return [{"inst": A, "bid": 100.0, "ask": 100.12, "vol_usd": 20e6}, {"inst": B, "bid": 100.0, "ask": 100.12, "vol_usd": 10e6}]


def setup(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite")
    main = SpreadScanner(ledger)
    asyncio.run(main.scan(FakeRest(), T0))
    sc = CoinScanner(ledger)
    m = MarketMakerV24(ledger, MarketState(), sc, 100.0, 0.0002, 0.0005)
    return ledger, main, sc, m


def test_v24_wired():
    from edge_lab import compare, director, registry, summary
    assert issubclass(MarketMakerV24, MarketMakerV16) and MarketMakerV24.DEFAULT_CFG == MarketMakerV16.DEFAULT_CFG
    assert "market_maker_v24" in compare.VERSIONS and "market_maker_v24" in director.META
    assert "market_maker_v24" in summary.LABELS
    assert any("market_maker_v24" in v for v in vars(registry).values() if isinstance(v, dict))


def test_threshold_depends_on_each_coin(tmp_path):
    ledger, main, sc, m = setup(tmp_path)
    assert main.selected == []  # con 11 pb no pasa el escáner de 12
    sc.follow(main, T0)
    assert sc.selected == []  # sin historia, 12 pb como la v16
    m.hist[A] = [(T0 - 3600 * k, 60.0, 0.001) for k in range(1, 6)]  # 5 operaciones buenas en 7 días
    m.hist[B] = [(T0 - 3600 * k, 60.0, 0.001) for k in range(1, 5)] + [(T0 - 7200, 7200.0, 0.001)]  # una aguantada 2 h
    sc.follow(main, T0)
    assert sc.selected == [A] and m._min_bp(A, T0) == 10.0 and m._min_bp(B, T0) == 12.0
    assert m._min_bp(A, T0 + 8 * 86400) == 12.0  # pasados 7 días se olvida


def test_history_survives_restart(tmp_path):
    ledger, main, sc, m = setup(tmp_path)
    m.inv[A] = {"side": "long", "qty": 0.3, "entry_px": 100.0, "entry_ts": T0, "fee": 0.0, "target": 100.2, "spread": 0.002}
    m._close_trip(A, 100.2, T0 + 30, 0.0, "maker")
    assert len(m.hist[A]) == 1 and m.hist[A][0][1] == 30 and m.hist[A][0][2] > 0
    m2 = MarketMakerV24(ledger, MarketState(), CoinScanner(ledger), 100.0, 0.0002, 0.0005)
    assert m2.hist[A] == m.hist[A]
