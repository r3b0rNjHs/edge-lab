"""Monte Carlo del plan maestro: dos motores (micro v16 con capacidad limitada + cartera de 7 acciones con filtro a 1,5×). Vectorizado."""
import sys, json, numpy as np, pandas as pd
S = sys.argv[1] if len(sys.argv) > 1 else "."  # carpeta con acc15.csv (research/apalancamiento_acciones.py) y v16_daily.json
acc=pd.read_csv(f"{S}/acc15.csv",index_col=0)['r'].values
v=json.load(open(f"{S}/v16_daily.json")); tr=[np.array(list(t.values()))/100 for t in v.values()]
rng=np.random.default_rng(7); N=5000; YEARS=10; D=365*YEARS
def boot_acc():
    # bloques de 20 días hábiles; los días de fin de semana, 0 (aprox.: 252 días con rendimiento de 365)
    nb=252*YEARS//20+2; st=rng.integers(0,len(acc)-20,(N,nb)); x=acc[(st[:,:,None]+np.arange(20)).reshape(N,-1)][:,:252*YEARS]
    out=np.zeros((N,D)); pos=(np.arange(252*YEARS)*365/252).astype(int); out[:,pos]=x; return out
def boot_mm():
    pool=np.concatenate(tr); starts=np.concatenate([np.arange(len(t)-10)+sum(len(u) for u in tr[:i]) for i,t in enumerate(tr)])
    nb=D//10+1; st=starts[rng.integers(0,len(starts),(N,nb))]; return pool[(st[:,:,None]+np.arange(10)).reshape(N,-1)][:,:D]
A0=boot_acc(); M0=boot_mm(); mu=acc.mean()*252/365
SC={"optimista":dict(fv=1.0,C=3000,fa=1.0),"prudente":dict(fv=0.5,C=1000,fa=0.5),"pesimista":dict(fv=0.0,C=1000,fa=0.25)}
rows=[]
for sc,p in SC.items():
    A=A0-(1-p['fa'])*mu*(A0!=0)*365/252; M=M0*p['fv']
    for start,aporte in ((100,0),(100,200),(100,500),(1000,500),(5000,500)):
        c=np.full(N,float(start)); idx=np.ones(N); peak=np.ones(N); worst=np.zeros(N); snap={0:c.copy()}
        for d in range(D):
            mic=np.minimum(p['C'],0.5*c) if p['fv']>0 else 0.0
            ret=M[:,d]*mic+A[:,d]*(c-mic)
            idx=idx*(1+np.where(c>0,ret/np.maximum(c,1e-9),0)); c=np.maximum(c+ret,0)
            peak=np.maximum(peak,idx); worst=np.minimum(worst,idx/peak-1)
            if (d+1)%30==0: c+=aporte
            if (d+1)%365==0: snap[(d+1)//365]=c.copy()
        q=lambda y: [int(np.percentile(snap[y],x)) for x in (10,50,90)]
        rows.append(dict(escenario=sc,inicio=start,aporte=aporte,**{f"a{y}":q(y) for y in (1,3,5,10)},aportado10=start+aporte*121,
            p100k10=round(float((snap[10]>=1e5).mean()),3),p_dd30=round(float((worst<=-.3).mean()),3),dd_mediana=round(float(np.median(worst)),3),
            rent_anual_mediana=round(float(np.median(idx**(1/YEARS)-1)),3)))
        print(rows[-1],flush=True)
json.dump(rows,open(f"{S}/montecarlo.json","w"),ensure_ascii=False)
