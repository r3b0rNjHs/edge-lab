"""ICT en velas de 15 min, 1 h y 4 h (agregadas desde las de 5 min)."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, __import__('os').path.dirname(__file__))
import ict
F = sys.argv[1] if len(sys.argv) > 1 else 'data/f5'  # velas de 5 min de Binance
def resample(d, m):
    g = d.copy(); g['k'] = (g['t'] // (m*60000))
    r = g.groupby('k').agg(t=('t','first'),o=('o','first'),h=('h','max'),l=('l','min'),c=('c','last'),v=('v','sum'))
    return r.reset_index(drop=True)
def stats(d, tr):
    if len(tr)==0: return '—'
    t=d['t'].to_numpy(); ti=t[tr[:,0].astype(int)]
    out=[]
    for nm,m in (('dis',ti<ict.SPLIT),('val',ti>=ict.SPLIT)):
        x=tr[m]
        if len(x)==0: out.append(f'{nm}: —'); continue
        R=x[:,3]; risk=x[:,4]
        fees=np.where(R>0,2*ict.MAKER,ict.MAKER+ict.TAKER+ict.SLIP)/risk
        out.append(f'{nm}: n {len(x):5d} bruto {(R+fees).mean():+.3f} neto {R.mean():+.3f} stop {risk.mean()*100:.2f}%')
    return ' | '.join(out)
for sym in ('BTCUSDT','ETHUSDT','SOLUSDT','XAUUSDT'):
    d5=ict.load(F,sym)
    for m,label in ((15,'15m'),(60,'1h'),(240,'4h')):
        d=resample(d5,m); bars_day=1440//m
        res=[]
        for name,sig,hold in (
            ('FVG borde R2', ict.fvg_signals(d,0.001,False,2.0,expiry=12), bars_day*3),
            ('FVG mitad R3 +sesgo', ict.apply_filters(ict.fvg_signals(d,0.001,True,3.0,expiry=12),d,True,False), bars_day*3),
            ('OTE 0.705', ict.ote_signals(d,0.705,0.0,expiry=24), bars_day*3),
            ('Barrida R2', ict.sweep_signals(d,2.0,window=max(2,bars_day//12),expiry=max(2,bars_day//12)) if m<=60 else None, bars_day*3),
        ):
            if sig is None: continue
            print(f'{sym[:3]} {label:3s} {name:20s}', stats(d, ict.run(d,sig,hold)))
