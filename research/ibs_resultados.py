"""¿Pierden más las estrategias de acciones sueltas cuando la empresa presenta resultados con la posición abierta?
(idea `calendario-resultados`, regla fijada en research/ideas.json el 30-12-2026)

Uso: python research/ibs_resultados.py
Reglas de papel tal cual: Intel, IBS < 0,1 al cierre y venta en el primer cierre con IBS ≥ 0,1 (edge_lab/strategies/ibs_hl.py);
Tesla, compra si hoy cae > 1,5 σ de las últimas 20 sesiones y vende al cierre siguiente salvo que vuelva a cumplirse.
Resultados: 8-K punto 2.02 de la SEC (research/resultados_empresas.py); cuenta el primer cierre posterior al anuncio.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import resultados_empresas as R  # noqa: E402
from scanner.data import yahoo  # noqa: E402

COST = 0.001  # 0,05 % por lado (taker en Hyperliquid); no cambia la comparación


def first_close_after(stamps: list[str], days: pd.DatetimeIndex) -> list[pd.Timestamp]:
    """Primer cierre de Nueva York que ya conoce el anuncio (antes de las 16:00 NY: ese día; después: el siguiente)."""
    out = []
    for s in stamps:
        t = pd.Timestamp(s).tz_convert("America/New_York") if pd.Timestamp(s).tzinfo else pd.Timestamp(s).tz_localize("UTC").tz_convert("America/New_York")
        d = pd.Timestamp(t.date())
        k = days.searchsorted(d, side="left") if t.hour < 16 else days.searchsorted(d, side="right")
        if k < len(days):
            out.append(days[k])
    return out


def trades_ibs(df: pd.DataFrame, thr: float) -> list[tuple]:
    ibs = (df["close"] - df["low"]) / (df["high"] - df["low"]).replace(0, np.nan)
    out, op = [], None
    for d, x in ibs.items():
        if x != x:
            continue
        if op is None and x < thr:
            op = d
        elif op is not None and x >= thr:
            out.append((op, d))
            op = None
    return out


def trades_rev(df: pd.DataFrame, z: float = -1.5, win: int = 20) -> list[tuple]:
    r = df["close"].pct_change()
    sd = r.rolling(win).std()
    sig = r / sd
    out, op = [], None
    for d, x in sig.items():
        if x != x:
            continue
        want = x < z
        if op is None and want:
            op = d
        elif op is not None and not want:
            out.append((op, d))
            op = None
    return out


def sharpe(rets: pd.Series, days: pd.DatetimeIndex) -> float:
    s = pd.Series(0.0, index=days)
    for d, v in rets.items():
        s[d] += v
    return float(s.mean() / s.std() * math.sqrt(252)) if s.std() > 0 else float("nan")


def welch(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 2 or len(b) < 2:
        return float("nan")
    return float((a.mean() - b.mean()) / math.sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)))


def main() -> None:
    for sym, kind, start in (("INTC", "ibs", "2004-08-01"), ("TSLA", "rev", "2011-01-01")):
        df = yahoo(sym)
        df = df[df.index >= start]
        ok, stamps = R.filings(sym)
        ann = set(first_close_after(stamps, df.index))
        tr = trades_ibs(df, 0.1) if kind == "ibs" else trades_rev(df)
        rows = []
        for a, b in tr:
            ret = df["close"][b] / df["close"][a] - 1 - COST
            hit = any(a < d <= b for d in ann)
            rows.append((a, b, ret, hit))
        t = pd.DataFrame(rows, columns=["a", "b", "ret", "res"])
        print(f"\n{sym} ({'IBS < 0,1' if kind == 'ibs' else 'reversión −1,5 σ'}) · {len(ann)} resultados · {len(t)} operaciones · "
              f"{t['res'].sum()} con resultados dentro")
        for name, g in (("todo", t), ("hasta 2015", t[t["a"] < "2016-01-01"]), ("desde 2016", t[t["a"] >= "2016-01-01"])):
            w, wo = g[g["res"]]["ret"].values, g[~g["res"]]["ret"].values
            days = df.index[(df.index >= g["a"].min()) & (df.index <= g["b"].max())] if len(g) else df.index[:0]
            s_all = sharpe(g.set_index("b")["ret"], days)
            s_wo = sharpe(g[~g["res"]].set_index("b")["ret"], days)
            print(f"  {name:11} con resultados {len(w):3d} op, media {w.mean() if len(w) else float('nan'):+.2%} · sin {len(wo):4d} op, "
                  f"media {wo.mean():+.2%} · t {welch(w, wo):+.2f} · Sharpe {s_all:.2f} → sin ellas {s_wo:.2f}")
        w, wo = t[t["res"]]["ret"].values, t[~t["res"]]["ret"].values
        print(f"  peor con resultados: {np.sort(w)[:3].round(3).tolist()} · peor sin: {np.sort(wo)[:3].round(3).tolist()}")


if __name__ == "__main__":
    main()
