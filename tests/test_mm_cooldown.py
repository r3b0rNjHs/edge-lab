"""El análisis de la pausa tras pérdidas debe bloquear lo que dice cada política y comparar bien."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from edge_lab.ledger import Ledger

spec = importlib.util.spec_from_file_location("mmc", Path(__file__).parent.parent / "research" / "mm_cooldown.py")
argv, sys.argv = sys.argv, ["x"]
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
sys.argv = argv

T0 = 1_797_300_000
X = "AAA-USDT-SWAP"


def test_policies_block_as_described():
    losses = [(T0, 1)]  # pérdida de un largo en T0
    assert not C.p_none(T0 + 10, 1, losses, None)
    assert C.p_fixed(5)(T0 + 200, -1, losses, None) and not C.p_fixed(5)(T0 + 400, 1, losses, None)
    side = C.p_side(5)
    assert side(T0 + 100, 1, losses, None) and not side(T0 + 100, -1, losses, None)
    assert C.p_escalating(T0 + 60, 1, losses, None) and not C.p_escalating(T0 + 180, 1, losses, None)
    two = [(T0, 1), (T0 + 300, -1)]
    assert C.p_escalating(T0 + 300 + 600, 1, two, None)  # 2 pérdidas en 30 min → 15 min


def test_calm_policy_uses_only_closed_minutes():
    idx = np.arange(T0 - 7200, T0 + 3600, 60)
    c = pd.DataFrame({"o": 100.0, "h": 100.1, "l": 99.9, "c": 100.0}, index=idx)
    c.loc[T0 + 60, ["h", "l"]] = [103.0, 97.0]  # minuto agitado justo después de la pérdida
    losses = [(T0 + 30, 1)]
    assert C.p_calm(T0 + 130, 1, losses, c)  # el último minuto cerrado (T0+60) estaba agitado
    assert not C.p_calm(T0 + 190, 1, losses, c)  # el de T0+120 ya está tranquilo
    c.loc[T0 + 180, ["h", "l"]] = [110.0, 90.0]  # el minuto en curso no se puede usar
    assert not C.p_calm(T0 + 190, 1, losses, c)


def test_end_to_end_with_synthetic_trades(tmp_path):
    led = Ledger(tmp_path / "ledger.sqlite")
    idx = np.arange(T0 - 7200, T0 + 30000, 60)
    c = pd.DataFrame({"o": 100.0, "h": 100.3, "l": 99.7, "c": 100.0}, index=idx)
    for k in range(20):
        ts = T0 + k * 1000
        net = -0.01 if k % 5 == 0 else 0.001
        for strat in ("market_maker_v2", "market_maker_v4"):  # la misma entrada en dos versiones: cuenta una vez
            led.record_round_trip(strategy=strat, inst=X, day="2026-12-15", status="closed", entry_ts=ts,
                                  entry_px=100.0, exit_ts=ts + 30, exit_px=100.1, qty=0.3, gross_ret=0.001,
                                  net_ret=net, fees=0.0, ideal_ret=0.0014, note="long maker")
    e, losses = C.load(tmp_path)
    assert len(e) == 20 and len(losses) == 8
    a = C.annotate(e, losses, {X: c})
    assert a.net.notna().all() and (a.dt.dropna() >= 0).all()
    r = C.evaluate(a, losses, {X: c})
    assert r.loc["sin pausa", "operan"] == 20 and r.loc["sin pausa", "bloqueadas"] == 0
    assert r.loc["pausa 15 min (ambos lados)", "bloqueadas"] >= r.loc["pausa 5 min (ambos lados)", "bloqueadas"]
