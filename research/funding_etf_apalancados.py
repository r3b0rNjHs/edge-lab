"""Cobrar el funding de los perpetuos de ETF apalancados de Hyperliquid, cubierto con su subyacente (idea funding-etf-apalancados).

Uso:  python research/funding_etf_apalancados.py bajar      (historial y spreads a la caché; ~3 min por el límite de la API)
      python research/funding_etf_apalancados.py            (la prueba; regla en research/ideas.json, fijada el 28-12-2026)

Cada cierre de Nueva York: 1 $ en el ETF y −L $ en el subyacente, hasta el cierre siguiente. El lado lo da el funding neto de los 7 días
anteriores. El precio de las dos patas sale de la misma vela de 1 h del perpetuo.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from flujos_obligados import tstat
from hl_acciones_spread import post

PAIRS = {"SOXL": ("SMH", 3), "SOXS": ("SMH", -3), "KORU": ("EWY", 3), "MUU": ("MU", 2), "SNXX": ("SNDK", 2)}
CACHE, FEE, END = Path("data/research_cache/funding_etf"), 0.00009, pd.Timestamp("2026-12-28")     # hasta el 27-12 incluido
HOL = ["2026-09-07", "2026-11-26", "2026-11-27", "2026-12-24", "2026-12-25"]                       # sin sesión o media sesión
SYMS = sorted(set(PAIRS) | {u for u, _ in PAIRS.values()})


def download() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    now = int(time.time() * 1000)
    first = {}
    for s in [*PAIRS, *(x for x in SYMS if x not in PAIRS)]:
        k = post({"type": "candleSnapshot", "req": {"coin": f"xyz:{s}", "interval": "1h", "startTime": 0, "endTime": now}})
        pd.DataFrame({"t": [x["t"] for x in k], "c": [float(x["c"]) for x in k]}).to_csv(CACHE / f"{s}_1h.csv", index=False)
        first[s] = k[0]["t"]
    start = {**{e: first[e] for e in PAIRS}}
    for e, (u, _) in PAIRS.items():
        start[u] = min(start.get(u, now), first[e])
    for s in SYMS:
        t, rows = start[s] - 8 * 86_400_000, []
        while True:
            h = post({"type": "fundingHistory", "coin": f"xyz:{s}", "startTime": t})
            rows += [(x["time"], float(x["fundingRate"])) for x in h]
            if len(h) < 500:
                break
            t = h[-1]["time"] + 1
            time.sleep(1.5)
        pd.DataFrame(rows, columns=["t", "f"]).to_csv(CACHE / f"{s}_funding.csv", index=False)
    half = {s: [] for s in SYMS}
    for _ in range(5):
        for s in SYMS:
            b, a = (float(x[0]["px"]) for x in post({"type": "l2Book", "coin": f"xyz:{s}"})["levels"])
            half[s].append((a / b - 1) / 2)
        time.sleep(2)
    (CACHE / "medio_spread.json").write_text(json.dumps({s: float(np.median(v)) for s, v in half.items()}))


def load(s: str) -> tuple[pd.Series, pd.Series]:
    """Precio al cierre de cada hora (índice: hora en que acaba la vela) y funding por hora."""
    ny = lambda t: pd.to_datetime(t, unit="ms", utc=True).dt.floor("h").dt.tz_convert("America/New_York").dt.tz_localize(None)
    k, f = pd.read_csv(CACHE / f"{s}_1h.csv"), pd.read_csv(CACHE / f"{s}_funding.csv")
    dedup = lambda x: x[~x.index.duplicated(keep="last")]
    return dedup(pd.Series(k.c.to_numpy(), index=ny(k.t) + pd.Timedelta(hours=1))), dedup(pd.Series(f.f.to_numpy(), index=ny(f.t)))


def pair(e: str, half: dict[str, float]) -> pd.DataFrame:
    u, lev = PAIRS[e]
    (pe, fe), (pu, fu) = load(e), load(u)
    px = pd.concat({"e": pe, "u": pu}, axis=1, sort=True).dropna()
    net_f = (-fe + lev * fu).dropna()                                     # lo que cobra tener +1 ETF y −lev subyacente, por hora
    d = px[px.index.hour == 16]
    d = d[(d.index.day_of_week < 5) & ~d.index.strftime("%Y-%m-%d").isin(HOL) & (d.index < END)]
    ce, cu, rows, pos = FEE + half[e], FEE + half[u], [], (0.0, 0.0)
    for a, b in zip(d.index[:-1], d.index[1:]):
        past = net_f[(net_f.index > a - pd.Timedelta(days=7)) & (net_f.index <= a)]
        if len(past) < 150:
            continue
        w = px[(px.index >= a) & (px.index <= b)]
        if (w.pct_change().abs() > 0.6).any().any():
            print("salto de escala:", e, a)
            continue
        side = 1.0 if past.sum() > 0 else -1.0
        tgt = (side, -side * lev)
        cost = abs(tgt[0] - pos[0]) * ce + abs(tgt[1] - pos[1]) * cu
        re, ru = d.e[b] / d.e[a] - 1, d.u[b] / d.u[a] - 1
        rel = w / w.iloc[0]
        fund = -tgt[0] * (fe.reindex(w.index[1:]) * rel.e).sum() - tgt[1] * (fu.reindex(w.index[1:]) * rel.u).sum()
        pos = (tgt[0] * (1 + re), tgt[1] * (1 + ru))
        rows.append((b.normalize(), side, tgt[0] * re + tgt[1] * ru, fund, cost))
    return pd.DataFrame(rows, columns=["dia", "lado", "precio", "fund", "coste"]).set_index("dia")


def main() -> None:
    half = json.loads((CACHE / "medio_spread.json").read_text())
    print("spread (pb):", {s: round(v * 2e4, 1) for s, v in half.items()})
    parts = {e: pair(e, half) for e in PAIRS}
    ok = 0
    for e, x in parts.items():
        n = x.precio + x.fund - x.coste
        ok += n.mean() > 0
        print(f"{e:5} {len(x):3} ses. · por sesión: precio {x.precio.mean():+.3%} funding {x.fund.mean():+.3%} coste {x.coste.mean():.3%} → neto "
              f"{n.mean():+.3%} (t {tstat(n):+.2f}, peor {n.min():+.1%}, mejor {n.max():+.1%}) · largo del ETF {(x.lado > 0).mean():.0%}")
    p = pd.concat(parts).groupby(level=1)[["precio", "fund", "coste"]].mean()
    n1, n2 = p.precio + p.fund - p.coste, p.precio + p.fund - 2 * p.coste
    m = len(p) // 2
    trim = n1.sort_values().iloc[:-max(1, int(np.ceil(len(n1) * .02)))]
    fshare = (p.fund - p.coste).mean() / n1.mean()
    checks = {"mitades ×1": min(n1[:m].mean(), n1[m:].mean()) > 0, "mitades ×2": min(n2[:m].mean(), n2[m:].mean()) > 0, "t ≥ 2": tstat(n1) >= 2,
              "sin 2 %": trim.mean() > 0, "≥ 90 sesiones": len(p) >= 90, "≥ 3 parejas": ok >= 3, "funding ≥ mitad": n1.mean() > 0 and p.fund.mean() / n1.mean() >= .5}
    eq = n1.cumsum()
    print(f"\nCARTERA {len(p)} sesiones ({p.index[0]:%Y-%m-%d} → {p.index[-1]:%Y-%m-%d}), por 1 $ de ETF y sesión: precio {p.precio.mean():+.3%} · funding "
          f"{p.fund.mean():+.3%} (t {tstat(p.fund):+.1f}) · coste {p.coste.mean():.3%}\nneto ×1 {n1.mean():+.3%} (t {tstat(n1):+.2f}, mediana {n1.median():+.3%}, "
          f"días ganadores {(n1 > 0).mean():.0%}) · ×2 {n2.mean():+.3%}\nmitades ×1 {n1[:m].mean():+.3%} / {n1[m:].mean():+.3%} · ×2 {n2[:m].mean():+.3%} / "
          f"{n2[m:].mean():+.3%} · sin 2 % {trim.mean():+.3%}\npeor día {n1.min():+.1%} · caída máxima {(eq - eq.cummax()).min():+.1%} · funding menos coste / neto {fshare:.0%}")
    print(f"falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'} → {'PASA' if all(checks.values()) else 'no pasa'}")


if __name__ == "__main__":
    download() if sys.argv[1:] == ["bajar"] else main()
