"""cerebro-escaner (30-12-2026, regla fijada en research/ideas.json antes de mirar; docs/cerebro_replanteo.md, A).

Entrada: resultados del simulador en modo «todas» (fase_b.py sim con MM_TODAS=1): todas las monedas cotizadas a la vez con
lote fijo, y (moneda, hora) → veces cotizada.

  python research/cerebro_escaner.py persistencia jj.pkl sep.pkl on.pkl dic.pkl

Paso 1: ¿la moneda que dio dinero una hora lo vuelve a dar la siguiente? Correlación de Spearman entre el resultado de una
moneda-hora y el de la hora anterior de la misma moneda (cotizada las dos horas). Sigue si es ≥ 0,10 y del mismo signo en los
cuatro tramos.
"""

from __future__ import annotations

import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np


def coin_hours(path: str) -> tuple[dict, dict]:
    _, trips, quoted, _ = pickle.load(open(path, "rb"))
    ph = sorted(trips)[0]
    y = defaultdict(float)
    for t in trips[ph]:  # (entry_ts, net, fee, how, inst, pnl, hold, p0, side, notional)
        y[(t[4], int(t[0] // 3600))] += float(t[5])
    q = quoted[ph]
    return {k: y.get(k, 0.0) for k in q}, q


def spearman(a: np.ndarray, b: np.ndarray) -> float:
    from scipy.stats import spearmanr  # con empates (muchas horas dan 0)

    return float(spearmanr(a, b).statistic)


def persistencia(paths: list[str]) -> None:
    for p in paths:
        y, q = coin_hours(p)
        prev, cur = [], []
        for (inst, h), v in y.items():
            if (inst, h - 1) in y:
                prev.append(y[(inst, h - 1)])
                cur.append(v)
        prev, cur = np.array(prev), np.array(cur)
        vals = np.array(list(y.values()))
        tot = vals.sum()
        top = np.sort(vals)[::-1][: max(1, len(vals) // 10)].sum()
        # lo que daría elegir con la hora anterior: las moneda-horas cuya hora anterior fue positiva, frente a las demás
        pos = cur[prev > 0]
        rest = cur[prev <= 0]
        print(f"{Path(p).stem}: {len(y)} moneda-horas cotizadas, {len({k[0] for k in y})} monedas, total {tot:+.2f} $ "
              f"(el 10 % mejor {top:+.2f} $) · pares seguidos {len(cur)} · Spearman {spearman(prev, cur):+.3f} · "
              f"tras una hora positiva {pos.mean() if len(pos) else 0:+.4f} $/h (n {len(pos)}) · tras una no positiva "
              f"{rest.mean() if len(rest) else 0:+.4f} $/h (n {len(rest)})")


if __name__ == "__main__":
    if sys.argv[1] == "persistencia":
        persistencia(sys.argv[2:])
