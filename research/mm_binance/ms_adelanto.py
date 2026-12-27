"""mm-ms-adelanto (regla fijada el 27-12, 6d0b1f3): en milisegundos, ¿se había movido Binance en contra justo antes de que nos llenaran en OKX?
  python ms_adelanto.py <dir ms de Binance> TRAMO:pkl:dir_datos_okx [...]
mov(W) = −lado · (cambio del último precio de Binance en [t−W, t) − cambio del último precio de OKX en [t−W, t)), en pb; t = la operación de OKX
que nos llena (modo tick, en ms). Positivo = Binance ya se había ido en contra. Regla: W = 500 ms, marcada si mov ≥ 5 pb.
"""
import os
import pickle
import sys
import time

import numpy as np

W, MARK = 0.5, 5.0


def last(ts_arr, px_arr, t):
    i = np.searchsorted(ts_arr, t, side="left") - 1
    return float(px_arr[i]) if i >= 0 and t - ts_arr[i] < 120 else None


def main(bn, *tramos):
    for arg in tramos:
        name, pkl, okx = arg.split(":")
        _, out, _, _ = pickle.load(open(pkl, "rb"))
        nph = len(out)
        cb, co, rows, miss = {}, {}, [], 0
        for trips in out.values():
            for t in trips:
                ts, net, pnl, inst, side = float(t[0]), t[1], t[5], t[4], t[8]
                day = time.strftime("%Y-%m-%d", time.gmtime(ts - 1))
                sym = inst.replace("-USDT-SWAP", "USDT")
                kb = (sym, day)
                if kb not in cb:
                    f = f"{bn}/{sym}-{day}.npz"
                    z = np.load(f) if os.path.exists(f) else None
                    cb[kb] = (z["t"] / 1000.0, z["px"]) if z is not None else None
                ko = (inst, day)
                if ko not in co:
                    f = f"{okx}/{day}/{inst}.npz"
                    z = np.load(f) if os.path.exists(f) else None
                    co[ko] = (z["tt"], z["tp"]) if z is not None and len(z["tt"]) else None
                if cb[kb] is None or co[ko] is None:
                    miss += 1
                    continue
                s = 1 if side == "long" else -1
                r = [net, pnl / nph]
                for w in (0.2, 0.5, 1.0):
                    b1, b0 = last(*cb[kb], ts), last(*cb[kb], ts - w)
                    o1, o0 = last(*co[ko], ts - 0.001), last(*co[ko], ts - w)
                    r.append(np.nan if None in (b1, b0, o1, o0) else -s * (np.log(b1 / b0) - np.log(o1 / o0)) * 1e4)
                rows.append(r)
        a = np.array(rows)
        print(f"== {name}: {len(a)} entradas con Binance ({miss} sin datos)")
        for k, w in ((3, 0.5), (2, 0.2), (4, 1.0)):
            g = a[:, k]
            ok = ~np.isnan(g)
            m = ok & (g >= MARK)
            n_ = ok & (g < MARK)
            print(f"   W={int(w * 1000)} ms: marcadas {m.sum():4d} · neto {100 * a[m, 0].mean() if m.any() else float('nan'):+.3f} % · golpes "
                  f"{100 * np.mean(a[m, 0] < -0.02) if m.any() else float('nan'):.1f} % | resto {n_.sum():5d} · neto {100 * a[n_, 0].mean():+.3f} % · "
                  f"golpes {100 * np.mean(a[n_, 0] < -0.02):.1f} % | |mov| ≥ 5 pb: {np.mean(np.abs(g[ok]) >= MARK) * 100:.1f} %")
            if k == 3:
                for lo, hi in ((-1e9, -5), (-5, -1), (-1, 1), (1, 5), (5, 15), (15, 1e9)):
                    mm = ok & (g >= lo) & (g < hi)
                    if mm.any():
                        print(f"        mov {lo:>5.0f}..{hi:<5.0f}: {mm.sum():5d} · neto {100 * a[mm, 0].mean():+.3f} % · golpes {100 * np.mean(a[mm, 0] < -0.02):.1f} %")


if __name__ == "__main__":
    main(*sys.argv[1:])
