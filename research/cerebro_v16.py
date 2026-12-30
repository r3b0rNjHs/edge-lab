"""cerebro-v16-aparcadas, paso 1 (30-12-2026, regla fijada en research/ideas.json antes de mirar).

¿Se puede saber al entrar qué entradas de la v16 acabarán aparcadas? Las entradas salen del simulador (pkl de
fase_b.py sim, fase 0); las variables, con el MISMO código del cerebro (edge_lab/brain/features.py) a partir del libro
y las operaciones por segundo del tramo (hist*/data/<día>/<moneda>.npz), con solo los segundos anteriores a la entrada.
En el historial no hay BTC, liquidaciones ni libro de 5 niveles: esas variables quedan vacías (igual al entrenar y al probar).

  python research/cerebro_v16.py variables <res.pkl> <data> <out.pkl>
  python research/cerebro_v16.py probar jj.pkl sep.pkl on.pkl dic.pkl   (las variables de cada tramo, en orden)

MAL = la entrada no cierra con «maker» (acaba en empate, timeout, stop o cambio de contrato).
"""

from __future__ import annotations

import pickle
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.brain import features as F  # noqa: E402
from edge_lab.brain.model import BOOST_PARAMS, auc  # noqa: E402

KEEP = (F.BAR_LOOKBACK + 2) * 60


def _day_rows(path: Path):
    """(bbo: ts, bid, ask, bsz, asz) y (trades: ts, buy, sell, n, vwap, hi, lo) por segundo, como la grabadora."""
    z = np.load(path)
    t0 = int(z["t0"])
    bid, ask = z["bid"], z["ask"]
    ok = (bid > 0) & (ask > bid)
    ts = t0 + np.nonzero(ok)[0]
    bbo = np.column_stack([ts, bid[ok], ask[ok], z["bsz"][ok], z["asz"][ok]]).astype(float)
    tt, tp, tsz, tb = z["tt"], z["tp"], z["tsz"].astype(float), z["tbuy"]
    if not len(tt):
        return bbo, np.zeros((0, 7))
    sec = np.floor(tt).astype(np.int64)
    u, inv = np.unique(sec, return_inverse=True)
    buy = np.bincount(inv, weights=np.where(tb, tsz, 0.0))
    sell = np.bincount(inv, weights=np.where(tb, 0.0, tsz))
    n = np.bincount(inv)
    val = np.bincount(inv, weights=tp * tsz)
    vol = np.maximum(buy + sell, 1e-12)
    hi = np.full(len(u), -np.inf)
    lo = np.full(len(u), np.inf)
    np.maximum.at(hi, inv, tp)
    np.minimum.at(lo, inv, tp)
    tr = np.column_stack([u, buy, sell, n, val / vol, hi, lo]).astype(float)
    return bbo, tr


def _micro(bbo, tr, t1):
    b = bbo[(bbo[:, 0] >= t1 - KEEP) & (bbo[:, 0] < t1)]
    t = tr[(tr[:, 0] >= t1 - KEEP) & (tr[:, 0] < t1)]
    e = np.zeros(0)
    return F.Micro(b[:, 0], b[:, 1], b[:, 2], b[:, 3], b[:, 4],
                   t[:, 0], t[:, 1], t[:, 2], t[:, 3], t[:, 5], t[:, 6], t[:, 4], e, e, e)


def variables(res_pkl: str, data: str, out: str) -> None:
    _, trips, _, _ = pickle.load(open(res_pkl, "rb"))
    ph = sorted(trips)[0]
    by = defaultdict(list)
    for t in trips[ph]:  # (entry_ts, net, fee, how, inst, pnl, hold, p0, side, notional)
        day = datetime.fromtimestamp(t[0], timezone.utc).date()
        by[(day, t[4])].append(t)
    rows, miss = [], 0
    data = Path(data)
    for (day, inst), ts_ in sorted(by.items()):
        parts = []
        for d in (day - timedelta(days=1), day):
            p = data / d.isoformat() / f"{inst}.npz"
            if p.exists():
                parts.append(_day_rows(p))
        if not parts:
            miss += len(ts_)
            continue
        bbo = np.concatenate([a for a, _ in parts])
        tr = np.concatenate([b for _, b in parts])
        for t in ts_:
            t1 = int(t[0])
            side = 1 if t[8] == "long" else -1
            m = _micro(bbo, tr, t1)
            f = F.snapshot(t1, inst, side, F.bars_from_micro(m, t1), None, m, None) if len(m.b_ts) else None
            if f is None:
                miss += 1
                continue
            rows.append({"ts": t[0], "inst": inst, "side": side, "how": t[3], "net": float(t[1]), "pnl": float(t[5]),
                         "hold": float(t[6]), "mal": int(t[3] != "maker"), "f": f})
    pickle.dump(rows, open(out, "wb"))
    print(f"{res_pkl}: {len(rows)} entradas con variables, {miss} sin libro; MAL {sum(r['mal'] for r in rows)}")


def _stats(pnl_by_day: dict) -> tuple:
    days = sorted(pnl_by_day)
    v = np.array([pnl_by_day[d] for d in days])
    if not len(v):
        return 0.0, 0.0, 0.0
    eq = np.cumsum(v)
    dd = float((np.maximum.accumulate(np.r_[0, eq]) - np.r_[0, eq]).max())
    return float(v.sum()), float(v.min()), dd


def probar(paths: list[str]) -> None:
    import lightgbm as lgb

    sets = [pickle.load(open(p, "rb")) for p in paths]
    # las variables oficiales del cerebro (F.ALL, como brain_train.usable): con dato en ≥ 50 % y no constantes
    allr = [r for s in sets for r in s]
    cols = []
    for c in F.ALL:
        v = np.array([np.nan if r["f"].get(c) is None else float(r["f"][c]) for r in allr])
        if np.isfinite(v).mean() >= 0.5 and len(np.unique(v[np.isfinite(v)])) > 1:
            cols.append(c)
    X = [np.array([[np.nan if r["f"].get(c) is None else float(r["f"][c]) for c in cols] for r in s]) for s in sets]
    y = [np.array([r["mal"] for r in s]) for s in sets]
    pnl = [np.array([r["pnl"] for r in s]) for s in sets]
    print(f"{len(cols)} variables; entradas por tramo {[len(s) for s in sets]}; MAL {[int(v.sum()) for v in y]}")
    for k in range(1, len(sets)):
        Xtr, ytr, ptr = np.vstack(X[:k]), np.concatenate(y[:k]), np.concatenate(pnl[:k])
        # el umbral sale solo del entrenamiento: con predicción dentro de la muestra por validación cruzada en 3 partes
        oof = np.zeros(len(ytr))
        idx = np.arange(len(ytr)) % 3
        for j in range(3):
            b = lgb.train(BOOST_PARAMS, lgb.Dataset(Xtr[idx != j], label=ytr[idx != j]), 200)
            oof[idx == j] = b.predict(Xtr[idx == j])
        best, thr = 0.0, 1.01
        for q in np.quantile(oof, np.linspace(0.5, 0.99, 50)):
            gain = -ptr[oof > q].sum()  # lo que se ahorra (o se pierde) saltándose las de encima
            if gain > best:
                best, thr = gain, float(q)
        b = lgb.train(BOOST_PARAMS, lgb.Dataset(Xtr, label=ytr), 200)
        s = b.predict(X[k])
        a = auc(s, y[k])
        keep = s <= thr
        days_all, days_keep = defaultdict(float), defaultdict(float)
        for r, kp in zip(sets[k], keep):
            d = datetime.fromtimestamp(r["ts"], timezone.utc).date()
            days_all[d] += r["pnl"]
            days_keep[d] += r["pnl"] if kp else 0.0
        A, B = _stats(days_all), _stats(days_keep)
        print(f"tramo {Path(paths[k]).stem}: AUC {a:.3f} · umbral {thr:.3f} · se salta {int((~keep).sum())} de {len(keep)} "
              f"({int(y[k][~keep].sum())} MAL) · total {A[0]:+.2f} → {B[0]:+.2f} $ · peor día {A[1]:+.2f} → {B[1]:+.2f} · "
              f"caída máx {A[2]:.2f} → {B[2]:.2f}")
    imp = sorted(zip(b.feature_importance("gain"), cols), reverse=True)[:12]
    print("variables que más pesan (último modelo):", [c for _, c in imp])


if __name__ == "__main__":
    if sys.argv[1] == "variables":
        variables(*sys.argv[2:5])
    else:
        probar(sys.argv[2:])
