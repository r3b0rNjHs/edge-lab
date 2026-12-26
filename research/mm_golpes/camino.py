"""mm-stop-por-moneda (26-12-2026): camino del precio de cada operación simulada (velas de 1 min) para evaluar stops que
dependen de la propia moneda sin volver a simular. Solo vale para stops MÁS CERCANOS que el de S20 (20 %): si el peor
punto del camino (mínimo de los máximos/mínimos de las velas entre la entrada y la salida real) toca el stop nuevo, la
operación se cierra ahí; si no, se queda como estaba.

  python camino.py <tramo>:<pkl con lado>:<carpeta de velas> [...] <out.pkl>
Por operación: mae (peor excursión × lado), t_mae (min desde la entrada), y la volatilidad propia ANTES de la entrada:
  rng24 (máx/mín de 24 h − 1), rng4 (4 h), sd1m (desviación de los rendimientos de 1 min de 24 h, en %).
"""
import pickle
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contexto import closes  # noqa: E402

rows = []
for arg in sys.argv[1:-1]:
    tramo, pkl, folder = arg.split(":")
    folder = Path(folder)
    _, out, _, _ = pickle.load(open(pkl, "rb"))
    nph = len(out)
    for ph, trips in out.items():
        for t in trips:
            ts, ret, inst, usd, hold, side, notional = t[0], t[1], t[4], t[5], t[6], t[8], t[9]
            sg = 1.0 if side in ("long", 1, "buy") else -1.0
            r = dict(tramo=tramo, nph=nph, ph=ph, ts=ts, inst=inst, ret=ret, usd=usd, hold=hold, sg=sg, notional=notional)
            c = closes(folder, inst)
            if c is not None:
                m0, a = c
                i = int(ts // 60) - m0  # vela de la entrada
                j = int((ts + hold) // 60) - m0
                if 1440 <= i < len(a):
                    px = a[i - 1, 2]
                    seg = a[i:min(j, len(a) - 1) + 1]  # velas de la entrada a la salida (incluidas)
                    if len(seg):
                        worst = (seg[:, 1] / px - 1) if sg > 0 else -(seg[:, 0] / px - 1)
                        k = int(np.nanargmin(worst))
                        r["mae"], r["t_mae"] = float(np.nanmin(worst)), k
                    w = a[i - 1440:i]
                    r["rng24"] = float(np.nanmax(w[:, 0]) / np.nanmin(w[:, 1]) - 1)
                    w4 = a[i - 240:i]
                    r["rng4"] = float(np.nanmax(w4[:, 0]) / np.nanmin(w4[:, 1]) - 1)
                    cl = w[:, 2]
                    with np.errstate(all="ignore"):
                        lr = np.diff(np.log(cl))
                    r["sd1m"] = float(np.nanstd(lr) * 100)
            rows.append(r)
pickle.dump(rows, open(sys.argv[-1], "wb"))
print(len(rows), "operaciones")
