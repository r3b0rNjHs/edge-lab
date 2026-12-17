"""¿Se gana yendo CON las ráfagas de operaciones? (idea `seguir-rafagas`, territorio «seguir el flujo informado»)

Uso (en el VPS; la grabadora no se copia):
    python research/flow_follow.py [--datos data]

Regla (fijada en research/ideas.json ANTES de tener los datos, commit af61b22):
- Todas las monedas grabadas, cada segundo t. Señal con edge_lab/brain/features.py (micro_features en t, datos de antes
  de t): rush_10 ≥ R y |flow_10| ≥ Q; lado = signo de flow_10.
- Entrada taker con el libro de t+1 s (compra al ask, venta al bid); salida taker a los H s (compra→bid, venta→ask).
  Comisión taker 0,05 % por lado (×1) y 0,10 % (×2). Una posición a la vez por moneda.
- Rejilla de 24: R ∈ {3, 5, 10}, Q ∈ {0,5, 0,8}, H ∈ {10, 30, 60, 300} s.
- Se elige la mejor (media neta ×1) en una mitad y se prueba sin tocar en la otra, en los dos sentidos. Pasa si en los
  dos: media > 0 con ×1 y ×2, t ≥ 2, ≥ 100 operaciones y positiva en ≥ la mitad de las monedas con ≥ 20 operaciones.
"""

from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.brain import features as F  # noqa: E402
from edge_lab.brain.data import instruments, load_micro  # noqa: E402

TAKER = 0.0005
RS, QS, HS = (3.0, 5.0, 10.0), (0.5, 0.8), (10, 30, 60, 300)
MIN_TRADES, MIN_COIN = 100, 20
LB = F.MICRO_LOOKBACK


def candidates(m: F.Micro, r_min: float, q_min: float) -> pd.DataFrame:
    """Segundos t con rush_10 ≥ r_min y |flow_10| ≥ q_min. Filtro rápido con arrays y confirmación EXACTA con
    features.micro_features (la única definición de las variables)."""
    if len(m.b_ts) < 120 or len(m.t_ts) < 30:
        return pd.DataFrame(columns=["t", "side", "rush_10", "flow_10"])
    t1 = np.arange(int(m.b_ts[0]) + LB, int(m.b_ts[-1]) - 1, dtype=float)
    i0, i1 = np.searchsorted(m.b_ts, t1 - LB), np.searchsorted(m.b_ts, t1)
    ok = (i1 - i0 >= 60) & (m.b_ts[np.maximum(i1 - 1, 0)] >= t1 - 5)
    secs = np.maximum(1.0, m.b_ts[np.maximum(i1 - 1, 0)] - m.b_ts[np.minimum(i0, len(m.b_ts) - 1)] + 1)
    cn = np.r_[0, np.cumsum(m.n)]
    cb, cs = np.r_[0, np.cumsum(m.buy)], np.r_[0, np.cumsum(m.sell)]
    jA, jB, jC = (np.searchsorted(m.t_ts, x) for x in (t1 - LB, t1 - 10, t1))
    rate = (cn[jC] - cn[jA]) / secs * 10
    with np.errstate(divide="ignore", invalid="ignore"):
        rush = np.where(rate > 0, (cn[jC] - cn[jB]) / rate, np.nan)
        b10, s10 = cb[jC] - cb[jB], cs[jC] - cs[jB]
        flow = np.where(b10 + s10 > 0, (b10 - s10) / (b10 + s10), 0.0)
    pre = ok & (rush >= r_min * 0.9) & (np.abs(flow) >= q_min * 0.9)
    out = []
    for t in t1[pre]:
        f = F.micro_features(m, int(t))
        if f is None:
            continue
        if f["rush_10"] >= r_min and abs(f["flow_10"]) >= q_min:
            out.append((int(t), 1 if f["flow_10"] > 0 else -1, f["rush_10"], f["flow_10"]))
    return pd.DataFrame(out, columns=["t", "side", "rush_10", "flow_10"])


def book_at(m: F.Micro, t: float, first_after: bool) -> tuple[float, float] | None:
    """Libro en t: el primero con ts ≥ t (entrada) o el último con ts ≤ t (salida), a ≤ 3 s."""
    if first_after:
        k = np.searchsorted(m.b_ts, t)
        if k >= len(m.b_ts) or m.b_ts[k] > t + 3:
            return None
    else:
        k = np.searchsorted(m.b_ts, t, side="right") - 1
        if k < 0 or m.b_ts[k] < t - 3:
            return None
    return float(m.bid[k]), float(m.ask[k])


def trades(m: F.Micro, cand: pd.DataFrame, r: float, q: float, h: int) -> list[tuple[int, float]]:
    """(t de entrada, rentabilidad bruta) con una posición a la vez."""
    sel = cand[(cand.rush_10 >= r) & (cand.flow_10.abs() >= q)].sort_values("t")
    out, busy = [], -1
    for c in sel.itertuples():
        if c.t <= busy:
            continue
        a, b = book_at(m, c.t + 1, True), book_at(m, c.t + 1 + h, False)
        if a is None or b is None:
            continue
        gross = b[0] / a[1] - 1 if c.side > 0 else 1 - b[1] / a[0]
        out.append((c.t, gross))
        busy = c.t + 1 + h
    return out


def stats(d: pd.DataFrame, fm: int = 1) -> dict:
    net = d.gross - 2 * TAKER * fm
    n = len(net)
    t = float(net.mean() / (net.std(ddof=1) / np.sqrt(n))) if n > 1 and net.std() > 0 else 0.0
    return {"n": n, "media_pb": float(net.mean() * 1e4) if n else np.nan, "t": t}


def run(datos: Path) -> dict:
    market = datos / "market"
    rows = []
    insts = [i for i in instruments(market) if i.endswith("-SWAP")]
    print(f"Monedas grabadas: {len(insts)}")
    for inst in insts:
        m = load_micro(market, inst)
        cand = candidates(m, min(RS), min(QS))
        for r, q, h in itertools.product(RS, QS, HS):
            rows += [(inst, r, q, h, t, g) for t, g in trades(m, cand, r, q, h)]
        print(f"  {inst}: {len(cand)} segundos con ráfaga")
    d = pd.DataFrame(rows, columns=["inst", "R", "Q", "H", "t", "gross"])
    if d.empty:
        print("Sin ráfagas que cumplan la señal.")
        return {}
    cut = d[(d.R == min(RS)) & (d.Q == min(QS)) & (d.H == min(HS))].t.median()
    d["mitad"] = np.where(d.t <= cut, 1, 2)
    print(f"Corte entre mitades: {pd.Timestamp(cut, unit='s'):%d/%m %H:%M} UTC")

    grid = []
    for (r, q, h), g in d.groupby(["R", "Q", "H"]):
        row = {"R": r, "Q": q, "H": h}
        for k in (1, 2):
            s = stats(g[g.mitad == k])
            row |= {f"n{k}": s["n"], f"pb{k}": s["media_pb"], f"t{k}": s["t"]}
        grid.append(row)
    print("\n== Las 24 configuraciones (media neta por operación en pb, comisiones ×1)")
    print(pd.DataFrame(grid).to_string(index=False, float_format=lambda x: f"{x:+.2f}"))

    verdict = {}
    for tr, te in ((1, 2), (2, 1)):
        g = pd.DataFrame(grid)
        g = g[g[f"n{tr}"] >= 30]
        if g.empty:
            print(f"\n{tr}→{te}: ninguna configuración con ≥ 30 operaciones para elegir")
            verdict[f"{tr}→{te}"] = False
            continue
        best = g.sort_values(f"pb{tr}", ascending=False).iloc[0]
        sel = d[(d.R == best.R) & (d.Q == best.Q) & (d.H == best.H) & (d.mitad == te)]
        s1, s2 = stats(sel, 1), stats(sel, 2)
        coins = sel.groupby("inst").filter(lambda x: len(x) >= MIN_COIN).groupby("inst").gross.apply(
            lambda x: (x - 2 * TAKER).mean() > 0)
        ok = (s1["media_pb"] > 0 and s2["media_pb"] > 0 and s1["t"] >= 2 and s1["n"] >= MIN_TRADES
              and len(coins) > 0 and coins.mean() >= 0.5)
        verdict[f"{tr}→{te}"] = ok
        print(f"\n{tr}→{te}: elegida R={best.R:g} Q={best.Q:g} H={best.H:g} s (en {tr}: {best[f'pb{tr}']:+.2f} pb) → "
              f"en {te}: n={s1['n']} · ×1 {s1['media_pb']:+.2f} pb (t {s1['t']:+.2f}) · ×2 {s2['media_pb']:+.2f} pb · "
              f"monedas positivas {int(coins.sum())}/{len(coins)} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if verdict and all(verdict.values()) else 'no pasa'}")
    print("  Límites: el libro de 1 s no ve la cola de órdenes; el tamaño de 100 € cabe en el primer nivel en las monedas"
          " grabadas, pero no se comprueba. Una ráfaga suele durar segundos: un retraso mayor de 1 s empeoraría el resultado.")
    return verdict


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", type=Path, default=Path("data"))
    run(ap.parse_args().datos)


if __name__ == "__main__":
    main()
