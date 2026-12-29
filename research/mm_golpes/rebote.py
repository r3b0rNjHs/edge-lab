"""mm-rebote-direccion (regla fijada el 28-12, ideas.json): tras un sacudón de ±5 % en 60 s, ¿vuelve el precio al de antes en 72 h?

  python rebote.py build <carpeta de datos (AAAA-MM-DD/INST.npz)> <specs.json> <salida.npz> [procesos]
  python rebote.py eval <tramo1.npz> <tramo2.npz> ...      (entrena con todos menos uno y prueba en ese, los N giros)

Sacudón (bajada): el precio medio cae ≥ 5 % desde el máximo de los 60 s anteriores (t1 = primer segundo en que pasa); subida, al revés.
Episodios de la misma moneda separados ≥ 30 min. Se decide en τ = t1 + 300 s con datos hasta τ. p0 = el máximo (mínimo) de 60 s en t1.
Etiqueta «vuelve»: el precio toca p0 en (τ, τ + 72 h]. Episodios sin 72 h de datos detrás: fuera. Ningún cálculo cruza un cambio de
contrato (salto de ×2 o ×0,5 en un segundo) ni un hueco de días.

Variables («dir» = −1 en las bajadas, +1 en las subidas; las que llevan dir están en el sentido del sacudón):
  size (cuánto se movió hasta τ), rebound (qué parte del movimiento ha deshecho ya en τ), vol1h y vol24h (volatilidad de 1 min antes),
  trend6h y trend24h (movimiento previo, × dir: > 0 = ya venía en el mismo sentido), surge (volumen del sacudón frente a lo normal),
  flow (flujo comprador − vendedor del sacudón / volumen, × dir: > 0 = empujaron en el sentido del sacudón), flow_post (lo mismo de t1 a τ),
  top5 (parte del volumen de los 60 s que hicieron las 5 operaciones más grandes), spread_x (spread en τ / su mediana de la hora previa),
  book (desequilibrio del libro en τ, × −dir: > 0 = el libro apoya la vuelta), liq (log del volumen de 24 h), stock (acción o cripto),
  hour, wday, mkt5 (movimiento de 5 min del mercado entero hasta t1, × dir; BTC no está en el historial: su spread no llega al umbral), mkt24 (tendencia de 24 h del mercado × dir),
  crowd (cuántas otras monedas tuvieron su sacudón en ±10 min), prev24 (sacudones de la misma moneda en las 24 h anteriores).
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d

W, MOVE, GAP, DECIDE, HORIZON = 60, 0.05, 1800, 300, 72 * 3600
FEATS = ["size", "rebound", "vol1h", "vol24h", "trend6h", "trend24h", "surge", "flow", "flow_post", "top5", "spread_x", "book",
         "liq", "stock", "hour", "wday", "mkt5", "mkt24", "crowd", "prev24", "dir"]


def _coin(args):
    """Episodios de una moneda en todo el tramo, y su serie de 1 min (para el mercado). None si no hay nada."""
    coin, files = args
    days = sorted(files)
    t_start = int(np.load(days[0][1])["t0"])
    t_end = int(np.load(days[-1][1])["t0"]) + 86400
    n = t_end - t_start
    mid = np.full(n, np.nan); bid = np.full(n, np.nan); ask = np.full(n, np.nan)
    bsz = np.zeros(n, np.float32); asz = np.zeros(n, np.float32)
    flow = np.zeros(n); vol = np.zeros(n)
    seg = np.zeros(n, np.int32)  # tramo continuo: cambia en cada hueco de días o cambio de contrato
    trades = {}
    s_id, prev_end, prev_last = 0, None, None
    for _, f in days:
        z = np.load(f)
        t0 = int(z["t0"]); k = int(z["keep"]) if int(z["keep"]) > 0 else len(z["bid"])
        b, a = z["bid"][:k].astype(np.float64), z["ask"][:k].astype(np.float64)
        ok = (b > 0) & (a > 0) & np.isfinite(b) & np.isfinite(a) & (a >= b)
        if ok.mean() < 0.5:
            s_id += 1; prev_end = None; continue
        m = np.where(ok, (b + a) / 2, np.nan)
        idx = np.where(ok, np.arange(k), -1); np.maximum.accumulate(idx, out=idx)
        good = idx >= 0
        mm = np.where(good, m[np.maximum(idx, 0)], np.nan)
        o = t0 - t_start
        if prev_end is None or o != prev_end:
            s_id += 1
        fin = mm[np.isfinite(mm)]
        if prev_last is not None and len(fin) and not (0.5 < fin[0] / prev_last < 2.0):
            s_id += 1
        r = mm[1:] / mm[:-1]
        jumps = np.flatnonzero((r < 0.5) | (r > 2.0))  # cambio de contrato dentro del día
        sg = np.full(k, s_id, np.int32)
        for j in jumps:
            s_id += 1; sg[j + 1:] = s_id
        mid[o:o + k] = mm; bid[o:o + k] = np.where(good, b[np.maximum(idx, 0)], np.nan); ask[o:o + k] = np.where(good, a[np.maximum(idx, 0)], np.nan)
        bsz[o:o + k] = z["bsz"][:k][np.maximum(idx, 0)]; asz[o:o + k] = z["asz"][:k][np.maximum(idx, 0)]
        seg[o:o + k] = sg
        tt, tp, ts, tb = z["tt"], z["tp"], z["tsz"].astype(np.float64), z["tbuy"]
        if len(tt):
            if tt.max() > 1e11:
                tt = tt / 1000.0
            sec = np.floor(tt).astype(np.int64) - t_start
            mk = (sec >= o) & (sec < o + k)
            usd = tp[mk] * ts[mk]
            np.add.at(flow, sec[mk], np.where(tb[mk], usd, -usd)); np.add.at(vol, sec[mk], usd)
            trades[o // 86400] = (sec[mk], usd)
        prev_end = o + k if k == 86400 else None
        prev_last = fin[-1] if len(fin) else None
    seg[~np.isfinite(mid)] = -1
    # serie de 1 min (último precio del minuto) para el mercado
    nm = n // 60
    m1 = mid[: nm * 60].reshape(nm, 60)[:, -1].copy()
    s1 = seg[: nm * 60].reshape(nm, 60)[:, -1].copy()
    # sacudones
    fm = np.where(np.isfinite(mid), mid, 0.0)
    pmax = maximum_filter1d(np.where(np.isfinite(mid), mid, -np.inf), W, origin=(W - 1) // 2)
    pmin = minimum_filter1d(np.where(np.isfinite(mid), mid, np.inf), W, origin=(W - 1) // 2)
    segok = np.zeros(n, bool); segok[W:] = seg[W:] == seg[:-W]
    down = segok & (fm / pmax - 1 <= -MOVE)
    up = segok & (fm / pmin - 1 >= MOVE)
    eps = []
    for dirn, hits in ((-1, down), (+1, up)):
        last = -10 ** 9
        for t1 in np.flatnonzero(hits):
            if t1 - last < GAP:
                last = t1 if t1 - last < GAP else last
                continue
            last = t1
            tau = t1 + DECIDE
            if tau + HORIZON >= n or seg[t1] < 0 or seg[tau] != seg[t1] or seg[tau + HORIZON] != seg[t1]:
                continue  # sin 72 h de datos limpios detrás
            p0 = pmax[t1] if dirn < 0 else pmin[t1]
            fut = mid[tau + 1: tau + HORIZON + 1]
            back = bool(np.nanmax(fut) >= p0) if dirn < 0 else bool(np.nanmin(fut) <= p0)
            win = mid[t1 - W: tau + 1]
            ext = np.nanmin(win) if dirn < 0 else np.nanmax(win)
            size = abs(ext / p0 - 1)
            rebound = (mid[tau] - ext) / (p0 - ext) if p0 != ext else 0.0
            pre = mid[max(0, t1 - W - 86400): t1 - W]
            pseg = seg[max(0, t1 - W - 86400): t1 - W]
            pre = np.where(pseg == seg[t1], pre, np.nan)
            p1m = pre[::60]
            lr = np.diff(np.log(p1m))
            vol24h = float(np.nanstd(lr)) if np.isfinite(lr).sum() > 60 else np.nan
            vol1h = float(np.nanstd(lr[-60:])) if np.isfinite(lr[-60:]).sum() > 20 else np.nan
            ref = mid[t1 - W]

            def tr(h):
                j = t1 - W - h
                return float((ref / mid[j] - 1) * dirn) if j >= 0 and seg[j] == seg[t1] and np.isfinite(mid[j]) else np.nan
            v_sh = vol[t1 - W: tau + 1].sum(); v24 = vol[max(0, t1 - W - 86400): t1 - W].sum()
            surge = v_sh / (v24 / 86400 * (W + DECIDE + 1)) if v24 > 0 else np.nan
            f_sh = flow[t1 - W: t1 + 1].sum(); v_a = vol[t1 - W: t1 + 1].sum()
            fl = f_sh / v_a * dirn if v_a > 0 else np.nan
            f_po = flow[t1 + 1: tau + 1].sum(); v_po = vol[t1 + 1: tau + 1].sum()
            flp = f_po / v_po * dirn if v_po > 0 else np.nan
            top5 = np.nan
            tr_d = trades.get((t1 - W) // 86400)
            if tr_d is not None:
                sec, usd = tr_d
                mk = (sec >= t1 - W) & (sec <= t1)
                if mk.sum() >= 5:
                    u = np.sort(usd[mk])[::-1]; top5 = float(u[:5].sum() / u.sum())
            sp = (ask - bid) / mid
            spre = np.nanmedian(sp[max(0, t1 - W - 3600): t1 - W])
            spx = float(sp[tau] / spre) if spre and spre > 0 else np.nan
            bs, as_ = float(bsz[tau]), float(asz[tau])
            book = (bs - as_) / (bs + as_) * (-dirn) if bs + as_ > 0 else np.nan
            liq = float(np.log10(v24)) if v24 > 0 else np.nan
            rv = lambda h: float((mid[tau + h] / mid[tau] - 1) * -dirn)  # > 0 = hacia la vuelta (lo que gana quien aguanta)
            rw = float(np.log(p0 / mid[tau]) * -dirn / (vol24h * np.sqrt(HORIZON / 60))) if vol24h and vol24h > 0 else np.nan
            eps.append(dict(t1=t1 + t_start, dir=dirn, back=back, r1h=rv(3600), r24=rv(86400), r72=rv(HORIZON), rw=rw, size=size, rebound=rebound, vol1h=vol1h, vol24h=vol24h,
                            trend6h=tr(6 * 3600), trend24h=tr(86400 - W - 1), surge=surge, flow=fl, flow_post=flp, top5=top5,
                            spread_x=spx, book=book, liq=liq))
    return coin, t_start, m1, s1, eps


def build(data, specs, out, procs=3):
    data = Path(data)
    sp = json.load(open(specs)); it = sp if isinstance(sp, list) else sp.get("data", sp)
    it = it if isinstance(it, list) else list(it.values())
    cat = {r["instId"]: r.get("instCategory", "?") for r in it}
    files = {}
    for dd in sorted(data.iterdir()):
        if dd.is_dir():
            for f in dd.glob("*.npz"):
                files.setdefault(f.stem, []).append((dd.name, str(f)))
    jobs = [(c, v) for c, v in files.items() if len(v) >= 4]
    print(f"{len(jobs)} monedas", file=sys.stderr)
    res = []
    with ProcessPoolExecutor(int(procs)) as ex:
        for i, r in enumerate(ex.map(_coin, jobs, chunksize=1)):
            if r is not None:
                res.append(r)
            if i % 50 == 0:
                print(f"{i}/{len(jobs)}", file=sys.stderr, flush=True)
    # mercado: mediana de los cambios de 1 min de todas las monedas (misma rejilla)
    T0 = min(r[1] for r in res); T1 = max(r[1] + len(r[2]) * 60 for r in res); nm = (T1 - T0) // 60
    R = np.full((len(res), nm), np.nan, np.float32)
    btc = None
    for j, (coin, ts, m1, s1, _) in enumerate(res):
        o = (ts - T0) // 60
        lr = np.full(len(m1), np.nan); lr[1:] = np.log(m1[1:] / m1[:-1]); lr[1:][s1[1:] != s1[:-1]] = np.nan
        R[j, o:o + len(m1)] = lr
        if coin == "BTC-USDT-SWAP":
            btc = np.full(nm, np.nan); btc[o:o + len(m1)] = lr
    with np.errstate(all="ignore"):
        mkt = np.nanmedian(R, axis=0)
    cm = np.concatenate([[0.0], np.cumsum(np.nan_to_num(mkt))])
    cb = np.concatenate([[0.0], np.cumsum(np.nan_to_num(btc))]) if btc is not None else None
    allt = np.sort(np.array([e["t1"] for r in res for e in r[4]]))
    rows, ys, meta = [], [], []
    for coin, ts, m1, s1, eps in res:
        ct = np.sort(np.array([e["t1"] for e in eps])) if eps else np.array([])
        for e in eps:
            k = int((e["t1"] - T0) // 60); d = e["dir"]
            mkt5 = (cm[k] - cm[max(0, k - 5)]) * d; mkt24 = (cm[max(0, k - 5)] - cm[max(0, k - 1445)]) * d
            btc5 = (cb[k] - cb[max(0, k - 5)]) * d if cb is not None else np.nan
            crowd = np.searchsorted(allt, e["t1"] + 600) - np.searchsorted(allt, e["t1"] - 600) - 1
            tm = np.datetime64(int(e["t1"]), "s")
            hour = (e["t1"] % 86400) // 3600; wday = int((tm.astype("datetime64[D]").astype(int) + 3) % 7)
            f = dict(e, prev24=float(np.searchsorted(ct, e['t1']) - np.searchsorted(ct, e['t1'] - 86400)), stock=float(cat.get(coin) == "3"), hour=hour, wday=wday, mkt5=mkt5, btc5=btc5, mkt24=mkt24, crowd=crowd)
            rows.append([float(f[k_]) for k_ in FEATS]); ys.append(e["back"]); meta.append((coin, e["t1"], e["r1h"], e["r24"], e["r72"], e["rw"]))
    np.savez(out, X=np.array(rows, np.float32), y=np.array(ys, bool), coin=np.array([m[0] for m in meta]),
             t1=np.array([m[1] for m in meta], np.int64), feats=np.array(FEATS),
             r1h=np.array([m[2] for m in meta]), r24=np.array([m[3] for m in meta]), r72=np.array([m[4] for m in meta]),
             rw=np.array([m[5] for m in meta]))
    print(f"{len(rows)} episodios · vuelven {np.mean(ys):.1%}", file=sys.stderr)


def evaluate(*paths):
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    D = [np.load(p) for p in paths]
    names = [Path(p).stem for p in paths]
    feats = list(D[0]["feats"])
    print("episodios por tramo:", {n: (len(d["y"]), f"{d['y'].mean():.0%} vuelven") for n, d in zip(names, D)})
    passes = []
    for i, n in enumerate(names):
        tr = [d for j, d in enumerate(D) if j != i]
        X = np.concatenate([d["X"] for d in tr]); y = np.concatenate([d["y"] for d in tr])
        m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=40, subsample=0.8,
                               subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=2).fit(X, y)
        p = m.predict_proba(D[i]["X"])[:, 1]; yt = D[i]["y"]
        auc = roc_auc_score(yt, p)
        q = np.quantile(p, [0.2, 0.8])
        lo, hi = yt[p <= q[0]].mean(), yt[p >= q[1]].mean()
        ok = auc >= 0.60 and hi - lo >= 0.15
        passes.append(ok)
        imp = sorted(zip(m.booster_.feature_importance("gain"), feats), reverse=True)[:6]
        if "rw" in D[i].files:  # comprobación de sentido común: ¿más que un precio al azar? ¿predice lo que se gana?
            from scipy.stats import norm
            z = D[i]["rw"]; prw = np.where(np.isfinite(z), 2 * norm.sf(np.abs(z)), 0.5)
            print(f"  precio al azar con la misma volatilidad: AUC {roc_auc_score(yt, prw):.3f}")
            for h in ("r1h", "r24", "r72"):
                rr = D[i][h]; ok_ = np.isfinite(rr)
                a, b = rr[ok_ & (p >= q[1])], rr[ok_ & (p <= q[0])]
                print(f"  {h}: media hacia la vuelta, 20 % más alto {100*np.mean(a):+.2f} % · 20 % más bajo {100*np.mean(b):+.2f} % · "
                      f"todos {100*np.nanmean(rr):+.2f} % (mediana {100*np.nanmedian(rr):+.2f} %)")
        print(f"prueba {n}: AUC {auc:.3f} · vuelven: 20 % más alto {hi:.0%}, 20 % más bajo {lo:.0%} (diferencia {100*(hi-lo):+.0f} puntos)"
              f" · {'pasa' if ok else 'no pasa'} · lo que más pesa: {', '.join(f for _, f in imp)}")
    print("VEREDICTO:", "PASA" if all(passes) else f"NO PASA ({sum(passes)} de {len(passes)} tramos)")
    # reglas sencillas (solo para mirar, no deciden)
    X = np.concatenate([d["X"] for d in D]); y = np.concatenate([d["y"] for d in D]); tid = np.concatenate([[k] * len(d["y"]) for k, d in enumerate(D)])
    fi = {f: j for j, f in enumerate(feats)}

    def rate(mask):
        return " · ".join(f"{names[k]} {y[(tid == k) & mask].mean():.0%} ({((tid == k) & mask).sum()})" for k in range(len(D)))
    print("\nReglas sencillas (tasa de vuelta en 72 h por tramo, entre paréntesis cuántos):")
    for lab, mask in [("todos", np.ones(len(y), bool)), ("bajadas", X[:, fi["dir"]] < 0), ("subidas", X[:, fi["dir"]] > 0),
                      ("acciones", X[:, fi["stock"]] == 1), ("cripto", X[:, fi["stock"]] == 0),
                      ("todo el mercado a la vez (mkt5 en el mismo sentido ≥ 0,5 %)", X[:, fi["mkt5"]] >= 0.005),
                      ("solo la moneda (|mkt5| < 0,2 %)", np.abs(X[:, fi["mkt5"]]) < 0.002),
                      ("ya rebotó ≥ 50 % en 5 min", X[:, fi["rebound"]] >= 0.5), ("no rebotó (< 10 %)", X[:, fi["rebound"]] < 0.1),
                      ("pocas órdenes grandes (top5 ≥ 60 %)", X[:, fi["top5"]] >= 0.6), ("flujo amplio (top5 < 30 %)", X[:, fi["top5"]] < 0.3),
                      ("volumen ≥ 20 × lo normal", X[:, fi["surge"]] >= 20), ("volumen < 3 × lo normal", X[:, fi["surge"]] < 3),
                      ("ya venía en ese sentido 24 h (≥ 10 %)", X[:, fi["trend24h"]] >= 0.10),
                      ("venía al revés 24 h (≥ 10 %)", X[:, fi["trend24h"]] <= -0.10),
                      ("sacudón grande (≥ 15 %)", X[:, fi["size"]] >= 0.15), ("muchas monedas a la vez (crowd ≥ 5)", X[:, fi["crowd"]] >= 5)]:
        print(f"  {lab}: {rate(mask)}")


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(*sys.argv[2:6])
    elif sys.argv[1] == "eval":
        evaluate(*sys.argv[2:])


def gain(*paths):
    """mm-rebote-ganancia (regla fijada el 28-12): ¿se puede prever lo que gana quien aguanta 72 h tras el sacudón?"""
    import lightgbm as lgb
    D = [np.load(p) for p in paths]; names = [Path(p).stem for p in paths]; feats = list(D[0]["feats"])
    diffs, ok_all = [], []
    for i, n in enumerate(names):
        tr = [d for j, d in enumerate(D) if j != i]
        X = np.concatenate([d["X"] for d in tr]); y = np.clip(np.concatenate([d["r72"] for d in tr]), -0.3, 0.3)
        k = np.isfinite(y)
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=40, subsample=0.8,
                              subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=2).fit(X[k], y[k])
        p = m.predict(D[i]["X"]); q = np.quantile(p, [0.2, 0.8])
        hi, lo = p >= q[1], p <= q[0]
        line, good = [], True
        for h in ("r24", "r72"):
            rr = D[i][h]; a, b = np.nanmean(rr[hi]), np.nanmean(rr[lo])
            good &= a > b; line.append(f"{h}: 20 % más alto {100*a:+.2f} % · 20 % más bajo {100*b:+.2f} %")
        r72 = D[i]["r72"]; diffs.append(np.concatenate([r72[hi], -r72[lo]]))
        ok_all.append(good)
        imp = sorted(zip(m.booster_.feature_importance("gain"), feats), reverse=True)[:5]
        print(f"prueba {n}: {' · '.join(line)} · {'bien' if good else 'MAL'} · lo que más pesa: {', '.join(f for _, f in imp)}")
    # t de la diferencia juntando los cuatro tramos (alto − bajo)
    a = np.concatenate([d[d > -9] for d in diffs])
    hiv = np.concatenate([D[i]["r72"][0:0] for i in range(len(D))])
    print("VEREDICTO:", "PASA" if all(ok_all) else f"NO PASA (bien en {sum(ok_all)} de {len(ok_all)} tramos)")
    X = np.concatenate([d["X"] for d in D]); r = np.concatenate([d["r72"] for d in D]); tid = np.concatenate([[k] * len(d["y"]) for k, d in enumerate(D)])
    fi = {f: j for j, f in enumerate(feats)}
    print("\nReglas sencillas: lo que gana quien aguanta 72 h (media por tramo; cuenta si el signo es el mismo en los 4 y t ≥ 3 con todo junto):")
    for lab, mask in [("todos", np.ones(len(r), bool)), ("bajadas", X[:, fi["dir"]] < 0), ("subidas", X[:, fi["dir"]] > 0),
                      ("acciones", X[:, fi["stock"]] == 1), ("cripto", X[:, fi["stock"]] == 0),
                      ("todo el mercado a la vez (mkt5 ≥ 0,5 %)", X[:, fi["mkt5"]] >= 0.005), ("solo la moneda (|mkt5| < 0,2 %)", np.abs(X[:, fi["mkt5"]]) < 0.002),
                      ("ya rebotó ≥ 50 %", X[:, fi["rebound"]] >= 0.5), ("no rebotó (< 10 %)", X[:, fi["rebound"]] < 0.1),
                      ("volumen ≥ 20 × lo normal", X[:, fi["surge"]] >= 20), ("volumen < 3 × lo normal", X[:, fi["surge"]] < 3),
                      ("moneda de poco volumen (liq < mediana)", X[:, fi["liq"]] < np.nanmedian(X[:, fi["liq"]])),
                      ("moneda de mucho volumen (liq ≥ mediana)", X[:, fi["liq"]] >= np.nanmedian(X[:, fi["liq"]])),
                      ("solo la moneda y poco volumen", (np.abs(X[:, fi["mkt5"]]) < 0.002) & (X[:, fi["liq"]] < np.nanmedian(X[:, fi["liq"]]))),
                      ("ya venía en ese sentido 24 h (≥ 10 %)", X[:, fi["trend24h"]] >= 0.10), ("venía al revés 24 h (≥ 10 %)", X[:, fi["trend24h"]] <= -0.10),
                      ("sacudón grande (≥ 15 %)", X[:, fi["size"]] >= 0.15), ("otro sacudón en 24 h (prev24 ≥ 1)", X[:, fi["prev24"]] >= 1),
                      ("muchas monedas a la vez (crowd ≥ 5)", X[:, fi["crowd"]] >= 5)]:
        per = [np.nanmean(r[(tid == k) & mask]) for k in range(len(D))]
        allm = r[mask & np.isfinite(r)]
        t = allm.mean() / (allm.std(ddof=1) / np.sqrt(len(allm))) if len(allm) > 2 else np.nan
        same = all(x > 0 for x in per) or all(x < 0 for x in per)
        print(f"  {lab}: " + " · ".join(f"{names[k]} {100*per[k]:+.1f} %" for k in range(len(D))) +
              f" · todo junto {100*allm.mean():+.2f} % (t {t:+.1f}, {len(allm)}){'  ← cuenta' if same and abs(t) >= 3 else ''}")


if __name__ == "__main__" and sys.argv[1] == "gain":
    gain(*sys.argv[2:])


def verdicts(out_dir, *paths):
    """mm-cortar-largos-modelo (regla fijada el 28-12): para cada tramo, qué bajadas cerraría el modelo entrenado con los otros tres."""
    import lightgbm as lgb
    D = [np.load(p) for p in paths]; names = [Path(p).stem for p in paths]; feats = list(D[0]["feats"]); di = feats.index("dir")
    for i, n in enumerate(names):
        tr = [d for j, d in enumerate(D) if j != i]
        X = np.concatenate([d["X"] for d in tr]); y = np.clip(np.concatenate([d["r72"] for d in tr]), -0.3, 0.3)
        k = np.isfinite(y) & (X[:, di] < 0)
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=40, subsample=0.8,
                              subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=2).fit(X[k], y[k])
        thr = float(np.quantile(m.predict(X[k]), 0.4))
        s = D[i]["X"][:, di] < 0
        p = m.predict(D[i]["X"][s]); coins = D[i]["coin"][s]; t1 = D[i]["t1"][s]
        allv, cut = {}, {}
        for c, t, v in zip(coins, t1, p):
            allv.setdefault(str(c), []).append(int(t))
            if v < thr:
                cut.setdefault(str(c), []).append(int(t))
        json.dump({"threshold": thr, "all": allv, "cut": cut}, open(Path(out_dir) / f"cortes_{n}.json", "w"))
        r = D[i]["r72"][s]
        print(f"{n}: {s.sum()} bajadas · cerraría {sum(len(v) for v in cut.values())} · r72 de las que cierra {100*np.nanmean(r[p < thr]):+.1f} %"
              f" · de las que aguanta {100*np.nanmean(r[p >= thr]):+.1f} %")


if __name__ == "__main__" and sys.argv[1] == "verdicts":
    verdicts(*sys.argv[2:])
