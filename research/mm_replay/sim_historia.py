"""Idea mm-sim-historia (regla fijada en research/ideas.json el 24-12): octubre y noviembre de 2026 con el historial de
OKX, llenado 'tick', salida v10, 4 políticas × 4 fases, días encadenados (posiciones, pausas y cuenta pasan de un día
al siguiente).

  python sim_historia.py --data hist2/data --ext hist2/candles_ext.pkl --specs specs_raw.json --out hist2/res.pkl
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import pickle
import sys
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_replay as mr  # noqa: E402

PHASES = (0, 15, 30, 45)
BASE = replace(mr.V10, kill_drawdown=1.0, fill_mode="tick")  # salida v10 sin cambios; sin freno general
POLICIES = [
    replace(BASE, name="v10"),
    replace(BASE, name="(a) spread ≥ 12 pb + 2σ60s", vol_widen_k=2.0, vol_secs=60),
    replace(BASE, name="(b) spread ≥ 16 pb + freno 30 min ≥ 10 %", min_inner_bp=16.0, brake30=0.10),
    replace(BASE, name="(c) las dos", min_inner_bp=16.0, vol_base_bp=12.0, vol_widen_k=2.0, vol_secs=60, brake30=0.10),
]
D0, D1 = date(2026, 10, 1), date(2026, 11, 30)


def round_tick(spec: float, inf: float, prices=None) -> float:
    """Tick del día: el inferido del libro (diferencia mínima entre niveles, redondeada a una cifra) si todos los
    precios de las operaciones del día son múltiplos de él; si no, el de hoy. (En octubre muchos ticks eran 10-100
    veces mayores que hoy: AKE 1e-5 frente a 1e-7.)"""
    if not (inf == inf) or inf <= 0:
        return spec
    t = float(f"{inf:.1g}")
    if prices is not None and len(prices):
        q = prices / t
        if np.max(np.abs(q - np.round(q))) > 1e-6:
            return spec
    return t


def load_day(folder: Path, day: date, specs: dict) -> tuple[mr.Dataset, list]:
    notes = []
    d_dir = folder / day.isoformat()
    t0 = None
    insts = {}
    for f in sorted(d_dir.glob("*.npz")) if d_dir.exists() else []:
        inst = f.stem
        z = np.load(f)
        t0 = int(z["t0"])
        L = int(z["keep"])
        sp = specs.get(inst)
        if sp is None:
            notes.append(f"{day} {inst}: sin especificación")
            continue
        tick = round_tick(float(z["spec_tick"]), float(z["tick_inf"]), z["tp"])
        if abs(tick - sp["tick"]) > 1e-15:
            notes.append(f"{day} {inst}: tick del libro {tick:g} (hoy {sp['tick']:g})")
        zeros = np.zeros(L)
        d = mr.InstData(inst, tick, sp["ct"], z["bid"].astype(float), z["ask"].astype(float), z["bsz"].astype(float),
                        z["asz"].astype(float), zeros, zeros, zeros, zeros, zeros, zeros, zeros)
        d.n = np.ones(L)  # solo para la comprobación de modo 'tick' (las operaciones van en tt/tp/…)
        d.off, d.L = 0, L
        d.tt, d.tp, d.tsz = z["tt"], z["tp"], z["tsz"].astype(float)
        d.tbuy = z["tbuy"].astype(float)
        d.tidx = np.searchsorted(d.tt, t0 + np.arange(L + 1) + mr.TICK_OFFSET, side="left")
        insts[inst] = d
    if t0 is None:
        from datetime import datetime, timezone
        t0 = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())
    return mr.Dataset(t0, 86400, insts), notes


def worker(args):
    pol, folder, ext_path, specs = args
    ext = pickle.load(open(ext_path, "rb"))
    sims = {}
    notes = []
    day = D0
    while day <= D1:
        ds, nt = load_day(Path(folder), day, specs)
        notes += nt
        for ph in PHASES:
            p = replace(pol, scan_phase=ph)
            if ph not in sims:
                sims[ph] = mr.Sim(ds, p, ext=ext, vol_from_ext=True)
            else:
                sims[ph].set_dataset(ds)
            sims[ph].run()
        print(f"{pol.name} {day} monedas {len(ds.insts)} operaciones {[len(s.res.trips) for s in sims.values()]}",
              file=sys.stderr, flush=True)
        day += timedelta(days=1)
    out = {ph: [(t["entry_ts"], t["net_ret"], t["fees"] / t["notional"], t["how"], t["inst"], t["pnl_usd"],
                 t["exit_ts"] - t["entry_ts"]) for t in s.res.trips] for ph, s in sims.items()}
    return pol.name, out, sorted(set(notes)), {ph: s.res.equity_end for ph, s in sims.items()}


def evaluate(results) -> dict:
    from datetime import datetime, timezone
    oct_end = datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp()
    ev = {}
    for name, out, _, eq in results:
        allt = [t for ph in PHASES for t in out[ph]]
        a = np.array([(t[0], t[1], t[2]) for t in allt]) if allt else np.zeros((0, 3))
        r = {"per_phase": {}}
        for ph in PHASES:
            b = np.array([(t[0], t[1]) for t in out[ph]]) if out[ph] else np.zeros((0, 2))
            o, n = b[b[:, 0] < oct_end], b[b[:, 0] >= oct_end]
            r["per_phase"][ph] = {"oct_n": len(o), "oct": o[:, 1].mean() if len(o) else math.nan,
                                  "nov_n": len(n), "nov": n[:, 1].mean() if len(n) else math.nan,
                                  "usd": sum(t[5] for t in out[ph]), "eq": eq[ph]}
        for m, sel in (("oct", a[:, 0] < oct_end), ("nov", a[:, 0] >= oct_end)):
            x = a[sel]
            r[m] = {"n_fase": len(x) / len(PHASES), "mean": x[:, 1].mean() if len(x) else math.nan,
                    "mean15": (x[:, 1] - 0.5 * x[:, 2]).mean() if len(x) else math.nan,
                    "scare": float(np.mean(x[:, 1] < -0.02)) if len(x) else math.nan,
                    "norm": x[x[:, 1] >= -0.02, 1].mean() if len(x) else math.nan}
        days = (a[:, 0] // 86400).astype(int) if len(a) else np.zeros(0, int)
        dm = np.array([a[days == d, 1].mean() for d in np.unique(days)])
        r["days_with_trades"] = len(dm)
        r["t_daily"] = dm.mean() / (dm.std(ddof=1) / math.sqrt(len(dm))) if len(dm) > 2 and dm.std(ddof=1) > 0 else math.nan
        ev[name] = r
    v = ev.get("v10")
    for name, r in ev.items():
        r["pass"] = {
            "1_oct_y_nov>0": r["oct"]["mean"] > 0 and r["nov"]["mean"] > 0,
            "2_x1.5>0": r["oct"]["mean15"] > 0 and r["nov"]["mean15"] > 0,
            "3_t>=2.5": r["t_daily"] >= 2.5,
            "4_>=300/mes": r["oct"]["n_fase"] >= 300 and r["nov"]["n_fase"] >= 300,
            "5_mejor_v10": name != "v10" and r["oct"]["mean"] > v["oct"]["mean"] and r["nov"]["mean"] > v["nov"]["mean"],
        }
        r["PASA"] = name != "v10" and all(r["pass"].values())
    return ev


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--ext", required=True)
    ap.add_argument("--specs", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    specs = mr.load_specs(Path(a.specs))
    jobs = [(p, a.data, a.ext, specs) for p in POLICIES]
    with mp.get_context("fork").Pool(4) as pool:
        results = pool.map(worker, jobs)
    ev = evaluate(results)
    pickle.dump({"results": results, "eval": ev}, open(a.out, "wb"))
    for name, r in ev.items():
        print(name, {k: r[k] for k in ("oct", "nov", "t_daily", "days_with_trades")}, r["pass"], "PASA" if r["PASA"] else "")


if __name__ == "__main__":
    main()
