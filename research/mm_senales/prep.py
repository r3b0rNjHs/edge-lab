import sqlite3, re, json, sys, datetime as dt
import pandas as pd, numpy as np
DB='/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite'
OUT='/tmp/claude-0/s/497661298088/scratchpad/agente_d/'
c=sqlite3.connect(DB)
rt=pd.read_sql("select * from round_trips where strategy like 'market_maker%'",c)
cnt=rt.strategy.value_counts(); keep=cnt[cnt>=300].index
rt=rt[rt.strategy.isin(keep)].copy()
def coin(i):
    if i.startswith('PF_'): return i[3:-3]
    return i.split('-')[0]
rt['coin']=rt.inst.map(coin)
rt['venue']=np.where(rt.inst.str.endswith('-USDT-SWAP'),'okx_swap',np.where(rt.inst.str.startswith('PF_'),'kraken',np.where(rt.inst.str.contains('XPERP'),'xperp','spot')))
rt['side']=np.where(rt.note.str.startswith('long'),1,-1)
rt['usd']=rt.net_ret*rt.qty*rt.entry_px
rt['tox']=(rt.net_ret<-0.02)|rt.note.str.contains('taker-stop')
rt=rt.sort_values('entry_ts')
# agrupar
gid=[];last={}
g=0
for r in rt.itertuples():
    k=(r.coin,r.side)
    if k in last and r.entry_ts-last[k][1]<=5: gid.append(last[k][0])
    else:
        g+=1; last[k]=(g,r.entry_ts); gid.append(g)
rt['g']=gid
E=rt.groupby('g').agg(coin=('coin','first'),side=('side','first'),ts=('entry_ts','first'),venue=('venue','first'),
    n=('usd','size'),usd=('usd','sum'),tox=('tox','max'),ret=('net_ret','mean'),strats=('strategy',lambda s:','.join(sorted(set(s))))).reset_index()
E.to_csv(OUT+'entradas.csv',index=False)
rt.to_csv(OUT+'ops.csv',index=False)
print(len(rt),len(E),E.tox.sum(),E.coin.nunique())
print(E.groupby('venue').agg(n=('g','size'),tox=('tox','sum'),usd=('usd','sum')))
