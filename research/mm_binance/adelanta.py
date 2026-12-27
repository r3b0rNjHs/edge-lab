"""mm-binance-adelanta (regla fijada el 27-12, commit a82c44b): ¿se había ido ya Binance en contra cuando nos llenaron en OKX?
  python adelanta.py <dir segundos de Binance> TRAMO:pkl:dir_datos_okx [...]
gap = (cambio del último precio de Binance de t−11 a t−1) − (cambio del precio medio de OKX de t−11 a t−1), en pb, con el signo de
nuestro lado: positivo = Binance ya se había ido en contra. Se usa hasta t−1 (no el segundo de la entrada) para no mirar al futuro.
"""
import bisect
import os
import pickle
import sys
import time
from collections import defaultdict

import numpy as np

W, MARK = 10, 10.0


def bn_px(cache, d, sym, day, t):
    k = (sym, day)
    if k not in cache:
        f = f"{d}/{sym}-{day}.npz"
        cache[k] = np.load(f) if os.path.exists(f) else None
    z = cache[k]
    if z is None:
        return None
    i = np.searchsorted(z["sec"], t, side="right") - 1
    if i < 0 or t - z["sec"][i] > 60:
        return None
    return float(z["px"][i])


def okx_mid(cache, d, inst, day, t):
    k = (inst, day)
    if k not in cache:
        f = f"{d}/{day}/{inst}.npz"
        cache[k] = np.load(f) if os.path.exists(f) else None
    z = cache[k]
    if z is None:
        return None
    i = t - int(z["t0"])
    if i < 0 or i >= int(z["keep"]):
        return None
    b, a = float(z["bid"][i]), float(z["ask"][i])
    return (a + b) / 2 if a > 0 and b > 0 else None


def main(bn_dir, *tramos):
    for arg in tramos:
        name, pkl, okx_dir = arg.split(":")
        _, out, _, _ = pickle.load(open(pkl, "rb"))
        nph = len(out)
        cb, co = {}, {}
        rows = []
        miss = 0
        for trips in out.values():
            for t in trips:
                ts, net, pnl, inst, side = int(t[0]), t[1], t[5], t[4], t[8]
                day = time.strftime("%Y-%m-%d", time.gmtime(ts - W - 1))
                sym = inst.replace("-USDT-SWAP", "USDT")
                b1, b0 = bn_px(cb, bn_dir, sym, day, ts - 1), bn_px(cb, bn_dir, sym, day, ts - W - 1)
                o1, o0 = okx_mid(co, okx_dir, inst, day, ts - 1), okx_mid(co, okx_dir, inst, day, ts - W - 1)
                if None in (b1, b0, o1, o0):
                    miss += 1
                    continue
                s = 1 if side == "long" else -1
                gap = -s * (np.log(b1 / b0) - np.log(o1 / o0)) * 1e4
                rows.append((gap, net, pnl / nph, ts // 86400))
        a = np.array(rows)
        m = a[:, 0] >= MARK
        print(f"== {name}: {len(a)} operaciones con Binance ({miss} sin datos) · marcadas (gap ≥ {MARK:.0f} pb) {m.sum()}")
        for lab, mm in (("marcadas", m), ("no marcadas", ~m)):
            if mm.any():
                print(f"   {lab:12s}: {mm.sum():5d} ops · neto medio {100 * a[mm, 1].mean():+.3f} % · golpes (< −2 %) "
                      f"{100 * np.mean(a[mm, 1] < -0.02):.1f} % · $ {a[mm, 2].sum():+.2f}")
        print(f"   total {a[:, 2].sum():+.2f} $ · sin las marcadas {a[~m, 2].sum():+.2f} $")
        for lo, hi in ((-1e9, -10), (-10, -3), (-3, 3), (3, 10), (10, 25), (25, 1e9)):
            mm = (a[:, 0] >= lo) & (a[:, 0] < hi)
            if mm.any():
                print(f"     gap {lo:>6.0f}..{hi:<6.0f}: {mm.sum():5d} ops · neto {100 * a[mm, 1].mean():+.3f} % · golpes {100 * np.mean(a[mm, 1] < -0.02):.1f} %")


if __name__ == "__main__":
    main(*sys.argv[1:])
