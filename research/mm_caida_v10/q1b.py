import sqlite3
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
S='market_maker_v10'
t0=c.execute("select created_ts from accounts where strategy=?",(S,)).fetchone()[0]
rt=c.execute("select entry_ts,exit_ts,qty,entry_px from round_trips where strategy=?",(S,)).fetchall()
eq=c.execute("select ts,equity from equity where strategy=? order by ts",(S,)).fetchall()
import datetime as dt
last=None
mx=max(eq,key=lambda r:r[1]); print('max equity',mx[1],dt.datetime.utcfromtimestamp(mx[0]))
for ts,e in eq[::40]+[eq[-1]]:
    used=sum(abs(q)*p*(min(x,ts)-max(en,t0)) for en,x,q,p in rt if en<ts)
    sh=used/((ts-t0)*100); r=e/100-1
    print(dt.datetime.utcfromtimestamp(ts).strftime('%m-%d %H:%M'),'eq %.2f'%e,'uso %.1f%%'%(100*sh),'ret/uso %+.1f%%'%(100*r/sh if sh>1e-6 else 0))
