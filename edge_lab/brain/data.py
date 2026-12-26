"""Leer la grabadora como arrays del cerebro (igual que los guarda el motor en vivo)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from .features import Micro


def day_files(market_dir: Path, t0: float, t1: float) -> list[Path]:
    out = []
    d = int(t0 // 86400)
    while d * 86400 <= t1:
        p = market_dir / f"{datetime.fromtimestamp(d * 86400, timezone.utc):%Y-%m-%d}.sqlite"
        if p.exists():
            out.append(p)
        d += 1
    return out


def instruments(market_dir: Path) -> list[str]:
    out: set[str] = set()
    for p in sorted(market_dir.glob("*.sqlite")):
        c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        out |= {r[0] for r in c.execute("SELECT DISTINCT inst FROM bbo_1s")}
        c.close()
    return sorted(out)


def load_micro(market_dir: Path, inst: str, t0: float | None = None, t1: float | None = None) -> Micro:
    """Todo lo grabado de `inst` entre t0 y t1 (o todo), ordenado y sin segundos repetidos."""
    files = day_files(market_dir, t0, t1) if t0 is not None and t1 is not None else sorted(market_dir.glob("*.sqlite"))
    lo, hi = (t0 if t0 is not None else -1e18), (t1 if t1 is not None else 1e18)
    b, t, lq, k5 = [], [], [], []
    for p in files:
        c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        b += c.execute("SELECT ts, bid, ask, bid_sz, ask_sz FROM bbo_1s WHERE inst=? AND ts>=? AND ts<=?",
                       (inst, lo, hi)).fetchall()
        t += c.execute("SELECT ts, buy_vol, sell_vol, n, hi, lo, vwap FROM trades_1s WHERE inst=? AND ts>=? AND ts<=?",
                       (inst, lo, hi)).fetchall()
        lq += c.execute("SELECT ts, CASE WHEN pos_side='long' THEN 1 ELSE 0 END, px*sz FROM liquidations "
                        "WHERE inst=? AND ts>=? AND ts<=?", (inst, lo, hi)).fetchall()
        if c.execute("SELECT 1 FROM sqlite_master WHERE name='book5_1s'").fetchone():  # desde el 25-12-2026
            k5 += c.execute("SELECT ts, bid5_sz, ask5_sz FROM book5_1s WHERE inst=? AND ts>=? AND ts<=?",
                            (inst, lo, hi)).fetchall()
        c.close()

    def arr(rows, k):
        a = np.array(rows, dtype=float).reshape(-1, k)
        if len(a):
            a = a[np.argsort(a[:, 0], kind="stable")]
            if k != 3:  # libro y operaciones: un segundo, una fila
                a = a[np.r_[True, np.diff(a[:, 0]) > 0]]
        return a
    B, T, L = arr(b, 5), arr(t, 7), arr(lq, 3)
    K = arr(k5, 3)
    return Micro(B[:, 0], B[:, 1], B[:, 2], B[:, 3], B[:, 4],
                 T[:, 0], T[:, 1], T[:, 2], T[:, 3], T[:, 4], T[:, 5], T[:, 6],
                 L[:, 0], L[:, 1], L[:, 2], K[:, 0], K[:, 1], K[:, 2])
