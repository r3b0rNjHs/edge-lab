"""mm-cerebro-aparcado (27-12-2026): episodios «posición en pérdida» fabricados con las velas de 1 min de todas las monedas,
para que el cerebro aprenda a decidir si una posición aparcada va a volver. Sin mirar al futuro en las variables.

  python episodios.py <carpeta de velas> <d0> <d1> <out.pkl>   (d0..d1: días de ENTRADA, AAAA-MM-DD)

Entradas hipotéticas: cada 60 min, en cada moneda con volumen de 24 h ≥ 5 M$ (como la v13), un largo y un corto al cierre
de la vela. Puntos de decisión: el primer minuto en que la posición pierde ≥ 3 %, ≥ 6 % y ≥ 10 % (cada uno es un episodio).
Resultado, con las reglas de la v16 desde la entrada: vuelve si toca el precio de entrada antes del stop del 40 % y antes de
7 días; si no, sale en el stop o al cierre de los 7 días.
  y = resultado de aguantar − resultado de salir en ese minuto (en %, × lado). y > 0: aguantar era mejor.
Variables en el minuto de decisión (velas cerradas): nivel (3/6/10), minutos desde la entrada, rendimientos de 5 min, 1 h,
4 h y 24 h × lado, rango de 24 h, posición en el rango de 24 h × lado, volumen de la última hora / media de 24 h, volumen
de 24 h (log), hora UTC y lado.
"""
import csv
import io
import math
import pickle
import sys
import zipfile
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

STOP, HOLD, LEVELS, EVERY = 0.40, 7 * 1440, (0.03, 0.06, 0.10), 60


def load(folder: Path):
    by = defaultdict(list)
    for f in folder.glob("*-candlesticks-*.zip"):
        by[f.name.split("-candlesticks-")[0]].append(f)
    for inst, files in sorted(by.items()):
        rows = {}
        for f in sorted(files):
            try:
                with zipfile.ZipFile(f) as z:
                    for m in z.namelist():
                        rd = csv.reader(io.TextIOWrapper(z.open(m), encoding="utf-8"))
                        next(rd, None)
                        for r in rd:
                            rows[int(r[8]) // 60000] = (float(r[2]), float(r[3]), float(r[4]), float(r[7]))
            except zipfile.BadZipFile:
                continue
        if len(rows) < 3000:
            continue
        m0, m1 = min(rows), max(rows)
        a = np.full((m1 - m0 + 1, 4), np.nan)
        for m, v in rows.items():
            a[m - m0] = v
        last = np.nan
        for j in range(len(a)):  # huecos: sin operación, precio del último cierre y volumen 0
            if np.isnan(a[j, 2]):
                a[j] = (last, last, last, 0.0)
            else:
                last = a[j, 2]
        yield inst, m0, a


def main(folder, d0, d1, out):
    t0 = int(datetime.fromisoformat(d0).replace(tzinfo=timezone.utc).timestamp()) // 60
    t1 = int(datetime.fromisoformat(d1).replace(tzinfo=timezone.utc).timestamp()) // 60 + 1440
    eps = []
    for inst, m0, a in load(Path(folder)):
        hi, lo, cl, vq = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
        cv = np.concatenate([[0.0], np.cumsum(vq)])
        for i in range(max(1440, t0 - m0), min(len(a) - 1, t1 - m0), EVERY):
            v24 = cv[i] - cv[i - 1440]
            if not v24 >= 5e6 or not cl[i - 1] > 0:
                continue
            px = cl[i - 1]
            end = min(len(a), i + HOLD)
            if end - i < HOLD * 0.5:
                continue
            for sg in (1.0, -1.0):
                worst = (lo[i:end] / px - 1) if sg > 0 else -(hi[i:end] / px - 1)
                best = (hi[i:end] / px - 1) if sg > 0 else -(lo[i:end] / px - 1)
                back = np.nonzero(best >= 0)[0]
                stop = np.nonzero(worst <= -STOP)[0]
                for L in LEVELS:
                    hit = np.nonzero(worst <= -L)[0]
                    if not len(hit):
                        break
                    k = int(hit[0])
                    if len(stop) and stop[0] <= k:
                        break
                    j = i + k  # minuto de decisión: se decide con la vela j cerrada (se sale al cierre de j)
                    exit_now = sg * (cl[j] / px - 1)
                    rb = back[back > k]
                    st = stop[stop > k]
                    if len(rb) and (not len(st) or rb[0] < st[0]):
                        hold = 0.0
                    elif len(st):
                        hold = -STOP
                    else:
                        hold = sg * (cl[end - 1] / px - 1)
                    def r(w):
                        return sg * (cl[j] / cl[j - w] - 1) if j - w >= 0 and cl[j - w] > 0 else np.nan
                    h24, l24 = np.max(hi[j - 1439:j + 1]), np.min(lo[j - 1439:j + 1])
                    pos = (cl[j] - l24) / (h24 - l24) if h24 > l24 else 0.5
                    v1h = cv[j + 1] - cv[j - 59]
                    v24j = cv[j + 1] - cv[j - 1439]
                    eps.append(dict(inst=inst, ts=(m0 + j) * 60, entry_ts=(m0 + i) * 60, sg=sg, level=L, mins=k,
                                    r5=r(5), r60=r(60), r240=r(240), r1440=r(1440), rng24=h24 / l24 - 1,
                                    pos24=pos if sg > 0 else 1 - pos, vratio=v1h / max(v24j / 24, 1.0),
                                    lv24=math.log10(max(v24j, 1.0)), hour=((m0 + j) % 1440) // 60,
                                    exit_now=exit_now, hold=hold, y=hold - exit_now))
    pickle.dump(eps, open(out, "wb"))
    print(len(eps), "episodios")


if __name__ == "__main__":
    main(*sys.argv[1:5])
