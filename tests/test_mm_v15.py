"""La v15 es la v14 con tope de 1/3 del capital por moneda (RESULTS §134); el resto igual."""
from edge_lab.strategies.market_maker_v2 import MarketMakerV14, MarketMakerV15


def test_v15_is_v14_with_lot_cap():
    a, b = MarketMakerV14.DEFAULT_CFG, MarketMakerV15.DEFAULT_CFG
    assert MarketMakerV15.name == "market_maker_v15" and issubclass(MarketMakerV15, MarketMakerV14)
    assert a.lot_cap_frac == 0.0 and abs(b.lot_cap_frac - 1 / 3) < 1e-12
    same = {k: v for k, v in vars(a).items() if k != "lot_cap_frac"}
    assert same == {k: v for k, v in vars(b).items() if k != "lot_cap_frac"}


def test_v15_is_wired_everywhere():
    from edge_lab import compare, director, registry, summary
    assert "market_maker_v15" in compare.VERSIONS
    assert "market_maker_v15" in director.META and "market_maker_v15" in summary.LABELS
    assert any("market_maker_v15" in v for v in vars(registry).values() if isinstance(v, dict))


def test_v16_is_v15_parking_the_golpe():
    from edge_lab.strategies.market_maker_v2 import MarketMakerV16
    from edge_lab import compare, director, registry, summary
    a, b = MarketMakerV15.DEFAULT_CFG, MarketMakerV16.DEFAULT_CFG
    assert MarketMakerV16.name == "market_maker_v16" and issubclass(MarketMakerV16, MarketMakerV15)
    assert b.stop_bp == 4000.0 and b.max_hold_secs == 7 * 86400.0 and abs(b.lot_cap_frac - 1 / 3) < 1e-12
    same = {k: v for k, v in vars(a).items() if k not in ("stop_bp", "max_hold_secs")}
    assert same == {k: v for k, v in vars(b).items() if k not in ("stop_bp", "max_hold_secs")}
    assert "market_maker_v16" in compare.VERSIONS and "market_maker_v16" in director.META
    assert "market_maker_v16" in summary.LABELS
    assert any("market_maker_v16" in v for v in vars(registry).values() if isinstance(v, dict))


def test_v17_doubles_lot_when_binance_already_moved_against():
    from edge_lab.strategies.market_maker_v2 import MarketMakerV16, MarketMakerV17
    from edge_lab import compare, director, registry, summary
    assert issubclass(MarketMakerV17, MarketMakerV16) and MarketMakerV17.DEFAULT_CFG == MarketMakerV16.DEFAULT_CFG
    assert "market_maker_v17" in compare.VERSIONS and "market_maker_v17" in director.META and "market_maker_v17" in summary.LABELS
    assert any("market_maker_v17" in v for v in vars(registry).values() if isinstance(v, dict))
    m = MarketMakerV17.__new__(MarketMakerV17)
    m.hist, m.bn_source = {}, None
    inst = "AAA-USDT-SWAP"
    # Binance baja 0,3 % en 10 s y OKX no se mueve: gap de compra +30 pb, de venta −30 pb
    m.hist[inst] = [(100, 10.0, 10.0), (110, 9.97, 10.0)]
    g = m.gap_bp(inst, 111.2)
    assert abs(g - 30.05) < 0.1
    assert m.gap_bp(inst, 115) is None  # faltan los precios de hace 1 y 11 s


def test_v18_blocks_side_when_crash_model_warns():
    from edge_lab.strategies.market_maker_v2 import MarketMakerV16, MarketMakerV18
    from edge_lab import compare, director, registry, summary
    assert issubclass(MarketMakerV18, MarketMakerV16) and MarketMakerV18.DEFAULT_CFG == MarketMakerV16.DEFAULT_CFG
    assert "market_maker_v18" in compare.VERSIONS and "market_maker_v18" in director.META and "market_maker_v18" in summary.LABELS
    assert any("market_maker_v18" in v for v in vars(registry).values() if isinstance(v, dict))
    assert (MarketMakerV18.MODEL_DIR / "desplome_down.txt").exists() and (MarketMakerV18.MODEL_DIR / "desplome_thr.json").exists()


def test_crash_features_shape_and_past_only():
    import numpy as np
    from edge_lab.brain.features import CRASH_FEATS, crash_features
    n = 600
    mid = 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 1e-4, n)))
    z = np.zeros(n)
    M = crash_features(mid, mid - 0.01, mid + 0.01, np.ones(n, bool), z + 5, z + 5, z, z + 1, z + 1, 0)
    assert M.shape == (n, len(CRASH_FEATS))
    mid2 = mid.copy(); mid2[400:] *= 0.9  # cambiar el futuro no cambia el pasado
    M2 = crash_features(mid2, mid2 - 0.01, mid2 + 0.01, np.ones(n, bool), z + 5, z + 5, z, z + 1, z + 1, 0)
    assert np.allclose(M[:400], M2[:400], equal_nan=True)


def test_v19_vpin_blocks_against_flow():
    import tempfile
    from pathlib import Path
    from edge_lab import compare, director, summary
    from edge_lab.ledger import Ledger
    from edge_lab.market import MarketState, Trade
    from edge_lab.strategies.market_maker_v2 import MarketMakerV19, SpreadScanner
    assert "market_maker_v19" in compare.VERSIONS and "market_maker_v19" in director.META and "market_maker_v19" in summary.LABELS
    d = Path(tempfile.mkdtemp())
    L = Ledger(d / "l.sqlite")
    sc = SpreadScanner(L)
    sc.last_tickers = [{"inst": "AAA-USDT-SWAP", "vol_usd": 1_000_000.0}]
    m = MarketMakerV19(L, MarketState(), sc, 100.0, 0.0002, 0.0005)
    m.READY = 10
    t = 1_790_000_000
    for k in range(4000):  # flujo equilibrado: VPIN bajo
        m.on_trade(Trade("AAA-USDT-SWAP", 1.0, 500.0, "buy" if k % 2 else "sell", t + k * 5))
    assert m.vpin_danger("AAA-USDT-SWAP") is not None
    assert max(m.vpin_danger("AAA-USDT-SWAP")) < 1
    for k in range(400):  # de golpe, todo ventas: peligro para la compra
        m.on_trade(Trade("AAA-USDT-SWAP", 1.0, 500.0, "sell", t + 20000 + k))
    buy, sell = m.vpin_danger("AAA-USDT-SWAP")
    assert buy >= 1 and sell == 0


def test_v20_v21_wiring():
    from edge_lab import compare, director, summary
    from edge_lab.strategies.market_maker_v2 import MarketMakerV18, MarketMakerV19, MarketMakerV20, MarketMakerV21
    assert MarketMakerV21.GATE == 2.0 and MarketMakerV18.GATE == 1.0
    assert MarketMakerV18 in MarketMakerV20.__mro__ and MarketMakerV19 in MarketMakerV20.__mro__
    for k in ("market_maker_v20", "market_maker_v21"):
        assert k in compare.VERSIONS and k in director.META and k in summary.LABELS


def test_v18_trims_trades_without_quotes():
    import tempfile
    from pathlib import Path
    from edge_lab.ledger import Ledger
    from edge_lab.market import MarketState, Quote, Trade
    from edge_lab.strategies.market_maker_v2 import MarketMakerV18, SpreadScanner
    L = Ledger(Path(tempfile.mkdtemp()) / "l.sqlite")
    st = MarketState()
    m = MarketMakerV18(L, st, SpreadScanner(L), 100.0, 0.0002, 0.0005)
    t0 = 1_790_000_000
    st.on_quote(Quote("X-USDT-SWAP", 0.99, 1.01, 1, 1, t0))
    m.note_mid("X-USDT-SWAP", 1.0, t0)
    for k in range(3 * m.BUF):  # ya no se cotiza, pero llegan operaciones
        m.on_trade(Trade("X-USDT-SWAP", 1.0, 1.0, "buy", t0 + k))
    assert len(m.ctr["X-USDT-SWAP"]["sec"]) <= m.BUF + 61
    m.forget_stale(t0 + 3 * m.BUF)
    assert "X-USDT-SWAP" not in m.cbuf and "X-USDT-SWAP" not in m.ctr
