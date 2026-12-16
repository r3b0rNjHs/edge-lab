"""El estudio de régimen no debe mirar al futuro y debe simular la salida de la v4 de forma conservadora."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("mmr", Path(__file__).parent.parent / "research" / "mm_regime.py")
argv, sys.argv = sys.argv, ["x"]
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
sys.argv = argv


def flat(n=3000, px=100.0):
    idx = np.arange(n) * 60
    return pd.DataFrame({"o": px, "h": px * 1.002, "l": px * 0.998, "c": px, "usd": 1e4}, index=idx)


def test_target_hit_in_flat_market_wins_spread():
    c = flat()
    net, how, _ = R.simulate(c, 100, 1)
    assert how == "objetivo" and np.isclose(net, R.SPREAD - 2 * R.MAKER)


def test_stop_wins_when_same_minute_and_crash():
    c = flat()
    c.iloc[101, c.columns.get_loc("l")] = 80.0  # desplome en el minuto siguiente; también toca el objetivo
    net, how, _ = R.simulate(c, 100, 1)
    assert how == "stop" and net < -0.10
    net_s, how_s, _ = R.simulate(c, 100, -1)
    assert how_s == "objetivo"  # el corto gana


def test_features_use_only_the_past():
    rng = np.random.default_rng(0)
    c = flat()
    c["c"] = 100 * np.exp(np.cumsum(rng.normal(0, 0.001, len(c))))
    c["h"], c["l"] = c.c * 1.001, c.c * 0.999
    f1 = R.features(c)
    c2 = c.copy()
    c2.iloc[2000:, :4] *= 3  # cambiar el futuro
    f2 = R.features(c2)
    pd.testing.assert_frame_equal(f1.iloc[:2000], f2.iloc[:2000])


def test_walk_forward_picks_rule_that_avoids_planted_losses():
    rng = np.random.default_rng(1)
    n = 20000
    d = pd.DataFrame({"ts": np.arange(n) * 300, "side": 1, "inst": "X", "how": "objetivo"})
    for f in R.FEATURES:
        d[f] = rng.normal(size=n)
    d["net"] = 0.001
    bad = d.vol_ratio > 2.0  # las pérdidas llegan con volatilidad alta
    d.loc[bad, "net"] = -0.05
    wf = R.walk_forward(d, block_days=10)
    assert len(wf) >= 3 and (wf.con_regla > wf.sin_parar).all()
    assert wf.regla.str.contains("vol_ratio >").all()
