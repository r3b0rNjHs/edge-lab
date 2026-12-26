"""mm-salida-deriva, FASE C-A (regla fijada en research/ideas.json el 26-12).

¿Se ve venir la deriva lenta en contra? Mismas muestras y variables que la fase A; etiqueta por lado: el medio a 3.600 s
se ha movido ≥ 1,5 % en contra del lado.

  labels <data> <d0> <d1> <dir_fase_a>    añade la etiqueta de deriva a cada moneda (coins_c/)
  train  <dir_fase_a> <split_ts>         entrena con lo anterior a split_ts − 3.600 s y valida con lo posterior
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

HC = 3600
DERIVA = 0.015
_G = {}


def _one(f):
    data, days, T0, outdir = _G["a"]
    o = outdir / f.name
    if o.exists():
        return
    z = np.load(f)
    if len(z["t"]) == 0:
        np.savez(o, t=np.zeros(0, np.int64))
        return
    s = A.coin_series(data, f.stem, days, T0)
    mid = (A.ffill(s["bid"], 10) + A.ffill(s["ask"], 10)) / 2
    midf = A.ffill(mid, 120)
    idx = z["t"] - T0
    j = idx + HC
    ok = j < len(midf)
    fwd = np.full(len(idx), np.nan)
    fwd[ok] = midf[j[ok]] / midf[idx[ok]] - 1
    np.savez(o, t=z["t"], f3600=fwd.astype(np.float32))


def labels(data, d0, d1, fase_dir, nproc=3):
    data, fase_dir = Path(data), Path(fase_dir)
    d0, d1 = date.fromisoformat(d0), date.fromisoformat(d1)
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
    T0 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp())
    outdir = fase_dir / "coins_c"
    outdir.mkdir(exist_ok=True)
    _G["a"] = (data, days, T0, outdir)
    with Pool(nproc) as p:
        list(p.imap_unordered(_one, sorted((fase_dir / "coins").glob("*.npz"))))


def table(fase_dir: Path):
    T, names = A.table(fase_dir)
    f = []
    for ci, fn in enumerate(sorted((fase_dir / "coins").glob("*.npz"))):
        z = np.load(fn)
        if len(z["t"]) == 0:
            continue
        c = np.load(fase_dir / "coins_c" / fn.name)["f3600"]
        f += [c, -c]  # mismo orden que A.table: compra y luego venta
    T["f3600"] = np.concatenate(f)
    T["y"] = T["f3600"] <= -DERIVA  # ya orientado al lado: en contra
    T["ok"] = np.isfinite(T["f3600"])
    return T, names


def train(fase_dir, split):
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    fase_dir = Path(fase_dir)
    T, names = table(fase_dir)
    split = int(split)
    X = np.column_stack([T[k].astype(np.float32) for k in A.FEATS])
    y = T["y"].astype(int)
    tr = (T["t"] < split - HC) & T["ok"]
    va = (T["t"] >= split) & T["ok"]
    rng = np.random.default_rng(7)
    keep = tr & ((y == 1) | (rng.random(len(y)) < 0.15))
    w = np.where(y[keep] == 1, 1.0, 1 / 0.15)
    print(f"entrenamiento {tr.sum():,} (derivas {y[tr].sum():,}) · validación {va.sum():,} (derivas {y[va].sum():,})")
    m = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=200, subsample=0.8,
                           subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1)
    m.fit(X[keep], y[keep], sample_weight=w)
    p = m.predict_proba(X[va])[:, 1]
    yv = y[va]
    auc = roc_auc_score(yv, p)
    # dirección: misma moneda y segundo, deriva en un solo lado
    vi = np.where(va)[0]
    key = T["coin"][vi].astype(np.int64) * 10**10 + T["t"][vi]
    o = np.lexsort((T["side"][vi], key))
    k = key[o]
    same = k[1:] == k[:-1]
    a, b = o[:-1][same], o[1:][same]  # a = venta (−1), b = compra (+1)
    ya, yb = yv[a], yv[b]
    one = ya != yb
    right = float(np.where(yb[one] == 1, p[b][one] > p[a][one], p[a][one] > p[b][one]).mean())
    sym = [i for i, f in enumerate(A.FEATS) if f in A.SYMMETRIC + ["m_big", "hour"]]
    m2 = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=200, subsample=0.8,
                            subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1)
    m2.fit(X[keep][:, sym], y[keep], sample_weight=w)
    auc_sym = roc_auc_score(yv, m2.predict_proba(X[va][:, sym])[:, 1])
    q = {f"q{int(x * 100)}": float(np.quantile(p, x)) for x in (0.5, 0.9, 0.95, 0.98)}
    res = {"auc_sep": float(auc), "auc_sin_direccion": float(auc_sym), "lado_correcto": right,
           "casos_un_lado": int(one.sum()), "tasa_media": float(yv.mean()), "n_val": int(va.sum()),
           "pasa_fase_ca": bool(auc >= 0.60 and right >= 0.55), "cuantiles": q}
    imp = sorted(zip(A.FEATS, m.booster_.feature_importance("gain")), key=lambda x: -x[1])
    tot = sum(x[1] for x in imp)
    res["importancia"] = [(f, round(float(g) / tot * 100, 1)) for f, g in imp[:15]]
    m.booster_.save_model(str(fase_dir / "modelo_deriva.txt"))
    json.dump(res, open(fase_dir / "fase_c.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if sys.argv[1] == "labels":
        labels(*sys.argv[2:6])
    else:
        train(sys.argv[2], sys.argv[3])
