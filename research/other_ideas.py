# Ideas descartadas (14-12-2026): día de la semana, rebote tras caídas, par BTC/ETH, carry de funding en altcoins,
# funding extremo, reversión y momentum semanal entre monedas. Ver RESULTS.md.
import pandas as pd, numpy as np, glob
B='research/work/data/'
def load(pat):
    df=pd.concat([pd.read_csv(f,header=None) for f in sorted(glob.glob(B+pat))])
    t=df[0].astype('int64'); t=np.where(t>1e14,t//1000,t)
    return pd.DataFrame({'o':df[1].values,'h':df[2].values,'l':df[3].values,'c':df[4].values},index=pd.to_datetime(t,unit='ms')).sort_index()
def stats(r, per_year):
    r=r.dropna(); eq=(1+r).cumprod(); yrs=len(r)/per_year
    if yrs<=0 or eq.iloc[-1]<=0: return dict(CAGR=-100)
    return dict(CAGR=round((eq.iloc[-1]**(1/yrs)-1)*100,1), DD=round((eq/eq.cummax()-1).min()*100,1),
                Sh=round(r.mean()/r.std()*np.sqrt(per_year),2) if r.std()>0 else 0)
D={s:load(f'k/{s}-1d-*.csv') for s in ['BTCUSDT','ETHUSDT']}
print('=== A. Día de la semana (retorno medio diario %, t-stat) — DISEÑO 2017-2022 | TEST 2023-2026')
for s,df in D.items():
    r=df.c.pct_change().dropna()
    for name,x in [('2017-22',r[:'2022']),('2023-26',r['2023':])]:
        g=x.groupby(x.index.dayofweek); m=(g.mean()*100).round(3); t=(g.mean()/g.std()*np.sqrt(g.count())).round(1)
        print(s,name,{d:(m[i],t[i]) for i,d in enumerate(['L','M','X','J','V','S','D'])})
print('\n=== G. Ruptura de volatilidad diaria (Williams): compra si sube > k*rango de ayer desde la apertura, vende al cierre')
for s,df in D.items():
    rng=(df.h-df.l).shift(1)
    for k in [0.3,0.5,0.7]:
        lvl=df.o+k*rng; hit=df.h>lvl
        ret=np.where(hit,df.c/lvl-1,0.0)
        for fee in [0.0,0.001]:
            rr=pd.Series(ret-np.where(hit,2*fee,0),index=df.index)
            print(s,'k',k,'fee',fee,'| 2018-22',stats(rr['2018':'2022'],365),'| 2023-26',stats(rr['2023':],365),'| días/año',round(hit['2023':].mean()*365))
H={s:load(f'h/{s}-1h-*.csv') for s in ['BTCUSDT','ETHUSDT']}
print('\n=== B. Rebote tras caída fuerte (1h): compra si la hora cae < -z·σ(24h…), mantiene N horas. DISEÑO 2023-24 | TEST 2025-26')
for s,df in H.items():
    r=df.c.pct_change(); sig=r.rolling(24*7).std()
    for z in [2.5,3.0,4.0]:
        for N in [1,3,6,12]:
            sigq=r< -z*sig
            fwd=df.c.shift(-N)/df.c-1
            ev=fwd[sigq].dropna()
            a=ev[:'2024']; b=ev['2025':]
            print(s,f'z{z} N{N}h','| 23-24 n',len(a),'media %.3f%%'%(a.mean()*100),'gan %.0f%%'%((a>0).mean()*100),'| 25-26 n',len(b),'media %.3f%%'%(b.mean()*100),'gan %.0f%%'%((b>0).mean()*100))
print('\n=== C. Par BTC/ETH (reversión del ratio, diario): z del log-ratio vs media 30d; largo barato/corto caro, sale en z=0')
lr=np.log(D['ETHUSDT'].c/D['BTCUSDT'].c).dropna()
for L in [20,30,60]:
    for zin in [1.5,2.0,2.5]:
        z=(lr-lr.rolling(L).mean())/lr.rolling(L).std()
        pos=0; p=[]
        for v in z.values:
            if pos==0 and v>zin: pos=-1
            elif pos==0 and v<-zin: pos=1
            elif pos==1 and v>=0: pos=0
            elif pos==-1 and v<=0: pos=0
            p.append(pos)
        p=pd.Series(p,index=z.index).shift(1).fillna(0)
        dr=lr.diff().fillna(0)  # retorno aprox. de largo ETH/corto BTC
        net=p*dr - p.diff().abs().fillna(0)*0.0014  # 2 patas x (0.05% taker + 0.02% desliz)
        print(f'L{L} z{zin}','| 2018-22',stats(net['2018':'2022'],365),'| 2023-26',stats(net['2023':],365),'| cambios/año',round(p['2023':].diff().abs().sum()/3.9))

# ---- parte 2: día de la semana y ruptura con costes
D={s:load(f'k/{s}-1d-*.csv') for s in ['BTCUSDT','ETHUSDT']}
print('=== A2. Días de la semana con costes (perpetuos maker 0.02%/lado; contado 0.1%/lado)')
for s,df in D.items():
    r=df.c.pct_change().fillna(0)
    for name,days in [('Lun+Mié',[0,2]),('todo menos Jueves',[0,1,2,4,5,6]),('siempre',list(range(7)))]:
        pos=pd.Series(r.index.dayofweek.isin(days).astype(float),index=r.index)
        for fee in [0.0002,0.001]:
            net=r*pos-pos.diff().abs().fillna(0)*fee
            print(s,name,'fee',fee,'| 2018-22',stats(net['2018':'2022'],365),'| 2023-26',stats(net['2023':],365))
print('\n=== G2. Ruptura de volatilidad k=0.5/0.7 en perpetuos: entrada taker 0.05%+0.03% desliz, salida 0.05%  (+ filtro: solo si cierre ayer > media 20d)')
for s,df in D.items():
    rng=(df.h-df.l).shift(1); trend=(df.c>df.c.rolling(20).mean()).shift(1).fillna(False)
    for k in [0.5,0.6,0.7,0.8]:
        for filt in [False,True]:
            lvl=df.o+k*rng; hit=(df.h>lvl)&(trend if filt else True)
            ret=pd.Series(np.where(hit,df.c/(lvl*1.0003)-1-0.0005-0.0005,0.0),index=df.index)
            y=(1+ret['2018':]).groupby(ret['2018':].index.year).prod()-1
            print(s,'k',k,'filtro' if filt else 'sin filtro','| 2018-22',stats(ret['2018':'2022'],365),'| 2023-26',stats(ret['2023':],365),'| años',(y*100).round(0).astype(int).to_dict())

# ---- parte 3: funding y monedas cruzadas
B='research/work/data/'
def stats(r, per_year):
    r=r.dropna(); eq=(1+r).cumprod(); yrs=len(r)/per_year
    return dict(CAGR=round((eq.iloc[-1]**(1/yrs)-1)*100,1), DD=round((eq/eq.cummax()-1).min()*100,1), Sh=round(r.mean()/r.std()*np.sqrt(per_year),2) if r.std()>0 else 0)
# funding per symbol, daily sum
F={}
for f in glob.glob(B+'fr/*.csv'):
    s=os.path.basename(f).split('-fundingRate')[0]
    d=pd.read_csv(f); d['t']=pd.to_datetime(d.calc_time,unit='ms'); F.setdefault(s,[]).append(d.set_index('t').last_funding_rate)
F={s:pd.concat(v).sort_index() for s,v in F.items()}
print('símbolos con funding:',len(F))
daily=pd.DataFrame({s:v.groupby(v.index.floor('D')).sum() for s,v in F.items()}).sort_index()
print('rango',daily.index[0].date(),daily.index[-1].date())
print('\n=== F. Carry de funding en altcoins (cubierto: largo contado + corto perpetuo). Cada semana elige las K con mayor funding de la semana anterior')
print('    capital efectivo 50% (contado + margen 2:1 España), coste por rotación 4 x 0.1% (contado y perp, entrar y salir)')
for K in [1,3,5]:
    for hurdle in [0.0,0.10]:
        wk=daily.resample('W-MON').sum()  # funding acumulado por semana
        prev=wk.shift(1)
        rets=[];turn=[]
        held=set()
        for t in wk.index[1:]:
            ann=prev.loc[t]*52
            cand=ann[ann>hurdle].dropna().nlargest(K)
            new=set(cand.index)
            ch=len(new.symmetric_difference(held))/max(K,1)/2  # fracción rotada
            held=new
            r=wk.loc[t,list(new)].mean() if new else 0.0
            r=0.0 if np.isnan(r) else r
            rets.append(0.5*r - 0.5*ch*0.004)
        s=pd.Series(rets,index=wk.index[1:])
        y=(1+s).groupby(s.index.year).prod()-1
        print(f'K{K} umbral {hurdle:.0%}', stats(s['2023':],52),'| por año',(y*100).round(1).to_dict(),'| semanas con posición %.0f%%'%((s!=0).mean()*100))
print('\n=== E. Funding extremo como señal contraria (BTC/ETH/SOL): retorno siguiente 1/3/7 días tras funding diario en el 10% más alto/bajo (umbral calculado con datos pasados)')
B2=B+'d4/'
def closes(s):
    fs=sorted(glob.glob(B2+s+'-1d-*.csv')); df=pd.concat([pd.read_csv(f,header=None) for f in fs]); t=df[0].astype('int64'); t=np.where(t>1e14,t//1000,t)
    return pd.Series(df[4].values,index=pd.to_datetime(t,unit='ms')).sort_index()
for s in ['BTCUSDT','ETHUSDT','SOLUSDT']:
    c=closes(s); fd=daily[s].dropna()
    hi=fd.expanding(180).quantile(0.9).shift(1); lo=fd.expanding(180).quantile(0.1).shift(1)
    for N in [1,3,7]:
        fwd=(c.shift(-N)/c-1).reindex(fd.index)
        a=fwd[fd>hi].dropna(); b=fwd[fd<lo].dropna(); allr=fwd.dropna()
        print(s,f'{N}d','| tras funding ALTO: n',len(a),'media %.2f%%'%(a.mean()*100),'| tras funding BAJO: n',len(b),'media %.2f%%'%(b.mean()*100),'| todos: %.2f%%'%(allr.mean()*100))
print('\n=== D. Reversión transversal semanal (17 monedas): compra las 3 que más cayeron la semana pasada, mantiene 1 semana; contado 0.1%+0.05%')
C=pd.DataFrame({os.path.basename(f).split('-1d')[0]:None for f in []})
syms=sorted({os.path.basename(f).split('-1d-')[0] for f in glob.glob(B2+'*.csv')})
P=pd.DataFrame({s:closes(s) for s in syms})
l=P['LUNAUSDT'].copy(); P['LUNAUSDT']=l[:'2022-05-13']
W=P.resample('W-MON').last(); R=W.pct_change(fill_method=None)
for K in [3,5]:
    for mode in ['perdedoras','ganadoras']:
        rr=[]
        for i in range(2,len(W)):
            past=R.iloc[i-1].dropna()
            pick=past.nsmallest(K).index if mode=='perdedoras' else past.nlargest(K).index
            rr.append(R.iloc[i][pick].fillna(-1 if False else 0).mean()-2*0.0015)
        s=pd.Series(rr,index=W.index[2:])
        ew=R.mean(axis=1)[2:]
        print(f'K{K} {mode}','| 2018-22',stats(s['2018':'2022'],52),'| 2023-26',stats(s['2023':],52),'| cesta igual 2023-26',stats(ew['2023':],52))
