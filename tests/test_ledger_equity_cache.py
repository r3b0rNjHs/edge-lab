"""Atascos del bucle (26-12): primera hora de la curva sin copiarla y escrituras del director solo si cambian."""
from edge_lab.ledger import Ledger


def test_equity_first_ts(tmp_path):
    lg = Ledger(tmp_path / "l.sqlite")
    assert lg.equity_first_ts("x") is None
    lg.record_equity("x", 10.0, 100.0, 100.0, 0.0)
    lg.record_equity("x", 20.0, 101.0, 100.0, 0.0)
    assert lg.equity_first_ts("x") == 10.0
    assert lg.equity_series("x") == [(10.0, 100.0), (20.0, 101.0)]


def test_kv_set_if_changed(tmp_path):
    lg = Ledger(tmp_path / "l.sqlite")
    lg.kv_set_if_changed("k", {"a": 1})
    assert lg.kv_get("k") == {"a": 1}
    lg.kv_set("k", {"a": 2})          # otro escritor cambia el valor
    lg.kv_set_if_changed("k", {"a": 1})
    assert lg.kv_get("k") == {"a": 1}  # se compara con lo guardado, no con lo último de este proceso
