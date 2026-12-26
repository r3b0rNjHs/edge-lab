"""mm-evitar-golpes (26-12-2026): contexto de precio de cada operación simulada, con el LADO, desde las velas de 1 min
(solo velas cerradas antes de la entrada) y, solo para describir, lo que hizo el precio después.

  python contexto.py <tramo>:<pkl con lado>:<carpeta de velas> [...] <out.pkl>
Rasgos (con signo del lado: + = a favor de nuestra posición):
  sret_W   rendimiento de las W anteriores × lado (W = 5 min, 1 h, 4 h, 24 h). Negativo = la moneda ya venía en contra
           (comprar en una caída, vender en una subida).
  ext24    dónde está el precio en el rango de 24 h, mirado desde el lado: 0 = en el extremo malo (largo en el mínimo,
           corto en el máximo), 1 = en el bueno.
  after_D  (solo describe, no se usa para decidir) precio D días después de la entrada frente al de entrada × lado.
"""
import csv
import io
import pickle
import sys
import zipfile
from pathlib import Path

import numpy as np

W = {"5m": 5, "1h": 60, "4h": 240, "24h": 1440}
cache = {}


def closes(folder: Path, inst: str):
    k = (str(folder), inst)
    if k not in cache:
        rows = {}
        for f in sorted(folder.glob(f"{inst}-candlesticks-*.zip")):
            with zipfile.ZipFile(f) as z:
                for m in z.namelist():
                    rd = csv.reader(io.TextIOWrapper(z.open(m), encoding="utf-8"))
                    next(rd, None)
                    for r in rd:
                        rows[int(r[8]) // 60000] = (float(r[2]), float(r[3]), float(r[4]))
        if not rows:
            cache[k] = None
        else:
            m0, m1 = min(rows), max(rows)
            a = np.full((m1 - m0 + 1, 3), np.nan)
            for m, v in rows.items():
                a[m - m0] = v
            # rellenar huecos con el último cierre
            for j in range(1, len(a)):
                if np.isnan(a[j, 2]):
                    a[j] = a[j - 1, 2]
            cache[k] = (m0, a)
    return cache[k]


def main():
    rows = []
    for arg in sys.argv[1:-1]:
        tramo, pkl, folder = arg.split(":")
        folder = Path(folder)
        name, out, _, _ = pickle.load(open(pkl, "rb"))
        nph = len(out)
        for ph, trips in out.items():
            for t in trips:
                ts, ret, inst, usd, hold, side = t[0], t[1], t[4], t[5], t[6], t[8]
                sg = 1.0 if side in ("long", 1, "buy") else -1.0
                c = closes(folder, inst)
                r = dict(tramo=tramo, nph=nph, ts=ts, inst=inst, ret=ret, usd=usd, hold=hold, sg=sg, golpe=ret < -0.02)
                if c is not None:
                    m0, a = c
                    i = int(ts // 60) - m0 - 1  # última vela cerrada
                    if 0 <= i < len(a):
                        px = a[i, 2]
                        for k, w in W.items():
                            r["sret_" + k] = sg * (px / a[i - w, 2] - 1) if i - w >= 0 else np.nan
                        if i - 1440 >= 0:
                            hi, lo = np.nanmax(a[i - 1440:i + 1, 0]), np.nanmin(a[i - 1440:i + 1, 1])
                            pos = (px - lo) / (hi - lo) if hi > lo else 0.5
                            r["ext24"] = pos if sg < 0 else 1 - pos
                            r["ext24"] = 1 - r["ext24"]  # 0 = extremo malo
                        for d in (1, 3, 7):
                            j = i + d * 1440
                            r[f"after_{d}d"] = sg * (a[j, 2] / px - 1) if j < len(a) else np.nan
                rows.append(r)
    pickle.dump(rows, open(sys.argv[-1], "wb"))
    print(len(rows), "operaciones")


if __name__ == "__main__":
    main()
