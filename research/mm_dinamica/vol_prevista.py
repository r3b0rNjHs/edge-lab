"""volatilidad-prevista (regla fijada en research/ideas.json el 26-12, commit 9cba31c).

Cuando el modelo de §111 avisa de un movimiento grande (p ≥ 0,375), esperar el primer ±0,5 % y subirse a él.
  python vol_prevista.py <data> <d0> <d1> <scores_dir> <out.json>
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fase_a as A  # noqa: E402

import os

THR, TRIG, TP, SL, WAIT, HOLD = 0.375, 0.005, 0.015, 0.0075, 600, 600
CONTRA = os.environ.get("VOL_CONTRA") == "1"  # volatilidad-contra: entrar en contra, objetivo 0,75 % y stop 1,5 %
if CONTRA:
    TP, SL = 0.0075, 0.015
FT, FM = 0.0005, 0.0002
_G = {}


def one(f):
    data, days, T0 = _G["a"]
    z = np.load(f)
    p = np.maximum(z["pb"], z["ps"])
    if not np.any(p >= THR):
        return []
    s = A.coin_series(data, f.stem, days, T0)
    bid, ask = A.ffill(s["bid"], 10), A.ffill(s["ask"], 10)
    mid = (bid + ask) / 2
    N = len(mid)
    out, free = [], -1
    for k in np.flatnonzero(p >= THR):
        i0 = int(z["t"][k] - T0)
        if i0 < free or i0 + WAIT + HOLD >= N or not mid[i0] == mid[i0]:
            continue
        w = mid[i0 + 1: i0 + 1 + WAIT] / mid[i0] - 1
        hit = np.flatnonzero(np.abs(w) >= TRIG)
        if not len(hit):
            continue
        i = i0 + 1 + int(hit[0])
        sgn = 1 if w[hit[0]] > 0 else -1
        if CONTRA:
            sgn = -sgn
        e = ask[i] if sgn > 0 else bid[i]
        if not e == e:
            continue
        px = (bid if sgn > 0 else ask)[i + 1: i + 1 + HOLD]
        tp, sl = e * (1 + TP * sgn), e * (1 - SL * sgn)
        hu = np.flatnonzero(px >= tp if sgn > 0 else px <= tp)
        hd = np.flatnonzero(px <= sl if sgn > 0 else px >= sl)
        u = hu[0] if len(hu) else 10**9
        d = hd[0] if len(hd) else 10**9
        if u < d:
            ret, fee, j = TP, FT + FM, i + 1 + u
        else:
            j = i + 1 + (d if d < 10**9 else len(px) - 1)
            v = px[: j - i]
            v = v[np.isfinite(v)]
            if not len(v):
                continue
            ret, fee = sgn * (v[-1] / e - 1), 2 * FT
        out.append((int(T0 + i), f.stem, float(ret), float(fee), "tp" if u < d else ("sl" if d < 10**9 else "tiempo")))
        free = j
    return out


def main(data, d0, d1, scores, out_path):
    d0, d1 = date.fromisoformat(d0), date.fromisoformat(d1)
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
    T0 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp())
    _G["a"] = (Path(data), days, T0)
    files = sorted(Path(scores).glob("*.npz"))
    with Pool(3) as pool:
        trades = [t for r in pool.imap_unordered(one, files) for t in r]
    json.dump(trades, open(out_path, "w"))
    summary(trades)


def summary(trades):
    by_m = {}
    for t in trades:
        by_m.setdefault(datetime.fromtimestamp(t[0], timezone.utc).strftime("%Y-%m"), []).append(t)
    for m, v in sorted(by_m.items()):
        net = np.array([x[2] - x[3] for x in v])
        n15 = np.array([x[2] - 1.5 * x[3] for x in v])
        day = {}
        for x in v:
            day[x[0] // 86400] = day.get(x[0] // 86400, 0.0) + x[2] - x[3]
        dv = np.array(list(day.values()))
        t = dv.mean() / (dv.std(ddof=1) / np.sqrt(len(dv))) if len(dv) > 2 and dv.std() > 0 else float("nan")
        kinds = {k: sum(x[4] == k for x in v) for k in ("tp", "sl", "tiempo")}
        top = max({x[1] for x in v}, key=lambda c: sum(x[1] == c for x in v))
        sin = np.array([x[2] - 1.5 * x[3] for x in v if x[1] != top])
        print(f"{m}: {len(v)} ops · media {net.mean() * 100:+.3f} % · ×1,5 {n15.mean() * 100:+.3f} % · t días {t:+.2f} · "
              f"{kinds} · sin {top}: ×1,5 {sin.mean() * 100 if len(sin) else float('nan'):+.3f} %")


if __name__ == "__main__":
    main(*sys.argv[1:6])
