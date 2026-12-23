import json,sqlite3
O=json.load(open('/tmp/claude-0/s/497661298088/scratchpad/agente_b/contexto.json'))
F={(o['i'],o['side'],int(o['t']//60)*60):o for o in O}
c=sqlite3.connect('/tmp/claude-0/s/497661298088/scratchpad/bk2.sqlite')
CUT=1797681600
for S in ['market_maker_v10','market_maker_v4','market_maker_v3','market_maker_v7','market_maker_v11']:
    rt=[]
    for i,t,note,nr,sz in c.execute("select inst,entry_ts,note,net_ret,abs(qty)*entry_px from round_trips where strategy=?",(S,)):
        side=1 if note.startswith('long') else -1
        o=F.get((i,side,int(t//60)*60))
        if o: rt.append((t,nr,o))
    print('\n==',S,len(rt))
    for k in ['mon_absret24h','mon_rango1h','mon_vol1h_vs_24h','mon_rango4h','mon_absret4h','mon_rango24h']:
        m1=sorted(o[k] for t,nr,o in rt if t<CUT and o.get(k) is not None)
        if len(m1)<50: continue
        for qq in (0.7,0.8,0.9):
            th=m1[int(qq*len(m1))]
            out=[]
            for half in (0,1):
                L=[(nr,o) for t,nr,o in rt if (t>=CUT)==bool(half) and o.get(k) is not None]
                keep=[nr for nr,o in L if o[k]<th]; drop=[nr for nr,o in L if o[k]>=th]
                out.append(f"m{half+1}: quita {len(drop):3d} ({sum(x< -0.02 for x in drop)} colas de {sum(x<-0.02 for x,_ in L)}) suma quitada {30*sum(drop):+6.2f}$ queda {30*sum(keep):+6.2f}$")
            print(f"  {k:18s} >= p{int(qq*100)} ({th:.4f}) | "+' | '.join(out))
