"""¿Se ve en el LIBRO y el flujo de antes de entrar qué entradas reales acabarán en stop? (idea `mm-cuando-cotizar-libro`)

Uso (en el VPS; la grabadora no se copia):
    python research/mm_entry_book.py [--datos data]

Regla (fijada en research/ideas.json ANTES de tener los datos, commit 35fa123):
- Entradas reales únicas (moneda, lado, tramo de 5 s) de todas las versiones de microtransacciones, con libro grabado
  en los 900 s anteriores. 'Tóxica' = acabó en taker-stop en la mayoría de las versiones que la tomaron.
- Variables SOLO de edge_lab/brain/features.py (snapshot sin contexto), en t = entrada − 2 s.
- Corte por la mediana de la fecha; entrenar en una mitad y probar en la otra, en los dos sentidos.
- Modelos (2): logística (edge_lab/brain/model.py) con todo; mejor variable de libro/flujo sola. Referencia: la logística
  solo con velas sobre las mismas entradas.
- En prueba no se toma el 20 % más tóxico. Pasa si en los dos sentidos: AUC ≥ 0,58 y > referencia; la suma neta mejora
  con ×1 y ×2 y más que el p95 de quitar las mismas entradas al azar (500 sorteos); mejora en ≥ 2/3 de las versiones con
  ≥ 30 operaciones; quita ≤ 30 % de la ganancia. Sin decisión con < 200 entradas con libro o < 30 tóxicas por mitad.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.brain import features as F  # noqa: E402
from edge_lab.brain.data import load_micro  # noqa: E402
from edge_lab.brain.model import Logistic, auc  # noqa: E402

LEAD = 2          # segundos antes de la entrada: lo visto a tiempo de retirar la orden
SKIP = 0.20
DRAWS = 500
MIN_ENTRIES, MIN_TOXIC = 200, 30
BTC = "BTC-USDT-SWAP"
BAR_COLS = list(F.BAR_FEATURES)
BOOK_COLS = ([k for k in F.MICRO_FEATURES if not k.startswith("liq_")] + ["liq_against_300", "liq_with_300"]
             + list(F.DERIVED))
ALL_COLS = BAR_COLS + BOOK_COLS


def load_trips(ledger_db: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    led = sqlite3.connect(f"file:{ledger_db}?mode=ro", uri=True)
    t = pd.read_sql_query("SELECT strategy, inst, entry_ts, entry_px, qty, net_ret, fees, note FROM round_trips "
                          "WHERE strategy LIKE 'market_maker_%' AND status='closed'", led)
    t["side"] = np.where(t.note.str.startswith("long"), 1, -1)
    t["stop"] = t.note.str.contains("stop")
    t["fee_ret"] = t.fees / (t.entry_px * t.qty).abs()
    t["key"] = t.inst + "|" + t.side.astype(str) + "|" + (t.entry_ts // 5).astype(int).astype(str)
    u = t.groupby("key").agg(inst=("inst", "first"), side=("side", "first"), ts=("entry_ts", "min"),
                             toxic=("stop", lambda x: x.mean() > 0.5)).reset_index()
    return t, u


def bars_all(m: F.Micro) -> F.Bars:
    if not len(m.b_ts):
        return F.Bars(*(np.zeros(0),) * 6)
    t_end = int(m.b_ts[-1]) + 61
    return F.bars_from_micro(m, t_end, int((t_end - int(m.b_ts[0])) // 60) + 2)


def features(u: pd.DataFrame, market: Path) -> pd.DataFrame:
    """Una fila por entrada única con libro; NaN en todo si no hay libro reciente."""
    lo, hi = u.ts.min() - F.MICRO_LOOKBACK - 4000, u.ts.max() + 60
    btc = bars_all(load_micro(market, BTC, lo, hi))
    rows = {}
    for inst, g in u.groupby("inst"):
        m = load_micro(market, inst, g.ts.min() - F.MICRO_LOOKBACK - 4000, g.ts.max() + 60)
        if not len(m.b_ts):
            continue
        bars = bars_all(m)
        for r in g.itertuples():
            f = F.snapshot(int(r.ts) - LEAD, inst, int(r.side), bars, btc, m, None)
            if f is not None:
                rows[r.key] = {c: f.get(c, np.nan) for c in ALL_COLS}
    return pd.DataFrame.from_dict(rows, orient="index", columns=ALL_COLS).astype(float)


def best_single(X: np.ndarray, y: np.ndarray, cols: list[str]) -> tuple[str, int, float]:
    best, gap, sign = cols[0], -1.0, 1
    for j, c in enumerate(cols):
        v = X[:, j]
        ok = ~np.isnan(v)
        if ok.sum() < 30:
            continue
        a = auc(v[ok], y[ok])
        if a == a and abs(a - 0.5) > gap:
            best, gap, sign = c, abs(a - 0.5), (1 if a >= 0.5 else -1)
    j = cols.index(best)
    return best, sign, float(np.nanmedian(X[:, j]))


def evaluate(t: pd.DataFrame, keys_test: pd.Index, skip: set, rng: np.random.Generator) -> dict:
    tt = t[t.key.isin(keys_test)]
    drop = tt.key.isin(skip)
    gain = {fm: float((tt.net_ret - (fm - 1) * tt.fee_ret)[~drop].sum() - (tt.net_ret - (fm - 1) * tt.fee_ret).sum())
            for fm in (1, 2)}
    by_key = tt.groupby("key").net_ret.sum()
    k = len(skip)
    rand = [float(-by_key.loc[rng.choice(by_key.index, size=k, replace=False)].sum()) for _ in range(DRAWS)] if k else [0.0]
    vers = [v for v, g in tt.groupby("strategy") if len(g) >= 30]
    nv = sum(tt.net_ret[(tt.strategy == v) & ~drop].sum() > tt.net_ret[tt.strategy == v].sum() for v in vers)
    wins = tt.net_ret[tt.net_ret > 0].sum()
    return {"mejora_x1": gain[1], "mejora_x2": gain[2], "azar_p95": float(np.percentile(rand, 95)),
            "versiones": f"{nv}/{len(vers)}", "ok_versiones": nv >= np.ceil(2 / 3 * len(vers)) if vers else False,
            "ganancia_quitada_%": float(tt.net_ret[(tt.net_ret > 0) & drop].sum() / wins * 100) if wins else 0.0}


def run(datos: Path) -> list[dict]:
    t, u = load_trips(datos / "ledger.sqlite")
    X = features(u, datos / "market")
    u = u[u.key.isin(X.index)].reset_index(drop=True)
    X = X.loc[u.key]
    y = u.toxic.to_numpy(int)
    half = np.where(u.ts <= u.ts.median(), 1, 2)
    print(f"Entradas únicas con libro grabado: {len(u)} · tóxicas: {int(y.sum())} "
          f"(mitad 1: {int(y[half == 1].sum())}, mitad 2: {int(y[half == 2].sum())})")
    if len(u):
        print(f"  desde {pd.Timestamp(u.ts.min(), unit='s'):%d/%m %H:%M} hasta {pd.Timestamp(u.ts.max(), unit='s'):%d/%m %H:%M} UTC")
    if len(u) < MIN_ENTRIES or min(y[half == 1].sum(), y[half == 2].sum()) < MIN_TOXIC:
        print(f"Esperar: la regla pide ≥ {MIN_ENTRIES} entradas con libro y ≥ {MIN_TOXIC} tóxicas en cada mitad.")
        return []
    rng = np.random.default_rng(7)
    rows = []
    for tr, te in ((1, 2), (2, 1)):
        A, B = half == tr, half == te
        XA, XB = X[A].to_numpy(), X[B].to_numpy()
        ref = Logistic(BAR_COLS).fit(X[A][BAR_COLS].to_numpy(), y[A])
        auc_ref = auc(ref.predict(X[B][BAR_COLS].to_numpy()), y[B])
        lr = Logistic(ALL_COLS).fit(XA, y[A])
        c, s, med = best_single(X[A][BOOK_COLS].to_numpy(), y[A], BOOK_COLS)
        models = {"logística (todo)": (lr.predict(XA), lr.predict(XB)),
                  f"sola: {c}": tuple(s * np.nan_to_num(X[M][c].to_numpy(), nan=med) for M in (A, B))}
        for name, (sa, sb) in models.items():
            thr = float(np.quantile(sa, 1 - SKIP))
            skip = set(u.key[B][sb >= thr])
            e = evaluate(t, pd.Index(u.key[B]), skip, rng)
            a = auc(sb, y[B])
            ok = (a >= 0.58 and a > auc_ref and e["mejora_x1"] > 0 and e["mejora_x2"] > 0
                  and e["mejora_x1"] > e["azar_p95"] and e["ok_versiones"] and e["ganancia_quitada_%"] <= 30)
            rows.append({"sentido": f"{tr}→{te}", "modelo": name.split(":")[0], "detalle": name, "auc": a,
                         "auc_velas": auc_ref, "quita": len(skip), "tóxicas_quitadas": int(y[B][sb >= thr].sum()),
                         **{k: v for k, v in e.items() if k != "ok_versiones"}, "cumple": ok})
    df = pd.DataFrame(rows)
    print(df.drop(columns="modelo").to_string(index=False, float_format=lambda x: f"{x:+.3f}"))
    print("\n== Veredicto (en los dos sentidos)")
    for m, g in df.groupby("modelo"):
        print(f"  {m}: {'PASA' if g.cumple.all() else 'no pasa'}")
    print("  Con < 30 tóxicas que expliquen la diferencia es un indicio. Las versiones comparten entradas.")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", type=Path, default=Path("data"))
    run(ap.parse_args().datos)


if __name__ == "__main__":
    main()
