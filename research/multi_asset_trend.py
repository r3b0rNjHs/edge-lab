import pandas as pd, numpy as np, glob, sys, json, itertools
D='research/work/data/d4/'
U=['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT','XRPUSDT','ADAUSDT','DOGEUSDT','AVAXUSDT','LINKUSDT','LTCUSDT','DOTUSDT','TRXUSDT','LUNAUSDT','FTTUSDT','MATICUSDT','ATOMUSDT']
def load(s):
    fs=sorted(glob.glob(D+s+'-1d-*.csv'))
    if not fs: return None
    df=pd.concat([pd.read_csv(f,header=None) for f in fs]); t=df[0].astype('int64'); t=np.where(t>1e14,t//1000,t)
    return pd.Series(df[4].values,index=pd.to_datetime(t,unit='ms')).sort_index()
C=pd.DataFrame({s:load(s) for s in U if load(s) is not None})
C=C['2018-01-01':]
l=C['LUNAUSDT'].copy(); C['LUNAUSDT']=l[:'2022-05-13']; C['LUNA2USDT']=l['2022-05-31':]
f=C['FTTUSDT'].copy(); gi=f.dropna().index.to_series().diff().dt.days.idxmax(); C['FTTUSDT']=f[:gi-pd.Timedelta(days=1)]
# delisted coins: after last price, treat as cash at last price (we'd have exited... conservative: assume held value goes to last price)
R=C.pct_change(fill_method=None).fillna(0)
COST=0.003  # 0.25% fee + 0.05% slippage per side
def metrics(r):
    r=r.dropna(); eq=(1+r).cumprod(); yrs=len(r)/365
    cagr=eq.iloc[-1]**(1/yrs)-1; dd=(eq/eq.cummax()-1).min()
    sh=r.mean()/r.std()*np.sqrt(365) if r.std()>0 else 0
    m=(1+r).resample('ME').prod()-1
    pf=r[r>0].sum()/-r[r<0].sum()
    return dict(CAGR=round(cagr*100,1),maxDD=round(dd*100,1),Sharpe=round(sh,2),Calmar=round(cagr/-dd,2) if dd<0 else 0,
                PF=round(pf,2),mesesGanadores=round((m>0).mean()*100),mejorMes=round(m.max()*100),peorMes=round(m.min()*100),x=round(eq.iloc[-1],2))
def strat(lbs=(20,50,100,200),tv=0.5,K=None,regime=True,rebal=7,band=0.05,univ=None):
    Cu=C[univ] if univ else C; Ru=R[Cu.columns]
    avail=Cu.notna() & (Cu.notna().cumsum()>=200)
    score=sum((Cu>Cu.rolling(n).mean()).astype(float) for n in lbs)/len(lbs)
    vol=Ru.rolling(60).std()*np.sqrt(365)
    w=score*(tv/vol)
    if K:
        mom=Cu.pct_change(60,fill_method=None)
        rank=mom.where(avail).rank(axis=1,ascending=False)
        w=w.where(rank<=K,0)
        n=K
    else: n=avail.sum(axis=1).clip(lower=1)
    w=w.where(avail,0).fillna(0)
    w=w.div(n,axis=0) if not K else w/K
    if regime and 'BTCUSDT' in Cu:
        bull=(Cu['BTCUSDT']>Cu['BTCUSDT'].rolling(200).mean())
        alts=[c for c in Cu.columns if c!='BTCUSDT']; w.loc[~bull,alts]=0
    tot=w.sum(axis=1); w=w.div(tot.clip(lower=1),axis=0)  # no leverage
    # rebalance every `rebal` days or if drift>band
    H=np.zeros(w.shape); cur=np.zeros(w.shape[1]); costs=[]
    W=w.values; Rv=Ru.fillna(0).values
    for i in range(len(W)):
        if i>0:
            cur=cur*(1+Rv[i]); s=cur.sum()+(1-H[i-1].sum())  # value approx
            cur=cur/ max(s,1e-9) if s>0 else cur
        tgt=W[i-1] if i>0 else np.zeros_like(cur)
        c=0.0
        if i%rebal==0 or np.abs(tgt-cur).max()>band*2:
            c=np.abs(tgt-cur).sum()*COST; cur=tgt.copy()
        H[i]=cur; costs.append(c)
    hv=np.vstack([np.zeros(w.shape[1]),H[:-1]])
    ret=(hv*Rv).sum(axis=1)-np.array(costs)
    turnover=sum(costs)/COST/(len(W)/365)
    return pd.Series(ret,index=w.index), turnover, pd.DataFrame(H,index=w.index,columns=w.columns)
if __name__=='__main__':
    print('Monedas:',{c:(str(C[c].first_valid_index().date()),str(C[c].last_valid_index().date())) for c in C})
    res={}
    bh_btc=R['BTCUSDT']; ew=R.where(C.notna()).mean(axis=1).fillna(0)
    rows={'Mantener BTC':bh_btc,'Mantener cesta 16 monedas':ew}
    rB,_,_=strat(univ=['BTCUSDT'],regime=False,tv=10); rows['Tendencia solo BTC (sin control vol)']=rB
    rM,to,_=strat(); rows['Multi-activo tendencia+vol (todas)']=rM
    rK,toK,hk=strat(K=4); rows['Multi-activo top-4 momentum']=rK
    for k,r in rows.items():
        r=r['2018-07-01':]
        print(f'{k:42s}', 'TODO',metrics(r)); print(' '*42,'TEST 2023-26',metrics(r['2023':]))
    print('rotación anual (veces capital) todas',round(to,1),'top4',round(toK,1))
    pd.to_pickle(rows,'research/work/rows.pkl')
