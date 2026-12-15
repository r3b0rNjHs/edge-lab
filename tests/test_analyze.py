import time

from edge_lab.analyze import report
from edge_lab.ledger import Ledger


def test_report_lists_trades_rules_and_events(tmp_path):
    db = tmp_path / "ledger.sqlite"
    led = Ledger(db)
    now = time.time()
    led.conn.execute("insert into round_trips (strategy, inst, day, status, entry_ts, exit_ts, entry_px, exit_px, qty,"
                     " gross_ret, net_ret, fees, ideal_ret, note) values ('x','BTC','d','closed',?,?,100,101,1,"
                     "0.01,0.009,0.1,0.01,'long maker')", (now - 3600, now))
    led.conn.execute("insert into events values (?, 'info', 'x', 'hola')", (now,))
    led.conn.commit()
    state = {"strategies": {"x": {"title": "X", "start_capital": 100, "equity": 101, "return": 0.01,
                                  "max_drawdown": -0.02, "criteria": [{"label": "regla", "ok": True, "value": "1"}],
                                  "holding": ["BTC"]}}}
    robust = {"estrategias": {"x": {"nota": "sólida", "detalle": ["BTC: sólida"]}}}
    text = "\n".join(report("x", state, db, robust))
    assert "ganadoras 1/1" in text and "[x] regla" in text and "hola" in text
    assert "Robustez histórica: sólida" in text and "holding" in text
    assert "No existe" in report("y", state, db)[0]
