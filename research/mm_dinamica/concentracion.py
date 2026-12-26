"""Diagnóstico (no es una prueba): ¿de cuántas monedas sale la ganancia simulada de una variante? (RESULTS, 26-12-2026)
  python concentracion.py <variante.pkl> [...]
"""
import collections
import pickle
import sys
from datetime import datetime, timezone

import numpy as np

for f in sys.argv[1:]:
    name, out, _, _ = pickle.load(open(f, "rb"))
    nph = len(out)
    D = collections.defaultdict(list)
    for ph in out.values():
        for t in ph:
            D[t[4]].append(t)
    rows = sorted(((sum(t[5] for t in v) / nph, k, len(v) / nph, np.mean([t[1] for t in v]) * 100,
                    np.median([t[6] for t in v]), len({int(t[0] // 86400) for t in v})) for k, v in D.items()), reverse=True)
    tot = sum(r[0] for r in rows)
    print(f"== {f}: {len(rows)} monedas · total {tot:+.2f} $ · sin la mejor {tot - rows[0][0]:+.2f} · "
          f"sin las 3 mejores {tot - sum(r[0] for r in rows[:3]):+.2f}")
    for r in rows[:5]:
        print(f"   {r[1]:18s} {r[0]:+7.2f} $ · {r[2]:6.1f} ops/fase · media {r[3]:+.3f} % · espera mediana {r[4]:.0f} s · {r[5]} días")
    by = collections.defaultdict(lambda: collections.defaultdict(float))
    for k, v in D.items():
        for t in v:
            by[datetime.fromtimestamp(t[0], timezone.utc).strftime("%Y-%m")][k] += t[5] / nph
    ms = sorted(by)
    for a, b in zip(ms, ms[1:]):
        new = sum(v for k, v in by[b].items() if k not in by[a])
        print(f"   {b}: {sum(by[b].values()):+.2f} $, de ellos {new:+.2f} $ en monedas que no operó en {a}")
