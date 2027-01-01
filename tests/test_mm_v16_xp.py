from edge_lab.strategies.market_maker_v2 import XPERP_CFG, MarketMakerV16, MarketMakerV16XPerp


def test_v16_xp_is_v16_rule_on_xperps():
    c, v16 = MarketMakerV16XPerp.DEFAULT_CFG, MarketMakerV16.DEFAULT_CFG
    assert MarketMakerV16XPerp.name == "market_maker_v16_xp"
    assert (c.stop_bp, c.max_hold_secs, c.lot_cap_frac, c.vol_widen_k) == (v16.stop_bp, v16.max_hold_secs, v16.lot_cap_frac, v16.vol_widen_k)
    assert c.min_volume_usd == XPERP_CFG.min_volume_usd


def test_v16_xp6_takes_up_to_six_coins_from_the_same_scan():
    from edge_lab.strategies.market_maker_v2 import MarketMakerV16XPerp6, ScannerTopN

    class Base:
        last = [{"inst": f"C{i}-USD_UM_XPERP"} for i in range(8)]
        selected = ["C0-USD_UM_XPERP", "C1-USD_UM_XPERP", "C2-USD_UM_XPERP"]
        specs = {"C0-USD_UM_XPERP": {"tick": 0.1, "ct": 1.0}}

        def summary(self):
            return {"scans": 5, "selected": self.selected}

    v = ScannerTopN(Base(), 6)
    assert v.selected == [f"C{i}-USD_UM_XPERP" for i in range(6)]
    assert v.specs is Base.specs and v.summary() == {"scans": 5, "selected": v.selected}
    c, xp = MarketMakerV16XPerp6.DEFAULT_CFG, MarketMakerV16XPerp.DEFAULT_CFG
    assert MarketMakerV16XPerp6.name == "market_maker_v16_xp6" and c.max_instruments == 6
    assert (c.stop_bp, c.max_hold_secs, c.lot_cap_frac, c.min_volume_usd, c.size_by_active) == \
           (xp.stop_bp, xp.max_hold_secs, xp.lot_cap_frac, xp.min_volume_usd, xp.size_by_active)


def test_v23_xp_is_v23_insurance_with_v16_xp_rule():
    from edge_lab.strategies.market_maker_v2 import MarketMakerV16XPerp, MarketMakerV23, MarketMakerV23XPerp
    assert MarketMakerV23XPerp.name == "market_maker_v23_xp"
    assert MarketMakerV23XPerp.DEFAULT_CFG == MarketMakerV16XPerp.DEFAULT_CFG  # mismo escáner y regla que la v16_xp
    assert (MarketMakerV23XPerp.SHOCK_PCT, MarketMakerV23XPerp.SHOCK_WAIT) == (MarketMakerV23.SHOCK_PCT, MarketMakerV23.SHOCK_WAIT)
    assert MarketMakerV23XPerp._manage_inventory is MarketMakerV23._manage_inventory  # el seguro, sin tocar
