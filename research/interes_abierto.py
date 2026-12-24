"""Interés abierto en los días de golpe (idea `interes-abierto-golpe`, regla en research/ideas.json, fijada antes).

A: la moneda cae ≥ 10 % más que BTC y desaparece ≥ 15 % de los contratos (ventas forzadas) → largo 72 h.
B: la moneda sube ≥ 15 % más que BTC y aparece ≥ 30 % más de contratos (euforia apalancada) → corto 72 h.
Las dos cubiertas con BTC, con funding real, y comparadas con golpes iguales sin ese cambio de contratos.

Uso: python research/interes_abierto.py bajar   (velas, interés abierto de los días de golpe y funding, con caché)
     python research/interes_abierto.py         (el estudio)
"""
from __future__ import annotations

import io
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, KCOLS, _csv_from_zip, binance_symbols  # noqa: E402
from posicion_minorista import OUT, fetch_funding, get, months_of, pmap  # noqa: E402

C = Path("/tmp/externos/interes")
M0, M1 = "2021-11", "2026-11"
D0, D1 = pd.Timestamp("2022-01-01", tz="UTC"), pd.Timestamp("2026-11-26", tz="UTC")  # caben 72 h
HALF, LAST12 = pd.Timestamp("2024-07-01", tz="UTC"), pd.Timestamp("2025-12-01", tz="UTC")
MIN_VOL, HOLD, COST = 10e6, 3, 0.004
DAY = pd.Timedelta(days=1)


def fetch_klines(sym: str) -> pd.DataFrame | None:
    parts = [_csv_from_zip(b).set_axis(KCOLS, axis=1) for m in months_of("klines", sym) if M0 <= m <= M1
             if (b := get(f"{BV}/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip"))]
    if not parts:
        return None
    d = pd.concat(parts)
    t = pd.to_numeric(d.open_time)
    d.index = pd.to_datetime(t.where(t < 1e14, t // 1000), unit="ms", utc=True)
    d = d[["open", "high", "low", "close", "quote_volume"]].astype(float)
    return d[~d.index.duplicated()].sort_index().assign(sym=sym)


def fetch_oi(job: tuple[str, pd.Timestamp]) -> tuple:
    sym, day = job
    b = get(f"{BV}/daily/metrics/{sym}/{sym}-metrics-{day:%Y-%m-%d}.zip")
    if not b:
        return sym, day, np.nan, np.nan
    z = zipfile.ZipFile(io.BytesIO(b))
    d = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), usecols=["create_time", "sum_open_interest"])
    d["t"] = pd.to_datetime(d.create_time, utc=True)  # los archivos recientes vienen desordenados
    d = d[(d.t >= day) & (d.t <= day + pd.Timedelta(hours=23)) & (d.sum_open_interest > 0)].sort_values("t")
    # sin dato cerca de los dos extremos del día no se sabe el cambio
    if d.empty or d.t.iloc[0] > day + pd.Timedelta(hours=1) or d.t.iloc[-1] < day + pd.Timedelta(hours=22):
        return sym, day, np.nan, np.nan
    return sym, day, d.sum_open_interest.iloc[0], d.sum_open_interest.iloc[-1]


def _oi(jobs: list) -> list:
    return pmap(fetch_oi, jobs, 16)


def shocks(k: pd.DataFrame) -> pd.DataFrame:
    """Días con golpe de precio frente a BTC, con volumen y antigüedad suficientes hasta el día anterior."""
    k = k.sort_values("sym", kind="stable").copy()
    g = k.groupby("sym")
    k["ma"] = g.quote_volume.transform(lambda v: v.rolling(30, min_periods=30).mean().shift(1))
    k["r"] = k.close / k.open - 1
    k["x"] = k.r - k.index.map(k[k.sym == "BTCUSDT"].r)
    s = k[(k.ma >= MIN_VOL) & (k.quote_volume > 0) & (k.index >= D0) & (k.index <= D1) & (k.sym != "BTCUSDT")]
    s = s[(s.x <= -0.10) | (s.x >= 0.15)]
    return s.rename_axis("d").reset_index()[["d", "sym", "x", "ma"]]


def download() -> None:
    C.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if not (C / "k.pkl").exists():
        syms = [s for s in binance_symbols() if s.endswith("USDT") and s not in OUT and s.isascii()]
        pd.concat([x for x in pmap(fetch_klines, syms) if x is not None]).to_pickle(C / "k.pkl")
    s = shocks(pd.read_pickle(C / "k.pkl"))
    print(f"velas listas ({time.time() - t0:.0f} s); {len(s)} golpes, {s.sym.nunique()} monedas", flush=True)
    if not (C / "oi.pkl").exists():
        jobs = list(zip(s.sym, s.d))
        with ProcessPoolExecutor(3) as ex:
            rows = [r for part in ex.map(_oi, [jobs[i::3] for i in range(3)]) for r in part]
        pd.DataFrame(rows, columns=["sym", "d", "oi0", "oi1"]).to_pickle(C / "oi.pkl")
        print(f"interés abierto listo ({time.time() - t0:.0f} s)", flush=True)
    if not (C / "f.pkl").exists():
        jobs = {(a, x.strftime("%Y-%m")) for a, d in zip(s.sym, s.d) for x in (d + DAY, d + (HOLD + 1) * DAY)}
        pd.concat([x for x in pmap(fetch_funding, sorted(jobs)) if x is not None]).to_pickle(C / "f.pkl")
        print(f"funding listo ({time.time() - t0:.0f} s)", flush=True)


def outcomes(e: pd.DataFrame, k: pd.DataFrame, f: pd.DataFrame, side: int, hold: int = HOLD) -> pd.DataFrame:
    """Resultado bruto de cada suceso (moneda + BTC + funding) entrando en la apertura del día siguiente."""
    by = {s: g for s, g in k.groupby("sym")}
    fb = {s: g.drop_duplicates("t").set_index("t").rate.sort_index() for s, g in f.groupby("sym")}
    btc, rows, last = by["BTCUSDT"], [], {}
    for d, sym in e.sort_values("d")[["d", "sym"]].itertuples(index=False):
        if sym in last and d < last[sym] + HOLD * DAY:
            continue
        a, b = d + DAY, d + (hold + 1) * DAY
        w = by[sym]
        w = w[(w.index >= a) & (w.index < b) & (w.quote_volume > 0)]  # retirada: velas congeladas sin volumen
        if w.empty or w.index[0] != a or b not in btc.index:
            continue
        last[sym] = d
        p0 = w.open.iloc[0]
        coin = side * (w.close.iloc[-1] / p0 - 1)
        worst = side * ((w.low.min() if side > 0 else w.high.max()) / p0 - 1)
        r = fb.get(sym, pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC")))
        fund = -side * r[(r.index > a) & (r.index <= b)].sum()
        if worst <= -0.95:
            coin, fund = -1.0, 0.0
        hedge = -side * (btc.open[b] / btc.open[a] - 1)
        rows.append((d, sym, coin, hedge, fund, coin + hedge + fund, worst <= -0.95))
    return pd.DataFrame(rows, columns=["d", "sym", "coin", "hedge", "fund", "gross", "liq"])


def tstat(x: pd.Series) -> float:
    return x.mean() / x.std() * np.sqrt(len(x)) if len(x) > 2 else np.nan


def report(name: str, o: pd.DataFrame) -> dict[str, float]:
    day = o.groupby("d").gross.mean()
    x = day - COST
    print(f"\n== {name}: {len(o)} sucesos, {len(day)} días, {o.sym.nunique()} monedas, {o.liq.sum()} liquidados · "
          f"moneda {o.coin.mean():+.2%} BTC {o.hedge.mean():+.2%} funding {o.fund.mean():+.2%} · por suceso, neto "
          f"{o.gross.mean() - COST:+.2%} (mediana {o.gross.median() - COST:+.2%})")
    res = {}
    for lab, sel in (("total", x.index >= D0), ("mitad 1", x.index < HALF), ("mitad 2", x.index >= HALF),
                     ("últ. 12 m", x.index >= LAST12)):
        v = x[sel]
        res[lab] = v.mean()
        print(f"  {lab:10s} días {len(v):4d}  ×1 {v.mean():+.2%} (t {tstat(v):+.2f}, mediana {v.median():+.2%})  ×2 {v.mean() - COST:+.2%}")
    s = x.sort_values()
    print(f"  sin los 10 mejores días {s[:-10].mean():+.2%} · sin los 10 peores {s[10:].mean():+.2%} · peor día {s.iloc[0]:+.1%}")
    print("  por años", {int(y): f"{v:+.2%}" for y, v in x.groupby(x.index.year).mean().items()})
    return res


def study() -> None:
    k, oi, f = (pd.read_pickle(C / n) for n in ("k.pkl", "oi.pkl", "f.pkl"))
    s = shocks(k).merge(oi, on=["sym", "d"])
    s["oi"] = s.oi1 / s.oi0 - 1
    print(f"{len(s)} golpes, {s.oi.notna().mean():.1%} con interés abierto")
    print("sin dato por año:", s.oi.isna().groupby(s.d.dt.year).mean().round(3).to_dict())
    down, up = s[s.x <= -0.10], s[s.x >= 0.15]
    groups = {"A venta forzada → largo": (down[down.oi <= -0.15], 1), "control A (contratos ≥ 0)": (down[down.oi >= 0], 1),
              "B euforia apalancada → corto": (up[up.oi >= 0.30], -1), "control B (contratos ≤ +10 %)": (up[up.oi <= 0.10], -1)}
    for hold in (HOLD, 1):
        print(f"\n######## {hold * 24} h {'(la regla)' if hold == HOLD else '(solo informativo)'}")
        for name, (e, side) in groups.items():
            print(f"\n[{name}] golpe medio {e.x.mean():+.1%}, contratos {e.oi.mean():+.1%}", end="")
            report(name, outcomes(e, k, f, side, hold))


if __name__ == "__main__":
    download() if sys.argv[1:2] == ["bajar"] else study()
