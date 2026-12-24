"""Velas de 1 min del historial público de OKX (candlesticks/daily) → rango de 30 min y de 4 h y volumen de 24 h por
minuto, sin mirar al futuro (el valor del minuto m usa solo velas que empezaron antes de m)."""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

import numpy as np


def load_candles(folder: Path, inst: str):
    rows = []
    for f in sorted(folder.glob(f"{inst}-candlesticks-*.zip")):
        with zipfile.ZipFile(f) as z:
            for m in z.namelist():
                rd = csv.reader(io.TextIOWrapper(z.open(m), encoding="utf-8"))
                next(rd, None)
                for r in rd:
                    rows.append((int(r[8]) // 1000, float(r[2]), float(r[3]), float(r[7])))
    if not rows:
        return None
    a = np.array(sorted(set(rows)), dtype=float)
    return a


def features(a: np.ndarray):
    """Devuelve (m0, rng30, rng4h, vol24) por minuto desde m0 (primer minuto con vela)."""
    m0 = int(a[0, 0]) // 60
    M = int(a[-1, 0]) // 60 - m0 + 2
    hi = np.full(M, np.nan)
    lo = np.full(M, np.nan)
    vq = np.zeros(M)
    k = (a[:, 0] // 60).astype(int) - m0
    hi[k], lo[k], vq[k] = a[:, 1], a[:, 2], a[:, 3]

    def roll(w):
        """out[m] = máx(hi[m−w:m]) / mín(lo[m−w:m]) − 1 (solo velas ya cerradas antes de m)."""
        from numpy.lib.stride_tricks import sliding_window_view
        H = np.concatenate([np.full(w, -np.inf), np.where(np.isnan(hi), -np.inf, hi)])
        Lo = np.concatenate([np.full(w, np.inf), np.where(np.isnan(lo), np.inf, lo)])
        mh = sliding_window_view(H, w).max(axis=1)[:M]  # ventana [m−w, m) en índices originales
        ml = sliding_window_view(Lo, w).min(axis=1)[:M]
        with np.errstate(all="ignore"):
            out = np.where(np.isfinite(mh) & np.isfinite(ml) & (ml > 0), mh / ml - 1, np.nan)
        return out
    cs = np.concatenate([[0.0], np.cumsum(vq)])
    mm = np.arange(M)
    vol24 = cs[mm] - cs[np.maximum(mm - 1440, 0)]
    return m0, roll(30), roll(240), vol24


def build(folder: Path, insts) -> dict:
    out = {}
    for inst in insts:
        a = load_candles(folder, inst)
        if a is not None:
            out[inst] = features(a)
    return out
