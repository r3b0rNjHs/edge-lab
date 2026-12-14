"""¿Se puede hacer la deriva nocturna (research/indices.py) con los perpetuos de Hyperliquid y 100 €?

Compara, noche a noche, comprar al cierre de Nueva York (16:00) y vender a la apertura (9:30) con:
- el ETF real (QQQ, SPY, GLD; Yahoo, diario: apertura de hoy / cierre de ayer),
- el perpetuo de Hyperliquid (xyz:XYZ100, xyz:SP500, xyz:GOLD; velas de 1 h: cierre de la vela de 15:00
  NY y apertura de la de 9:00 NY, media hora antes de la apertura real) menos el funding pagado esa noche.
Uso: python research/hl_overnight.py <carpeta hl> <carpeta yahoo>
"""

import json
import os
import sys

import numpy as np
import pandas as pd

HL, YF = sys.argv[1], sys.argv[2]
PAIRS = {"xyz:XYZ100": "QQQ", "xyz:SP500": "SPY", "xyz:GOLD": "GLD"}
COST = 0.0009 * 2  # comisión de ida y vuelta en xyz (conservador)


def etf_overnight(sym):
    d = json.load(open(os.path.join(YF, f"d_{sym}.json")))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    df = pd.DataFrame({"o": q["open"], "c": q["close"]},
                      index=pd.to_datetime(d["timestamp"], unit="s").tz_localize("UTC").tz_convert("America/New_York").normalize())
    return (df.o / df.c.shift(1) - 1).dropna()


def hl_overnight(coin):
    d = json.load(open(os.path.join(HL, coin.replace(":", "_") + ".json")))
    k = pd.DataFrame(d["candles"], columns=["t", "o", "c", "v"])
    k.index = pd.to_datetime(k.t, unit="ms").dt.tz_localize("UTC").dt.tz_convert("America/New_York")
    f = pd.Series({pd.Timestamp(t, unit="ms", tz="UTC"): r for t, r in d["funding"]}).sort_index()
    rows = {}
    days = sorted({i.normalize() for i in k.index})
    for prev, day in zip(days, days[1:]):
        try:
            entry = k.loc[prev + pd.Timedelta(hours=15), "c"]
            exit_ = k.loc[day + pd.Timedelta(hours=9), "o"]
        except KeyError:
            continue
        a, b = (prev + pd.Timedelta(hours=16)).tz_convert("UTC"), (day + pd.Timedelta(hours=9)).tz_convert("UTC")
        fund = f[(f.index > a) & (f.index <= b)].sum()
        rows[day] = (exit_ / entry - 1, fund)
    return pd.DataFrame(rows, index=["px", "funding"]).T


def main():
    for coin, etf in PAIRS.items():
        e = etf_overnight(etf)
        h = hl_overnight(coin)
        j = h.join(e.rename("etf"), how="inner").dropna()
        if len(j) < 20:
            print(coin, "pocos datos")
            continue
        net = j.px - j.funding - COST
        print(f"{coin:11s} vs {etf}: {len(j)} noches {j.index[0]:%Y-%m-%d}→{j.index[-1]:%Y-%m-%d} | correlación {j.px.corr(j.etf):.2f}")
        print(f"   media por noche: ETF {j.etf.mean() * 1e4:+.1f} pb · perpetuo {j.px.mean() * 1e4:+.1f} pb · funding pagado "
              f"{j.funding.mean() * 1e4:+.1f} pb · neto tras comisiones {net.mean() * 1e4:+.1f} pb "
              f"(t = {net.mean() / net.std() * np.sqrt(len(net)):.1f})")
        print(f"   acumulado: ETF {((1 + j.etf).prod() - 1) * 100:+.1f}% · perpetuo neto {((1 + net).prod() - 1) * 100:+.1f}%")


if __name__ == "__main__":
    main()
