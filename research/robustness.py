import sys; sys.argv=['x']
exec(open('research/multi_asset_trend.py').read().split("if __name__")[0])
print('--- Robustez: variar parámetros (TODO 2018-26 | TEST 2023-26)')
for lbs,tv,reb in itertools.product([(20,50,100,200),(50,100,200),(10,20,50)],[0.3,0.5,0.8],[1,7,14]):
    r,to,_=strat(lbs=lbs,tv=tv,rebal=reb); a=metrics(r['2018-07-01':]); b=metrics(r['2023':])
    print(lbs,tv,reb,'|',a['CAGR'],a['maxDD'],a['Sharpe'],'|',b['CAGR'],b['maxDD'],b['Sharpe'],'| rot',round(to,1))
print('--- sin filtro BTC'); r,_,_=strat(regime=False); print(metrics(r['2018-07-01':]),metrics(r['2023':]))
print('--- comisión doble (0.6%)'); COST=0.006; r,_,_=strat(); print(metrics(r['2018-07-01':]),metrics(r['2023':])); COST=0.003
# bootstrap: 12-month forward from base strategy, block bootstrap 30-day blocks
r,_,_=strat(); r=r['2018-07-01':].values; rng=np.random.default_rng(0); outs=[]; dds=[]
for _ in range(10000):
    idx=np.concatenate([np.arange(s,s+30) for s in rng.integers(0,len(r)-30,13)])[:365]
    x=r[idx]; eq=np.cumprod(1+x); outs.append(eq[-1]-1); dds.append((eq/np.maximum.accumulate(eq)-1).min())
outs=np.array(outs)*100; dds=np.array(dds)*100
print('--- 10.000 futuros simulados a 12 meses')
print('prob. perder %.0f%%'%((outs<0).mean()*100),'p5 %.0f p25 %.0f mediana %.0f p75 %.0f p95 %.0f'%tuple(np.percentile(outs,[5,25,50,75,95])),'caída máx mediana %.0f p95 %.0f'%(np.median(dds),np.percentile(dds,5)))
r2=r[-(365*2):]; outs=[]
for _ in range(10000):
    idx=np.concatenate([np.arange(s,s+30) for s in rng.integers(0,len(r2)-30,13)])[:365]; outs.append(np.prod(1+r2[idx])-1)
outs=np.array(outs)*100; print('solo régimen últimos 2 años: prob perder %.0f%% p5 %.0f mediana %.0f p95 %.0f'%((outs<0).mean()*100,*np.percentile(outs,[5,50,95])))
_,_,H=strat(); print('posición actual (30-nov-2026):',{k:round(v*100) for k,v in H.iloc[-1].items() if v>0.001},'efectivo %.0f%%'%(100-H.iloc[-1].sum()*100))
print('exposición media %.0f%%'%(H['2018-07-01':].sum(axis=1).mean()*100))
r,_,_=strat(); y=(1+r['2018-07-01':]).groupby(r['2018-07-01':].index.year).prod()-1; print('por año',(y*100).round(0).to_dict())
b=R['BTCUSDT']['2018-07-01':]; print('BTC por año',(((1+b).groupby(b.index.year).prod()-1)*100).round(0).to_dict())
