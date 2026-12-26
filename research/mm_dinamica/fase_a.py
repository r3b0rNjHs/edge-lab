"""mm-salida-dinamica, FASE A (regla fijada en research/ideas.json el 26-12, commit 4ecad41).

¿Se puede medir, antes de entrar, la probabilidad de que la moneda se desplome en los 10 minutos siguientes?

  build  <data> <ext.pkl> <d0> <d1> <out>   muestras y variables (varios procesos)
  train  <out_agosto_septiembre> <split_ts>  entrena con lo anterior a split_ts y valida con lo posterior

Muestras: cada STEP segundos, en las monedas candidatas (spread interior ≥ 12 pb y volumen de 24 h ≥ 5 M$, igual que
el escáner del simulador). Una fila por lado (compra y venta). Todas las variables usan solo datos hasta el segundo t.

Etiqueta (golpe): compra → el bid de los 600 s siguientes cae ≥ 2 % bajo el medio de t; venta → el ask sube ≥ 2 %.
"""
from __future__ import annotations

import json
import math
import pickle
import sys
from datetime import date, datetime, timedelta, timezone
from multiprocessing import Process
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d
from scipy.signal import lfilter

STEP = 20
H = 600
GOLPE = 0.02
WINS = (10, 60, 300, 3600, 14400, 86400)
SIGW = (10, 60, 300, 3600)
FLOWW = (10, 60, 300)
HALF_LIFE = 3 * 86400  # memoria que olvida: media vida de 3 días
MIN_INNER = 12.0
MIN_VOL = 5e6


def ffill(x: np.ndarray, limit: int) -> np.ndarray:
    n = len(x)
    idx = np.where(np.isfinite(x), np.arange(n), -1)
    np.maximum.accumulate(idx, out=idx)
    out = np.full(n, np.nan)
    ok = (idx >= 0) & (np.arange(n) - idx <= limit)
    out[ok] = x[idx[ok]]
    return out


def lag(x: np.ndarray, w: int) -> np.ndarray:
    out = np.full(len(x), np.nan)
    out[w:] = x[:-w]
    return out


def past_max(x: np.ndarray, w: int) -> np.ndarray:
    """máximo de x en (t−w, t]; NaN → −inf."""
    y = np.where(np.isfinite(x), x, -np.inf)
    return maximum_filter1d(y, size=w, origin=(w - 1) // 2, mode="nearest")


def past_min(x: np.ndarray, w: int) -> np.ndarray:
    y = np.where(np.isfinite(x), x, np.inf)
    return minimum_filter1d(y, size=w, origin=(w - 1) // 2, mode="nearest")


def fut_min(x: np.ndarray, w: int) -> np.ndarray:
    """mínimo de x en [t+1, t+w]."""
    y = np.where(np.isfinite(x), x, np.inf)
    m = minimum_filter1d(y[::-1], size=w, origin=(w - 1) // 2, mode="nearest")[::-1]
    out = np.full(len(x), np.inf)
    out[:-1] = m[1:]
    return out


def fut_max(x: np.ndarray, w: int) -> np.ndarray:
    y = np.where(np.isfinite(x), x, -np.inf)
    m = maximum_filter1d(y[::-1], size=w, origin=(w - 1) // 2, mode="nearest")[::-1]
    out = np.full(len(x), -np.inf)
    out[:-1] = m[1:]
    return out


def roll_sum(x: np.ndarray, w: int) -> np.ndarray:
    c = np.concatenate([[0.0], np.cumsum(np.nan_to_num(x))])
    out = c[1:] - c[np.maximum(np.arange(1, len(x) + 1) - w, 0)]
    return out


def ewma_grid(y: np.ndarray, m: np.ndarray, step: int, delay: int) -> np.ndarray:
    """media con olvido de y (solo donde m) en una rejilla regular; se conoce `delay` s después."""
    a = math.exp(-step * math.log(2) / HALF_LIFE)
    num = lfilter([1.0], [1.0, -a], np.where(m, y, 0.0))
    den = lfilter([1.0], [1.0, -a], m.astype(float))
    k = delay // step
    out = np.full(len(y), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = num / den
    out[k:] = r[:-k]
    out[: k] = np.nan
    return out


def coin_series(data: Path, inst: str, days: list[date], T0: int):
    N = len(days) * 86400
    bid = np.full(N, np.nan)
    ask = np.full(N, np.nan)
    bsz = np.full(N, np.nan)
    asz = np.full(N, np.nan)
    buy = np.zeros(N)
    sell = np.zeros(N)
    ntr = np.zeros(N)
    tick = np.nan
    seen = False
    for k, d in enumerate(days):
        f = data / d.isoformat() / f"{inst}.npz"
        if not f.exists():
            continue
        z = np.load(f)
        L = int(z["keep"])
        o = int(z["t0"]) - T0
        sl = slice(o, o + L)
        bid[sl] = z["bid"][:L]
        ask[sl] = z["ask"][:L]
        bsz[sl] = z["bsz"][:L]
        asz[sl] = z["asz"][:L]
        tt = z["tt"]
        if len(tt):
            s = np.floor(tt - T0).astype(np.int64)
            ok = (s >= 0) & (s < N)
            sz = z["tsz"].astype(float)
            b = z["tbuy"]
            buy += np.bincount(s[ok & b], weights=sz[ok & b], minlength=N)[:N]
            sell += np.bincount(s[ok & ~b], weights=sz[ok & ~b], minlength=N)[:N]
            ntr += np.bincount(s[ok], minlength=N)[:N]
        t = float(z["tick"]) if float(z["tick"]) > 0 else float(z["tick_inf"])
        if t > 0:
            tick = t
        seen = True
    if not seen:
        return None
    bad = ~(bid > 0) | ~(ask > bid)
    bid[bad] = np.nan
    ask[bad] = np.nan
    return dict(bid=bid, ask=ask, bsz=bsz, asz=asz, buy=buy, sell=sell, ntr=ntr, tick=tick)


def build_coin(data: Path, inst: str, days, T0, ext, acc, all_points: bool = False):
    s = coin_series(data, inst, days, T0)
    if s is None:
        return None
    N = len(s["bid"])
    bid = ffill(s["bid"], 10)
    ask = ffill(s["ask"], 10)
    mid = (bid + ask) / 2
    midf = ffill(mid, 120)
    lr = np.diff(np.log(midf), prepend=np.nan)
    lr[~np.isfinite(lr)] = 0.0
    F = {}
    for w in WINS:
        F[f"ret{w}"] = midf / lag(midf, w) - 1
        F[f"rng{w}"] = past_max(midf, w) / past_min(midf, w) - 1
    for w in SIGW:
        s1 = roll_sum(lr, w)
        s2 = roll_sum(lr * lr, w)
        F[f"sig{w}"] = np.sqrt(np.maximum(s2 / w - (s1 / w) ** 2, 0)) * 1e4
    for w in FLOWW:
        B = roll_sum(s["buy"], w)
        S = roll_sum(s["sell"], w)
        F[f"flow{w}"] = np.where(B + S > 0, (B - S) / np.maximum(B + S, 1e-12), 0.0)
    n60 = roll_sum(s["ntr"], 60)
    n24 = roll_sum(s["ntr"], 86400)
    F["tradeint"] = np.log((n60 + 1) / (n24 / 1440 + 1))
    tot = s["bsz"] + s["asz"]
    F["imb1"] = np.where(tot > 0, s["bsz"] / np.where(tot > 0, tot, 1) - 0.5, 0.0)
    F["spread"] = (ask - bid) / mid * 1e4
    inner = (ask - bid - 2 * s["tick"]) / mid * 1e4
    # volumen de 24 h como el escáner (velas de 1 min)
    e = ext.get(inst)
    vol = np.zeros(N)
    if e is not None:
        m = (T0 + np.arange(N)) // 60 - e[0]
        okm = (m >= 0) & (m < len(e[3]))
        vol[okm] = np.asarray(e[3])[m[okm]]
    F["lvol24"] = np.log10(np.maximum(vol, 1.0))
    # termómetro: acumuladores comunes (solo pasado)
    r300 = F["ret300"]
    valid = np.isfinite(r300)
    acc["n"] += valid
    acc["big"] += valid & (np.abs(r300) >= 0.01)
    drop = midf / past_max(midf, 600) - 1
    jump = midf / past_min(midf, 600) - 1
    acc["drop"] += np.isfinite(drop) & (drop <= -GOLPE)
    acc["jump"] += np.isfinite(jump) & (jump >= GOLPE)
    acc["sum300"] += np.where(valid, r300, 0.0)
    # etiquetas
    lo = fut_min(bid, H)
    hi = fut_max(ask, H)
    yb = lo / mid - 1 <= -GOLPE
    ys = hi / mid - 1 >= GOLPE
    f300 = lag(midf[::-1], 300)[::-1] / midf - 1  # rendimiento a 300 s hacia delante (para la salida)
    # rejilla de muestras
    g = np.arange(0, N, STEP)
    cand = (inner[g] >= MIN_INNER) & (vol[g] >= MIN_VOL) & np.isfinite(mid[g]) & (g + H < N)
    if all_points:  # fase B: puntuar todos los momentos (también dentro de una posición), sin etiqueta
        cand = np.isfinite(mid[g])
    # carácter de la moneda (con olvido, solo etiquetas ya cerradas): tasa de golpes y tasa de rebote
    known = np.isfinite(mid[g]) & (g + H < N)
    ch = {}
    ch["ch_golpe_b"] = ewma_grid(yb[g].astype(float), known, STEP, H)
    ch["ch_golpe_s"] = ewma_grid(ys[g].astype(float), known, STEP, H)
    dip = known & (F["ret300"][g] <= -0.01)
    spk = known & (F["ret300"][g] >= 0.01)
    rec = (lag(midf[::-1], H)[::-1][g] / midf[g] - 1)
    ch["ch_rebote_b"] = ewma_grid((rec > 0).astype(float), dip & np.isfinite(rec), STEP, H)
    ch["ch_rebote_s"] = ewma_grid((rec < 0).astype(float), spk & np.isfinite(rec), STEP, H)
    gi = g[cand]
    out = {"t": (T0 + gi).astype(np.int64), "yb": yb[gi], "ys": ys[gi],
           "fb300": f300[gi].astype(np.float32)}
    for k, v in F.items():
        out[k] = v[gi].astype(np.float32)
    for k, v in ch.items():
        out[k] = v[cand].astype(np.float32)
    return out


def worker(data, ext_path, d0, d1, out, insts, wid):
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
    T0 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp())
    N = len(days) * 86400
    ext = pickle.load(open(ext_path, "rb"))
    acc = {k: np.zeros(N, np.int32) for k in ("n", "big", "drop", "jump")}
    acc["sum300"] = np.zeros(N)
    for inst in insts:
        o = out / "coins" / f"{inst}.npz"
        if o.exists():
            continue
        r = build_coin(data, inst, days, T0, ext, acc)
        if r is None or len(r["t"]) == 0:
            np.savez(o, t=np.zeros(0, np.int64))
            continue
        np.savez(o, **r)
        print(f"[{wid}] {inst} {len(r['t'])} muestras · golpes compra {int(r['yb'].sum())} venta {int(r['ys'].sum())}",
              file=sys.stderr, flush=True)
    np.savez(out / f"acc_{wid}.npz", **acc)


def build(data, ext_path, d0, d1, out, nproc=3):
    data, out = Path(data), Path(out)
    d0, d1 = date.fromisoformat(d0), date.fromisoformat(d1)
    (out / "coins").mkdir(parents=True, exist_ok=True)
    insts = sorted({f.stem for d in data.iterdir() if d.is_dir() for f in d.glob("*.npz")})
    if (out / "acc_0.npz").exists():
        print("ya construido", file=sys.stderr)
        return
    ps = [Process(target=worker, args=(data, ext_path, d0, d1, out, insts[i::nproc], i)) for i in range(nproc)]
    for p in ps:
        p.start()
    for p in ps:
        p.join()
    acc = None
    for i in range(nproc):
        z = np.load(out / f"acc_{i}.npz")
        acc = {k: z[k].astype(float) for k in z.files} if acc is None else {k: acc[k] + z[k] for k in acc}
    T0 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp())
    n = np.maximum(acc["n"], 1)
    thermo = {"T0": T0, "m_big": acc["big"] / n, "m_drop": roll_sum(acc["drop"], 3600) / 3600 / n,
              "m_jump": roll_sum(acc["jump"], 3600) / 3600 / n, "m_ret300": acc["sum300"] / n}
    np.savez(out / "thermo.npz", **thermo)
    json.dump({"d0": str(d0), "d1": str(d1), "insts": len(insts)}, open(out / "meta.json", "w"))


# --- tabla de filas por lado -----------------------------------------------------------------------------------
DIRECTIONAL = [f"ret{w}" for w in WINS] + [f"flow{w}" for w in FLOWW] + ["imb1"]
SYMMETRIC = [f"rng{w}" for w in WINS] + [f"sig{w}" for w in SIGW] + ["tradeint", "spread", "lvol24"]
MARKET = ["m_big", "m_drop", "m_jump", "m_ret300"]


def table(out: Path):
    th = np.load(out / "thermo.npz")
    T0 = int(th["T0"])
    cols = {k: [] for k in DIRECTIONAL + SYMMETRIC + MARKET + ["ch_golpe", "ch_rebote", "hour", "side", "y", "t",
                                                                "coin", "f300"]}
    names = {}
    for ci, f in enumerate(sorted((out / "coins").glob("*.npz"))):
        z = np.load(f)
        if len(z["t"]) == 0:
            continue
        names[ci] = f.stem
        idx = z["t"] - T0
        for side, sg in ((1, 1.0), (-1, -1.0)):
            for k in DIRECTIONAL:
                cols[k].append(z[k] * sg)
            for k in SYMMETRIC:
                cols[k].append(z[k])
            cols["m_ret300"].append(th["m_ret300"][idx].astype(np.float32) * sg)
            cols["m_big"].append(th["m_big"][idx].astype(np.float32))
            cols["m_drop"].append((th["m_drop"] if side == 1 else th["m_jump"])[idx].astype(np.float32))
            cols["m_jump"].append((th["m_jump"] if side == 1 else th["m_drop"])[idx].astype(np.float32))
            cols["ch_golpe"].append(z["ch_golpe_b"] if side == 1 else z["ch_golpe_s"])
            cols["ch_rebote"].append(z["ch_rebote_b"] if side == 1 else z["ch_rebote_s"])
            cols["hour"].append(((z["t"] % 86400) // 3600).astype(np.float32))
            cols["side"].append(np.full(len(idx), side, np.int8))
            cols["y"].append(z["yb"] if side == 1 else z["ys"])
            cols["t"].append(z["t"])
            cols["coin"].append(np.full(len(idx), ci, np.int32))
            cols["f300"].append(z["fb300"] * sg)
    return {k: np.concatenate(v) for k, v in cols.items()}, names


FEATS = DIRECTIONAL + SYMMETRIC + MARKET + ["ch_golpe", "ch_rebote", "hour", "side"]


def train(out, split):
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    out = Path(out)
    T, names = table(out)
    split = int(split)
    X = np.column_stack([T[k].astype(np.float32) for k in FEATS])
    y = T["y"].astype(int)
    tr = T["t"] < split - H  # hueco de 600 s: ninguna etiqueta de entrenamiento mira dentro de la validación
    va = T["t"] >= split
    rng = np.random.default_rng(7)
    keep = tr & ((y == 1) | (rng.random(len(y)) < 0.15))
    w = np.where(y[keep] == 1, 1.0, 1 / 0.15)
    print(f"filas {len(y):,} · entrenamiento {tr.sum():,} (golpes {y[tr].sum():,}) · validación {va.sum():,} "
          f"(golpes {y[va].sum():,})", flush=True)
    m = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=200,
                           subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1)
    m.fit(X[keep], y[keep], sample_weight=w)
    p = m.predict_proba(X[va])[:, 1]
    yv = y[va]
    auc = roc_auc_score(yv, p)
    q = np.quantile(p, 0.9)
    lift = yv[p >= q].mean() / max(yv.mean(), 1e-12)
    res = {"auc_sep": float(auc), "lift_top10": float(lift), "tasa_media": float(yv.mean()),
           "tasa_top10": float(yv[p >= q].mean()), "n_val": int(va.sum()), "golpes_val": int(yv.sum()),
           "pasa_fase_a": bool(auc >= 0.65 and lift >= 3)}
    # por moneda: AUC en las monedas con ≥ 20 golpes en validación
    per = []
    for c in np.unique(T["coin"][va]):
        mk = T["coin"][va] == c
        if yv[mk].sum() >= 20 and (1 - yv[mk]).sum() >= 20:
            per.append((names[c], int(yv[mk].sum()), float(roc_auc_score(yv[mk], p[mk]))))
    res["por_moneda"] = sorted(per, key=lambda x: -x[1])[:25]
    # sin el carácter de la moneda ni el termómetro (¿aportan?)
    for drop in (["ch_golpe", "ch_rebote"], MARKET, [f for f in FEATS if f.endswith(("10",)) and f[-3:] != "300"]):
        cols = [i for i, f in enumerate(FEATS) if f not in drop]
        m2 = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=200,
                                subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0, verbose=-1)
        m2.fit(X[keep][:, cols], y[keep], sample_weight=w)
        res[f"auc_sin_{drop[0]}"] = float(roc_auc_score(yv, m2.predict_proba(X[va][:, cols])[:, 1]))
    imp = sorted(zip(FEATS, m.booster_.feature_importance("gain")), key=lambda x: -x[1])
    res["importancia"] = [(f, round(float(g) / sum(x[1] for x in imp) * 100, 1)) for f, g in imp]
    # importancia agrupada por escala de tiempo
    sc = {}
    for f, g in res["importancia"]:
        k = next((str(w) for w in sorted(WINS, key=lambda w: -len(str(w))) if f.endswith(str(w))), "otras")
        sc[k] = sc.get(k, 0) + g
    res["por_escala"] = sc
    m.booster_.save_model(str(out / "modelo.txt"))
    json.dump(res, open(out / "fase_a.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "importancia"}, ensure_ascii=False, indent=1))
    print("importancia:", res["importancia"][:15])


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "build":
        build(*sys.argv[2:7], nproc=int(sys.argv[7]) if len(sys.argv) > 7 else 3)
    elif cmd == "train":
        train(sys.argv[2], sys.argv[3])
