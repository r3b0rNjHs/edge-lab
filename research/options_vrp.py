"""Venta de opciones sobre el S&P 500 (prima por volatilidad), con los índices de estrategia publicados por Cboe.

Datos (gratuitos): cdn.cboe.com/api/global/us_indices/daily_prices/<INDICE>_History.csv y el tipo a 3 meses
(^IRX) y SPY con dividendos de Yahoo. Uso:  python research/options_vrp.py <carpeta>

- PUT: vende cada mes una put del S&P 500 en el dinero, con todo el nominal en Letras del Tesoro (sin apalancar).
- WPUT: lo mismo, semanal.
- BXM: compra el índice y vende una call cada mes (covered call).
- CNDR: cóndor de hierro mensual (riesgo limitado). BFLY: mariposa. PPUT: índice con put de protección.
- SPY: comprar y mantener con dividendos (referencia).

Los índices no incluyen comisiones ni el spread de compra/venta de las opciones: se descuenta una estimación
(0,5 %/año para las mensuales, 1,5 %/año para la semanal).
"""

import json
import os
import sys

import numpy as np
import pandas as pd

DRAG = {"PUT": 0.005, "WPUT": 0.015, "BXM": 0.005, "CNDR": 0.01, "BFLY": 0.01, "PPUT": 0.005, "SPY": 0.0}


def cboe(folder, name):
    d = pd.read_csv(os.path.join(folder, f"{name}.csv"))
    d.columns = [c.strip().upper() for c in d.columns]
    col = "CLOSE" if "CLOSE" in d.columns else name
    s = pd.Series(pd.to_numeric(d[col], errors="coerce").to_numpy(), index=pd.to_datetime(d["DATE"]))
    return s.dropna().sort_index()


def yahoo(path, total_return=False):
    r = json.load(open(path))["chart"]["result"][0]
    c = pd.Series(r["indicators"]["quote"][0]["close"], index=pd.to_datetime(r["timestamp"], unit="s").normalize())
    c = c.dropna()
    c = c[~c.index.duplicated()]
    if total_return:
        div = pd.Series(0.0, index=c.index)
        for v in r.get("events", {}).get("dividends", {}).values():
            day = pd.Timestamp(v["date"], unit="s").normalize()
            if day in div.index:
                div[day] += v["amount"]
        ret = (c + div) / c.shift(1) - 1
        return (1 + ret.fillna(0)).cumprod()
    return c


def stats(level: pd.Series, rf: pd.Series, drag: float) -> dict:
    r = level.pct_change().dropna()
    r = r - drag / 252
    rfd = (rf.reindex(r.index).ffill() / 100 / 252).fillna(0)
    years = len(r) / 252
    eq = (1 + r).cumprod()
    ex = r - rfd
    return {"desde": r.index[0].year, "anual_%": round((eq.iloc[-1] ** (1 / years) - 1) * 100, 1),
            "volat_%": round(r.std() * np.sqrt(252) * 100, 1),
            "sharpe": round(ex.mean() / ex.std() * np.sqrt(252), 2),
            "peor_caida_%": round((eq / eq.cummax() - 1).min() * 100, 1),
            "peor_mes_%": round(((1 + r).resample("ME").prod() - 1).min() * 100, 1)}


def main(folder):
    pd.set_option("display.width", 200)
    rf = yahoo(os.path.join(folder, "irx.json"))
    spy = yahoo(os.path.join(folder, "..", "yf", "d_SPY.json"), total_return=True)
    series = {n: cboe(folder, n) for n in ("PUT", "WPUT", "BXM", "CNDR", "BFLY", "PPUT")}
    series["SPY"] = spy
    for start in ("1991-01-01", "2007-01-01", "2016-01-01"):
        print(f"== desde {start[:4]} (con costes estimados)")
        rows = {}
        for n, s in series.items():
            s = s[s.index >= start]
            if len(s) > 500 and s.index[0] <= pd.Timestamp(start) + pd.Timedelta(days=400):
                rows[n] = stats(s, rf, DRAG[n])
        print(pd.DataFrame(rows).T.to_string())
        print()
    # por años: PUT frente a SPY
    yr = pd.DataFrame({n: series[n].resample("YE").last().pct_change() * 100 for n in ("PUT", "SPY", "CNDR")}).round(1)
    print("Por año (%):")
    print(yr.tail(20).to_string())
    # crisis
    for a, b, label in (("2008-09-01", "2009-03-09", "crisis 2008"), ("2020-02-19", "2020-03-23", "covid 2020"),
                        ("2022-01-03", "2022-10-12", "bajista 2022")):
        print(label, {n: round((series[n][a:b].iloc[-1] / series[n][a:b].iloc[0] - 1) * 100, 1)
                      for n in ("PUT", "BXM", "CNDR", "SPY") if len(series[n][a:b])})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/opt")
