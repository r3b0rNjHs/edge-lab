

def test_archived_strategies_are_not_asked_for_their_capital():
    from edge_lab.audit import archived
    gone = archived()
    assert "market_maker_adapt" in gone and "market_maker_v16" not in gone
