"""Tamaño según la volatilidad en los desbloqueos (idea desbloqueos-tamano, regla fijada el 22-12-2026; solo indicio).

Uso:  python research/desbloqueos_tamano.py [--cache carpeta]

Grupo A: cliffs ≥ 1 % con perpetuo en OKX (los de §34, velas diarias de OKX). Grupo B: cliffs ≥ 1 % de monedas de Binance
sin perpetuo en OKX (los de §71, velas diarias de Binance). Corto moneda + largo BTC de D−7 a D+2, coste 30 pb.
Tamaño = min(1, 4 % / volatilidad diaria de 30 días hasta D−8).
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from externos import binance_klines  # noqa: E402
import regimen_c as RC  # noqa: E402
from edge_lab.leadlag import base_of  # noqa: E402

_spec = importlib.util.spec_from_file_location("tu", Path(__file__).parent / "token_unlocks.py")
TU = importlib.util.module_from_spec(_spec)
_argv, sys.argv = sys.argv, sys.argv[:1]
_spec.loader.exec_module(TU)
sys.argv = _argv

DAY, COST, TARGET = 86400, 0.0030, 0.04


def bn_daily(sym: str) -> pd.DataFrame:
    k = binance_klines(sym, "1d", "2020-06-01", "2026-11-30")
    if k.empty:
        return pd.DataFrame(columns=["o", "c"])
    return pd.DataFrame({"o": k["open"].to_numpy(), "c": k["close"].to_numpy()},
                        index=((k.index - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(seconds=1)).astype(int))


def measure(ev: pd.DataFrame, px_of, btc: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for sym, g in ev.groupby("sym"):
        px = px_of(sym)
        if px.empty:
            continue
        for day in g.day:
            a, b = int(day) - 7 * DAY, int(day) + 2 * DAY
            hist = [int(day) - k * DAY for k in range(38, 7, -1)]  # cierres de D−38 … D−8 (31 cierres, 30 rendimientos)
            if not all(t in px.index for t in [a, b, *hist]) or a not in btc.index or b not in btc.index:
                continue
            vol = float(np.diff(np.log(px.loc[hist, "c"].to_numpy())).std(ddof=1))
            pair = -(px.at[b, "c"] / px.at[a, "o"] - 1) + (btc.at[b, "c"] / btc.at[a, "o"] - 1)
            rows.append({"sym": sym, "day": int(day), "vol": vol, "w": min(1.0, TARGET / vol) if vol > 0 else 1.0,
                         "net": pair - COST})
    return pd.DataFrame(rows).sort_values("day")


def cell(name: str, d: pd.DataFrame) -> bool:
    eq, wt = d.net.to_numpy(), (d.w * d.net).to_numpy()
    q = lambda x: x.mean() / x.std(ddof=1)  # noqa: E731
    worst = lambda x: np.sort(x)[: max(1, len(x) // 20)].mean()  # noqa: E731
    c1, c2, c3 = q(wt) > q(eq), wt.mean() > 0, worst(wt) > worst(eq)
    print(f"  {name:22s} n {len(d):3d} · tamaño medio {d.w.mean():.2f} · "
          f"sin tamaño: media {eq.mean():+.2%}, media/desv {q(eq):+.3f}, peor 5 % {worst(eq):+.1%} · "
          f"con tamaño: media {wt.mean():+.2%}, media/desv {q(wt):+.3f}, peor 5 % {worst(wt):+.1%} · "
          f"{'✅' if c1 else '❌'}{'✅' if c2 else '❌'}{'✅' if c3 else '❌'}")
    return c1 and c2 and c3


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/unlocks"))
    cache = ap.parse_args().cache
    ev = TU.cliff_events(cache)
    ev = ev[(ev["size"] >= 0.01) & (ev.day < int(time.time()) // DAY * DAY - 3 * DAY)]
    okx_perps = {x["instId"] for x in (TU.get(f"{TU.OKX}/public/instruments", instType="SWAP") or {}).get("data", [])}
    okx = {p.split("-")[0] for p in okx_perps}
    bn = {}
    for s in RC.symbols():
        if s.endswith("USDT") and "_" not in s:
            bn.setdefault(base_of(s), s)

    btc_okx = TU.daily(cache, "BTC-USDT-SWAP")
    a = measure(ev[(ev.sym + "-USDT-SWAP").isin(okx_perps)], lambda s: TU.daily(cache, f"{s}-USDT-SWAP"), btc_okx)
    end_b = int(datetime(2026, 11, 27, tzinfo=timezone.utc).timestamp())
    evb = ev[~ev.sym.isin(okx) & ev.sym.isin(bn) & (ev.day <= end_b)]
    b = measure(evb, lambda s: bn_daily(bn[s]), bn_daily("BTCUSDT"))
    print("Columnas finales: ✅/❌ de (1) media/desv mejor con tamaño, (2) media con tamaño > 0, (3) peor 5 % menos negativo\n")
    ok = True
    for lab, d in (("A (OKX, §34)", a), ("B (Binance, §71)", b)):
        med = d.day.median()
        print(f"{lab}: {len(d)} sucesos · volatilidad diaria mediana {d.vol.median():.1%} · "
              f"entran con menos dinero el {(d.w < 1).mean():.0%}")
        ok &= cell(f"{lab} mitad 1", d[d.day < med])
        ok &= cell(f"{lab} mitad 2", d[d.day >= med])
    print(f"\nVeredicto: {'PASA (indicio)' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
