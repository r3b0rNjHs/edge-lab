import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))

import btc_caida_minutos as m  # noqa: E402


def test_events_first_minute_and_cooldown():
    n = 2000
    ts = np.arange(n, dtype=np.int64) * 60_000
    close = np.full(n, 100.0)
    close[100:] = 98.0          # cae un 2 % en el minuto 100
    close[200:] = 96.0          # otra caída a los 100 min: dentro de las 6 h, no cuenta
    close[600:] = 94.0          # a los 500 min: sí cuenta
    assert m.events(close, ts) == [100, 600]


def test_events_skip_gaps():
    ts = np.arange(300, dtype=np.int64) * 60_000
    ts[100:] += 3_600_000       # falta una hora: el «15 min antes» no es de verdad
    close = np.full(300, 100.0)
    close[100:] = 97.0
    assert m.events(close, ts) == []


def test_beta_recovers_slope(tmp_path):
    rng = np.random.default_rng(0)
    h = 800
    ts = np.arange(h, dtype=np.int64) * 3600
    rb = rng.normal(0, 0.01, h)
    btc = 100 * np.exp(np.cumsum(rb))
    alt = 10 * np.exp(np.cumsum(1.5 * rb + rng.normal(0, 0.002, h)))
    np.savez(tmp_path / "X.npz", ts=ts, close=alt)
    b = m.beta(tmp_path / "X.npz", dict(zip(ts.tolist(), btc.tolist())), int(ts[-1]) + 3600)
    assert abs(b - 1.5) < 0.05
    assert m.beta(tmp_path / "X.npz", dict(zip(ts.tolist(), btc.tolist())), int(ts[500])) is None   # < 600 horas
