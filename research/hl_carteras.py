"""¿Siguen ganando las mejores carteras de Hyperliquid? Primera puerta de «copiar a los buenos» (idea hl-mejores-carteras, 31-12-2026).

  python research/hl_carteras.py bajar <carpeta>     muestra al azar de la clasificación pública y su historial (≈ 60 cuentas por minuto)
  python research/hl_carteras.py bajar <carpeta> 10000 32 3      otra muestra: cuántas, semilla y segundos entre peticiones (deja fuera la primera)
  python research/hl_carteras.py medir <carpeta>

Regla (ideas.json, fijada antes): 1.200 cuentas al azar con volumen total ≥ 10 M$; cada 13 semanas, el 10 % con mejor media/desviación de
las 26 anteriores, a partes iguales, 13 semanas. Sin retraso ni costes de copia: es el techo de lo que ganaría quien copia.
"""
from __future__ import annotations

import json, random, sys, time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

API, BOARD = "https://api.hyperliquid.xyz/info", "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
WEEK, N, SEED, MIN_VLM, MIN_VAL = 7 * 86400, 1200, 31, 1e7, 1e4


def download(folder: Path, n: int = N, seed: int = SEED, pause: float = 1.02):
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / "clasificacion.json"
    if not f.exists():
        f.write_bytes(httpx.get(BOARD, timeout=120).content)
    rows = json.loads(f.read_text())["leaderboardRows"]
    pool = sorted(r["ethAddress"] for r in rows if float(dict(r["windowPerformances"])["allTime"]["vlm"]) >= MIN_VLM)
    seen = Path(__file__).parent / "hl_carteras_vistas.txt"  # la muestra del 31-12: no se repite en las siguientes
    if seed != SEED:
        pool = sorted(set(pool) - set(seen.read_text().split()))
    pick = random.Random(seed).sample(pool, min(n, len(pool)))
    print(f"{len(rows)} cuentas · {len(pool)} con ≥ 10 M$ · {len(pick)} al azar", flush=True)
    out = folder / "historial.jsonl"
    done = {json.loads(x)["a"] for x in out.open()} if out.exists() else set()
    with httpx.Client(timeout=30) as c, out.open("a") as w:
        for a in pick:
            if a in done:
                continue
            for i in range(8):
                t0 = time.time()
                try:
                    r = c.post(API, json={"type": "portfolio", "user": a})
                    if r.status_code == 200:
                        p = dict(r.json())["perpAllTime"]
                        w.write(json.dumps({"a": a, "v": [[t, round(float(x), 2)] for t, x in p["accountValueHistory"]], "p": [[t, round(float(x), 2)] for t, x in p["pnlHistory"]],
                                            "vlm": p["vlm"]}, separators=(",", ":")) + "\n"); w.flush()
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(5 * (i + 1))
            time.sleep(max(0.0, pause - (time.time() - t0)))  # peso 20 de 1.200 por minuto


def weekly(folder: Path) -> pd.DataFrame:
    """Semanas (columnas = cuentas): ganancia / valor al empezar. Solo se usan puntos ya pasados en cada lunes."""
    grid = np.arange(pd.Timestamp("2023-06-05", tz="UTC").timestamp(), pd.Timestamp("2026-12-29", tz="UTC").timestamp(), WEEK)
    out = {}
    for line in (folder / "historial.jsonl").open():
        d = json.loads(line)
        if len(d["p"]) < 3:
            continue
        t = np.array([x[0] / 1000 for x in d["p"]]); p = np.array([float(x[1]) for x in d["p"]])
        tv = np.array([x[0] / 1000 for x in d["v"]]); v = np.array([float(x[1]) for x in d["v"]])
        P = np.interp(grid, t, p, left=np.nan)
        iv = np.searchsorted(tv, grid, side="right") - 1
        V = np.where(iv >= 0, v[np.clip(iv, 0, None)], np.nan)
        with np.errstate(all="ignore"):
            r = np.where(V[:-1] >= MIN_VAL, np.diff(P) / V[:-1], np.nan)
        out[d["a"]] = np.clip(r, -1, 1)
    return pd.DataFrame(out, index=pd.to_datetime(grid[:-1], unit="s", utc=True))


def btc_weekly(idx) -> pd.Series:
    req = {"coin": "BTC", "interval": "1d", "startTime": int(idx[0].timestamp() * 1000) - 86400000, "endTime": int(time.time() * 1000)}
    r = None
    while not r:  # tras una descarga larga responde 429 un rato
        r = httpx.post(API, json={"type": "candleSnapshot", "req": req}, timeout=60).json()
        if not r:
            time.sleep(10)
    s = pd.Series({pd.Timestamp(x["t"], unit="ms", tz="UTC"): float(x["o"]) for x in r}).sort_index()
    p = s.reindex(idx.append(pd.DatetimeIndex([idx[-1] + pd.Timedelta(days=7)])), method="ffill")
    return pd.Series(p.values[1:] / p.values[:-1] - 1, index=idx)


def tstat(x):
    x = np.asarray(x, float); return x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))


def measure(folder: Path):
    R = weekly(folder); btc = btc_weekly(R.index)
    print(f"{R.shape[1]} cuentas · {len(R)} semanas · semanas válidas {int(R.notna().sum().sum())}")
    best, rest, per = [], [], []
    for c in range(26, len(R) - 12, 13):
        past, fut = R.iloc[c - 26:c], R.iloc[c:c + 13]
        ok = past.columns[past.notna().sum() >= 20]
        if len(ok) < 100:
            continue
        score = (past[ok].mean() / past[ok].std().replace(0, np.nan)).dropna().sort_values(ascending=False)
        top = score.index[:max(1, len(score) // 10)]; oth = score.index[len(top):]
        b, o = fut[top].mean(axis=1).fillna(0), fut[oth].mean(axis=1).fillna(0)
        rho = score.corr(fut[score.index].mean(), method="spearman")
        per.append((R.index[c].date(), len(score), len(top), past[top].mean().mean(), b.mean(), o.mean(), fut[top].mean().median(),
                    (fut[top].sum() > 0).mean(), rho))
        best.append(b); rest.append(o)
    print("corte · cuentas · mejores · antes %/sem · después mejores · resto · mediana mejores · % que gana · orden (Spearman)")
    for x in per:
        print(f"  {x[0]} {x[1]:4d} {x[2]:3d}  {x[3]*100:+6.2f}  {x[4]*100:+6.2f}  {x[5]*100:+6.2f}  {x[6]*100:+6.2f}  {x[7]:4.0%}  {x[8]:+.2f}")
    b, o = pd.concat(best), pd.concat(rest); h = len(b) // 2; m = btc.reindex(b.index)
    X = np.column_stack([np.ones(len(b)), m]); co, *_ = np.linalg.lstsq(X, b.values, rcond=None); e = b.values - X @ co
    se = np.sqrt((e @ e) / (len(b) - 2) * np.linalg.inv(X.T @ X)[0, 0])
    print(f"mejores: {b.mean()*100:+.2f} %/semana · t {tstat(b):+.2f} · mitades {b[:h].mean()*100:+.2f} / {b[h:].mean()*100:+.2f} · {len(b)} semanas · peor {b.min()*100:+.1f} %")
    print(f"resto:   {o.mean()*100:+.2f} %/semana · t {tstat(o):+.2f} · diferencia {(b-o).mean()*100:+.2f} · t {tstat(b-o):+.2f}")
    print(f"sin BTC: {co[0]*100:+.2f} %/semana · t {co[0]/se:+.2f} · beta {co[1]:+.2f}")


if __name__ == "__main__":
    if sys.argv[1] == "bajar":
        download(Path(sys.argv[2]), *[c(x) for c, x in zip((int, int, float), sys.argv[3:])])
    else:
        measure(Path(sys.argv[2]))
