"""¿Y si apalancamos la cartera de las 7 de acciones? (idea acciones-apalancamiento, regla fijada el 31-12-2026 antes de probar)

Uso: python research/apalancamiento_acciones.py

Cartera 1/7 fijo (contra_mantener.py): cada estrategia abre L/7 del capital en su perpetuo de Hyperliquid (margen aislado de 1/7).
Aproximación: el peso se mantiene a L/7 cada día que está dentro (operaciones de 1-3 días). Costes: 10 pb ida y vuelta sobre el nocional
y funding del 10 % al año sobre el nocional. Liquidación si el mínimo del día cae desde el cierre anterior más de 1/L − 0,5 %: se pierde el
margen de esa estrategia (L/7 × 1/L = 1/7 del capital) y la operación se cierra.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contra_mantener import PAPER, nervioso, summary, line, trades_ibs, trades_ibs_sma, trades_rev  # noqa: E402
from scanner.data import yahoo  # noqa: E402

LEVS = (1, 1.5, 2, 3, 4, 5)
COST, FUND = 0.001, 0.10


def load(filtro: bool):
    out = []
    for name, sym, kind, thr in PAPER:
        full = yahoo(sym)
        ok = nervioso(full)
        df = full[full.index >= "2011-01-01"]
        tr = {"ibs": lambda: trades_ibs(df, thr), "ibs200": lambda: trades_ibs_sma(df, thr), "rev": lambda: trades_rev(df, z=thr)}[kind]()
        if filtro:
            tr = [(a, b) for a, b in tr if bool(ok.get(a, False))]
        out.append((name, df, tr))
    return out


def run(books, L: float):
    idx = sorted(set().union(*[set(df.index) for _, df, _ in books]))
    idx = pd.DatetimeIndex(idx)
    r = pd.Series(0.0, index=idx)
    liq = {}
    w = L / len(books)
    for name, df, tr in books:
        ret = df["close"].pct_change()
        gap = df["low"] / df["close"].shift(1) - 1
        for a, b in tr:
            k0, k1 = df.index.get_loc(a), df.index.get_loc(b)
            r[a] -= w * COST / 2
            for k in range(k0 + 1, k1 + 1):
                d = df.index[k]
                if L > 1 and gap.iloc[k] <= -(1 / L - 0.005):
                    r[d] -= w / L
                    liq[name] = liq.get(name, 0) + 1
                    break
                r[d] += w * ret.iloc[k] - w * FUND / 252
            else:
                r[b] -= w * COST / 2
    return r, liq


def main() -> None:
    for filtro in (False, True):
        books = load(filtro)
        print(f"\n=== cartera 1/7 fijo {'CON' if filtro else 'sin'} filtro de nervios · 10 pb · funding 10 %/año ===")
        best = None
        for L in LEVS:
            r, liq = run(books, L)
            s = summary(r)
            yr = (1 + r).groupby(r.index.year).prod() - 1
            h = [summary(r[(r.index.year >= lo) & (r.index.year <= hi)])["anual"] for lo, hi in ((2011, 2018), (2019, 2026))]
            g = np.log1p(r).mean() * 252
            ok = s["caida"] >= -0.35 and yr.min() >= -0.25 and min(h) > 0
            print(f"  L {L:3}: {line('', s).strip()} · peor año {yr.min():+.1%} ({yr.idxmin()}) · mitades {h[0]:+.1%} / {h[1]:+.1%} · "
                  f"liquidaciones {liq or 0} → {'vale' if ok else 'no vale'}")
            if best is None or g > best[1]:
                best = (L, g)
        # Kelly continuo con la cartera 1×: L* = media / varianza de los rendimientos diarios en exceso (sin costes extra)
        r1, _ = run(books, 1)
        mu, var = r1.mean() * 252, r1.var() * 252
        print(f"  Kelly teórico (sin colas ni liquidaciones): L* ≈ {mu / var:.1f} · media Kelly ≈ {mu / var / 2:.1f} · "
              f"la L de la lista que más crece: {best[0]}")


if __name__ == "__main__":
    main()
