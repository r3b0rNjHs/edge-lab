"""Flujos obligados de calendario en la bolsa (ideas reequilibrio-previa, reequilibrio-vuelta y semana-vencimiento).

Uso:  python research/flujos_obligados.py [--cache carpeta]

Regla completa en research/ideas.json, fijada el 26-12-2026 antes de bajar datos. Resumen: x = SPY (o QQQ) menos TLT desde
el fin del mes anterior hasta la sesión −6, solo con |x| ≥ 2 puntos.
A) contra x del cierre de −5 al de −1 · B) a favor de x del cierre de −1 al de +3 · C) largo la semana del tercer viernes.
Pasa si SPY y QQQ cumplen todo: neto > 0 en las dos mitades a costes ×1 y ×2, desde 2020 y sin el 2 % mejor; t ≥ 2,4;
y mejor que el control (A y B: lo mismo 10 sesiones antes; C: las demás semanas) en las dos mitades.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

COST = 0.0015
MIN_X = 0.02
SPLIT = pd.Timestamp("2014-07-01")
START, END = pd.Timestamp("2002-08-01"), pd.Timestamp("2026-12-01")


def adjusted(sym: str, cache: Path) -> pd.Series:
    """Cierre diario con dividendos (Yahoo), por fecha de Nueva York."""
    f = cache / f"{sym}.csv"
    if not f.exists():
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&period1=0&period2=9999999999"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        for i in range(5):
            try:
                d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
                break
            except OSError:
                time.sleep(2 ** i)
        else:
            raise RuntimeError(sym)
        idx = pd.to_datetime(d["timestamp"], unit="s", utc=True).tz_convert("America/New_York").normalize().tz_localize(None)
        s = pd.Series(d["indicators"]["adjclose"][0]["adjclose"], index=idx).dropna()
        s[~s.index.duplicated(keep="last")].to_csv(f, header=["c"])
    return pd.read_csv(f, index_col=0, parse_dates=True).c


def tstat(x) -> float:
    x = np.asarray(x, dtype=float)
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 else float("nan")


def month_trades(s: pd.Series, b: pd.Series, shift: int = 0) -> pd.DataFrame:
    """Una fila por mes con la señal x y el bruto de A y B. shift: sesiones que se adelanta todo (control)."""
    d = pd.concat([s, b], axis=1, keys=["s", "b"]).dropna()
    last = np.flatnonzero(d.index.month[:-1] != d.index.month[1:])     # posición de la sesión −1 de cada mes
    S, B, rows = d.s.to_numpy(), d.b.to_numpy(), []
    for prev, end in zip(last[:-1], last[1:]):
        p0, e = prev - shift, end - shift
        if p0 < 0 or e + 3 >= len(S):
            continue
        k = e - 5                                                       # sesión −6
        x = S[k] / S[p0] - B[k] / B[p0]
        rows.append({"t": d.index[end], "x": x, "A": -np.sign(x) * (S[e] / S[e - 4] - 1),
                     "B": np.sign(x) * (S[e + 3] / S[e] - 1)})
    return pd.DataFrame(rows).set_index("t")


def weeks(s: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Rentabilidad semanal (viernes a viernes): semanas del tercer viernes y las demás."""
    w = s.groupby(s.index.to_period("W-FRI")).last().pct_change().dropna()
    fri = w.index.end_time.normalize()
    w.index = fri
    third = (fri.day >= 15) & (fri.day <= 21)
    return w[third], w[~third]


def judge(name: str, g: pd.Series, c: pd.Series) -> bool:
    """g: bruto de la idea; c: bruto del control. Imprime y aplica la regla fijada."""
    g, c = (z[(z.index >= START) & (z.index < END)] for z in (g, c))
    h = [(g[g.index < SPLIT], c[c.index < SPLIT]), (g[g.index >= SPLIT], c[c.index >= SPLIT])]
    net = g - COST
    trim = net.sort_values().iloc[:-max(1, int(np.ceil(len(net) * 0.02)))]
    checks = {
        "mitades ×1": all(a.mean() > COST for a, _ in h), "mitades ×2": all(a.mean() > 2 * COST for a, _ in h),
        "desde 2020": net[net.index >= "2020"].mean() > 0, "t ≥ 2,4": tstat(net) >= 2.4,
        "sin 2 %": trim.mean() > 0, "control": all(a.mean() > b.mean() for a, b in h)}
    print(f"  {name}: n {len(g)} · neto {net.mean():+.2%} (t {tstat(net):+.2f}, mediana {net.median():+.2%}, aciertos {(net > 0).mean():.0%})"
          f" · mitades {h[0][0].mean() - COST:+.2%} / {h[1][0].mean() - COST:+.2%} (n {len(h[0][0])}/{len(h[1][0])})"
          f" · desde 2020 {net[net.index >= '2020'].mean():+.2%} · sin 2 % {trim.mean():+.2%} · peor {net.min():+.1%}"
          f"\n     control bruto {h[0][1].mean():+.2%} / {h[1][1].mean():+.2%} (idea bruto {h[0][0].mean():+.2%} / {h[1][0].mean():+.2%})"
          f" · falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'}")
    return all(checks.values())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/flujos_obligados"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    tlt, ok = adjusted("TLT", cache), {k: True for k in "ABC"}
    for sym in ("SPY", "QQQ"):
        s = adjusted(sym, cache)
        m, ctl = month_trades(s, tlt), month_trades(s, tlt, shift=10)
        m, ctl = m[m.x.abs() >= MIN_X], ctl[ctl.x.abs() >= MIN_X]
        print(f"\n== {sym} ({s.index[0]:%Y-%m-%d} → {s.index[-1]:%Y-%m-%d})")
        for k, lab in (("A", "A previa"), ("B", "B vuelta")):
            ok[k] &= judge(lab, m[k], ctl[k])
        ok["C"] &= judge("C vencimiento", *weeks(s))
        q = m[(m.index >= START) & (m.index < END)]
        print("  informativo, neto por signo: " + " · ".join(
            f"{k} con x {'>' if sg > 0 else '<'} 0 {q[k][np.sign(q.x) == sg].mean() - COST:+.2%} (n {(np.sign(q.x) == sg).sum()},"
            f" t {tstat(q[k][np.sign(q.x) == sg] - COST):+.1f})" for k in "AB" for sg in (1, -1)))
        buy = q[q.x < 0].A - COST                                       # diagnóstico, visto después del resultado
        mid = {sh: month_trades(s, tlt, shift=sh) for sh in range(5, 16)}
        mid = {sh: z[(z.x <= -MIN_X) & (z.index >= START) & (z.index < END)].A - COST for sh, z in mid.items()}
        print(f"  diagnóstico, comprar con x < 0: mitades {buy[buy.index < SPLIT].mean():+.2%} / {buy[buy.index >= SPLIT].mean():+.2%}"
              f" (n {(buy.index < SPLIT).sum()}/{(buy.index >= SPLIT).sum()}) · desde 2020 {buy[buy.index >= '2020'].mean():+.2%}"
              f" (n {(buy.index >= '2020').sum()}) · mediana {buy.median():+.2%} · aciertos {(buy > 0).mean():.0%}"
              f" · sin los 5 mejores {buy.sort_values().iloc[:-5].mean():+.2%} · peor {buy.min():+.1%}\n     mejores: "
              + ", ".join(f"{d:%Y-%m} {v:+.1%}" for d, v in buy.sort_values().iloc[::-1].head(5).items())
              + "\n     lo mismo a mitad de mes, adelantado 5 a 15 sesiones: "
              + " ".join(f"{sh}:{z.mean():+.2%}" for sh, z in mid.items()))
    print("\nVeredicto: " + " · ".join(f"{k} {'PASA' if v else 'no pasa'}" for k, v in ok.items()))


if __name__ == "__main__":
    main()
