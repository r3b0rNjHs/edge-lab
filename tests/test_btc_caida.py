"""research/btc_caida.py: los sucesos de caída de BTC (idea btc-caida-oportunidades)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import btc_caida as bc  # noqa: E402


def test_hourly_events_need_2pct_and_24h_apart():
    grid = np.arange(0, 100 * 3600, 3600, dtype=np.int64)
    b = np.full(100, 100.0)
    b[10:] = 97.0          # −3 % en la hora 10: suceso
    b[20:] = 94.0          # otra caída 10 h después: no cuenta (24 h entre sucesos)
    b[40:] = 92.0          # −2,1 % a las 30 h del primero: cuenta
    b[60:] = 91.0          # −1,1 %: no llega
    assert bc._events(grid, b, daily=False) == [10, 40]


def test_daily_event_is_last_hour_of_the_day():
    grid = np.arange(0, 72 * 3600, 3600, dtype=np.int64)
    b = np.full(72, 100.0)
    b[30:48] = 94.0        # el segundo día cierra un −6 % frente al primero
    ev = bc._events(grid, b, daily=True)
    assert ev == [47] and grid[47] // 86400 == 1


def test_measure_uses_only_past_beta_and_finds_the_overreaction(tmp_path):
    rng = np.random.default_rng(0)
    n = 900
    grid = (np.arange(n) * 3600 + 1_600_000_000 // 3600 * 3600).astype(np.int64)
    rb = rng.normal(0, 0.003, n)
    rb[800] = -0.03                                    # el suceso
    b = 100 * np.cumprod(1 + rb)
    np.savez(tmp_path / "BTCUSDT.npz", ts=grid, close=b, qvol=np.full(n, 1e6))
    for k in range(12):
        r = rb + rng.normal(0, 0.002, n)
        if k < 4:
            r[800] = -0.08                             # caen de más…
            r[801:825] += 0.05 / 24                    # …y vuelven un 5 % frente a BTC en 24 h
        np.savez(tmp_path / f"C{k}USDT.npz", ts=grid, close=10 * np.cumprod(1 + r), qvol=np.full(n, 1e6))
    bc.medir(tmp_path, tmp_path / "out")
    import json
    rows = json.loads((tmp_path / "out" / "sucesos.json").read_text())["hora de BTC ≤ −2 %"]
    e = next(r for r in rows if r["ts"] == int(grid[800]))
    assert e["n"] == 12 and e["d24"] > 0.03
