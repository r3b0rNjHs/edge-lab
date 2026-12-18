"""Pares entre perpetuos (idea `pares-perpetuos`, territorio ⬜ del mapa).

Pregunta: cuando dos monedas que se mueven juntas se separan, ¿vuelven a juntarse lo bastante como para pagar los
costes de cuatro órdenes taker?

Datos: velas de 1 h de los perpetuos USDT de Binance (data.binance.vision, `externos.py`) y su funding real,
2021-01-01 → 2026-11-30. Universo fijo de 24 monedas con historia desde 2021-01: 276 pares.

Regla (fijada en research/ideas.json antes de ejecutar):
- s = log A − β·log B, β por MCO en las 720 h anteriores; z con media y desviación de esas 720 h (solo pasado).
- Entrada |z| ≥ 2 al cierre de la hora, ejecutada a la apertura de la siguiente (vender la cara, comprar la barata,
  mismo importe en cada pata); salida |z| ≤ 0,5, |z| ≥ 4 (stop) o a las 168 h, también a la apertura siguiente.
- Rendimiento = media de las dos patas, menos 13 pb por pata ida y vuelta (×1) o 26 pb (×2), más el funding real.
- Diseño 2021-01 → 2023-09; validación 2023-10 → 2026-11. Los 10 pares con mayor t neta ×1 en diseño (≥ 30 operaciones)
  se miden juntos en validación. Pasa si: media ×1 > 0 con t ≥ 2, ×2 > 0, positiva desde 2025-12, no la explican < 30
  operaciones; y al revés (elegidos en validación, medidos en diseño) media ×1 > 0.

Uso (desde la raíz): python research/pares.py
"""

from __future__ import annotations

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import binance_funding, binance_klines  # noqa: E402

START, END = "2021-01-01", "2026-11-30"
SPLIT = pd.Timestamp("2023-10-01", tz="UTC")
LAST12 = pd.Timestamp("2025-12-01", tz="UTC")
COINS = ["BTC", "ETH", "BNB", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK", "DOT", "LTC", "BCH", "ETC", "TRX", "ATOM",
         "XLM", "FIL", "UNI", "NEAR", "AAVE", "ALGO", "VET", "EOS", "XTZ"]
W, Z_IN, Z_OUT, Z_STOP, MAX_H = 720, 2.0, 0.5, 4.0, 168
COST = 0.0013  # ida y vuelta por pata ×1
TOP = 10


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Precios de apertura, de cierre y funding por hora (lo que paga un largo), columnas = monedas."""
    op, cl, fu = {}, {}, {}
    for c in COINS:
        k = binance_klines(f"{c}USDT", "1h", START, END)
        op[c], cl[c] = k["open"], k["close"]
        f = binance_funding(f"{c}USDT", START, END)["rate"]
        f.index = f.index.floor("1h")
        fu[c] = f.groupby(level=0).sum()
    idx = pd.date_range(START, pd.Timestamp(END) + pd.Timedelta(hours=23), freq="1h", tz="UTC")
    O = pd.DataFrame(op).reindex(idx).ffill()
    C = pd.DataFrame(cl).reindex(idx).ffill()
    F = pd.DataFrame(fu).reindex(idx).fillna(0.0)
    return O, C, F


def zscore(la: np.ndarray, lb: np.ndarray) -> np.ndarray:
    """z del diferencial al cierre de cada hora con β, media y desviación de las W horas anteriores (incluida la actual)."""
    a, b = pd.Series(la), pd.Series(lb)
    ma, mb = a.rolling(W).mean(), b.rolling(W).mean()
    cov = (a * b).rolling(W).mean() - ma * mb
    var = (b * b).rolling(W).mean() - mb * mb
    beta = cov / var
    s = a - beta * b
    # media y desviación del diferencial con el β de ahora sobre la ventana: s_i = a_i − β b_i
    ms = ma - beta * mb
    vs = (a * a).rolling(W).mean() - ma * ma - 2 * beta * cov + beta * beta * var
    return ((s - ms) / np.sqrt(vs.clip(lower=1e-12))).to_numpy()


def trades(a: str, b: str, O, C, F) -> list[dict]:
    z = zscore(np.log(C[a].to_numpy()), np.log(C[b].to_numpy()))
    oa, ob = O[a].to_numpy(), O[b].to_numpy()
    cfa, cfb = np.cumsum(F[a].to_numpy()), np.cumsum(F[b].to_numpy())
    idx = O.index
    n = len(z)
    out, t = [], W
    while t < n - 2:
        zt = z[t]
        if not np.isfinite(zt) or abs(zt) < Z_IN or abs(zt) >= Z_STOP:
            t += 1
            continue
        side = -1 if zt > 0 else 1  # z > 0: A cara → corto A, largo B
        e = t + 1  # entra a la apertura siguiente
        x = None
        for u in range(t + 1, min(n - 1, t + MAX_H)):
            if abs(z[u]) <= Z_OUT or abs(z[u]) >= Z_STOP or np.sign(z[u]) != np.sign(zt):
                x = u + 1
                break
        if x is None:
            x = min(n - 1, e + MAX_H)
        ra = oa[x] / oa[e] - 1
        rb = ob[x] / ob[e] - 1
        # funding pagado por un largo en [e, x): cf[x-1] − cf[e-1]
        fa = cfa[x - 1] - cfa[e - 1]
        fb = cfb[x - 1] - cfb[e - 1]
        gross = 0.5 * (side * ra - side * rb)
        fund = 0.5 * (-side * fa + side * fb)
        out.append({"pair": f"{a}/{b}", "t": idx[e], "h": x - e, "gross": gross, "fund": fund,
                    "net1": gross + fund - COST, "net2": gross + fund - 2 * COST})
        t = x  # una operación a la vez por par
    return out


def stats(df: pd.DataFrame, col: str = "net1") -> tuple[int, float, float]:
    if len(df) < 2:
        return len(df), float("nan"), float("nan")
    m, s = df[col].mean(), df[col].std(ddof=1)
    return len(df), m, m / s * np.sqrt(len(df))


def pick(df: pd.DataFrame) -> list[str]:
    g = df.groupby("pair")["net1"].agg(["count", "mean", "std"])
    g = g[g["count"] >= 30]
    g["t"] = g["mean"] / g["std"] * np.sqrt(g["count"])
    return list(g.sort_values("t", ascending=False).head(TOP).index)


def tail_count(df: pd.DataFrame) -> int:
    """Cuántas operaciones (las mejores) hay que quitar para que la media neta ×1 deje de ser > 0."""
    v = np.sort(df["net1"].to_numpy())[::-1]
    tot = v.sum()
    k = 0
    while tot > 0 and k < len(v):
        tot -= v[k]
        k += 1
    return k


def fmt(name: str, df: pd.DataFrame) -> str:
    n, m1, t1 = stats(df)
    _, m2, _ = stats(df, "net2")
    return (f"{name:<34} n={n:>5}  bruto {df['gross'].mean() * 1e4:+7.1f} pb  fund {df['fund'].mean() * 1e4:+5.1f}  "
            f"neto×1 {m1 * 1e4:+7.1f} pb (t {t1:+.2f})  ×2 {m2 * 1e4:+7.1f}  h̄ {df['h'].mean():.0f}")


def main() -> None:
    O, C, F = load()
    rows = []
    for a, b in itertools.combinations(COINS, 2):
        rows += trades(a, b, O, C, F)
    T = pd.DataFrame(rows)
    D, V = T[T["t"] < SPLIT], T[T["t"] >= SPLIT]
    print(fmt("Todos los pares · diseño", D))
    print(fmt("Todos los pares · validación", V))
    print(fmt("Todos los pares · desde 2025-12", T[T["t"] >= LAST12]))
    sel = pick(D)
    print("\nElegidos en diseño:", ", ".join(sel))
    Vs = V[V["pair"].isin(sel)]
    print(fmt("Elegidos · diseño (en muestra)", D[D["pair"].isin(sel)]))
    print(fmt("Elegidos · validación", Vs))
    print(fmt("Elegidos · desde 2025-12", Vs[Vs["t"] >= LAST12]))
    print(f"  operaciones que explican la media de validación: {tail_count(Vs) if Vs['net1'].mean() > 0 else 0}")
    sel2 = pick(V)
    print("\nElegidos en validación:", ", ".join(sel2))
    print(fmt("Elegidos en val. · medidos en diseño", D[D["pair"].isin(sel2)]))
    # pares con beneficio neto en las dos mitades
    gd = D.groupby("pair")["net1"].mean()
    gv = V.groupby("pair")["net1"].mean()
    both = ((gd > 0) & (gv.reindex(gd.index) > 0)).sum()
    print(f"\nPares con neto ×1 > 0 en las dos mitades: {both} de {len(gd)}")
    print(f"Por salida: stop {((T['h'] < MAX_H)).mean():.0%} antes de 168 h")
    ok = (stats(Vs)[1] > 0 and stats(Vs)[2] >= 2 and stats(Vs, 'net2')[1] > 0
          and Vs[Vs['t'] >= LAST12]['net1'].mean() > 0 and tail_count(Vs) >= 30
          and D[D['pair'].isin(sel2)]['net1'].mean() > 0)
    print("\nREGLA:", "PASA" if ok else "NO PASA")
    T.to_csv("/tmp/pares_trades.csv", index=False)


if __name__ == "__main__":
    main()
