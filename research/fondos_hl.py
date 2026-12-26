"""Fondos (vaults) de Hyperliquid: ¿merece la pena ser socio de la casa (HLP) o seguir a quien gana? (§118)

Ideas hlp-deposito y fondos-hl-seguir (reglas fijadas el 26-12-2026, antes de calcular ningún rendimiento).

Uso:  python research/fondos_hl.py bajar <carpeta>    (~8 min por el límite de la API: 1.200 de peso por minuto; reanudable)
      python research/fondos_hl.py probar <carpeta>   (segundos)

Datos: la lista pública de todos los fondos, también los cerrados (stats-data), y la historia de cada uno (`vaultDetails`,
saldo y ganancia acumulada, un punto cada ~7-12 días). Rendimiento de un tramo = Δganancia / (saldo inicial + mitad de las
entradas netas). Al elegir solo se usan puntos anteriores al día 1 del mes; se entra en el primer punto posterior.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

HLP = "0xdfc24b077bc1425ad1dea75bcb6f8158e10df303"
LIST = "https://stats-data.hyperliquid.xyz/Mainnet/vaults"
API = "https://api.hyperliquid.xyz/info"
LEND_Y, LEND_M, FEE = 0.04, 0.0033, 0.10
SPLIT = pd.Timestamp("2025-09-01")
DAY = pd.Timedelta(days=1)


def post(body: dict):
    for i in range(8):
        try:
            req = urllib.request.Request(API, json.dumps(body).encode(), {"Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            err = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{body}: {err}")


def download(folder: Path) -> None:
    raw = folder / "fondos"
    raw.mkdir(parents=True, exist_ok=True)
    vaults = json.load(urllib.request.urlopen(LIST, timeout=60))
    keep = [HLP]
    for v in vaults:
        s = v["summary"]
        peak = max([float(x) for x in dict(v["pnls"])["allTime"]] or [0.0])
        if (s.get("relationship") or {}).get("type") == "normal" and peak >= 10_000:
            keep.append(s["vaultAddress"])
    todo = [a for a in keep if not (raw / f"{a}.json").exists()]
    print(f"{len(vaults)} fondos en la lista; {len(keep)} a bajar; faltan {len(todo)}", flush=True)
    bars = {}
    for t0 in range(1_640_995_200_000, int(time.time() * 1000), 4000 * 86_400_000):
        for c in post({"type": "candleSnapshot", "req": {"coin": "BTC", "interval": "1d", "startTime": t0,
                                                         "endTime": int(time.time() * 1000)}}):
            bars[c["t"]] = float(c["o"])
    (folder / "btc.json").write_text(json.dumps(bars))

    def one(k):
        i, a = k
        time.sleep(max(0.0, start + i * 1.05 - time.time()))  # 20 de peso cada una: < 1.200 por minuto
        d = post({"type": "vaultDetails", "vaultAddress": a})
        if d:
            (raw / f"{a}.json").write_text(json.dumps({k: d[k] for k in ("name", "isClosed", "portfolio", "allowDeposits")}))
        return bool(d)

    start = time.time()
    with ThreadPoolExecutor(6) as ex:
        ok = list(ex.map(one, enumerate(todo)))
    print("bajados", sum(ok), "· sin datos", len(ok) - sum(ok))


def load(path: Path) -> pd.DataFrame:
    p = dict(json.loads(path.read_text())["portfolio"])["allTime"]
    av = pd.Series({t: float(x) for t, x in p["accountValueHistory"]})
    pnl = pd.Series({t: float(x) for t, x in p["pnlHistory"]})
    d = pd.DataFrame({"av": av, "pnl": pnl}).dropna().sort_index()
    d.index = pd.to_datetime(d.index, unit="ms")
    dp = d.pnl.diff()
    base = d.av.shift() + 0.5 * (d.av.diff() - dp)
    d["r"] = (dp / base.where(base > 100)).clip(-1, 3)
    return d


def tstat(x) -> float:
    x = np.asarray(x, float)
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x)))


def drawdown(r) -> float:
    c = np.r_[1.0, np.cumprod(1 + np.asarray(r, float))]
    return float((c / np.maximum.accumulate(c) - 1).min())


def btc_px(folder: Path) -> pd.Series:
    s = pd.Series({int(k): v for k, v in json.loads((folder / "btc.json").read_text()).items()}).sort_index()
    s.index = pd.to_datetime(s.index, unit="ms")
    return s


def hlp(folder: Path, btc: pd.Series) -> None:
    d = load(folder / "fondos" / f"{HLP}.json")
    end = d.index[-1]
    print("== hlp-deposito · tramos de", round(float(d.index.to_series().diff().dt.days.median()), 1), "días")
    for name, a, b in (("todo", d.index[0], end), ("24 meses", end - 730 * DAY, end), ("año 1", end - 730 * DAY, end - 365 * DAY),
                       ("año 2", end - 365 * DAY, end)):
        x = d[(d.index > a) & (d.index <= b)].r.dropna()
        span = (x.index[-1] - d.index[d.index.get_loc(x.index[0]) - 1]) / DAY
        gap = d.index.to_series().diff().loc[x.index] / DAY
        ex = x - LEND_Y * gap / 365
        cut = x.sort_values(ascending=False).iloc[int(np.ceil(len(x) * 0.05)):]
        m = (np.log(btc.asof(x.index[-1])) - np.log(btc.asof(x.index[0])))
        rb = pd.Series([btc.asof(t) / btc.asof(t - gap[t] * DAY) - 1 for t in x.index], x.index)
        print(f"{name:9s} n={len(x)} anual {((1 + x).prod() ** (365 / span) - 1) * 100:+.1f} % · t exceso {tstat(ex):+.2f} · peor tramo "
              f"{x.min() * 100:+.2f} % · caída {drawdown(x) * 100:.2f} % · sin 5 % mejor {((1 + cut).prod() ** (365 / span) - 1) * 100:+.1f} % "
              f"· corr BTC {x.corr(rb):+.2f} (BTC {m * 100:+.0f} % log)")


def follow(folder: Path, btc: pd.Series) -> pd.DataFrame:
    fs = {p.stem: load(p) for p in (folder / "fondos").glob("*.json") if p.stem != HLP}
    rows = []
    for t in pd.date_range("2024-07-01", "2026-11-01", freq="MS"):
        for a, d in fs.items():
            past, fut = d[d.index <= t], d[d.index > t]
            if len(past) < 5 or len(fut) < 2 or t - past.index[-1] > 21 * DAY or t - past.index[0] < 90 * DAY:
                continue
            if past.pnl.iloc[-1] < 20_000 or past.av.iloc[-1] < 50_000:
                continue
            x = past[past.index > t - 90 * DAY].r.dropna()
            if len(x) < 4 or x.std() == 0:
                continue
            j = int(np.argmax(fut.index >= t + 30 * DAY)) if (fut.index >= t + 30 * DAY).any() else len(fut) - 1
            if j == 0:
                continue
            seg = fut.r.iloc[1:j + 1].fillna(0)
            g = float((1 + seg).prod() - 1)
            rows.append((t, a, x.mean() / x.std(), g - FEE * max(g, 0), (fut.index[j] - fut.index[0]) / DAY,
                         btc.asof(fut.index[j]) / btc.asof(fut.index[0]) - 1))
    return pd.DataFrame(rows, columns=["t", "a", "score", "net", "days", "btc"])


def report(folder: Path) -> None:
    btc = btc_px(folder)
    hlp(folder, btc)
    c = follow(folder, btc)
    top = c.sort_values("score", ascending=False).groupby("t").head(10)
    print("== fondos-hl-seguir · elegibles por mes:", c.groupby("t").size().describe()[["min", "50%", "max"]].to_dict(),
          "· fondos distintos", c.a.nunique(), "· elegidos", top.a.nunique(), "· días por caso (mediana)", round(top.days.median(), 1))
    m = pd.DataFrame({"top": top.groupby("t").net.mean(), "todos": c.groupby("t").net.mean(), "btc": top.groupby("t").btc.mean()})
    for name, x in (("todo", m), ("hasta 08-2025", m[m.index < SPLIT]), ("desde 09-2025", m[m.index >= SPLIT]), ("últimos 12", m.iloc[-12:])):
        print(f"{name:14s} meses {len(x)} · 10 mejores {x.top.mean() * 100:+.2f} %/mes (t exceso {tstat(x.top - LEND_M):+.2f}, mediana "
              f"{x.top.median() * 100:+.2f}) · todos {x.todos.mean() * 100:+.2f} · diferencia {(x.top - x.todos).mean() * 100:+.2f} "
              f"(t {tstat(x.top - x.todos):+.2f})")
    print(f"caída máxima {drawdown(m.top) * 100:.1f} % · peor mes {m.top.min() * 100:+.1f} %")
    s = top.net.sort_values(ascending=False)
    print(f"casos {len(s)} · ganan {(s > 0).mean() * 100:.0f} % · sin el 2 % mejor {s.iloc[int(np.ceil(len(s) * .02)):].mean() * 100:+.2f} % · "
          f"peores {np.round(s.iloc[-5:].to_numpy() * 100, 1)}")
    X = np.c_[np.ones(len(m)), m.btc]
    y = (m.top - LEND_M).to_numpy()
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ b
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * (e @ e) / (len(y) - 2))
    print(f"frente a BTC: beta {b[1]:+.2f} (t {b[1] / se[1]:+.2f}) · alfa {b[0] * 100:+.2f} %/mes (t {b[0] / se[0]:+.2f})")
    rk = c.groupby("t")[["score", "net"]].apply(lambda g: g.score.rank().corr(g.net.rank()) if len(g) >= 8 else np.nan).dropna()
    print(f"informativo: correlación de rangos historial-futuro {rk.mean():+.3f} (t {tstat(rk):+.2f}, {len(rk)} meses)")


if __name__ == "__main__":
    folder = Path(sys.argv[2])
    download(folder) if sys.argv[1] == "bajar" else report(folder)
