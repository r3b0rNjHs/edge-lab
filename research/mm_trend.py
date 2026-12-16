"""¿Evitar las pérdidas grandes de Microtransacciones? Tendencia de horas y límite de pérdida por moneda.

Uso en el VPS (desde ~/edge-lab):  .venv/bin/python research/mm_trend.py [carpeta]

Lo que pasó (16-12-2026): la v4 ganó 52 operaciones seguidas (+1,4 $) y perdió −10,2 % (−3,07 $) en una sola: un
corto en JELLYJELLY mientras la moneda subía durante horas. Y volvió a abrir otro corto en la misma moneda, que
también fue mal. La adaptativa se llevó la primera pérdida, pero su freno por moneda evitó la segunda. El filtro de
tendencia que se probó con la v2 miraba solo los 1, 5 y 15 minutos anteriores; uno de HORAS no se había probado.

Dos ideas a comprobar (fijadas antes de ver los resultados):
1. Filtro de tendencia larga: no abrir cortos si la moneda ha subido más de X % en las últimas W horas, ni largos si
   ha bajado más de X %. Se prueban W = 1, 2 y 4 h y X = 2, 3, 5 y 8 %.
2. Límite de pérdida por moneda: tras una operación que pierde más de L (de cualquier versión), no volver a entrar en
   esa moneda durante H horas. Se prueban L = 2 % y 5 %, H = 2, 6 y 24 h.

Método (el mismo que research/mm_cooldown.py):
- Entradas de todas las versiones juntas (una vez si coinciden moneda, lado y segundo), juzgadas con las mismas
  reglas de salida (las de la v4) sobre velas de 1 min de OKX. La tendencia se mide con velas ya cerradas antes de
  entrar.
- Una regla cuenta si mejora la suma frente a no filtrar en LAS DOS mitades de la muestra. Además se mira cuántas
  pérdidas grandes (< −2 %) evita y cuánto ganaban de media las entradas que quita.
- Límites: hay muy pocas pérdidas grandes (una o dos), así que el resultado orienta, no prueba. Las pérdidas que
  disparan el límite por moneda son las reales.
"""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("mmc", Path(__file__).parent / "mm_cooldown.py")
_argv, sys.argv = sys.argv, sys.argv[:1]
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
sys.argv = _argv
D = C.D

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
WINDOWS_H = (1, 2, 4)
THRESHOLDS = (0.02, 0.03, 0.05, 0.08)
LOSS_LIMITS = (0.02, 0.05)
BLOCK_H = (2, 6, 24)
BIG = -0.02  # pérdida grande


def against_trend(c: pd.DataFrame | None, ts: float, side: int, hours: float) -> float:
    """Movimiento de las últimas `hours` horas EN CONTRA de la posición (> 0: corto en una moneda que sube o largo
    en una que baja). Solo velas cerradas antes del minuto de entrada."""
    if c is None or c.empty:
        return np.nan
    m = int(ts // 60 * 60)
    past = c.loc[m - int(hours * 3600): m - 60]
    if len(past) < hours * 60 * 0.8:  # faltan datos
        return np.nan
    return side * -(past.c.iloc[-1] / past.o.iloc[0] - 1)


def add_trend(a: pd.DataFrame, candles: dict) -> pd.DataFrame:
    for w in WINDOWS_H:
        a[f"contra_{w}h"] = [against_trend(candles.get(r.inst), r.entry_ts, r.side, w) for r in a.itertuples()]
    return a


def summarize(a: pd.DataFrame, blk: np.ndarray, half: float) -> dict:
    keep, b = a[~blk], a[blk]
    return dict(operan=len(keep), quita=len(b), neto_total=keep.net.sum(),
                mitad_1=keep[keep.entry_ts <= half].net.sum(), mitad_2=keep[keep.entry_ts > half].net.sum(),
                grandes_quedan=int((keep.net < BIG).sum()), grandes_evitadas=int((b.net < BIG).sum()),
                media_quitadas=b.net.mean() if len(b) else np.nan, peor_queda=keep.net.min() if len(keep) else np.nan)


def trend_rules(a: pd.DataFrame) -> pd.DataFrame:
    half = a.entry_ts.median()
    rows = [dict(regla="sin filtro", **summarize(a, np.zeros(len(a), bool), half))]
    for w in WINDOWS_H:
        col = a[f"contra_{w}h"].fillna(-1.0).to_numpy()
        for x in THRESHOLDS:
            rows.append(dict(regla=f"contra > {x:.0%} en {w} h", **summarize(a, col > x, half)))
    return _mark(pd.DataFrame(rows).set_index("regla"))


def loss_limit_rules(a: pd.DataFrame, trips: pd.DataFrame) -> pd.DataFrame:
    half = a.entry_ts.median()
    rows = [dict(regla="sin límite", **summarize(a, np.zeros(len(a), bool), half))]
    for lim in LOSS_LIMITS:
        big = trips[trips.net_ret < -lim]
        by_inst = {i: g.exit_ts.to_numpy() for i, g in big.groupby("inst")}
        for h in BLOCK_H:
            def blocked(r):
                dt = r.entry_ts - by_inst.get(r.inst, np.array([]))
                return bool(((dt >= 0) & (dt < h * 3600)).any())
            blk = np.array([blocked(r) for r in a.itertuples()])
            rows.append(dict(regla=f"pierde > {lim:.0%} → {h} h fuera", **summarize(a, blk, half)))
    return _mark(pd.DataFrame(rows).set_index("regla"))


def _mark(r: pd.DataFrame) -> pd.DataFrame:
    base = r.iloc[0]
    r["mejora_2_mitades"] = np.where((r.mitad_1 > base.mitad_1) & (r.mitad_2 > base.mitad_2), "sí", "no")
    r.iloc[0, r.columns.get_loc("mejora_2_mitades")] = ""
    return r


def load_trips(root: Path) -> pd.DataFrame:
    """Todas las operaciones reales cerradas de microtransacciones (para el límite por moneda)."""
    led = sqlite3.connect(f"file:{root / 'ledger.sqlite'}?mode=ro", uri=True)
    q = ",".join("?" * len(C.STRATEGIES))
    return pd.read_sql_query(f"SELECT inst, exit_ts, net_ret FROM round_trips WHERE status='closed' "
                             f"AND strategy IN ({q})", led, params=C.STRATEGIES)


def main() -> None:
    e, losses = C.load(ROOT)
    trips = load_trips(ROOT)
    print(f"Entradas distintas: {len(e)} · operaciones reales que perdieron > 2 %: {int((trips.net_ret < -0.02).sum())}")
    candles = {}
    for inst in e.inst.unique():
        sub = e[e.inst == inst]
        candles[inst] = D.fetch_1m(inst, sub.entry_ts.min() - 4 * 3600 - 600,
                                   min(time.time(), sub.exit_ts.max() + 5 * 3600))
    a = add_trend(C.annotate(e, losses, candles), candles).dropna(subset=["net"]).sort_values("entry_ts")
    a.to_csv(ROOT / "mm_trend.csv", index=False)
    print(f"Con las reglas de la v4: suma {a.net.sum():+.4f} · pérdidas grandes (< −2 %): {int((a.net < BIG).sum())} "
          f"· peor {a.net.min():+.2%}")

    print("\n== 1. Resultado según el movimiento de las horas anteriores EN CONTRA de la posición")
    for w in WINDOWS_H:
        col = f"contra_{w}h"
        d = a.dropna(subset=[col]).copy()
        if len(d) < 30:
            continue
        d["tramo"] = pd.cut(d[col], [-1, -0.02, 0, 0.02, 0.05, 10],
                            labels=["a favor > 2 %", "a favor 0-2 %", "en contra 0-2 %", "en contra 2-5 %",
                                    "en contra > 5 %"])
        g = d.groupby("tramo", observed=False).agg(n=("net", "size"), neto_medio=("net", "mean"),
                                                   suma=("net", "sum"), grandes=("net", lambda x: int((x < BIG).sum())),
                                                   peor=("net", "min"))
        print(f"-- últimas {w} h\n{g.round(4)}")

    print("\n== 2. Filtro de tendencia larga (no ir contra un movimiento de horas)")
    print(trend_rules(a).round(4).to_string())

    print("\n== 3. Límite de pérdida por moneda (tras una pérdida grande, unas horas fuera de esa moneda)")
    print(loss_limit_rules(a, trips).round(4).to_string())
    print("  grandes_evitadas = pérdidas < −2 % que la regla habría evitado; media_quitadas > 0 = quita operaciones"
          " que ganaban.")
    print("  Regla fijada: solo cuenta si mejora a no filtrar en LAS DOS mitades. Con tan pocas pérdidas grandes, es"
          " una orientación.")


if __name__ == "__main__":
    main()
