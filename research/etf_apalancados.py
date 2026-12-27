"""Compras y ventas obligadas de los ETF apalancados de una acción (ideas etf-apalancados-cierre y etf-apalancados-noche).

Uso:  python research/etf_apalancados.py [--cache carpeta]

Reglas en research/ideas.json, fijadas el 27-12-2026 antes de bajar datos. Un ETF ×2 compra antes del cierre si su acción sube y
vende si baja. Solo días con |movimiento| ≥ 5 %, desde la fecha de cada acción (START).
A) cierre: a favor del movimiento hasta las 15:30, de las 15:30 al cierre. Control: lo mismo una hora antes.
B) noche: contra el movimiento del día, del cierre a la apertura siguiente. Control: las mismas acciones antes de START.
Pasa si: neto > 0 en las dos mitades a costes ×1 y ×2, t ≥ 2,2 por días, neto > 0 sin el 2 % mejor, ≥ 100 días y mejor que el control.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from flujos_obligados import tstat

COST, MIN_R = 0.0015, 0.05
START = {"TSLA": "2023-01-01", "NVDA": "2023-07-01", "COIN": "2023-07-01", "AMD": "2024-07-01",
         "MSTR": "2025-01-01", "PLTR": "2025-01-01", "SMCI": "2025-01-01"}
SINCE, END = "2015-01-01", "2026-12-25"


def bars(sym: str, interval: str, cache: Path) -> pd.DataFrame:
    """Velas de Yahoo (ajustadas por divisiones, no por dividendos), con la hora de Nueva York."""
    f = cache / f"{sym}_{interval}.csv"
    if not f.exists():
        span = "range=730d" if interval == "1h" else "period1=1400000000&period2=9999999999"
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval={interval}&{span}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        for i in range(5):
            try:
                d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
                break
            except OSError:
                time.sleep(2 ** i)
        else:
            raise RuntimeError(sym)
        idx = pd.to_datetime(d["timestamp"], unit="s", utc=True).tz_convert("America/New_York").tz_localize(None)
        q = d["indicators"]["quote"][0]
        pd.DataFrame({"o": q["open"], "c": q["close"]}, index=idx).dropna().to_csv(f)
    return pd.read_csv(f, index_col=0, parse_dates=True)


def close_trades(h: pd.DataFrame, hour: str) -> pd.Series:
    """A favor del movimiento desde el cierre anterior hasta la vela `hour`, durante esa vela. Bruto por día."""
    h = h[~h.index.duplicated(keep="last")]
    last = h.between_time("15:30", "15:30")
    prev = pd.Series(last.c.to_numpy(), index=last.index.normalize())
    days = pd.Index(sorted(set(h.index.normalize())))
    bar = h.between_time(hour, hour)
    bar.index = bar.index.normalize()
    ref = prev.reindex(days).shift(1).reindex(bar.index)               # cierre de la sesión anterior (vacío tras media sesión)
    r = bar.o / ref - 1
    out = np.sign(r) * (bar.c / bar.o - 1)
    return out[(r.abs() >= MIN_R) & bar.index.isin(prev.index)].dropna()


def night_trades(d: pd.DataFrame) -> pd.Series:
    """Contra el movimiento del día, del cierre a la apertura siguiente. Bruto, con la fecha del cierre."""
    d = d.copy()
    d.index = d.index.normalize()
    r = d.c.pct_change()
    return (-np.sign(r) * (d.o.shift(-1) / d.c - 1))[r.abs() >= MIN_R].dropna()


def by_day(parts: dict[str, pd.Series]) -> pd.Series:
    return pd.concat(parts.values()).groupby(level=0).mean().sort_index()


def cut(s: pd.Series, a: str, b: str) -> pd.Series:
    return s[(s.index >= a) & (s.index < b)]


def judge(name: str, parts: dict[str, pd.Series], ctl: dict[str, pd.Series], halves: bool) -> None:
    g, c = by_day(parts), by_day(ctl)
    mid = g.index[len(g) // 2]
    h, net = [g[g.index < mid], g[g.index >= mid]], g - COST
    trim = net.sort_values().iloc[:-max(1, int(np.ceil(len(net) * 0.02)))]
    ch = [c[c.index < mid], c[c.index >= mid]]
    checks = {"mitades ×1": all(a.mean() > COST for a in h), "mitades ×2": all(a.mean() > 2 * COST for a in h),
              "t ≥ 2,2": tstat(net) >= 2.2, "sin 2 %": trim.mean() > 0, "≥ 100 días": len(g) >= 100,
              "control": all(a.mean() > b.mean() for a, b in zip(h, ch)) if halves else g.mean() > c.mean()}
    print(f"\n== {name}: {sum(map(len, parts.values()))} casos, {len(g)} días ({g.index[0]:%Y-%m-%d} → {g.index[-1]:%Y-%m-%d}, mitad {mid:%Y-%m-%d})"
          f"\n   bruto {g.mean():+.3%} (t {tstat(g):+.2f}) · neto {net.mean():+.3%} (t {tstat(net):+.2f}, mediana {net.median():+.2%}, aciertos {(net > 0).mean():.0%})"
          f"\n   mitades netas {h[0].mean() - COST:+.3%} / {h[1].mean() - COST:+.3%} · sin 2 % {trim.mean():+.3%} · peor {net.min():+.1%} · mejor {net.max():+.1%}"
          f"\n   control bruto {c.mean():+.3%} (t {tstat(c):+.2f}, {len(c)} días)"
          + (f", mitades {ch[0].mean():+.3%} / {ch[1].mean():+.3%}" if halves else "")
          + "\n   por acción (bruto): " + " · ".join(f"{k} {v.mean():+.2%} ({len(v)})" for k, v in parts.items())
          + f"\n   falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'} → {'PASA' if all(checks.values()) else 'no pasa'}")


def diagnose(name: str, parts: dict[str, pd.Series], ctl: dict[str, pd.Series]) -> None:
    """Informativo, visto después del resultado: peso por caso, días con una o varias acciones y diferencia con el control."""
    al = pd.concat(parts.values())
    n = al.groupby(level=0).size()
    g, c = by_day(parts), by_day(ctl)
    se = np.sqrt(g.var(ddof=1) / len(g) + c.var(ddof=1) / len(c))
    print(f"   diagnóstico {name}: por caso {al.mean():+.3%} · días con una sola acción {g[n == 1].mean():+.3%} ({(n == 1).sum()}, t {tstat(g[n == 1]):+.1f})"
          f" · con varias {g[n > 1].mean():+.3%} ({(n > 1).sum()}, t {tstat(g[n > 1]):+.1f}) · idea menos control {g.mean() - c.mean():+.3%} (t {(g.mean() - c.mean()) / se:+.1f})")
    print("   control por año (bruto): " + " ".join(f"{y}:{v.mean():+.2%}({len(v)})" for y, v in c.groupby(c.index.year))
          + "\n   idea por año (bruto): " + " ".join(f"{y}:{v.mean():+.2%}({len(v)})" for y, v in g.groupby(g.index.year)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/etf_apalancados"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    hour = {s: bars(s, "1h", cache) for s in START}
    day = {s: bars(s, "1d", cache) for s in START}
    a, ac = ({s: cut(close_trades(h, k), START[s], END) for s, h in hour.items()} for k in ("15:30", "14:30"))
    judge("A cierre", a, ac, True)
    diagnose("A", a, ac)
    b, bc = ({s: cut(night_trades(d), *((START[s], END) if k else (SINCE, START[s]))) for s, d in day.items()} for k in (1, 0))
    judge("B noche", b, bc, False)
    diagnose("B", b, bc)


if __name__ == "__main__":
    main()
