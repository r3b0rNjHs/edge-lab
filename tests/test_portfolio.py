"""Cartera de ventajas: correlación, pesos, miembros cada lunes y rentabilidad solo hacia delante."""
import time

from edge_lab.director import allocate
from edge_lab.ledger import Ledger
from edge_lab.portfolio import PaperPortfolio, clusters, eligible, weights

MON = 1_797_811_200  # lunes 21-12-2026 00:00 UTC
D = 86400


def series(rets, start=MON - 40 * D):
    v, out = 100.0, [[start, 100.0]]
    for i, r in enumerate(rets):
        v *= 1 + r
        out.append([start + (i + 1) * D, v])
    return out


def alt(a, n=40):
    return [a if i % 2 else -a for i in range(n)]


def test_clusters_and_weights():
    r1 = {i: (0.01 if i % 2 else -0.01) for i in range(30)}
    r2 = {i: 2 * x for i, x in r1.items()}  # misma forma: correlación 1
    r3 = {i: (0.01 if i % 3 == 0 else -0.005) for i in range(30)}
    assert clusters({"a": r1, "b": r2, "c": r3}) == {"a": 2, "b": 2, "c": 1}
    w = weights({"a": r1, "b": r2, "c": r3}, cap=1.0)
    assert w["c"] > w["a"] > w["b"] and abs(sum(w.values()) - 1) < 1e-9
    a = allocate({"x": {"vol": 0.01, "min": 1, "group": 2}, "y": {"vol": 0.01, "min": 1, "group": 1}}, 100)
    assert a["y"] > a["x"]


def test_eligible():
    good = {"trades": {"n": 12, "expectancy": 0.001}, "equity_series": series(alt(0.01, 15))}
    assert eligible("x", good, {})
    assert not eligible("x", {**good, "halted": True}, {})
    assert not eligible("suceso_s001", good, {"suceso_s001": "viva"})
    assert not eligible("x", {**good, "trades": {"n": 12, "expectancy": -0.001}}, {})


def test_portfolio_forward_only(tmp_path):
    p = PaperPortfolio(Ledger(tmp_path / "l.sqlite"))
    blk = {"trades": {"n": 20, "expectancy": 0.01}, "equity_series": series([0.01] * 40)}
    st = {"strategies": {"a": blk, "b": {"trades": {"n": 2, "expectancy": 0.1}, "equity_series": series([0.02] * 40)}}}
    out = p.step(st, MON + 3600)
    assert set(out["weights"]) == {"a"} and out["days"] == 0  # entra el lunes; nada hacia atrás
    blk2 = {**blk, "equity_series": series([0.01] * 41)}  # el lunes cierra con +1 %
    out = p.step({"strategies": {"a": blk2}}, MON + D + 60)
    assert out["days"] == 1 and abs(out["return"] - 0.01 * out["weights"]["a"]) < 1e-9
    out = p.step({"strategies": {"a": blk2}}, MON + D + 120)
    assert out["days"] == 1  # el mismo día no cuenta dos veces


def test_why_not_lists_what_is_missing():
    from edge_lab.portfolio import why_not
    day = 86400
    good = {"trades": {"n": 12, "expectancy": 0.01}, "equity_series": [[i * day, 100 + i] for i in range(12)]}
    assert why_not("x", good, {}) == []
    bad = {"trades": {"n": 3, "expectancy": -0.01}, "equity_series": [[0, 100]]}
    m = why_not("x", bad, {})
    assert "3 de 10 operaciones" in m and "media por operación ≤ 0" in m and "1 de 10 días de serie" in m
    assert why_not("s001", good, {"s001": "viva"}) == ["variante del genoma sin ganar el torneo"]
    assert why_not("arbitrage", good, {}) == ["es una medición, no una estrategia"]
