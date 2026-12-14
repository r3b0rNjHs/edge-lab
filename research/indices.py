"""Efectos de calendario e intradía en índices de EE. UU. y oro, para operarlos con micro futuros del CME.

Datos: Yahoo Finance (ETF SPY, QQQ, IWM, GLD: diario desde 1993-2004 y horario de los últimos 2 años).
Uso:  python research/indices.py <carpeta con los JSON de Yahoo>

Costes de un micro futuro (MES, MNQ, M2K, MGC) en Interactive Brokers: ~0,62 $ por lado y un tick de spread por
ida y vuelta ≈ 0,0075 % del nominal por operación completa. Además, un futuro no cobra dividendos y lleva el coste
de financiación implícito (r − d): se descuenta con los tipos de cada época (aprox. por años) por día natural.

Estrategias (todas publicadas):
1. **Deriva nocturna** (Cliff, Cooper y Gulen 2008; Kelly y Clark 2011): casi toda la subida de la bolsa ocurre
   de cierre a apertura. Comprar al cierre (16:00 ET) y vender en la apertura (9:30).
2. **Cambio de mes** (Ariel 1987; McConnell y Xu 2008): comprar el último día hábil del mes y vender al cierre
   del 3.er día hábil del mes siguiente.
3. **Momentum intradía** (Gao, Han, Li y Zhou 2018): la rentabilidad desde el cierre anterior hasta las 10:30
   predice la de la última media hora. Se opera solo la última media hora, en la dirección de la primera.
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

COST = 0.000075  # ida y vuelta de un micro futuro
# tipo a corto menos dividendo (aprox., % anual) para el coste de financiación del futuro
CARRY = {1993: 1.5, 1995: 3.0, 2000: 4.5, 2001: 2.0, 2002: 0.0, 2005: 1.5, 2006: 3.0, 2008: 0.0, 2009: -1.8,
         2016: -1.3, 2017: -0.5, 2018: 0.0, 2019: 0.3, 2020: -1.5, 2022: 0.5, 2023: 3.6, 2024: 3.8, 2025: 3.0,
         2026: 2.4}


def carry_rate(year: int) -> float:
    ks = [k for k in CARRY if k <= year]
    return CARRY[max(ks)] / 100 if ks else 0.0


def load(path: str, tz="America/New_York") -> pd.DataFrame:
    r = json.load(open(path))["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    d = pd.DataFrame({"o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"]},
                     index=pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert(tz)).dropna()
    divs = r.get("events", {}).get("dividends", {})
    d["div"] = 0.0
    for v in divs.values():
        day = pd.Timestamp(v["date"], unit="s", tz="UTC").tz_convert(tz).normalize()
        m = d.index.normalize() == day
        d.loc[m, "div"] = v["amount"]
    return d


def stats(r: pd.Series, per_year: float) -> dict:
    r = r.dropna()
    if len(r) < 10:
        return {"n": len(r)}
    ann = (1 + r).prod() ** (per_year / len(r)) - 1
    eq = (1 + r).cumprod()
    return {"n": len(r), "media_%": round(r.mean() * 100, 4), "t": round(r.mean() / r.std() * np.sqrt(len(r)), 2),
            "anual_%": round(ann * 100, 1), "sharpe": round(r.mean() / r.std() * np.sqrt(per_year), 2),
            "peor_caida_%": round((eq / eq.cummax() - 1).min() * 100, 1)}


def overnight(d: pd.DataFrame) -> pd.DataFrame:
    prev_c = d["c"].shift(1)
    gap_days = (d.index.normalize().to_series().diff().dt.days).to_numpy()
    nights = (gap_days - 1) + 17.5 / 24  # 16:00 → 9:30 más los días sin sesión
    carry = np.array([carry_rate(y) for y in d.index.year]) / 365 * nights
    out = pd.DataFrame(index=d.index)
    out["noche_bruto"] = (d["o"] + d["div"]) / prev_c - 1  # el dividendo cae en la apertura: se devuelve
    out["noche_neto"] = d["o"] / prev_c - 1 - carry - COST  # futuro: sin dividendo, con financiación
    out["dia_bruto"] = d["c"] / d["o"] - 1
    out["dia_neto"] = out["dia_bruto"] - np.array([carry_rate(y) for y in d.index.year]) / 365 * 6.5 / 24 - COST
    out["comprar_y_mantener"] = (d["c"] + d["div"]) / prev_c - 1
    return out


def turn_of_month(d: pd.DataFrame) -> pd.Series:
    """Rentabilidad diaria de estar comprado del último día hábil del mes (al cierre) al 3.er día hábil."""
    idx = d.index
    month = idx.to_period("M")
    pos_in_month = pd.Series(1, index=idx).groupby(month).cumsum().to_numpy()
    last = pd.Series(month).shift(-1).to_numpy() != month.to_numpy()
    hold = np.zeros(len(d), bool)  # True si se está comprado durante la sesión que termina ese día
    for i in range(1, len(d)):
        hold[i] = last[i - 1] or (1 <= pos_in_month[i] <= 3 and not last[i])
    r = (d["c"] + d["div"]) / d["c"].shift(1) - 1
    gap = idx.normalize().to_series().diff().dt.days.to_numpy()
    carry = np.array([carry_rate(y) for y in idx.year]) / 365 * gap
    net = (d["c"] / d["c"].shift(1) - 1 - carry).where(hold)
    entries = hold & ~np.roll(hold, 1)
    net[entries] -= COST
    return net


def intraday_momentum(h: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for day, g in h.groupby(h.index.normalize()):
        first = g[(g.index.hour == 9)]
        last = g[(g.index.hour == 15)]
        prev = daily[daily.index.normalize() < day]
        if first.empty or last.empty or prev.empty:
            continue
        r1 = first["c"].iloc[0] / prev["c"].iloc[-1] - 1
        r_last = last["c"].iloc[0] / last["o"].iloc[0] - 1
        rows.append({"day": day, "r1": r1, "r_last": r_last, "ret": np.sign(r1) * r_last - COST})
    return pd.DataFrame(rows).set_index("day")


def main(folder: str) -> None:
    pd.set_option("display.width", 200)
    for sym in ("SPY", "QQQ", "IWM", "GLD"):
        d = load(os.path.join(folder, f"d_{sym}.json"))
        on = overnight(d)
        print(f"===== {sym} ({d.index[0].year}-{d.index[-1].year})")
        for col in ("noche_neto", "dia_neto", "comprar_y_mantener"):
            print(f"  {col:20s}", stats(on[col], 252))
        for a, b in ((2000, 2009), (2010, 2019), (2020, 2026), (2023, 2026)):
            m = (on.index.year >= a) & (on.index.year <= b)
            print(f"    noche {a}-{b}:", stats(on.loc[m, "noche_neto"], 252), "| día:", stats(on.loc[m, "dia_neto"], 252)["anual_%"] if m.sum() > 10 else "")
        yearly = on["noche_neto"].groupby(on.index.year).apply(lambda r: (1 + r).prod() - 1)
        print("    noche por año (%):", (yearly.tail(10) * 100).round(1).to_dict())
        tom = turn_of_month(d)
        print("  cambio de mes      ", stats(tom.fillna(0), 252), "| días invertido %.0f%%" % (tom.notna().mean() * 100))
        for a, b in ((2000, 2012), (2013, 2026)):
            m = (tom.index.year >= a) & (tom.index.year <= b)
            print(f"    cambio de mes {a}-{b}:", stats(tom[m].fillna(0), 252))
        hp = os.path.join(folder, f"h_{sym}.json")
        if os.path.exists(hp):
            im = intraday_momentum(load(hp), d)
            print("  momentum intradía (últ. 30 min)", stats(im["ret"], 252),
                  "| aciertos %.2f" % (np.sign(im["r1"]) == np.sign(im["r_last"])).mean())
        print()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/yf")
