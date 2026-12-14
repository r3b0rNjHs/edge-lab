"""Diagnóstico del market making v1 con los datos reales del VPS (ledger + grabadora).

Uso en el VPS (desde ~/edge-lab):  .venv/bin/python research/mm_diagnose.py

Qué mide:
1. Resultado por moneda y tipo de cierre.
2. "Markout": cuánto se mueve el precio a nuestro favor o en contra 1, 5, 30 y 60 s después de cada entrada,
   comparado con medio spread (lo que esperábamos ganar). Si el precio va en contra, nos pillan a contrapié.
3. Resultado según las condiciones al entrar: spread, desequilibrio de compras/ventas de los 10 s anteriores y
   volatilidad del último minuto.
4. Qué habría pasado cerrando de otras formas (sin perseguir el precio), con las operaciones reales grabadas.

Es un diagnóstico para DISEÑAR la versión 2; la versión 2 se valida después con datos nuevos.
"""

from __future__ import annotations

import glob
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
MAKER, TAKER = 0.0002, 0.0005
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


def load_market(insts: list[str], t0: float, t1: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    bbo, trd = [], []
    for f in sorted(glob.glob(str(ROOT / "market" / "*.sqlite"))):
        with sqlite3.connect(f) as c:
            q = ",".join("?" * len(insts))
            bbo.append(pd.read_sql_query(
                f"SELECT ts, inst, bid, ask, bid_sz, ask_sz FROM bbo_1s WHERE inst IN ({q}) AND ts BETWEEN ? AND ?",
                c, params=(*insts, t0, t1)))
            trd.append(pd.read_sql_query(
                f"SELECT ts, inst, buy_vol, sell_vol, hi, lo FROM trades_1s WHERE inst IN ({q}) AND ts BETWEEN ? AND ?",
                c, params=(*insts, t0, t1)))
    return pd.concat(bbo), pd.concat(trd)


def main() -> None:
    led = sqlite3.connect(ROOT / "ledger.sqlite")
    trips = pd.read_sql_query("SELECT * FROM round_trips WHERE strategy='market_maker' ORDER BY entry_ts", led)
    if trips.empty:
        raise SystemExit("No hay operaciones de market_maker")
    trips["side"] = trips["note"].str.split().str[0]
    trips["exit"] = trips["note"].str.split().str[1]
    trips["usd"] = trips["net_ret"] * trips["qty"] * trips["entry_px"]
    trips["hold"] = trips["exit_ts"] - trips["entry_ts"]
    t0, t1 = trips["entry_ts"].min() - 120, trips["exit_ts"].max() + 700
    hours = (trips["exit_ts"].max() - trips["entry_ts"].min()) / 3600
    print(f"Periodo: {hours:.1f} h · {len(trips)} operaciones · resultado {trips['usd'].sum():+.2f} $")

    print("\n== 1. Por moneda y cierre")
    g = trips.groupby(["inst", "exit"]).agg(n=("usd", "size"), usd=("usd", "sum"), bruto=("gross_ret", "mean"),
                                            neto=("net_ret", "mean"), spread=("ideal_ret", "mean"),
                                            hold_s=("hold", "median"))
    g[["bruto", "neto", "spread"]] *= 100
    print(g.round(3).to_string())

    insts = sorted(trips["inst"].unique())
    bbo, trd = load_market(insts, t0, t1)
    if bbo.empty:
        print("\n(sin datos de la grabadora para estas monedas: fin del diagnóstico)")
        return
    bbo["mid"] = (bbo["bid"] + bbo["ask"]) / 2
    mids = {i: d.set_index("ts")["mid"].groupby(level=0).last() for i, d in bbo.groupby("inst")}
    bids = {i: d.set_index("ts")["bid"].groupby(level=0).last() for i, d in bbo.groupby("inst")}
    asks = {i: d.set_index("ts")["ask"].groupby(level=0).last() for i, d in bbo.groupby("inst")}
    trd_by = {i: d.set_index("ts").groupby(level=0).sum(numeric_only=True) for i, d in trd.groupby("inst")}
    hi_by = {i: d.set_index("ts")["hi"].groupby(level=0).max() for i, d in trd.groupby("inst")}
    lo_by = {i: d.set_index("ts")["lo"].groupby(level=0).min() for i, d in trd.groupby("inst")}

    def at(series: pd.Series, t: float) -> float:
        s = series.loc[:t]
        return float(s.iloc[-1]) if len(s) else np.nan

    rows = []
    for _, r in trips.iterrows():
        inst, t, e, sgn = r["inst"], r["entry_ts"], r["entry_px"], (1 if r["side"] == "long" else -1)
        if inst not in mids:
            continue
        m = mids[inst]
        row = {"inst": inst, "side": r["side"], "net": r["net_ret"], "spread": r["ideal_ret"], "usd": r["usd"]}
        for h in (1, 5, 30, 60):
            row[f"mk{h}"] = sgn * (at(m, t + h) / e - 1)
        w = trd_by.get(inst)
        if w is not None:
            win = w.loc[t - 10: t - 1]
            tot = win["buy_vol"].sum() + win["sell_vol"].sum()
            # flujo a favor de nuestra posición: positivo = compran (bueno si estamos largos)
            row["flow"] = sgn * (win["buy_vol"].sum() - win["sell_vol"].sum()) / tot if tot else 0.0
        past = m.loc[t - 60: t]
        row["vol60"] = float(np.log(past).diff().std()) if len(past) > 10 else np.nan
        rows.append(row)
    d = pd.DataFrame(rows)

    print("\n== 2. Markout: movimiento del precio a nuestro favor tras entrar (%), frente a medio spread")
    mk = d.groupby("inst")[["mk1", "mk5", "mk30", "mk60"]].mean() * 100
    mk["medio_spread"] = d.groupby("inst")["spread"].mean() * 50
    mk["n"] = d.groupby("inst").size()
    print(mk.round(4).to_string())
    print("   (mk desde nuestro precio de entrada: empieza en +medio spread; si baja con el tiempo, el precio va en contra)")

    print("\n== 3. Resultado neto medio (%) según condiciones al entrar (terciles)")
    for col, name in (("spread", "spread al entrar"), ("flow", "flujo 10 s a favor (+) / en contra (−)"),
                      ("vol60", "volatilidad del último minuto")):
        if col not in d:
            continue
        dd = d.dropna(subset=[col])
        if len(dd) < 9:
            print(f"-- {name}: pocos datos")
            continue
        q = pd.qcut(dd[col].rank(method="first"), 3, labels=["bajo", "medio", "alto"])
        t = dd.groupby(q, observed=True).agg(n=("net", "size"), rango_min=(col, "min"), rango_max=(col, "max"),
                                            neto=("net", "mean"), mk60=("mk60", "mean"))
        t[["neto", "mk60"]] *= 100
        print(f"-- {name}")
        print(t.round(4).to_string())

    print("\n== 4. ¿Y si no se persigue el precio? Cierre fijo en el otro lado del spread de entrada")
    for horizon in (60, 180, 600):
        res = []
        for _, r in trips.iterrows():
            inst, t, e = r["inst"], r["entry_ts"], r["entry_px"]
            if inst not in hi_by:
                continue
            target = e * (1 + r["ideal_ret"]) if r["side"] == "long" else e * (1 - r["ideal_ret"])
            hi, lo = hi_by[inst].loc[t + 1: t + horizon], lo_by[inst].loc[t + 1: t + horizon]
            hit = (hi > target).any() if r["side"] == "long" else (lo < target).any()
            if hit:
                gross = r["ideal_ret"]
                fee = 2 * MAKER
            else:
                px = at(bids[inst], t + horizon) if r["side"] == "long" else at(asks[inst], t + horizon)
                gross = (px / e - 1) * (1 if r["side"] == "long" else -1)
                fee = MAKER + TAKER
            res.append({"inst": inst, "hit": hit, "net": gross - fee})
        rr = pd.DataFrame(res)
        s = rr.groupby("inst").agg(n=("net", "size"), cierre_limite=("hit", "mean"), neto=("net", "mean"))
        s["neto"] *= 100
        print(f"-- esperando hasta {horizon} s (si no, sale a mercado)")
        print(s.round(4).to_string())
    print("\n(Las entradas son las mismas de la v1; un cambio en cómo se entra no se puede simular sin la cola real.)")


if __name__ == "__main__":
    main()
