import sqlite3,json,os,collections,statistics as st
D='/tmp/claude-0/s/497661298088/scratchpad/agente_b/cache'
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
rows=c.execute("select strategy,inst,entry_ts,entry_px,note,net_ret,abs(qty)*entry_px from round_trips where strategy like 'market_maker%' and strategy not in ('market_maker_v10_kr','market_maker_v10_xp')").fetchall()
C={}
def candles(i):
    if i not in C:
        fn=f'{D}/{i}.json'; C[i]={int(k):v for k,v in json.load(open(fn)).items()} if os.path.exists(fn) else {}
    return C[i]
K=[0,1,5,15,60]
res=[]
for s,i,t,px,note,nr,sz in rows:
    cd=candles(i); m=int(t//60)*60
    side=1 if note.startswith('long') else -1
    pre=cd.get(m-60)
    mk={}
    for k in K:
        r=cd.get(m+(k-1)*60) if k>0 else pre
        if r: mk[k]=side*(r[3]/px-1)
    if 1 in mk and 60 in mk: res.append((s,i,side,mk,nr,sz,pre))
print('entradas con velas',len(res),'de',len(rows))
def show(title,group):
    G=collections.defaultdict(list)
    for r in res: G[group(r)].append(r)
    print('\n==',title,'  (pb, con signo: + = a favor; media | mediana)')
    print(f"{'grupo':24s} {'n':>5s} "+' '.join(f'{"t"+str(k):>13s}' for k in K)+'   net_ret medio')
    for g,L in sorted(G.items(),key=lambda x:-len(x[1])):
        if len(L)<20: continue
        cells=[]
        for k in K:
            v=[r[3][k] for r in L if k in r[3]]
            cells.append(f'{1e4*st.mean(v):+6.1f}|{1e4*st.median(v):+5.1f}')
        print(f'{str(g)[:24]:24s} {len(L):5d} '+' '.join(f'{x:>13s}' for x in cells)+f'   {1e4*st.mean(r[4] for r in L):+6.1f}')
show('por versión',lambda r:r[0])
show('por lado',lambda r:'largo' if r[2]>0 else 'corto')
show('por moneda',lambda r:r[1])
show('por versión y resultado',lambda r:(r[0][13:] or 'v1')+(' PERD>2%' if r[4]<-0.02 else ' resto'))
# distribution of markout 60
import math
v60=[r[3][60] for r in res]; v1=[r[3][1] for r in res]
def q(v,p): v=sorted(v); return v[int(p*(len(v)-1))]
print('\npercentiles markout (pb):')
for k in K:
    v=[r[3][k] for r in res if k in r[3]]
    print(k, ' '.join(f'p{int(p*100)}={1e4*q(v,p):+.0f}' for p in (0.01,0.05,0.25,0.5,0.75,0.95,0.99)), 'frac<0: %.0f%%'%(100*sum(x<0 for x in v)/len(v)))
# media recortada (sin 5% colas) at 60
for k in K:
    v=sorted(r[3][k] for r in res if k in r[3]); n=len(v); tr=v[int(.05*n):int(.95*n)]
    print('k',k,'media %.1f  recortada5%% %.1f pb'%(1e4*st.mean(v),1e4*st.mean(tr)))
# v10 only dedupe weighted by size
json.dump([(r[0],r[1],r[2],r[3],r[4]) for r in res],open('/tmp/claude-0/s/497661298088/scratchpad/agente_b/markout.json','w'))
