import sqlite3, re, json, glob
import pandas as pd, numpy as np
D='/tmp/claude-0/s/497661298088/scratchpad/agente_d/'
E=pd.read_csv(D+'entradas.csv'); ops=pd.read_csv(D+'ops.csv')
sm=pd.read_csv(D+'symmap.csv',index_col=0).iloc[:,0].to_dict()
# ---- Binance metrics
M={}
for coin,sym in sm.items():
    fs=sorted(glob.glob(D+f'cache/{sym}_*.csv'))
    if not fs: continue
    d=pd.concat([pd.read_csv(f) for f in fs])
    d['t']=((pd.to_datetime(d.create_time,utc=True)-pd.Timestamp('1970-01-01',tz='UTC')).dt.total_seconds()).astype('int64')
    d=d.drop_duplicates('t').sort_values('t').set_index('t')
    M[coin]=d
def lr(a,b): return np.log(a/b) if (a>0 and b>0) else np.nan
rows=[]
for r in E.itertuples():
    f={}
    d=M.get(r.coin)
    if d is not None:
        x=d[d.index<r.ts-60]  # estrictamente anterior (margen 1 min)
        if len(x) and r.ts-x.index[-1]<=900:
            now=x.iloc[-1]; t0=x.index[-1]
            def at(h):
                y=x[x.index<=t0-h*3600]
                return y.iloc[-1] if len(y) and t0-h*3600-y.index[-1]<=900 else None
            a1,a6=at(1),at(6)
            oi=now.sum_open_interest
            f['oi_1h']=lr(oi,a1.sum_open_interest) if a1 is not None else np.nan
            f['oi_6h']=lr(oi,a6.sum_open_interest) if a6 is not None else np.nan
            f['oi_1h_lado']=f['oi_1h']*r.side; f['oi_6h_lado']=f['oi_6h']*r.side
            tk=x.sum_taker_long_short_vol_ratio
            f['taker5_contra']=-r.side*lr(tk.iloc[-1],1.0)
            last6=x[x.index>t0-1800].sum_taker_long_short_vol_ratio
            f['taker30_contra']=-r.side*np.nanmean(np.log(last6[last6>0])) if (last6>0).any() else np.nan
            f['taker5_abs']=abs(lr(tk.iloc[-1],1.0))
            w=x[x.index>t0-7*86400]
            for col,nm in (('count_long_short_ratio','cuentas'),('sum_toptrader_long_short_ratio','grandes_pos'),('count_toptrader_long_short_ratio','grandes_cuentas')):
                ok=w[col][w[col]>0]
                v=lr(now[col],ok.median()) if len(ok)>=288 else np.nan
                f[nm+'_vs7d']=v; f[nm+'_vs7d_lado']=v*r.side
            ok=w.sum_open_interest[w.sum_open_interest>0]
            f['oi_vs7d']=lr(oi,ok.median()) if len(ok)>=288 else np.nan
    rows.append(f)
F=pd.DataFrame(rows,index=E.index)
# ---- sucesos del laboratorio
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
ev=pd.read_sql('select * from events',c)
S={k:[] for k in ['otra_estrategia_msg','funding_extremo','pausa_vigilante','otra_estrategia_op','corea_cambio','bithumb_aviso']}
for e in ev.itertuples():
    if e.strategy.startswith('market_maker'): continue
    if e.strategy=='vigilante':
        for m in re.findall(r'([A-Z0-9]+)-[A-Z_0-9]+ en pausa',e.message): S['pausa_vigilante'].append((m,e.ts))
        continue
    for m in re.findall(r'(?:largo|corto) ([A-Z0-9]+)-USDT',e.message):
        (S['funding_extremo'] if e.strategy=='funding_extreme' else S['otra_estrategia_msg']).append((m,e.ts))
for r in pd.read_sql("select strategy,inst,entry_ts from round_trips where strategy not like 'market_maker%'",c).itertuples():
    co=r.inst[3:-3] if r.inst.startswith('PF_') else re.split(r'[-/]',r.inst)[0]
    S['otra_estrategia_op'].append((co,r.entry_ts))
kv=dict(c.execute('select key,value from kv').fetchall())
for ts,co,sg,tag in json.loads(kv['korea.changes']):
    if sg=='+': S['corea_cambio'].append((co,ts))
for n in json.loads(kv['korea.bithumb_notices']):
    t=pd.Timestamp(n['published_at'],tz='Asia/Seoul').timestamp()
    for m in re.findall(r'\(([A-Z0-9]+)\)',n['title']): S['bithumb_aviso'].append((m,t))
tu=json.loads(kv['token_unlocks.state']); unl=set()
for k in list(tu['upcoming'])+list(tu['open'])+tu['done']:
    s,dd=k.split('|'); unl.add((s,int(dd)))
for e in ev[ev.strategy=='token_unlocks'].itertuples():
    m=re.search(r'([A-Z0-9]+)-USDT-SWAP.*el (\d{4}-\d\d-\d\d)',e.message)
    if m: unl.add((m.group(1),int(pd.Timestamp(m.group(2),tz='UTC').timestamp())))
for k,v in S.items():
    idx={}
    for co,t in v: idx.setdefault(co,[]).append(t)
    for co in idx: idx[co]=np.sort(idx[co])
    def hit(r,idx=idx):
        a=idx.get(r.coin)
        return int(a is not None and bool(((a<r.ts)&(a>r.ts-86400)).any()))
    F['ev_'+k]=[hit(r) for r in E.itertuples()]
    print(k,len(v),'sucesos;',F['ev_'+k].sum(),'entradas marcadas')
F['ev_desbloqueo_Dm7_Dp2']=[int(any(s==r.coin and d-7*86400<=r.ts<=d+3*86400 for s,d in unl)) for r in E.itertuples()]
print('desbloqueos',len(unl),F.ev_desbloqueo_Dm7_Dp2.sum())
evc=[c for c in F if c.startswith('ev_')]
F['ev_cualquiera']=F[evc].max(axis=1)
# memoria propia: tóxica de cualquier versión en la misma moneda cerrada en la hora previa
opsT=ops[ops.tox]
F['propia_toxica_1h']=[int(((opsT.coin==r.coin)&(opsT.exit_ts<r.ts)&(opsT.exit_ts>r.ts-3600)).any()) for r in E.itertuples()]
out=pd.concat([E,F],axis=1); out.to_csv(D+'feat.csv',index=False)
print(out.notna().mean().round(2).to_string())
