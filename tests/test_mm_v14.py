"""La v14 es la v13 con la salida S20 (RESULTS §116-§121): hasta 24 h dentro y stop al 20 %; el resto igual."""
from edge_lab.strategies.market_maker_v2 import MarketMakerV13, MarketMakerV14


def test_v14_is_v13_with_s20_exit():
    a, b = MarketMakerV13.DEFAULT_CFG, MarketMakerV14.DEFAULT_CFG
    assert MarketMakerV14.name == "market_maker_v14" and issubclass(MarketMakerV14, MarketMakerV13)
    assert b.stop_bp == 2000.0 and b.max_hold_secs == 24 * 3600.0
    same = {k: v for k, v in vars(a).items() if k not in ("stop_bp", "max_hold_secs")}
    assert same == {k: v for k, v in vars(b).items() if k not in ("stop_bp", "max_hold_secs")}


def test_v14_is_wired_everywhere():
    from edge_lab import compare, director, registry, summary
    assert "market_maker_v14" in compare.VERSIONS
    assert "market_maker_v14" in director.META and "market_maker_v14" in summary.LABELS
    assert any("market_maker_v14" in v for v in vars(registry).values() if isinstance(v, dict))
