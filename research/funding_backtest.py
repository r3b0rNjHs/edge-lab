import pandas as pd, numpy as np, json
F=pd.read_pickle('research/work/fund.pkl')
# daily funding sum per asset (handles 8h/4h/2h intervals)
d={s:r.groupby(r.index.floor('D')).sum() for s,r in F.items()}
print('Annualized gross funding on notional (sum/days*365), %')
for s,x in d.items():
    g=x.groupby(x.index.year); print(s, (g.sum()/g.count()*365*100).round(1).to_dict())
def bt(x, eff=0.5, cost=0.005, mode='always', hurdle=0.08, lookback=7, exitlvl=0.0):
    # x daily funding on notional; returns daily return on capital
    on=False; rets=[]; trades=0
    tr=x.rolling(lookback).mean()*365
    for i,(t,f) in enumerate(x.items()):
        r=0.0
        if mode=='always':
            if not on: on=True; r-=cost/2*eff; trades+=1
        else:
            sig=tr.iloc[i-1] if i>0 else np.nan  # yesterday's info only
            if not on and sig==sig and sig>hurdle: on=True; r-=cost/2*eff; trades+=1
            elif on and sig==sig and sig<exitlvl: on=False; r-=cost/2*eff
        if on: r+=f*eff
        rets.append(r)
    s=pd.Series(rets,index=x.index)
    return s,trades
res={}
for s in ['BTCUSDT','ETHUSDT']:
    x=d[s][d[s].index>='2020-01-01']
    for name,kw in [('siempre_dentro',dict(mode='always')),('con_reglas',dict(mode='rule',hurdle=0.10,exitlvl=0.0))]:
        for eff in [0.5,0.667]:
            r,n=bt(x,eff=eff,**kw)
            yr=(r.groupby(r.index.year).apply(lambda z:(1+z).prod()-1)*100).round(1)
            tot=((1+r).prod()-1)*100; cagr=((1+r).prod()**(365/len(r))-1)*100
            dd=((1+r).cumprod()/(1+r).cumprod().cummax()-1).min()*100
            print(s,name,'eff',eff,'entradas',n,'CAGR %.1f%%'%cagr,'maxDD %.2f%%'%dd, yr.to_dict())
            res[f'{s}|{name}|{eff}']=dict(cagr=cagr,dd=dd,yr=yr.to_dict(),eq=((1+r).cumprod()).resample('W').last().round(4).tolist(),dates=[str(t.date()) for t in r.resample('W').last().index])
json.dump(res,open('research/work/res.json','w'))
