"""Fase 2 del cerebro: ¿se pueden ver venir las pérdidas grandes? Entrenar y validar hacia delante.

Uso (en el VPS, desde ~/edge-lab):
    .venv/bin/python research/brain_train.py [--fuente historial] [--bloque 5] [--datos data]

Reglas fijadas en docs/cerebro.md §7 (16-12-2026), ANTES de ver estos resultados:
- Bloques de días consecutivos. Cada bloque se prueba con un modelo entrenado SOLO con los días anteriores (al menos
  10), quitando las oportunidades de las 4 h previas al bloque (purga: su resultado aún no se conocía).
- Decisión: entrar si p_grande < g/(g+L), con g y L medidos en el entrenamiento (no se busca el mejor umbral).
- Éxito: con ≥ 4 bloques de prueba, la política «v4 + cerebro» gana más que «v4 sola» en todos los bloques o en todos
  menos uno, y en el total; evita ≥ 50 % de las pérdidas grandes y quita ≤ 40 % de las ganadoras.
- Dos modelos (logística y LightGBM con parámetros fijos): se informa de los dos y cuenta el número de modelos
  probados. Las variables, las de edge_lab/brain/features.py que tienen dato en ≥ 50 % de las filas.
Además, sin decidir nada: calibración (lo que dice frente a lo que pasa), importancia de variables y resultado por
moneda. Al final guarda en data/brain/models/ el modelo entrenado con todo, marcado como válido o no.

Ojo con el historial: da por ejecutadas todas las órdenes (no ve la selección adversa). Si aquí no hay nada, con
velas no se ven venir; si hay algo, falta comprobarlo con la grabadora y en vivo (fases 3-4).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from edge_lab.brain import features as F  # noqa: E402
from edge_lab.brain.label import MAX_HOLD  # noqa: E402
from edge_lab.brain.model import Boosted, Logistic, auc, lightgbm_available, threshold  # noqa: E402

MIN_TRAIN_DAYS = 10
MIN_BLOCKS = 4
MIN_AVOIDED, MAX_WINNERS_LOST = 0.50, 0.40
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)


def load(db: Path, sources: list[str]) -> pd.DataFrame:
    import sqlite3

    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    q = (f"SELECT ts, inst, side, src, features, net, big FROM opportunities WHERE src IN "
         f"({','.join('?' * len(sources))}) AND filled=1 AND net IS NOT NULL ORDER BY ts")
    rows = c.execute(q, sources).fetchall()
    c.close()
    feats = [json.loads(r[4]) for r in rows]
    d = pd.DataFrame(feats)
    d["ts"], d["inst"], d["side"], d["src"] = [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows], \
        [r[3] for r in rows]
    d["net"], d["big"] = [float(r[5]) for r in rows], [int(r[6]) for r in rows]
    return d


USE_V2 = False


def usable(d: pd.DataFrame) -> list[str]:
    out = []
    for c in F.ALL:
        if c in F.V2_FEATURES and not USE_V2:  # las pruebas fijadas antes del 26-12 van con la versión 1
            continue
        if c in d and d[c].notna().mean() >= 0.5 and d[c].nunique(dropna=True) > 1:
            out.append(c)
    return out


def blocks(d: pd.DataFrame, days: float) -> list[tuple[float, float]]:
    t0 = d["ts"].min() + MIN_TRAIN_DAYS * 86400
    end = d["ts"].max() + 1
    out, a = [], t0
    while a < end:
        out.append((a, min(a + days * 86400, end)))
        a += days * 86400
    if len(out) > 1 and out[-1][1] - out[-1][0] < days * 86400 / 2:  # el último trozo corto se une al anterior
        out[-2] = (out[-2][0], out[-1][1])
        out.pop()
    return out


def evaluate(d: pd.DataFrame, cols: list[str], make, days: float):
    res, preds = [], []
    for a, b in blocks(d, days):
        tr = d[d["ts"] < a - MAX_HOLD]
        te = d[(d["ts"] >= a) & (d["ts"] < b)]
        if len(te) == 0 or tr["big"].sum() < 20:
            continue
        m = make(cols).fit(tr[cols].to_numpy(float), tr["big"].to_numpy(float))
        thr = threshold(tr["net"].to_numpy(), tr["big"].to_numpy())
        p = m.predict(te[cols].to_numpy(float))
        take = p < thr
        net, big = te["net"].to_numpy(), te["big"].to_numpy()
        wins = net > 0
        res.append({
            "desde": datetime.fromtimestamp(a, timezone.utc).strftime("%d/%m"),
            "hasta": datetime.fromtimestamp(b, timezone.utc).strftime("%d/%m"),
            "n": len(te), "grandes": int(big.sum()), "umbral": thr, "entra": float(take.mean()),
            "v4_sola": float(net.sum()), "con_cerebro": float(net[take].sum()),
            "evita_grandes": float((~take & (big == 1)).sum() / big.sum()) if big.sum() else np.nan,
            "quita_ganadoras": float((~take & wins).sum() / wins.sum()) if wins.sum() else np.nan,
            "auc": auc(p, big),
        })
        preds.append(te.assign(p=p, take=take))
    return pd.DataFrame(res), (pd.concat(preds) if preds else pd.DataFrame())


def verdict(r: pd.DataFrame) -> tuple[bool, str]:
    if len(r) < MIN_BLOCKS:
        return False, f"⏳ solo {len(r)} bloques de prueba (hacen falta {MIN_BLOCKS})"
    better = int((r["con_cerebro"] > r["v4_sola"]).sum())
    tot_ok = r["con_cerebro"].sum() > r["v4_sola"].sum()
    g = r["grandes"].to_numpy()
    avoided = float((r["evita_grandes"].fillna(0) * g).sum() / g.sum()) if g.sum() else 0.0
    w = r["n"].to_numpy()
    lost = float((r["quita_ganadoras"].fillna(0) * w).sum() / w.sum())
    ok = better >= len(r) - 1 and tot_ok and avoided >= MIN_AVOIDED and lost <= MAX_WINNERS_LOST
    txt = (f"gana en {better}/{len(r)} bloques · total {r['con_cerebro'].sum():+.2f} frente a "
           f"{r['v4_sola'].sum():+.2f} · evita {avoided:.0%} de las pérdidas grandes · quita ~{lost:.0%} de las "
           f"ganadoras")
    return ok, ("✅ PASA: " if ok else "❌ no pasa: ") + txt


def calibration(p: pd.DataFrame) -> pd.DataFrame:
    q = pd.qcut(p["p"].rank(method="first"), 10, labels=False)
    g = p.groupby(q)
    return pd.DataFrame({"n": g.size(), "dice": g["p"].mean(), "pasa": g["big"].mean(),
                         "neto_medio": g["net"].mean()}).rename_axis("decil")


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default="data")
    ap.add_argument("--fuente", default="historial", help="fuentes separadas por comas")
    ap.add_argument("--bloque", type=float, default=5.0, help="días por bloque de prueba")
    ap.add_argument("--v2", action="store_true",
                    help="usar también las variables de la versión 2 (26-12); NO en las pruebas fijadas antes")
    a = ap.parse_args()
    global USE_V2
    USE_V2 = a.v2
    datos = Path(a.datos)
    t = time.time()
    d = load(datos / "brain" / "memory.sqlite", a.fuente.split(","))
    if d.empty:
        raise SystemExit("La memoria no tiene oportunidades con resultado de esa fuente")
    cols = usable(d)
    print(f"Oportunidades: {len(d)} · pérdidas grandes: {int(d['big'].sum())} ({d['big'].mean():.2%}) · "
          f"monedas: {d['inst'].nunique()} · {pd.to_datetime(d['ts'].min(), unit='s'):%d/%m} → "
          f"{pd.to_datetime(d['ts'].max(), unit='s'):%d/%m}")
    print(f"Variables usadas ({len(cols)}): {', '.join(cols)}")
    models = [("logística", Logistic)] + ([("LightGBM", Boosted)] if lightgbm_available() else [])
    if not lightgbm_available():
        print("(LightGBM no está disponible: solo la logística. Para instalarlo: sudo apt install libgomp1 y .venv/bin/pip install lightgbm)")
    print(f"Modelos probados: {len(models)} (cuenta para no engañarnos: con más modelos, más fácil acertar por azar)")

    best = None
    for name, make in models:
        r, p = evaluate(d, cols, make, a.bloque)
        ok, txt = verdict(r)
        print(f"\n== {name}")
        if len(r):
            with pd.option_context("display.float_format", lambda v: f"{v:.4f}"):
                print(r.to_string(index=False))
        print(f"  → {txt}")
        if len(p):
            print("  Calibración (todo lo probado, de menor a mayor riesgo predicho):")
            with pd.option_context("display.float_format", lambda v: f"{v:.4f}"):
                print(calibration(p).to_string())
            per = p.groupby("inst").apply(lambda g: pd.Series({
                "n": len(g), "grandes": int(g["big"].sum()), "v4_sola": g["net"].sum(),
                "con_cerebro": g.loc[g["take"], "net"].sum()}), include_groups=False)
            print("  Por moneda (solo bloques de prueba):")
            with pd.option_context("display.float_format", lambda v: f"{v:+.3f}"):
                print(per.to_string())
        full = make(cols).fit(d[cols].to_numpy(float), d["big"].to_numpy(float))
        print("  Variables que más pesan (modelo con todo):")
        for c, v in full.importance()[:10]:
            print(f"    {c:<16} {v:+.3f}")
        out = datos / "brain" / "models"
        out.mkdir(parents=True, exist_ok=True)
        meta = {"trained": datetime.now(timezone.utc).isoformat(timespec="minutes"), "sources": a.fuente,
                "rows": len(d), "fver": F.VERSION, "valid": ok, "verdict": txt,
                "threshold": threshold(d["net"].to_numpy(), d["big"].to_numpy()), **full.to_json()}
        f = out / f"{full.kind}_{datetime.now(timezone.utc):%Y%m%d}.json"
        f.write_text(json.dumps(meta))
        print(f"  Guardado: {f} ({'válido' if ok else 'NO válido: no se usará para decidir'})")
        best = best or (ok and f)
    print(f"\nHecho en {time.time() - t:.0f} s.")
    print("Recordatorio: el historial da por ejecutadas todas las órdenes; lo que salga hay que confirmarlo con la "
          "grabadora y a la sombra (fase 3) antes de dejar que decida.")


if __name__ == "__main__":
    main()
