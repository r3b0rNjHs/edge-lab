"""¿El empujón del cambio de mes llega de noche? (idea cambio-de-mes-noche, regla fijada el 23-12-2026)

Uso:  python research/cambio_de_mes_noche.py CARPETA   (con SPY.csv y QQQ.csv: columnas open, close; las de §79)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

SPLIT = pd.Timestamp("2010-01-01")


def welch_t(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    return float((a.mean() - b.mean()) / np.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main() -> None:
    folder = Path(sys.argv[1])
    ok = True
    for sym in ("SPY", "QQQ"):
        d = pd.read_csv(folder / f"{sym}.csv", index_col=0, parse_dates=True).sort_index()
        night = d.open / d.close.shift(1) - 1
        day = d.close / d.open - 1
        first = pd.Series(d.index.month, index=d.index) != pd.Series(d.index.month, index=d.index).shift(1)
        df = pd.DataFrame({"night": night, "day": day, "first": first}).dropna()
        df = df.iloc[1:]  # el primer registro no tiene mes anterior
        print(f"\n== {sym}")
        for lab, g in (("diseño 1993-2009", df[df.index < SPLIT]), ("validación 2010-2026", df[df.index >= SPLIT])):
            f, o = g[g["first"]], g[~g["first"]]
            t = welch_t(f.night, o.night)
            print(f"  {lab}: noche del cambio de mes {f.night.mean():+.3%} (n {len(f)}) · noche normal {o.night.mean():+.3%} · "
                  f"t de la diferencia {t:+.2f} · día del primer día {f.day.mean():+.3%} (normal {o.day.mean():+.3%})")
            ok = ok and f.night.mean() > o.night.mean() and (lab.startswith("diseño") or t >= 2)
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
