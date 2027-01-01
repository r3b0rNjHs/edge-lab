"""El filtro de calma y el 3× de §212 con las 20 monedas grandes de cada momento (idea mechas-calma-lista-entonces, 01-01-2027).

  python research/mechas_calma_lista.py <carpeta de mechas_arriba.py bajar>

Las cuentas son las de `mechas_apalancadas.py` sin tocar (`sim`, `line`, costes y margen de mantenimiento); solo cambia la lista.
"""
from __future__ import annotations

import collections, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import mechas_apalancadas as ma  # noqa: E402
from externos import _csv_from_zip  # noqa: E402
from mechas_arriba import need  # noqa: E402

K, M = 0.03, 60


def read(p):
    df = _csv_from_zip(p.read_bytes()); t = pd.to_numeric(df.iloc[:, 0]).to_numpy(float)
    t = np.where(t > 1e14, t // 1e6, t // 1e3).astype(np.int64); _, u = np.unique(t, return_index=True)
    return t[u], pd.to_numeric(df.iloc[:, 3]).to_numpy(float)[u], pd.to_numeric(df.iloc[:, 4]).to_numpy(float)[u]


def one(a):
    folder, s, m = a; p = folder / "min" / f"{s}-1m-{m}.zip"
    if not p.stat().st_size:
        return []
    t, lo, cl = read(p); out, free = [], -1
    for i in np.flatnonzero((lo[1:] < cl[:-1] * (1 - K)) & (np.diff(t) == 60)) + 1:
        if t[i] <= free:
            continue
        j = np.searchsorted(t, t[i] + 60 * M, side="right") - 1  # serie cortada o fin de mes: último cierre
        px = cl[i - 1] * (1 - K); out.append((int(t[i]), cl[j] / px - 1 - ma.COST, lo[i:j + 1].min() / px - 1, s)); free = t[i] + 60 * M
    return out


def btc15(folder):
    c = {}
    for p in sorted((folder / "min").glob("BTCUSDT-1m-*.zip")):
        t, _, cl = read(p); c.update(zip(t.tolist(), cl.tolist()))
    return lambda t: (c[t - 60] / c[t - 960] - 1) if t - 60 in c and t - 960 in c else 0.0


if __name__ == "__main__":
    F = Path(sys.argv[1]); n, _ = need(F)
    with ProcessPoolExecutor(4) as ex:
        x = sorted((y for r in ex.map(one, [(F, s, m) for s, m in n], chunksize=8) for y in r), key=lambda y: (y[0], y[3]))
    b = btc15(F); T = np.array([y[0] for y in x]); S = np.array([y[3] for y in x]); tr = []
    for t, r, mae, s in x:
        a, e = np.searchsorted(T, t - 1800), np.searchsorted(T, t)
        tr.append((t, r, mae, b(t) > ma.CALM_BTC and not np.any(S[a:e] != s), s))
    for tag, a, e in (("2023-01 → 2026-11", "2023-01-01", "2026-12-01"), ("2025-01 → 2026-11", "2025-01-01", "2026-12-01"), ("2020-02 → 2022-12", "2020-02-01", "2023-01-01")):
        q = [y for y in tr if pd.Timestamp(a).timestamp() <= y[0] < pd.Timestamp(e).timestamp()]
        print(f"\n== {tag}")
        for name, c in (("con calma", True), ("sin calma", False)):
            z = [y for y in q if y[3] == c]; r = np.array([y[1] for y in z]); m = np.array([y[2] for y in z])
            print(f"{name}: {len(z)} compras · media {r.mean():+.2%} · ganan {np.mean(r > 0):.0%} · "
                  + " · ".join(f"liquida a {L}× {np.mean(m <= -(1/L - ma.MMR)):.1%} ({np.sum(m <= -(1/L - ma.MMR))})" for L in (2, 3, 5)))
            if c:
                h = [y for y in z if y[2] <= -(1 / 3 - ma.MMR)]; print("   liquidadas con calma a 3×:", ", ".join(f"{y[4][:-4]} {pd.Timestamp(y[0], unit='s').date()} {y[2]:+.0%}" for y in h[:25]))
        d = {0.03: [y[:4] for y in q]}
        for name, tiers, rat in (("hoy en papel: 10 % a 1×", [(K, .10, 1)], False), ("todo el capital a 1×", [(K, 1., 1)], False),
                                 ("calma 33 % a 3×", [(K, .33, 3, 1)], False), ("calma 50 % a 3× + trinquete", [(K, .50, 3, 1)], True)):
            print(f"{name:28s}", ma.line(d, tiers, 0.0, rat))
            if rat:  # ¿cuándo se queda sin dinero la parte que opera? (el trinquete deja fuera lo apartado)
                last = max(ma.sim(d, tiers, 0.0, rat)[3]); print("   último día con operaciones:", pd.Timestamp(last * 86400, unit="s").date())
    full = collections.defaultdict(set)
    for s, m, k, _ in json.loads((F / "volumen.json").read_text()):
        if k >= pd.Period(m).days_in_month:
            full[s].add(m)
    q = [y for y in tr if y[0] >= pd.Timestamp("2023-01-01").timestamp()]; age = lambda y: sum(z < str(pd.Timestamp(y[0], unit="s").date())[:7] for z in full[y[4]])  # noqa: E731
    print("\n== informativo, 2023-26, compras con calma según los meses que llevaba cotizando la moneda")
    for name, f in (("≥ 12 meses", lambda a: a >= 12), ("< 12 meses", lambda a: a < 12)):
        z = [y for y in q if y[3] and f(age(y))]; m = np.array([y[2] for y in z]); r = np.array([y[1] for y in z])
        print(f"{name}: {len(z)} compras de {len({y[4] for y in z})} monedas · media {r.mean():+.2%} · liquida a 3×: {np.sum(m <= -(1/3 - ma.MMR))} ({np.mean(m <= -(1/3 - ma.MMR)):.1%})")
