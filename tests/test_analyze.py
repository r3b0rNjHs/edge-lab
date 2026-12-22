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


def test_by_day_counts_bursts_as_one_event():
    """Ocho operaciones del mismo día cuentan como un suceso (auditoría del 21-12)."""
    from edge_lab.analyze import by_day
    d1, d2, d3 = 1797465600.0, 1797552000.0, 1797638400.0   # 17, 18 y 19-12-2026 a las 00:00 UTC
    rts = [("A", d1 + 60 * k, None, 1, 1, 1, 0, -0.10, 0, 0, "") for k in range(8)]
    rts += [("B", d2 + 10, None, 1, 1, 1, 0, 0.04, 0, 0, ""), ("C", d3 + 10, None, 1, 1, 1, 0, 0.02, 0, 0, "")]
    line = by_day(rts)[0]
    assert "3 días con entradas" in line and "días ganadores 2/3" in line and "media por día -1.333%" in line
