import sqlite3,json,os,statistics as st
D='/tmp/claude-0/s/497661298088/scratchpad/agente_b/cache'
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
CUT=1797681600
C={}
def cd(i):
    if i not in C:
        fn=f'{D}/{i}.json'; C[i]={int(k):v for k,v in json.load(open(fn)).items()} if os.path.exists(fn) else {}
    return C[i]
for S in ['market_maker_v10','market_maker_v4','market_maker_v7','market_maker_v3','market_maker_v11','market_maker_v12']:
    rt=c.execute("select inst,entry_ts,exit_ts,entry_px,note,net_ret,abs(qty)*entry_px from round_trips where strategy=?",(S,)).fetchall()
    hold=[x-e for i,e,x,*_ in rt]; hold.sort()
    print('\n==',S,'n',len(rt),'duración mediana %.0fs p90 %.0fs'%(hold[len(hold)//2],hold[int(.9*len(hold))]),
          'abiertas >5min: %d'%sum(h>300 for h in hold))
    for K in (5,15):
      for X in (100,200,300,500):
        out=[]
        for half in (0,1):
            base=new=0;n=0;nt=0
            for i,e,x,px,note,nr,sz in rt:
                if (e>=CUT)!=bool(half): continue
                side=1 if note.startswith('long') else -1
                base+=30*nr; r=nr
                m=int(e//60)*60; k=cd(i).get(m+(K-1)*60)
                if x-e>K*60 and k:
                    mk=side*(k[3]/px-1)
                    if mk< -X/1e4: r=mk-0.0007; n+=1; nt+= nr< -0.02
                new+=30*r
            out.append(f'm{half+1}: corta {n:3d} (colas {nt}) {base:+6.2f}$→{new:+6.2f}$')
        print(f'  a {K:2d} min si va < -{X/100:.0f} %: '+' | '.join(out))
