"""Tres ideas dentro del día en el S&P 500 y el Nasdaq 100 (RESULTS §191; reglas fijadas antes en ideas.json, 30-12-2026):
idx-impulso-ultima-media-hora, idx-rango-apertura e idx-vuelta-tarde.

Uso:  python research/indices_intradia.py <carpeta con sp500.csv.gz y nasdaq100.csv.gz>   (de research/indices_minuto.py histdata)
      python research/indices_intradia.py limite <carpeta>   (idx-rango-apertura-limite; §194)
      python research/indices_intradia.py gamma <carpeta> [nombre ...]   (idx-gamma-ultima-media-hora en otros índices; §192)

Horas de Nueva York. Precio de un minuto = cierre de la última vela a esa hora o antes (como mucho 5 min atrás; si no, el día no cuenta).
Rendimiento por operación en % del nocional, sin apalancamiento. Coste de ida y vuelta: 3 pb (y 6 pb de esfuerzo).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

COSTS = (0.0003, 0.0006)


def load(path: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(path)
    t = pd.to_datetime(df.ts_utc, unit="s", utc=True).dt.tz_convert("America/New_York")
    df["date"] = t.dt.date
    df["m"] = t.dt.hour * 60 + t.dt.minute
    df = df[(df.m >= 9 * 60 + 25) & (df.m <= 16 * 60)]
    cols = range(9 * 60 + 25, 16 * 60 + 1)
    piv = {k: df.pivot_table(index="date", columns="m", values=k, aggfunc="last").reindex(columns=cols) for k in ("close", "high", "low", "open")}
    close = piv["close"].ffill(axis=1, limit=5)
    return close, piv["high"], piv["low"], piv["open"]


def M(h, m):
    return h * 60 + m


def impulso(close: pd.DataFrame) -> pd.Series:
    prev = close[M(15, 59)].shift(1)
    r1 = close[M(10, 0)] / prev - 1
    side = np.sign(r1)
    ret = side * (close[M(15, 59)] / close[M(15, 30)] - 1)
    ok = prev.notna() & close[M(10, 0)].notna() & close[M(15, 30)].notna() & close[M(15, 59)].notna() & (side != 0)
    # el día anterior tiene que ser la sesión anterior de verdad (no un hueco de datos de más de 4 días)
    d = pd.Series(pd.to_datetime(close.index), index=close.index)
    ok &= (d - d.shift(1)).dt.days <= 4
    return ret[ok]


def rango(close, high, low, opn) -> pd.Series:
    out = {}
    a, b = M(9, 30), M(9, 59)
    for day in close.index:
        hi = high.loc[day, a:b].max()
        lo = low.loc[day, a:b].min()
        if not np.isfinite(hi) or not np.isfinite(lo) or hi <= lo or not np.isfinite(close.loc[day, M(15, 59)]):
            continue
        side = 0
        for m in range(M(10, 0), M(15, 59)):
            h, l, o = high.loc[day, m], low.loc[day, m], opn.loc[day, m]
            if not np.isfinite(h):
                continue
            if side == 0:
                up, dn = h > hi, l < lo
                if up and dn:
                    break  # el mismo minuto rompe por los dos lados: sin operación (no se sabe el orden)
                if up:
                    side, entry = 1, max(hi, o)
                elif dn:
                    side, entry = -1, min(lo, o)
                else:
                    continue
                stop = lo if side == 1 else hi
                # en el mismo minuto de la entrada, si también toca el stop, peor caso
                if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                    out[day] = side * (stop / entry - 1)
                    break
                continue
            if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                px = min(stop, o) if side == 1 else max(stop, o)
                out[day] = side * (px / entry - 1)
                break
        else:
            if side:
                out[day] = side * (close.loc[day, M(15, 59)] / entry - 1)
    return pd.Series(out, dtype=float)


def rango_limite(close, high, low, opn) -> pd.Series:
    """idx-rango-apertura-limite (§194): tras la rotura, límite en el borde desde el minuto siguiente; llena si el precio lo cruza."""
    out = {}
    a, b = M(9, 30), M(9, 59)
    for day in close.index:
        hi = high.loc[day, a:b].max()
        lo = low.loc[day, a:b].min()
        if not np.isfinite(hi) or not np.isfinite(lo) or hi <= lo or not np.isfinite(close.loc[day, M(15, 59)]):
            continue
        side, filled, broke_at = 0, False, None
        for m in range(M(10, 0), M(15, 59)):
            h, l, o = high.loc[day, m], low.loc[day, m], opn.loc[day, m]
            if not np.isfinite(h):
                continue
            if side == 0:
                up, dn = h > hi, l < lo
                if up and dn:
                    break
                if up or dn:
                    side, broke_at = (1 if up else -1), m
                    entry, stop = (hi, lo) if up else (lo, hi)
                continue
            if not filled:
                if m >= M(15, 30):
                    break  # sin llenar a las 15:30: se anula
                if (side == 1 and l < lo) or (side == -1 and h > hi):
                    break  # rompe por el otro lado antes de llenarse: se anula
                if (side == 1 and l < entry) or (side == -1 and h > entry):
                    filled = True
                    if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                        out[day] = side * (stop / entry - 1)
                        break
                continue
            if (side == 1 and l <= stop) or (side == -1 and h >= stop):
                px = min(stop, o) if side == 1 else max(stop, o)
                out[day] = side * (px / entry - 1)
                break
        else:
            if filled:
                out[day] = side * (close.loc[day, M(15, 59)] / entry - 1)
    return pd.Series(out, dtype=float)


def main_limite(folder: Path) -> None:
    for name in ("sp500", "nasdaq100"):
        close, high, low, opn = load(folder / f"{name}.csv.gz")
        close = close[pd.to_datetime(close.index) >= "2011-01-01"]
        r = rango_limite(close, high, low, opn)
        yr = pd.to_datetime(r.index).year
        print(f"\n=== {name} · idx-rango-apertura-limite ({len(r)} de {len(close)} sesiones; bruto {r.mean() * 1e4:+.2f} pb)")
        for cost in (0.00015, 0.0003):
            print(f"   coste {cost * 1e4:.1f} pb  todo    {fmt(stats(r, cost))}")
        print(f"   coste 1.5 pb  2011-18 {fmt(stats(r[yr <= 2018], 0.00015))}")
        print(f"   coste 1.5 pb  2019-26 {fmt(stats(r[yr >= 2019], 0.00015))}")
        by = (r - 0.00015).groupby(yr).mean() * 1e4
        print("   por año (pb, 1,5 pb):", " ".join(f"{y}:{v:+.1f}" for y, v in by.items()))


def vuelta(close: pd.DataFrame) -> pd.Series:
    r = close[M(15, 30)] / close[M(9, 30)] - 1
    ret = -np.sign(r) * (close[M(15, 59)] / close[M(15, 30)] - 1)
    ok = (r.abs() >= 0.01) & close[M(9, 30)].notna() & close[M(15, 59)].notna()
    return ret[ok]


def stats(r: pd.Series, cost: float, cap0: float = 100.0) -> dict:
    x = r - cost
    n = len(x)
    if n < 2:
        return {"n": n}
    eq = cap0 * np.cumprod(1 + x.values)
    peak = np.maximum.accumulate(eq)
    return {"n": n, "media_pb": x.mean() * 1e4, "t": x.mean() / x.std(ddof=1) * np.sqrt(n), "gana%": (x > 0).mean() * 100,
            "peor%": x.min() * 100, "caida%": ((eq - peak) / peak).min() * 100, "final": eq[-1]}


def fmt(s: dict) -> str:
    if s["n"] < 2:
        return f"n={s['n']}"
    return (f"n {s['n']:5d} · media {s['media_pb']:+6.2f} pb · t {s['t']:+5.2f} · gana {s['gana%']:4.1f} % · peor {s['peor%']:+6.2f} % · "
            f"caída {s['caida%']:+6.1f} % · 100 → {s['final']:7.1f}")


def main(folder: Path) -> None:
    for name in ("sp500", "nasdaq100"):
        close, high, low, opn = load(folder / f"{name}.csv.gz")
        close = close[pd.to_datetime(close.index) >= "2011-01-01"]
        print(f"\n=== {name}: {len(close)} sesiones ===")
        for idea, r in (("impulso última media hora", impulso(close)), ("rango de apertura", rango(close, high, low, opn)),
                        ("vuelta de la tarde", vuelta(close))):
            print(f"-- {idea} (bruto {r.mean() * 1e4:+.2f} pb)")
            yr = pd.to_datetime(r.index).year
            for cost in COSTS:
                print(f"   coste {cost * 1e4:.0f} pb  todo    {fmt(stats(r, cost))}")
            print(f"   coste 3 pb  2011-18 {fmt(stats(r[yr <= 2018], COSTS[0]))}")
            print(f"   coste 3 pb  2019-26 {fmt(stats(r[yr >= 2019], COSTS[0]))}")
            by = (r - COSTS[0]).groupby(yr).mean() * 1e4
            print("   por año (pb, 3 pb):", " ".join(f"{y}:{v:+.1f}" for y, v in by.items()))


# hora de cada bolsa (apertura y cierre de la sesión de contado, en su hora local)
MARKETS = {"sp500": ("America/New_York", (9, 30), (16, 0)), "nasdaq100": ("America/New_York", (9, 30), (16, 0)),
           "dax": ("Europe/Berlin", (9, 0), (17, 30)), "eurostoxx": ("Europe/Berlin", (9, 0), (17, 30)),
           "ftse": ("Europe/London", (8, 0), (16, 30)), "nikkei": ("Asia/Tokyo", (9, 0), (15, 0))}


def gamma(path: Path, tz: str, op: tuple, cl: tuple) -> pd.Series:
    """Si de la apertura a 30 min del cierre se ha movido ≥ 1 %, a favor hasta 1 min antes del cierre (idx-gamma-ultima-media-hora)."""
    df = pd.read_csv(path)
    t = pd.to_datetime(df.ts_utc, unit="s", utc=True).dt.tz_convert(tz)
    df["date"] = t.dt.date
    df["m"] = t.dt.hour * 60 + t.dt.minute
    a, e = M(*op), M(*cl)
    df = df[(df.m >= a - 5) & (df.m <= e)]
    close = df.pivot_table(index="date", columns="m", values="close", aggfunc="last").reindex(columns=range(a - 5, e + 1)).ffill(axis=1, limit=5)
    p0, p1, p2 = close[a], close[e - 30], close[e - 1]
    r = p1 / p0 - 1
    ret = np.sign(r) * (p2 / p1 - 1)
    ok = (r.abs() >= 0.01) & p0.notna() & p1.notna() & p2.notna()
    out = ret[ok]
    return out[pd.to_datetime(out.index) >= "2011-01-01"]


def main_gamma(folder: Path, names: list[str]) -> None:
    for name in names:
        f = folder / f"{name}.csv.gz"
        if not f.exists():
            print(f"{name}: sin datos")
            continue
        r = gamma(f, *MARKETS[name])
        if name == "nikkei":  # la bolsa de Tokio cierra a las 15:30 desde el 05-11-2024
            late = gamma(f, "Asia/Tokyo", (9, 0), (15, 30))
            cut = pd.Timestamp("2024-11-05").date()
            r = pd.concat([r[[d < cut for d in r.index]], late[[d >= cut for d in late.index]]])
        yr = pd.to_datetime(r.index).year
        print(f"\n=== {name} · idx-gamma-ultima-media-hora (bruto {r.mean() * 1e4:+.2f} pb)")
        for cost in COSTS:
            print(f"   coste {cost * 1e4:.0f} pb  todo    {fmt(stats(r, cost))}")
        print(f"   coste 3 pb  2011-18 {fmt(stats(r[yr <= 2018], COSTS[0]))}")
        print(f"   coste 3 pb  2019-26 {fmt(stats(r[yr >= 2019], COSTS[0]))}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "limite":
        main_limite(Path(sys.argv[2]))
        raise SystemExit
    if len(sys.argv) >= 3 and sys.argv[1] == "gamma":
        main_gamma(Path(sys.argv[2]), sys.argv[3:] or ["dax", "eurostoxx", "ftse", "nikkei"])
        raise SystemExit
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
