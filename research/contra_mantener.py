"""¿Ganan las estrategias de acciones en papel a simplemente comprar y mantener lo mismo? (TikTok n.º 3, 31-12-2026)

Uso: python research/contra_mantener.py [desde=2011-01-01]
     python research/contra_mantener.py cartera [desde]   (cartera-acciones-compartida)
     python research/contra_mantener.py parado [desde]    (acciones-capital-parado)

Reglas de papel tal cual (edge_lab/strategies/ibs_hl.py), con datos diarios de Yahoo: IBS < umbral al cierre → comprar al cierre (Alibaba, solo con el cierre sobre su media de 200),
vender en el primer cierre con IBS ≥ umbral; Tesla: compra si hoy cae > 1,5 σ de las últimas 20 sesiones, vende al cierre siguiente
salvo que se repita. Coste 10 pb ida y vuelta (esfuerzo: 20). Se compara con comprar y mantener el mismo valor: crecimiento al año,
Sharpe, caída máxima, el año 2022 y la ganancia por día invertido (la estrategia solo está dentro una parte del tiempo).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ibs_resultados import trades_ibs, trades_rev  # noqa: E402
from scanner.data import yahoo  # noqa: E402

PAPER = (("ibs_hl", "QQQ", "ibs", 0.3), ("ibs_hl_ewy", "EWY", "ibs", 0.3), ("ibs_hl_smh", "SMH", "ibs", 0.3),
         ("ibs_hl_intc", "INTC", "ibs", 0.1), ("ibs_hl_soxl", "SOXL", "ibs", 0.1), ("ibs_hl_baba", "BABA", "ibs200", 0.2),
         ("rev_hl_tsla", "TSLA", "rev", -1.5))
COSTS = (0.001, 0.002)


def trades_ibs_sma(df: pd.DataFrame, thr: float, n: int = 200) -> list[tuple]:
    """Como trades_ibs, pero fuera de la tendencia (cierre ≤ media de n cierres, hoy incluido) la señal vale 1 (ibs_hl_baba)."""
    ibs = (df["close"] - df["low"]) / (df["high"] - df["low"]).replace(0, np.nan)
    sma = df["close"].rolling(n).mean()
    ibs = ibs.where(df["close"] > sma, 1.0).where(sma.notna())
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


def daily(df: pd.DataFrame, trades: list[tuple], cost: float) -> pd.Series:
    """Rendimiento de cada día: dentro desde el cierre de entrada hasta el cierre de salida; el coste, el día de la salida."""
    r = df["close"].pct_change().fillna(0.0)
    pos = pd.Series(0.0, index=df.index)
    out = pd.Series(0.0, index=df.index)
    for a, b in trades:
        k0, k1 = df.index.get_loc(a), df.index.get_loc(b)
        pos.iloc[k0 + 1: k1 + 1] = 1.0
        out.iloc[k1] -= cost
    return pos * r + out, pos


def summary(r: pd.Series) -> dict:
    eq = (1 + r).cumprod()
    yrs = len(r) / 252
    peak = eq.cummax()
    y22 = r[r.index.year == 2022]
    return {"anual": eq.iloc[-1] ** (1 / yrs) - 1, "sharpe": r.mean() / r.std() * math.sqrt(252) if r.std() > 0 else float("nan"),
            "caida": (eq / peak - 1).min(), "2022": (1 + y22).prod() - 1 if len(y22) else float("nan"), "final": 100 * eq.iloc[-1]}


def line(name: str, s: dict) -> str:
    return (f"{name:22} {s['anual']:+7.1%} al año · Sharpe {s['sharpe']:5.2f} · caída {s['caida']:+7.1%} · 2022 {s['2022']:+7.1%} · "
            f"100 → {s['final']:9.0f}")


def main(start: str) -> None:
    for name, sym, kind, thr in PAPER:
        df = yahoo(sym)
        df = df[df.index >= start]
        tr = {"ibs": lambda: trades_ibs(df, thr), "ibs200": lambda: trades_ibs_sma(df, thr), "rev": lambda: trades_rev(df, z=thr)}[kind]()
        bh = df["close"].pct_change().fillna(0.0)
        print(f"\n=== {name} ({sym}, {kind} {thr}) · {df.index[0].date()} → {df.index[-1].date()} · {len(tr)} operaciones ===")
        print("  " + line("comprar y mantener", summary(bh)))
        for cost in COSTS:
            r, pos = daily(df, tr, cost)
            print("  " + line(f"estrategia {cost * 1e4:.0f} pb", summary(r)))
        r, pos = daily(df, tr, COSTS[0])
        inside = pos > 0
        print(f"  dentro el {inside.mean():.0%} de los días · por día dentro {r[inside].mean() * 1e4:+.1f} pb frente a "
              f"{bh.mean() * 1e4:+.1f} pb de un día cualquiera · años en que gana a mantener: "
              f"{int(((1 + r).groupby(r.index.year).prod() > (1 + bh).groupby(bh.index.year).prod()).sum())} de {r.index.year.nunique()}")


def cartera(start: str) -> None:
    """cartera-acciones-compartida (ideas.json, 31-12): un bote repartido a partes iguales entre las que están dentro."""
    pos, ret = {}, {}
    for name, sym, kind, thr in PAPER:
        df = yahoo(sym)
        df = df[df.index >= start]
        tr = {"ibs": lambda: trades_ibs(df, thr), "ibs200": lambda: trades_ibs_sma(df, thr), "rev": lambda: trades_rev(df, z=thr)}[kind]()
        _, p = daily(df, tr, 0.0)
        pos[name], ret[name] = p, df["close"].pct_change().fillna(0.0)
    P = pd.DataFrame(pos).sort_index().fillna(0.0)
    R = pd.DataFrame(ret).reindex(P.index).fillna(0.0)
    for cost in COSTS:
        side = cost / 2
        # (a) cada una con 1/7 fijo: dentro o en efectivo; coste por cada entrada y salida sobre su séptimo
        Wa = P / len(PAPER)
        ra = (Wa * R).sum(axis=1) - Wa.diff().abs().sum(axis=1).fillna(0) * side
        # bote compartido: a partes iguales entre las que están dentro; el coste, por todo lo que se mueve (también al rehacer el reparto)
        n = P.sum(axis=1)
        Wc = P.div(n.where(n > 0), axis=0).fillna(0.0)
        rc = (Wc * R).sum(axis=1) - Wc.diff().abs().sum(axis=1).fillna(0) * side
        # (b) comprar y mantener los 7 a partes iguales cada día (BABA, desde que hay datos)
        have = pd.DataFrame(ret).reindex(P.index).notna()
        rb = (R * have).sum(axis=1) / have.sum(axis=1)
        print(f"\n=== cartera de las 7 · {P.index[0].date()} → {P.index[-1].date()} · coste {cost * 1e4:.0f} pb ida y vuelta ===")
        for lab, r in (("bote compartido", rc), ("(a) 1/7 fijo cada una", ra), ("(b) mantener las 7", rb)):
            print("  " + line(lab, summary(r)))
        print(f"  bote: invertido el {(n > 0).mean():.0%} de los días · media de estrategias dentro cuando hay alguna {n[n > 0].mean():.2f} · "
              f"vueltas de capital al año {Wc.diff().abs().sum(axis=1).sum() / (len(P) / 252) / 2:.0f}")
        for lab, lo, hi in (("2011-18", "2011", "2018"), ("2019-26", "2019", "2026")):
            m = (rc.index.year >= int(lo)) & (rc.index.year <= int(hi))
            print(f"  {lab}: bote {summary(rc[m])['sharpe']:.2f} · 1/7 fijo {summary(ra[m])['sharpe']:.2f} · mantener {summary(rb[m])['sharpe']:.2f} (Sharpe)")


def parado(start: str) -> None:
    """acciones-capital-parado (ideas.json, regla fijada el 31-12 antes de probar)."""
    pos, ret = {}, {}
    for name, sym, kind, thr in PAPER:
        df = yahoo(sym)
        df = df[df.index >= start]
        tr = {"ibs": lambda: trades_ibs(df, thr), "ibs200": lambda: trades_ibs_sma(df, thr), "rev": lambda: trades_rev(df, z=thr)}[kind]()
        _, p = daily(df, tr, 0.0)
        pos[name], ret[name] = p, df["close"].pct_change().fillna(0.0)
    P = pd.DataFrame(pos).sort_index().fillna(0.0)
    R = pd.DataFrame(ret).reindex(P.index).fillna(0.0)
    have = pd.DataFrame(ret).reindex(P.index).notna()
    n7 = len(PAPER)
    day = 1 / 252
    for cost in COSTS:
        side = cost / 2

        def run(W, idle_rate=0.0, lev_rate=0.0):
            gross = W.sum(axis=1)
            r = (W * R).sum(axis=1) - W.diff().abs().sum(axis=1).fillna(0) * side
            r += (1 - gross).clip(lower=0) * idle_rate * day - (gross - 1).clip(lower=0) * lev_rate * day
            return r

        Wa = P / n7
        base = have.astype(float) / n7  # la mitad siempre (desde que hay datos del valor)
        res = {
            "(a) 1/7 fijo": run(Wa),
            "(A) base + señal": run(0.5 * base + 0.5 * Wa * have),
            "(B) 2/7 al entrar": run(2 * Wa, lev_rate=0.08),
            "(C) 1/7 + parado 3 %": run(Wa, idle_rate=0.03),
            "(b) mantener las 7": (R * have).sum(axis=1) / have.sum(axis=1),
        }
        print(f"\n=== capital parado · {P.index[0].date()} → {P.index[-1].date()} · coste {cost * 1e4:.0f} pb ida y vuelta ===")
        for lab, r in res.items():
            print("  " + line(lab, summary(r)))
        for lab, lo, hi in (("2011-18", 2011, 2018), ("2019-26", 2019, 2026)):
            m = (P.index.year >= lo) & (P.index.year <= hi)
            print(f"  {lab}: " + " · ".join(f"{k.split(' ')[0]} {summary(r[m])['anual']:+.1%}/{summary(r[m])['sharpe']:.2f}" for k, r in res.items()))
        a = summary(res["(a) 1/7 fijo"])
        for k in ("(A) base + señal", "(B) 2/7 al entrar", "(C) 1/7 + parado 3 %"):
            s = summary(res[k])
            halves = all(summary(res[k][(P.index.year >= lo) & (P.index.year <= hi)])["sharpe"] >=
                         summary(res["(b) mantener las 7"][(P.index.year >= lo) & (P.index.year <= hi)])["sharpe"] for lo, hi in ((2011, 2018), (2019, 2026)))
            ok = [s["anual"] - a["anual"] >= 0.03, s["sharpe"] >= a["sharpe"] - 0.05, s["caida"] >= -0.30, halves]
            print(f"  regla {k}: +3 puntos {ok[0]} · Sharpe {ok[1]} · caída ≤ 30 % {ok[2]} · mitades ≥ mantener {ok[3]} → "
                  f"{'GANA' if all(ok) else 'no pasa'}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "parado":
        parado(sys.argv[2] if len(sys.argv) > 2 else "2011-01-01")
        sys.exit()
    if len(sys.argv) > 1 and sys.argv[1] == "cartera":
        cartera(sys.argv[2] if len(sys.argv) > 2 else "2011-01-01")
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else "2011-01-01")
