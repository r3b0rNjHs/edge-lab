"""Confirmación de §39 con el resto del historial de Upbit (regla `listado-contado-upbit-confirma`, 21-12-2026).

Mismo método que `research/listing_spot.py`. Casos nuevos: las altas de Upbit anteriores a los 48 avisos más
recientes hasta el 17-12-2026 (los que vio §39). H fija = 1 h. Uso:
    python research/listing_upbit_confirma.py --copia ../edge-lab-backup --cache /tmp/listing_upbit
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from listing_spot import COST, MORE_STABLES, measure, upbit_spot  # noqa: E402

from edge_lab.events import STABLES  # noqa: E402

CUT = datetime(2026, 12, 17, 23, 59, tzinfo=timezone.utc).timestamp()
SEEN = 48


def split(copia: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    u = upbit_spot(copia)
    u = u[~u.sym.isin(STABLES | MORE_STABLES)].sort_values("ts")
    u = u.drop_duplicates("sym").reset_index(drop=True)  # primer aviso por moneda
    notices = u[u.ts <= CUT][["ts", "title"]].drop_duplicates().sort_values("ts")
    seen = set(map(tuple, notices.tail(SEEN).values.tolist()))
    is_seen = [(r.ts, r.title) in seen for r in u.itertuples()]
    return u[[not x for x in is_seen] & (u.ts <= CUT).values], u[is_seen]


def tstat_daily(x: pd.Series, ts: pd.Series) -> float:
    d = x.groupby(pd.to_datetime(ts, unit="s").dt.date).mean()
    return float(d.mean() / d.std(ddof=1) * np.sqrt(len(d))) if len(d) > 2 and d.std(ddof=1) > 0 else float("nan")


def report(d: pd.DataFrame, h: str, label: str) -> dict:
    x = d[h].dropna()
    ts = d.loc[x.index, "ts"]
    r = {"n": len(x), "media1": (x - COST).mean() * 100, "media2": (x - 2 * COST).mean() * 100,
         "mediana": (x - COST).median() * 100, "t": tstat_daily(x - COST, ts)}
    print(f"  {label:<26} n={r['n']:>4} · media neta ×1 {r['media1']:+.2f} % · ×2 {r['media2']:+.2f} % · "
          f"mediana {r['mediana']:+.2f} % · t diario {r['t']:.2f}")
    return r


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--copia", type=Path, default=Path("../edge-lab-backup"))
    ap.add_argument("--cache", type=Path, default=Path("/tmp/listing_upbit"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    new, old = split(a.copia)
    print(f"Altas de Upbit (primer aviso por moneda): nuevas {len(new)} · ya vistas en §39 {len(old)}")
    print(f"  nuevas: {pd.Timestamp(new.ts.min(), unit='s'):%d-%m-%Y} → {pd.Timestamp(new.ts.max(), unit='s'):%d-%m-%Y}")
    d = measure(new.assign(src="upbit"), a.cache)
    print(f"Medidas (perpetuo que ya cotizaba 10 min antes): {len(d)} · precios: "
          + ", ".join(f"{v} {n}" for v, n in d.venue.value_counts().items()))
    print("\nREGLA (H = 1 h, largo, entrada a los 2 min):")
    r = report(d, "1 h", "casos nuevos")
    ok = r["n"] >= 30 and r["media1"] > 0 and r["media2"] > 0 and r["mediana"] > 0 and r["t"] >= 2
    print(f"  → {'CONFIRMA' if ok else 'NO CONFIRMA'}")
    print("\nInformativo:")
    d = d.sort_values("ts")
    half = len(d) // 2
    report(d.iloc[:half], "1 h", "mitad 1 (antigua)")
    report(d.iloc[half:], "1 h", "mitad 2 (reciente)")
    report(d[d.krw.astype(str) == "True"], "1 h", "con KRW")
    report(d[d.krw.astype(str) != "True"], "1 h", "sin KRW (BTC/USDT)")
    for h in ("15 min", "4 h", "24 h"):
        report(d, h, f"plazo {h}")
    for y, g in d.groupby(pd.to_datetime(d.ts, unit="s").dt.year):
        report(g, "1 h", f"año {y}")
    print(f"  subida previa 60 min (mediana): {d.pre_60m.median() * 100:+.2f} %")


if __name__ == "__main__":
    main()
