"""Robustez del hallazgo de hl_funding.py: comprarse los mercados con funding muy NEGATIVO (los largos cobran).

- Filtro de liquidez del momento (volumen del día anterior en USD >= umbral), no el de hoy: sin sesgo de
  supervivencia por elegir los mercados que hoy tienen volumen.
- Costes: comisión + medio spread estimado, 0,10 % por lado en xyz y 0,06 % en cripto (conservador).
- Contribución por mercado y resultado quitando el mejor (¿depende de uno solo?).
Uso: python research/hl_funding_long.py <carpeta de hl_fetch.py>
"""

import glob
import json
import os
import sys

import numpy as np
import pandas as pd

D = sys.argv[1]
SPLIT = "2026-07-01"


def load():
    fund, close, vol = {}, {}, {}
    for f in glob.glob(os.path.join(D, "*.json")):
        name = os.path.basename(f)[:-5].replace("xyz_", "xyz:")
        d = json.load(open(f))
        if not d.get("daily"):
            continue
        s = pd.Series({pd.Timestamp(t, unit="ms").floor("h"): r for t, r in d["funding"]})
        fund[name] = s[~s.index.duplicated()]
        dd = pd.DataFrame(d["daily"], columns=["t", "o", "c", "v"])
        dd.index = pd.to_datetime(dd.t, unit="ms")
        close[name] = dd.c
        vol[name] = dd.v * dd.c
    F = pd.DataFrame(fund).sort_index().resample("1D").sum(min_count=12)
    C = pd.DataFrame(close).sort_index()
    V = pd.DataFrame(vol).sort_index()
    return F, C, V


def cost(name):
    return 0.0010 if name.startswith("xyz:") else 0.0006


def stats(r):
    r = r.dropna()
    if len(r) < 20:
        return "—"
    eq = (1 + r).cumprod()
    ann = eq.iloc[-1] ** (365 / len(r)) - 1
    sh = r.mean() / r.std() * np.sqrt(365) if r.std() > 0 else 0
    return (f"{ann * 100:+7.1f}%/año Sharpe {sh:4.2f} caída {(eq / eq.cummax() - 1).min() * 100:5.1f}% "
            f"días con posición {(r != 0).sum()}/{len(r)}")


def backtest(F, C, V, thr, min_vol, nmax, universe, exclude=()):
    R = C.pct_change(fill_method=None)
    sig, liq = F.shift(1), V.shift(1)
    cols = [c for c in F if c in C and c not in exclude and (universe == "todos" or (universe == "xyz") == c.startswith("xyz:"))]
    out, contrib, held = [], {}, set()
    for day in F.index[1:]:
        if day not in R.index:
            continue
        row = sig.loc[day, cols].dropna()
        lv = liq.loc[day, cols] if day in liq.index else pd.Series(dtype=float)
        ok = row[(row * 365 <= -thr) & (lv.reindex(row.index).fillna(0) >= min_vol)]
        pick = list(ok.sort_values().index[:nmax])
        if not pick and not held:
            out.append(0.0)
            continue
        w = 1 / max(1, len(pick))
        r = sum(w * ((R.at[day, p] if pd.notna(R.at[day, p]) else 0) - F.at[day, p] if pd.notna(F.at[day, p]) else 0)
                for p in pick)
        trade = set(pick) ^ held
        r -= sum(cost(p) for p in trade) * w
        for p in pick:
            contrib[p] = contrib.get(p, 0) + w * ((R.at[day, p] if pd.notna(R.at[day, p]) else 0) - (F.at[day, p] if pd.notna(F.at[day, p]) else 0))
        held = set(pick)
        out.append(r)
    idx = [d for d in F.index[1:] if d in R.index]
    return pd.Series(out, index=idx), contrib


def main():
    F, C, V = load()
    print(f"{F.shape[1]} mercados; funding diario {F.index[0]:%Y-%m-%d} → {F.index[-1]:%Y-%m-%d}")
    print("\nLargo en los mercados con funding de ayer <= −umbral anual, volumen de ayer >= mínimo, hasta N")
    for universe in ("todos", "xyz", "cripto"):
        for thr in (0.2, 0.5, 1.0):
            for min_vol in (1e5, 1e6):
                p, _ = backtest(F, C, V, thr, min_vol, 5, universe)
                print(f"{universe:6s} umbral {thr * 100:4.0f}% vol≥{min_vol / 1e6:4.1f}M  diseño {stats(p[:SPLIT])} | validación {stats(p[SPLIT:])}")
    print("\nContribución por mercado (todos, umbral 50 %, vol ≥ 1 M$), suma de rentabilidades diarias:")
    p, contrib = backtest(F, C, V, 0.5, 1e6, 5, "todos")
    top = sorted(contrib.items(), key=lambda kv: -kv[1])
    print("  mejores:", ", ".join(f"{k} {v * 100:+.0f}%" for k, v in top[:6]))
    print("  peores: ", ", ".join(f"{k} {v * 100:+.0f}%" for k, v in top[-4:]))
    ex = [k for k, _ in top[:3]]
    p2, _ = backtest(F, C, V, 0.5, 1e6, 5, "todos", exclude=ex)
    print(f"  sin los 3 mejores ({', '.join(ex)}): diseño {stats(p2[:SPLIT])} | validación {stats(p2[SPLIT:])}")
    print("\nPor meses (todos, umbral 50 %, vol ≥ 1 M$):")
    m = (1 + p).resample("ME").prod() - 1
    print("  " + " ".join(f"{i:%y-%m} {v * 100:+.0f}%" for i, v in m.items() if v != 0))


if __name__ == "__main__":
    main()
