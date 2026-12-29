from edge_lab.strategies.market_maker_v2 import XPERP_CFG, MarketMakerV16, MarketMakerV16XPerp


def test_v16_xp_is_v16_rule_on_xperps():
    c, v16 = MarketMakerV16XPerp.DEFAULT_CFG, MarketMakerV16.DEFAULT_CFG
    assert MarketMakerV16XPerp.name == "market_maker_v16_xp"
    assert (c.stop_bp, c.max_hold_secs, c.lot_cap_frac, c.vol_widen_k) == (v16.stop_bp, v16.max_hold_secs, v16.lot_cap_frac, v16.vol_widen_k)
    assert c.min_volume_usd == XPERP_CFG.min_volume_usd
