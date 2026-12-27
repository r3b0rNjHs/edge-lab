"""mm-sim-calibrar (27-12-2026): el simulador frente a las versiones reales en papel, día a día y moneda a moneda.
  python calibrar.py <lectura.json o copia .sqlite> <estrategia real>:<pkl del simulador> [...]
Por día UTC de entrada: operaciones, $ y golpes (< −2 %) de la real y del simulador (media de las fases); y las monedas que más
se separan. Solo los días que cubren los dos.
"""
import collections
import json
import pickle
import sqlite3
import sys
from datetime import datetime, timezone


def real_trips(src, strat):
    if src.endswith(".json"):
        d = json.load(open(src))
        rows = [t for t in d["operaciones_72h"] if t["strategy"] == strat and t["status"] == "closed"]
    else:
        c = sqlite3.connect(src)
        c.row_factory = sqlite3.Row
        rows = [dict(r) for r in c.execute("select * from round_trips where strategy=? and status='closed'", (strat,))]
    return [(t["entry_ts"], t["inst"], (t["net_ret"] or 0) * abs(t["qty"]) * t["entry_px"], t["net_ret"] or 0) for t in rows]


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%m-%d")


src = sys.argv[1]
for arg in sys.argv[2:]:
    strat, pkl = arg.split(":")
    R = real_trips(src, strat)
    _, out, _, _ = pickle.load(open(pkl, "rb"))
    nph = len(out)
    S = [(t[0], t[4], t[5] / nph, t[1]) for tr in out.values() for t in tr]
    rd = {day(t[0]) for t in R}
    sd = {day(t[0]) for t in S}
    days = sorted(rd & sd)
    if R:
        days = [d for d in days if d >= day(min(t[0] for t in R))]
    print(f"== {strat} (real) frente a {pkl.split('/')[-1]} (simulador)")
    tot = [0, 0.0, 0, 0, 0.0, 0]
    for d in days:
        r = [t for t in R if day(t[0]) == d]
        s = [t for t in S if day(t[0]) == d]
        a = (len(r), sum(t[2] for t in r), sum(t[3] < -0.02 for t in r))
        b = (len(s) / nph, sum(t[2] for t in s), sum(t[3] < -0.02 for t in s) / nph)
        print(f"  {d}: real {a[0]:4d} ops {a[1]:+7.2f} $ {a[2]} golpes · simulador {b[0]:6.1f} ops {b[1]:+7.2f} $ {b[2]:.1f} golpes")
        for i, v in enumerate(a + b):
            tot[i] += v
        cr, cs = collections.defaultdict(float), collections.defaultdict(float)
        for t in r:
            cr[t[1]] += t[2]
        for t in s:
            cs[t[1]] += t[2]
        diff = sorted(((cs.get(k, 0) - cr.get(k, 0), k) for k in set(cr) | set(cs)), key=lambda x: -abs(x[0]))[:3]
        print("      más diferencia (sim − real): " + ", ".join(f"{k.split('-')[0]} {v:+.2f}" for v, k in diff))
    print(f"  total: real {tot[0]} ops {tot[1]:+.2f} $ {tot[2]} golpes · simulador {tot[3]:.1f} ops {tot[4]:+.2f} $ {tot[5]:.1f} golpes")
