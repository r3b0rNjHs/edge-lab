"""Fiabilidad de variantes simuladas (fase_b.py sim): t por días, días ganadores, peor día, caída máxima y peor operación.
  python fiabilidad.py <variante.pkl> [...]
"""
import pickle,sys,math,numpy as np
from pathlib import Path
print(f"{'variante':10s} {'$':>7s} {'t días':>6s} {'días+':>6s} {'peor día':>8s} {'caída máx':>9s} {'peor op $':>9s} {'peor op %':>9s} {'ops':>5s}")
for f in sys.argv[1:]:
    name,out,_,_=pickle.load(open(f,'rb')); nph=len(out)
    allt=[t for ph in out for t in out[ph]]
    days={}
    for t in allt: days[int(t[0]//86400)]=days.get(int(t[0]//86400),0)+t[5]/nph
    k=sorted(days); v=np.array([days[d] for d in k])
    tt=v.mean()/(v.std(ddof=1)/math.sqrt(len(v)))
    c=np.cumsum(v); dd=float(np.max(np.maximum.accumulate(c)-c))
    print(f"{Path(f).stem:10s} {v.sum():+7.2f} {tt:+6.2f} {np.mean(v>0)*100:5.0f}% {v.min():+8.2f} {-dd:+9.2f} {min(t[5] for t in allt):+9.2f} {min(t[1] for t in allt)*100:+8.1f}% {len(allt)/nph:5.0f}")
