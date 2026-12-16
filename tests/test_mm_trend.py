"""El análisis de tendencia larga no debe mirar al futuro y debe filtrar lo que dice cada regla."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from edge_lab.ledger import Ledger

spec = importlib.util.spec_from_file_location("mmt", Path(__file__).parent.parent / "research" / "mm_trend.py")
argv, sys.argv = sys.argv, ["x"]
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
sys.argv = argv

T0 = 1_797_300_000
X = "AAA-USDT-SWAP"


def candles_rising(start=T0 - 6 * 3600, end=T0 + 8 * 3600):
    idx = np.arange(start, end, 60)
    px = 100 * (1 + 0.0002) ** ((idx - start) / 60)  # sube ~1,2 % por hora
    return pd.DataFrame({"o": px, "h": px * 1.0005, "l": px * 0.9995, "c": px}, index=idx)


def test_against_trend_sign_and_no_lookahead():
    c = candles_rising()
    short = M.against_trend(c, T0, -1, 4)
    long_ = M.against_trend(c, T0, 1, 4)
    assert short > 0.04 and long_ < -0.04  # corto contra una subida de ~4,9 % en 4 h
    c2 = c.copy()
    c2.loc[T0:, ["o", "h", "l", "c"]] *= 2  # el futuro (y el minuto de entrada) no cambian nada
    assert M.against_trend(c2, T0 + 30, -1, 4) == M.against_trend(c, T0 + 30, -1, 4)


def test_rules_end_to_end(tmp_path):
    led = Ledger(tmp_path / "ledger.sqlite")
    c = candles_rising()
    for k in range(12):
        ts = T0 + k * 600
        side = "short" if k % 3 == 0 else "long"
        for strat in ("market_maker_v4", "market_maker_v7"):
            led.record_round_trip(strategy=strat, inst=X, day="2026-12-15", status="closed", entry_ts=ts,
                                  entry_px=float(c.loc[int(ts // 60 * 60)].c), exit_ts=ts + 60,
                                  exit_px=100.0, qty=0.3, gross_ret=0.001, net_ret=0.0006 if side == "long" else -0.03,
                                  fees=0.0, ideal_ret=0.0014, note=f"{side} maker")
    e, losses = M.C.load(tmp_path)
    a = M.add_trend(M.C.annotate(e, losses, {X: c}), {X: c}).dropna(subset=["net"])
    r = M.trend_rules(a)
    shorts = int((a.side == -1).sum())
    assert r.loc["contra > 2% en 4 h", "quita"] == shorts  # solo quita los cortos contra la subida
    lim = M.loss_limit_rules(a, M.load_trips(tmp_path))
    assert lim.loc["sin límite", "quita"] == 0 and lim.loc["pierde > 2% → 24 h fuera", "quita"] > 0
