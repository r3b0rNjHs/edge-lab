# Ruptura de volatilidad (Larry Williams), generalización a monedas no usadas en el diseño.
# Uso: bash research/download_data.sh && python research/breakout.py
import pandas as pd, numpy as np, glob, os
B='research/work/data/d4/'
def load(s):
    fs=sorted(glob.glob(B+s+'-1d-*.csv')); df=pd.concat([pd.read_csv(f,header=None) for f in fs]); t=df[0].astype('int64'); t=np.where(t>1e14,t//1000,t)
    return pd.DataFrame({'o':df[1].values,'h':df[2].values,'l':df[3].values,'c':df[4].values},index=pd.to_datetime(t,unit='ms')).sort_index()
def stats(r):
    r=r.dropna(); eq=(1+r).cumprod(); yrs=len(r)/365
    return (round((eq.iloc[-1]**(1/yrs)-1)*100,1), round((eq/eq.cummax()-1).min()*100,1))
def bo(df,k=0.6,filt=True,cost_in=0.0008,cost_out=0.0005):
    rng=(df.h-df.l).shift(1); tr=(df.c>df.c.rolling(20).mean()).shift(1).fillna(False)
    lvl=df.o+k*rng; hit=(df.h>lvl)&(tr if filt else True)
    return pd.Series(np.where(hit,df.c/(lvl*(1+cost_in-0.0005))-1-0.0005-cost_out,0.0),index=df.index), hit
syms=sorted({os.path.basename(f).split('-1d-')[0] for f in glob.glob(B+'*.csv')}-{'LUNAUSDT','FTTUSDT'})
print('Ruptura k=0.6 con filtro, costes de perpetuos (taker). 2023-2026 por moneda: (CAGR%, peorCaída%) vs mantener')
port=[]
for s in syms:
    df=load(s); df=df['2022-11-01':]
    if len(df)<300: continue
    r,hit=bo(df); bh=df.c.pct_change().fillna(0)
    r=r['2023':]; bh=bh['2023':]
    port.append(r.rename(s))
    print(f'{s:10s} estrategia {stats(r)}  mantener {stats(bh)}  días operados/año {hit["2023":].mean()*365:.0f}')
P=pd.concat(port,axis=1).fillna(0)
print('\nCartera igual peso (todas):',stats(P.mean(axis=1)))
y=(1+P.mean(axis=1)).groupby(P.index.year).prod()-1; print('por año',(y*100).round(1).to_dict())
for k in [0.5,0.6,0.7,0.8]:
    rr=pd.concat([bo(load(s)['2022-11-01':],k=k)[0]['2023':] for s in syms if len(load(s)['2022-11-01':])>300],axis=1).fillna(0).mean(axis=1)
    print('k',k,'cartera',stats(rr))
print('\nSin filtro de tendencia, cartera k=0.6:',stats(pd.concat([bo(load(s)['2022-11-01':],filt=False)[0]['2023':] for s in syms if len(load(s)['2022-11-01':])>300],axis=1).fillna(0).mean(axis=1)))
print('Costes dobles, cartera k=0.6:',stats(pd.concat([bo(load(s)['2022-11-01':],cost_in=0.0016,cost_out=0.001)[0]['2023':] for s in syms if len(load(s)['2022-11-01':])>300],axis=1).fillna(0).mean(axis=1)))
