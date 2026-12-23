import json,statistics as st,collections
O=json.load(open('/tmp/claude-0/s/497661298088/scratchpad/agente_b/contexto.json'))
CUT=1797681600  # 19-12 12:00 UTC
def auc(pos,neg):
    if not pos or not neg: return None
    allv=sorted([(v,1) for v in pos]+[(v,0) for v in neg]); # rank-based with ties
    ranks={};i=0
    while i<len(allv):
        j=i
        while j<len(allv) and allv[j][0]==allv[i][0]: j+=1
        r=(i+j+1)/2
        for k in range(i,j): ranks.setdefault(k,r)
        i=j
    rs=sum(ranks[k] for k,(v,l) in enumerate(allv) if l==1)
    return (rs-len(pos)*(len(pos)+1)/2)/(len(pos)*len(neg))
keys=[k for k in O[0] if k not in ('i','t','side','worst','nvers','vers','hora')]
keys+= [k for k in set().union(*[o.keys() for o in O]) if k not in keys and k not in ('i','t','side','worst','nvers','vers','hora')]
H1=[o for o in O if o['t']<CUT]; H2=[o for o in O if o['t']>=CUT]
lab=lambda o:o['worst']<-0.02
print('mitad1 n',len(H1),'perd',sum(map(lab,H1)),' mitad2 n',len(H2),'perd',sum(map(lab,H2)))
res=[]
for k in keys:
    row=[]
    for H in (H1,H2,O):
        p=[o[k] for o in H if lab(o) and o.get(k) is not None]; n=[o[k] for o in H if not lab(o) and o.get(k) is not None]
        row.append((auc(p,n),len(p),st.median(p) if p else None,st.median(n) if n else None))
    res.append((k,row))
res.sort(key=lambda x:-abs((x[1][2][0] or .5)-.5))
print(f"{'variable':26s} {'AUC m1':>7s} {'AUC m2':>7s} {'AUC tot':>7s}   mediana perd / resto (total)   sirve")
for k,row in res:
    a1,a2,a=row[0][0],row[1][0],row[2][0]
    ok= a1 is not None and a2 is not None and ((a1>=.62 and a2>=.62) or (a1<=.38 and a2<=.38))
    print(f"{k:26s} {a1:7.3f} {a2:7.3f} {a:7.3f}   {row[2][2]:+.4f} / {row[2][3]:+.4f}  n_perd={row[2][1]}  {'SÍ' if ok else ''}")
# hora
print('\nhora: tasa de pérdidas por bloque de 4 h (m1 | m2 | total)')
for b in range(6):
    r=[]
    for H in (H1,H2,O):
        L=[o for o in H if o['hora']//4==b]; r.append('%4d %5.1f%%'%(len(L),100*sum(map(lab,L))/max(len(L),1)))
    print(f'{4*b:02d}-{4*b+4:02d} UTC  '+' | '.join(r))
