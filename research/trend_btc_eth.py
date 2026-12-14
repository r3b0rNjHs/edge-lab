import pandas as pd, numpy as np, glob
K='research/work/data/k/'
def load(s):
    df=pd.concat([pd.read_csv(f,header=None) for f in sorted(glob.glob(K+s+'-1d-*.csv'))])
    t=df[0].astype('int64'); t=np.where(t>1e14,t//1000,t)
    return pd.Series(df[4].values,index=pd.to_datetime(t,unit='ms')).sort_index()
P={s:load(s) for s in ['BTCUSDT','ETHUSDT']}
COST=0.003
def strat(p,N):
    r=p.pct_change().fillna(0)
    sig=(p>p.rolling(N).mean()).astype(float).shift(1).fillna(0)  # decide at close, act next day
    sw=sig.diff().abs().fillna(0)
    return r*sig - sw*COST, sig
def stats(r):
    eq=(1+r).cumprod(); yrs=len(r)/365
    return dict(CAGR=round((eq.iloc[-1]**(1/yrs)-1)*100,1), maxDD=round((eq/eq.cummax()-1).min()*100,1), x=round(eq.iloc[-1],1))
for s,p in P.items():
    print('=====',s, p.index[0].date(), p.index[-1].date())
    ins=p[:'2022-12-31']; 
    for N in [50,100,150,200]:
        a,_=strat(p,N); 
        print(f'SMA{N}  IN(2017-22)',stats(a[:'2022-12-31'][N:]),' OUT(2023-26)',stats(a['2023-01-01':]))
    bh=p.pct_change().fillna(0)
    print('Buy&Hold IN',stats(bh[:'2022-12-31'][200:]),' OUT',stats(bh['2023-01-01':]))
# yearly table for SMA100 vs B&H, portfolio 50/50
for N in [100]:
    rs={s:strat(p,N)[0] for s,p in P.items()}
    port=(rs['BTCUSDT']+rs['ETHUSDT'])/2
    bh=(P['BTCUSDT'].pct_change()+P['ETHUSDT'].pct_change()).fillna(0)/2
    port=port['2018-01-01':]; bh=bh['2018-01-01':]
    f=lambda r:(r.groupby(r.index.year).apply(lambda z:(1+z).prod()-1)*100).round(0)
    print(pd.DataFrame({'trend50/50':f(port),'hold50/50':f(bh),'trendBTC':f(rs['BTCUSDT']['2018':]),'holdBTC':f(P['BTCUSDT'].pct_change()['2018':].fillna(0))}))
    print('trend port',stats(port),'hold port',stats(bh))
    print('trend BTC',stats(rs['BTCUSDT']['2018':]),'hold BTC',stats(P['BTCUSDT'].pct_change()['2018':].fillna(0)))
    print('switches/yr BTC', strat(P['BTCUSDT'],N)[1].diff().abs().sum()/9.3)
print('--- ensemble (media de SMA50/100/150/200, posición fraccional)')
for s,p in P.items():
    r=p.pct_change().fillna(0)
    pos=sum((p>p.rolling(N).mean()).astype(float) for N in [50,100,150,200])/4
    pos=pos.shift(1).fillna(0); net=r*pos-pos.diff().abs().fillna(0)*COST
    net=net['2018-01-01':]; bh=r['2018-01-01':]
    f=lambda z:(z.groupby(z.index.year).apply(lambda q:(1+q).prod()-1)*100).round(0).astype(int).to_dict()
    print(s,'ENS',stats(net),f(net)); print(s,'HOLD',stats(bh))
    print(s,'ENS OUT 2023-26',stats(net['2023':]),'exposición media %.0f%%'%(pos['2018':].mean()*100))
