"""Cerebro del peligro (idea `cerebro-peligro`, regla fijada en research/ideas.json el 30-12-2026; docs/cerebro_replanteo.md, B).

¿Se puede prever con la hora anterior qué horas de una moneda del escáner van a dar bandazos (las que hacen saltar stops)?

Pasos (la regla está en ideas.json, no se cambia aquí):
  minutos <grabadora.sqlite.xz ...> <carpeta>   por día, un resumen por moneda y minuto (precio, spread, flujo, liquidaciones, libro)
  probar <pausas.json> <carpeta>                calibra el bandazo con las pausas del vigilante, etiqueta las horas y prueba
pausas.json = las acciones «pausar_moneda» del vigilante (kv watcher.done de la copia del ledger).
"""
from __future__ import annotations

import json
import lzma
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

FIXED = {"BTC", "ETH", "SOL", "XRP", "DOGE", "BNB"}


def base(inst: str) -> str:
    return inst.split("-")[0].split(":")[-1].upper()


def minutes(xzs: list[str], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for x in xzs:
        day = Path(x).name.split(".")[0]
        dst = out / f"min_{day}.pkl"
        if dst.exists():
            continue
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            db = Path(tmp) / "g.sqlite"
            with lzma.open(x) as fi, open(db, "wb") as fo:
                shutil.copyfileobj(fi, fo, 1 << 24)
            c = sqlite3.connect(db)
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            # las monedas no fijas que graba la grabadora son las que eligió algún escáner de las micro ese día
            chosen = {r[0] for r in c.execute("SELECT DISTINCT inst FROM bbo_1s")}
            chosen = sorted(i for i in chosen if i.endswith("-USDT-SWAP") and base(i) not in FIXED)
            q = ",".join("?" * len(chosen))
            px = pd.read_sql(f"SELECT inst, ts/60 AS m, MIN((bid+ask)/2) lo, MAX((bid+ask)/2) hi, AVG((bid+ask)/2) mid, "
                             f"AVG((ask-bid)/((ask+bid)/2))*1e4 spr FROM bbo_1s WHERE inst IN ({q}) AND bid>0 AND ask>0 "
                             f"GROUP BY inst, m", c, params=chosen)
            tr = pd.read_sql(f"SELECT inst, ts/60 AS m, SUM(buy_vol*vwap) buy, SUM(sell_vol*vwap) sell, SUM(n) n FROM trades_1s "
                             f"WHERE inst IN ({q}) GROUP BY inst, m", c, params=chosen)
            lq = pd.read_sql(f"SELECT inst, CAST(ts AS INTEGER)/60 AS m, COUNT(*) liq FROM liquidations WHERE inst IN ({q}) "
                             f"GROUP BY inst, m", c, params=chosen)
            if "book5_1s" in tables:
                bk = pd.read_sql(f"SELECT inst, ts/60 AS m, AVG((bid5_sz-ask5_sz)/(bid5_sz+ask5_sz)) b5 FROM book5_1s "
                                 f"WHERE inst IN ({q}) AND bid5_sz+ask5_sz>0 GROUP BY inst, m", c, params=chosen)
            else:
                bk = pd.DataFrame(columns=["inst", "m", "b5"])
            c.close()
        df = px.merge(tr, on=["inst", "m"], how="left").merge(lq, on=["inst", "m"], how="left").merge(bk, on=["inst", "m"], how="left")
        df["selected"] = True
        df.to_pickle(dst)
        print(day, len(chosen), "monedas", len(df), "minutos", flush=True)


def hours(folder: Path) -> pd.DataFrame:
    df = pd.concat([pd.read_pickle(p) for p in sorted(folder.glob("min_*.pkl"))])
    df = df.drop_duplicates(["inst", "m"]).sort_values(["inst", "m"])
    for col in ("buy", "sell", "n", "liq"):
        df[col] = df[col].fillna(0)
    df["h"] = df["m"] // 60
    df["ret"] = df.groupby("inst")["mid"].pct_change()
    g = df.groupby(["inst", "h"])
    H = pd.DataFrame({
        "rng": g["hi"].max() / g["lo"].min() - 1,
        "ret": g["mid"].last() / g["mid"].first() - 1,
        "vol": g["ret"].std(),
        "usd": g["buy"].sum() + g["sell"].sum(),
        "imb": (g["buy"].sum() - g["sell"].sum()) / (g["buy"].sum() + g["sell"].sum()).replace(0, np.nan),
        "n": g["n"].sum(),
        "liq": g["liq"].sum(),
        "spr": g["spr"].mean(),
        "b5": g["b5"].mean(),
        "mins": g["mid"].count(),
    }).reset_index()
    return H


def features(H: pd.DataFrame) -> pd.DataFrame:
    """Variables de la hora h con lo que se sabía al acabar la hora h-1 (nada de la hora h)."""
    H = H.sort_values(["inst", "h"]).copy()
    by = H.groupby("inst")
    out = H[["inst", "h", "rng", "mins"]].copy()
    for k in ("rng", "ret", "vol", "usd", "imb", "n", "liq", "spr", "b5"):
        out[f"p1_{k}"] = by[k].shift(1)
    out["p2_rng"] = by["rng"].shift(2)
    out["p24_rng"] = by["rng"].transform(lambda s: s.shift(1).rolling(24, min_periods=6).median())
    out["p24_usd"] = by["usd"].transform(lambda s: s.shift(1).rolling(24, min_periods=6).median())
    out["usd_rel"] = out["p1_usd"] / out["p24_usd"].replace(0, np.nan)
    out["rng_rel"] = out["p1_rng"] / out["p24_rng"].replace(0, np.nan)
    out["abs_ret"] = out["p1_ret"].abs()
    out["prev_gap"] = (out["h"] - by["h"].shift(1)) == 1  # la hora anterior existe de verdad
    out["hod"] = out["h"] % 24
    return out[out["prev_gap"] & (out["mins"] >= 30)]


FEATS = ["p1_rng", "p1_vol", "abs_ret", "p1_imb", "usd_rel", "rng_rel", "p1_n", "p1_liq", "p1_spr", "p1_b5", "p2_rng", "p24_rng", "hod"]


def calibrate(pauses: list[dict], H: pd.DataFrame) -> tuple[float, list]:
    H = H.copy()
    H["b"] = H["inst"].map(base)
    seen, rngs = set(), []
    for a in pauses:
        if str(a.get("result", "")).startswith("rechaz") or a.get("undone"):
            continue
        b = base(a["moneda"])
        t = datetime.strptime(a["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
        k = (b, int(t // 3600))
        if k in seen:
            continue
        seen.add(k)
        # la hora que acababa al pausar (la del daño): las dos horas enteras de antes, la de mayor rango
        r = H[(H["b"] == b) & (H["h"].isin([k[1] - 1, k[1]]))]["rng"]
        if len(r):
            rngs.append((b, a["ts"], float(r.max())))
    vals = [r for *_, r in rngs]
    thr = round(float(np.median(vals)) * 200) / 200 if vals else float("nan")  # a 0,5 %
    return thr, rngs


def probar(pauses_path: str, folder: Path) -> None:
    from sklearn.metrics import roc_auc_score
    import lightgbm as lgb

    H = hours(folder)
    thr, rngs = calibrate(json.load(open(pauses_path)), H)
    print(f"Pausas únicas con grabadora: {len(rngs)} · rango en la hora del daño: mediana {np.median([r for *_, r in rngs]):.2%}, "
          f"p25 {np.percentile([r for *_, r in rngs], 25):.2%}, p75 {np.percentile([r for *_, r in rngs], 75):.2%} → UMBRAL {thr:.1%}")
    F = features(H)
    F["y"] = (F["rng"] >= thr).astype(int)
    F["day"] = pd.to_datetime(F["h"] * 3600, unit="s").dt.strftime("%Y-%m-%d")
    print(f"Horas-moneda: {len(F)} · monedas {F['inst'].nunique()} · peligro {F['y'].sum()} ({F['y'].mean():.1%})")
    # (2) ¿se repite?
    prev = F["p1_rng"] >= thr
    print(f"¿Se repite? P(peligro | hora anterior peligro) = {F.loc[prev, 'y'].mean():.1%} ({prev.sum()} horas) "
          f"frente a {F.loc[~prev, 'y'].mean():.1%} si no; tasa base {F['y'].mean():.1%}")
    tr, te = F[F["day"] <= "2026-12-24"], F[F["day"] >= "2026-12-25"]
    print(f"Entrenamiento {len(tr)} horas ({tr['y'].sum()} peligro) · prueba {len(te)} horas ({te['y'].sum()} peligro)")
    m = lgb.LGBMClassifier(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=50, subsample=0.8,
                           subsample_freq=1, colsample_bytree=0.8, verbose=-1)
    tr, te = tr.astype({f: float for f in FEATS}), te.astype({f: float for f in FEATS})
    m.fit(tr[FEATS], tr["y"])
    p = m.predict_proba(te[FEATS])[:, 1]
    auc = roc_auc_score(te["y"], p)
    k = int(round(0.10 * len(te)))
    top = np.argsort(-p)[:k]
    caught = te["y"].values[top].sum() / te["y"].sum()
    sp = te["p1_rng"] >= thr
    simple_rate = te.loc[sp, "y"].sum() / max(sp.sum(), 1)
    model_rate = te["y"].values[top].sum() / max(k, 1)
    auc_simple = roc_auc_score(te["y"], te["p1_rng"].fillna(0))
    print(f"\nPRUEBA (25-29/12): AUC modelo {auc:.3f} (solo el rango de la hora anterior: {auc_simple:.3f})")
    print(f"Saltarse el 10 % con más riesgo ({k} horas) evita {caught:.1%} de las horas de peligro · acierto por hora saltada {model_rate:.1%}")
    print(f"Regla simple «la hora anterior fue peligro»: salta {sp.sum()} horas ({sp.mean():.1%}), evita "
          f"{te.loc[sp, 'y'].sum() / te['y'].sum():.1%} · acierto por hora saltada {simple_rate:.1%}")
    ok = auc >= 0.70 and caught >= 0.30 and model_rate > simple_rate
    enough = te["y"].sum() >= 30
    print(f"\nVEREDICTO (regla fijada): {'PASA' if ok else 'NO PASA'} · AUC≥0,70 {auc >= 0.70} · evita≥30 % {caught >= 0.30} · "
          f"bate a la simple {model_rate > simple_rate}" + ("" if enough else " · NO CONCLUYENTE (< 30 horas de peligro)"))
    imp = sorted(zip(FEATS, m.feature_importances_), key=lambda x: -x[1])
    print("Lo que más usa el modelo:", ", ".join(f"{f} {v}" for f, v in imp[:6]))
    # por día de prueba, para ver si es estable
    te = te.assign(p=p)
    for d, g in te.groupby("day"):
        if g["y"].sum() >= 3 and g["y"].nunique() == 2:
            print(f"  {d}: {len(g)} horas, {g['y'].sum()} peligro, AUC {roc_auc_score(g['y'], g['p']):.2f}")


if __name__ == "__main__":
    if sys.argv[1] == "minutos":
        minutes(sys.argv[2:-1], Path(sys.argv[-1]))
    elif sys.argv[1] == "probar":
        probar(sys.argv[2], Path(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
