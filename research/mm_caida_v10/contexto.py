import sqlite3,json,os,collections,statistics as st,math,bisect
D='/tmp/claude-0/s/497661298088/scratchpad/agente_b/cache'
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
rows=c.execute("select strategy,inst,entry_ts,entry_px,note,net_ret from round_trips where strategy like 'market_maker%' and strategy not in ('market_maker_v10_kr','market_maker_v10_xp')").fetchall()
C={}
def cd(i):
    if i not in C:
        fn=f'{D}/{i}.json'; C[i]={int(k):v for k,v in json.load(open(fn)).items()} if os.path.exists(fn) else {}
    return C[i]
FUND=json.load(open('/tmp/claude-0/s/497661298088/scratchpad/agente_b/funding.json'))
BASK=['ETH-USDT-SWAP','SOL-USDT-SWAP','XRP-USDT-SWAP','DOGE-USDT-SWAP','SUI-USDT-SWAP','BNB-USDT-SWAP','HYPE-USDT-SWAP']
def win(i,m,mins):
    d=cd(i); return [d[m-60*k] for k in range(mins,0,-1) if (m-60*k) in d]
def ret(i,m,mins):
    d=cd(i); a=d.get(m-60*mins); b=d.get(m-60)
    return b[3]/a[0]-1 if a and b else None
def rng(i,m,mins):
    w=win(i,m,mins)
    return max(x[1] for x in w)/min(x[2] for x in w)-1 if len(w)>mins*0.5 else None
def vol(i,m,mins):
    w=win(i,m,mins)
    return sum(x[4] for x in w) if len(w)>mins*0.5 else None
def rv(i,m,mins):
    w=win(i,m,mins)
    if len(w)<mins*0.5: return None
    r=[math.log(w[k][3]/w[k-1][3]) for k in range(1,len(w)) if w[k-1][3]>0 and w[k][3]>0]
    return math.sqrt(sum(x*x for x in r)/max(len(r),1))
def feats(i,m,side,t):
    f={}
    for h in (1,4,24):
        r=ret(i,m,60*h); f[f'mon_ret{h}h_lado']=side*r if r is not None else None; f[f'mon_absret{h}h']=abs(r) if r is not None else None
        f[f'mon_rango{h}h']=rng(i,m,60*h)
        b=ret('BTC-USDT-SWAP',m,60*h); f[f'btc_ret{h}h_lado']=side*b if b is not None else None; f[f'btc_absret{h}h']=abs(b) if b is not None else None
        f[f'btc_rango{h}h']=rng('BTC-USDT-SWAP',m,60*h)
        bs=[ret(x,m,60*h) for x in BASK]; bs=[x for x in bs if x is not None]
        f[f'mkt_ret{h}h_lado']=side*st.mean(bs) if bs else None
        rr=[rng(x,m,60*h) for x in BASK]; rr=[x for x in rr if x is not None]
        f[f'mkt_rango{h}h']=st.mean(rr) if rr else None
        if r is not None and b is not None: f[f'mon_menos_btc{h}h_lado']=side*(r-b)
    v1,v24=vol(i,m,60),vol(i,m,1440)
    f['mon_vol1h_vs_24h']=v1/(v24/24) if v1 and v24 else None
    v4=vol(i,m,240); f['mon_vol4h_vs_24h']=v4/(v24/6) if v4 and v24 else None
    a,b=rv(i,m,60),rv(i,m,1440); f['mon_rv1h_vs_24h']=a/b if a and b else None
    f['mon_rv24h']=b
    w=win(i,m,1440)
    if len(w)>700:
        hi=max(x[1] for x in w); lo=min(x[2] for x in w); p=w[-1][3]
        pos=(p-lo)/(hi-lo) if hi>lo else .5
        f['mon_pos24h_lado']=(pos if side>0 else 1-pos)  # 1 = comprando en máximos / vendiendo en mínimos
        f['mon_maxsalto1m_24h']=max(abs(x[3]/x[0]-1) for x in w)
    else: f['mon_pos24h_lado']=f['mon_maxsalto1m_24h']=None
    fr=FUND.get(i)
    if fr:
        ts=[x[0] for x in fr]; k=bisect.bisect_right(ts,t)-1
        if k>=0:
            f['funding_abs']=abs(fr[k][1]); f['funding_paga_lado']=side*fr[k][1]
            # intervalo de funding (h): 1h/4h/8h — monedas con funding recortado
            f['funding_intervalo_h']=(fr[k][0]-fr[k-1][0])/3600 if k>0 else None
    f['hora']=int((t%86400)//3600)
    return f
units={}
for s,i,t,px,note,nr in rows:
    side=1 if note.startswith('long') else -1
    m=int(t//60)*60
    key=(i,side,m)
    u=units.setdefault(key,{'t':t,'i':i,'side':side,'m':m,'worst':nr,'vers':set()})
    u['worst']=min(u['worst'],nr); u['vers'].add(s)
out=[]
for k,u in units.items():
    if not cd(u['i']): continue
    f=feats(u['i'],u['m'],u['side'],u['t'])
    out.append({'i':u['i'],'t':u['t'],'side':u['side'],'worst':u['worst'],'nvers':len(u['vers']),'vers':sorted(u['vers']),**f})
json.dump(out,open('/tmp/claude-0/s/497661298088/scratchpad/agente_b/contexto.json','w'))
print(len(units),len(out),sum(1 for o in out if o['worst']<-0.02))
