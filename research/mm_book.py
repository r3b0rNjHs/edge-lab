"""Pieza C con muchos más ejemplos: ¿el libro de órdenes avisa de las operaciones que van a ir mal?

Uso en el VPS (desde ~/edge-lab):  .venv/bin/python research/mm_book.py [carpeta_datos] [--cada 120]

Por qué (16-12-2026): con precios y volumen de velas de 1 min no se ve venir la operación complicada
(research/mm_regime.py). Lo que las velas no ven es el libro de órdenes: quién empuja justo antes de entrar. El
primer indicio de la pieza C (research/mm_features.py) salió de ahí (desequilibrio del libro, imb_l1), pero con
las operaciones reales hay muy pocas. Aquí se simulan entradas con los datos que guarda la grabadora (foto del mejor
precio y operaciones de cada segundo) de las monedas del escáner: muchas más, y con la selección adversa incluida.

Método (fijado antes de ver los resultados):
- Cada N segundos (120 por defecto), en cada moneda grabada con spread ≥ 0,14 %: una orden de compra al mejor
  comprador y otra de venta al mejor vendedor. Solo cuenta como ejecutada si en los 60 s siguientes alguien opera
  ATRAVESANDO ese precio (más conservador que la v2, que va un tick por delante). Así entran solo cuando el precio
  viene contra nosotros, como en la realidad.
- Salida con las reglas de la v4 sobre las operaciones de cada segundo: objetivo al otro lado del spread de entrada,
  empate a los 30 min, como mucho 4 h, stop de catástrofe 10 %; comisiones de OKX; si en un segundo coinciden stop y
  objetivo, gana el stop. MAL = no cerró en el objetivo ni en el empate.
- Variables: las mismas 13 de mm_features.py, calculadas solo con segundos completos ANTERIORES a la entrada.
- Análisis: cada variable por terciles (con comprobación en dos mitades) y el modelo de mm_features.py validado
  hacia delante con hueco de 4 h. Para pasar a papel: mejorar en todas las partes de prueba.
"""

from __future__ import annotations

import argparse
import importlib.util
import math
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("mmf", Path(__file__).parent / "mm_features.py")
_argv, sys.argv = sys.argv, sys.argv[:1]
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)
sys.argv = _argv

MAKER, TAKER, SLIP = 0.0002, 0.0005, 0.0013
MIN_SPREAD_BP = 14.0
FILL_SECS = 60
HOLD, MAX_HOLD, STOP = 1800, 4 * 3600, 0.10
LOOKBACK = F.LOOKBACK
FEATURES = F.FEATURES
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


# --- datos de la grabadora (todo lo de una moneda, de una vez) ---------------------------------------------------
def instruments(root: Path) -> list[str]:
    out: set[str] = set()
    for p in sorted((root / "market").glob("*.sqlite")):
        c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        out |= {r[0] for r in c.execute("SELECT DISTINCT inst FROM bbo_1s")}
    return sorted(i for i in out if i.endswith("-USDT-SWAP") and not i.startswith(("BTC-", "ETH-")))


def load(root: Path, inst: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    b, t = [], []
    for p in sorted((root / "market").glob("*.sqlite")):
        c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        b.append(pd.read_sql_query("SELECT ts, bid, ask, bid_sz, ask_sz FROM bbo_1s WHERE inst=?", c, params=(inst,)))
        t.append(pd.read_sql_query("SELECT ts, buy_vol, sell_vol, n, hi, lo FROM trades_1s WHERE inst=?", c,
                                   params=(inst,)))
    b = pd.concat([x for x in b if len(x)] or [pd.DataFrame(columns=["ts", "bid", "ask", "bid_sz", "ask_sz"])])
    t = pd.concat([x for x in t if len(x)] or [pd.DataFrame(columns=["ts", "buy_vol", "sell_vol", "n", "hi", "lo"])])
    b = b.astype(float).drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    t = t.astype(float).drop_duplicates("ts").sort_values("ts").reset_index(drop=True)
    return b, t


# --- variables (las de mm_features.py, desde los arrays) ---------------------------------------------------------
def features(b: pd.DataFrame, t: pd.DataFrame, t1: int) -> dict | None:
    """Variables en t1 con segundos COMPLETOS anteriores (ts < t1), sin signo de lado (se aplica después)."""
    bs = b.ts.to_numpy()
    i0, i1 = np.searchsorted(bs, t1 - LOOKBACK), np.searchsorted(bs, t1)
    w = b.iloc[i0:i1]
    if len(w) < 60 or w.ts.iloc[-1] < t1 - 5:
        return None
    ts_ = t.ts.to_numpy()
    tw = t.iloc[np.searchsorted(ts_, t1 - LOOKBACK): np.searchsorted(ts_, t1)]
    mid = ((w.bid + w.ask) / 2).to_numpy()
    last = w.iloc[-1]
    e = F.ofi(w)
    depth = float((w.bid_sz + w.ask_sz).tail(60).mean()) / 2 or 1.0
    r1 = np.diff(np.log(mid))
    wts = w.ts.to_numpy()

    def ret(sec):
        old = mid[wts <= t1 - sec]
        return mid[-1] / old[-1] - 1 if len(old) else np.nan

    def flow(sec):
        x = tw[tw.ts >= t1 - sec]
        tot = float(x.buy_vol.sum() + x.sell_vol.sum())
        return float(x.buy_vol.sum() - x.sell_vol.sum()) / tot if tot > 0 else 0.0

    return {
        "spread_bp": (last.ask - last.bid) / ((last.ask + last.bid) / 2) * 1e4,
        "imb_l1": (last.bid_sz - last.ask_sz) / (last.bid_sz + last.ask_sz) if last.bid_sz + last.ask_sz > 0 else 0.0,
        "ofi_10": e[wts >= t1 - 10].sum() / depth, "ofi_60": e[wts >= t1 - 60].sum() / depth,
        "flow_10": flow(10), "flow_60": flow(60),
        "ret_60": ret(60), "ret_300": ret(300), "ret_900": ret(LOOKBACK - 1),
        "vol_60": float(np.std(r1[-60:])) if len(r1) >= 10 else np.nan,
        "vol_300": float(np.std(r1[-300:])) if len(r1) >= 10 else np.nan,
        "n_60": math.log1p(float(tw[tw.ts >= t1 - 60].n.sum())),
        "hour": datetime.fromtimestamp(t1, timezone.utc).hour,
        "bid": float(last.bid), "ask": float(last.ask),
    }


SIGNED = ("imb_l1", "ofi_10", "ofi_60", "flow_10", "flow_60", "ret_60", "ret_300", "ret_900")


# --- simulación --------------------------------------------------------------------------------------------------
def simulate(b: pd.DataFrame, t: pd.DataFrame, t1: int, side: int, bid: float, ask: float) -> dict | None:
    """Orden al mejor precio en t1; ejecución solo si en FILL_SECS alguien opera atravesándola; salida de la v4."""
    ts_, hi, lo = t.ts.to_numpy(), t.hi.to_numpy(), t.lo.to_numpy()
    j0, j1 = np.searchsorted(ts_, t1), np.searchsorted(ts_, t1 + FILL_SECS)
    entry = bid if side > 0 else ask
    cross = (lo[j0:j1] < entry) if side > 0 else (hi[j0:j1] > entry)
    if not cross.any():
        return {"filled": False}
    k = j0 + int(np.argmax(cross))
    tf = ts_[k]
    if tf + MAX_HOLD > ts_[-1]:
        return None  # todavía no hay datos de las 4 h siguientes
    tgt = ask if side > 0 else bid
    even = entry * (1 + side * 2.5 * MAKER)
    stp = entry * (1 - side * STOP)
    a, z = k + 1, np.searchsorted(ts_, tf + MAX_HOLD, side="right")
    secs = ts_[a:z] - tf
    goal = np.where(secs <= HOLD, tgt, even)
    h, l_ = hi[a:z], lo[a:z]
    hit_stop = l_ <= stp if side > 0 else h >= stp
    hit_goal = h > goal if side > 0 else l_ < goal
    ks = int(np.argmax(hit_stop)) if hit_stop.any() else len(secs)
    kg = int(np.argmax(hit_goal)) if hit_goal.any() else len(secs)
    if ks <= kg and ks < len(secs):
        return {"filled": True, "net": -STOP - SLIP - MAKER - TAKER, "how": "stop", "fill_ts": tf}
    if kg < len(secs):
        how = "objetivo" if secs[kg] <= HOLD else "empate"
        return {"filled": True, "net": side * (goal[kg] / entry - 1) - 2 * MAKER, "how": how, "fill_ts": tf}
    bs = b.ts.to_numpy()
    m = np.searchsorted(bs, tf + MAX_HOLD, side="right") - 1
    mid = (b.bid.iat[m] + b.ask.iat[m]) / 2
    return {"filled": True, "net": side * (mid / entry - 1) - MAKER - TAKER - SLIP / 2, "how": "4 h", "fill_ts": tf}


def build(root: Path, every: int) -> tuple[pd.DataFrame, dict]:
    rows, counts = [], {}
    for inst in instruments(root):
        b, t = load(root, inst)
        if len(b) < 3600 or len(t) < 600:
            continue
        n_try = n_fill = 0
        start = int(b.ts.iloc[0]) + LOOKBACK
        for t1 in range(start, int(b.ts.iloc[-1]), every):
            f = features(b, t, t1)
            if f is None or f["spread_bp"] < MIN_SPREAD_BP:
                continue
            for side in (1, -1):
                n_try += 1
                s = simulate(b, t, t1, side, f["bid"], f["ask"])
                if s is None or not s["filled"]:
                    continue
                n_fill += 1
                row = {k: (side * v if k in SIGNED else v) for k, v in f.items() if k in FEATURES}
                row.update(inst=inst, side=side, entry_ts=s["fill_ts"], net_ret=s["net"], how=s["how"],
                           bad=int(s["how"] not in ("objetivo", "empate")))
                rows.append(row)
        counts[inst] = (n_try, n_fill)
    return pd.DataFrame(rows), counts


def terciles(d: pd.DataFrame) -> pd.DataFrame:
    half = d.entry_ts.median()
    out = []
    for f in FEATURES:
        x = d[f]
        if x.nunique() < 3:
            continue
        tq = pd.qcut(x.rank(method="first"), 3, labels=["bajo", "medio", "alto"])
        g = d.groupby(tq, observed=True).agg(mal=("bad", "mean"), neto=("net_ret", "mean"))
        best = []
        for part in (d.entry_ts < half, d.entry_ts >= half):
            gg = d[part].groupby(tq[part], observed=True).net_ret.mean()
            best.append(gg.idxmax() if len(gg) else None)
        out.append({"variable": f, "auc_mal": F.auc(x.fillna(x.median()).to_numpy(), d.bad.to_numpy()),
                    "mal_bajo": g.mal.iloc[0], "mal_alto": g.mal.iloc[-1], "neto_bajo": g.neto.iloc[0],
                    "neto_medio": g.neto.iloc[1], "neto_alto": g.neto.iloc[-1], "mejor_mitad1": best[0],
                    "mejor_mitad2": best[1], "estable": "sí" if best[0] == best[1] else "no"})
    s = pd.DataFrame(out)
    s["fuerza"] = (s.auc_mal - 0.5).abs()
    return s.sort_values("fuerza", ascending=False).drop(columns="fuerza")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("datos", nargs="?", default="data")
    ap.add_argument("--cada", type=int, default=120, help="segundos entre entradas simuladas")
    a = ap.parse_args()
    root = Path(a.datos)
    d, counts = build(root, a.cada)
    if d.empty:
        raise SystemExit("No hay datos suficientes en la grabadora todavía")
    d = d.sort_values("entry_ts").reset_index(drop=True)
    d.to_csv(root / "mm_book.csv", index=False)
    hours = (d.entry_ts.max() - d.entry_ts.min()) / 3600
    print(f"Grabadora: {hours:.0f} h · monedas: {len(counts)} · órdenes simuladas {sum(c[0] for c in counts.values())} · "
          f"ejecutadas {len(d)} ({len(d) / max(1, sum(c[0] for c in counts.values())):.0%})")
    print(f"Resultado con las reglas de la v4: suma {d.net_ret.sum():+.3f} · media {d.net_ret.mean():+.4%} · MAL "
          f"{d.bad.mean():.1%} · pérdidas < −2 %: {int((d.net_ret < -0.02).sum())}")
    print("\n-- cómo acaban\n", d.groupby("how").net_ret.agg(["size", "mean", "sum"]).round(4).to_string())
    print("\n-- por moneda\n", d.groupby("inst").agg(n=("bad", "size"), mal=("bad", "mean"), media=("net_ret", "mean"),
                                                     suma=("net_ret", "sum")).round(4).to_string())

    print("\n== 1. Cada variable por terciles (+ = a favor de la posición; auc_mal > 0,5: valores altos anuncian MAL)")
    print(terciles(d).round(4).to_string(index=False))

    print("\n== 2. Modelo validado hacia delante (mm_features.py): ¿saltarse las entradas de valor esperado negativo?")
    wf = F.walk_forward(d)
    print(wf.round(4).to_string(index=False))
    ok = wf.dropna(subset=["auc"]) if "auc" in wf else wf.iloc[0:0]
    if len(ok):
        print(f"  mejora en {int((ok.neto_quedan > ok.neto_todas).sum())} de {len(ok)} partes · auc medio "
              f"{ok.auc.mean():.3f}")
    print("  Para pasar a papel: mejorar en TODAS las partes de prueba. Con pocas horas grabadas es un indicio.")


if __name__ == "__main__":
    main()
