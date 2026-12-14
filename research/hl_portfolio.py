"""Cartera de las 4 estrategias operables con 100 € en perpetuos de Hyperliquid (RESULTS §25).

IBS QQQ (<0,3), IBS EWY (<0,3), IBS INTC (<0,1) y reversión 1 día TSLA (caída > 1,5 σ), con los datos diarios del
escáner (research/work/scanner) y costes de Hyperliquid: 0,009 % de comisión + 0,02 % de medio diferencial por lado
y funding del 7 % anual los días comprados (el del Nasdaq-100 en 2025-2026; prudente para el resto).

Compara tres formas de repartir el capital:
- fijo: 25 % para cada estrategia, siempre (el efectivo de las que no están dentro queda parado);
- compartido: el capital se reparte a partes iguales entre las que están dentro ese día (hasta 100 % en una sola);
- compartido con tope: igual, pero ninguna pasa del 50 %.
Además mide cuántas están dentro a la vez y si el mínimo de orden de Hyperliquid (10 $) es un problema con 100 €.

Uso: python -m research.hl_portfolio
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from research.scanner.strategies import ibs, reversal

D = "research/work/scanner/"
COST = 0.00009 + 0.0002
FUNDING_DAY = 0.07 / 252
LEGS = {
    "IBS Nasdaq-100": ("QQQ", ibs, {"thr": 0.3, "filtro": False}),
    "IBS Corea": ("EWY", ibs, {"thr": 0.3, "filtro": False}),
    "IBS Intel": ("INTC", ibs, {"thr": 0.1, "filtro": False}),
    "Reversión Tesla": ("TSLA", reversal, {"k": 1.5, "mode": "largo"}),
}


def stats(r: pd.Series) -> dict:
    r = r.dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    return {"anual": eq.iloc[-1] ** (1 / yrs) - 1, "vol": r.std() * np.sqrt(252),
            "sharpe": r.mean() / r.std() * np.sqrt(252) if r.std() > 0 else np.nan,
            "caida": (eq / eq.cummax() - 1).min(), "peor_mes": r.resample("ME").apply(lambda x: (1 + x).prod() - 1).min()}


def main() -> None:
    pos, ret = {}, {}
    for name, (sym, fn, p) in LEGS.items():
        df = pd.read_csv(D + f"{sym}.csv", index_col=0, parse_dates=True).sort_index()
        df = df[~df.index.duplicated()]
        pos[name] = fn(df, **p).fillna(0).shift(1).fillna(0)  # decidida al cierre, aplicada al día siguiente
        ret[name] = df.close.pct_change()
    P, R = pd.DataFrame(pos), pd.DataFrame(ret)
    start = R.dropna().index[0]  # desde que existen las 4 (EWY 2000 aprox.)
    P, R = P[start:].fillna(0), R[start:].fillna(0)
    trades = P.diff().abs().fillna(P)  # entradas y salidas
    leg = P * R - trades * COST - P * FUNDING_DAY  # rentabilidad de cada pata con el 100 % dentro

    n_in = (P > 0).sum(axis=1)
    w_fixed = pd.DataFrame(0.25, index=P.index, columns=P.columns) * (P > 0)
    share = (P > 0).div(n_in.replace(0, np.nan), axis=0).fillna(0)
    capped = share.clip(upper=0.5)
    # el peso se fija con la decisión del día anterior (P ya está desplazada), así que no mira al futuro
    variants = {"Fijo 25 % cada una": (w_fixed * leg / P.replace(0, np.nan)).fillna(0).sum(axis=1),
                "Compartido": (share * leg / P.replace(0, np.nan)).fillna(0).sum(axis=1),
                "Compartido, tope 50 %": (capped * leg / P.replace(0, np.nan)).fillna(0).sum(axis=1)}

    split = P.index[int(len(P) * 0.6)]
    print(f"Desde {start.date()} · validación desde {split.date()} · costes {COST:.4%} por lado + funding 7 %/año\n")
    rows = []
    for name in P.columns:
        for per, sl in (("todo", slice(None)), ("validación", slice(split, None))):
            s = stats(leg[name][sl]); s.update(estrategia=name, periodo=per, dentro=(P[name][sl] > 0).mean())
            rows.append(s)
    for name, r in variants.items():
        for per, sl in (("todo", slice(None)), ("validación", slice(split, None))):
            s = stats(r[sl]); s.update(estrategia=name, periodo=per,
                                       dentro=(n_in[sl] > 0).mean())
            rows.append(s)
    t = pd.DataFrame(rows).set_index(["estrategia", "periodo"])
    with pd.option_context("display.float_format", "{:.3f}".format, "display.width", 200):
        print(t[["anual", "vol", "sharpe", "caida", "peor_mes", "dentro"]])
    print("\nCorrelación de las patas (días en que ambas están dentro cuentan):")
    print(leg.corr().round(2))
    print("\nDías según cuántas están dentro (validación):")
    print((n_in[split:].value_counts(normalize=True).sort_index() * 100).round(1).to_string())
    print("\nSin 2026 (año extraordinario: EWY ×2,7 e INTC ×2,5), validación 2020-05 a 2025:")
    for name, r in variants.items():
        st = stats(r[split:"2025-12-31"])
        print(f"  {name:24s} anual {st['anual']:+.1%} · Sharpe {st['sharpe']:.2f} · caída {st['caida']:.1%}")
    for name in P.columns:
        st = stats(leg[name][split:"2025-12-31"])
        print(f"  {name:24s} anual {st['anual']:+.1%} · Sharpe {st['sharpe']:.2f} · caída {st['caida']:.1%}")
    print("\nPor año (compartido, tope 50 %):")
    yr = variants["Compartido, tope 50 %"].groupby(P.index.year).apply(lambda x: (1 + x).prod() - 1)
    print((yr * 100).round(1).to_string())
    # mínimo de orden de Hyperliquid: 10 $ de nocional
    w = capped[capped > 0].stack()
    print(f"\nCon 100 $ y tope 50 %: orden más pequeña {100 * w.min():.0f} $ (mínimo de Hyperliquid: 10 $)")


if __name__ == "__main__":
    main()
