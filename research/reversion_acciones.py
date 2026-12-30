"""¿Se devuelve el movimiento corto de las acciones grandes? (ideas hueco-noche-devuelve y perdedoras-de-la-semana)

Uso:  python research/reversion_acciones.py          (baja velas de Yahoo la primera vez, ~1 min)

A) hueco-noche-devuelve: en la apertura, comprar el quinto de acciones con peor noche y vender el quinto con mejor; fuera al cierre.
   Comprobación con velas de 1 h (desde 02-2024): la misma señal, entrando a las 10:30 de Nueva York.
B) perdedoras-de-la-semana: comprar el quinto que peor va en 5 sesiones y vender el que mejor, entrando un cierre después y aguantando 5 sesiones.
Reglas en research/ideas.json, fijadas el 30-12-2026 antes de mirar.
"""
from __future__ import annotations

import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import noche_persistente as np_
import numpy as np
import pandas as pd
from flujos_obligados import tstat

END = "2026-12-29"
CACHE = Path("data/research_cache/reversion")
COST = np_.COST                                      # ida y vuelta por pata


def hourly(s: str) -> pd.DataFrame | None:
    """Precio de las 10:30 y del cierre de cada sesión, con velas de 1 h de Yahoo."""
    f = CACHE / f"{s}_1h.csv"
    if not f.exists():
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=730d&interval=1h"
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
        except Exception as e:  # noqa: BLE001 - se dice qué acción falta y se sigue
            print("sin velas de 1 h:", s, e)
            return None
        if "timestamp" not in r:
            return None
        q = r["indicators"]["quote"][0]
        t = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
        x = pd.DataFrame({"d": t.strftime("%Y-%m-%d"), "h": t.strftime("%H:%M"), "o": q["open"], "c": q["close"]}).dropna()
        g = x.groupby("d")
        pd.DataFrame({"p1030": x[x.h == "10:30"].drop_duplicates("d").set_index("d").o, "last": g.c.last()}).dropna().to_csv(f, index_label="d")
    return pd.read_csv(f, parse_dates=["d"]).set_index("d")


def verdict(name: str, g: pd.Series, cost: float, hl: pd.Series, extra: dict[str, bool]) -> None:
    n1, n2, m = g - cost, g - 2 * cost, len(g) // 2
    last, h = n1["2024":], hl["2024":] - cost
    trim = n1.sort_values().iloc[:-int(np.ceil(len(n1) * .02))]
    print(f"\n{name} (por día, 1 $ por lado)")
    for k, v in (("bruto", g), ("NETO ×1", n1), ("NETO ×2", n2), ("neto ×1, desde 2024", last), ("neto ×1, Hyperliquid 2024-26", h)):
        np_.show(k, v)
    print(f"  sin el 2 % mejor: {trim.mean() * 1e4:+.1f} pb")
    print("  bruto por año (pb):", {int(y): round(v * 1e4, 1) for y, v in g.groupby(g.index.year).mean().items()})
    checks = {"t ≥ 2,5": tstat(n1) >= 2.5, "mitades ×1": min(n1[:m].mean(), n1[m:].mean()) > 0, "mitades ×2": min(n2[:m].mean(), n2[m:].mean()) > 0,
              "sin el 2 % mejor": trim.mean() > 0, "desde 2024, t ≥ 1": last.mean() > 0 and tstat(last) >= 1, "Hyperliquid desde 2024 > 0": h.mean() > 0, **extra}
    print(f"falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'} → {'PASA' if all(checks.values()) else 'NO PASA'}")


def sleeves(c: pd.DataFrame) -> pd.Series:
    """Rendimiento diario de 5 cestas solapadas: la de la señal del cierre t entra en t+1 y sale en t+6."""
    r = c.pct_change(fill_method=None)
    r = r.where(r.abs() < .5)
    sig = -(c / c.shift(5) - 1)
    return pd.concat([np_.spread(sig.shift(k), r) for k in range(2, 7)], axis=1).mean(axis=1, skipna=False).dropna()


def main() -> None:
    np_.CACHE.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    names = sorted(set(np_.BIG) | np_.HL_ALL)
    with ThreadPoolExecutor(6) as p:
        d = {s: x for s, x in zip(names, p.map(np_.one, names)) if x is not None}
        hh = {s: x for s, x in zip(names, p.map(hourly, names)) if x is not None}
    o, c = (pd.DataFrame({s: x[k] for s, x in d.items()}).sort_index()[:END] for k in "oc")
    full = c.notna().sum(axis=1) > 50
    o, c = o[full], c[full]
    big, hl = sorted(set(np_.BIG) & set(d)), sorted(np_.HL_ALL & set(d))
    print(f"{len(big)} grandes, {len(hl)} con perpetuo en Hyperliquid, {len(hh)} con velas de 1 h; última sesión {c.index[-1].date()}")

    night = o / c.shift(1) - 1
    night = night.where(night.abs() < .5)
    day = c / o - 1
    late = pd.DataFrame({s: x["last"] / x.p1030 - 1 for s, x in hh.items()}).sort_index()[:END]
    first = pd.DataFrame({s: x.p1030 / o[s] - 1 for s, x in hh.items() if s in o}).sort_index()[:END]
    first = first.where(first.abs() < .5)
    lb = [s for s in big if s in late]
    s1030 = np_.spread(-night[lb].reindex(late.index), late[lb])
    verdict("A) hueco-noche-devuelve", np_.spread(-night[big], day[big])["2010":], 2 * COST, np_.spread(-night[hl], day[hl]),
            {"entrada a las 10:30 > 0": s1030.mean() > 2 * COST})
    np_.show("entrada 10:30, NETO ×1", s1030 - 2 * COST)
    np_.show("informativo: apertura → 10:30, bruto", np_.spread(-night[lb].reindex(first.index), first[lb]))

    verdict("B) perdedoras-de-la-semana", sleeves(c[big])["2010":], 2 * COST / 5, sleeves(c[hl]), {})


if __name__ == "__main__":
    main()
