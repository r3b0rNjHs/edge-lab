"""Pruebas de robustez de los pares aprobados por el escáner (research/scanner/run.py).

Fijadas antes de ver los resultados de la ronda 3 (14-12-2026):
1. Ventaja de «cuándo» y no solo de «estar comprado»: en validación, la rentabilidad media del activo en los
   días en que la estrategia está dentro debe superar a la media de todos los días (t de Welch > 2). Así se
   descuenta la subida general del activo, clave en acciones elegidas hoy (sesgo de supervivencia: son las
   ganadoras de los últimos años). No aplica a la volatilidad objetivo, que siempre está dentro: solo cambia
   el tamaño, así que se marca aparte («tamaño, no momento») y no se lleva al laboratorio.
2. Costes ×3: el Sharpe de validación sigue por encima del de mantener y de 0.
3. Estable en el tiempo: Sharpe > 0 en cada tercio de toda la historia.
Un par es «robusto» si pasa las tres (o la 2 y la 3 si es de rentabilidad directa, como la deriva nocturna).

Uso: python -m research.scanner.robust   → research/work/scanner/robustos.csv y tabla en pantalla
"""

from __future__ import annotations

import json
import math
import os

import numpy as np
import pandas as pd

from . import run as R
from . import strategies as S
from .strategies import FAMILIES


def main() -> None:
    meta = json.load(open(os.path.join(R.D, "meta.json")))
    if "^VIX" in meta:
        S.VIX = pd.read_csv(os.path.join(R.D, meta["^VIX"]["file"]), index_col=0, parse_dates=True).close
    res = pd.read_csv(os.path.join(R.D, "resultados.csv"))
    rows = []
    for a in res[res.aprobado].itertuples():
        m = meta[a.mercado]
        df = pd.read_csv(os.path.join(R.D, m["file"]), index_col=0, parse_dates=True).sort_index()
        df = df[~df.index.duplicated()]
        ppy = R.periods_per_year(df.index)
        split = df.index[int(len(df) * R.DESIGN_FRAC)]
        cost = R.COST["sector"] if a.mercado in R.ETF_INDEX else R.COST[m["class"]]
        if a.mercado == "MSTR":
            cost = 0.0010
        cost = R.FX_COST.get(a.mercado, cost)
        cost = R.XP_COST.get(a.mercado, cost)
        if m["class"] == "indice" and m["source"] == "yahoo" and a.mercado not in R.ROUND1_MARKETS:
            cost = 0.0001
        fn, _, kind = FAMILIES[a.familia]
        params = json.loads(a.parametros)
        r3 = R.strategy_returns(df, fn, params, kind, 3 * cost)
        full = R.strategy_returns(df, fn, params, kind, cost)
        cut = [0, len(full) // 3, 2 * len(full) // 3, len(full)]
        thirds = [R.sharpe(full.iloc[cut[i]:cut[i + 1]], ppy) for i in range(3)]
        timing_t, kind_txt = float("nan"), "rentabilidad directa"
        if kind == "pos":
            pos = fn(df, **params).fillna(0).shift(1).fillna(0)[split:]
            ret = df.close.pct_change()[split:]
            if a.familia == "volatilidad objetivo":
                kind_txt = "tamaño, no momento"
            else:
                kind_txt = "momento"
                inside, allv = ret[pos > 0].dropna(), ret.dropna()
                if len(inside) > 20:
                    se = math.sqrt(inside.var() / len(inside) + allv.var() / len(allv))
                    timing_t = (inside.mean() - allv.mean()) / se if se > 0 else float("nan")
        hold = a.sharpe_mantener_valid
        ok_cost = R.sharpe(r3[split:], ppy) > max(hold, 0)
        ok_thirds = all(t > 0 for t in thirds)
        ok_timing = timing_t > 2 if kind_txt == "momento" else kind_txt == "rentabilidad directa"
        rows.append({"mercado": a.mercado, "nombre": a.nombre, "clase": a.clase, "familia": a.familia,
                     "parametros": a.parametros, "tipo": kind_txt, "sharpe_valid": a.sharpe_valid, "mantener": hold,
                     "anual_valid": a.anual_valid, "caida_valid": a.caida_valid, "exposicion": a.exposicion,
                     "t_momento": round(timing_t, 2), "sharpe_costes_x3": round(R.sharpe(r3[split:], ppy), 2),
                     "tercios": " / ".join(f"{t:.2f}" for t in thirds), "ronda": a.ronda,
                     "robusto": bool(ok_cost and ok_thirds and ok_timing)})
    out = pd.DataFrame(rows).sort_values(["robusto", "sharpe_valid"], ascending=False)
    out.to_csv(os.path.join(R.D, "robustos.csv"), index=False)
    print(f"Aprobados: {len(out)} · robustos: {int(out.robusto.sum())}")
    print(out.groupby(["tipo", "robusto"]).size().to_string())
    with pd.option_context("display.width", 250, "display.max_colwidth", 34):
        print(out.drop(columns=["nombre"]).to_string(index=False))


if __name__ == "__main__":
    main()
