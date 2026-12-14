"""ICT en futuros del CME (Nasdaq, S&P 500, oro) con comisiones de micro futuros."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, __import__('os').path.dirname(__file__))
import ict
# CME micro (Interactive Brokers): ~0,85 $ por lado sobre ~50.000 $ de nominal ≈ 0,002 %; deslizamiento 1 tick
ict.MAKER, ict.TAKER, ict.SLIP = 0.00002, 0.00002, 0.00001
Y = sys.argv[1] if len(sys.argv) > 1 else 'data/yf'  # JSON de Yahoo Finance: NQ=F, ES=F, GC=F (1h 730d y 5m 60d)
def load(path):
    r=json.load(open(path))['chart']['result'][0]; q=r['indicators']['quote'][0]
    d=pd.DataFrame({'t':np.array(r['timestamp'])*1000,'o':q['open'],'h':q['high'],'l':q['low'],'c':q['close'],'v':q['volume']}).dropna()
    return d[(d.h>=d.l)].reset_index(drop=True).astype(float)
def show(name,d,sig,hold):
    o,h,l,c=(d[k].to_numpy() for k in 'ohlc')
    tr=ict.simulate.py_func(o,h,l,c,*sig,hold)  # sin numba: usa las comisiones nuevas
    if len(tr)==0: print(name,'—'); return
    R=tr[:,3]; risk=tr[:,4]; fees=np.where(R>0,2*ict.MAKER,ict.MAKER+ict.TAKER+ict.SLIP)/risk
    se=R.std()/np.sqrt(len(R))
    print(f'{name:34s} n {len(tr):4d} aciertos {(R>0).mean():.2f} bruto {(R+fees).mean():+.3f} neto {R.mean():+.3f} (±{se:.3f}) stop {risk.mean()*100:.2f}%')
for s,lab in (('NQ%3DF','Nasdaq'),('ES%3DF','S&P500'),('GC%3DF','Oro')):
    for tf,f,hold,bd in (('1h 2 años',Y + '/'+s+'.json',72,24),('5m 60 días','data/yf/5m_'+s+'.json',864,288)):
        d=load(f)
        show(f'{lab} {tf} FVG borde R2',d,ict.fvg_signals(d,0.0005,False,2.0,expiry=12),hold)
        show(f'{lab} {tf} FVG mitad R3 +sesgo',d,ict.apply_filters(ict.fvg_signals(d,0.0005,True,3.0,expiry=12),d,True,False),hold)
        show(f'{lab} {tf} FVG R2 +killzone',d,ict.apply_filters(ict.fvg_signals(d,0.0005,False,2.0,expiry=12),d,False,True),hold)
        show(f'{lab} {tf} OTE 0.705',d,ict.ote_signals(d,0.705,0.0,expiry=24),hold)
        show(f'{lab} {tf} Barrida R2',d,ict.sweep_signals(d,2.0,window=max(2,bd//12),expiry=max(2,bd//12)),hold)
