"""Estacionalidad intradía en cripto (idea `estacionalidad-intradia-cripto`, territorio ⬜ del mapa).

Pregunta: ¿hay horas UTC con deriva sistemática en cripto? Estar largo o corto cada día en una ventana fija de horas.

Datos: velas de 1 h de los perpetuos de Binance (data.binance.vision, `externos.py`) y su funding real, 2020-01 → 2026-11.
Mercados: BTC, ETH y una cesta (media por igual) de SOL, XRP, BNB, DOGE, ADA, LINK, AVAX y LTC.

Regla (fijada en research/ideas.json antes de ejecutar):
- Ventana: entrada a la apertura de la hora h (0-23), salida L horas después (L = 1, 2, 3, 4, 6, 8), largo o corto:
  288 combinaciones por mercado.
- Coste: taker de Hyperliquid 0,045 % + 2 pb por lado = 13 pb ida y vuelta (×1) y 26 pb (×2), más el funding real de
  Binance de las liquidaciones en [entrada, salida).
- Diseño 2020-01-01 → 2023-05-31; validación 2023-06-01 → 2026-11-30. En cada mercado se elige en diseño UNA
  combinación (mayor t neta ×1) y solo esa se mide en validación.
- Pasa si en validación: media neta ×1 > 0 con t ≥ 2, media neta ×2 > 0 y positiva en los últimos 12 meses; y al revés
  (elegida en validación, medida en diseño) media neta ×1 > 0.

Uso (desde la raíz): python research/estacionalidad.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import binance_funding, binance_klines  # noqa: E402

START, END = "2020-01-01", "2026-11-30"
SPLIT = pd.Timestamp("2023-06-01", tz="UTC")
LAST12 = pd.Timestamp("2025-12-01", tz="UTC")
COST = 0.0013  # ida y vuelta ×1
LENS = (1, 2, 3, 4, 6, 8)
BASKET = ["SOLUSDT", "XRPUSDT", "BNBUSDT", "DOGEUSDT", "ADAUSDT", "LINKUSDT", "AVAXUSDT", "LTCUSDT"]
MARKETS = {"BTC": ["BTCUSDT"], "ETH": ["ETHUSDT"], "CESTA": BASKET}


def coin_returns(sym: str) -> dict[int, pd.DataFrame]:
    """Para cada L: DataFrame indexado por la hora de entrada con ret (bruto) y fund (funding que paga un largo)."""
    k = binance_klines(sym, "1h", START, END)
    op = k["open"].asfreq("1h")
    f = binance_funding(sym, START, END)["rate"]
    f.index = f.index.floor("1h")
    fh = f.groupby(level=0).sum().reindex(op.index, fill_value=0.0)
    cf = fh.cumsum()
    out = {}
    for L in LENS:
        ret = op.shift(-L) / op - 1
        fund = cf.shift(-L) - cf + fh - fh.shift(-L).fillna(0)  # liquidaciones en [t, t+L)
        out[L] = pd.DataFrame({"ret": ret, "fund": fund}).dropna()
    return out


def market_table(syms: list[str]) -> dict[int, pd.DataFrame]:
    """Rendimiento neto por operación (largo ×1, largo ×2) con media por igual entre monedas del mercado."""
    per = [coin_returns(s) for s in syms]
    res = {}
    for L in LENS:
        gross = pd.concat([p[L]["ret"] for p in per], axis=1, sort=True).mean(axis=1)
        fund = pd.concat([p[L]["fund"] for p in per], axis=1, sort=True).mean(axis=1)
        res[L] = pd.DataFrame({"gross": gross, "fund": fund}).dropna()
    return res


def net(df: pd.DataFrame, side: int, mult: float) -> pd.Series:
    return side * df["gross"] - side * df["fund"] - COST * mult


def tstat(x: pd.Series) -> float:
    return float(x.mean() / x.std(ddof=1) * np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else 0.0


def combos(tab: dict[int, pd.DataFrame]):
    for L in LENS:
        df = tab[L]
        for h in range(24):
            sub = df[df.index.hour == h]
            for side in (1, -1):
                yield (h, L, side), sub


def pick(tab, mask_fn) -> tuple:
    best, bt = None, -1e9
    for key, sub in combos(tab):
        x = net(sub[mask_fn(sub.index)], key[2], 1)
        t = tstat(x)
        if t > bt:
            best, bt = key, t
    return best, bt


def describe(sub: pd.DataFrame, side: int, mask) -> str:
    s = sub[mask]
    x1, x2 = net(s, side, 1), net(s, side, 2)
    return (f"n {len(x1)} · bruto {side * s['gross'].mean() * 1e4:+.1f} pb · neto×1 {x1.mean() * 1e4:+.1f} pb "
            f"(t {tstat(x1):+.2f}) · neto×2 {x2.mean() * 1e4:+.1f} pb")


def main() -> None:
    verdict = {}
    for name, syms in MARKETS.items():
        tab = market_table(syms)
        print(f"\n== {name} ({len(tab[1])} horas)")
        # perfil bruto por hora (informativo)
        h1 = tab[1]
        prof = h1.groupby(h1.index.hour)["gross"].mean() * 1e4
        print("  bruto medio por hora (pb): " + " ".join(f"{h}:{v:+.1f}" for h, v in prof.items()))
        d_mask = lambda i: i < SPLIT  # noqa: E731
        v_mask = lambda i: i >= SPLIT  # noqa: E731
        key, t = pick(tab, d_mask)
        h, L, side = key
        sub = tab[L][tab[L].index.hour == h]
        lado = "largo" if side == 1 else "corto"
        print(f"  1→2 elegida en diseño: {h:02d}h +{L}h {lado} (t diseño {t:+.2f})")
        print("    diseño:     " + describe(sub, side, d_mask(sub.index)))
        print("    validación: " + describe(sub, side, v_mask(sub.index)))
        print("    últ. 12 m:  " + describe(sub, side, sub.index >= LAST12))
        xv1 = net(sub[v_mask(sub.index)], side, 1)
        xv2 = net(sub[v_mask(sub.index)], side, 2)
        xl = net(sub[sub.index >= LAST12], side, 1)
        key2, t2 = pick(tab, v_mask)
        h2, L2, s2 = key2
        sub2 = tab[L2][tab[L2].index.hour == h2]
        print(f"  2→1 elegida en validación: {h2:02d}h +{L2}h {'largo' if s2 == 1 else 'corto'} (t {t2:+.2f})")
        print("    diseño:     " + describe(sub2, s2, d_mask(sub2.index)))
        xr = net(sub2[d_mask(sub2.index)], s2, 1)
        ok = xv1.mean() > 0 and tstat(xv1) >= 2 and xv2.mean() > 0 and xl.mean() > 0 and xr.mean() > 0
        verdict[name] = ok
        # cuántas combinaciones netas ×1 positivas en las dos mitades (informativo)
        both = sum(1 for k, s in combos(tab)
                   if net(s[d_mask(s.index)], k[2], 1).mean() > 0 and net(s[v_mask(s.index)], k[2], 1).mean() > 0)
        print(f"  combinaciones netas ×1 > 0 en las dos mitades: {both} de 288")
        print(f"  → {'PASA' if ok else 'no pasa'}")
    print("\nVeredicto:", verdict)


if __name__ == "__main__":
    main()
