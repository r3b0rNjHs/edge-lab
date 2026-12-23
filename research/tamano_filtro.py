"""Tamaño de la moneda como filtro de los cortos tras euforia (idea tamano-filtro-historia, regla fijada el 23-12-2026).

Uso:  python research/tamano_filtro.py COREA.csv COINBASE.csv [--cache carpeta]

Los CSV son los sucesos_sub.csv de research/prima_corea.py y research/prima_coinbase.py. Tamaño = volumen medio diario
en USDT del perpetuo de Binance en los 30 días previos (archivo público data.binance.vision, velas diarias).
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, _csv_from_zip  # noqa: E402

STOP = 0.30


def month_daily(http: httpx.Client, cache: Path, sym: str, ym: str) -> pd.DataFrame | None:
    f = cache / f"{sym}_{ym}.csv"
    if f.exists():
        d = pd.read_csv(f)
        return d if len(d) else None
    b = http.get(f"{BV}/monthly/klines/{sym}/1d/{sym}-1d-{ym}.zip")
    if b.status_code != 200:
        pd.DataFrame().to_csv(f, index=False)
        return None
    k = _csv_from_zip(b.content)
    t = pd.to_numeric(k.iloc[:, 0])
    d = pd.DataFrame({"t": t.where(t < 1e14, t // 1000) / 1000, "qv": pd.to_numeric(k.iloc[:, 7])})
    d.to_csv(f, index=False)
    return d


def volume_before(http, cache, coin: str, t: float) -> float | None:
    end = pd.Timestamp(t, unit="s")
    months = sorted({(end - pd.Timedelta(days=d)).strftime("%Y-%m") for d in (1, 31)})
    for sym in (f"{coin}USDT", f"1000{coin}USDT"):
        parts = [x for x in (month_daily(http, cache, sym, m) for m in months) if x is not None]
        if not parts:
            continue
        d = pd.concat(parts)
        d = d[(d.t < t) & (d.t >= t - 30 * 86400)]
        if len(d) >= 10:
            return float(d.qv.mean())
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corea", type=Path)
    ap.add_argument("coinbase", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/tamano"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    ok = True
    with httpx.Client(timeout=60) as http:
        for lab, f, col in (("Corea, corto 72 h", a.corea, "r72"), ("Coinbase, corto 24 h", a.coinbase, "r24")):
            d = pd.read_csv(f)
            with ThreadPoolExecutor(8) as ex:
                d["vol"] = list(ex.map(lambda r: volume_before(http, a.cache, r[0], r[1]), zip(d.coin, d.t)))
            d = d.dropna(subset=["vol", col])
            d["short"] = -d[col]
            med = d.vol.median()
            print(f"\n== {lab}: {len(d)} sucesos con volumen · mediana {med / 1e6:.1f} M$ al día")
            res = {}
            for g, x in (("pequeña", d[d.vol < med]), ("grande", d[d.vol >= med])):
                capped = x.short.clip(lower=-STOP)
                worst = x.nsmallest(1, "short").iloc[0]
                res[g] = (x.short.mean(), x.short.min())
                print(f"  mitad {g}: n {len(x)} · media {x.short.mean():+.2%} · gana {(x.short > 0).mean():.0%} · peor {worst.short:+.1%} "
                      f"({worst.coin}) · con tope del 30 % {capped.mean():+.2%}")
            ok = ok and res["grande"][0] > res["pequeña"][0] and res["grande"][1] > res["pequeña"][1]
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")
    print("(El tope del 30 % es optimista: con solo el precio final no se ve si el stop habría saltado antes y luego volvió.)")


if __name__ == "__main__":
    main()
