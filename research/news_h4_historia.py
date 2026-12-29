"""H4 de las noticias con el historial (idea news-h4-historia, regla fijada el 29-12-2026 antes de calcular).

Uso:  python research/news_h4_historia.py [--cache carpeta]

Avisos de retirada de Binance desde 2022 (contado y perpetuos, los de retiradas_binance.py) y precio del perpetuo de Bybit.
Corto desde la primera operación a ≥ 2 min del aviso, 60 min, 0,10 % de costes. Cada moneda es un caso; mitades por fecha.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from externos import CACHE
from retiradas_binance import articles, bybit_symbols, bybit_window, perp_events, spot_events, spot_price

COST, HOLD, DELAY = 0.001, pd.Timedelta(minutes=60), pd.Timedelta(minutes=2)
MIN_CASES, MIN_T = 20, 2.0


def one(ev: dict, cache: Path) -> dict | None:
    t, coin = ev["t"], ev["coin"]
    try:
        s = bybit_window(coin, t - pd.Timedelta(hours=2), t + pd.Timedelta(hours=2), cache)
    except Exception:  # noqa: BLE001 — Bybit responde 403 a los días que no tiene
        return None
    if s is None or not len(s[s.index < t]):
        return None
    if ev["tipo"] == "contado":  # ¿el símbolo de Bybit es la misma moneda? (como en retiradas_binance.one)
        ref = spot_price(coin, t, cache)
        mult = 1000 if s.attrs.get("sym", "").startswith("1000") and not coin.startswith("1000") else 1
        same = s[s.index <= ref[0]] if ref else []
        if len(same) and abs(float(same.iloc[-1]) / (ref[1] * mult) - 1) > 0.05:
            return None
    pre = float(s[s.index < t].iloc[-1])
    out = {**ev, "sym": s.attrs.get("sym")}
    for lab, d in (("e1", pd.Timedelta(minutes=1)), ("e2", DELAY), ("e5", pd.Timedelta(minutes=5))):
        e = s[s.index >= t + d]
        if not len(e) or e.index[0] > t + d + pd.Timedelta(minutes=5):
            out[lab] = np.nan
            continue
        p0, t0 = float(e.iloc[0]), e.index[0]
        w = s[(s.index >= t0) & (s.index <= t0 + HOLD)]
        out[lab] = -(float(w.iloc[-1]) / p0 - 1) - COST
        if lab == "e2":
            out["antes"] = p0 / pre - 1
    return out


def tstat(x) -> float:
    x = pd.Series(x).dropna()
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=CACHE)
    a = ap.parse_args()
    arts = articles(a.cache)
    S = spot_events(arts).assign(tipo="contado")
    P = perp_events(arts, a.cache)[["t", "coin"]].assign(tipo="perpetuo")
    ev = pd.concat([S, P]).drop_duplicates(["t", "coin"]).sort_values("t").reset_index(drop=True)
    ev = ev[ev.t + pd.Timedelta(hours=2) < pd.Timestamp.now(tz="UTC")]
    bybit_symbols(a.cache)
    with ThreadPoolExecutor(3) as ex:
        rows = [r for r in ex.map(lambda e: one(e, a.cache), ev.to_dict("records")) if r]
    d = pd.DataFrame(rows).dropna(subset=["e2"]).sort_values("t").reset_index(drop=True)
    print(f"Avisos de retirada: {len(ev)} monedas ({ev.t.nunique()} avisos) · con precio en Bybit: {len(d)} ({d.t.nunique()} avisos)")
    half = d.t.iloc[len(d) // 2] if len(d) else None
    h1, h2 = d[d.t < half], d[d.t >= half]
    print(f"Mitades por fecha: hasta {half:%d-%m-%Y} {len(h1)} casos · desde entonces {len(h2)} casos\n")
    print("REGLA (entrada a 2 min, corto 60 min, 0,10 %):")
    for name, x in (("1.ª mitad", h1), ("2.ª mitad", h2), ("todo", d)):
        print(f"  {name:10s} n={len(x):3d} media {x.e2.mean():+.2%} · t {tstat(x.e2):+.2f} · mediana {x.e2.median():+.2%} · aciertos {(x.e2 > 0).mean():.0%} · peor {x.e2.min():+.1%}")
    ok = len(h2) >= MIN_CASES and h2.e2.mean() > 0 and tstat(h2.e2) >= MIN_T and h1.e2.mean() > 0
    print(f"  → {'PASA' if ok else 'NO PASA'} (≥ {MIN_CASES} casos en la 2.ª mitad, media > 0 con t ≥ {MIN_T}, y > 0 en la 1.ª)\n")
    print("Informativo (no decide):")
    g = d.groupby("t").e2.mean()
    print(f"  por aviso: {len(g)} avisos, media {g.mean():+.2%}, t {tstat(g):+.2f}")
    for lab, txt in (("e1", "entrada a 1 min"), ("e5", "entrada a 5 min")):
        print(f"  {txt}: media {d[lab].mean():+.2%} · t {tstat(d[lab]):+.2f} · mediana {d[lab].median():+.2%}")
    b = d.e2.idxmax()
    print(f"  sin la mejor ({d.coin[b]} {d.e2[b]:+.1%}): media {d.e2.drop(b).mean():+.2%} · t {tstat(d.e2.drop(b)):+.2f}")
    print(f"  movimiento ya hecho al entrar (aviso → 2 min): mediana {d.antes.median():+.1%}")
    for tipo, x in d.groupby("tipo"):
        print(f"  {tipo}: n={len(x)} media {x.e2.mean():+.2%} t {tstat(x.e2):+.2f}")
    d.to_csv(a.cache / "news_h4_historia.csv", index=False)


if __name__ == "__main__":
    main()
