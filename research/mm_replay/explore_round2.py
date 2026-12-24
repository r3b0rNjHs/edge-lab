"""Exploratorio (después de ver la rejilla: NO cuenta para la regla). Candidatas para la siguiente regla prerregistrada."""
import sys, pickle
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grid as g, mm_replay as mr
import multiprocessing as mp
g._DS = pickle.load(open('grab_ds.pkl', 'rb'))
g._DS.insts = {k: v for k, v in g._DS.insts.items() if k.endswith('-USDT-SWAP')}
g._EXT = pickle.load(open('candles_ext.pkl', 'rb'))
B = g.BASE
P = [replace(B, name='v10'), replace(B, name='spread ≥ 16 pb', min_inner_bp=16), replace(B, name='spread ≥ 20 pb', min_inner_bp=20),
     replace(B, name='freno 30 min ≥ 10%', brake30=0.10), replace(B, name='spread ≥ 16 pb + freno 30 min ≥ 10%', min_inner_bp=16, brake30=0.10),
     replace(B, name='spread ≥ 12 + 2σ60 + freno 30 min ≥ 10%', vol_widen_k=2, vol_secs=60, brake30=0.10),
     replace(B, name='spread ≥ 16 pb + 2σ60', min_inner_bp=16, vol_widen_k=2, vol_secs=60)]
jobs = [(p, m, ph) for p in P for m in ('agg_pes', 'agg') for ph in g.PHASES]
with mp.get_context('fork').Pool(4) as pool:
    rows = pool.map(g._job, jobs)
ev = g.evaluate(rows, 46 + len(P) - 1)
print(g.render(ev))
pickle.dump(rows, open('round2.pkl', 'wb'))
