"""mm-oi-sacudon (regla fijada el 29-12, research/ideas.json): ¿el interés abierto de Binance mejora el modelo de §158?

Uso:
  python research/mm_golpes/oi.py bajar <cache> <episodios.npz...>     baja los metrics diarios de Binance (día del sacudón y el anterior)
  python research/mm_golpes/oi.py eval  <cache> <episodios.npz...>     compara el modelo de §158 con y sin las variables del OI

Variables (solo filas con create_time ≤ τ − 60 s, τ = t1 + 300 = el momento de decidir):
  oi_pre  = OI justo antes del sacudón / OI una hora antes − 1
  oi_post = OI en τ / OI justo antes del sacudón − 1
  taker   = ratio comprador/vendedor de los takers en τ (sum_taker_long_short_vol_ratio)
  top     = ratio largos/cortos de los grandes traders en τ (count_toptrader_long_short_ratio)
Si la moneda no está en Binance, las cuatro van vacías (NaN), y el modelo lo sabe.
"""
import io
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError

import numpy as np

URL = "https://data.binance.vision/data/futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip"


def _syms(coin: str) -> list[str]:
    base = coin.split("-")[0]
    return [base + "USDT", "1000" + base + "USDT"]


def _days(t1: float) -> list[str]:
    return sorted({time.strftime("%Y-%m-%d", time.gmtime(t1 - k)) for k in (0, 7200)})


def _fetch(args):
    cache, s, d = args
    f = Path(cache) / s / f"{d}.csv"
    if f.exists():
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    for i in range(3):
        try:
            data = urlopen(URL.format(s=s, d=d), timeout=60).read()
            f.write_bytes(zipfile.ZipFile(io.BytesIO(data)).read(zipfile.ZipFile(io.BytesIO(data)).namelist()[0]))
            return
        except HTTPError as e:
            if e.code == 404:
                f.write_bytes(b"")
                return
        except Exception:
            time.sleep(2 * (i + 1))


def bajar(cache, *paths):
    jobs = set()
    for p in paths:
        d = np.load(p)
        for c, t in zip(d["coin"], d["t1"]):
            for s in _syms(str(c)):
                for day in _days(float(t)):
                    jobs.add((cache, s, day))
    print(len(jobs), "archivos")
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(_fetch, sorted(jobs)))
    ok = sum(1 for j in jobs if (Path(cache) / j[1] / f"{j[2]}.csv").stat().st_size > 0)
    print("con datos:", ok)


def _load(cache, s, days):
    rows = []
    for d in days:
        f = Path(cache) / s / f"{d}.csv"
        if f.exists() and f.stat().st_size > 0:
            for line in f.read_text().splitlines()[1:]:
                x = line.split(",")
                try:
                    ts = time.mktime(time.strptime(x[0], "%Y-%m-%d %H:%M:%S")) - time.timezone
                    rows.append((ts, float(x[2] or "nan"), float(x[4] or "nan"), float(x[7] or "nan")))
                except (ValueError, IndexError):
                    pass
    return np.array(sorted(rows)) if rows else None


def _at(a, t):
    k = np.searchsorted(a[:, 0], t, side="right") - 1
    return a[k] if k >= 0 and t - a[k, 0] <= 1800 else None


def feats(cache, path):
    d = np.load(path)
    out = np.full((len(d["coin"]), 4), np.nan)
    memo = {}
    for n, (c, t1) in enumerate(zip(d["coin"], d["t1"])):
        t1 = float(t1); tau = t1 + 300
        days = tuple(_days(t1))
        a = None
        for s in _syms(str(c)):
            key = (s, days)
            if key not in memo:
                memo[key] = _load(cache, s, days)
            if memo[key] is not None:
                a = memo[key]
                break
        if a is None:
            continue
        r_h, r_0, r_t = _at(a, t1 - 3600), _at(a, t1 - 60), _at(a, tau - 60)
        if r_0 is not None and r_h is not None and r_h[1] > 0:
            out[n, 0] = r_0[1] / r_h[1] - 1
        if r_t is not None and r_0 is not None and r_0[1] > 0:
            out[n, 1] = r_t[1] / r_0[1] - 1
        if r_t is not None:
            out[n, 2], out[n, 3] = r_t[3], r_t[2]
    return out


def _spread(D, Xs, names):
    import lightgbm as lgb
    res = []
    for i in range(len(D)):
        X = np.concatenate([Xs[j] for j in range(len(D)) if j != i])
        y = np.clip(np.concatenate([D[j]["r72"] for j in range(len(D)) if j != i]), -0.3, 0.3)
        k = np.isfinite(y)
        m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=40, subsample=0.8,
                              subsample_freq=1, colsample_bytree=0.8, verbose=-1, n_jobs=2, random_state=0).fit(X[k], y[k])
        p = m.predict(Xs[i]); q = np.quantile(p, [0.2, 0.8]); r = D[i]["r72"]
        res.append(np.nanmean(r[p >= q[1]]) - np.nanmean(r[p <= q[0]]))
    return res


def evaluate(cache, *paths):
    D = [np.load(p) for p in paths]; names = [Path(p).stem for p in paths]
    O = [feats(cache, p) for p in paths]
    for n, o in zip(names, O):
        h = np.isfinite(o[:, 3])
        print(f"{n}: {len(o)} sacudones · con datos de Binance {h.sum()} ({100*h.mean():.0f} %) · oi_post mediana {100*np.nanmedian(o[:,1]):+.2f} %")
    base = _spread(D, [d["X"] for d in D], names)
    con = _spread(D, [np.hstack([d["X"], o]) for d, o in zip(D, O)], names)
    better = [b > a for a, b in zip(base, con)]
    for n, a, b in zip(names, base, con):
        print(f"{n}: diferencia r72 (20 % alto − 20 % bajo) sin OI {100*a:+.2f} pt · con OI {100*b:+.2f} pt")
    print(f"media: sin OI {100*np.mean(base):+.2f} pt · con OI {100*np.mean(con):+.2f} pt")
    ok = sum(better) >= 3 and np.mean(con) > np.mean(base)
    print("VEREDICTO:", "PASA" if ok else f"NO PASA (mejora en {sum(better)} de {len(better)} tramos)")
    # ¿qué dice el OI solo? (regla de la literatura: OI que cae = liquidaciones → vuelve)
    X = np.concatenate([d["X"] for d in D]); r = np.concatenate([d["r72"] for d in D]); o = np.concatenate(O)
    tid = np.concatenate([[k] * len(d["r72"]) for k, d in enumerate(D)])
    di = list(D[0]["feats"]).index("dir")
    for lab, m in [("OI baja en el sacudón (oi_post ≤ −2 %)", o[:, 1] <= -0.02), ("OI sube en el sacudón (oi_post ≥ +2 %)", o[:, 1] >= 0.02)]:
        for sl, sm in [("bajadas", X[:, di] < 0), ("subidas", X[:, di] > 0)]:
            mm = m & sm
            per = [np.nanmean(r[(tid == k) & mm]) if ((tid == k) & mm).sum() else np.nan for k in range(len(D))]
            print(f"  {lab}, {sl}: {mm.sum()} casos · r72 por tramo " + " / ".join(f"{100*x:+.1f}" for x in per))


if __name__ == "__main__":
    {"bajar": bajar, "eval": evaluate}[sys.argv[1]](*sys.argv[2:])
