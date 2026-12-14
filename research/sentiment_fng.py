"""¿Predice el índice de miedo y codicia (alternative.me, diario desde 2018) la rentabilidad de BTC?

Uso:  python research/sentiment_fng.py <fng.json> <carpeta contado 1d>
Mide la rentabilidad de BTC en los 1, 7 y 30 días siguientes según el nivel del índice (sin mirar al futuro:
el índice de hoy frente al cierre de mañana en adelante), en 2018-2022 (diseño) y 2023-2026 (validación).
"""
import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __import__("os").path.dirname(__file__))
from basis import series  # noqa: E402

fng = pd.Series({pd.Timestamp(int(d["timestamp"]), unit="s").normalize(): int(d["value"])
                 for d in json.load(open(sys.argv[1]))["data"]}).sort_index()
btc = series(sys.argv[2], "BTCUSDT-1d-*.csv")
df = pd.DataFrame({"fng": fng, "px": btc}).dropna()
for h in (1, 7, 30):
    df[f"r{h}"] = df["px"].shift(-h) / df["px"] - 1
df["tramo"] = pd.cut(df["fng"], [0, 20, 40, 60, 80, 100], labels=["miedo extremo <20", "miedo 20-40", "neutral 40-60",
                                                                   "codicia 60-80", "codicia extrema >80"])
for name, g in (("2018-2022", df[:"2022-12-31"]), ("2023-2026", df["2023-01-01":])):
    t = g.groupby("tramo", observed=True).agg(dias=("fng", "size"), r1=("r1", "mean"), r7=("r7", "mean"), r30=("r30", "mean"))
    t[["r1", "r7", "r30"]] = (t[["r1", "r7", "r30"]] * 100).round(2)
    print(f"== {name} (media de todos los días: 7d {g['r7'].mean() * 100:.2f} %, 30d {g['r30'].mean() * 100:.2f} %)")
    print(t.to_string())
    # estrategia: comprado solo cuando el índice < 25 (compra en el pánico), mantener 30 días
    pos = (g["fng"] < 25).astype(float).rolling(30, min_periods=1).max().shift(1).fillna(0)
    r = g["px"].pct_change().fillna(0) * pos
    eq = (1 + r).cumprod()
    yrs = len(r) / 365
    print(f"   comprar con miedo < 25 y mantener 30 días: {eq.iloc[-1] ** (1 / yrs) - 1:+.1%}/año, invertido "
          f"{pos.mean():.0%} del tiempo, peor caída {(eq / eq.cummax() - 1).min():.0%} · BTC: "
          f"{(g['px'].iloc[-1] / g['px'].iloc[0]) ** (1 / yrs) - 1:+.1%}/año")
