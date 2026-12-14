from edge_lab.director import Director, allocate, status_of
from edge_lab.ledger import Ledger


def block(oks, dd_ok=True, halted=False, series=None):
    crit = [{"label": f"regla {i}", "ok": ok} for i, ok in enumerate(oks)]
    crit.append({"label": "Peor caída mejor que −20 %", "ok": dd_ok})
    return {"criteria": crit, "halted": halted, "equity_series": series or [], "return": 0.01, "max_drawdown": -0.02}


def series(vol, n=40):
    out, v = [], 100.0
    for i in range(n):
        v *= 1 + (vol if i % 2 else -vol)
        out.append([i * 86400, v])
    return out


def test_status_rules():
    assert status_of(block([True, True]), False)[0] == "aprobada"
    assert status_of(block([True, False]), False)[0] == "en prueba"
    assert status_of(block([True, False]), True)[0] == "revisar"
    assert status_of(block([True, True], dd_ok=False), False)[0] == "revisar"
    assert status_of(block([True], halted=True), False)[0] == "detenida"


def test_allocation_risk_parity_cap_and_minimums():
    a = allocate({"a": {"vol": 0.01, "min": 10}, "b": {"vol": 0.02, "min": 10}, "c": {"vol": 0.04, "min": 10}}, 100)
    assert abs(sum(a.values()) - 100) < 1e-9 and a["a"] <= 50 + 1e-9 and a["a"] > a["b"] > a["c"]
    a = allocate({"x": {"vol": 0.01, "min": 50}, "cme": {"vol": 0.01, "min": 5000}}, 100)
    assert set(a) == {"x"} and abs(a["x"] - 50) < 1e-9  # una sola: máximo 50 %, el resto en efectivo
    assert allocate({}, 100) == {}


def test_director_allocates_and_notifies_on_change(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    msgs = []
    d = Director(led, 100, notify=msgs.append)
    st = {"strategies": {"trend": block([True, False], series=series(0.01)),
                         "night_hour": block([True, True], series=series(0.01)),
                         "overnight": block([True, True], series=series(0.01))}}
    v = d.decide(st)
    rows = {r["name"]: r for r in v["rows"]}
    assert rows["night_hour"]["allocation"] == 50 and rows["overnight"]["allocation"] == 0  # CME: mínimo 5.000 €
    assert rows["trend"]["status"] == "en prueba" and msgs == []  # primera vez: sin avisos
    st["strategies"]["trend"] = block([True, True], series=series(0.02))
    v = d.decide(st)
    assert any("trend: en prueba → aprobada" in m for m in msgs)
    rows = {r["name"]: r for r in v["rows"]}
    # con 100 €, la tendencia (mínimo 100 €) no cabe junto a otra: queda aprobada pero sin capital
    assert rows["trend"]["allocation"] == 0 and "sin capital suficiente" in rows["trend"]["why"]
    d.capital = 300
    rows = {r["name"]: r for r in d.decide(st)["rows"]}
    assert rows["night_hour"]["allocation"] == 150 and rows["trend"]["allocation"] == 150
