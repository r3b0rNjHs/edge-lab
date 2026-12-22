"""Euforia coreana medida por volumen (idea corea-volumen-euforia, regla fijada el 22-12-2026 antes de bajar datos).

Uso:  python research/corea_volumen.py [--cache carpeta]

Mercados KRW de Upbit con perpetuo USDT en Binance, 2022-01 → 2026-11. Cuota = importe del día (UTC) en Upbit / importe del
día en el perpetuo de Binance. Suceso: cuota ≥ 3 × su mediana de 30 días, moneda ≥ +10 % ese día y ≥ 10.000 M KRW en Upbit;
uno por moneda cada 7 días. Corto de 72 h desde las 01:00 UTC siguientes, con funding real, costes 13 / 26 pb.
Control: igual, pero con la cuota < 1,5 × su mediana (la moneda sube sin que Corea se caliente).
Limitación: solo monedas que Upbit lista hoy.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from externos import BV, CACHE, binance_funding, binance_klines, binance_symbols  # noqa: E402

from edge_lab.leadlag import base_of  # noqa: E402

UP = "https://api.upbit.com/v1"
START, END, LAST = "2022-01-01", "2026-11-30", "2026-11-26"  # LAST: último día de suceso (caben las 72 h)
SPLIT = pd.Timestamp("2024-07-01", tz="UTC")
MULT, CTRL, RISE, MIN_KRW, GAP = 3.0, 1.5, 0.10, 10e9, pd.Timedelta(days=7)
C1, C2 = 0.0013, 0.0026
STABLES = {"USDT", "USDC", "USDS", "USDE", "DAI", "TUSD", "FDUSD", "USD1", "PYUSD", "BTC"}
HOUR, DAY = pd.Timedelta(hours=1), pd.Timedelta(days=1)
_lock, _next = threading.Lock(), [0.0]


def upbit_get(c: httpx.Client, path: str, **params):
    """Upbit admite 10 velas/s: se reparten a 8/s entre los hilos."""
    for k in range(6):
        with _lock:
            wait = max(0.0, _next[0] - time.time())
            _next[0] = max(time.time(), _next[0]) + 0.125
        time.sleep(wait)
        r = c.get(UP + path, params=params)
        if r.status_code == 429:
            time.sleep(1 + k)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Upbit: demasiadas peticiones")


def upbit_daily(c: httpx.Client, cache: Path, coin: str) -> pd.Series:
    """Importe en KRW por día UTC."""
    f = cache / f"up_{coin}.json"
    if f.exists():
        rows = json.loads(f.read_text())
    else:
        rows, to = {}, "2026-12-01T00:00:00Z"
        while True:
            d = upbit_get(c, "/candles/days", market=f"KRW-{coin}", count=200, to=to)
            for x in d:
                rows[x["candle_date_time_utc"][:10]] = x["candle_acc_trade_price"]
            if len(d) < 200 or d[-1]["candle_date_time_utc"][:10] < "2021-11-15":
                break
            to = d[-1]["candle_date_time_utc"] + "Z"
        f.write_text(json.dumps(rows))
    s = pd.Series(rows, dtype=float)
    s.index = pd.to_datetime(s.index, utc=True)
    return s.sort_index()


def prefetch(urls: list[str]) -> None:
    """Llena la caché de externos.py con conexiones reutilizadas (mucho más rápido que una por archivo)."""
    CACHE.mkdir(parents=True, exist_ok=True)

    def one(u: str) -> None:
        f = CACHE / re.sub(r"[^A-Za-z0-9._-]", "_", u.split("://", 1)[1])
        if f.exists():
            return
        for k in range(4):
            try:
                r = c.get(u)
                if r.status_code == 404:
                    f.write_bytes(b"")
                    return
                r.raise_for_status()
                f.write_bytes(r.content)
                return
            except httpx.HTTPError:
                time.sleep(1 + k)
        raise RuntimeError(u)

    with httpx.Client(timeout=60, limits=httpx.Limits(max_connections=24, max_keepalive_connections=24)) as c, \
            ThreadPoolExecutor(24) as ex:
        list(ex.map(one, urls))


def tstat(x: pd.Series, day: pd.Series) -> float:
    s = x.groupby(day).mean()
    return float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))) if len(s) > 2 else float("nan")


def events(coin: str, sym: str, up: pd.Series) -> list[dict]:
    k = binance_klines(sym, "1h", "2021-12-01", END)
    if k.empty or up.empty:
        return []
    k = k[k.volume > 0]
    g = k.groupby(k.index.floor("D"))
    d = pd.DataFrame({"usd": g.quote_volume.sum(), "open": g.open.first(), "close": g.close.last(), "h": g.size()})
    d = d[d.h == 24].join(up.rename("krw"), how="inner")
    d = d.reindex(pd.date_range(d.index.min(), d.index.max(), freq="D")) if len(d) else d
    if d.empty:
        return []
    d["share"] = d.krw / d.usd
    d["mult"] = d.share / d.share.shift(1).rolling(30, min_periods=20).median()
    d["rise"] = d.close / d.open - 1
    ok = d[(d.rise >= RISE) & (d.krw >= MIN_KRW) & (d.index >= pd.Timestamp(START, tz="UTC"))
           & (d.index <= pd.Timestamp(LAST, tz="UTC"))]
    out, last = [], {}
    for t, r in ok.iterrows():
        kind = "suceso" if r.mult >= MULT else "control" if r.mult < CTRL else None
        if kind is None or (kind in last and t - last[kind] < GAP):
            continue
        a, b = t + DAY + HOUR, t + 4 * DAY + HOUR
        if a not in k.index or b not in k.index:
            continue
        last[kind] = t
        out.append({"coin": coin, "sym": sym, "kind": kind, "t": t, "a": a, "b": b, "mult": r.mult, "rise": r.rise,
                    "r72": k.at[b, "open"] / k.at[a, "open"] - 1,
                    "r24": k.at[a + DAY, "open"] / k.at[a, "open"] - 1 if a + DAY in k.index else np.nan})
    return out


def line(lab: str, d: pd.DataFrame, x: pd.Series) -> str:
    if not len(d):
        return f"  {lab:<26} n 0"
    return (f"  {lab:<26} n {len(d):>4} · ×1 {x.mean() - C1:+.2%} · ×2 {x.mean() - C2:+.2%} · mediana "
            f"{x.median() - C1:+.2%} · t {tstat(x - C1, d.t):+.2f} · peor {x.min() - C1:+.0%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/corea_volumen"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    bn: dict[str, str] = {}
    for s in binance_symbols():
        if s.endswith("USDT") and "_" not in s:
            bn.setdefault(base_of(s), s)
    months = [str(p) for p in pd.period_range("2021-12", "2026-11", freq="M")]
    with httpx.Client(timeout=30) as c:
        krw = {m["market"][4:] for m in upbit_get(c, "/market/all") if m["market"].startswith("KRW-")}
        coins = sorted(x for x in krw if x in bn and x not in STABLES)
        print(f"Monedas en Upbit (KRW) y en los perpetuos de Binance: {len(coins)}", flush=True)
        urls = [f"{BV}/monthly/klines/{s}/1h/{s}-1h-{m}.zip" for s in [bn[x] for x in coins] + ["BTCUSDT"] for m in months]
        with ThreadPoolExecutor(1) as bg:
            job = bg.submit(prefetch, urls)
            with ThreadPoolExecutor(6) as ex:
                up = dict(zip(coins, ex.map(lambda x: upbit_daily(c, cache, x), coins)))
            job.result()
    d = pd.DataFrame([e for x in coins for e in events(x, bn[x], up[x])]).sort_values("t").reset_index(drop=True)
    fm = {(r.sym, str(p)) for r in d.itertuples() for p in pd.period_range(r.a.tz_localize(None), r.b.tz_localize(None), freq="M")}
    prefetch([f"{BV}/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip" for s, m in fm])
    fund, nofund = [], 0
    for r in d.itertuples():
        f = binance_funding(r.sym, r.a.strftime("%Y-%m-%d"), r.b.strftime("%Y-%m-%d"))
        f = f[(f.index > r.a) & (f.index <= r.b)] if len(f) else f
        nofund += not len(f)
        fund.append(f.rate.sum() if len(f) else 0.0)
    d["fund"] = fund
    btc = binance_klines("BTCUSDT", "1h", "2021-12-01", END).open
    d["btc"] = [btc[r.b] / btc[r.a] - 1 for r in d.itertuples()]
    d["x"] = -d.r72 + d.fund  # el corto cobra el funding positivo
    d.to_csv(cache / "sucesos.csv", index=False)
    print(f"Sucesos sin archivo de funding (cuentan como 0): {nofund} de {len(d)}")
    ev, ct = d[d.kind == "suceso"], d[d.kind == "control"]
    ok = True
    for lab, e, c0 in (("total", ev, ct), ("mitad 1 (→ 2024-06)", ev[ev.t < SPLIT], ct[ct.t < SPLIT]),
                       ("mitad 2 (2024-07 →)", ev[ev.t >= SPLIT], ct[ct.t >= SPLIT])):
        print(f"\n== {lab}: {e.coin.nunique()} monedas, {e.t.nunique()} días")
        print(line("SUCESO, corto 72 h", e, e.x))
        print(line("CONTROL, corto 72 h", c0, c0.x))
        print(line("informativo: con BTC", e, e.x + e.btc))
        print(line("informativo: control BTC", c0, c0.x + c0.btc))
        print(line("informativo: 24 h (sin f.)", e.dropna(subset=["r24"]), -e.r24.dropna()))
        if lab != "total":
            ok &= len(e) >= 40 and e.x.mean() > C2 and e.x.mean() > c0.x.mean()
    x = ev.x - C1
    trim = x.sort_values().iloc[:-10].mean()
    print(f"\nSin los 10 mejores: {trim:+.2%} · funding medio {ev.fund.mean():+.2%} · múltiplo mediano {ev.mult.median():.1f}")
    print("Por año:")
    for y, e in ev.groupby(ev.t.dt.year):
        print(line(str(y), e, e.x))
    ok = bool(ok and x.median() > 0 and tstat(x, ev.t) >= 2 and trim > 0)
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
