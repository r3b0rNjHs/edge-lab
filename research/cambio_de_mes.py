"""Efecto cambio de mes en SPY y QQQ (idea cambio-de-mes, regla fijada el 23-12-2026).

Uso:  python research/cambio_de_mes.py [--cache carpeta]

Comprar al cierre del penúltimo día hábil del mes y vender al cierre del tercer día hábil del mes siguiente (las sesiones
−1, +1, +2 y +3). Coste 0,20 % ida y vuelta. Diseño 1993-2009, validación 2010-2026 (después de McConnell y Xu, 2008).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scanner.data import yahoo  # noqa: E402

COST = 0.002
SPLIT = pd.Timestamp("2010-01-01")


def tstat(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 else float("nan")


def windows(close: pd.Series) -> pd.DataFrame:
    """Una fila por cambio de mes: rentabilidad de las sesiones −1..+3 (cierre de −2 → cierre de +3) y cada día suelto."""
    df = pd.DataFrame({"c": close})
    df["ym"] = df.index.to_period("M")
    df["r"] = df.c.pct_change()
    rows = []
    months = df.ym.unique()
    for a, b in zip(months[:-1], months[1:]):
        m0, m1 = df[df.ym == a], df[df.ym == b]
        if len(m0) < 3 or len(m1) < 3:
            continue
        c_in = m0.c.iloc[-2]                    # cierre del penúltimo día hábil
        c_out = m1.c.iloc[2]                    # cierre del tercer día hábil
        rows.append({"t": m1.index[0], "tom": c_out / c_in - 1, "d-1": m0.r.iloc[-1], "d+1": m1.r.iloc[0],
                     "d+2": m1.r.iloc[1], "d+3": m1.r.iloc[2]})
    return pd.DataFrame(rows).set_index("t")


def rest_mean(close: pd.Series, tom_days: set) -> float:
    """Media de 4 sesiones fuera del cambio de mes (rentabilidad diaria media fuera × 4, compuesta)."""
    r = close.pct_change().dropna()
    out = r[~r.index.isin(tom_days)]
    return (1 + out.mean()) ** 4 - 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/cambio_de_mes"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    ok_all = True
    for sym in ("SPY", "QQQ"):
        f = cache / f"{sym}.csv"
        df = pd.read_csv(f, index_col=0, parse_dates=True) if f.exists() else yahoo(sym)
        df.to_csv(f)
        close = df.close[df.index < "2026-12-01"]
        w = windows(close)
        # días que caen dentro de alguna ventana (para la media del resto)
        idx = close.index
        tom_days = set()
        for t in w.index:
            i = idx.get_loc(t)
            tom_days.update(idx[max(0, i - 1):i + 3])
        print(f"\n== {sym}: {len(w)} cambios de mes ({w.index[0]:%Y-%m} → {w.index[-1]:%Y-%m})")
        res = {}
        for lab, part, cl in (("diseño 1993-2009", w[w.index < SPLIT], close[close.index < SPLIT]),
                              ("validación 2010-2026", w[w.index >= SPLIT], close[close.index >= SPLIT]),
                              ("informativo 2018-2026", w[w.index >= "2018-01-01"], close[close.index >= "2018-01-01"])):
            net = part.tom - COST
            rest = rest_mean(cl, tom_days)
            res[lab] = (net, rest)
            print(f"  {lab}: n {len(net)} · bruto {part.tom.mean():+.2%} · neto {net.mean():+.2%} · mediana {net.median():+.2%} · "
                  f"t {tstat(net):+.2f} · ganadoras {(net > 0).mean():.0%} · 4 sesiones del resto {rest:+.2%}")
            print("     días sueltos: " + " · ".join(f"{c} {part[c].mean():+.3%}" for c in ("d-1", "d+1", "d+2", "d+3"))
                  + f" · un día cualquiera {cl.pct_change().mean():+.3%}")
        dn, _ = res["diseño 1993-2009"]
        vn, vrest = res["validación 2010-2026"]
        ok = dn.mean() > 0 and vn.mean() > 0 and tstat(vn) >= 2 and vn.mean() + COST > vrest
        ok_all &= ok
        print(f"  {sym}: {'cumple' if ok else 'NO cumple'}")
    print(f"\nVeredicto: {'PASA' if ok_all else 'no pasa'}")


if __name__ == "__main__":
    main()
