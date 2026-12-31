"""Barrido de liquidez del máximo/mínimo del día anterior y vuelta dentro (idx-barrido-liquidez, regla fijada antes en ideas.json, 31-12-2026).

Uso:  python research/indices_barrido.py <carpeta con sp500.csv.gz y nasdaq100.csv.gz> [barajados=20]

Datos de research/indices_minuto.py histdata (hora de Nueva York). Rendimiento por operación en % del nocional, sin apalancamiento.
Control: la misma regla en días barajados (las velas de un minuto de cada día en orden al azar, con el mismo PDH/PDL).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from indices_intradia import COSTS, M, fmt, load, stats  # noqa: E402

A, B = M(9, 30), M(15, 59)
WIN_END = M(11, 30)
WAIT = 15


def day_trade(o, h, l, c, pdh, pdl):
    """o, h, l, c: arrays de 9:30 a 15:59 (un valor por minuto). Devuelve el rendimiento o None."""
    n = len(c)
    last = WIN_END - A
    up = np.flatnonzero(h[: last + 1] > pdh)
    dn = np.flatnonzero(l[: last + 1] < pdl)
    i_up = up[0] if len(up) else n
    i_dn = dn[0] if len(dn) else n
    if i_up == n and i_dn == n:
        return None
    # cada barrido mira su vuelta dentro en los 15 minutos siguientes; vale la primera entrada que salte
    cands = []
    for side, i0 in ((-1, i_up), (1, i_dn)):
        if i0 == n:
            continue
        for j in range(i0, min(i0 + WAIT, n - 1) + 1):
            back = c[j] < pdh if side == -1 else c[j] > pdl
            if back:
                ext = h[i0: j + 1].max() if side == -1 else l[i0: j + 1].min()
                cands.append((j, side, ext))
                break
    if not cands:
        return None
    j, side, ext = min(cands)
    entry = c[j]
    hit = np.flatnonzero(h[j + 1:] >= ext) if side == -1 else np.flatnonzero(l[j + 1:] <= ext)
    if len(hit):
        return side * (ext / entry - 1)
    return side * (c[n - 1] / entry - 1)


def run(close, high, low, opn, shuffle_seed=None):
    rng = np.random.default_rng(shuffle_seed) if shuffle_seed is not None else None
    cols = list(range(A, B + 1))
    C = close[cols].to_numpy()
    H = high[cols].to_numpy()
    L = low[cols].to_numpy()
    O = opn[cols].to_numpy()
    days = list(close.index)
    dd = pd.Series(pd.to_datetime(days))
    out = {}
    for i in range(1, len(days)):
        if (dd[i] - dd[i - 1]).days > 4:
            continue
        ph, pl = np.nanmax(H[i - 1]), np.nanmin(L[i - 1])
        c, h, l, o = C[i], H[i], L[i], O[i]
        ok = np.isfinite(c) & np.isfinite(h) & np.isfinite(l) & np.isfinite(o)
        if ok.mean() < 0.9 or not np.isfinite(ph) or not np.isfinite(pl) or not ok[-1] or not ok[0]:
            continue
        if rng is not None:
            # velas del día en orden al azar, encadenadas desde la apertura (se conservan el hueco de apertura y la forma de cada vela)
            prev = np.concatenate([[o[0]], c[:-1]])
            gap = np.where(ok, o / prev, 1.0)
            rel_h, rel_l, rel_c = np.where(ok, h / o, 1), np.where(ok, l / o, 1), np.where(ok, c / o, 1)
            idx = rng.permutation(len(c))
            g, rh, rl, rc = gap[idx], rel_h[idx], rel_l[idx], rel_c[idx]
            g[0] = 1.0  # la primera vela abre donde abrió el día
            c2 = o[0] * np.cumprod(g * rc)
            o2 = c2 / rc
            o, h, l, c = o2, o2 * rh, o2 * rl, c2
        else:
            # minutos sin dato: la vela se queda en el último cierre (no puede barrer ni salir)
            c = pd.Series(c).ffill().to_numpy()
            h = np.where(np.isfinite(h), h, c)
            l = np.where(np.isfinite(l), l, c)
        r = day_trade(o, h, l, c, ph, pl)
        if r is not None:
            out[days[i]] = r
    return pd.Series(out, dtype=float)


def main(folder: Path, nshuf: int) -> None:
    for name in ("sp500", "nasdaq100"):
        close, high, low, opn = load(folder / f"{name}.csv.gz")
        keep = pd.to_datetime(close.index) >= "2010-12-25"
        close, high, low, opn = close[keep], high[keep], low[keep], opn[keep]
        r = run(close, high, low, opn)
        r = r[pd.to_datetime(r.index) >= "2011-01-01"]
        yr = pd.to_datetime(r.index).year
        print(f"\n=== {name}: {len(close)} sesiones, {len(r)} operaciones · bruto {r.mean() * 1e4:+.2f} pb ===")
        for cost in COSTS:
            print(f"   coste {cost * 1e4:.0f} pb  todo    {fmt(stats(r, cost))}")
        print(f"   coste 3 pb  2011-18 {fmt(stats(r[yr <= 2018], COSTS[0]))}")
        print(f"   coste 3 pb  2019-26 {fmt(stats(r[yr >= 2019], COSTS[0]))}")
        by = (r - COSTS[0]).groupby(yr).mean() * 1e4
        print("   por año (pb, 3 pb):", " ".join(f"{y}:{v:+.1f}" for y, v in by.items()))
        ctrl = []
        for s in range(nshuf):
            rc = run(close, high, low, opn, shuffle_seed=s)
            rc = rc[pd.to_datetime(rc.index) >= "2011-01-01"]
            ctrl.append((rc.mean() * 1e4, len(rc)))
        m = np.array([x[0] for x in ctrl])
        print(f"   control barajado ({nshuf}): bruto medio {m.mean():+.2f} pb · p95 {np.percentile(m, 95):+.2f} · máx {m.max():+.2f} · "
              f"operaciones ~{int(np.mean([x[1] for x in ctrl]))} · la de verdad {'POR ENCIMA' if r.mean() * 1e4 > np.percentile(m, 95) else 'no supera'} del p95")


if __name__ == "__main__":
    main(Path(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 20)
