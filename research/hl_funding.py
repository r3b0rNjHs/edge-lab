"""Funding en Hyperliquid (cripto + acciones/índices/materias primas del dex xyz).

Uso: python research/hl_funding.py <carpeta con un JSON por mercado: {"funding": [[ms, rate]], "daily": [[ms, o, c, v]]}>
(descarga: research/hl_fetch.py)

Preguntas:
1. ¿Cuánto paga el funding en cada mercado y lo persistente que es (¿el signo de ayer predice el de hoy?)?
2. Carry direccional: cada día, ponerse en el lado que COBRA el funding en los mercados más extremos
   (sin cubrir el precio). ¿El funding cobrado compensa el riesgo de precio y las comisiones?
3. ¿El funding extremo predice el precio de las 24 h siguientes (en contra o a favor)?
Diseño: hasta 2026-06-30. Validación: desde 2026-07-01. Comisiones: taker 0,045 % por lado (nivel base),
el dex xyz cobra además la comisión de su desplegador: se usa 0,09 % por lado para xyz (conservador).
"""

import glob
import json
import os
import sys

import numpy as np
import pandas as pd

D = sys.argv[1]
SPLIT = "2026-07-01"


def load():
    fund, close = {}, {}
    for f in glob.glob(os.path.join(D, "*.json")):
        name = os.path.basename(f)[:-5].replace("xyz_", "xyz:")
        d = json.load(open(f))
        if len(d["funding"]) < 24 * 60 or len(d.get("daily", [])) < 60:
            continue
        s = pd.Series({pd.Timestamp(t, unit="ms").floor("h"): r for t, r in d["funding"]})
        fund[name] = s[~s.index.duplicated()]
        c = pd.Series({pd.Timestamp(t, unit="ms"): cl for t, o, cl, v in d["daily"]})  # cierre diario 00:00 UTC
        close[name] = c[~c.index.duplicated()]
    return pd.DataFrame(fund).sort_index(), pd.DataFrame(close).sort_index()


def fee(name):
    return 0.0009 if name.startswith("xyz:") else 0.00045


def stats(r, per=365):
    r = r.dropna()
    if len(r) < 20:
        return "—"
    eq = (1 + r).cumprod()
    dd = (eq / eq.cummax() - 1).min()
    ann = eq.iloc[-1] ** (per / len(r)) - 1
    sh = r.mean() / r.std() * np.sqrt(per) if r.std() > 0 else 0
    return f"{ann * 100:+6.1f}%/año  Sharpe {sh:4.2f}  caída {dd * 100:5.1f}%  días {len(r)}"


def main():
    F, C = load()
    print(f"Mercados con >= 60 días: {F.shape[1]} ({sum(c.startswith('xyz:') for c in F)} del dex xyz)")
    Fd = F.resample("1D").sum(min_count=12)  # funding diario (suma de los 24 pagos horarios)
    Cd = C.resample("1D").last()
    R = Cd.pct_change(fill_method=None)

    print("\n== 1. Funding anual medio por mercado (positivo = los largos pagan a los cortos)")
    ann = (Fd.mean() * 365).sort_values()
    persist = {c: Fd[c].corr(Fd[c].shift(1)) for c in Fd}
    tab = pd.DataFrame({"anual_%": ann * 100, "|anual|_%": Fd.abs().mean() * 365 * 100,
                        "persist": pd.Series(persist)}).round(1)
    print("Más negativos:\n", tab.head(10).to_string())
    print("Más positivos:\n", tab.tail(10).to_string())
    print(f"Persistencia mediana (corr. funding de hoy con el de ayer): {np.nanmedian(list(persist.values())):.2f}")

    print("\n== 2. Carry direccional: cada día, lado que cobra en los N mercados de funding más extremo (ayer)")
    for univ in ("todos", "xyz", "cripto"):
        cols = [c for c in Fd if univ == "todos" or (univ == "xyz") == c.startswith("xyz:")]
        for n in (3, 5, 10):
            for minf in (0.0, 0.20):  # funding mínimo anualizado para entrar
                sig = Fd[cols].shift(1)  # funding de AYER (conocido al decidir)
                pnl = []
                prev = set()
                for day in Fd.index[1:]:
                    row = sig.loc[day].dropna()
                    row = row[row.abs() * 365 >= minf]
                    pick = row.abs().sort_values(ascending=False).index[:n]
                    if len(pick) == 0:
                        pnl.append(np.nan if not prev and len(sig.loc[day].dropna()) == 0 else 0.0)
                        prev = set()
                        continue
                    side = -np.sign(row[pick])  # cobrar: funding > 0 -> corto
                    ret = (side * R.loc[day, pick].fillna(0)).mean() - (side * Fd.loc[day, pick].fillna(0)).mean()
                    turn = len(set((p, s) for p, s in side.items()) ^ prev) / max(1, len(pick)) / 2
                    cost = turn * np.mean([fee(p) for p in pick]) * 2
                    pnl.append(ret - cost)
                    prev = set((p, s) for p, s in side.items())
                p = pd.Series(pnl, index=Fd.index[1:])
                print(f"{univ:6s} N={n:2d} min {minf * 100:3.0f}%  diseño: {stats(p[:SPLIT])} | validación: {stats(p[SPLIT:])}")

    print("\n== 2b. Solo el funding cobrado (sin el precio) y solo el precio, mejor variante de cada universo")
    for univ in ("xyz", "cripto"):
        cols = [c for c in Fd if (univ == "xyz") == c.startswith("xyz:")]
        sig = Fd[cols].shift(1)
        fpart, ppart = [], []
        for day in Fd.index[1:]:
            row = sig.loc[day].dropna()
            pick = row.abs().sort_values(ascending=False).index[:5]
            side = -np.sign(row[pick])
            fpart.append(-(side * Fd.loc[day, pick].fillna(0)).mean() if len(pick) else 0)
            ppart.append((side * R.loc[day, pick].fillna(0)).mean() if len(pick) else 0)
        fp, pp = pd.Series(fpart, index=Fd.index[1:]), pd.Series(ppart, index=Fd.index[1:])
        print(f"{univ}: funding cobrado {fp.mean() * 365 * 100:+.1f}%/año · precio {pp.mean() * 365 * 100:+.1f}%/año "
              f"(volatilidad del precio {pp.std() * np.sqrt(365) * 100:.0f}%/año)")

    print("\n== 3. ¿Predice el precio? Rentabilidad de las 24 h siguientes según el funding de ayer (deciles)")
    X = Fd.shift(1).stack()
    Y = R.stack()
    j = pd.concat([X.rename("f"), Y.rename("r")], axis=1).dropna()
    j["q"] = pd.qcut(j["f"].rank(method="first"), 10, labels=False)
    for part, sub in (("diseño", j[j.index.get_level_values(0) < SPLIT]), ("validación", j[j.index.get_level_values(0) >= SPLIT])):
        g = sub.groupby("q").agg(f=("f", "mean"), r=("r", "mean"), n=("r", "size"))
        print(part, " ".join(f"d{int(q)}: f{row.f * 365 * 100:+.0f}% r{row.r * 1e4:+.0f}pb" for q, row in g.iterrows()))


if __name__ == "__main__":
    main()
