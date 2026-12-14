import pandas as pd, numpy as np, glob
B='research/work/data/'
def load(pat):
    df=pd.concat([pd.read_csv(f,header=None) for f in sorted(glob.glob(B+pat))])
    t=df[0].astype('int64'); t=np.where(t>1e14,t//1000,t)
    return pd.Series(df[4].values,index=pd.to_datetime(t,unit='ms')).sort_index()
for s in ['BTCUSDT','ETHUSDT']:
    c=load(f'h/{s}-1h-*.csv'); r=c.pct_change().dropna()
    # bar at index t = candle opening at hour t; its return close/prev close = return during hour t
    r.index=r.index  # opening time
    hr=r.groupby(r.index.hour).mean()*1e4
    tstat=r.groupby(r.index.hour).apply(lambda x:x.mean()/x.std()*np.sqrt(len(x)))
    print(s,'retorno medio por hora UTC (pb):',{h:round(v,1) for h,v in hr.items()})
    print(s,'horas con |t|>2:',{h:round(v,1) for h,v in tstat.items() if abs(v)>2})
    for name,hours in [('21-23 UTC (publicado)',[21,22]),('mejores 2h in-sample',None)]:
        if hours is None:
            ins=r[:'2024-12-31']; hh=ins.groupby(ins.index.hour).mean().nlargest(2).index.tolist(); hours=hh; name=f'mejores 2h de 2023-24 {hh} probadas en 2025-26'
            rr=r['2025':]
        else: rr=r
        sel=rr[rr.index.hour.isin(hours)]
        yrs=(rr.index[-1]-rr.index[0]).days/365
        gross=(1+sel).prod()**(1/yrs)-1
        days=len(sel)/len(hours)
        for fee in [0,0.001,0.0025]:
            net=(1+sel).prod()*(1-fee)**(2*days)
            print(f'  {name}: fee {fee*100:.2f}% -> CAGR {((net)**(1/yrs)-1)*100:.1f}%')
# turn of the candle on 5m
c=load('m5/BTCUSDT-5m-*.csv'); r=c.pct_change().dropna()
m=r.index.minute
g=r.groupby(m).mean()*1e4; print('BTC 5m retorno medio por minuto de inicio (pb):',{k:round(v,2) for k,v in g.items()})
print('--- 21-23 UTC con comisiones bajas (maker en perpetuos) y filtro de tendencia')
for s in ['BTCUSDT','ETHUSDT']:
    c=load(f'h/{s}-1h-*.csv'); r=c.pct_change().dropna()
    d=c.resample('D').last(); up=(d>d.rolling(100).mean()).shift(1)  # yesterday's daily close
    upH=up.reindex(r.index.floor('D')).values.astype(bool)
    for filt in [False,True]:
        mask=r.index.hour.isin([21,22]) & (upH if filt else True)
        sel=r[mask]; days=mask.sum()/2; yrs=(r.index[-1]-r.index[0]).days/365
        out=[]
        for fee in [0,0.0002,0.0004,0.0005]:
            net=(1+sel).prod()*(1-fee)**(2*days); out.append(f'{fee*100:.2f}%:{((net)**(1/yrs)-1)*100:.1f}%')
        eq=(1+sel).cumprod(); dd=(eq/eq.cummax()-1).min()*100
        yr=(1+sel).groupby(sel.index.year).prod()-1
        print(s,'filtro tendencia' if filt else 'sin filtro','| días/año',round(days/yrs),'|',' '.join(out),'| maxDD bruto %.0f%%'%dd,'| por año bruto',(yr*100).round(0).to_dict())
