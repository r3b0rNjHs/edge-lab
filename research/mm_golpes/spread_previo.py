"""mm-spread-estable (26-12-2026): ¿el spread ancho venía de antes (estructural) o se acaba de abrir (suceso)?
Para cada operación simulada, con el libro por segundo del historial (solo segundos anteriores a la entrada):
  frac_W  fracción de los W segundos anteriores con spread interior (spread − 2 ticks) ≥ 12 pb (W = 600, 3600, 4 h)
  sp_now  spread interior en el segundo anterior a la entrada (pb)
  python spread_previo.py <tramo>:<pkl>:<carpeta data> [...] <out.pkl>
"""
import pickle
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import numpy as np

WS = (600, 3600, 14400)
cache = {}


def inner(data: Path, inst: str, day: str):
    k = (str(data), inst, day)
    if k not in cache:
        f = data / day / f"{inst}.npz"
        if not f.exists():
            cache[k] = None
        else:
            z = np.load(f)
            bid, ask, tick = z["bid"], z["ask"], float(z["tick"])
            mid = (bid + ask) / 2
            with np.errstate(all="ignore"):
                sp = np.where((bid > 0) & (ask > 0), (ask - bid - 2 * tick) / mid * 1e4, np.nan)
            cache[k] = (int(z["t0"]), sp)
        if len(cache) > 400:
            cache.pop(next(iter(cache)))
    return cache[k]


rows = []
for arg in sys.argv[1:-1]:
    tramo, pkl, data = arg.split(":")
    data = Path(data)
    _, out, _, _ = pickle.load(open(pkl, "rb"))
    nph = len(out)
    for ph, trips in out.items():
        for t in sorted(trips, key=lambda t: (t[4], t[0])):
            ts, inst = int(t[0]), t[4]
            d = datetime.fromtimestamp(ts, timezone.utc).date()
            parts = []
            for dd in (d - timedelta(days=1), d):
                x = inner(data, inst, dd.isoformat())
                if x is not None:
                    parts.append(x)
            r = dict(tramo=tramo, nph=nph, ts=ts, inst=inst, ret=t[1], usd=t[5], golpe=t[1] < -0.02)
            if parts:
                t0 = parts[0][0]
                sp = np.concatenate([p[1] for p in parts]) if len(parts) == 2 and parts[1][0] == t0 + 86400 else parts[-1][1]
                if not (len(parts) == 2 and parts[1][0] == t0 + 86400):
                    t0 = parts[-1][0]
                i = ts - t0  # segundo de la entrada; se usan los anteriores
                if 0 < i <= len(sp):
                    r["sp_now"] = sp[i - 1]
                    for w in WS:
                        seg = sp[max(0, i - w):i]
                        ok = seg[~np.isnan(seg)]
                        r[f"frac_{w}"] = float((ok >= 12).mean()) if len(ok) > w * 0.5 else np.nan
            rows.append(r)
pickle.dump(rows, open(sys.argv[-1], "wb"))
print(len(rows), "operaciones")
