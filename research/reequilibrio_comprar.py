"""Comprar bolsa a fin de mes solo cuando ha ido peor que los bonos, en 1986-2002 (idea reequilibrio-comprar).

Uso:  python research/reequilibrio_comprar.py [--cache carpeta]

Prueba única de lo visto en §127 con datos no mirados: ^GSPC y ^NDX con VUSTX en lugar de TLT. Regla en research/ideas.json,
fijada el 26-12-2026. x ≤ −2 puntos hasta la sesión −6; largo del cierre de −5 al de −1. Pasa si en los dos índices: neto > 0
a costes ×1 y ×2 en las dos mitades, neto > 0 sin el 5 % mejor y mejor que la media de los controles adelantados de 5 a 15
sesiones; y en ^GSPC t ≥ 1,7. Con menos de 30 casos es solo un indicio.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from flujos_obligados import COST, MIN_X, adjusted, month_trades, tstat

START, MID, END = pd.Timestamp("1986-06-01"), pd.Timestamp("1994-07-01"), pd.Timestamp("2002-08-01")


def buys(s: pd.Series, b: pd.Series, shift: int = 0) -> pd.Series:
    m = month_trades(s, b, shift)
    return m[(m.x <= -MIN_X) & (m.index >= START) & (m.index < END)].A


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/flujos_obligados"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    bond, ok = adjusted("VUSTX", cache), True
    print(f"VUSTX desde {bond.index[0]:%Y-%m-%d}")
    for sym in ("^GSPC", "^NDX"):
        s = adjusted(sym, cache)
        g = buys(s, bond)
        h = [g[g.index < MID], g[g.index >= MID]]
        net = g - COST
        trim = net.sort_values().iloc[:-max(1, int(np.ceil(len(net) * 0.05)))]
        ctl = {k: buys(s, bond, k).mean() for k in range(5, 16)}
        c = float(np.mean(list(ctl.values())))
        checks = {"mitades ×1": all(a.mean() > COST for a in h), "mitades ×2": all(a.mean() > 2 * COST for a in h),
                  "sin 5 %": trim.mean() > 0, "control": g.mean() > c}
        if sym == "^GSPC":
            checks["t ≥ 1,7"] = tstat(net) >= 1.7
        ok &= all(checks.values())
        print(f"{sym}: n {len(g)} · neto {net.mean():+.2%} (t {tstat(net):+.2f}, mediana {net.median():+.2%}, aciertos {(net > 0).mean():.0%})"
              f" · mitades {h[0].mean() - COST:+.2%} / {h[1].mean() - COST:+.2%} (n {len(h[0])}/{len(h[1])}) · sin 5 % {trim.mean():+.2%}"
              f" · peor {net.min():+.1%} · bruto {g.mean():+.2%} frente a control {c:+.2%}"
              f"\n   controles: " + " ".join(f"{k}:{v:+.2%}" for k, v in ctl.items())
              + "\n   mejores: " + ", ".join(f"{d:%Y-%m} {v:+.1%}" for d, v in net.sort_values().iloc[::-1].head(5).items())
              + f"\n   falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'}")
    print("Veredicto:", "PASA" if ok else "no pasa")


if __name__ == "__main__":
    main()
