

def test_archived_strategies_are_not_asked_for_their_capital():
    from edge_lab.audit import archived
    gone = archived()
    assert "market_maker_adapt" in gone and "market_maker_v16" not in gone


def test_open_positions_skips_liquidity_pools(tmp_path):
    """auditor-abierto-lp (31-12): en la liquidez «qty» son unidades de liquidez; sumaba −402 $ falsos."""
    import json
    import sqlite3
    from edge_lab.audit import open_positions
    from edge_lab.strategies.liquidity import POOL_LABEL
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE accounts (strategy TEXT, positions TEXT, start_capital REAL)")
    c.execute("INSERT INTO accounts VALUES ('lp', ?, 100)", (json.dumps({"WETH": 0.01}),))
    trips = [{"inst": POOL_LABEL, "net_ret": -0.01, "qty": 4e5, "entry_px": 3000.0}]
    out = open_positions(c, "lp", trips, 98.23)
    assert out["open_n"] == 1 and out["open_usd"] is None


def test_bad_adverse_selection_is_reported_not_crashing(tmp_path, monkeypatch):
    """01-01-2027: con la selección adversa mala, el auditor le pasaba «n» dos veces y la auditoría de la noche no salía."""
    import time
    import edge_lab.audit as audit
    from edge_lab.ledger import Ledger
    Ledger(tmp_path / "ledger.sqlite")
    bad = {"n": 500, "mean_bp": -9.0, "t": -6.0, "share_against": 0.7}
    monkeypatch.setattr(audit, "adverse_selection", lambda *a, **k: dict(bad))
    rep = audit.run(tmp_path, time.time())
    f = [x for x in rep["findings"] if x["kind"] == "selección adversa"]
    assert len(f) == 1 and f[0]["n"] == 500 and f[0]["data"]["mean_bp"] == -9.0
