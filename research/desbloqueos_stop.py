"""Stop de catástrofe en los desbloqueos, con monedas nuevas (idea desbloqueos-stop, regla fijada el 22-12-2026).

Uso:  python research/desbloqueos_stop.py [--cache carpeta]

Cliffs de DefiLlama ≥ 1 % del suministro máximo en monedas con perpetuo USDT en Binance y sin perpetuo en OKX (no entraron
en §34-§35). Corto en la moneda + largo en BTC de la apertura de D−7 al cierre de D+2, costes 30 pb (×1) y 60 pb (×2).
Stop: al cierre de cada hora, si la pareja pierde ≥ 15 %, se cierra con 50 pb extra. Informativo: 10 % y 25 %.
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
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

DAY = 86400
D_FROM = int(datetime(2021, 1, 8, tzinfo=timezone.utc).timestamp())
D_TO = int(datetime(2026, 11, 27, tzinfo=timezone.utc).timestamp())
COST1, COST2, SLIP = 0.0030, 0.0060, 0.0050
STOPS = (None, 0.10, 0.15, 0.25)
MAIN = 0.15


def hourly(sym: str, start: int, end: int) -> pd.Series:
    d0 = datetime.fromtimestamp(start, timezone.utc).strftime("%Y-%m-%d")
    d1 = datetime.fromtimestamp(end, timezone.utc).strftime("%Y-%m-%d")
    k = binance_klines(sym, "1h", d0, d1)
    return k[["open", "close"]] if not k.empty else k


def trade(coin: pd.DataFrame, btc: pd.DataFrame, t0: int, t1: int) -> dict | None:
    a = pd.Timestamp(t0, unit="s", tz="UTC")
    b = pd.Timestamp(t1, unit="s", tz="UTC")
    c, x = coin[(coin.index >= a) & (coin.index < b)], btc[(btc.index >= a) & (btc.index < b)]
    j = c.index.intersection(x.index)
    if len(j) < 200 or c.index[0] != a or x.index[0] != a:
        return None
    c, x = c.loc[j], x.loc[j]
    # pareja corto moneda + largo BTC, importes iguales: P&L = −(c/c0 − 1) + (x/x0 − 1)
    path = -(c["close"] / c["open"].iloc[0] - 1) + (x["close"] / x["open"].iloc[0] - 1)
    out = {"end": float(path.iloc[-1])}
    for s in STOPS[1:]:
        hit = np.nonzero(path.to_numpy() <= -s)[0]
        out[s] = float(path.iloc[hit[0]]) - SLIP if len(hit) else float(path.iloc[-1])
    out[None] = out["end"]
    return out


def show(lab: str, v: np.ndarray, day: np.ndarray, cost: float) -> tuple[float, float]:
    net = v - cost
    t = TU.daily_t(day, net)
    print(f"    {lab:12s} n {len(net):3d} · media {net.mean():+.2%} · mediana {np.median(net):+.2%} · t {t:+.2f}")
    return float(net.mean()), t


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/unlocks"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    ev = TU.cliff_events(cache)
    okx = {x["instId"].split("-")[0] for x in (TU.get(f"{TU.OKX}/public/instruments", instType="SWAP") or {}).get("data", [])}
    bn = {}
    for s in RC.symbols():
        if s.endswith("USDT") and "_" not in s:
            bn.setdefault(base_of(s), s)
    ev = ev[(ev["size"] >= 0.01) & ~ev.sym.isin(okx) & ev.sym.isin(bn) & (ev.day >= D_FROM) & (ev.day <= D_TO)]
    print(f"Cliffs ≥ 1 % en monedas de Binance sin perpetuo en OKX, 2021-01-08 → 2026-11-27: {len(ev)} en {ev.sym.nunique()} monedas")
    btc = hourly("BTCUSDT", D_FROM - 8 * DAY, D_TO + 3 * DAY)
    rows = []
    for sym, g in ev.groupby("sym"):
        coin = hourly(bn[sym], int(g.day.min()) - 8 * DAY, int(g.day.max()) + 3 * DAY)
        if coin.empty:
            continue
        for day in g.day:
            r = trade(coin, btc, int(day) - 7 * DAY, int(day) + 3 * DAY)
            if r:
                rows.append({"sym": sym, "day": int(day), **{str(k): v for k, v in r.items()}})
    d = pd.DataFrame(rows).sort_values("day")
    print(f"Medidos: {len(d)} sucesos en {d.sym.nunique()} monedas")
    med = d.day.median()
    halves = {"mitad 1": d[d.day < med], "mitad 2": d[d.day >= med]}
    res = {}
    for name, h in halves.items():
        print(f"\n  {name} ({datetime.fromtimestamp(h.day.min(), timezone.utc):%Y-%m} → "
              f"{datetime.fromtimestamp(h.day.max(), timezone.utc):%Y-%m})")
        for s in STOPS:
            lab = "sin stop" if s is None else f"stop {s:.0%}"
            m1, t1 = show(lab + " ×1", h[str(s)].to_numpy(), h.day.to_numpy(), COST1)
            m2, _ = show(lab + " ×2", h[str(s)].to_numpy(), h.day.to_numpy(), COST2)
            res[(name, s)] = (m1, t1, m2, len(h))
        hits = (h[str(MAIN)] != h["None"]).mean()
        print(f"    el stop del 15 % salta en el {hits:.0%} de los sucesos")
    ok = True
    print("\nRegla (stop del 15 %):")
    for name in halves:
        m1, t1, m2, n = res[(name, MAIN)]
        base = res[(name, None)][0]
        for lab, cond in ((f"×1 > 0 con t ≥ 2 ({name})", m1 > 0 and t1 >= 2), (f"×2 > 0 ({name})", m2 > 0),
                          (f"mejor que sin stop ({name})", m1 > base), (f"≥ 40 sucesos ({name})", n >= 40)):
            ok &= cond
            print(f"  {'✅' if cond else '❌'} {lab}")
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
