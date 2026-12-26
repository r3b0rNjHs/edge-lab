"""reversion-caidas-vuelta (regla fijada en research/ideas.json el 26-12, commit 3c07c03).

Comprar caídas (vender subidas) de ≥ 3 % frente al extremo de 2 h solo donde el modelo de §123 da mucha probabilidad de volver.
Entrada a mercado (taker), objetivo +3 % con límite (maker, se llena si el bid lo pasa; en corto el ask), stop −17 % y máx. 24 h.
Una operación abierta por moneda a la vez.

  build <data> <ext.pkl> <d0> <d1> <dir_fase_a> <out>
  eval <out> <modelo.txt> <d_mes2_ts> [cuantiles de referencia json]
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
import fase_d as D  # noqa: E402

TP, SL, HOLD = 0.03, 0.17, 86400
FT, FM = 0.0005, 0.0002
_G = {}


def trade(bid, ask, i, s, N):
    e = ask[i] if s > 0 else bid[i]
    if not e == e:
        return None
    end = min(i + HOLD, N - 1)
    px = bid[i + 1: end + 1] if s > 0 else ask[i + 1: end + 1]
    tgt, stp = e * (1 + TP * s), e * (1 - SL * s)
    hu = np.flatnonzero(px >= tgt) if s > 0 else np.flatnonzero(px <= tgt)
    hd = np.flatnonzero(px <= stp) if s > 0 else np.flatnonzero(px >= stp)
    u = hu[0] if len(hu) else 10**9
    d = hd[0] if len(hd) else 10**9
    if u < d:
        return TP, 0, i + 1 + u
    if d < 10**9:
        return s * (px[d] / e - 1), 1, i + 1 + d
    v = px[np.isfinite(px)]
    if not len(v):
        return None
    return s * (v[-1] / e - 1), 2, end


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
    bid, ask = A.ffill(s["bid"], 10), A.ffill(s["ask"], 10)
    mid = A.ffill((bid + ask) / 2, 120)
    idx = (z["t"] - T0).astype(np.int64)
    hi, lo, m = A.past_max(mid, D.LOOK)[idx], A.past_min(mid, D.LOOK)[idx], mid[idx]
    out = {k: [] for k in ("X", "t", "side", "ret", "kind", "exit_t")}
    for side, cond in ((1, m / hi - 1 <= -D.DROP), (-1, m / lo - 1 >= D.DROP)):
        sel, last = [], -10**12
        for k in np.flatnonzero(cond):
            if idx[k] - last >= D.GAP:
                sel.append(k)
                last = idx[k]
        keep, res = [], []
        for k in sel:
            r = trade(bid, ask, idx[k], side, N)
            if r is not None:
                keep.append(k)
                res.append(r)
        if not keep:
            continue
        keep = np.array(keep)
        zz = {key: v[keep] for key, v in z.items()}
        out["X"].append(B.rows(zz, th, T0, side))
        out["t"].append(z["t"][keep])
        out["side"].append(np.full(len(keep), side, np.int8))
        out["ret"].append(np.array([r[0] for r in res]))
        out["kind"].append(np.array([r[1] for r in res], np.int8))
        out["exit_t"].append(np.array([r[2] for r in res], np.int64) + T0)
    if not out["t"]:
        np.savez(o, t=np.zeros(0, np.int64))
        return inst, 0
    np.savez(o, **{k: np.concatenate(v) for k, v in out.items()})
    return inst, int(sum(len(v) for v in out["t"]))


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
    with Pool(int(nproc)) as p:
        for inst, n in p.imap_unordered(one, files):
            if n:
                print(f"{inst} {n}", file=sys.stderr, flush=True)


def take(t, exit_t, ok):
    """Una abierta por moneda: índices tomados, en orden de tiempo."""
    o = np.argsort(t, kind="stable")
    took, free = [], -1
    for j in o:
        if ok[j] and t[j] >= free:
            took.append(j)
            free = exit_t[j]
    return np.array(took, np.int64)


def stats(R, T, m2, mult):
    fee = np.where(R["kind"] == 0, FT + FM, 2 * FT) * mult
    net = R["ret"] - fee
    day = (T // 86400).astype(np.int64)
    ud, inv = np.unique(day, return_inverse=True)
    ds = np.bincount(inv, weights=net)
    t = ds.mean() / (ds.std(ddof=1) / np.sqrt(len(ds))) if len(ds) > 2 and ds.std() > 0 else float("nan")
    a, b = T < m2, T >= m2
    return {"ops": int(len(net)), "media_%": float(net.mean() * 100), "mes1_ops": int(a.sum()),
            "mes1_media_%": float(net[a].mean() * 100) if a.any() else None, "mes2_ops": int(b.sum()),
            "mes2_media_%": float(net[b].mean() * 100) if b.any() else None, "t_dias": float(t),
            "peor_dia_%": float(ds.min() * 100), "media_dia_%": float(ds.mean() * 100),
            "objetivo_%": float((R["kind"] == 0).mean() * 100), "stop_%": float((R["kind"] == 1).mean() * 100),
            "tiempo_%": float((R["kind"] == 2).mean() * 100)}


def evaluate(out, model, m2, qref=None):
    import lightgbm as lgb
    out, m2 = Path(out), int(m2)
    bst = lgb.Booster(model_file=str(model))
    per = []
    for f in sorted(out.glob("*.npz")):
        z = np.load(f)
        if "X" not in z.files:
            continue
        per.append({k: z[k] for k in z.files} | {"p": bst.predict(z["X"])})
    allp = np.concatenate([c["p"] for c in per])
    q = json.loads(qref) if qref else {f"q{k}": float(np.quantile(allp, k / 100)) for k in (50, 70, 90)}
    res = {"cuantiles": q}
    for name, u in [("sin_filtro", -1.0)] + list(q.items()):
        R = {k: [] for k in ("ret", "kind")}
        T = []
        for c in per:
            j = take(c["t"], c["exit_t"], c["p"] >= u)
            if len(j):
                R["ret"].append(c["ret"][j]); R["kind"].append(c["kind"][j]); T.append(c["t"][j])
        R = {k: np.concatenate(v) for k, v in R.items()}
        T = np.concatenate(T)
        res[name] = {"x1": stats(R, T, m2, 1.0), "x1.5": stats(R, T, m2, 1.5)}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(*sys.argv[2:8])
    else:
        evaluate(*sys.argv[2:6])
