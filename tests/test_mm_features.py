"""La pieza C debe encontrar una relación que sabemos que existe y no mirar al futuro."""
import importlib.util
import sqlite3
import sys
from pathlib import Path

import numpy as np

from edge_lab.ledger import Ledger
from edge_lab.recorder import SCHEMA

spec = importlib.util.spec_from_file_location("mmf", Path(__file__).parent.parent / "research" / "mm_features.py")
argv, sys.argv = sys.argv, ["x"]
F = importlib.util.module_from_spec(spec)
spec.loader.exec_module(F)
sys.argv = argv

T0 = 1_797_300_000  # 2026-12-15 UTC


def build(tmp_path, n=400, seed=1):
    rng = np.random.default_rng(seed)
    (tmp_path / "market").mkdir()
    led = Ledger(tmp_path / "ledger.sqlite")
    days = {}
    for k in range(n):
        t = T0 + k * 400
        day = F.datetime.fromtimestamp(t, F.timezone.utc).strftime("%Y-%m-%d")
        if day not in days:
            c = sqlite3.connect(tmp_path / "market" / f"{day}.sqlite")
            c.executescript(SCHEMA)
            days[day] = c
        c = days[day]
        against = rng.random() < 0.5  # en la mitad, presión vendedora fuerte justo antes de comprar
        for s in range(t - 300, t):
            c.execute("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)", (s, "X", 100.0, 100.1, 1.0, 1.0))
            sell = 5.0 if (against and s >= t - 10) else 1.0
            c.execute("INSERT INTO trades_1s VALUES (?,?,?,?,?,?,?,?)", (s, "X", 1.0, sell, 2, 100.05, 100.1, 100.0))
        # lo que pasa DESPUÉS de entrar no debe influir en las variables
        for s in range(t, t + 60):
            c.execute("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)", (s, "X", 50.0, 50.1, 9.0, 0.1))
        bad = against if rng.random() < 0.9 else not against
        led.record_round_trip(strategy="market_maker_v2", inst="X", day=day, status="closed", entry_ts=t + 0.5,
                              exit_ts=t + 30, entry_px=100.0, exit_px=100.0, qty=1.0,
                              gross_ret=-0.01 if bad else 0.001, net_ret=-0.01 if bad else 0.001, fees=0.0,
                              ideal_ret=None, note="long taker-stop" if bad else "long maker")
    for c in days.values():
        c.commit()
    return tmp_path


def test_features_use_only_the_past_and_find_the_signal(tmp_path):
    root = build(tmp_path)
    t = F.load_trips(root)
    rec = F.Recorder(root)
    f = F.features(next(t.itertuples()), rec)
    assert f["ret_60"] == 0 and f["imb_l1"] == 0  # los precios de después (50) no se ven
    d = F.pd.concat([t, F.pd.DataFrame([F.features(r, rec) for r in t.itertuples()])], axis=1)
    assert F.auc(-d.flow_10.to_numpy(), d.bad.to_numpy()) > 0.8  # más presión en contra → más MAL
    wf = F.walk_forward(d)
    ok = wf.dropna(subset=["auc"])
    assert len(ok) >= 3 and (ok.auc > 0.75).all() and (ok.neto_quedan > ok.neto_todas).all()


def test_ofi_sign():
    df = F.pd.DataFrame({"bid": [100, 100.1], "ask": [100.2, 100.2], "bid_sz": [1, 3], "ask_sz": [1, 1]})
    assert F.ofi(df)[1] == 3  # sube la compra: presión compradora positiva
