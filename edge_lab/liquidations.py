"""Análisis de cascadas de liquidaciones con los datos que graba el laboratorio (no opera).

Hipótesis (fijada el 14-12-2026, antes de tener datos): tras un minuto con liquidaciones forzosas de posiciones
largas excepcionalmente grandes, el precio cae más de la cuenta y rebota. Al revés, tras liquidaciones de cortos
excepcionales, el precio sube de más y se corrige.

Método, para evitar engañarnos:

1. Se suman las liquidaciones de cada minuto (en USDT) por lado.
2. El umbral de "minuto excepcional" (percentil 99) se calcula SOLO con la primera mitad de los datos.
3. El resultado se mide SOLO en la segunda mitad: rentabilidad de comprar (o vender) al acabar ese minuto y
   cerrar 15 min, 1 h o 4 h después, restando 0,05 % de comisión de taker en cada lado (0,10 % ida y vuelta).
4. Se compara con la rentabilidad media de cualquier minuto (para no confundir la señal con la tendencia).

Regla de decisión: se convierte en estrategia en papel solo si, en la segunda mitad, hay ≥ 20 casos y la
rentabilidad neta media a 1 h es positiva con t ≥ 2.

Uso en el VPS: python -m edge_lab liquidations   (a partir del 15-01-2027, con ≥ 30 días de datos)
"""

from __future__ import annotations

import glob
import math
import sqlite3
from pathlib import Path

import pandas as pd

HORIZONS = {"15 min": 15, "1 h": 60, "4 h": 240}
ROUND_TRIP_COST = 0.001
MIN_EVENTS = 20
MIN_T = 2.0
DECISION_HORIZON = "1 h"


def load(market_dir: Path, inst: str) -> tuple[pd.DataFrame, pd.Series]:
    """Liquidaciones de `inst` y precio medio por minuto."""
    liqs, mids = [], []
    for f in sorted(glob.glob(str(market_dir / "*.sqlite"))):
        with sqlite3.connect(f) as c:
            liqs.append(pd.read_sql_query("SELECT ts, side, pos_side, px, sz FROM liquidations WHERE inst=?", c,
                                          params=(inst,)))
            mids.append(pd.read_sql_query("SELECT ts, (bid+ask)/2 AS mid FROM bbo_1s WHERE inst=?", c,
                                          params=(inst,)))
    liq = pd.concat(liqs) if liqs else pd.DataFrame(columns=["ts", "side", "pos_side", "px", "sz"])
    mid = pd.concat(mids) if mids else pd.DataFrame(columns=["ts", "mid"])
    if mid.empty:
        return liq, pd.Series(dtype=float)
    mid["t"] = pd.to_datetime(mid["ts"], unit="s").dt.floor("min")
    return liq, mid.groupby("t")["mid"].last()


def minute_liquidations(liq: pd.DataFrame, ct_val: float, index: pd.DatetimeIndex) -> pd.DataFrame:
    """USDT liquidados por minuto: 'long' (largos forzados a vender) y 'short'."""
    out = pd.DataFrame(0.0, index=index, columns=["long", "short"])
    if liq.empty:
        return out
    liq = liq.copy()
    liq["usd"] = liq["sz"].astype(float) * ct_val * liq["px"].astype(float)
    is_long = (liq["pos_side"] == "long") | ((liq["pos_side"].isin(["", "net"])) & (liq["side"] == "sell"))
    liq["kind"] = is_long.map({True: "long", False: "short"})
    liq["t"] = pd.to_datetime(liq["ts"], unit="s").dt.floor("min")
    g = liq.groupby(["t", "kind"])["usd"].sum().unstack(fill_value=0.0)
    return out.add(g.reindex(index).fillna(0.0), fill_value=0.0)[["long", "short"]]


def analyse(mid: pd.Series, per_min: pd.DataFrame) -> dict:
    """Resultados fuera de muestra (segunda mitad) para cada lado y horizonte."""
    mid = mid.asfreq("min").ffill()
    per_min = per_min.reindex(mid.index).fillna(0.0)
    half = mid.index[len(mid) // 2]
    res: dict = {"minutes": len(mid), "split": str(half), "sides": {}}
    for side, direction in (("long", 1), ("short", -1)):  # tras liquidar largos: comprar; tras cortos: vender
        first = per_min.loc[:half, side]
        nonzero = first[first > 0]
        if len(nonzero) < 10:
            res["sides"][side] = {"error": "pocas liquidaciones en la primera mitad"}
            continue
        threshold = float(nonzero.quantile(0.99))
        events = per_min.loc[half:, side]
        events = events[events >= threshold].index
        side_res = {"threshold_usd": threshold, "events": len(events), "horizons": {}}
        for label, h in HORIZONS.items():
            fwd = mid.shift(-h) / mid - 1
            base = fwd.loc[half:].dropna()
            ev = (direction * fwd.reindex(events)).dropna() - ROUND_TRIP_COST
            n = len(ev)
            sd = float(ev.std()) if n > 1 else float("nan")
            t = float(ev.mean() / (sd / math.sqrt(n))) if n > 1 and sd > 0 else float("nan")
            side_res["horizons"][label] = {
                "n": n, "mean_net": float(ev.mean()) if n else float("nan"), "t": t,
                "hit_rate": float((ev > 0).mean()) if n else float("nan"),
                "baseline": float(direction * base.mean()) if len(base) else float("nan"),
            }
        d = side_res["horizons"][DECISION_HORIZON]
        side_res["passes"] = bool(d["n"] >= MIN_EVENTS and d["mean_net"] > 0 and d["t"] >= MIN_T)
        res["sides"][side] = side_res
    return res


def main(data_dir: Path, ct_vals: dict[str, float], instruments=("BTC-USDT-SWAP", "ETH-USDT-SWAP")) -> None:
    market_dir = data_dir / "market"
    days = len(glob.glob(str(market_dir / "*.sqlite")))
    print(f"Días grabados: {days} (la regla pide ≥ 30)")
    for inst in instruments:
        liq, mid = load(market_dir, inst)
        if mid.empty:
            print(f"\n== {inst}: sin precios grabados")
            continue
        per_min = minute_liquidations(liq, ct_vals.get(inst, 1.0), mid.asfreq("min").index)
        r = analyse(mid, per_min)
        print(f"\n== {inst}: {r['minutes']} minutos, {len(liq)} liquidaciones; prueba desde {r['split']}")
        for side, sr in r["sides"].items():
            name = "largos liquidados → comprar" if side == "long" else "cortos liquidados → vender"
            if "error" in sr:
                print(f"  {name}: {sr['error']}")
                continue
            print(f"  {name}: umbral {sr['threshold_usd']:,.0f} USDT/min, {sr['events']} casos")
            for label, h in sr["horizons"].items():
                print(f"    {label:6s} n={h['n']:3d}  neto medio {h['mean_net']:+.3%}  t={h['t']:+.2f}  "
                      f"aciertos {h['hit_rate']:.0%}  (cualquier minuto: {h['baseline']:+.4%})")
            print(f"  → {'PASA' if sr['passes'] else 'no pasa'} la regla (≥ {MIN_EVENTS} casos, neto a "
                  f"{DECISION_HORIZON} > 0 con t ≥ {MIN_T})")
