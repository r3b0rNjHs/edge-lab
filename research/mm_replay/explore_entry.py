"""Exploratorio (fuera de la regla): con las operaciones de la v10 simulada (4 fases, agg_pes), ¿qué ve la entrada?"""
import sys, pickle, math
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_replay as mr
G = pickle.load(open('grid_res.pkl', 'rb'))
ds = pickle.load(open('grab_ds.pkl', 'rb'))
ext = pickle.load(open('candles_ext.pkl', 'rb'))
SPLIT = G and 1797638400
rows = [t for n, m, ph, tr in G['rows'] if n == 'v10' and m == 'agg_pes' for t in tr]
sig = {}
feat = []
for ts, net, ff, how, inst, pnl, dur in rows:
    d = ds.insts[inst]
    li = int(ts) - ds.t0 - d.off - 1
    if inst not in sig:
        mid = (d.bid + d.ask) / 2
        sig[inst] = (mr._roll_std_bp(mid, 60), mr._roll_std_bp(mid, 300))
    b, a = d.bid[li], d.ask[li]
    inner = mr.inner_spread_bp(b, a, d.tick)
    s60, s300 = sig[inst][0][li], sig[inst][1][li]
    e = ext.get(inst)
    m = int(ts // 60) - e[0] if e else -1
    r4 = e[2][m] if e and 0 <= m < len(e[2]) else math.nan
    r30 = e[1][m] if e and 0 <= m < len(e[1]) else math.nan
    tick_bp = d.tick / ((a + b) / 2) * 1e4
    imb = d.bsz[li] / (d.bsz[li] + d.asz[li])
    feat.append((ts, net, inner, s60, s300, r30, r4, tick_bp, imb, dur))
F = np.array(feat)
def table(col, name, qs=(0, .2, .4, .6, .8, 1)):
    x = F[:, col]; ok = ~np.isnan(x)
    edges = np.quantile(x[ok], qs)
    print(f"\n{name}: quintiles (n · media % · sustos % · media sin sustos % · H1 media · H2 media)")
    for lo, hi in zip(edges[:-1], edges[1:]):
        sel = ok & (x >= lo) & (x <= hi)
        net = F[sel, 1]; h1 = F[sel & (F[:, 0] < SPLIT), 1]; h2 = F[sel & (F[:, 0] >= SPLIT), 1]
        print(f"  {lo:9.3g} – {hi:9.3g}: {len(net):5d} · {100*net.mean():+.3f} · {100*np.mean(net<-0.02):4.1f} · {100*net[net>=-0.02].mean():+.3f} · {100*h1.mean():+.3f} · {100*h2.mean():+.3f}")
print('operaciones', len(F))
F = np.column_stack([F, F[:, 2] / np.maximum(F[:, 3], 1e-9), F[:, 2] / np.maximum(F[:, 4], 1e-9)])
table(2, 'spread interior (pb)')
table(3, 'σ 1 s en 60 s (pb)')
table(10, 'spread / σ60')
table(11, 'spread / σ300')
table(5, 'rango 30 min (velas)')
table(6, 'rango 4 h (velas)')
table(7, 'tick (pb)')
table(8, 'desequilibrio bid_sz/(bid+ask)')
