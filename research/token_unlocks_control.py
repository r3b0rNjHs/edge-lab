"""Control informativo de token_unlocks.py: mismas monedas y ventana en días al azar (±180 d, sin desbloqueos a < 15 d).

Uso: python research/token_unlocks_control.py <carpeta de caché de token_unlocks.py>. No decide nada."""
import sys; sys.path.insert(0,'.')
import numpy as np, pandas as pd
from research.token_unlocks import daily, DAY
from pathlib import Path
c=Path(sys.argv[1]); d=pd.read_csv(c/'unlock_moves.csv'); m=d[d['size']>=0.01]
btc=daily(c,'BTC-USDT-SWAP'); rng=np.random.default_rng(0)
cut=m.day.median()
for k,mm in ((7,2),(7,0),(3,0)):
  out=[]
  for half,msk in ((1,m.day<=cut),(2,m.day>cut)):
    ctrl=[]
    for r in m[msk].itertuples():
      px=daily(c,f'{r.sym}-USDT-SWAP'); days=px.index.values
      unl=set(d[d.sym==r.sym].day)
      # mismos días ±180 alrededor, sin desbloqueos cerca
      cand=[x for x in days if abs(x-r.day)<=180*DAY and all(abs(x-u)>15*DAY for u in unl)]
      for x in rng.choice(cand, size=min(5,len(cand)), replace=False) if cand else []:
        a,b=x-k*DAY,x+mm*DAY
        if a in px.index and b in px.index and a in btc.index and b in btc.index:
          ctrl.append(-(px.at[b,'c']/px.at[a,'o']-1)+(btc.at[b,'c']/btc.at[a,'o']-1)-0.003)
    real=m[msk][f'{k}/{mm}'].dropna()-0.003
    ctrl=np.array(ctrl)
    out.append(f"mitad {half}: desbloqueo media {real.mean()*100:+.2f} mediana {real.median()*100:+.2f} · azar (mismas monedas ±180 d) media {ctrl.mean()*100:+.2f} mediana {np.median(ctrl)*100:+.2f} n {len(ctrl)} · diferencia media {(real.mean()-ctrl.mean())*100:+.2f}")
  print(f"{k}/{mm}:", *out, sep="\n  ")
