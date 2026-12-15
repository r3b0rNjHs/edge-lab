"""¿Exagera el precio de los perpetuos de acciones de Hyperliquid durante el fin de semana? (RESULTS §27)

Los perpetuos de xyz (acciones, índices, materias primas, divisas) cotizan 24/7, pero su mercado de referencia
cierra el fin de semana. Hipótesis fijada antes de mirar: si el movimiento del fin de semana es en parte ruido o
exageración, se corrige al abrir la bolsa el lunes.

Prueba principal (fijada de antemano):
- Movimiento del fin de semana W = precio del perpetuo el lunes a las 12:00 UTC (antes de la apertura de Nueva York,
  7:00-8:00 hora de Nueva York) / precio el viernes a las 20:00 UTC − 1.
- Resultado siguiente F = precio el lunes a las 16:00 UTC (ya abierta la bolsa) / precio a las 12:00 UTC − 1.
- Estrategia «corregir»: a las 12:00 UTC del lunes, ponerse en contra de W (corto si subió, largo si bajó) y cerrar
  a las 16:00 UTC. Rentabilidad por operación = −signo(W)·F − costes (0,029 % por lado: comisión del modo
  crecimiento + medio diferencial).
- Como todos los mercados se mueven juntos el mismo fin de semana, la t se calcula con la media de cada fin de
  semana (no con cada operación por separado).
Exploratorio (con cautela, son varias pruebas): otras horas de entrada y solo movimientos grandes (|W| > 1 %).

Uso: python -m research.hl_weekend descargar   (velas de 4 h de todos los perpetuos de xyz)
     python -m research.hl_weekend
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

INFO = "https://api.hyperliquid.xyz/info"
DIR = "research/work/hl_weekend/"
COST = 0.00009 + 0.0002
FX = {"EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "MXN", "DXY"}
COMMOD = {"GOLD", "SILVER", "CL", "BRENTOIL", "COPPER", "NATGAS", "PLATINUM", "PALLADIUM", "URANIUM", "CORN",
          "WHEAT", "SOYBEAN", "COFFEE", "SUGAR", "COCOA"}
INDEX = {"XYZ100", "SP500", "JP225", "KR200", "EWY", "EWJ", "EWT", "EWZ", "DAX", "SMH", "URNM", "XLE", "GLD"}


def post(body: dict, tries: int = 6):
    for k in range(tries):
        try:
            req = urllib.request.Request(INFO, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1:
                raise
            time.sleep(5 * (k + 1))  # límite de peticiones de Hyperliquid


def download() -> None:
    os.makedirs(DIR, exist_ok=True)
    meta = post({"type": "meta", "dex": "xyz"})
    now = int(time.time() * 1000)
    for a in meta["universe"]:
        coin = a["name"]
        if os.path.exists(DIR + coin.replace(":", "_") + ".json"):
            continue
        rows = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "4h", "startTime": 0, "endTime": now}})
        out = [[int(c["t"]), float(c["o"]), float(c["c"]), float(c["v"])] for c in rows]
        json.dump(out, open(DIR + coin.replace(":", "_") + ".json", "w"))
        print(coin, len(out))
        time.sleep(2)


def group(coin: str) -> str:
    n = coin.split(":")[1]
    return "divisa" if n in FX else "materia" if n in COMMOD else "índice/ETF" if n in INDEX else "acción"


def load() -> dict[str, pd.Series]:
    out = {}
    for f in sorted(os.listdir(DIR)):
        rows = json.load(open(DIR + f))
        if len(rows) < 200:
            continue
        s = pd.Series([r[1] for r in rows], index=pd.to_datetime([r[0] for r in rows], unit="ms"))
        out[f[:-5].replace("_", ":", 1)] = s[~s.index.duplicated()]
    return out


def weekend_table(px: dict[str, pd.Series], entry=(0, 12), base=(4, 20), exit_=(0, 16)) -> pd.DataFrame:
    """Una fila por (mercado, fin de semana). `entry`, `base`, `exit_` = (día de la semana, hora UTC) de la apertura
    de la vela de 4 h; base es el viernes anterior y entrada/salida el lunes siguiente."""
    rows = []
    for coin, s in px.items():
        mondays = s.index[(s.index.dayofweek == 0) & (s.index.hour == 0)].normalize().unique()
        for mon in mondays:
            fri = mon - pd.Timedelta(days=3) + pd.Timedelta(hours=base[1])
            t_in = mon + pd.Timedelta(days=entry[0]) + pd.Timedelta(hours=entry[1]) if entry[0] >= 0 else \
                mon + pd.Timedelta(days=entry[0]) + pd.Timedelta(hours=entry[1])
            t_out = mon + pd.Timedelta(hours=exit_[1])
            if not all(t in s.index for t in (fri, t_in, t_out)) or t_in >= t_out or t_in <= fri:
                continue
            w = s[t_in] / s[fri] - 1
            f = s[t_out] / s[t_in] - 1
            rows.append({"coin": coin, "grupo": group(coin), "semana": mon, "W": w, "F": f})
    return pd.DataFrame(rows)


def fade_stats(t: pd.DataFrame, min_abs: float = 0.0) -> dict:
    t = t[t.W.abs() > min_abs].copy()
    if t.empty:
        return {"n": 0}
    t["pnl"] = -np.sign(t.W) * t.F - 2 * COST
    wk = t.groupby("semana").pnl.mean()
    tt = wk.mean() / (wk.std() / np.sqrt(len(wk))) if len(wk) > 2 and wk.std() > 0 else np.nan
    slope = np.polyfit(t.W, t.F, 1)[0] if len(t) > 5 else np.nan
    return {"n": len(t), "semanas": len(wk), "pnl_medio": t.pnl.mean(), "t_semanas": tt,
            "aciertos": (t.pnl > 0).mean(), "pendiente_F_sobre_W": slope,
            "primera_mitad": wk.iloc[: len(wk) // 2].mean(), "segunda_mitad": wk.iloc[len(wk) // 2:].mean()}


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "descargar":
        download()
        return
    px = load()
    t = weekend_table(px)
    print(f"{len(px)} mercados · {t.semana.nunique()} fines de semana · {len(t)} observaciones · "
          f"desde {t.semana.min().date()}\n")
    print("PRUEBA PRINCIPAL: corregir el fin de semana, entrada lunes 12:00 UTC, salida 16:00 UTC")
    res = {"todos": fade_stats(t)}
    for g in sorted(t.grupo.unique()):
        res[g] = fade_stats(t[t.grupo == g])
    print(pd.DataFrame(res).T.to_string(float_format=lambda x: f"{x:.4f}"))
    print("\nExploratorio: solo fines de semana con |W| > 1 % y > 2 %")
    print(pd.DataFrame({f"|W|>{m:.0%}": fade_stats(t, m) for m in (0.01, 0.02)}).T.to_string(float_format=lambda x: f"{x:.4f}"))
    print("\nExploratorio: otras horas de entrada (salida lunes 16:00 UTC)")
    alt = {}
    for name, entry in {"domingo 20:00": (-1, 20), "lunes 00:00": (0, 0), "lunes 08:00": (0, 8), "lunes 12:00": (0, 12)}.items():
        alt[name] = fade_stats(weekend_table(px, entry=entry))
    print(pd.DataFrame(alt).T.to_string(float_format=lambda x: f"{x:.4f}"))


if __name__ == "__main__":
    main()
