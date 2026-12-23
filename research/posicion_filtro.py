"""Posición de los minoristas como filtro de los cortos tras euforia, con historia (idea posicion-filtro-historia, 23-12-2026).

Uso:  python research/posicion_filtro.py COREA.csv COINBASE.csv [--cache carpeta]

Los CSV son los sucesos_sub.csv de research/prima_corea.py y research/prima_coinbase.py. Dato: count_long_short_ratio
de Binance «metrics» del último dato de cada día UTC; cociente = día anterior al suceso / mediana de los 30 días previos.
"""
from __future__ import annotations

import argparse
import io
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV  # noqa: E402

http = httpx.Client(timeout=60, limits=httpx.Limits(max_connections=32, max_keepalive_connections=32))


def day_ratio(job: tuple[Path, str, pd.Timestamp]) -> tuple[str, pd.Timestamp, float]:
    cache, sym, day = job
    f = cache / f"{sym}_{day:%Y-%m-%d}.txt"
    if f.exists():
        return sym, day, float(f.read_text() or "nan")
    v = np.nan
    for i in range(4):
        try:
            r = http.get(f"{BV}/daily/metrics/{sym}/{sym}-metrics-{day:%Y-%m-%d}.zip")
            if r.status_code == 200:
                z = zipfile.ZipFile(io.BytesIO(r.content))
                d = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])))
                d["t"] = pd.to_datetime(d.create_time, utc=True)
                d = d[(d.count_long_short_ratio > 0)].sort_values("t")
                if len(d):
                    v = float(d.count_long_short_ratio.iloc[-1])
            break
        except (httpx.HTTPError, zipfile.BadZipFile, KeyError, ValueError):
            continue
    f.write_text("" if np.isnan(v) else repr(v))
    return sym, day, v


def welch_t(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corea", type=Path)
    ap.add_argument("coinbase", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/posicion_filtro"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    sets = []
    for lab, f, col in (("Corea, corto 72 h", a.corea, "r72"), ("Coinbase, corto 24 h", a.coinbase, "r24")):
        d = pd.read_csv(f).dropna(subset=[col])
        d["day"] = pd.to_datetime(d.t, unit="s", utc=True).dt.floor("D")
        d["short"] = -d[col]
        sets.append((lab, d))
    jobs = sorted({(a.cache, f"{c}USDT", day - pd.Timedelta(days=k)) for _, d in sets for c, day in zip(d.coin, d.day) for k in range(1, 32)})
    print(f"{len(jobs)} días de posiciones que leer", flush=True)
    with ThreadPoolExecutor(32) as ex:
        got = {(s, dd): v for s, dd, v in ex.map(day_ratio, jobs)}
    ok, hi_all, lo_all = True, [], []
    for lab, d in sets:
        q = []
        for c, day in zip(d.coin, d.day):
            prev = got.get((f"{c}USDT", day - pd.Timedelta(days=1)), np.nan)
            hist = [got.get((f"{c}USDT", day - pd.Timedelta(days=k)), np.nan) for k in range(2, 32)]
            hist = [x for x in hist if not np.isnan(x)]
            q.append(prev / np.median(hist) if len(hist) >= 15 and not np.isnan(prev) else np.nan)
        d = d.assign(q=q).dropna(subset=["q"])
        med = d.q.median()
        hi, lo = d[d.q >= med], d[d.q < med]
        print(f"\n== {lab}: {len(d)} sucesos con posiciones · mediana del cociente {med:.3f}")
        for g, x in (("muy largos (alto)", hi), ("poco largos (bajo)", lo)):
            print(f"  {g}: n {len(x)} · media {x.short.mean():+.2%} · gana {(x.short > 0).mean():.0%} · peor {x.short.min():+.1%} · "
                  f"con tope del 30 % {x.short.clip(lower=-0.3).mean():+.2%}")
        ok = ok and hi.short.mean() > lo.short.mean()
        hi_all += list(hi.short)
        lo_all += list(lo.short)
    t = welch_t(hi_all, lo_all)
    print(f"\nJuntos: alto {np.mean(hi_all):+.2%} (n {len(hi_all)}) · bajo {np.mean(lo_all):+.2%} (n {len(lo_all)}) · t {t:+.2f}")
    print(f"Veredicto: {'PASA' if ok and t >= 2 else 'no pasa'}")


if __name__ == "__main__":
    main()
