"""Compra obligada de los ETF apalancados al cierre, solo cuando se mueve una acción sola (idea etf-apalancados-solitaria).

Uso:  python research/etf_solitaria.py [--cache carpeta]

Regla en research/ideas.json, fijada el 27-12-2026. Dieciséis acciones no miradas en §138. A favor del movimiento (|r| ≥ 5 % del
cierre anterior a las 15:30), de las 15:30 al cierre, solo los días en que exactamente una de las dieciséis cumple. Coste 0,08 % (×2 =
0,16 %), comprobado antes con research/hl_acciones_spread.py. Control: la misma operación una hora antes, con la misma condición a esa hora.
Pasa si: neto > 0 en las dos mitades a ×1 y ×2 y en los últimos 12 meses a ×1; t ≥ 2; neto > 0 sin el 2 % mejor; ≥ 100 días; y mejor
en bruto que el control en las dos mitades.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from etf_apalancados import bars, close_trades
from flujos_obligados import tstat
from hl_acciones_spread import SYMS

COST, END = 0.0008, "2026-12-28"          # hasta el último día completo


def table(hour: dict[str, pd.DataFrame], k: str) -> pd.DataFrame:
    """Bruto por día y acción de todas las que cumplen a la hora `k` (columna n: cuántas cumplen ese día)."""
    t = pd.concat({s: close_trades(h, k) for s, h in hour.items()}, names=["sym", "dia"]).rename("g").reset_index()
    t = t[t.dia < END]
    return t.assign(n=t.groupby("dia").g.transform("size")).sort_values("dia")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/etf_solitaria"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        hour = dict(zip(SYMS, ex.map(lambda s: bars(s, "1h", cache), SYMS)))
    print("datos:", " ".join(f"{s}:{h.index[0]:%y-%m-%d}→{h.index[-1]:%y-%m-%d}" for s, h in hour.items()))
    alln, allc = table(hour, "15:30"), table(hour, "14:30")
    one, ctl = alln[alln.n == 1], allc[allc.n == 1]
    g, c = one.set_index("dia").g, ctl.set_index("dia").g
    net, mid = g - COST, g.index[len(g) // 2]
    h, ch = [g[g.index < mid], g[g.index >= mid]], [c[c.index < mid], c[c.index >= mid]]
    y = net[net.index >= pd.Timestamp(END) - pd.DateOffset(years=1)]
    trim = net.sort_values().iloc[:-max(1, int(np.ceil(len(net) * .02)))]
    checks = {"mitades ×1": all(x.mean() > COST for x in h), "mitades ×2": all(x.mean() > 2 * COST for x in h), "12 meses": y.mean() > 0,
              "t ≥ 2": tstat(net) >= 2, "sin 2 %": trim.mean() > 0, "≥ 100 días": len(g) >= 100,
              "control": all(a.mean() > b.mean() for a, b in zip(h, ch))}
    print(f"{len(g)} días ({g.index[0]:%Y-%m-%d} → {g.index[-1]:%Y-%m-%d}, mitad {mid:%Y-%m-%d})")
    print(f"bruto {g.mean():+.3%} (t {tstat(g):+.2f}) · neto {net.mean():+.3%} (t {tstat(net):+.2f}, mediana {net.median():+.3%}, aciertos {(net > 0).mean():.0%})")
    print(f"mitades netas ×1 {h[0].mean() - COST:+.3%} / {h[1].mean() - COST:+.3%} · ×2 {h[0].mean() - 2 * COST:+.3%} / {h[1].mean() - 2 * COST:+.3%}")
    print(f"últimos 12 meses {y.mean():+.3%} ({len(y)}) · sin 2 % {trim.mean():+.3%} · peor {net.min():+.1%} · mejor {net.max():+.1%}")
    print(f"control bruto {c.mean():+.3%} (t {tstat(c):+.2f}, {len(c)}), mitades {ch[0].mean():+.3%} / {ch[1].mean():+.3%}")
    print(f"falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'} → {'PASA' if all(checks.values()) else 'no pasa'}")
    print("\nInformativo (no decide):")
    print("por acción, bruto:", " · ".join(f"{s} {x.g.mean():+.2%} ({len(x)})" for s, x in one.groupby("sym")))
    print("por año, bruto:", " · ".join(f"{k}: {v.mean():+.3%} ({len(v)})" for k, v in g.groupby(g.index.year)))
    many = alln[alln.n > 1].groupby("dia").g.mean()
    print(f"días con varias a la vez, bruto {many.mean():+.3%} (t {tstat(many):+.2f}, {len(many)} días)")


if __name__ == "__main__":
    main()
