"""mm-desplomes-mercado (regla fijada el 27-12, f082197): todos los desplomes rápidos del mercado, no solo nuestros 113 golpes.

  python desplomes.py build <carpeta de datos (AAAA-MM-DD/INST.npz)> <salida.npz> [procesos]
  python desplomes.py eval <entreno1.npz,entreno2.npz> <prueba1.npz> [<prueba2.npz> ...]

Desplome en t: el precio medio baja ≥ 5 % en los 60 s siguientes (y_down); subida ≥ 5 % (y_up), aparte. Variables en t, solo del pasado.
Muestra: todos los segundos positivos y 1 de cada 300 negativos (peso 300). Episodio = racha de positivos de la misma moneda separados
≥ 30 min. Aviso a tiempo = segundo marcado del episodio con el precio todavía a menos del 1 % del máximo (o mínimo) de 60 s.
"""
from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d

H, MOVE, NEG_EVERY, HIST = 60, 0.05, 300, 300
FEATS = ["r1", "r5", "r10", "r30", "r60", "r300", "dd60", "du60", "spread", "imb", "flow10", "flow60", "cnt10", "cnt60",
         "vol60", "vol300", "hour"]


def _roll_sum(x, w):
    c = np.concatenate([[0.0], np.cumsum(x)])
    out = np.full(len(x), np.nan)
    out[w - 1:] = c[w:] - c[:-w]
    return out


def _past_max(x, w):  # máximo de [t−w+1, t]
    return maximum_filter1d(x, w, origin=(w - 1) // 2)


def _past_min(x, w):
    return minimum_filter1d(x, w, origin=(w - 1) // 2)


def one(path: str):
    r = features_full(path, labels=True)
    if r is None:
        return None
    t0, n, F, y_down, y_up = r
    valid = np.zeros(n, bool)
    valid[HIST:n - H] = True
    pos = valid & (y_down | y_up)
    neg = valid & ~pos & (np.arange(n) % NEG_EVERY == 0)
    sel = np.flatnonzero(pos | neg)
    if not len(sel):
        return None
    X = F[sel]
    w = np.where(pos[sel], 1.0, float(NEG_EVERY)).astype(np.float32)
    return (X, y_down[sel], y_up[sel], w, (t0 + sel).astype(np.int64), Path(path).stem)


def features_full(path: str, labels: bool = False):
    """(t0, n, F[n, len(FEATS)] float32[, y_down, y_up]) para todos los segundos del archivo; None si no sirve."""
    z = np.load(path)
    n = int(z["keep"]) if int(z["keep"]) > 0 else len(z["bid"])
    bid, ask = z["bid"][:n].astype(np.float64), z["ask"][:n].astype(np.float64)
    if n < HIST + H + 10:
        return None
    ok = (bid > 0) & (ask > 0) & np.isfinite(bid) & np.isfinite(ask)
    if ok.mean() < 0.5:
        return None
    mid = np.where(ok, (bid + ask) / 2, np.nan)
    idx = np.where(ok, np.arange(n), 0)
    np.maximum.accumulate(idx, out=idx)
    mid = mid[idx]
    if not np.isfinite(mid[0]):
        return None
    r = mid[1:] / mid[:-1]
    if (r < 0.5).any() or (r > 2.0).any():  # cambio de contrato: fuera
        return None
    bsz, asz = z["bsz"][:n][idx].astype(np.float64), z["asz"][:n][idx].astype(np.float64)
    lm = np.log(mid)
    # futuro (solo para la etiqueta): mínimo y máximo de (t, t+60]
    fmin = np.full(n, np.nan)
    fmax = np.full(n, np.nan)
    fmin[:-H] = minimum_filter1d(mid, H, origin=-(H // 2))[1:n - H + 1]
    fmax[:-H] = maximum_filter1d(mid, H, origin=-(H // 2))[1:n - H + 1]
    y_down = fmin / mid - 1 <= -MOVE
    y_up = fmax / mid - 1 >= MOVE
    # operaciones por segundo
    t0 = int(z["t0"])
    tt, tp, ts, tb = z["tt"], z["tp"], z["tsz"].astype(np.float64), z["tbuy"]
    if len(tt) and tt.max() > 1e11:
        tt = tt / 1000.0
    sec = (np.floor(tt).astype(np.int64) - t0)
    m = (sec >= 0) & (sec < n)
    usd = tp[m] * ts[m]
    sgn = np.where(tb[m], 1.0, -1.0)
    flow = np.bincount(sec[m], weights=usd * sgn, minlength=n)[:n]
    vol_usd = np.bincount(sec[m], weights=usd, minlength=n)[:n]
    cnt = np.bincount(sec[m], minlength=n)[:n].astype(np.float64)
    vol_h = _roll_sum(vol_usd, 3600) / 3600
    cnt_h = _roll_sum(cnt, 3600) / 3600
    vol_h = np.where(np.isfinite(vol_h), vol_h, np.cumsum(vol_usd) / (np.arange(n) + 1))
    cnt_h = np.where(np.isfinite(cnt_h), cnt_h, np.cumsum(cnt) / (np.arange(n) + 1))
    r1s = np.concatenate([[0.0], np.diff(lm)])
    F = {}
    for w in (1, 5, 10, 30, 60, 300):
        a = np.full(n, np.nan)
        a[w:] = (lm[w:] - lm[:-w]) * 1e4
        F[f"r{w}"] = a
    F["dd60"] = (mid / _past_max(mid, H) - 1) * 1e4
    F["du60"] = (mid / _past_min(mid, H) - 1) * 1e4
    F["spread"] = np.where(ok[idx], (ask[idx] - bid[idx]) / mid * 1e4, np.nan)
    F["imb"] = bsz / np.maximum(bsz + asz, 1e-12)
    F["flow10"] = _roll_sum(flow, 10) / np.maximum(vol_h * 10, 1e-9)
    F["flow60"] = _roll_sum(flow, 60) / np.maximum(vol_h * 60, 1e-9)
    F["cnt10"] = _roll_sum(cnt, 10) / np.maximum(cnt_h * 10, 1e-9)
    F["cnt60"] = _roll_sum(cnt, 60) / np.maximum(cnt_h * 60, 1e-9)
    F["vol60"] = np.sqrt(np.maximum(_roll_sum(r1s ** 2, 60) / 60, 0)) * 1e4
    F["vol300"] = np.sqrt(np.maximum(_roll_sum(r1s ** 2, 300) / 300, 0)) * 1e4
    F["hour"] = ((t0 + np.arange(n)) % 86400) / 3600.0
    M = np.stack([F[k] for k in FEATS], 1).astype(np.float32)
    return (t0, n, M, y_down, y_up) if labels else (t0, n, M)


def build(data, out, procs=3):
    files = sorted(str(p) for p in Path(data).glob("*/*.npz"))
    Xs, yd, yu, ws, ts, coins = [], [], [], [], [], []
    with ProcessPoolExecutor(int(procs)) as ex:
        for k, res in enumerate(ex.map(one, files, chunksize=16)):
            if res is None:
                continue
            X, a, b, w, t, c = res
            Xs.append(X); yd.append(a); yu.append(b); ws.append(w); ts.append(t); coins += [c] * len(t)
            if k % 2000 == 0:
                print(f"{k}/{len(files)}", file=sys.stderr, flush=True)
    names = np.array(sorted(set(coins)))
    cid = np.searchsorted(names, np.array(coins))
    np.savez_compressed(out, X=np.concatenate(Xs), y_down=np.concatenate(yd), y_up=np.concatenate(yu), w=np.concatenate(ws),
                        t=np.concatenate(ts), coin=cid.astype(np.int32), names=names, feats=np.array(FEATS))
    print("filas", sum(len(t) for t in ts), "positivos abajo", int(sum(a.sum() for a in yd)), "arriba", int(sum(b.sum() for b in yu)))


def train(out_prefix, files, share=0.005):
    """Entrena los modelos de desplome (abajo y arriba) y guarda el umbral que marca `share` de los segundos del propio entreno."""
    import json
    import lightgbm as lgb
    tr = [np.load(f) for f in files.split(",")]
    X = np.concatenate([z["X"] for z in tr]); w = np.concatenate([z["w"] for z in tr])
    th = {}
    for side, ykey in (("down", "y_down"), ("up", "y_up")):
        y = np.concatenate([z[ykey] for z in tr])
        m = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.05, num_leaves=63, min_child_samples=200, subsample=0.8,
                               subsample_freq=1, colsample_bytree=0.8, verbose=-1).fit(X, y)
        m.booster_.save_model(f"{out_prefix}_{side}.txt")
        p = m.predict_proba(X)[:, 1]
        o = np.argsort(-p)
        th[side] = float(p[o][np.searchsorted(np.cumsum(w[o]) / w.sum(), float(share))])
    json.dump(th, open(f"{out_prefix}_thr.json", "w"))
    print(out_prefix, th)


def episodes(coin, t, y):
    """Número de episodio por fila positiva (−1 en las negativas): racha de la misma moneda con huecos < 30 min."""
    ep = np.full(len(t), -1)
    o = np.lexsort((t, coin))
    last_c, last_t, k = -1, -10 ** 12, -1
    for i in o:
        if not y[i]:
            continue
        if coin[i] != last_c or t[i] - last_t > 1800:
            k += 1
        ep[i], last_c, last_t = k, coin[i], t[i]
    return ep, k + 1


def evaluate(train, *tests):
    import lightgbm as lgb
    tr = [np.load(f) for f in train.split(",")]
    feats = list(tr[0]["feats"])
    for side, ykey, early in (("abajo", "y_down", "dd60"), ("arriba", "y_up", "du60")):
        X = np.concatenate([z["X"] for z in tr]); y = np.concatenate([z[ykey] for z in tr]); w = np.concatenate([z["w"] for z in tr])
        m = lgb.LGBMClassifier(n_estimators=400, learning_rate=0.05, num_leaves=63, min_child_samples=200, subsample=0.8,
                               subsample_freq=1, colsample_bytree=0.8, verbose=-1)
        m.fit(X, y)  # sin pesos: con peso 300 en los negativos el modelo sale casi plano (AUC 0,64 en el propio entreno); los pesos solo para medir
        imp = sorted(zip(m.booster_.feature_importance("gain"), feats), reverse=True)[:6]
        print(f"=== desplomes hacia {side} · entreno {len(y)} filas, {int(y.sum())} segundos positivos · variables más útiles:",
              ", ".join(f for _, f in imp))
        j = feats.index(early)
        for f in tests:
            z = np.load(f)
            Xt, yt, wt = z["X"], z[ykey], z["w"]
            p = m.predict_proba(Xt)[:, 1]
            base = (yt * wt).sum() / wt.sum()
            ep, n_ep = episodes(z["coin"], z["t"], yt)
            o = np.argsort(-p)
            cw = np.cumsum(wt[o]) / wt.sum()
            for share in (0.001, 0.005, 0.02):
                thr = p[o][np.searchsorted(cw, share)]
                flag = p >= thr
                prec = (yt * wt * flag).sum() / max((wt * flag).sum(), 1e-9)
                early_ok = flag & yt & (np.abs(Xt[:, j]) < 100)  # todavía a menos del 1 %
                caught = len(set(ep[early_ok])) / max(n_ep, 1)
                print(f"  {Path(f).stem}: marcando el {share * 100:.1f} % de los segundos → avisa a tiempo en {caught * 100:4.1f} % de "
                      f"{n_ep} episodios · precisión {prec * 100:.2f} % = {prec / base:5.1f} × la tasa base ({base * 100:.3f} %)")


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(*sys.argv[2:])
    elif sys.argv[1] == "train":
        train(*sys.argv[2:])
    elif sys.argv[1] == "eval":
        evaluate(*sys.argv[2:])


# ---- versión 2 (27-12, petición del usuario: «no nos conformemos con el 55-60 %») ------------------------------------------------
# Añade el mercado entero (cuántas monedas caen o suben a la vez, BTC), ventanas largas, el libro que se vacía y operaciones grandes.
FEATS2 = FEATS + ["r900", "r3600", "vol900", "vol3600", "volratio", "spread_rel", "bsz10", "asz10", "bsz60", "asz60", "bigtrade",
                  "mkt_r60", "mkt_down", "mkt_up", "btc_r10", "btc_r60"]


def _market_pass(paths):
    """Por segundo del día: mediana de r60 entre monedas, fracción cayendo/subiendo > 2 % en 60 s, y r10/r60 de BTC."""
    N = 86400
    rs, n_ok = [], np.zeros(N)
    down, up = np.zeros(N), np.zeros(N)
    btc = None
    for p in paths:
        try:
            z = np.load(p)
            bid, ask = z["bid"].astype(np.float64), z["ask"].astype(np.float64)
        except Exception:  # noqa: BLE001
            continue
        if len(bid) != N:
            continue
        ok = (bid > 0) & (ask > 0)
        if ok.mean() < 0.5:
            continue
        mid = np.where(ok, (bid + ask) / 2, np.nan)
        idx = np.where(ok, np.arange(N), 0)
        np.maximum.accumulate(idx, out=idx)
        mid = mid[idx]
        if not np.isfinite(mid[0]):
            continue
        rr = mid[1:] / mid[:-1]
        if (rr < 0.5).any() or (rr > 2).any():
            continue
        r60 = np.full(N, np.nan)
        r60[60:] = (np.log(mid[60:]) - np.log(mid[:-60])) * 1e4
        rs.append(r60.astype(np.float32))
        v = np.isfinite(r60)
        n_ok += v
        down += v & (r60 < -200)
        up += v & (r60 > 200)
        if Path(p).stem == "BTC-USDT-SWAP":
            btc = mid
    mk = {}
    mk["mkt_r60"] = np.nanmedian(np.stack(rs), 0) if rs else np.full(N, np.nan)
    mk["mkt_down"] = down / np.maximum(n_ok, 1)
    mk["mkt_up"] = up / np.maximum(n_ok, 1)
    for w in (10, 60):
        a = np.full(N, np.nan)
        if btc is not None:
            a[w:] = (np.log(btc[w:]) - np.log(btc[:-w])) * 1e4
        mk[f"btc_r{w}"] = a
    return mk


def features_full2(path, mk, labels=False):
    r = features_full(path, labels=True)
    if r is None:
        return None
    t0, n, M, y_down, y_up = r
    z = np.load(path)
    bid, ask = z["bid"][:n].astype(np.float64), z["ask"][:n].astype(np.float64)
    ok = (bid > 0) & (ask > 0)
    idx = np.where(ok, np.arange(n), 0)
    np.maximum.accumulate(idx, out=idx)
    mid = np.where(ok, (bid + ask) / 2, np.nan)[idx]
    lm = np.log(mid)
    bsz, asz = np.log1p(z["bsz"][:n][idx].astype(np.float64)), np.log1p(z["asz"][:n][idx].astype(np.float64))
    r1s = np.concatenate([[0.0], np.diff(lm)])
    E = {}
    for w in (900, 3600):
        a = np.full(n, np.nan)
        a[w:] = (lm[w:] - lm[:-w]) * 1e4
        E[f"r{w}"] = a
        E[f"vol{w}"] = np.sqrt(np.maximum(_roll_sum(r1s ** 2, w) / w, 0)) * 1e4
    E["volratio"] = M[:, FEATS.index("vol60")] / np.maximum(E["vol3600"], 1e-6)
    sp = M[:, FEATS.index("spread")].astype(np.float64)
    sp_mean = _roll_sum(np.nan_to_num(sp, nan=0.0), 3600) / 3600
    E["spread_rel"] = sp / np.maximum(sp_mean, 1e-6)
    for w in (10, 60):
        for nm, x in (("bsz", bsz), ("asz", asz)):
            a = np.full(n, np.nan)
            a[w:] = x[w:] - x[:-w]
            E[f"{nm}{w}"] = a
    tt, tp, ts = z["tt"], z["tp"], z["tsz"].astype(np.float64)
    if len(tt) and tt.max() > 1e11:
        tt = tt / 1000.0
    sec = np.floor(tt).astype(np.int64) - t0
    m = (sec >= 0) & (sec < n)
    usd = tp[m] * ts[m]
    mx = np.zeros(n)
    np.maximum.at(mx, sec[m], usd)
    mx10 = maximum_filter1d(mx, 10, origin=4)
    avg = _roll_sum(np.bincount(sec[m], weights=usd, minlength=n)[:n], 3600) / np.maximum(
        _roll_sum(np.bincount(sec[m], minlength=n)[:n].astype(np.float64), 3600), 1)
    E["bigtrade"] = mx10 / np.maximum(avg, 1e-9)
    off = (t0 % 86400)
    for k in ("mkt_r60", "mkt_down", "mkt_up", "btc_r10", "btc_r60"):
        a = np.full(n, np.nan)
        src = mk[k][off:off + n]
        a[:len(src)] = src
        E[k] = a
    M2 = np.concatenate([M, np.stack([E[k] for k in FEATS2[len(FEATS):]], 1).astype(np.float32)], 1)
    return (t0, n, M2, y_down, y_up) if labels else (t0, n, M2)


def one_day2(day_dir):
    paths = sorted(str(p) for p in Path(day_dir).glob("*.npz"))
    mk = _market_pass(paths)
    out = []
    for p in paths:
        r = features_full2(p, mk, labels=True)
        if r is None:
            continue
        t0, n, F, y_down, y_up = r
        valid = np.zeros(n, bool)
        valid[HIST:n - H] = True
        pos = valid & (y_down | y_up)
        neg = valid & ~pos & (np.arange(n) % NEG_EVERY == 0)
        sel = np.flatnonzero(pos | neg)
        if len(sel):
            out.append((F[sel], y_down[sel], y_up[sel], np.where(pos[sel], 1.0, float(NEG_EVERY)).astype(np.float32),
                        (t0 + sel).astype(np.int64), Path(p).stem))
    return out


def build2(data, out, procs=3):
    days = sorted(str(p) for p in Path(data).iterdir() if p.is_dir())
    Xs, yd, yu, ws, ts, coins = [], [], [], [], [], []
    with ProcessPoolExecutor(int(procs)) as ex:
        for k, res in enumerate(ex.map(one_day2, days)):
            for X, a, b, w, t, c in res:
                Xs.append(X); yd.append(a); yu.append(b); ws.append(w); ts.append(t); coins += [c] * len(t)
            print(f"{k + 1}/{len(days)}", file=sys.stderr, flush=True)
    names = np.array(sorted(set(coins)))
    np.savez_compressed(out, X=np.concatenate(Xs), y_down=np.concatenate(yd), y_up=np.concatenate(yu), w=np.concatenate(ws),
                        t=np.concatenate(ts), coin=np.searchsorted(names, np.array(coins)).astype(np.int32), names=names,
                        feats=np.array(FEATS2))


if __name__ == "__main__" and sys.argv[1] == "build2":
    build2(*sys.argv[2:])
