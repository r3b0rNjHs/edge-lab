"""¿Se reconoce un día de frenesí con sus primeras operaciones? (idea mm-dias-frenesi, regla del 31-12-2026)
  python research/mm_frenesi.py jj.pkl sep.pkl on.pkl dic.pkl   (salidas del simulador de la v16; diseño = los dos primeros)
Trip: t[0] hora, t[1] neto, t[4] moneda, t[5] $, t[6] espera en s.
"""
import collections, pickle, sys
import numpy as np

N, WAIT, NET = 20, 15, 0.0015


def coin_days(f):
    _, out, _, _ = pickle.load(open(f, "rb"))
    nph = len(out); D = collections.defaultdict(list)
    for ph, trips in out.items():
        for t in trips:
            D[(ph, t[4], int(t[0] // 86400))].append(t)
    return D, nph


def tramo(f):
    D, nph = coin_days(f); sig, rest_sig, rest_no, pnl_sig, pnl_all, days = [], [], [], 0.0, 0.0, set()
    for (ph, coin, day), v in D.items():
        v.sort(key=lambda t: t[0]); pnl_all += sum(t[5] for t in v) / nph
        if len(v) <= N:
            rest_no += []; continue
        first, rest = v[:N], v[N:]
        s = np.median([t[6] for t in first]) <= WAIT and np.mean([t[1] for t in first]) >= NET
        (rest_sig if s else rest_no).extend(t[1] for t in rest)
        if s:
            days.add((coin, day)); pnl_sig += sum(t[5] for t in rest) / nph
    return dict(dias=len(days), ops_sig=len(rest_sig), media_sig=np.mean(rest_sig) if rest_sig else float("nan"),
                ops_no=len(rest_no), media_no=np.mean(rest_no), pnl_resto_sig=pnl_sig, pnl_total=pnl_all, cuales=sorted(days)[:8])


if __name__ == "__main__":
    import datetime as dt
    res = []
    for f in sys.argv[1:]:
        r = tramo(f); res.append(r)
        print(f"{f.split('/')[-1]}: {r['dias']} moneda-días con señal · resto del día con señal {r['ops_sig']} ops, media {r['media_sig']*100:+.3f} % · "
              f"resto de días {r['ops_no']} ops, media {r['media_no']*100:+.3f} % · $ del resto de días con señal {r['pnl_resto_sig']:+.2f} de {r['pnl_total']:+.2f}")
        print("   ", [(c, str(dt.date(1970, 1, 1) + dt.timedelta(d))) for c, d in r['cuales']])
    for name, part in (("diseño", res[:2]), ("prueba", res[2:])):
        a = sum(r['media_sig'] * r['ops_sig'] for r in part if r['ops_sig']) / max(1, sum(r['ops_sig'] for r in part))
        b = sum(r['media_no'] * r['ops_no'] for r in part) / sum(r['ops_no'] for r in part)
        print(f"{name}: con señal {a*100:+.3f} % por operación · sin señal {b*100:+.3f} % · cociente {a/b if b>0 else float('nan'):.1f}")
    print("días con señal en total:", sum(r['dias'] for r in res))
