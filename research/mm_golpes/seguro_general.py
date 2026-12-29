"""seguro-caida-general (regla fijada el 29-12, research/ideas.json): ¿conviene que el seguro de la v23 NO venda cuando cae todo el mercado?

Uso (desde research/):  EDGE_SACUDON_DIR=<carpeta de sacudon_corto.py bajar> [EDGE_SACUDON_2026=1] python mm_golpes/seguro_general.py

Bajada brusca = vela de 1 min a ≤ −5 % (todas las separadas ≥ 30 min, como §158/§165). Caída general = BTCUSDT a ≤ −1 % de su máximo de los
5 min anteriores en ese minuto. Valor de NO vender = movimiento de la moneda de τ = t + 6 min a τ + 72 h (vender cuesta además 13 pb).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sacudon_corto as sc  # noqa: E402

GEN = -0.01


def events(sym, b):
    o, _, c, _ = np.load(sc.OUT / f"{sym}.npy")
    r = np.full(sc.N, np.nan); r[1:] = c[1:] / c[:-1] - 1
    out, prev = [], -10 ** 9
    for t in np.flatnonzero((r <= -sc.MOVE) & (r > -0.5)):
        gap, prev = t - prev, t
        e = t + sc.WAIT
        if gap < 30 or not (sc.A0 <= t < sc.A1) or e + sc.HOLD >= sc.N or not (np.isfinite(o[e]) and np.isfinite(o[e + sc.HOLD])):
            continue
        w = b[max(0, t - 5):t + 1]
        btc = float(b[t] / np.nanmax(w) - 1) if np.isfinite(w).any() and np.isfinite(b[t]) else np.nan
        out.append((sym, int(t), btc, float(o[e + sc.HOLD] / o[e] - 1), float(o[e + 1440] / o[e] - 1)))
    return out


def tday(x, g):
    df = pd.DataFrame({"x": x, "g": g}).groupby("g").x.mean()
    return df.mean() / (df.std(ddof=1) / np.sqrt(len(df))) if len(df) > 2 else np.nan


def main():
    syms = (sc.OUT / "muestra.txt").read_text().split()
    b = np.load(sc.OUT / "BTCUSDT.npy")[2]
    d = pd.DataFrame([e for s in syms for e in events(s, b)], columns=["sym", "t", "btc", "mv72", "mv24"])
    d["dia"] = pd.to_datetime((d.t + sc.T0) * 60, unit="s").dt.strftime("%F")
    d["gen"] = d.btc <= GEN
    mid = sc.MID
    print(f"bajadas bruscas: {len(d)} en {d.dia.nunique()} días · con caída general (BTC ≤ −1 % en 5 min): {d.gen.sum()} en {d[d.gen].dia.nunique()} días")
    for lab, g in [("caída general", d[d.gen]), ("solo la moneda", d[~d.gen])]:
        if not len(g):
            continue
        h1, h2 = g[g.t < mid], g[g.t >= mid]
        print(f"  {lab}: {len(g)} · 72 h media {g.mv72.mean():+.2%} (t por días {tday(g.mv72, g.dia):+.2f}) · mediana {g.mv72.median():+.2%} · "
              f"suben {100*(g.mv72 > 0).mean():.0f} % · 24 h media {g.mv24.mean():+.2%} · mitades {h1.mv72.mean():+.2%} ({len(h1)}) / {h2.mv72.mean():+.2%} ({len(h2)})")
    g = d[d.gen]
    if len(g):
        print("  días con caída general (bajadas, media 72 h):", " · ".join(f"{k} {x.mv72.mean():+.1%} ({len(x)})" for k, x in g.groupby("dia")))
        s = g[~g.dia.isin(["2025-10-10", "2025-10-11"])]
        if len(s):
            print(f"  caída general sin el 10/11-10-2025: {len(s)} · media {s.mv72.mean():+.2%} (t por días {tday(s.mv72, s.dia):+.2f}) · mediana {s.mv72.median():+.2%}")
    d.to_csv(sc.OUT / "seguro_general.csv", index=False)


if __name__ == "__main__":
    main()
