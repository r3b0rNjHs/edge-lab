import sqlite3

from edge_lab.backup import dump, restore


def test_dump_and_restore_roundtrip(tmp_path):
    db = tmp_path / "ledger.sqlite"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE fills (ts REAL, inst TEXT, qty REAL, note TEXT)")
    c.executemany("INSERT INTO fills VALUES (?,?,?,?)", [(1.5, "BTC", 0.1, "it's"), (2.0, "ETH", None, None)])
    c.execute("CREATE TABLE kv (k TEXT PRIMARY KEY, v TEXT)")
    c.execute("INSERT INTO kv VALUES ('a', '{\"x\": 1}')")
    c.commit()
    out = tmp_path / "bk"
    assert dump(db, out) == 2
    first = (out / "fills.sql").read_text()
    dump(db, out)
    assert (out / "fills.sql").read_text() == first  # estable: sin cambios no hay diferencias en git
    new = tmp_path / "restored.sqlite"
    restore(out, new)
    r = sqlite3.connect(new)
    assert r.execute("SELECT * FROM fills ORDER BY ts").fetchall() == [(1.5, "BTC", 0.1, "it's"), (2.0, "ETH", None, None)]
    assert r.execute("SELECT v FROM kv").fetchone()[0] == '{"x": 1}'
