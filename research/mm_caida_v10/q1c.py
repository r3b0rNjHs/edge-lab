import sqlite3,datetime as dt
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
print('version  ops | cuerpo(n,$,pb) | colas<-2% (n,$) | total$ | a30$ fijo: cuerpo, colas')
for (s,) in c.execute("select distinct strategy from round_trips where strategy like 'market_maker%' order by 1").fetchall():
    r=c.execute("select abs(qty)*entry_px,net_ret from round_trips where strategy=?",(s,)).fetchall()
    b=[x for x in r if x[1]>=-0.02]; t=[x for x in r if x[1]<-0.02]
    f=lambda L:sum(a*n for a,n in L)
    print(f"{s:22s} {len(r):4d} | {len(b):4d} {f(b):+7.2f} {1e4*sum(n for _,n in b)/max(len(b),1):+5.1f}pb | {len(t):3d} {f(t):+7.2f} | {f(r):+7.2f} | {30*sum(n for _,n in b):+6.2f} {30*sum(n for _,n in t):+7.2f}")
print()
S='market_maker_v10'
for r in c.execute("select inst,datetime(entry_ts,'unixepoch'),datetime(exit_ts,'unixepoch'),abs(qty)*entry_px,net_ret,abs(qty)*entry_px*net_ret,note,qty from round_trips where strategy=? and net_ret<-0.02 order by entry_ts",(S,)):
    print(r)
