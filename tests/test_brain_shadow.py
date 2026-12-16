"""Fase 3 del cerebro: la sombra opina en vivo sin decidir, y se mide con la regla fijada."""

import json

import numpy as np

from edge_lab.brain import features as F
from edge_lab.brain.engine import BrainEngine
from edge_lab.brain.memory import Memory
from edge_lab.brain.model import Logistic
from edge_lab.brain.shadow import Shadow, report, summary_line
from edge_lab.summary import build_summary
from tests.test_brain import INST, T0, Sel, synth


def save_model(d, name="logistica_20261216.json", thr=0.02):
    r = np.random.default_rng(0)
    x = r.normal(size=(2000, 2))
    y = (r.random(2000) < 1 / (1 + np.exp(-(-4 + 2 * x[:, 0])))).astype(float)
    m = Logistic(["ret_300", "b_ret_5"]).fit(x, y)
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(json.dumps({"threshold": thr, "valid": False, **m.to_json()}))


def test_engine_adds_shadow_prediction(tmp_path):
    save_model(tmp_path / "models")
    mem = Memory(":memory:")
    eng = BrainEngine(mem, None, None, strategy=Sel(), shadow=Shadow(tmp_path / "models"))
    eng._watch = {INST, "BTC-USDT-SWAP"}
    bbo, tr, lq = synth()
    t1 = T0 + 2 * 3600
    eng.on_rows("bbo_1s", [r for r in bbo if r[0] < t1])
    eng.on_rows("trades_1s", [r for r in tr if r[0] < t1])
    f = eng.snapshot(INST, 1, t1)
    assert 0 < f["_p_logistica"] < 1 and f["_thr_logistica"] == 0.02 and f["_m_logistica"] == "logistica_20261216.json"
    # sin modelos la oportunidad se apunta igual, sin predicción
    eng2 = BrainEngine(mem, None, None, strategy=Sel(), shadow=Shadow(tmp_path / "nada"))
    eng2._watch, eng2.bbo, eng2.trades = eng._watch, eng.bbo, eng.trades
    g = eng2.snapshot(INST, 1, t1)
    assert g is not None and not any(k.startswith("_p_") for k in g)
    assert eng.summary()["shadow_models"] == ["logistica_20261216.json"]


def fill(mem, weeks, good=True):
    """Oportunidades valoradas con resultado: si `good`, el cerebro da riesgo alto justo a las pérdidas grandes."""
    r = np.random.default_rng(1)
    rows = []
    for i in range(int(weeks * 7 * 24)):
        big = int(r.random() < 0.03)
        p = (0.2 if big else 0.005) if good else float(r.random() * 0.04)
        f = {"_p_logistica": p, "_thr_logistica": 0.0099, "_m_logistica": "logistica_x.json"}
        out = dict(filled=1, net=-0.1 if big else 0.0009, how="t", bad=big, big=big, fill_ts=T0 + i * 3600)
        rows.append((T0 + i * 3600, INST, 1, "vivo_v4", "market_maker_v4", F.VERSION, f, out))
    mem.add_many(rows)


def test_report_applies_fixed_rule(tmp_path):
    mem = Memory(tmp_path / "a.sqlite")
    fill(mem, 2)
    assert "⏳" in "\n".join(report(mem, 0))
    mem2 = Memory(tmp_path / "b.sqlite")
    fill(mem2, 5)
    assert "✅ PASA" in "\n".join(report(mem2, 0))
    mem3 = Memory(tmp_path / "c.sqlite")
    fill(mem3, 5, good=False)
    assert "❌ no pasa" in "\n".join(report(mem3, 0))
    line = summary_line(mem2, T0 + 5 * 7 * 86400, 0)
    assert line.startswith("🧠") and "pérdidas grandes" in line
    assert "Cerebro a la sombra: todavía" in report(Memory(":memory:"), 0)[0]


def test_summary_shows_brain_line(tmp_path):
    from edge_lab.ledger import Ledger
    led = Ledger(tmp_path / "l.sqlite")
    text = build_summary({"strategies": {}}, led, T0, brain="🧠 Cerebro a la sombra: prueba")
    assert "🧠 Cerebro a la sombra: prueba" in text
