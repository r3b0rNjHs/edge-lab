"""Preparación de mm-v13-ampliar: velas de 1 min (candles3/) → rasgos del escáner (volumen de 24 h por minuto, sin
mirar al futuro), tamaño de contrato por día (vol_ccy / vol de las velas) y lista de trabajos (moneda-día con volumen
de 24 h ≥ 1 M$ en algún minuto del día, más el día siguiente de cada uno, para cerrar posiciones).

  python prep_ampliar.py candles3 hist3/universe.json specs_raw.json hist3
"""
from __future__ import annotations

import csv
import io
import json
import multiprocessing as mp
import pickle
import os
import sys
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candles as cd  # noqa: E402

D0 = date.fromisoformat(os.environ.get("MM_D0", "2026-08-01"))  # fuera de muestra (25-12): MM_D0/MM_D1/MM_M2
D1 = date.fromisoformat(os.environ.get("MM_D1", "2026-09-30"))
VOL_MIN = 1e6
FOLDER = None


def one(inst):
    rows = []
    for f in sorted(FOLDER.glob(f"{inst}-candlesticks-*.zip")):
        with zipfile.ZipFile(f) as z:
            for m in z.namelist():
                rd = csv.reader(io.TextIOWrapper(z.open(m), encoding="utf-8"))
                next(rd, None)
                for r in rd:
                    rows.append((int(r[8]) // 1000, float(r[2]), float(r[3]), float(r[7]), float(r[5]), float(r[6])))
    if not rows:
        return inst, None, {}, {}
    a = np.array(sorted(set(rows)), dtype=float)
    feats = cd.features(a[:, :4])
    m0, _, _, vol24 = feats
    day_idx = (a[:, 0] // 86400).astype(int)
    ct, vmax = {}, {}
    for d in np.unique(day_idx):
        x = a[day_idx == d]
        ok = x[:, 4] > 0
        ds = (date(1970, 1, 1) + timedelta(days=int(d))).isoformat()
        if ok.any():
            ct[ds] = float(f"{np.median(x[ok, 5] / x[ok, 4]):.6g}")
        lo, hi = int(d) * 1440 - m0, (int(d) + 1) * 1440 - m0
        seg = vol24[max(lo, 0):max(min(hi, len(vol24)), 0)]
        vmax[ds] = float(seg.max()) if len(seg) else 0.0
    return inst, feats, ct, vmax


def main(folder, uni, specs_path, out):
    global FOLDER
    FOLDER = Path(folder)
    out = Path(out)
    insts = json.load(open(uni))
    specs = {d["instId"]: d for d in json.load(open(specs_path))["data"]}
    with mp.Pool(4) as pool:
        res = pool.map(one, insts, chunksize=4)
    ext = {i: f for i, f, _, _ in res if f is not None}
    pickle.dump(ext, open(out / "candles_ext.pkl", "wb"))
    ctd = {i: c for i, _, c, _ in res if c}
    json.dump(ctd, open(out / "ct_day.json", "w"))
    vmax = {i: v for i, _, _, v in res if v}
    json.dump(vmax, open(out / "vmax_day.json", "w"))
    jobs = set()
    active = {}
    d = D0
    while d <= D1:
        ds = d.isoformat()
        act = [i for i in vmax if ds in vmax[i]]
        active[ds] = len(act)
        for i in act:
            if vmax[i][ds] >= VOL_MIN:
                jobs.add((i, ds))
                nd = (d + timedelta(days=1))
                if nd <= D1 and nd.isoformat() in vmax[i]:
                    jobs.add((i, nd.isoformat()))
        d += timedelta(days=1)
    with open(out / "jobs.txt", "w") as f:
        for i, ds in sorted(jobs, key=lambda x: (x[1], x[0])):
            t = float(specs[i]["tickSz"]) if i in specs else 0.0
            f.write(f"{i} {ds} {t:g}\n")
    json.dump(active, open(out / "active_per_day.json", "w"))
    print("monedas con velas:", len(ext), "trabajos:", len(jobs), "monedas en trabajos:", len({i for i, _ in jobs}),
          "retiradas en trabajos:", len({i for i, _ in jobs if i not in specs}),
          "activas por día (mín/máx):", min(active.values()), max(active.values()))


if __name__ == "__main__":
    main(*sys.argv[1:5])
