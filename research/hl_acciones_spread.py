"""Spread de las acciones `xyz:` de Hyperliquid con la bolsa abierta (coste de la idea etf-apalancados-solitaria).

Uso:  python research/hl_acciones_spread.py salida.csv [--vueltas 3]     (añade filas a salida.csv)
      python research/hl_acciones_spread.py salida.csv --resumen

Cada vuelta lee una vez el libro de las 16 acciones y calcula el spread y el coste medio de cruzar 100 $ y 1.000 $ por lado.
La comisión de taker sale de la API: 0,045 % × 2 × 0,1 en modo crecimiento con deployerFeeScale 1 (como ibs_hl.py).
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

SYMS = "AVGO MU INTC HOOD BABA META AMZN GOOGL AAPL MSFT NFLX ORCL CRCL HIMS IONQ RKLB".split()


def post(body: dict):
    req = urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(body).encode(), {"Content-Type": "application/json"})
    for i in range(6):
        try:
            return json.load(urllib.request.urlopen(req, timeout=20))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(1.5 * 2 ** i)
    raise RuntimeError("429 repetido")


def half_cost(side: list[dict], mid: float, usd: float) -> float | None:
    """Distancia media al precio medio, en pb, al cruzar `usd` por un lado del libro (None si no hay fondo)."""
    left, paid = usd, 0.0
    for lv in side:
        take = min(left, float(lv["px"]) * float(lv["sz"]))
        paid += take * abs(float(lv["px"]) / mid - 1)
        left -= take
        if left <= 1e-9:
            return paid / usd * 1e4
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--vueltas", type=int, default=3)
    ap.add_argument("--resumen", action="store_true")
    a = ap.parse_args()
    if not a.resumen:
        meta, ctx = post({"type": "metaAndAssetCtxs", "dex": "xyz"})
        info = {u["name"]: (u, c) for u, c in zip(meta["universe"], ctx)}
        rows = []
        for _ in range(a.vueltas):
            for s in SYMS:
                u, c = info.get(f"xyz:{s}", (None, None))
                if u is None or u.get("isDelisted"):
                    continue
                bids, asks = post({"type": "l2Book", "coin": f"xyz:{s}"})["levels"]
                b, k = float(bids[0]["px"]), float(asks[0]["px"])
                mid = (b + k) / 2
                x = {n: [half_cost(side, mid, n) for side in (bids, asks)] for n in (100, 1000)}
                rows.append({"ts": datetime.now(UTC).isoformat(timespec="seconds"), "sym": s, "spread_pb": (k / b - 1) * 1e4,
                             **{f"cruce{n}_pb": None if None in v else sum(v) for n, v in x.items()},
                             "growth": u.get("growthMode"), "vol_musd": float(c["dayNtlVlm"]) / 1e6, "funding_h": float(c["funding"])})
        pd.DataFrame(rows).to_csv(a.out, mode="a", header=not a.out.exists(), index=False)
    d = pd.read_csv(a.out)
    g = d.groupby("sym").agg(n=("ts", "size"), spread=("spread_pb", "median"), p90=("spread_pb", lambda x: x.quantile(.9)),
                             c100=("cruce100_pb", "median"), c1000=("cruce1000_pb", "median"), growth=("growth", "last"), vol=("vol_musd", "last"))
    print(d.ts.min(), d.ts.max(), "faltan:", set(SYMS) - set(d.sym))
    print(g.round(2).to_string())
    print(f"spread mediano: todas las lecturas {d.spread_pb.median():.2f} pb; mediana por acción {g.spread.median():.2f}; peor acción {g.spread.max():.2f}")


if __name__ == "__main__":
    main()
