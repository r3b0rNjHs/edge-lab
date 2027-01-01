"""Cazar mechas apalancado con la pérdida con techo (idea mechas-techo-diario, 1-1-2027; regla en research/ideas.json).
  python research/mechas_techo.py CARPETA   (con lev_okx_ctx.npz, lev_bnhist_ctx.npz y lev_bn2020_ctx.npz)
Margen aislado f por compra (la liquidación se lleva f), como mucho N compras abiertas a la vez y tope diario T = N·f."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import mechas_apalancadas as ma  # noqa: E402

S = sys.argv[1] if len(sys.argv) > 1 else "."


def sim(tr, f, L, N, T, t0=None, t1=None):
    eq, peak, dd, liq = 1.0, 1.0, 0.0, 0
    opened = []  # (salida, margen, resultado, peor momento)
    dstart, dday, dloss = 1.0, None, 0.0
    for ts, r, mae, _ in tr:
        if (t0 is not None and ts < t0) or (t1 is not None and ts >= t1):
            continue
        keep = []
        for x, mg, pnl, w in opened:
            if x <= ts:
                eq += pnl
                if x // 86400 == ts // 86400:
                    dloss += min(pnl, 0)
            else:
                keep.append((x, mg, pnl, w))
        opened = keep
        peak = max(peak, eq); dd = min(dd, eq / peak - 1)
        if eq <= 1e-4:
            break
        d = ts // 86400
        if d != dday:
            dday, dstart, dloss = d, eq, 0.0
        worst_open = sum(w for *_, w in opened)
        if len(opened) >= N or (-(dloss + worst_open)) >= T * dstart:
            continue
        mg = f * eq
        if L > 1 and mae <= -(1 / L - ma.MMR):
            pnl = -mg; liq += 1; w = -mg
        else:
            pnl = mg * L * r; w = min(mg * L * mae, 0)
        opened.append((ts + 3600, mg, pnl, w))
    for x, mg, pnl, w in opened:
        eq += pnl
    peak = max(peak, eq); dd = min(dd, eq / peak - 1)
    return eq, dd, liq


def windows(tr, *a, win=60):
    a0, b0 = tr[0][0] // 86400, tr[-1][0] // 86400 - win
    return np.array([sim(tr, *a, d * 86400, (d + win) * 86400)[0] for d in range(a0, b0 + 1)])


def base(tr, t0=None, t1=None):
    """La base de papel: 10 % por compra a 1×, tope 100 % a la vez (sin N)."""
    return sim(tr, 0.10, 1.0, 10, 10.0, t0, t1)


def bwin(tr, win=60):
    a0, b0 = tr[0][0] // 86400, tr[-1][0] // 86400 - win
    return np.array([base(tr, d * 86400, (d + win) * 86400)[0] for d in range(a0, b0 + 1)])


def fmt(eq, dd, liq, w):
    return (f"final ×{eq:,.2f} · caída {dd:+.0%} · liq {liq:3d} | 60 d: mediana ×{np.median(w):.2f} · P(×2) {np.mean(w >= 2):.0%} · "
            f"P(×5) {np.mean(w >= 5):.0%} · P(perder la mitad) {np.mean(w <= 0.5):.1%}")


for name in ("lev_okx_ctx", "lev_bnhist_ctx", "lev_bn2020_ctx"):
    tr = ma.load(f"{S}/{name}.npz")
    print(f"\n=== {name} ({len(tr)} compras)")
    print(f"  base 10 % a 1×          {fmt(*base(tr), bwin(tr))}", flush=True)
    for L in (3, 5):
        for f in (0.03, 0.05):
            for N in (1, 2, 3):
                print(f"  L {L} · f {f:.0%} · N {N} · T {N * f:.0%}  {fmt(*sim(tr, f, L, N, N * f), windows(tr, f, L, N, N * f))}", flush=True)
