"""Corto en los minutos siguientes a un aviso de Upbit — idea `upbit-retiradas-minutos` (RESULTS §56).

Regla fijada antes en research/ideas.json (commit «Investigador: regla fijada para upbit-retiradas-minutos»):
- Sucesos: los de §53b (`upbit_retiradas_corto.sucesos`) con perpetuo USDT de Binance.
- Corto a la apertura de la primera vela de 1 min que empieza ≥ 5 min después de la publicación en Upbit
  (`first_listed_at`); salida al cierre a H ∈ {15, 60, 240} min. Resultado = −movimiento − costes (×1 = 20 pb,
  ×2 = 40 pb ida y vuelta); sin funding.
- 4 grupos × 3 plazos = 12 configuraciones. Corte por la mediana de la fecha; la mejor de una mitad se prueba en la otra,
  en los dos sentidos. Pasa si en las dos: media > 0 con ×1 y ×2, mediana > 0, t por días ≥ 2, ≥ 30 sucesos, ninguna
  moneda > 30 % de la ganancia.
- Informativo: entrada a +0, +2, +10 y +30 min, deriva de los 60 min previos y 2025-2026.

Uso: python research/upbit_minutos.py ../edge-lab-backup
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, CACHE, KCOLS, _cached, _csv_from_zip, binance_symbols  # noqa: E402
from upbit_retiradas_corto import COST, TIPOS, grupo, sucesos  # noqa: E402

HS = (15, 60, 240)
LAG = 5
LAGS_INFO = (0, 2, 10, 30)


def klines_1m_day(sym: str, day: str) -> pd.DataFrame:
    """Velas de 1 min de un día (archivo diario: existen también para meses ya cerrados)."""
    data = _cached(f"{BV}/daily/klines/{sym}/1m/{sym}-1m-{day}.zip", CACHE)
    if not data:
        return pd.DataFrame()
    df = _csv_from_zip(data).set_axis(KCOLS, axis=1)
    ts = pd.to_numeric(df["open_time"])
    ts = ts.where(ts < 1e14, ts // 1000)
    df.index = pd.to_datetime(ts, unit="ms", utc=True)
    return df[["open", "close"]].apply(pd.to_numeric)


def velas(sym: str, ts: pd.Timestamp) -> pd.DataFrame:
    days = sorted({(ts + pd.Timedelta(minutes=m)).strftime("%Y-%m-%d") for m in (-61, 0, 30 + 240 + 2)})
    parts = [klines_1m_day(sym, d) for d in days]
    parts = [p for p in parts if not p.empty]
    if not parts:
        return pd.DataFrame()
    k = pd.concat(parts)
    return k[~k.index.duplicated()].sort_index()


def medir(ev: pd.DataFrame) -> pd.DataFrame:
    perps = set(binance_symbols())
    out = []
    for r in ev.itertuples():
        bsym = next((s for s in (f"{r.sym}USDT", f"1000{r.sym}USDT") if s in perps), None)
        if not bsym:
            continue
        k = velas(bsym, r.ts)
        if k.empty:
            continue
        first = r.ts.ceil("min")  # primera vela de 1 min que empieza en o después del aviso
        row = {"ts": r.ts, "sym": r.sym, "tipo": r.tipo}
        for lag in (LAG,) + LAGS_INFO:
            e = (r.ts + pd.Timedelta(minutes=lag)).ceil("min")
            if e not in k.index:
                continue
            p0 = k.loc[e, "open"]
            for h in HS:
                x = e + pd.Timedelta(minutes=h - 1)
                if x in k.index:
                    row[f"r{lag}_{h}"] = -(k.loc[x, "close"] / p0 - 1)
        pre = first - pd.Timedelta(minutes=60)
        if pre in k.index and first in k.index:
            row["pre60"] = k.loc[first, "open"] / k.loc[pre, "open"] - 1
        if f"r{LAG}_15" in row:
            out.append(row)
    return pd.DataFrame(out)


def stats(d: pd.DataFrame, col: str, c: int) -> dict:
    x = d[col].dropna() - COST[c] if col in d else pd.Series(dtype=float)
    if len(x) < 2:
        return {"n": len(x), "mean": np.nan, "med": np.nan, "t": np.nan, "top": np.nan}
    days = x.groupby(d.loc[x.index, "ts"].dt.date).mean()
    sd = days.std(ddof=1)
    t = days.mean() / sd * np.sqrt(len(days)) if len(days) > 1 and sd > 0 else np.nan
    by = x.groupby(d.loc[x.index, "sym"]).sum()
    top = by.max() / x.sum() if x.sum() > 0 else np.nan
    return {"n": len(x), "mean": x.mean(), "med": x.median(), "t": t, "top": top}


def fmt(s: dict) -> str:
    return f"{s['mean']*100:+.2f} % med {s['med']*100:+.2f} t {s['t']:+.2f} n {s['n']}"


def main(copia: Path) -> None:
    ev = sucesos(copia)
    d = medir(ev)
    print(f"sucesos con velas de 1 min de Binance: {len(d)} · "
          + " · ".join(f"{t} {int((d.tipo == t).sum())}" for t in TIPOS))
    cut = d.ts.sort_values().iloc[len(d) // 2]
    halves = {"1": d[d.ts < cut], "2": d[d.ts >= cut]}
    print(f"corte: {cut:%Y-%m-%d}")
    configs = [(g, h) for g in ("todos",) + TIPOS for h in HS]
    print(f"\nConfiguraciones (entrada +{LAG} min, ×1; mitad 1 | mitad 2):")
    for g, h in configs:
        print(f"  {g:10s} {h:3d} min | " + " | ".join(fmt(stats(grupo(halves[k], g), f"r{LAG}_{h}", 1)) for k in "12"))
    for a, b in (("1", "2"), ("2", "1")):
        best = max(configs, key=lambda gh: np.nan_to_num(stats(grupo(halves[a], gh[0]), f"r{LAG}_{gh[1]}", 1)["mean"], nan=-9))
        col = f"r{LAG}_{best[1]}"
        s1, s2 = stats(grupo(halves[b], best[0]), col, 1), stats(grupo(halves[b], best[0]), col, 2)
        ok = (s1["mean"] > 0 and s2["mean"] > 0 and s1["med"] > 0 and s1["t"] >= 2 and s1["n"] >= 30
              and (np.isnan(s1["top"]) or s1["top"] <= 0.3))
        print(f"\nElegida en {a}: {best} → en {b}: ×1 {s1['mean']*100:+.2f} % ×2 {s2['mean']*100:+.2f} % "
              f"mediana {s1['med']*100:+.2f} % t {s1['t']:+.2f} n {s1['n']} top {s1['top']:.2f} → "
              f"{'cumple' if ok else 'no cumple'}")
    print("\nInformativo — llegar tarde (todos, ×1, mitad 1 | mitad 2):")
    for lag in sorted((LAG,) + LAGS_INFO):
        for h in HS:
            print(f"  +{lag:2d} min {h:3d} min | " + " | ".join(fmt(stats(halves[k], f"r{lag}_{h}", 1)) for k in "12"))
    print("\nInformativo — bruto (sin costes) entrando a +0 y +5, todos:")
    for lag in (0, LAG):
        for h in HS:
            x = d[f"r{lag}_{h}"].dropna()
            print(f"  +{lag} min {h:3d} min: {x.mean()*100:+.2f} % med {x.median()*100:+.2f} n {len(x)}")
    pre = d.pre60.dropna()
    print(f"\nDeriva 60 min ANTES del aviso: {pre.mean()*100:+.2f} % med {pre.median()*100:+.2f} n {len(pre)}")
    rec = d[d.ts >= "2025-01-01"]
    for h in HS:
        print(f"2025-26 +{LAG} min {h} min: {fmt(stats(rec, f'r{LAG}_{h}', 1))}")
    print("\nCasos que más mueven (+5 min, 60 min, bruto):")
    z = d.dropna(subset=[f"r{LAG}_60"]).sort_values(f"r{LAG}_60")
    for r in pd.concat([z.head(5), z.tail(5)]).itertuples():
        print(f"  {r.ts:%Y-%m-%d %H:%M:%S} {r.sym:8s} {r.tipo:10s} +0/60 {getattr(r, 'r0_60', np.nan)*100:+.1f} % "
              f"+5/60 {getattr(r, 'r5_60')*100:+.1f} %")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "../edge-lab-backup"))
