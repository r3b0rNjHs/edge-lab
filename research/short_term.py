import pandas as pd, numpy as np, glob
B='research/work/data/'
def load(pat):
    df=pd.concat([pd.read_csv(f,header=None) for f in sorted(glob.glob(B+pat))])
    t=df[0].astype('int64'); t=np.where(t>1e14,t//1000,t)
    return pd.DataFrame({'o':df[1].values,'h':df[2].values,'l':df[3].values,'c':df[4].values},index=pd.to_datetime(t,unit='ms')).sort_index()
def rsi(c,n=14):
    d=c.diff(); up=d.clip(lower=0).ewm(alpha=1/n).mean(); dn=(-d.clip(upper=0)).ewm(alpha=1/n).mean()
    return 100-100/(1+up/dn)
def run(c,pos,fee):
    pos=pos.shift(1).fillna(0)  # act next bar
    r=c.pct_change().fillna(0)
    tr=pos.diff().abs().fillna(0)
    net=r*pos-tr*fee
    eq=(1+net).cumprod(); yrs=(c.index[-1]-c.index[0]).days/365
    trades=tr.sum()/2
    return (eq.iloc[-1]**(1/yrs)-1)*100, (eq/eq.cummax()-1).min()*100, trades/yrs, (r*pos).sum()/max(trades,1)*100
def state(entry,exit_):
    p=np.zeros(len(entry)); on=0
    for i in range(len(entry)):
        if not on and entry[i]: on=1
        elif on and exit_[i]: on=0
        p[i]=on
    return p
def strategies(df):
    c=df.c; S={}
    R=rsi(c); S['RSI rebote (comprar <30, vender >55)']=pd.Series(state((R<30).values,(R>55).values),c.index)
    m=c.rolling(20).mean(); sd=c.rolling(20).std()
    S['Bollinger rebote']=pd.Series(state((c<m-2*sd).values,(c>m).values),c.index)
    hi=c.rolling(24).max().shift(1); lo=c.rolling(24).min().shift(1)
    S['Ruptura 24 velas']=pd.Series(state((c>hi).values,(c<lo).values),c.index)
    f=c.ewm(span=12).mean(); s=c.ewm(span=26).mean()
    S['Cruce medias 12/26']=(f>s).astype(float)
    rng=np.random.default_rng(1); S['Aleatorio (referencia)']=pd.Series(state(rng.random(len(c))<0.05,rng.random(len(c))<0.05),c.index)
    S['Comprar y mantener']=pd.Series(1.0,c.index)
    return S
for name,pat in [('BTC 1 hora 2023-2026','h/BTCUSDT-1h-*.csv'),('ETH 1 hora 2023-2026','h/ETHUSDT-1h-*.csv'),('BTC 5 minutos 2025-2026','m5/BTCUSDT-5m-*.csv')]:
    df=load(pat); print('\n=====',name,df.index[0].date(),df.index[-1].date())
    print(f"{'estrategia':40s} {'ops/año':>8s} {'bruto/op%':>9s} | CAGR% con comisión por lado: 0% / 0.1% / 0.25% / 0.4%")
    for k,p in strategies(df).items():
        out=[run(df.c,p,f) for f in [0,0.001,0.0025,0.004]]
        print(f"{k:40s} {out[0][2]:8.0f} {out[0][3]:9.3f} | "+' / '.join(f"{o[0]:7.1f}" for o in out), f"  (maxDD sin com. {out[0][1]:.0f}%)")
