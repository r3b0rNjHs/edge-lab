"""Rejilla de políticas de ENTRADA sobre la grabadora (regla fijada en el informe antes de mirar).

  python grid.py --ds grab_ds.pkl --ext candles_ext.pkl --out grid_res.pkl [--procs 4]
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import pickle
import sys
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_replay as mr  # noqa: E402

START = datetime(2026, 12, 15, tzinfo=timezone.utc).timestamp()
SPLIT = datetime(2026, 12, 19, tzinfo=timezone.utc).timestamp()
END = datetime(2026, 12, 23, tzinfo=timezone.utc).timestamp()
PHASES = (0, 15, 30, 45)
BASE = replace(mr.V10, min_volume_usd=0.0, kill_drawdown=1.0)


def policies() -> list[mr.Policy]:
    P = [replace(BASE, name="v10")]
    P += [replace(BASE, name=f"dentro {k} ticks", offset_ticks=k) for k in (2, 3, 5)]
    P += [replace(BASE, name=f"dentro {f:.0%} del spread", offset_spread_frac=f) for f in (0.15, 0.3, 0.45)]
    P += [replace(BASE, name="al mejor precio (cola)", offset_ticks=0)]
    P += [replace(BASE, name=f"{-k} ticks detrás", offset_ticks=k) for k in (-1, -2)]
    P += [replace(BASE, name=f"spread ≥ 12 pb + {k}·σ{w}s", vol_widen_k=k, vol_secs=w) for k in (0.5, 1, 2) for w in (60, 300)]
    P += [replace(BASE, name=f"freno 30 min ≥ {r:.0%}", brake30=r) for r in (0.03, 0.05)]
    P += [replace(BASE, name=f"freno 4 h ≥ {r:.0%}", brake4h=r) for r in (0.10, 0.16)]
    P += [replace(BASE, name=f"libro imb {lo}{' inv' if inv else ''}", imb_lo=lo, imb_invert=inv)
          for lo in (0.2, 0.35) for inv in (False, True)]
    P += [replace(BASE, name=f"flujo {s}s {t}{' inv' if inv else ''}", flow_secs=s, flow_thr=t, flow_invert=inv)
          for s in (10, 30, 60) for t in (0.3, 0.6) for inv in (False, True)]
    P += [replace(BASE, name=f"deriva {s // 60}min {b}pb{' inv' if inv else ''}", drift_secs=s, drift_bp=b, drift_invert=inv)
          for s in (300, 1800) for b in (50, 150) for inv in (False, True)]
    P += [replace(BASE, name="tamaño con tope 1/3", sizing="cap"), replace(BASE, name="tamaño fijo 30 $ (v4)", sizing="fixed")]
    return P


_DS = _EXT = None


def _job(args):
    pol, mode, phase = args
    res = mr.run(_DS, replace(pol, fill_mode=mode, scan_phase=phase), START, END, ext=_EXT)
    return (pol.name, mode, phase, [(t["entry_ts"], t["net_ret"], t["fees"] / t["notional"], t["how"], t["inst"],
                                     t["pnl_usd"], t["exit_ts"] - t["entry_ts"]) for t in res.trips])


def evaluate(rows: list, K: int) -> dict:
    zc = max(2.0, _z(0.05 / K))
    out = {}
    by: dict = {}
    for name, mode, phase, trips in rows:
        by.setdefault((name, mode), []).extend(trips)
    names = list(dict.fromkeys(n for n, _ in by))
    for name in names:
        r = {}
        for mode in ("agg_pes", "agg"):
            tr = by.get((name, mode), [])
            a = np.array([(t[0], t[1], t[2]) for t in tr]) if tr else np.zeros((0, 3))
            h1, h2 = a[a[:, 0] < SPLIT], a[a[:, 0] >= SPLIT]
            net = a[:, 1]
            n = len(net)
            sd = net.std(ddof=1) if n > 2 else math.nan
            t = net.mean() / (sd / math.sqrt(n / len(PHASES))) if n > 2 and sd > 0 else math.nan
            scare = float(np.mean(net < -0.02)) if n else math.nan
            r[mode] = {
                "n": n, "n_h1": len(h1) / len(PHASES), "n_h2": len(h2) / len(PHASES),
                "mean": net.mean() if n else math.nan,
                "h1": h1[:, 1].mean() if len(h1) else math.nan, "h2": h2[:, 1].mean() if len(h2) else math.nan,
                "h1_15": (h1[:, 1] - 0.5 * h1[:, 2]).mean() if len(h1) else math.nan,
                "h2_15": (h2[:, 1] - 0.5 * h2[:, 2]).mean() if len(h2) else math.nan,
                "t": t, "scare": scare, "norm": net[net >= -0.02].mean() if n else math.nan,
                "usd_phase": sum(x[5] for x in tr) / len(PHASES),
            }
        p, g = r["agg_pes"], r["agg"]
        r["pass"] = {
            "1_mitades": p["h1"] > 0 and p["h2"] > 0, "2_t": p["t"] >= zc, "3_x1.5": p["h1_15"] > 0 and p["h2_15"] > 0,
            "4_n": p["n_h1"] >= 200 and p["n_h2"] >= 200, "5_fiel": g["mean"] > 0,
        }
        r["PASA"] = all(r["pass"].values())
        out[name] = r
    return {"K": K, "z": zc, "res": out}


def _z(p: float) -> float:
    from statistics import NormalDist
    return NormalDist().inv_cdf(1 - p)


def main(argv=None):
    global _DS, _EXT
    ap = argparse.ArgumentParser()
    ap.add_argument("--ds", required=True)
    ap.add_argument("--ext", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args(argv)
    _DS = pickle.load(open(a.ds, "rb"))
    _DS.insts = {k: v for k, v in _DS.insts.items() if k.endswith("-USDT-SWAP")}
    _EXT = pickle.load(open(a.ext, "rb"))
    P = policies()
    jobs = [(p, m, ph) for p in P for m in ("agg_pes", "agg") for ph in PHASES]
    print(f"{len(P)} políticas, {len(jobs)} simulaciones", file=sys.stderr, flush=True)
    rows = []
    with mp.get_context("fork").Pool(a.procs) as pool:
        for k, r in enumerate(pool.imap_unordered(_job, jobs, chunksize=1)):
            rows.append(r)
            if k % 20 == 0:
                print(f"{k}/{len(jobs)} {r[0]} {r[1]} {r[2]} n={len(r[3])}", file=sys.stderr, flush=True)
    ev = evaluate(rows, len(P))
    pickle.dump({"rows": rows, "eval": ev}, open(a.out, "wb"))
    print(render(ev))


def render(ev) -> str:
    L = [f"K = {ev['K']} políticas · t crítico = {ev['z']:.2f}", "",
         "| política | n/fase H1 | n/fase H2 | media H1 % | media H2 % | t | ×1,5 H1 % | ×1,5 H2 % | sustos % | media sin sustos % | fiel % | $ por fase | pasa |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    items = sorted(ev["res"].items(), key=lambda kv: -(kv[1]["agg_pes"]["mean"] if kv[1]["agg_pes"]["mean"] == kv[1]["agg_pes"]["mean"] else -9))
    for name, r in items:
        p, g = r["agg_pes"], r["agg"]
        fails = ",".join(k.split("_")[0] for k, v in r["pass"].items() if not v)
        L.append(f"| {name} | {p['n_h1']:.0f} | {p['n_h2']:.0f} | {100 * p['h1']:+.3f} | {100 * p['h2']:+.3f} | {p['t']:+.2f} | "
                 f"{100 * p['h1_15']:+.3f} | {100 * p['h2_15']:+.3f} | {100 * p['scare']:.1f} | {100 * p['norm']:+.3f} | "
                 f"{100 * g['mean']:+.3f} | {p['usd_phase']:+.1f} | {'SÍ' if r['PASA'] else 'no (' + fails + ')'} |")
    return "\n".join(L)


if __name__ == "__main__":
    main()
