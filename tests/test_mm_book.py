"""Pieza C con la grabadora: ejecución solo si el precio atraviesa la orden, salida de la v4, sin mirar al futuro."""
import importlib.util
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from edge_lab.recorder import SCHEMA

spec = importlib.util.spec_from_file_location("mmb", Path(__file__).parent.parent / "research" / "mm_book.py")
argv, sys.argv = sys.argv, ["x"]
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
sys.argv = argv

T0 = 1_797_300_000


def series(n=6 * 3600, bid=100.0, ask=100.2):
    ts = np.arange(T0, T0 + n, dtype=float)
    b = pd.DataFrame({"ts": ts, "bid": bid, "ask": ask, "bid_sz": 5.0, "ask_sz": 5.0})
    t = pd.DataFrame({"ts": ts, "buy_vol": 1.0, "sell_vol": 1.0, "n": 2.0, "hi": ask, "lo": bid})
    return b, t


def test_no_fill_unless_price_crosses():
    b, t = series()
    assert B.simulate(b, t, T0 + 1000, 1, 100.0, 100.2) == {"filled": False}  # nadie vende por debajo de 100


def test_fill_then_target_then_stop_priority():
    b, t = series()
    t.loc[t.ts == T0 + 1010, "lo"] = 99.99  # alguien vende atravesando nuestra compra
    t.loc[t.ts == T0 + 1100, "hi"] = 100.25  # y luego compran por encima de nuestro objetivo (100,2)
    s = B.simulate(b, t, T0 + 1000, 1, 100.0, 100.2)
    assert s["filled"] and s["how"] == "objetivo" and np.isclose(s["net"], 100.2 / 100 - 1 - 2 * B.MAKER)
    t.loc[t.ts == T0 + 1100, "lo"] = 89.0  # en el mismo segundo también se desploma: gana el stop
    assert B.simulate(b, t, T0 + 1000, 1, 100.0, 100.2)["how"] == "stop"


def test_features_ignore_the_entry_second_and_future():
    b, t = series()
    f1 = B.features(b, t, T0 + 2000)
    b2 = b.copy()
    b2.loc[b2.ts >= T0 + 2000, ["bid_sz"]] = 1000.0  # el segundo de entrada y el futuro cambian
    assert B.features(b2, t, T0 + 2000) == f1


def test_build_end_to_end(tmp_path):
    (tmp_path / "market").mkdir()
    b, t = series(n=8 * 3600)
    t.loc[t.ts % 300 == 7, "lo"] = 99.99  # cada 5 min alguien vende atravesando
    t.loc[t.ts % 300 == 60, "hi"] = 100.25
    day = pd.Timestamp(T0, unit="s").strftime("%Y-%m-%d")
    c = sqlite3.connect(tmp_path / "market" / f"{day}.sqlite")
    c.executescript(SCHEMA)
    inst = "AAA-USDT-SWAP"
    c.executemany("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)",
                  [(int(r.ts), inst, r.bid, r.ask, r.bid_sz, r.ask_sz) for r in b.itertuples()])
    c.executemany("INSERT INTO trades_1s (ts, inst, buy_vol, sell_vol, n, vwap, hi, lo) VALUES (?,?,?,?,?,?,?,?)",
                  [(int(r.ts), inst, r.buy_vol, r.sell_vol, int(r.n), (r.hi + r.lo) / 2, r.hi, r.lo)
                   for r in t.itertuples()])
    c.commit()
    d, counts = B.build(tmp_path, 300)
    assert counts[inst][1] > 0 and len(d) == counts[inst][1]
    assert (d.side == 1).all()  # nadie compró atravesando la venta: los cortos no se ejecutan
    assert set(d.how) <= {"objetivo", "empate", "4 h", "stop"}
