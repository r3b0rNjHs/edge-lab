"""Rotación entre criptomonedas (momentum transversal): cada semana, comprar las que más han subido frente a
las demás. Base: Liu, Tsyvinski y Wu (2022), "Common Risk Factors in Cryptocurrency".

Datos: velas diarias de contado de Binance de 16 monedas, incluidas tres que se hundieron o dejaron de cotizar
(LUNA, FTT, MATIC), para reducir el sesgo de supervivencia. Uso:
    python research/crypto_rotation.py <carpeta con CSV de 1d>

Variantes: ventana de 7/14/30/60 días, comprar las 3 o 5 mejores; solo largo, o largo-corto (cortas en las peores
con perpetuos, sin contar el funding). Rebalanceo semanal (lunes), comisión 0,10 % por lado sobre lo que se mueve.
Diseño 2019-2022, validación 2023-2026.
"""

import glob
import os
import sys

import numpy as np
import pandas as pd

FEE = 0.001


def load(folder):
    closes = {}
    for f in glob.glob(os.path.join(folder, "*-1d-*.csv")):
        sym = os.path.basename(f).split("-1d-")[0].replace("USDT", "")
        d = pd.read_csv(f, header=None, usecols=[0, 4])
        if not str(d.iloc[0, 0]).isdigit():
            d = d.iloc[1:]
        d = d.astype(float)
        ts = d[0].where(d[0] < 1e14, d[0] / 1000)  # microsegundos desde 2025
        closes.setdefault(sym, []).append(pd.Series(d[4].to_numpy(), index=pd.to_datetime(ts, unit="ms").dt.normalize()))
    df = pd.DataFrame({k: pd.concat(v).sort_index().pipe(lambda s: s[~s.index.duplicated()]) for k, v in closes.items()})
    return df.sort_index()


def backtest(px, lookback, top, long_short=False, regime=False):
    ret = px.pct_change(fill_method=None)
    mom = px / px.shift(lookback) - 1
    btc_ok = px["BTC"] > px["BTC"].rolling(100).mean()
    w = pd.DataFrame(0.0, index=px.index, columns=px.columns)
    cur = pd.Series(0.0, index=px.columns)
    for i, day in enumerate(px.index):
        if day.weekday() == 0 and i > lookback:
            m = mom.iloc[i - 1].dropna()  # señal con el cierre de ayer
            m = m[px.iloc[i - 1][m.index].notna()]
            new = pd.Series(0.0, index=px.columns)
            if len(m) >= top * 2:
                best = m.nlargest(top).index
                if not regime or btc_ok.iloc[i - 1]:
                    new[best] = 1.0 / top if not long_short else 0.5 / top
                if long_short:
                    new[m.nsmallest(top).index] = -0.5 / top
            cur = new
        w.iloc[i] = cur
    held = w.shift(1).fillna(0)
    gross = (held * ret.fillna(0)).sum(axis=1)
    turnover = (w - w.shift(1)).abs().sum(axis=1).fillna(0)
    return gross - turnover * FEE


def stats(r):
    r = r.dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / 365
    return {"anual_%": round((eq.iloc[-1] ** (1 / yrs) - 1) * 100, 1),
            "sharpe": round(r.mean() / r.std() * np.sqrt(365), 2) if r.std() > 0 else 0,
            "peor_caida_%": round((eq / eq.cummax() - 1).min() * 100, 1)}


def main(folder):
    px = load(folder)
    px = px[px.index >= "2019-01-01"]
    ew = px.pct_change(fill_method=None).mean(axis=1)  # cesta a partes iguales de las que cotizan
    rows = []
    for lb in (7, 14, 30, 60):
        for top in (3, 5):
            for ls in (False, True):
                for reg in (False, True):
                    if ls and reg:
                        continue
                    r = backtest(px, lb, top, ls, reg)
                    a, b = r[:"2022-12-31"], r["2023-01-01":]
                    rows.append({"ventana": lb, "top": top, "tipo": "largo-corto" if ls else "solo largo",
                                 "filtro BTC>SMA100": reg,
                                 **{f"dis_{k}": v for k, v in stats(a).items()},
                                 **{f"val_{k}": v for k, v in stats(b).items()}})
    pd.set_option("display.width", 220)
    print(pd.DataFrame(rows).to_string(index=False))
    print("\nReferencias:")
    for name, r in (("cesta igual", ew), ("BTC", px["BTC"].pct_change())):
        print(f"  {name}: diseño {stats(r[:'2022-12-31'])} · validación {stats(r['2023-01-01':])}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/d4")
