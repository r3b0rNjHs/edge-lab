"""¿Vuelve OKX al precio de Binance cuando se separan? (idea `pares-okx-binance`, RESULTS §61)

Uso:  python research/pares_okx_binance.py [--cache carpeta de research/binance_aviso.py]

Regla fijada en research/ideas.json ANTES de mirar los datos (commit 3d38ca4). g = p_OKX/p_Binance − 1, normal = mediana de g
en los 3.600 s previos; solo segundos con operación en los dos sitios en los 5 s previos. Entrada en OKX al segundo siguiente
si |g − normal| ≥ D 3 s seguidos (D ∈ {0,3; 0,5; 1} %), hacia cerrar la diferencia; salida si |g − normal| < D/3 o a los 60 s.
Coste ×1 0,20 % ida y vuelta (×2 0,40 %). Mitades 14-17 / 18-20; elegir D en una, probar en la otra.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from binance_aviso import COINS, SPLIT, T0, T1, load  # noqa: E402

DS, COST, HOLD, PERSIST, FRESH, WIN = (0.003, 0.005, 0.01), 0.0020, 60, 3, 5, 3600


def raw_seconds(cache: Path, name: str) -> np.ndarray:
    s = pd.read_csv(cache / f"{name}.csv.gz", index_col=0).iloc[:, 0]
    return s.index.to_numpy()


def trades(coin: str, okx: pd.Series, bn: pd.Series, cache: Path) -> pd.DataFrame:
    n = T1 - T0
    fresh = np.zeros(n, bool)
    for name in (f"okx_{coin}", f"bn_{coin}"):
        has = np.zeros(n, bool)
        sec = raw_seconds(cache, name)
        sec = sec[(sec >= T0) & (sec < T1)] - T0
        has[sec] = True
        last = pd.Series(np.where(has, np.arange(n), np.nan)).ffill().to_numpy()
        ok = (np.arange(n) - last) < FRESH
        fresh = ok if name.startswith("okx") else fresh & ok
    po, pb = okx.to_numpy(), bn.to_numpy()
    g = po / pb - 1
    gs = pd.Series(np.where(fresh, g, np.nan))
    normal = gs.rolling(WIN, min_periods=WIN // 4).median().shift(1).to_numpy()
    dev = g - normal
    out = []
    for D in DS:
        big = fresh & (np.abs(dev) >= D)
        run = pd.Series(big.astype(int)).groupby((~big).cumsum()).cumsum().to_numpy()
        i, last_exit = 0, -1
        cand = np.flatnonzero(run >= PERSIST)
        for i in cand:
            if i <= last_exit or i + 1 >= n:
                continue
            side = -1 if dev[i] > 0 else 1  # OKX caro → corto en OKX
            entry = po[i + 1]
            j = i + 1
            end = min(n - 2, i + 1 + HOLD)
            while j < end and not (fresh[j] and abs(dev[j]) < D / 3):
                j += 1
            exit_px = po[j + 1]
            out.append({"coin": coin, "D": D, "t": T0 + i, "side": side, "dev": dev[i],
                        "gross": side * (exit_px / entry - 1), "secs": j + 1 - (i + 1)})
            last_exit = j + 1
    return pd.DataFrame(out)


def daily_t(e: pd.DataFrame, cost: float) -> float:
    m = (e.gross - cost).groupby([e.coin, e.t // 86400]).mean()
    return float(m.mean() / (m.std(ddof=1) / np.sqrt(len(m)))) if len(m) > 1 and m.std() > 0 else 0.0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/binance_aviso"))
    cache = ap.parse_args().cache
    e = pd.concat([trades(c, *load(cache, c), cache) for c in COINS], ignore_index=True)
    print("== Por D y mitad (media bruta y neta ×1 por operación, n, segundos medios)")
    for D in DS:
        for h, m in (("14-17", e.t < SPLIT), ("18-20", e.t >= SPLIT)):
            s = e[(e.D == D) & m]
            if len(s):
                print(f"  D={D:.1%} {h}: n={len(s)} · bruto {s.gross.mean():+.3%} · ×1 {(s.gross - COST).mean():+.3%} · "
                      f"×2 {(s.gross - 2 * COST).mean():+.3%} · {s.secs.mean():.0f} s · t {daily_t(s, COST):+.2f}")
    verdict = []
    for tr, te in (("14-17", "18-20"), ("18-20", "14-17")):
        mtr = (e.t < SPLIT) if tr == "14-17" else (e.t >= SPLIT)
        best = max(DS, key=lambda D: (e[(e.D == D) & mtr].gross - COST).mean() if len(e[(e.D == D) & mtr]) else -1)
        s = e[(e.D == best) & ~mtr]
        net = s.gross - COST
        per = net.groupby(s.coin)
        coins = per.mean()[per.size() >= 5]
        ok = (len(s) >= 100 and net.mean() > 0 and (s.gross - 2 * COST).mean() > 0 and daily_t(s, COST) >= 2
              and len(coins) > 0 and (coins > 0).mean() >= 0.5)
        verdict.append(ok)
        print(f"\n{tr}→{te}: elegida D={best:.1%} → n={len(s)} · ×1 {net.mean():+.3%} · ×2 "
              f"{(s.gross - 2 * COST).mean():+.3%} · t {daily_t(s, COST):+.2f} · monedas positivas "
              f"{int((coins > 0).sum())}/{len(coins)} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("\nPor moneda (D = 0,5 %, todo):")
    s = e[e.D == 0.005]
    print(s.assign(net=s.gross - COST).groupby("coin").agg(n=("net", "size"), bruto=("gross", "mean"),
                                                          neto=("net", "mean")).round(4).to_string())


if __name__ == "__main__":
    main()
