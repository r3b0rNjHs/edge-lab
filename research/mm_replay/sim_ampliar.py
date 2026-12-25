"""Idea mm-v13-ampliar (regla fijada en research/ideas.json el 24-12 antes de bajar datos de agosto y septiembre):
agosto y septiembre de 2026 con el historial de OKX, llenado 'tick', salida v10, 5 políticas × 4 fases, días
encadenados, universo = todos los perpetuos USDT de OKX con datos ese día salvo BTC y ETH (el escáner, con el volumen
de 24 h de las velas de 1 min, va dentro del simulador).

  python sim_ampliar.py --data hist3/data --ext hist3/candles_ext.pkl --ct hist3/ct_day.json --specs specs_raw.json \
      --out hist3/res.pkl
"""
from __future__ import annotations

import argparse
import math
import multiprocessing as mp
import pickle
import os
import sys
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_replay as mr  # noqa: E402

PHASES = (0, 15, 30, 45)
BASE = replace(mr.V10, kill_drawdown=1.0, fill_mode="tick")  # salida v10 sin cambios; sin freno general
A0 = replace(BASE, name="A0", min_inner_bp=12.0, vol_widen_k=2.0, vol_secs=60, min_volume_usd=5e6)  # = v13
POLICIES = [
    A0,
    replace(A0, name="A1", min_volume_usd=2e6),
    replace(A0, name="A2", min_volume_usd=1e6),
    replace(A0, name="A3", min_inner_bp=8.0, vol_base_bp=8.0),
    replace(A0, name="A4", min_inner_bp=8.0, vol_base_bp=8.0, min_volume_usd=1e6),
]
D0 = date.fromisoformat(os.environ.get("MM_D0", "2026-08-01"))  # fuera de muestra (25-12): MM_D0/MM_D1/MM_M2
D1 = date.fromisoformat(os.environ.get("MM_D1", "2026-09-30"))
M2 = int(os.environ.get("MM_M2", 1788220800))  # inicio del 2.º mes (2026-09-01 00:00 UTC por defecto)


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


def trade_tick(prices) -> float:
    """Tick sacado de las operaciones: menor diferencia entre precios distintos, a una cifra (si todos son múltiplos)."""
    u = np.unique(prices)
    if len(u) < 3:
        return math.nan
    t = float(f"{np.min(np.diff(u)):.1g}")
    q = u / t
    return t if np.max(np.abs(q - np.round(q))) <= 1e-6 else math.nan


def load_day(folder: Path, day: date, specs: dict, ctd: dict) -> tuple[mr.Dataset, list]:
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
        ct = ctd.get(inst, {}).get(day.isoformat())
        if ct is None:
            ct = sp["ct"] if sp else None
        if ct is None:
            notes.append(f"{day} {inst}: sin tamaño de contrato")
            continue
        if sp and abs(ct - sp["ct"]) > 1e-9 * sp["ct"]:
            notes.append(f"{day} {inst}: contrato {ct:g} según las velas (hoy {sp['ct']:g})")
        if sp:
            tick = round_tick(sp["tick"], float(z["tick_inf"]), z["tp"])
            if abs(tick - sp["tick"]) > 1e-15:
                notes.append(f"{day} {inst}: tick del libro {tick:g} (hoy {sp['tick']:g})")
        else:
            tick = round_tick(math.nan, float(z["tick_inf"]), z["tp"])
            if not tick == tick:
                tick = trade_tick(z["tp"])
            if not tick == tick:
                notes.append(f"{day} {inst}: retirada y sin tick deducible")
                continue
            notes.append(f"{day} {inst}: retirada hoy; tick {tick:g} del libro/operaciones")
        zeros = np.zeros(L)
        d = mr.InstData(inst, tick, ct, z["bid"].astype(float), z["ask"].astype(float), z["bsz"].astype(float),
                        z["asz"].astype(float), zeros, zeros, zeros, zeros, zeros, zeros, zeros)
        d.n = np.ones(L)  # solo para la comprobación de modo 'tick' (las operaciones van en tt/tp/…)
        d.off, d.L = 0, L
        d.tt, d.tp, d.tsz = z["tt"], z["tp"], z["tsz"]  # float32 / bool: el simulador los pasa a float al leerlos
        d.tbuy = z["tbuy"]
        d.tidx = np.searchsorted(d.tt, t0 + np.arange(L + 1) + mr.TICK_OFFSET, side="left")
        insts[inst] = d
    if t0 is None:
        from datetime import datetime, timezone
        t0 = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())
    return mr.Dataset(t0, 86400, insts), notes


def worker(args):
    pol, folder, ext_path, specs, ctd = args
    ext = pickle.load(open(ext_path, "rb"))
    ext = {k: (v[0], None, None, v[3]) for k, v in ext.items()}  # solo el volumen (el freno por rango no se usa)
    sims = {}
    notes = []
    day = D0
    while day <= D1:
        ds, nt = load_day(Path(folder), day, specs, ctd)
        notes += nt
        for ph in PHASES:
            p = replace(pol, scan_phase=ph)
            sh = sims.get(PHASES[0]) if ph != PHASES[0] else None  # mismas series precalculadas
            if ph not in sims:
                sims[ph] = mr.Sim(ds, p, ext=ext, vol_from_ext=True, share=sh)
            else:
                sims[ph].set_dataset(ds, share=sh)
            sims[ph].run()
        print(f"{pol.name} {day} monedas {len(ds.insts)} operaciones {[len(s.res.trips) for s in sims.values()]}",
              file=sys.stderr, flush=True)
        day += timedelta(days=1)
        for s in sims.values():  # suelta el día antes de cargar el siguiente (memoria)
            s.ds = None
            for k in ("_mid", "_sig", "_rng", "_flow"):
                s.__dict__.pop(k, None)
        del ds
    out = {ph: [(t["entry_ts"], t["net_ret"], t["fees"] / t["notional"], t["how"], t["inst"], t["pnl_usd"],
                 t["exit_ts"] - t["entry_ts"]) for t in s.res.trips] for ph, s in sims.items()}
    return pol.name, out, sorted(set(notes)), {ph: s.res.equity_end for ph, s in sims.items()}


def _metrics(trips, nph=len(PHASES)) -> dict:
    """trips: (entry_ts, net, fee_frac, how, inst, usd, dur, fase)."""
    a = np.array([(t[0], t[1], t[2], t[5]) for t in trips]) if trips else np.zeros((0, 4))
    r = {}
    for m, sel in (("ago", a[:, 0] < M2), ("sep", a[:, 0] >= M2)):
        x = a[sel]
        r[m] = {"n_fase": len(x) / nph, "mean": x[:, 1].mean() if len(x) else math.nan,
                "mean15": (x[:, 1] - 0.5 * x[:, 2]).mean() if len(x) else math.nan,
                "scare": float(np.mean(x[:, 1] < -0.02)) if len(x) else math.nan,
                "norm": x[x[:, 1] >= -0.02, 1].mean() if len(x) else math.nan,
                "usd_fase": x[:, 3].sum() / nph}
    days = (a[:, 0] // 86400).astype(int) if len(a) else np.zeros(0, int)
    dm = np.array([a[days == d, 1].mean() for d in np.unique(days)])
    r["days_with_trades"] = len(dm)
    r["t_daily"] = (dm.mean() / (dm.std(ddof=1) / math.sqrt(len(dm)))
                    if len(dm) > 2 and dm.std(ddof=1) > 0 else math.nan)
    r["n_total_fase"] = len(a) / nph
    return r


def _crit(r, a0, is_a0) -> dict:
    c = {
        "1_ago_y_sep>0": r["ago"]["mean"] > 0 and r["sep"]["mean"] > 0,
        "2_x1.5>0": r["ago"]["mean15"] > 0 and r["sep"]["mean15"] > 0,
        "3_t>=2.6": r["t_daily"] >= 2.6,
        "4_>=300_2meses": r["n_total_fase"] >= 300,
    }
    if not is_a0:
        c["5_$>A0_ago_y_sep"] = (r["ago"]["usd_fase"] > a0["ago"]["usd_fase"]
                                 and r["sep"]["usd_fase"] > a0["sep"]["usd_fase"])
    return c


def evaluate(results) -> dict:
    ev = {}
    for name, out, _, eq in results:
        allt = [t + (ph,) for ph in PHASES for t in out[ph]]
        r = _metrics(allt)
        r["per_phase"] = {ph: {**{m: v for m, v in _metrics(out[ph], 1).items() if m in ("ago", "sep")},
                               "eq": eq[ph]} for ph in PHASES}
        cnt = {}
        for t in allt:
            cnt.setdefault(t[4], []).append(t)
        top = sorted(cnt, key=lambda k: -len(cnt[k]))
        r["top_inst"] = top[0] if top else None
        r["sin_top"] = _metrics([t for t in allt if t[4] != r["top_inst"]])
        r["per_inst"] = [(k, len(cnt[k]) / len(PHASES), float(np.mean([t[1] for t in cnt[k]])),
                          sum(t[5] for t in cnt[k]) / len(PHASES), float(np.mean([t[1] < -0.02 for t in cnt[k]])))
                         for k in top]
        ev[name] = r
    a0 = ev["A0"]
    for name, r in ev.items():
        r["pass"] = _crit(r, a0, name == "A0")
        r["PASA"] = all(r["pass"].values())
        r["pass_sin_top"] = _crit(r["sin_top"], a0["sin_top"], name == "A0")
    return ev


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--ext", required=True)
    ap.add_argument("--specs", required=True)
    ap.add_argument("--procs", type=int, default=3)
    ap.add_argument("--only", default=None, help="solo esta política (A0…A4)")
    ap.add_argument("--combine", action="store_true", help="junta los OUT.A*.pkl ya hechos y evalúa")
    ap.add_argument("--ct", required=True, help="tamaño de contrato por moneda y día sacado de las velas")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    specs = mr.load_specs(Path(a.specs))
    import json
    ctd = json.loads(Path(a.ct).read_text())
    if a.only:  # una política en su propio proceso → OUT.NOMBRE.pkl (si un proceso muere, no cuelga a los demás)
        p = next(p for p in POLICIES if p.name == a.only)
        pickle.dump(worker((p, a.data, a.ext, specs, ctd)), open(f"{a.out}.{p.name}.pkl", "wb"))
        return
    if a.combine:
        results = [pickle.load(open(f"{a.out}.{p.name}.pkl", "rb")) for p in POLICIES]
    else:
        jobs = [(p, a.data, a.ext, specs, ctd) for p in POLICIES]
        with mp.get_context("fork").Pool(a.procs, maxtasksperchild=1) as pool:
            results = pool.map(worker, jobs)
    ev = evaluate(results)
    pickle.dump({"results": results, "eval": ev}, open(a.out, "wb"))
    for name, r in ev.items():
        print(name, {k: r[k] for k in ("ago", "sep", "t_daily", "days_with_trades", "n_total_fase")}, r["pass"],
              "PASA" if r["PASA"] else "")


if __name__ == "__main__":
    main()
