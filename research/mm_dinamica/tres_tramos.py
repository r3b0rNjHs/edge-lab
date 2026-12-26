"""Fiabilidad de una variante con los tres tramos juntos (agosto-septiembre, octubre-noviembre, diciembre 1-25).
  python tres_tramos.py NOMBRE:pkl1,pkl2,pkl3 [...]
Por día (media de las fases): $ total, t por días, % de días ganadores, peor día, caída máxima, y $ por tramo.
Además, el capital final − capital inicial por tramo (media de las fases): cuenta las posiciones que siguen abiertas al acabar
el tramo valoradas a su precio, que las operaciones cerradas no ven (importa con salidas largas, como mm-aparcar).
"""
import collections
import math
import pickle
import sys

import numpy as np

print(f"{'variante':10s} {'$':>7s} {'t días':>6s} {'días+':>6s} {'peor día':>8s} {'caída':>7s}  por tramo")
for arg in sys.argv[1:]:
    name, files = arg.split(":")
    day = collections.defaultdict(float)
    parts = []
    finals = []
    for f in files.split(","):
        _, out, _, eq = pickle.load(open(f, "rb"))
        if isinstance(eq, dict) and eq:
            finals.append(sum(v - 100.0 for v in eq.values()) / len(eq))
        nph = len(out)
        tot = 0.0
        for trips in out.values():
            for t in trips:
                day[int(t[0] // 86400)] += t[5] / nph
                tot += t[5] / nph
        parts.append(tot)
    d0, d1 = min(day), max(day)
    x = np.array([day.get(k, 0.0) for k in range(d0, d1 + 1)])
    x = x[[k in day or True for k in range(d0, d1 + 1)]]
    t = x.mean() / (x.std(ddof=1) / math.sqrt(len(x))) if x.std() > 0 else float("nan")
    eq = np.cumsum(x)
    dd = float((eq - np.maximum.accumulate(np.concatenate([[0], eq]))[1:]).min())
    act = x[x != 0]
    print(f"{name:10s} {x.sum():+7.2f} {t:+6.2f} {100 * (act > 0).mean():5.0f}% {x.min():+8.2f} {dd:+7.2f}  "
          + " · ".join(f"{p:+.2f}" for p in parts)
          + ("  · capital final " + " · ".join(f"{v:+.2f}" for v in finals) + f" (suma {sum(finals):+.2f})" if finals else ""))
