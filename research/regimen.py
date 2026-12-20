"""Régimen de volatilidad (idea `regimen-volatilidad`, territorio ⬜ del mapa).

Pregunta: §37 enseñó que el flujo de horas cambia de signo con el régimen. ¿Lo predice la volatilidad realizada de BTC?
Interruptor: en mercado nervioso, seguir la tendencia de 7 días; en mercado tranquilo, ir en contra.

Datos: velas diarias de los 24 perpetuos USDT de Binance de §48 (data.binance.vision, `externos.py`) y su funding real,
2021-01-01 → 2026-11-30.

Regla (fijada en research/ideas.json antes de ejecutar):
- Señal al cierre diario (00 h UTC) con datos pasados; se ejecuta al cierre (= apertura del día siguiente). Cartera igual
  por moneda (±1/24), reajuste diario. Costes 6,5 pb por unidad de rotación (×1) o 13 pb (×2), más el funding real.
- Régimen: volatilidad de 30 días de BTC frente a su mediana de los 365 días anteriores (por encima = nervioso).
- Nervioso → signo del rendimiento de 7 días; tranquilo → signo contrario.
- Diseño 2021-01 → 2023-09; validación 2023-10 → 2026-11. Pasa si: media diaria neta ×1 > 0 con t ≥ 2 en las dos
  mitades; ×2 > 0 en las dos; > 0 desde 2025-12; supera a la tendencia pura y a la reversión pura en las dos; cada pieza
  con el signo esperado en bruto en las dos; quitar los 10 mejores días no la vuelve negativa en ninguna mitad.

Segunda prueba (idea `tendencia-en-calma`, regla fijada después de ver la primera): en días tranquilos, tendencia; en
días nerviosos, fuera; medida en una cesta distinta de 30 perpetuos (CALMA), cada uno mientras cotiza.

Uso (desde la raíz): python research/regimen.py [--calma]
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import binance_funding, binance_klines  # noqa: E402

START, END = "2021-01-01", "2026-11-30"
SPLIT = pd.Timestamp("2023-10-01", tz="UTC")
LAST12 = pd.Timestamp("2025-12-01", tz="UTC")
COINS = ["BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK", "DOT", "LTC", "BCH", "ETC", "TRX", "ATOM",
         "XLM", "FIL", "UNI", "NEAR", "AAVE", "ALGO", "VET", "EOS", "XTZ"]
CALMA = ["MATIC", "APT", "ARB", "OP", "SUI", "INJ", "SAND", "MANA", "AXS", "GALA", "CRV", "SNX", "COMP", "MKR", "SUSHI",
         "1INCH", "RUNE", "KAVA", "ZEC", "DASH", "XMR", "IOTA", "NEO", "QTUM", "ICP", "FTM", "APE", "GMT", "LDO", "WLD"]
LOOK, VOLW, REGW = 7, 30, 365
COST = 0.00065  # por unidad de rotación ×1


def load(coins: list[str] = COINS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Cierres diarios y funding diario (lo que paga un largo), columnas = monedas (más BTC para el régimen)."""
    cl, fu = {}, {}
    for c in dict.fromkeys(coins + ["BTC"]):
        k = binance_klines(f"{c}USDT", "1d", START, END)
        cl[c] = k["close"]
        f = binance_funding(f"{c}USDT", START, END)["rate"]
        f.index = f.index.floor("1D")
        fu[c] = f.groupby(level=0).sum()
    idx = pd.date_range(START, END, freq="1D", tz="UTC")
    C = pd.DataFrame(cl)
    C.index = pd.DatetimeIndex(C.index).tz_localize("UTC") if C.index.tz is None else C.index
    C = C.reindex(idx)
    C = C.ffill(limit=3)  # huecos cortos; tras dejar de cotizar, NaN (fuera de la cesta)
    F = pd.DataFrame(fu).reindex(idx).fillna(0.0)
    return C, F


def run(C: pd.DataFrame, F: pd.DataFrame) -> pd.DataFrame:
    """Rendimiento diario neto de cada cartera. Índice: día del rendimiento (de cierre t−1 a cierre t)."""
    r = C.pct_change()
    btc = np.log(C["BTC"]).diff()
    vol = btc.rolling(VOLW).std()
    med = vol.shift(1).rolling(REGW).median()
    nerv = (vol > med) & med.notna()
    trend = np.sign(C / C.shift(LOOK) - 1)
    out = {}
    pos = {
        "tendencia": trend,
        "reversion": -trend,
        "interruptor": trend.where(nerv, -trend, axis=0),
        "tend_nervioso": trend.where(nerv, 0.0, axis=0),
        "rev_tranquilo": (-trend).where(~nerv, 0.0, axis=0),
    }
    valid = med.notna() & trend.notna().all(axis=1)
    for name, p in pos.items():
        w = p.fillna(0.0) / len(COINS)
        w = w.where(valid, 0.0, axis=0)
        wprev = w.shift(1).fillna(0.0)  # posición decidida al cierre de ayer, vale para el rendimiento de hoy
        gross = (wprev * r.fillna(0.0)).sum(axis=1) - (wprev * F).sum(axis=1)
        turn = (w - wprev).abs().sum(axis=1)
        out[name + "_bruto"] = gross
        out[name] = gross - COST * turn
        out[name + "_x2"] = gross - 2 * COST * turn
    df = pd.DataFrame(out)
    df["nervioso"] = nerv.shift(1)
    return df[valid.shift(1, fill_value=False)]


def run_calma(C: pd.DataFrame, F: pd.DataFrame, coins: list[str]) -> pd.DataFrame:
    """Tendencia solo en días tranquilos frente a tendencia pura, cartera igual entre las monedas que cotizan ese día."""
    r = C[coins].pct_change()
    btc = np.log(C["BTC"]).diff()
    vol = btc.rolling(VOLW).std()
    med = vol.shift(1).rolling(REGW).median()
    nerv = (vol > med) & med.notna()
    trend = np.sign(C[coins] / C[coins].shift(LOOK) - 1)
    avail = trend.notna() & C[coins].notna()
    n = avail.sum(axis=1).replace(0, np.nan)
    out = {}
    for name, p in {"tendencia": trend, "calma": trend.where(~nerv, 0.0, axis=0)}.items():
        w = p.where(avail, 0.0).fillna(0.0).div(n, axis=0).fillna(0.0)
        w = w.where(med.notna(), 0.0, axis=0)
        wprev = w.shift(1).fillna(0.0)
        gross = (wprev * r.fillna(0.0)).sum(axis=1) - (wprev * F[coins]).sum(axis=1)
        turn = (w - wprev).abs().sum(axis=1)
        out[name + "_bruto"] = gross
        out[name] = gross - COST * turn
        out[name + "_x2"] = gross - 2 * COST * turn
    df = pd.DataFrame(out)
    df["monedas"] = n.shift(1)
    return df[(med.notna() & (n > 0)).shift(1, fill_value=False) & (df.index >= pd.Timestamp("2022-01-01", tz="UTC"))]


def main_calma() -> None:
    C, F = load(CALMA)
    df = run_calma(C, F, CALMA)
    print(f"todo el periodo: calma {stats(df['calma'])}")
    for h, d in {"2022-01 → 2023-09": df[df.index < SPLIT], "2023-10 → 2026-11": df[df.index >= SPLIT],
                 "últimos 12 m": df[df.index >= LAST12]}.items():
        print(f"\n== {h} · monedas de media {d['monedas'].mean():.1f}")
        for k in ["calma", "tendencia"]:
            print(f"  {k:10s} neto {stats(d[k])} · ×2 {d[k + '_x2'].mean() * 1e4:+.1f} · bruto {d[k + '_bruto'].mean() * 1e4:+.1f}")
        s = d["calma"].sort_values()
        print(f"  calma sin los 10 mejores días: {s.iloc[:-10].mean() * 1e4:+.1f} pb/día")
    print("\nPor año (calma neto ×1, pb/día):")
    print((df["calma"].groupby(df.index.year).mean() * 1e4).round(1).to_string())


def stats(s: pd.Series) -> str:
    n = len(s)
    m = s.mean()
    t = m / (s.std() / np.sqrt(n)) if n > 1 else 0.0
    return f"{m * 1e4:+6.1f} pb/día (t {t:+.2f}, n={n})"


def main() -> None:
    C, F = load()
    df = run(C, F)
    halves = {"diseño": df[df.index < SPLIT], "validación": df[df.index >= SPLIT], "últimos 12 m": df[df.index >= LAST12]}
    for h, d in halves.items():
        print(f"\n== {h} ({d.index[0].date()} → {d.index[-1].date()}), días nerviosos {d['nervioso'].mean():.0%}")
        for k in ["interruptor", "tendencia", "reversion", "tend_nervioso", "rev_tranquilo"]:
            print(f"  {k:14s} neto {stats(d[k])} · ×2 {d[k + '_x2'].mean() * 1e4:+.1f} · bruto {d[k + '_bruto'].mean() * 1e4:+.1f}")
        # piezas en bruto, solo en sus días
        nv = d["nervioso"].astype(bool)
        print(f"  tendencia en días nerviosos (bruto): {stats(d.loc[nv, 'tendencia_bruto'])}")
        print(f"  reversión en días tranquilos (bruto): {stats(d.loc[~nv, 'reversion_bruto'])}")
        s = d["interruptor"].sort_values()
        print(f"  interruptor sin los 10 mejores días: {s.iloc[:-10].mean() * 1e4:+.1f} pb/día")
    print("\nPor año (interruptor neto ×1, pb/día):")
    print((df["interruptor"].groupby(df.index.year).mean() * 1e4).round(1).to_string())


if __name__ == "__main__":
    main_calma() if "--calma" in sys.argv else main()
