"""Seguir ráfagas: la señal es la de features.py, ve una continuación plantada y no gana si no la hay."""
import importlib.util
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from edge_lab.brain import features as F
from edge_lab.brain.data import load_micro
from edge_lab.recorder import SCHEMA

spec = importlib.util.spec_from_file_location("ff", Path(__file__).parent.parent / "research" / "flow_follow.py")
FF = importlib.util.module_from_spec(spec)
spec.loader.exec_module(FF)

T0 = 1_797_292_800  # medianoche UTC


def build(tmp: Path, follow: bool, seed: int = 3, days: int = 2) -> Path:
    """Una moneda con ráfagas compradoras cada ~10 min. Con follow, el precio sube 0,4 % en los 60 s siguientes."""
    rng = np.random.default_rng(seed)
    (tmp / "market").mkdir(parents=True, exist_ok=True)
    secs = days * 86400
    ts = np.arange(T0, T0 + secs)
    r = rng.normal(0, 1e-5, secs)
    n = rng.poisson(2, secs).astype(float)
    buy, sell = rng.exponential(1, secs), rng.exponential(1, secs)
    for b in range(1200, secs - 600, 600):
        n[b:b + 8] += 60
        buy[b:b + 8] += 40
        if follow:
            r[b + 9:b + 69] += 0.004 / 60
    mid = 100 * np.exp(np.cumsum(r))
    for d in range(days):
        c = sqlite3.connect(tmp / "market" / f"{pd.Timestamp(T0 + d * 86400, unit='s'):%Y-%m-%d}.sqlite")
        c.executescript(SCHEMA)
        k = slice(d * 86400, (d + 1) * 86400)
        c.executemany("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)",
                      [(int(a), "AAA-USDT-SWAP", x * 0.99995, x * 1.00005, 5.0, 5.0) for a, x in zip(ts[k], mid[k])])
        c.executemany("INSERT INTO trades_1s VALUES (?,?,?,?,?,?,?,?)",
                      [(int(a), "AAA-USDT-SWAP", float(bu), float(se), int(nn), x, x, x)
                       for a, x, bu, se, nn in zip(ts[k], mid[k], buy[k], sell[k], n[k])])
        c.commit()
        c.close()
    return tmp


def test_candidates_match_features(tmp_path):
    m = load_micro(build(tmp_path, follow=False, days=1) / "market", "AAA-USDT-SWAP")
    cand = FF.candidates(m, 3.0, 0.5)
    assert len(cand) > 50
    for c in cand.sample(10, random_state=0).itertuples():
        f = F.micro_features(m, int(c.t))
        assert np.isclose(f["rush_10"], c.rush_10) and c.side == 1


def test_planted_continuation_passes(tmp_path):
    v = FF.run(build(tmp_path, follow=True))
    assert v and all(v.values())


def test_no_continuation_does_not_pass(tmp_path):
    v = FF.run(build(tmp_path, follow=False))
    assert not all(v.values())
