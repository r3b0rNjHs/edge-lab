import tempfile
from pathlib import Path

from edge_lab import dashboard
from edge_lab.ledger import Ledger
from edge_lab.market import MarketState
from edge_lab.strategies.market_maker_v2 import MarketMakerV16, SpreadScanner


def test_halted_flat_strategy_block_is_reused():
    L = Ledger(Path(tempfile.mkdtemp()) / "l.sqlite")
    st = MarketState()
    sc = SpreadScanner(L)
    m = MarketMakerV16(L, st, sc, 100.0, 0.0002, 0.0005)
    m.halted = True
    dashboard.FROZEN.clear()
    calls = []
    orig = L.equity_series
    L.equity_series = lambda *a, **k: (calls.append(1), orig(*a, **k))[1]
    a = dashboard.build_state(L, st, None, {m.name: m}, "test", 0.0)
    n = len(calls)
    b = dashboard.build_state(L, st, None, {m.name: m}, "test", 0.0)
    assert len(calls) == n  # la segunda vez no se rehace
    assert a["strategies"][m.name] == b["strategies"][m.name]
    m.halted = False
    dashboard.build_state(L, st, None, {m.name: m}, "test", 0.0)
    assert len(calls) > n
    m.tick(1_790_000_000)  # parada y sin nada abierto: no recorre monedas ni falla
