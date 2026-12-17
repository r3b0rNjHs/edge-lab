"""Prueba del libro sobre entradas reales: ve una señal plantada en el flujo, no ve el futuro y sabe decir «esperar»."""
import importlib.util
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from edge_lab.ledger import SCHEMA as LEDGER_SCHEMA
from edge_lab.recorder import SCHEMA

spec = importlib.util.spec_from_file_location("meb", Path(__file__).parent.parent / "research" / "mm_entry_book.py")
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)

T0 = 1_797_300_000  # medianoche UTC no hace falta: day_files abre cada día que toque


def build(tmp: Path, n_entries: int, plant: bool, toxic_after: bool = False, seed: int = 1) -> Path:
    """Una moneda grabada 2 días y n entradas de dos versiones. Con plant, antes de cada entrada tóxica hay ventas
    agresivas (flujo en contra de un largo). Con toxic_after, la señal está DESPUÉS de entrar (no se puede usar)."""
    rng = np.random.default_rng(seed)
    (tmp / "market").mkdir(parents=True, exist_ok=True)
    secs = 2 * 86400
    ts = np.arange(T0, T0 + secs)
    mid = 100 * np.exp(np.cumsum(rng.normal(0, 2e-5, secs)))
    buy, sell = rng.exponential(1.0, secs), rng.exponential(1.0, secs)
    entries = np.sort(rng.choice(np.arange(T0 + 4000, T0 + secs - 600, 30), n_entries, replace=False))
    toxic = rng.random(n_entries) < 0.3
    for e, tx in zip(entries, toxic):
        if plant and tx:
            k = slice(e - T0 + (1 if toxic_after else -12), e - T0 + (12 if toxic_after else -2))
            sell[k] += 25.0
    for p in sorted({int(x // 86400) for x in ts}):
        day = pd.Timestamp(p * 86400, unit="s").strftime("%Y-%m-%d")
        c = sqlite3.connect(tmp / "market" / f"{day}.sqlite")
        c.executescript(SCHEMA)
        k = (ts // 86400) == p
        for inst, m in (("AAA-USDT-SWAP", mid), ("BTC-USDT-SWAP", mid * 900)):
            c.executemany("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)",
                          [(int(a), inst, b * 0.9993, b * 1.0007, 5.0, 5.0) for a, b in zip(ts[k], m[k])])
            c.executemany("INSERT INTO trades_1s VALUES (?,?,?,?,?,?,?,?)",
                          [(int(a), inst, float(bu), float(se), 3, b, b * 1.0002, b * 0.9998)
                           for a, b, bu, se in zip(ts[k], m[k], buy[k], sell[k])])
        c.commit()
        c.close()
    led = sqlite3.connect(tmp / "ledger.sqlite")
    led.executescript(LEDGER_SCHEMA)
    rows = []
    for e, tx in zip(entries, toxic):
        for v in ("market_maker_v4", "market_maker_v9"):
            net = -0.01 if tx else 0.001
            rows.append((v, "AAA-USDT-SWAP", "d", "closed", float(e) + 0.4, float(e) + 300, 100.0, 100.0, 1.0,
                         net, net, 0.04, 0.0, "long taker-stop" if tx else "long maker"))
    led.executemany("INSERT INTO round_trips (strategy, inst, day, status, entry_ts, exit_ts, entry_px, exit_px, qty, "
                    "gross_ret, net_ret, fees, ideal_ret, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    led.commit()
    return tmp


def verdict(rows):
    df = pd.DataFrame(rows)
    return {m: bool(g.cumple.all()) for m, g in df.groupby("modelo")}, df


def test_sees_a_planted_signal_in_the_flow(tmp_path):
    v, df = verdict(E.run(build(tmp_path, 400, plant=True)))
    assert v["logística (todo)"] and (df.auc > 0.8).all()


def test_signal_after_entry_is_invisible(tmp_path):
    v, df = verdict(E.run(build(tmp_path, 400, plant=True, toxic_after=True)))
    assert not any(v.values()) and (df.auc < 0.65).all()


def test_too_few_entries_says_wait(tmp_path):
    assert E.run(build(tmp_path, 60, plant=True)) == []
