"""¿El dinero que entra en cripto anticipa a BTC? (ideas stablecoins-dinero-nuevo y prima-coinbase-btc, RESULTS §153)

Uso:  python research/dinero_nuevo.py [--cache carpeta]

Regla en research/ideas.json, fijada el 28-12-2026 antes de cruzar la señal con precios. Cada lunes a las 00:00 UTC:
largo en el perpetuo de BTC si la señal supera su mediana de las 52 semanas anteriores, corto si no.
A) señal = cambio en 7 días de USDT + USDC en circulación (DefiLlama). B) señal = prima media de 7 días de BTC en
Coinbase frente a Binance, corregida por el precio de USDT en dólares. Coste 13 pb por lado y funding real.
"""
from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
from externos import BV, CACHE, KCOLS, _cached, _csv_from_zip, _months_and_days, binance_funding, binance_klines

COST, WARM, H = 0.0013, 52, pd.Timedelta(hours=1)
CB = "https://api.exchange.coinbase.com/products"
SPOT = "https://data.binance.vision/data/spot"


def supply(cache: Path) -> pd.Series:
    """USDT + USDC en circulación, por día UTC (la fecha es la del día que mide)."""
    tot = None
    for i in (1, 2):
        f = cache / f"llama_stable_{i}.json"
        if not f.exists():
            r = httpx.get(f"https://stablecoins.llama.fi/stablecoincharts/all?stablecoin={i}", timeout=60)
            r.raise_for_status()
            f.write_text(r.text)
        s = pd.Series({pd.Timestamp(int(x["date"]), unit="s", tz="UTC"): x["totalCirculating"]["peggedUSD"] for x in json.loads(f.read_text())})
        tot = s if tot is None else tot.add(s, fill_value=0)
    return tot.sort_index()


def coinbase_1h(prod: str, start: str, end: str, cache: Path) -> pd.Series:
    """Cierres de vela de 1 h de Coinbase (300 por petición, 3 a la vez), índice = apertura."""
    f = cache / f"cb_{prod}_1h_{start}_{end}.csv"
    if not f.exists():
        def one(a: pd.Timestamp) -> list:
            q = dict(granularity=3600, start=a.isoformat(), end=(a + 299 * H).isoformat())
            for i in range(8):
                r = httpx.get(f"{CB}/{prod}/candles", params=q, timeout=30)
                if r.status_code == 200:
                    return r.json()
                time.sleep(0.5 * (i + 1))
            raise RuntimeError(f"{prod} {a}: {r.status_code}")
        starts = pd.date_range(start, end, freq="300h", tz="UTC")
        with ThreadPoolExecutor(3) as ex:
            rows = [x for y in ex.map(one, starts) for x in y]
        pd.DataFrame(rows).iloc[:, [0, 4]].set_axis(["t", "c"], axis=1).drop_duplicates("t").sort_values("t").to_csv(f, index=False)
    d = pd.read_csv(f)
    return pd.Series(d.c.to_numpy(float), index=pd.to_datetime(d.t, unit="s", utc=True))


def binance_spot_1h(sym: str, start: str, end: str, cache: Path) -> pd.Series:
    now = pd.Timestamp.now("UTC").strftime("%Y-%m")
    urls = [f"{SPOT}/monthly/klines/{sym}/1h/{sym}-1h-{m:%Y-%m}.zip" for m in pd.date_range(start, end, freq="MS") if f"{m:%Y-%m}" < now]
    urls += [f"{SPOT}/daily/klines/{sym}/1h/{sym}-1h-{d:%Y-%m-%d}.zip" for d in pd.date_range(now + "-01", end)]
    with ThreadPoolExecutor(6) as ex:
        parts = [_csv_from_zip(x).set_axis(KCOLS, axis=1) for x in ex.map(lambda u: _cached(u, cache), urls) if x]
    d = pd.concat(parts)
    t = pd.to_numeric(d.open_time)
    t = t.where(t < 1e14, t // 1000)
    return pd.Series(pd.to_numeric(d.close).to_numpy(), index=pd.to_datetime(t.to_numpy(), unit="ms", utc=True)).sort_index()


def prefetch(syms: tuple[str, ...], start: str, end: str, cache: Path) -> None:
    """Baja a la vez los archivos de velas diarias y funding que luego lee `weekly` de la caché."""
    months, days = _months_and_days(start, end)
    urls = [u for s in syms for u in (
        *(f"{BV}/monthly/klines/{s}/1d/{s}-1d-{m}.zip" for m in months), *(f"{BV}/daily/klines/{s}/1d/{s}-1d-{d}.zip" for d in days),
        *(f"{BV}/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip" for m in months))]
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(lambda u: _cached(u, cache), urls))


def weekly(sym: str, start: str, end: str, cache: Path) -> pd.DataFrame:
    """Por lunes 00:00 UTC: rendimiento del perpetuo hasta el lunes siguiente y funding que paga un largo."""
    o = binance_klines(sym, "1d", start, end, cache).open
    o = o[o.index.day_of_week == 0]
    f = binance_funding(sym, start, end, cache).rate
    f.index = f.index.round("1h")
    last_f = f.index.max()
    fut = [f[(f.index > a) & (f.index <= b)].sum() if a < last_f else np.nan for a, b in zip(o.index[:-1], o.index[1:])]
    d = pd.DataFrame({"r": o.to_numpy()[1:] / o.to_numpy()[:-1] - 1, "f": fut}, index=o.index[:-1])
    ok = (np.diff(o.index) == np.timedelta64(7, "D"))
    print(f"{sym}: {len(d)} semanas, {(~ok).sum()} con hueco, {d.f.isna().sum()} sin funding (mes en curso: cuenta como 0)")
    return d[ok].fillna({"f": 0.0})


def position(sig: pd.Series) -> pd.Series:
    """+1 si la señal supera la mediana de las 52 semanas anteriores (sin la actual), −1 si no."""
    med = sig.shift(1).rolling(WARM).median()
    return pd.Series(np.where(sig > med, 1.0, -1.0), index=sig.index)[med.notna()]


def pnl(pos: np.ndarray, r: np.ndarray, f: np.ndarray, mult: float = 1.0) -> np.ndarray:
    return pos * (r - f) - COST * mult * np.abs(np.diff(pos, prepend=0.0))


def tstat(x: np.ndarray) -> float:
    return x.mean() / x.std(ddof=1) * len(x) ** 0.5


def study(name: str, sig: pd.Series, px: dict[str, pd.DataFrame]) -> None:
    print(f"\n=== {name}")
    for sym, lag in (("BTCUSDT", 0), ("BTCUSDT", 1), ("ETHUSDT", 0)):
        d = px[sym].join(position(sig.shift(lag).dropna()).rename("pos"), how="inner")
        p, r, f = d.pos.to_numpy(), d.r.to_numpy(), d.f.to_numpy()
        n, h = len(d), len(d) // 2
        x1, x2, lo = pnl(p, r, f), pnl(p, r, f, 2), pnl(np.ones(n), r, f)
        up = p > 0
        print(f"{sym} retraso {lag} sem · {n} semanas ({d.index[0]:%F} a {d.index[-1]:%F}), largo {up.mean():.0%}, cambios {int((np.diff(p) != 0).sum())}")
        for lab, x in (("neta ×1", x1), ("neta ×2", x2), ("siempre largo", lo)):
            print(f"  {lab:14s} media {x.mean():+.3%} t {tstat(x):+.2f} · mitades {x[:h].mean():+.3%} / {x[h:].mean():+.3%} · últimas 52 {x[-52:].mean():+.3%} · mediana {np.median(x):+.3%} · acierto {(x > 0).mean():.0%}")
        print(f"  BTC/ETH tras señal alta {r[up].mean():+.3%} ({up.sum()}) · baja {r[~up].mean():+.3%} ({(~up).sum()}) · sin las 5 mejores semanas {np.sort(x1)[:-5].mean():+.3%}")
        if lag == 0:
            rng = np.random.default_rng(1)
            sh = np.array([pnl(np.roll(p, k), r, f).mean() for k in rng.integers(4, n - 4, 2000)])
            print(f"  mejor que el {(x1.mean() > sh).mean():.1%} de las señales desplazadas")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=CACHE)
    c = ap.parse_args().cache
    c.mkdir(parents=True, exist_ok=True)
    end = (pd.Timestamp.now("UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    prefetch(("BTCUSDT", "ETHUSDT"), "2020-01-01", end, c)
    px = {s: weekly(s, "2020-01-01", end, c) for s in ("BTCUSDT", "ETHUSDT")}
    mon = pd.date_range("2018-12-31", end, freq="W-MON", tz="UTC")

    s = supply(c)
    day = pd.Timedelta(days=1)
    a = (s.reindex(mon - day).to_numpy() / s.reindex(mon - 8 * day).to_numpy() - 1)
    study("A · stablecoins (USDT + USDC, 7 días)", pd.Series(a, index=mon).dropna(), px)

    cb, usdt = (coinbase_1h(p, "2021-06-01", end, c) for p in ("BTC-USD", "USDT-USD"))
    bn = binance_spot_1h("BTCUSDT", "2021-06-01", end, c)
    prem = np.log(cb / (bn * usdt)).dropna()
    print(f"\nprima: {len(prem)} horas, media {prem.mean() * 1e4:+.2f} pb, desviación {prem.std() * 1e4:.2f} pb")
    b = {m: prem[(prem.index >= m - 7 * day) & (prem.index < m)] for m in mon if m >= pd.Timestamp("2021-06-14", tz="UTC")}
    study("B · prima de BTC en Coinbase (7 días)", pd.Series({m: v.mean() for m, v in b.items() if len(v) >= 120}), px)


if __name__ == "__main__":
    main()
