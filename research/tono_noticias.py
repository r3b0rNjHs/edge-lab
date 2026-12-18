"""¿El tono de las noticias anticipa BTC? (idea tono-noticias-btc, regla fijada el 18-12-2026 en ideas.json)

Uso: python -m research.tono_noticias ~/edge-lab-backup
Lee externos/gdelt_tono.csv (lo baja el VPS: research/recolectar.py gdelt-tono) y BTC por horas de Coinbase
(research/work/coinbase_btc_1h.csv, lo crea research/fomc.py).

Señal del día d (con datos hasta el cierre UTC de d): z = (tono_d − media de los 60 días anteriores) / desviación de
esos 60 días. Suceso si z ≤ −2 (miedo) o z ≥ +2 (euforia). Resultado: BTC del cierre UTC de d al de d+1 (d+3,
informativo), costes 13 pb. Para cada lado, la dirección (seguir o ir en contra) se elige en diseño
(2017-06 → 2021-12) y se prueba sin tocar en validación (2022-01 → 2026-11). Pasa un lado si en validación: ≥ 30
sucesos, media neta > 0 y t ≥ 2. El volumen de noticias (z del número de artículos ≥ 2) es informativo.
"""

from __future__ import annotations

import math
import os
import sys

import pandas as pd

from .fomc import coinbase_btc

COST, Z, WIN = 0.0013, 2.0, 60
SPLIT = pd.Timestamp("2022-01-01")


def zscore(s: pd.Series) -> pd.Series:
    past = s.shift(1).rolling(WIN, min_periods=WIN)
    return (s - past.mean()) / past.std()


def tstat(x: pd.Series) -> float:
    return x.mean() / (x.std() / math.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def study(sig: pd.Series, fwd: pd.Series, name: str) -> dict:
    out = {}
    for side, mask in (("miedo (z ≤ −2)", sig <= -Z), ("euforia (z ≥ +2)", sig >= Z)):
        r = fwd[mask.reindex(fwd.index, fill_value=False)].dropna()
        des, val = r[r.index < SPLIT], r[r.index >= SPLIT]
        direction = 1 if des.mean() > 0 else -1  # seguir (+1: comprar) o ir en contra, elegido en diseño
        net_d, net_v = direction * des - COST, direction * val - COST
        ok = len(val) >= 30 and net_v.mean() > 0 and tstat(net_v) >= 2
        lab = "comprar" if direction > 0 else "vender"
        print(f"{name} · {side}: diseño n {len(des)} → {lab} (neta {net_d.mean():+.3%}, t {tstat(net_d):+.2f}) · "
              f"validación n {len(val)} · neta {net_v.mean():+.3%} · t {tstat(net_v):+.2f} → "
              f"{'PASA' if ok else 'no pasa'}")
        out[side] = ok
    return out


def main() -> None:
    backup = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/edge-lab-backup")
    g = pd.read_csv(os.path.join(backup, "externos", "gdelt_tono.csv"), index_col=0, parse_dates=True).sort_index()
    g = g[(g.index >= "2017-06-01") & (g.index < "2026-12-01")]
    btc = coinbase_btc()
    daily = btc[~btc.index.duplicated()].sort_index().resample("1D").last().dropna()
    daily.index = daily.index.tz_localize(None)
    f1 = daily.shift(-1) / daily - 1
    f3 = daily.shift(-3) / daily - 1
    g = g.reindex(pd.date_range(g.index.min(), g.index.max()))  # días sin dato: vacíos (no cuentan como suceso)
    zt, zv = zscore(g.tono.dropna()).reindex(g.index), zscore(g.articulos.dropna()).reindex(g.index)
    print(f"Días con tono: {int(g.tono.notna().sum())} de {len(g)} · con número de artículos: "
          f"{int(g.articulos.notna().sum())}")
    print(f"GDELT: {len(g)} días ({g.index[0]:%Y-%m-%d} → {g.index[-1]:%Y-%m-%d}) · sucesos de tono: "
          f"{int((zt <= -Z).sum())} de miedo y {int((zt >= Z).sum())} de euforia\n")
    res = study(zt, f1, "Tono → BTC 1 día")
    print()
    study(zt, f3, "Tono → BTC 3 días (informativo)")
    study(zv, f1, "Volumen de noticias → BTC 1 día (informativo)")
    print("\nVeredicto:", "PASA " + ", ".join(k for k, v in res.items() if v) if any(res.values()) else "no pasa")


if __name__ == "__main__":
    main()
