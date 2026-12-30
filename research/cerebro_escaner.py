"""cerebro-escaner (30-12-2026, regla fijada en research/ideas.json antes de mirar; docs/cerebro_replanteo.md, A).

Entrada: resultados del simulador en modo «todas» (fase_b.py sim con MM_TODAS=1): todas las monedas cotizadas a la vez con
lote fijo, y (moneda, hora) → veces cotizada.

  python research/cerebro_escaner.py persistencia jj.pkl sep.pkl on.pkl dic.pkl
  python research/cerebro_escaner.py variables <todas.pkl> <data> <out.pkl>
  python research/cerebro_escaner.py probar jj.pkl sep.pkl on.pkl dic.pkl   (las variables de cada tramo, en orden)

Paso 1: ¿la moneda que dio dinero una hora lo vuelve a dar la siguiente? Correlación de Spearman entre el resultado de una
moneda-hora y el de la hora anterior de la misma moneda (cotizada las dos horas). Sigue si es ≥ 0,10 y del mismo signo en los
cuatro tramos.
"""

from __future__ import annotations

import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


def coin_hours(path: str) -> tuple[dict, dict]:
    _, trips, quoted, _ = pickle.load(open(path, "rb"))
    ph = sorted(trips)[0]
    y = defaultdict(float)
    for t in trips[ph]:  # (entry_ts, net, fee, how, inst, pnl, hold, p0, side, notional)
        y[(t[4], int(t[0] // 3600))] += float(t[5])
    q = quoted[ph]
    return {k: y.get(k, 0.0) for k in q}, q


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    from scipy.stats import spearmanr  # con empates (muchas horas dan 0)

    return float(spearmanr(a, b).statistic)


def persistencia(paths: list[str]) -> None:
    for p in paths:
        y, q = coin_hours(p)
        prev, cur = [], []
        for (inst, h), v in y.items():
            if (inst, h - 1) in y:
                prev.append(y[(inst, h - 1)])
                cur.append(v)
        prev, cur = np.array(prev), np.array(cur)
        vals = np.array(list(y.values()))
        tot = vals.sum()
        top = np.sort(vals)[::-1][: max(1, len(vals) // 10)].sum()
        # lo que daría elegir con la hora anterior: las moneda-horas cuya hora anterior fue positiva, frente a las demás
        pos = cur[prev > 0]
        rest = cur[prev <= 0]
        print(f"{Path(p).stem}: {len(y)} moneda-horas cotizadas, {len({k[0] for k in y})} monedas, total {tot:+.2f} $ "
              f"(el 10 % mejor {top:+.2f} $) · pares seguidos {len(cur)} · Spearman {spearman(prev, cur):+.3f} · "
              f"tras una hora positiva {pos.mean() if len(pos) else 0:+.4f} $/h (n {len(pos)}) · tras una no positiva "
              f"{rest.mean() if len(rest) else 0:+.4f} $/h (n {len(rest)})")


def variables(res_pkl: str, data: str, out: str) -> None:
    """Variables de features.py al EMPEZAR cada moneda-hora cotizada (solo segundos anteriores), más la hora anterior."""
    from datetime import datetime, timedelta, timezone

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from cerebro_v16 import _day_rows, _micro
    from edge_lab.brain import features as F

    y, q = coin_hours(res_pkl)
    by = defaultdict(list)
    for (inst, h) in y:
        by[(datetime.fromtimestamp(h * 3600, timezone.utc).date(), inst)].append(h)
    rows, miss = [], 0
    for (day, inst), hs in sorted(by.items()):
        parts = [_day_rows(p) for d in (day - timedelta(days=1), day)
                 if (p := Path(data) / d.isoformat() / f"{inst}.npz").exists()]
        if not parts:
            miss += len(hs)
            continue
        bbo = np.concatenate([a for a, _ in parts])
        tr = np.concatenate([b for _, b in parts])
        for h in hs:
            t1 = h * 3600
            m = _micro(bbo, tr, t1)
            f = F.snapshot(t1, inst, 1, F.bars_from_micro(m, t1), None, m, None) if len(m.b_ts) else None
            if f is None:
                miss += 1
                continue
            f["prev_y"] = y.get((inst, h - 1), np.nan)
            f["prev2_y"] = y.get((inst, h - 2), np.nan)
            f["prev_q"] = q.get((inst, h - 1), 0)
            rows.append({"inst": inst, "h": h, "y": y[(inst, h)], "f": f})
    pickle.dump(rows, open(out, "wb"))
    print(f"{res_pkl}: {len(rows)} moneda-horas con variables, {miss} sin libro")


EXTRA = ["prev_y", "prev2_y", "prev_q"]


def _days_stats(rows, mask):
    from datetime import datetime, timezone

    d = defaultdict(float)
    for r, k in zip(rows, mask):
        d[datetime.fromtimestamp(r["h"] * 3600, timezone.utc).date()] += r["y"] if k else 0.0
    v = np.array([d[k] for k in sorted(d)])
    eq = np.r_[0, np.cumsum(v)]
    return float(v.sum()), float(v.min()), float((np.maximum.accumulate(eq) - eq).max())


def probar(paths: list[str]) -> None:
    import lightgbm as lgb

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from edge_lab.brain import features as F
    from edge_lab.brain.model import BOOST_PARAMS

    sets = [pickle.load(open(p, "rb")) for p in paths]
    allr = [r for s_ in sets for r in s_]
    cols = []
    for c in list(F.ALL) + EXTRA:
        v = np.array([np.nan if r["f"].get(c) is None else float(r["f"][c]) for r in allr])
        if np.isfinite(v).mean() >= 0.5 and len(np.unique(v[np.isfinite(v)])) > 1:
            cols.append(c)
    X = [np.array([[np.nan if r["f"].get(c) is None else float(r["f"][c]) for c in cols] for r in s_]) for s_ in sets]
    Y = [np.array([r["y"] for r in s_]) for s_ in sets]
    par = dict(BOOST_PARAMS, objective="regression")
    print(f"{len(cols)} variables; moneda-horas por tramo {[len(s_) for s_ in sets]}")
    for k in range(1, len(sets)):
        b = lgb.train(par, lgb.Dataset(np.vstack(X[:k]), label=np.concatenate(Y[:k])), 200)
        pred = b.predict(X[k])
        sp = np.array([r["f"].get("spread_bp") or 0.0 for r in sets[k]])
        res = {"todas": np.ones(len(pred), bool), "filtro 12 pb": sp >= 12, "cerebro": pred > 0}
        line = []
        for name, m in res.items():
            tot, worst, dd = _days_stats(sets[k], m)
            bad = int(((Y[k] < -0.5) & m).sum())
            line.append(f"{name}: {int(m.sum())} h, {tot:+.2f} $, peor día {worst:+.2f}, caída {dd:.2f}, desastrosas {bad}")
        print(f"tramo {Path(paths[k]).stem}: " + " · ".join(line))
    imp = sorted(zip(b.feature_importance("gain"), cols), reverse=True)[:12]
    print("variables que más pesan (último modelo):", [c for _, c in imp])


if __name__ == "__main__":
    if sys.argv[1] == "persistencia":
        persistencia(sys.argv[2:])
    elif sys.argv[1] == "variables":
        variables(*sys.argv[2:5])
    else:
        probar(sys.argv[2:])
