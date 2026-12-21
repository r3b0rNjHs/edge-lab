"""Régimen al revés con datos nuevos (idea `regimen-contrario`, §63).

Pregunta: la táctica «contrario» de §52b (reversión cuando la moneda está nerviosa, tendencia cuando está tranquila)
salió positiva en las dos mitades pero con t < 2 y elegida a la vista. ¿Aguanta en monedas que no se usaron para elegirla?

Regla (fijada en research/ideas.json antes de ejecutar, commit «Investigador: regla fijada para regimen-contrario»):
- Misma configuración que `regimen_b.py` (20/365/20/3, ±1 al día siguiente, igual peso, 6,5 pb ×1 y 13 pb ×2,
  funding real), sin tocar ningún parámetro.
- Universo: todos los perpetuos USDT de Binance con archivo de velas diarias de 2021-01 (incluye los retirados después),
  menos los 24 de §48/§52b y menos estables e índices. Diseño < 2023-10-01 ≤ validación.
- Pasa si: neto ×1 > 0 y ×2 > 0 en las dos mitades; t ≥ 2 ×1 en el periodo entero; gana a tendencia siempre y a
  reversión siempre en el periodo entero; y sigue > 0 ×1 en cada mitad sin sus 10 mejores días.

Uso (desde la raíz): python research/regimen_c.py
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, CACHE, _cached, binance_funding, binance_klines, binance_symbols  # noqa: E402
from pares import COINS, END, LAST12, SPLIT, START  # noqa: E402
from regimen_b import daily, positions, stats  # noqa: E402

EXCLUDE = {"USDC", "BUSD", "TUSD", "USDP", "FDUSD", "BTCDOM", "DEFI", "BTCST"}


def universe() -> list[str]:
    cands = [s for s in binance_symbols() if s.endswith("USDT") and s[:-4] not in COINS and s[:-4] not in EXCLUDE]

    def has_2021_01(s: str) -> bool:
        return _cached(f"{BV}/monthly/klines/{s}/1d/{s}-1d-2021-01.zip", CACHE) is not None

    with ThreadPoolExecutor(8) as ex:
        ok = list(ex.map(has_2021_01, cands))
    return [s for s, o in zip(cands, ok) if o]


def load(syms: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    def one(s: str):
        k = binance_klines(s, "1d", START, END)["close"]
        f = binance_funding(s, START, END)["rate"]
        f.index = f.index.floor("1D")
        return s[:-4], k, f.groupby(level=0).sum()

    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, syms))
    C = pd.DataFrame({c: k for c, k, _ in res})
    C.index = C.index.floor("1D")
    C = C.sort_index()
    F = pd.DataFrame({c: f for c, _, f in res}).reindex(C.index).fillna(0.0)
    return C, F


def main() -> None:
    syms = universe()
    print(f"Universo: {len(syms)} perpetuos: {' '.join(s[:-4] for s in syms)}")
    C, F = load(syms)
    C = C.dropna(axis=1, how="all")
    print(f"Con velas: {C.shape[1]}; días {C.index[0].date()} → {C.index[-1].date()}")
    P = positions(C)
    halves = {"diseño": lambda s: s[s.index < SPLIT], "validación": lambda s: s[s.index >= SPLIT],
              "entero": lambda s: s, "desde 2025-12": lambda s: s[s.index >= LAST12]}
    S = {}
    for name in ["contrario", "interruptor", "tendencia", "reversion"]:
        for k in (1, 2):
            s = daily(P[name], C, F, k)
            S[(name, k)] = s
            print(f"{name:12s} ×{k}: " + " | ".join(f"{h} {stats(f(s))}" for h, f in halves.items()))
    s1, s2 = S[("contrario", 1)], S[("contrario", 2)]
    d1, v1 = s1[s1.index < SPLIT], s1[s1.index >= SPLIT]
    d2, v2 = s2[s2.index < SPLIT], s2[s2.index >= SPLIT]
    t_all = s1.mean() / s1.std() * np.sqrt(len(s1))
    trim = [x.sort_values().iloc[:-10].mean() for x in (d1, v1)]
    print(f"\nSin los 10 mejores días: diseño {trim[0]*1e4:+.1f} pb, validación {trim[1]*1e4:+.1f} pb")
    c1 = d1.mean() > 0 and v1.mean() > 0 and d2.mean() > 0 and v2.mean() > 0
    c2 = t_all >= 2
    c3 = s1.mean() > S[("tendencia", 1)].mean() and s1.mean() > S[("reversion", 1)].mean()
    c4 = min(trim) > 0
    print(f"Criterios: (1) mitades ×1 y ×2 > 0: {c1} · (2) t entero {t_all:.2f} ≥ 2: {c2} · "
          f"(3) gana a tendencia y reversión: {c3} · (4) sin colas > 0: {c4}")
    print("PASA" if all((c1, c2, c3, c4)) else "NO PASA")
    # Informativo: desglose por régimen y por año
    r = C.pct_change()
    nerv = P["_nervioso"].shift(1)
    print("\nDesglose por régimen (×1, pb por moneda-día):")
    from regimen_b import COST
    for name in ["tendencia", "reversion"]:
        p = P[name].shift(1)
        turn = (p.fillna(0) - p.shift(1).fillna(0)).abs()
        net = p * r - p * F - turn * COST
        for lab, m in (("nervioso", nerv == 1), ("tranquilo", nerv == 0)):
            for h, cut in (("diseño", net.index < SPLIT), ("validación", net.index >= SPLIT)):
                v = net[m].loc[cut].stack().dropna()
                print(f"  {name:10s} {lab:9s} {h:10s}: {v.mean()*1e4:+6.1f}  (n={len(v)})")
    print("\nContrario ×1 por año:", {y: round(g.mean() * 1e4, 1) for y, g in s1.groupby(s1.index.year)})
    print("Monedas con posición por día (mediana):", int(P["contrario"].notna().sum(axis=1).median()))


if __name__ == "__main__":
    main()
