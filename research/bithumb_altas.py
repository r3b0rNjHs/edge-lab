"""Corto de la hora 1 a la 24 tras un alta en Bithumb (regla `upbit-alta-corto-24h`, parte a; 21-12-2026).

El suceso es el primer minuto con operaciones del mercado KRW-XXX en Bithumb (su API de avisos solo da los 5 últimos).
Cuenta solo si Upbit no la había dado de alta antes y si es posterior al 01-01-2022. Precio: el perpetuo, como en §63.
    python research/bithumb_altas.py --copia ../edge-lab-backup --cache /tmp/bithumb_altas
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from listing_spot import COST, MORE_STABLES, measure, upbit_spot  # noqa: E402
from listing_upbit_confirma import tstat_daily  # noqa: E402

from edge_lab.events import STABLES  # noqa: E402

API = "https://api.bithumb.com/v1"
START = datetime(2022, 1, 1, tzinfo=timezone.utc).timestamp()


def _get(c: httpx.Client, path: str, **params) -> list:
    for k in range(5):
        r = c.get(API + path, params=params)
        if r.status_code == 429:
            time.sleep(2 + 2 * k)
            continue
        r.raise_for_status()
        time.sleep(0.12)
        return r.json()
    raise RuntimeError("Bithumb: demasiadas peticiones")


def _utc(s: str) -> datetime:
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def first_minute(c: httpx.Client, market: str) -> float | None:
    """Primer minuto con operaciones (velas de 1 min): busca el primer día y luego baja minuto a minuto."""
    to = None
    first_day = None
    while True:
        p = {"market": market, "count": 200} | ({"to": to} if to else {})
        d = _get(c, "/candles/days", **p)
        if not d:
            break
        first_day = _utc(d[-1]["candle_date_time_utc"])
        if len(d) < 200:
            break
        to = (first_day).strftime("%Y-%m-%dT%H:%M:%S")
    if first_day is None:
        return None
    if first_day.timestamp() < START - 2 * 86400:
        return first_day.timestamp()  # anterior a 2022: no se usa, basta el día
    to = (first_day + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S")
    earliest = None
    for _ in range(30):
        d = _get(c, "/candles/minutes/1", market=market, count=200, to=to)
        if not d:
            break
        earliest = _utc(d[-1]["candle_date_time_utc"])
        if len(d) < 200:
            break
        to = earliest.strftime("%Y-%m-%dT%H:%M:%S")
    return earliest.timestamp() if earliest else None


def listings(cache: Path) -> pd.DataFrame:
    p = cache / "bithumb_first_minute.json"
    got = json.loads(p.read_text()) if p.exists() else {}
    with httpx.Client(timeout=30, headers={"User-Agent": "edge-lab-research"}) as c:
        mk = [m["market"] for m in _get(c, "/market/all") if m["market"].startswith("KRW-")]
        for k, m in enumerate(mk):
            if m in got:
                continue
            try:
                got[m] = first_minute(c, m)
            except Exception as e:  # noqa: BLE001
                print(f"  {m}: {type(e).__name__}")
                continue
            if k % 25 == 0:
                print(f"  {k + 1}/{len(mk)} {m}", flush=True)
                p.write_text(json.dumps(got))
    p.write_text(json.dumps(got))
    return pd.DataFrame([{"sym": m[4:], "ts": t} for m, t in got.items() if t])


def report(x: pd.Series, ts: pd.Series, label: str) -> dict:
    r = {"n": len(x), "media1": (x - COST).mean() * 100, "media2": (x - 2 * COST).mean() * 100,
         "mediana": (x - COST).median() * 100, "t": tstat_daily(x - COST, ts),
         "peor": (x - COST).min() * 100 if len(x) else float("nan")}
    print(f"  {label:<28} n={r['n']:>4} · media neta ×1 {r['media1']:+.2f} % · ×2 {r['media2']:+.2f} % · "
          f"mediana {r['mediana']:+.2f} % · t diario {r['t']:.2f} · peor {r['peor']:+.1f} %")
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--copia", type=Path, default=Path("../edge-lab-backup"))
    ap.add_argument("--cache", type=Path, default=Path("/tmp/bithumb_altas"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    b = listings(a.cache)
    b = b[~b.sym.isin(STABLES | MORE_STABLES)]
    u = upbit_spot(a.copia).groupby("sym").ts.min()
    print(f"Mercados KRW de Bithumb con primer minuto: {len(b)} · desde 2022: {int((b.ts >= START).sum())}")
    b = b[(b.ts >= START) & ~(b.sym.map(u) < b.ts)].sort_values("ts").reset_index(drop=True)
    print(f"Altas de Bithumb desde 2022 que Upbit no tenía antes: {len(b)}")
    d = measure(b.assign(src="bithumb", krw=True), a.cache)
    d = d.dropna(subset=["1 h", "24 h"]).sort_values("ts")
    print(f"Medidas (perpetuo que ya cotizaba 10 min antes): {len(d)} · precios: "
          + ", ".join(f"{v} {n}" for v, n in d.venue.value_counts().items()))
    short = -((1 + d["24 h"]) / (1 + d["1 h"]) - 1)
    print("\nREGLA (corto de la hora 1 a la 24):")
    r = report(short, d.ts, "altas de Bithumb")
    ok = (r["n"] >= 30 and r["media1"] > 0 and r["media2"] > 0 and r["mediana"] > 0 and r["t"] >= 2
          and r["peor"] > -60)
    print(f"  → {'PASA' if ok else 'NO PASA'}")
    print("\nInformativo:")
    half = len(d) // 2
    report(short.iloc[:half], d.ts.iloc[:half], "mitad 1 (antigua)")
    report(short.iloc[half:], d.ts.iloc[half:], "mitad 2 (reciente)")
    report(-((1 + d["4 h"]) / (1 + d["1 h"]) - 1), d.ts, "corto hora 1 → 4")
    report(-d["24 h"], d.ts, "corto desde el minuto 2 → 24 h")
    report(d["1 h"], d.ts, "largo minuto 2 → 1 h")
    for y in sorted(set(pd.to_datetime(d.ts, unit="s").dt.year)):
        m = pd.to_datetime(d.ts, unit="s").dt.year == y
        report(short[m], d.ts[m], f"año {y}")


if __name__ == "__main__":
    main()
