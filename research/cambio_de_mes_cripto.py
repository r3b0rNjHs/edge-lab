"""Efecto cambio de mes en BTC y ETH (idea cambio-de-mes-cripto, regla fijada el 23-12-2026).

Uso:  python research/cambio_de_mes_cripto.py [--cache carpeta]

Velas diarias UTC del contado de OKX. Ventana = último día del mes y los dos primeros del siguiente.
Diseño 2018-2021, validación 2022-2026.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

URL = "https://eea.okx.com/api/v5/market/history-candles"


def daily(inst: str, cache: Path) -> pd.Series:
    f = cache / f"{inst}.json"
    if f.exists():
        rows = json.loads(f.read_text())
    else:
        rows, after = [], None
        while True:
            p = {"instId": inst, "bar": "1Dutc", "limit": 100, **({"after": after} if after else {})}
            d = httpx.get(URL, params=p, timeout=30).json()["data"]
            if not d:
                break
            rows += d
            after = d[-1][0]
            time.sleep(0.15)
        f.write_text(json.dumps(rows))
    s = pd.Series({pd.Timestamp(int(r[0]), unit="ms"): float(r[4]) for r in rows if r[8] == "1"}).sort_index()
    return s


def welch_t(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/cambio_de_mes_cripto"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    ok = True
    for inst in ("BTC-USDT", "ETH-USDT"):
        c = daily(inst, cache)
        r = (c / c.shift(1) - 1).dropna()
        r = r[(r.index >= "2018-01-01") & (r.index < "2026-12-01")]
        idx = r.index
        last = (idx + pd.Timedelta(days=1)).month != idx.month
        win = last | (idx.day <= 2)
        df = pd.DataFrame({"r": r.values, "win": win}, index=idx)
        print(f"\n== {inst}: {len(df)} días, de {idx[0].date()} a {idx[-1].date()}")
        for lab, g in (("diseño 2018-2021", df[df.index < "2022-01-01"]), ("validación 2022-2026", df[df.index >= "2022-01-01"])):
            w, o = g[g.win].r, g[~g.win].r
            t = welch_t(w, o)
            print(f"  {lab}: ventana {w.mean():+.3%} al día (n {len(w)}) · día normal {o.mean():+.3%} · t {t:+.2f} · "
                  f"día a día: último {g[(g.index + pd.Timedelta(days=1)).month != g.index.month].r.mean():+.3%}, "
                  f"1.º {g[g.index.day == 1].r.mean():+.3%}, 2.º {g[g.index.day == 2].r.mean():+.3%}")
            ok = ok and w.mean() > o.mean() and (lab.startswith("diseño") or t >= 2)
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
