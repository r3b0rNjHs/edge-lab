"""mm-v14-dinamica, FASE D-A (regla fijada en research/ideas.json el 26-12, commit 525b07c).

Tras una caída de ≥ 3 % frente al máximo de las 2 h anteriores (lado compra; espejo para venta), ¿vuelve un 3 % antes de
irse otro 17 % (donde saltaría el stop al 20 % de la v14) en las 24 h siguientes? ¿Se ve cuáles vuelven?

  build <data> <ext.pkl> <d0> <d1> <dir_fase_a> <out>
  train <out> <split_ts>
"""
from __future__ import annotations

import json
import pickle
import sys
from datetime import date, datetime, timedelta, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fase_a as A  # noqa: E402
import fase_b as B  # noqa: E402

DROP = 0.03
LOOK = 7200
HORIZON = 86400
UP = 0.03
DOWN = 0.17
GAP = 600
_G = {}


def first_pass(mid, i, up_px, dn_px, long):
    w = mid[i + 1: i + 1 + HORIZON]
    hit_up = np.flatnonzero(w >= up_px) if long else np.flatnonzero(w <= up_px)
    hit_dn = np.flatnonzero(w <= dn_px) if long else np.flatnonzero(w >= dn_px)
    u = hit_up[0] if len(hit_up) else None
    d = hit_dn[0] if len(hit_dn) else None
    if u is None:
        return 0
    return 1 if d is None or u < d else 0


def one(f):
    data, ext, days, T0, th, outdir = _G["a"]
    inst = f.stem
    o = outdir / f"{inst}.npz"
    if o.exists():
        return inst, 0
    N = len(days) * 86400
    acc = {k: np.zeros(N, np.int32) for k in ("n", "big", "drop", "jump")}
    acc["sum300"] = np.zeros(N)
    z = A.build_coin(data, inst, days, T0, ext, acc, all_points=True)
    if z is None or not len(z["t"]):
        np.savez(o, t=np.zeros(0, np.int64))
        return inst, 0
    s = A.coin_series(data, inst, days, T0)
    mid = A.ffill((A.ffill(s["bid"], 10) + A.ffill(s["ask"], 10)) / 2, 120)
    idx = (z["t"] - T0).astype(np.int64)
    hi = A.past_max(mid, LOOK)[idx]
    lo = A.past_min(mid, LOOK)[idx]
    m = mid[idx]
    rows, ys, ts, sides = [], [], [], []
    for side, cond in ((1, m / hi - 1 <= -DROP), (-1, m / lo - 1 >= DROP)):
        sel = []
        last = -10**12
        for k in np.flatnonzero(cond & (idx + HORIZON < N)):
            if idx[k] - last >= GAP:
                sel.append(k)
                last = idx[k]
        if not sel:
            continue
        sel = np.array(sel)
        y = np.array([first_pass(mid, idx[k], m[k] * (1 + UP * side), m[k] * (1 - DOWN * side), side == 1)
                      for k in sel], np.int8)
        zz = {key: v[sel] for key, v in z.items()}
        rows.append(B.rows(zz, th, T0, side))
        ys.append(y)
        ts.append(z["t"][sel])
        sides.append(np.full(len(sel), side, np.int8))
    if not rows:
        np.savez(o, t=np.zeros(0, np.int64))
        return inst, 0
    np.savez(o, X=np.concatenate(rows), y=np.concatenate(ys), t=np.concatenate(ts), side=np.concatenate(sides))
    return inst, int(sum(len(y) for y in ys))


def build(data, ext_path, d0, d1, fase_dir, out, nproc=3):
    data, fase_dir, out = Path(data), Path(fase_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    d0, d1 = date.fromisoformat(d0), date.fromisoformat(d1)
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
    T0 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp())
    th = np.load(fase_dir / "thermo.npz")
    th = {k: th[k] for k in th.files}
    ext = pickle.load(open(ext_path, "rb"))
    _G["a"] = (data, ext, days, T0, th, out)
    files = [f for f in sorted((fase_dir / "coins").glob("*.npz")) if len(np.load(f)["t"])]
    with Pool(nproc) as p:
        for inst, n in p.imap_unordered(one, files):
            if n:
                print(f"{inst} {n} caídas", file=sys.stderr, flush=True)


def train(out, split):
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    out, split = Path(out), int(split)
    X, y, t, side, coin = [], [], [], [], []
    for ci, f in enumerate(sorted(out.glob("*.npz"))):
        z = np.load(f)
        if "X" not in z.files:
            continue
        X.append(z["X"]); y.append(z["y"]); t.append(z["t"]); side.append(z["side"]); coin.append(np.full(len(z["y"]), ci))
    X, y, t, side, coin = map(np.concatenate, (X, y, t, side, coin))
    tr = t < split - HORIZON
    va = t >= split
    print(f"caídas: entrenamiento {tr.sum():,} (vuelven {y[tr].mean() * 100:.1f} %) · validación {va.sum():,} "
          f"(vuelven {y[va].mean() * 100:.1f} %)")
    m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=100, subsample=0.8,
                           subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1)
    m.fit(X[tr], y[tr])
    p = m.predict_proba(X[va])[:, 1]
    yv = y[va]
    auc = roc_auc_score(yv, p)
    q20 = np.quantile(p, 0.2)
    low = yv[p <= q20].mean()
    res = {"n_val": int(va.sum()), "monedas_val": int(len(np.unique(coin[va]))), "tasa_vuelta": float(yv.mean()),
           "auc_sep": float(auc), "vuelta_20_peor": float(low), "diferencia_puntos": float((yv.mean() - low) * 100),
           "cuantiles": {f"q{k}": float(np.quantile(p, k / 100)) for k in (10, 20, 30)},
           "por_lado": {str(s): {"n": int((side[va] == s).sum()), "vuelve": float(yv[side[va] == s].mean())} for s in (1, -1)}}
    res["pasa_fase_da"] = bool(auc >= 0.60 and res["diferencia_puntos"] >= 15)
    imp = sorted(zip(A.FEATS, m.booster_.feature_importance("gain")), key=lambda x: -x[1])
    tot = sum(g for _, g in imp)
    res["importancia"] = [(f, round(float(g) / tot * 100, 1)) for f, g in imp[:12]]
    m.booster_.save_model(str(out / "modelo_vuelta.txt"))
    json.dump(res, open(out / "fase_d.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(*sys.argv[2:8])
    else:
        train(sys.argv[2], sys.argv[3])
