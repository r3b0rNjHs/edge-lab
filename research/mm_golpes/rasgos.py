"""mm-evitar-golpes, exploración (26-12-2026): rasgos de la moneda EN LA ENTRADA de cada operación simulada de la v14 (S20)
y su relación con los golpes (pérdida > 2 %). Solo datos anteriores a la entrada.

  python rasgos.py <tramo>:<S20.pkl>:<candles_ext.pkl> [...] <specs.json> <out.pkl>
Rasgos: rango 30 min y 4 h (velas cerradas), volumen 24 h, edad del perpetuo (días desde listTime), golpes previos de la
misma moneda en el mismo tramo (memoria), operaciones previas en las 24 h anteriores, lado.
"""
import collections
import json
import pickle
import sys

import numpy as np

specs = {d["instId"]: d for d in json.load(open(sys.argv[-2]))["data"]}
rows = []
for arg in sys.argv[1:-2]:
    tramo, pkl, extp = arg.split(":")
    ext = pickle.load(open(extp, "rb"))
    name, out, _, _ = pickle.load(open(pkl, "rb"))
    nph = len(out)
    for ph, trips in out.items():
        trips = sorted(trips, key=lambda t: t[0])
        hist = collections.defaultdict(list)  # inst -> [(exit_ts, net_ret)]
        for t in trips:
            ts, ret, inst, usd, hold = t[0], t[1], t[4], t[5], t[6]
            side, notional = (t[8], t[9]) if len(t) > 9 else (0, np.nan)
            e = ext.get(inst)
            r30 = r4 = v24 = np.nan
            if e is not None:
                m = int(ts // 60) - e[0]
                if 0 <= m < len(e[1]):
                    r30, r4, v24 = e[1][m], e[2][m], e[3][m]
            lt = specs.get(inst, {}).get("listTime")
            age = (ts - int(lt) / 1000) / 86400 if lt else np.nan
            past = [x for x in hist[inst] if x[0] <= ts]
            g_prev = sum(1 for x in past if x[1] < -0.02)
            n24 = sum(1 for x in past if x[0] > ts - 86400)
            rows.append(dict(tramo=tramo, ph=ph, nph=nph, ts=ts, inst=inst, ret=ret, usd=usd, side=side, notional=notional,
                             r30=r30, r4=r4, v24=v24, age=age, g_prev=g_prev, n_prev=len(past), n24=n24,
                             golpe=ret < -0.02))
            hist[inst].append((ts + hold, ret))
pickle.dump(rows, open(sys.argv[-1], "wb"))
print(len(rows), "operaciones")
