"""Fase 2 del cerebro: los modelos recuperan una señal conocida y el entrenamiento hacia delante funciona."""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from edge_lab.brain import features as F
from edge_lab.brain.memory import Memory
from edge_lab.brain.model import Logistic, auc, load, threshold

ROOT = Path(__file__).resolve().parents[1]


def synthetic(n=6000, seed=1):
    r = np.random.default_rng(seed)
    x = r.normal(size=(n, 3))
    p = 1 / (1 + np.exp(-(-4 + 2.0 * x[:, 0])))  # solo la primera variable importa
    y = (r.random(n) < p).astype(float)
    x[r.random(n) < 0.05, 1] = np.nan  # huecos: se imputan
    return x, y


def test_logistic_finds_signal_and_roundtrips(tmp_path):
    x, y = synthetic()
    m = Logistic(["a", "b", "c"]).fit(x[:4000], y[:4000])
    p = m.predict(x[4000:])
    assert auc(p, y[4000:]) > 0.75
    assert m.importance()[0][0] == "a"
    f = tmp_path / "m.json"
    f.write_text(json.dumps(m.to_json()))
    assert np.allclose(load(f).predict(x[4000:]), p)


def test_threshold_is_break_even():
    net = np.array([0.001] * 98 + [-0.1] * 2)
    big = np.array([0] * 98 + [1] * 2)
    t = threshold(net, big)
    assert abs(t - 0.001 / 0.101) < 1e-6  # g/(g+L)


def test_brain_train_runs(tmp_path):
    mem = Memory(tmp_path / "brain" / "memory.sqlite")
    r = np.random.default_rng(3)
    t0 = 1_760_000_000
    rows = []
    for i in range(30 * 24 * 6):  # 30 días, cada 10 min
        ret = float(r.normal())
        big = int(ret > 1.5 and r.random() < 0.5)
        feats = {"b_ret_5": ret, "b_range_15": abs(float(r.normal())), "hour": (i // 6) % 24}
        out = dict(filled=1, net=-0.1 if big else 0.0009, how="t", bad=big, big=big, fill_ts=t0 + i * 600)
        rows.append((t0 + i * 600, "X-USDT-SWAP", 1, "historial", "t", F.VERSION, feats, out))
    mem.add_many(rows)
    out = subprocess.run([sys.executable, str(ROOT / "research" / "brain_train.py"), "--datos", str(tmp_path)],
                         capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stderr
    assert "logística" in out.stdout and "bloques" in out.stdout
    assert list((tmp_path / "brain" / "models").glob("logistica_*.json"))


def test_auc_ties_count_half():
    y = np.array([1, 0, 1, 0, 0])
    assert auc(np.zeros(5), y) == 0.5  # una variable constante no predice nada
    assert np.isclose(auc(np.array([1.0, 0, 1, 0, 1]), y), 5 / 6)  # 4 parejas ganadas y 2 empates de 6
