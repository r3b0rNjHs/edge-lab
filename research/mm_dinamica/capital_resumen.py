"""Resumen de research/mm_dinamica/capital.sh (RESULTS §188): por tramo y capital, lo ganado y lo perdido en las operaciones cerradas,
el resultado final en dólares y en %, y la caída máxima en %."""
from __future__ import annotations

import collections
import math
import pickle
import sys
from pathlib import Path

import numpy as np


def one(f: Path, cap: float) -> tuple:
    a = pickle.load(open(f, "rb"))
    out, eq = a[1], a[3]
    nph = len(out)
    day = collections.defaultdict(float)
    pnl = []
    for trips in out.values():
        for t in trips:
            day[int(t[0] // 86400)] += t[5] / nph
            pnl.append(t[5] / nph)
    pnl = np.array(pnl)
    x = np.array([day.get(k, 0.0) for k in range(min(day), max(day) + 1)]) if day else np.zeros(1)
    c = np.cumsum(x)
    dd = float((c - np.maximum.accumulate(np.concatenate([[0], c]))[1:]).min())
    fin = float(np.mean([v - cap for v in eq.values()])) if eq else float("nan")
    sd = x.std(ddof=1) if len(x) > 1 else 0.0
    return pnl[pnl > 0].sum(), pnl[pnl < 0].sum(), fin, fin / cap * 100, dd / cap * 100, (x.mean() / (sd / math.sqrt(len(x))) if sd else float("nan"))


def main(out: Path, caps: list[str]) -> None:
    print(f"{'tramo':5} {'capital':>8} {'ganado $':>9} {'perdido $':>10} {'final $':>9} {'final %':>8} {'caída %':>8} {'t días':>7}")
    for t in ("jj", "sep", "on", "dic"):
        for c in caps:
            f = out / f"c{c}" / f"{t}_A0.pkl"
            if f.exists():
                g, p, fin, pct, dd, tt = one(f, float(c))
                print(f"{t:5} {c:>8} {g:9.2f} {p:10.2f} {fin:9.2f} {pct:8.2f} {dd:8.2f} {tt:7.2f}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2:])
