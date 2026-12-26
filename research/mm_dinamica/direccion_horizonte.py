"""¿Hay dirección en horizontes cortos? (pregunta del usuario, 26-12: «puede que haya que mirarlo a cada segundo»).

Mismas muestras y variables que la fase A (§111). Para cada horizonte h, entre los momentos en que el medio se mueve
≥ umbral(h) en h segundos, ¿se acierta el signo? Modelo entrenado con agosto, medido en septiembre (lado = compra).
  python direccion_horizonte.py <data> <d0> <d1> <dir_fase_a> <split_ts>
"""
import sys
from datetime import date, datetime, timedelta, timezone
from multiprocessing import Pool
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fase_a as A  # noqa: E402

HS = (10, 30, 60, 300, 600)
THR = {10: 0.001, 30: 0.0015, 60: 0.002, 300: 0.005, 600: 0.008}
_G = {}


def one(f):
    data, days, T0 = _G["a"]
    z = np.load(f)
    if len(z["t"]) == 0:
        return f.stem, None
    s = A.coin_series(data, f.stem, days, T0)
    mid = A.ffill((A.ffill(s["bid"], 10) + A.ffill(s["ask"], 10)) / 2, 120)
    idx = z["t"] - T0
    out = {}
    for h in HS:
        j = idx + h
        ok = j < len(mid)
        r = np.full(len(idx), np.nan)
        r[ok] = mid[j[ok]] / mid[idx[ok]] - 1
        out[h] = r.astype(np.float32)
    return f.stem, out


def main(data, d0, d1, fase_dir, split):
    import lightgbm as lgb
    data, fase_dir, split = Path(data), Path(fase_dir), int(split)
    d0, d1 = date.fromisoformat(d0), date.fromisoformat(d1)
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
    T0 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp())
    _G["a"] = (data, days, T0)
    files = sorted((fase_dir / "coins").glob("*.npz"))
    with Pool(3) as p:
        fw = dict(p.imap(one, files))
    T, _ = A.table(fase_dir)
    buy = T["side"] == 1
    feats = [k for k in A.FEATS if k != "side"]
    X = np.column_stack([T[k][buy].astype(np.float32) for k in feats])
    t = T["t"][buy]
    R = {h: np.concatenate([fw[f.stem][h] for f in files if fw.get(f.stem) is not None]) for h in HS}
    print(f"{'horizonte':>9} {'casos sep':>9} {'acierto modelo':>15} {'flow10':>7} {'imb1':>6} {'ret60 (seguir)':>15}")
    for h in HS:
        r = R[h]
        big = np.isfinite(r) & (np.abs(r) >= THR[h])
        tr = big & (t < split - h)
        va = big & (t >= split)
        y = (r > 0).astype(int)
        m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=31, min_child_samples=200,
                               subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)
        m.fit(X[tr], y[tr])
        acc = ((m.predict_proba(X[va])[:, 1] > 0.5) == y[va]).mean()
        col = {k: feats.index(k) for k in ("flow10", "imb1", "ret60")}
        simple = {k: (np.sign(X[va][:, c]) == np.where(y[va] == 1, 1, -1))[X[va][:, c] != 0].mean() for k, c in col.items()}
        print(f"{h:>7} s {va.sum():>9,} {acc * 100:>14.1f}% {simple['flow10'] * 100:>6.1f}% {simple['imb1'] * 100:>5.1f}% "
              f"{simple['ret60'] * 100:>14.1f}%")


if __name__ == "__main__":
    main(*sys.argv[1:6])
