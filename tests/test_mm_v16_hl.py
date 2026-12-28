from edge_lab.strategies.market_maker_v2 import MarketMakerV13HL, MarketMakerV16, MarketMakerV16HL


def test_v16_hl_is_v16_rule_on_hl_config():
    c, hl, v16 = MarketMakerV16HL.DEFAULT_CFG, MarketMakerV13HL.DEFAULT_CFG, MarketMakerV16.DEFAULT_CFG
    assert MarketMakerV16HL.name == "market_maker_v16_hl"
    assert (c.stop_bp, c.max_hold_secs, c.lot_cap_frac) == (v16.stop_bp, v16.max_hold_secs, v16.lot_cap_frac)
    assert c.min_volume_usd == hl.min_volume_usd and c.vol_widen_k == hl.vol_widen_k
