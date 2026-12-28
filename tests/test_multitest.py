"""Tests de edge_lab/multitest.py (Sharpe deflactado) y su hallazgo en el auditor."""
import random
import sqlite3

from edge_lab import multitest as M


def test_more_trials_means_less_confidence():
    rng = random.Random(1)
    rets = [0.004 + rng.gauss(0, 0.01) for _ in range(40)]
    one, many = M.deflated_sharpe(rets, 1), M.deflated_sharpe(rets, 100)
    assert abs(one["dsr"] - one["psr"]) < 1e-12  # con una sola prueba, deflactado = probabilístico
    assert many["dsr"] < one["dsr"] and many["sr0"] > 0
    assert M.deflated_sharpe(rets[:5], 10) is None  # pocos días


def test_family_and_trials(tmp_path):
    assert M.family_of("market_maker_v16") == "microtransacciones" and M.family_of("ibs_hl_ewy") == "índices y acciones"
    assert M.family_of("night_hour") == "nocturnas" and M.family_of("raro") is None
    p = tmp_path / "ideas.json"
    p.write_text('{"ideas": [{"familia": "microtransacciones", "estado": "probada"}, {"familia": "microtransacciones", '
                 '"estado": "pendiente"}, {"familia": "tendencia", "estado": "descartada"}]}')
    n = M.trials(["market_maker_v16", "market_maker_v17", "trend"], p)
    assert n["microtransacciones"] == 3 and n["tendencia"] == 2 and n[None] == 5


def test_audit_reports_multiple_testing(tmp_path):
    from edge_lab import audit
    from edge_lab.ledger import Ledger
    Ledger(tmp_path / "ledger.sqlite")  # esquema real
    c = sqlite3.connect(tmp_path / "ledger.sqlite")
    rng, e, t0 = random.Random(2), 100.0, 1_790_000_000
    for d in range(30):
        e *= 1 + 0.01 + rng.gauss(0, 0.005)  # gana casi todos los días
        c.execute("INSERT INTO equity (ts, strategy, equity) VALUES (?,?,?)", (t0 + d * 86400 + 3600, "night_hour", e))
    c.commit()
    c.close()
    rep = audit.run(tmp_path, t0 + 30 * 86400)
    mt = rep["tables"]["multitest"]["night_hour"]
    assert mt["days"] == 29 and mt["t"] > 2
    f = [x for x in rep["findings"] if x["kind"] == "pruebas múltiples"]
    assert f and "aguanta" in f[0]["text"]
