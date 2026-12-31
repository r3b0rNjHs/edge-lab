"""La curva del miedo: VIX frente a VIX3M (ideas vix-curva-invertida y vix-curva-vuelta).

Uso:  python research/vix_curva.py [--cache carpeta]

Regla completa en research/ideas.json, fijada el 31-12-2026 antes de bajar datos. Resumen: r = VIX / VIX3M al cierre.
A) largo en SPY y QQQ cada sesión siguiente a un cierre con r ≥ 1, frente a los demás días y a los días de VIX alto sin inversión.
B) largo 10 sesiones desde el primer cierre con r < 1 tras ≥ 2 seguidos con r ≥ 1.
Coste 0,05 % ida y vuelta (y ×2) y funding de 0,025 % por noche.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flujos_obligados import adjusted, tstat  # noqa: E402

COST, FUND = 0.0005, 0.00025
SPLIT = pd.Timestamp("2017-01-01")
GAP, HOLD, MIN_RUN = 10, 10, 2


def cluster_diff(ret: np.ndarray, sig: np.ndarray, ep: np.ndarray) -> tuple[float, float]:
    """Media con señal menos media sin ella, y su t con errores agrupados por episodio (los días sin señal, uno a uno)."""
    a, b = ret[sig], ret[~sig]
    dev = pd.Series(a - a.mean()).groupby(ep[sig]).sum().to_numpy()
    k = len(dev)
    var = (dev ** 2).sum() / len(a) ** 2 * k / (k - 1) + b.var(ddof=1) / len(b)
    return a.mean() - b.mean(), (a.mean() - b.mean()) / np.sqrt(var)


def episodes(sig: np.ndarray) -> np.ndarray:
    """Número de episodio de cada día con señal (−1 sin señal): cambia tras GAP sesiones sin ella."""
    out, last, n = np.full(len(sig), -1), -10 ** 6, -1
    for i in np.flatnonzero(sig):
        n += i - last >= GAP
        out[i], last = n, i
    return out


def inverted(d: pd.DataFrame, lag: int) -> None:
    """A: la posición se decide al cierre de t (+ lag) y cobra la sesión siguiente."""
    ret = d.c.shift(-1 - lag) / d.c.shift(-lag) - 1
    ok = ret.notna().to_numpy()
    d, ret = d[ok], ret[ok].to_numpy()
    sig = (d.r >= 1).to_numpy()
    ep = episodes(sig)
    change = np.abs(np.diff(np.r_[0, sig.astype(int), 0]))       # media vuelta al entrar y otra al salir
    cost = (change[:-1] + np.where(np.arange(len(sig)) == len(sig) - 1, change[-1], 0)) * COST / 2
    exit_cost = np.r_[cost[1:], 0]                               # la salida se apunta al último día con señal
    tot = np.where(sig, cost + np.where(np.r_[sig[1:], False], 0, exit_cost), 0)
    ctl = ~sig & (d.v >= np.median(d.v[sig])).to_numpy()
    for name, m in (("todo", np.ones(len(d), bool)), ("≤2016", (d.index < SPLIT)), ("≥2017", (d.index >= SPLIT))):
        s = sig & m
        net = [ret[s].mean() - FUND - k * tot[s].mean() for k in (1, 2)]
        print(f"    {name:6} {s.sum():4} días, {len(np.unique(ep[s])):3} episodios · bruto {ret[s].mean():+.3%} · neto {net[0]:+.3%} "
              f"(×2 {net[1]:+.3%}) · resto {ret[~sig & m].mean():+.3%} · control VIX alto {ret[ctl & m].mean():+.3%} (n {(ctl & m).sum()})")
    diff, t = cluster_diff(ret, sig, ep)
    net = pd.Series(ret[sig] - FUND - tot[sig]).groupby(ep[sig]).sum().sort_values()
    best = net.index[-1]
    rest = ret[sig & (ep != best)] - FUND - tot[sig & (ep != best)]
    print(f"    señal − resto {diff:+.3%} al día, t {t:.2f} · sin el mejor episodio neto {rest.mean():+.3%} · "
          f"episodios que ganan {np.mean(net > 0):.0%} · peor episodio {net.iloc[0]:+.1%}, mejor {net.iloc[-1]:+.1%}")


def back(d: pd.DataFrame, lag: int) -> None:
    """B: ventanas de HOLD sesiones tras acabarse la inversión."""
    inv, c = (d.r >= 1).to_numpy(), d.c.to_numpy()
    fwd = np.full(len(c), np.nan)
    fwd[:len(c) - HOLD - lag] = c[lag + HOLD:] / c[lag:len(c) - HOLD] - 1
    ev, free = [], 0
    for i in range(MIN_RUN, len(c)):
        if not inv[i] and inv[i - MIN_RUN:i].all() and i >= free and not np.isnan(fwd[i]):
            ev.append(i)
            free = i + HOLD + lag
    ev, late = np.array(ev), (d.index >= SPLIT)
    x, half = fwd[ev], late[ev]
    base = np.array([np.nanmean(fwd[late]) if h else np.nanmean(fwd[~late]) for h in half])
    v, near = d.v.to_numpy(), np.zeros(len(c), bool)
    for i in ev:
        near[max(0, i - HOLD):i + HOLD + 1] = True
    pool = ~near & ~inv & ~np.isnan(fwd)
    ctl = [fwd[pool & (np.abs(v - v[i]) <= 2)] for i in ev]
    ctl_m = np.array([z.mean() if len(z) else np.nan for z in ctl])
    c1 = COST + HOLD * FUND
    for name, m in (("todo", np.ones(len(ev), bool)), ("≤2016", ~half), ("≥2017", half)):
        print(f"    {name:6} {m.sum():3} sucesos · bruto {x[m].mean():+.2%} · neto {x[m].mean() - c1:+.2%} "
              f"(×2 {x[m].mean() - c1 - COST:+.2%}) · lo normal {base[m].mean():+.2%} · mediana {np.median(x[m]):+.2%}")
    cut = np.sort(x)[:len(x) - max(1, int(np.ceil(0.05 * len(x))))]
    print(f"    exceso sobre lo normal {np.mean(x - base):+.2%}, t {tstat(x - base):.2f} · sin el 5 % mejor neto {cut.mean() - c1:+.2%} · "
          f"control con VIX parecido {np.nanmean(ctl_m):+.2%} ({np.isfinite(ctl_m).sum()} con pareja) · peor {x.min():+.1%}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="/tmp/vix_curva")
    cache = Path(ap.parse_args().cache)
    cache.mkdir(parents=True, exist_ok=True)
    v = pd.concat([adjusted("^VIX", cache), adjusted("^VIX3M", cache)], axis=1, keys=["v", "v3"]).dropna()
    print(f"VIX3M: {v.index[0].date()} a {v.index[-1].date()}, {len(v)} cierres; r ≥ 1 el {np.mean(v.v >= v.v3):.1%} de los días")
    for sym in ("SPY", "QQQ"):
        d = v.join(adjusted(sym, cache).rename("c"), how="inner")
        d["r"] = d.v / d.v3
        for lag in (0, 1):
            print(f"\n{sym} · entrada {'al cierre de la señal' if lag == 0 else 'un día tarde'}\n  A) curva invertida")
            inverted(d, lag)
            print("  B) la curva vuelve")
            back(d, lag)


if __name__ == "__main__":
    main()
