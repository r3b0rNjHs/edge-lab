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
