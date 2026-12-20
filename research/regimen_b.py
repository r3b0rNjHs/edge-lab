"""Régimen de volatilidad (idea `regimen-volatilidad`, territorio ⬜ del mapa).

Pregunta: ¿gana más cambiar de táctica según el mercado esté nervioso o tranquilo que usar siempre la misma?

Datos: velas diarias de los 24 perpetuos USDT de Binance de `research/pares.py` y su funding real,
2021-01-01 → 2026-11-30 (data.binance.vision, `externos.py`).

Regla (fijada en research/ideas.json antes de ejecutar):
- Volatilidad = desviación de los rendimientos diarios (log) de los últimos 20 días. «Nervioso» si supera su mediana
  de los 365 días anteriores (solo pasado); si no, «tranquilo».
- Tendencia: signo del rendimiento de 20 días. Reversión: contra el signo del rendimiento de 3 días.
- Señal al cierre del día d; posición (±1) todo el día d+1, cartera de igual peso entre las monedas con dato.
- Interruptor: tendencia en nervioso, reversión en tranquilo. Costes: 6,5 pb por unidad de cambio de posición (×1) y
  13 pb (×2); el funding real se paga o se cobra según el lado.
- Diseño 2021-01 → 2023-09; validación 2023-10 → 2026-11. Pasa si el interruptor gana neto ×1 con t ≥ 2 en las dos
  mitades, ×2 > 0 en las dos, positivo desde 2025-12-01 y supera a tendencia siempre y a reversión siempre en las dos.
  Lo contrario (reversión en nervioso, tendencia en tranquilo) se informa; si ganara, sería una idea nueva (indicio).

Uso (desde la raíz): python research/regimen_b.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import binance_funding, binance_klines  # noqa: E402
from pares import COINS, END, LAST12, SPLIT, START  # noqa: E402

VOL_W, MED_W, TREND_W, REV_W = 20, 365, 20, 3
COST = 0.00065  # por unidad de cambio de posición, ×1


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cierres diarios y funding diario (lo que paga un largo), columnas = monedas."""
    cl, fu = {}, {}
    for c in COINS:
        cl[c] = binance_klines(f"{c}USDT", "1d", START, END)["close"]
        f = binance_funding(f"{c}USDT", START, END)["rate"]
        f.index = f.index.floor("1D")
        fu[c] = f.groupby(level=0).sum()
    C = pd.DataFrame(cl)
    C.index = C.index.floor("1D")
    F = pd.DataFrame(fu).reindex(C.index).fillna(0.0)
    return C, F


def positions(C: pd.DataFrame) -> dict[str, pd.DataFrame]:
    lr = np.log(C).diff()
    vol = lr.rolling(VOL_W).std()
    med = vol.shift(1).rolling(MED_W, min_periods=MED_W).median()
    valid = vol.notna() & med.notna()
    nerv = (vol > med) & valid
    trend = np.sign(np.log(C).diff(TREND_W)).where(valid)
    rev = (-np.sign(np.log(C).diff(REV_W))).where(valid)
    return {
        "interruptor": trend.where(nerv, rev).where(valid),
        "contrario": rev.where(nerv, trend).where(valid),
        "tendencia": trend,
        "reversion": rev,
        "_nervioso": nerv.where(valid),
    }


def daily(pos: pd.DataFrame, C: pd.DataFrame, F: pd.DataFrame, k: float) -> pd.Series:
    """Rendimiento diario neto de la cartera de igual peso. pos al cierre de d → se aplica al día d+1."""
    r = C.pct_change()
    p = pos.shift(1)  # posición mantenida durante el día
    turn = (p.fillna(0) - p.shift(1).fillna(0)).abs()
    net = p * r - p * F - turn * COST * k
    return net.where(p.notna()).mean(axis=1).dropna()


def stats(s: pd.Series) -> str:
    if len(s) < 2:
        return "—"
    t = s.mean() / s.std() * np.sqrt(len(s))
    return f"{s.mean()*1e4:+6.1f} pb/día  t {t:+5.2f}  n={len(s)}"


def main() -> None:
    C, F = load()
    P = positions(C)
    halves = {"diseño": lambda s: s[s.index < SPLIT], "validación": lambda s: s[s.index >= SPLIT],
              "desde 2025-12": lambda s: s[s.index >= LAST12]}
    for name in ["interruptor", "contrario", "tendencia", "reversion"]:
        for k in (1, 2):
            s = daily(P[name], C, F, k)
            print(f"{name:12s} ×{k}: " + " | ".join(f"{h} {stats(f(s))}" for h, f in halves.items()))
    # Desglose por régimen: cada táctica en días nerviosos y tranquilos (×1, por moneda-día)
    r = C.pct_change()
    print("\nDesglose por régimen (×1, media por moneda-día, pb):")
    nerv = P["_nervioso"].shift(1)
    for name in ["tendencia", "reversion"]:
        p = P[name].shift(1)
        turn = (p.fillna(0) - p.shift(1).fillna(0)).abs()
        net = p * r - p * F - turn * COST
        for lab, m in (("nervioso", nerv == 1), ("tranquilo", nerv == 0)):
            for h, cut in (("diseño", net.index < SPLIT), ("validación", net.index >= SPLIT)):
                v = net[m].loc[cut].stack()
                print(f"  {name:10s} {lab:9s} {h:10s}: {v.mean()*1e4:+6.1f}  (n={len(v)})")
    # Por año, interruptor ×1
    s = daily(P["interruptor"], C, F, 1)
    print("\nInterruptor ×1 por año:", {y: round(g.mean() * 1e4, 1) for y, g in s.groupby(s.index.year)})
    s = daily(P["tendencia"], C, F, 1)
    print("Tendencia ×1 por año:  ", {y: round(g.mean() * 1e4, 1) for y, g in s.groupby(s.index.year)})


if __name__ == "__main__":
    main()
