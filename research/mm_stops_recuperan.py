import sqlite3,json,time,httpx,sys
c=sqlite3.connect(sys.argv[1] if len(sys.argv)>1 else 'bk3.sqlite')
rows=c.execute("select strategy,inst,entry_ts,exit_ts,entry_px,exit_px,qty,gross_ret,net_ret,note from round_trips where strategy like 'market_maker%' and net_ret<-0.04 and status='closed' order by entry_ts").fetchall()
if not rows: rows=c.execute("select strategy,inst,entry_ts,exit_ts,entry_px,exit_px,qty,gross_ret,net_ret,note from round_trips where strategy like 'market_maker%' and net_ret<-0.04 order by entry_ts").fetchall()
# lado: comprobar con el precio
ev=[]
for s,i,et,xt,ep,xp,q,g,n,note in rows:
    lng = (xp/ep-1)*(1 if g>=0 else -1)  # placeholder
    side = 1 if abs((xp/ep-1)-g)<abs((1-xp/ep)-g) else -1
    if ev and ev[-1]['inst']==i and ev[-1]['side']==side and abs(ev[-1]['et']-et)<600:
        ev[-1]['n']+=1; continue
    ev.append(dict(inst=i,side=side,et=et,xt=xt,ep=ep,xp=xp,ret=n,n=1,strat=s,note=note))
print(len(rows),'operaciones ->',len(ev),'sucesos distintos', file=sys.stderr)
cl=httpx.Client(timeout=20)
out=[]
for e in ev:
    i=e['inst']
    if i.startswith('HL:') or 'XPERP' in i: e['skip']=1; out.append(e); continue
    bars=[]; after=int((e['xt']+8*86400)*1000)
    for _ in range(3):
        r=cl.get('https://www.okx.com/api/v5/market/history-candles',params=dict(instId=i,bar='1H',after=after,limit=100)).json()
        d=r.get('data') or []
        if not d: break
        bars+=d; after=int(d[-1][0])
        if after/1000<e['xt']-3600: break
        time.sleep(0.12)
    bars=sorted({int(b[0]):b for b in bars}.values(),key=lambda b:int(b[0]))
    bars=[b for b in bars if int(b[0])/1000>=e['xt']-3600]
    if not bars: e['skip']=2; out.append(e); continue
    t0=e['xt']
    for lab,h in (('1h',1),('24h',24),('3d',72),('7d',168)):
        w=[b for b in bars if int(b[0])/1000<=t0+h*3600]
        if e['side']==1:
            e['rec_'+lab]=any(float(b[2])>=e['ep'] for b in w); e['worst_'+lab]=min(float(b[3]) for b in w)/e['ep']-1
        else:
            e['rec_'+lab]=any(float(b[3])<=e['ep'] for b in w); e['worst_'+lab]=1-max(float(b[2]) for b in w)/e['ep']
        e['last_'+lab]=(float(w[-1][4])/e['ep']-1)*e['side']
    out.append(e)
json.dump(out,open(sys.argv[2] if len(sys.argv)>2 else 'stops_recup.json','w'))
ok=[e for e in out if 'rec_7d' in e]
print('medidos',len(ok),'de',len(out))
for lab in ('1h','24h','3d','7d'):
    r=sum(e['rec_'+lab] for e in ok); w=sorted(e['worst_'+lab] for e in ok); l=sorted(e['last_'+lab] for e in ok)
    print(f"{lab}: vuelve al precio de entrada {r}/{len(ok)} · peor caída mediana {w[len(w)//2]*100:.1f}% · peor de todas {w[0]*100:.1f}% · si sigues dentro al final: mediana {l[len(l)//2]*100:+.1f}%, media {sum(l)/len(l)*100:+.1f}%")
