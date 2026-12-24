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


def test_regime_split_without_lookahead():
    """§52 hacia delante: días tranquilos y nerviosos de BTC (volatilidad de 30 días frente a su mediana de un año)."""
    import datetime as dt
    import math

    from edge_lab.analyze import by_regime, regime_days
    start = dt.date(2025, 1, 1)
    closes, px = {}, 100.0
    for i in range(400):
        px *= math.exp((0.05 if i >= 330 else 0.01) * (1 if i % 2 else -1))   # los últimos 70 días, nerviosos
        closes[(start + dt.timedelta(days=i)).isoformat()] = px
    reg = regime_days(closes)
    d_calm, d_nerv = (start + dt.timedelta(days=300)).isoformat(), (start + dt.timedelta(days=380)).isoformat()
    assert reg[d_calm] == "tranquilo" and reg[d_nerv] == "nervioso"
    assert reg[(start + dt.timedelta(days=330)).isoformat()] == "tranquilo"  # el 330 aún no ve el salto de ese día
    ts = lambda d: dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp() + 60
    rts = [("A", ts(d_calm), None, 1, 1, 1, 0, 0.02, 0, 0, ""), ("B", ts(d_nerv), None, 1, 1, 1, 0, -0.03, 0, 0, "")]
    line = by_regime(rts, reg)[0]
    assert "tranquilos 1 días, media por día +2.000%" in line and "nerviosos 1 días, media por día -3.000%" in line
    assert by_regime(rts, {}) == []


def test_by_chain_joins_quick_reentries_in_same_coin():
    """Vigilante a111: volver a entrar en la misma moneda poco después de cerrar es la misma racha."""
    from edge_lab.analyze import by_chain
    h = 3600.0
    rts = [("O", 0.0, 10 * h, 1, 1, 1, 0, -0.363, 0, 0, ""), ("O", 11 * h, 30 * h, 1, 1, 1, 0, -0.363, 0, 0, ""),
           ("O", 60 * h, 70 * h, 1, 1, 1, 0, 0.05, 0, 0, ""), ("B", 5 * h, 8 * h, 1, 1, 1, 0, 0.02, 0, 0, "")]
    line = by_chain(rts)[0]
    assert "3 cadenas" in line and "ganadoras 2/3" in line and "mediana +2.000%" in line
