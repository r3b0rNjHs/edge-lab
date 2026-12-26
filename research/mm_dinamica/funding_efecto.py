"""¿Cuánto cambia el funding los resultados de S20 (la v14) y A0 (la v13)? (26-12-2026, a raíz del vigilante a130)

El simulador no cuenta el funding. Aquí se suma a cada operación cerrada el funding real de OKX de los cobros que caen
dentro de la operación (los largos pagan si la tasa es positiva; los cortos cobran).
  python funding_efecto.py <funding.json> <mes2_ts> <pkl> [<pkl>...]
"""
import bisect
import json
import pickle
import sys

import numpy as np


def main(fpath, m2, *pkls):
    F = json.load(open(fpath))
    m2 = float(m2)
    idx = {k: ([r[0] for r in v], np.cumsum([0.0] + [r[1] for r in v])) for k, v in F.items()}
    for p in pkls:
        name, out, _, _ = pickle.load(open(p, "rb"))
        trips = [t for ph in out.values() for t in ph]
        nph = len(out)
        pnl0 = pnl1 = 0.0
        months = {0: [0.0, 0.0], 1: [0.0, 0.0]}
        long_h = [0, 0]
        missing = 0
        worst = []
        for t in trips:
            entry, net, _, how, inst, pnl, hold = t[:7]
            side, notional = t[8], t[9]
            f = 0.0
            if inst in idx and idx[inst][0]:
                ts, cs = idx[inst]
                a, b = bisect.bisect_right(ts, entry), bisect.bisect_right(ts, entry + hold)
                rate = cs[b] - cs[a]
                f = -(1 if side == "long" else -1) * rate * notional
                long_h[int(hold > 4 * 3600)] += 1
            else:
                missing += 1
            m = int(entry >= m2)
            months[m][0] += pnl
            months[m][1] += pnl + f
            worst.append((f, inst, side, hold / 3600))
        worst.sort()
        tot0 = sum(v[0] for v in months.values()) / nph
        tot1 = sum(v[1] for v in months.values()) / nph
        print(f"{name}: {len(trips) // nph} ops/fase · sin funding {tot0:+.2f} $ · con funding {tot1:+.2f} $ "
              f"(mes 1 {months[0][0] / nph:+.2f} → {months[0][1] / nph:+.2f} · mes 2 {months[1][0] / nph:+.2f} → "
              f"{months[1][1] / nph:+.2f}) · >4 h: {long_h[1] // nph} ops · sin datos de funding {missing // nph}")
        print("   peores:", [(round(float(f), 2), i, s, round(h, 1)) for f, i, s, h in worst[:4]])


if __name__ == "__main__":
    main(*sys.argv[1:])
