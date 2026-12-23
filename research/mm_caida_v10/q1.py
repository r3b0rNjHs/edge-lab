import sqlite3, collections, datetime as dt
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
S='market_maker_v10'
print(c.execute("select status,count(*) from round_trips where strategy=? group by 1",(S,)).fetchall())
# equity
eq=c.execute("select ts,equity,cash,exposure from equity where strategy=? order by ts",(S,)).fetchall()
print('equity rows',len(eq), eq[0], eq[-1])
byday={}
for ts,e,ca,ex in eq:
    d=dt.datetime.utcfromtimestamp(ts).strftime('%m-%d'); byday.setdefault(d,[e,e,e,0]); byday[d][1]=e; byday[d][2]=min(byday[d][2],e);byday[d][3]=max(byday[d][3],ex or 0)
for d,v in byday.items(): print(d,'eq ini %.2f fin %.2f min %.2f maxexpo %.1f'%tuple(v))
rows=c.execute("select inst,entry_ts,exit_ts,qty,entry_px,exit_px,net_ret,gross_ret,fees,note from round_trips where strategy=? order by entry_ts",(S,)).fetchall()
D=collections.OrderedDict()
for inst,et,xt,q,ep,xp,nr,gr,fe,note in rows:
    d=dt.datetime.utcfromtimestamp(et).strftime('%m-%d')
    D.setdefault(d,[]).append((inst,abs(q)*ep,nr,note,et,q))
allsz=[r[1] for v in D.values() for r in v]; meansz=sum(allsz)/len(allsz)
print('tam medio %.2f'%meansz)
tot=[0,0,0]
for d,v in D.items():
    pnl=sum(s*n for _,s,n,_,_,_ in v); pnl25=sum(25*n for _,s,n,_,_,_ in v); pnlm=sum(meansz*n for _,s,n,_,_,_ in v)
    tot[0]+=pnl;tot[1]+=pnl25;tot[2]+=pnlm
    sz=[s for _,s,*_ in v]; insts=collections.Counter(i.split('-')[0] for i,*_ in v)
    stops=sum(1 for r in v if r[3] and 'stop' in r[3]); big=[(r[0].split('-')[0],round(r[1],1),round(100*r[2],1)) for r in v if r[2]<-0.02]
    wr=sum(1 for r in v if r[2]>0)/len(v)
    print(f"{d} ops {len(v):4d} pnl {pnl:+7.2f}$ | a25$ {pnl25:+6.2f} | amedio {pnlm:+6.2f} | tam med {sum(sz)/len(sz):5.1f} max {max(sz):5.1f} | ret medio {1e4*sum(r[2] for r in v)/len(v):+6.1f}pb acierto {wr:.0%} stops {stops} | {dict(insts.most_common(5))}")
    if big: print('     grandes:',big)
print('TOTAL real %.2f  a25 %.2f  amedio %.2f'%tuple(tot))
# notes
print(collections.Counter((r[9] or '').split(' ')[0] for r in rows))
# pnl by size bucket
B=collections.defaultdict(lambda:[0,0,0.0])
for inst,et,xt,q,ep,xp,nr,gr,fe,note in rows:
    s=abs(q)*ep; b='<20' if s<20 else '20-30' if s<30 else '30-50' if s<50 else '50-80' if s<80 else '>=80'
    B[b][0]+=1;B[b][1]+=s*nr;B[b][2]+=nr
for b,v in sorted(B.items()): print(b,'ops',v[0],'pnl %.2f'%v[1],'ret medio %.1f pb'%(1e4*v[2]/v[0]))
