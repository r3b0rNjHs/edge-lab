"""¿Qué hacer después de una operación perdedora en Microtransacciones? (pausa de 5 min y alternativas)

Uso en el VPS (desde ~/edge-lab):  .venv/bin/python research/mm_cooldown.py [carpeta]

Pregunta del usuario (15-12-2026): la pausa fija de 5 minutos tras cada operación con pérdidas, igual en todas las
versiones, no parece la mejor solución. Nunca se probó: se puso en la v2 por prudencia.

Lo que ya sabíamos (mm2_diagnose, sección 3): tras un stop, la siguiente operación en la misma moneda NO tiene más
stops (13 % frente a 15 %). Pero esas operaciones llegaban ya pasados los 5 min de pausa: de lo que pasa DENTRO de la
pausa no sabíamos nada.

Truco para verlo con datos reales: v2, v3, v4, v5, v6 y la adaptativa operan las mismas monedas a la vez, cada una
con su cuenta. Cuando una pierde y entra en pausa, las demás siguen operando: sus entradas muestran lo que habría
pasado entrando durante la pausa. Se juntan las entradas de todas las versiones (una sola vez si coinciden moneda,
lado y segundo) y las pérdidas de todas.

Método (fijado antes de ver los resultados):
- Cada entrada se juzga con las MISMAS reglas de salida, simuladas con velas de 1 min de OKX: las de la v4 (objetivo
  al otro lado del spread, empate a los 30 min, máximo 4 h, stop de catástrofe 10 %), porque las versiones salen
  distinto y así se comparan entre sí. También el markout: cuánto se mueve el precio a favor a los 5 y 15 min, que no
  depende de ninguna regla de salida.
- Sección 1: resultado de las entradas según el tiempo desde la última pérdida en esa moneda y según si van del
  mismo lado que la pérdida o del contrario.
- Sección 2: políticas de pausa. Cada política bloquea algunas entradas; se compara la suma de lo que queda con no
  hacer pausa, en las dos mitades de la muestra. Lo que más importa es el resultado medio de las entradas
  bloqueadas: si es positivo, la pausa nos quita operaciones buenas.
- Límites: las pérdidas que disparan la pausa son las reales (con otra política habrían sido otras); no se pueden
  añadir entradas que ninguna versión llegó a hacer. Con pocas pérdidas, es un indicio.
"""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("mm2d", Path(__file__).parent / "mm2_diagnose.py")
_argv, sys.argv = sys.argv, sys.argv[:1]
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)
sys.argv = _argv

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
STRATEGIES = ("market_maker_v2", "market_maker_v3", "market_maker_v4", "market_maker_v5", "market_maker_v6",
              "market_maker_v7", "market_maker_v8", "market_maker_v9", "market_maker_v10",
              "market_maker_adapt")
SLIP = 0.0013  # deslizamiento medio de los stops reales de la v2 (diagnóstico del 15-12)
V4 = dict(stop=0.10, hold=30, extra=210)  # reglas de salida comunes para juzgar todas las entradas
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


# --- políticas de pausa ------------------------------------------------------------------------------------------
# Cada una recibe la entrada (ts, side) y las pérdidas previas de esa moneda (lista de (exit_ts, side), ordenada) y
# las velas, y dice si la entrada se bloquea.

def _recent(losses, ts, secs):
    return [x for x in losses if ts - secs <= x[0] <= ts]


def p_none(ts, side, losses, c):
    return False


p_none.__name__ = "sin pausa"


def p_fixed(mins):
    def f(ts, side, losses, c):
        return bool(_recent(losses, ts, mins * 60))
    f.__name__ = f"pausa {mins} min (ambos lados)"
    return f


def p_side(mins):
    def f(ts, side, losses, c):
        return any(s == side for _, s in _recent(losses, ts, mins * 60))
    f.__name__ = f"pausa {mins} min solo del lado que perdió"
    return f


def p_escalating(ts, side, losses, c):
    """1 pérdida en 30 min → 2 min; 2 → 15 min; 3 o más → 60 min (desde la última)."""
    n = len(_recent(losses, ts, 1800))
    if n == 0:
        return False
    last = max(x[0] for x in losses if x[0] <= ts)
    wait = {1: 120, 2: 900}.get(n, 3600)
    return ts - last < wait


p_escalating.__name__ = "escalonada (2 / 15 / 60 min según pérdidas en 30 min)"


def p_calm(ts, side, losses, c):
    """Tras una pérdida, esperar a que el mercado se calme: el rango del último minuto cerrado no supera la mediana
    de la hora anterior a la pérdida. Como mucho 30 min."""
    rec = _recent(losses, ts, 1800)
    if not rec or c is None or c.empty:
        return False
    last = max(x[0] for x in rec)
    m = int(ts // 60 * 60)
    prev = c.loc[m - 60: m - 60]  # último minuto CERRADO antes de la entrada
    ref = c.loc[int(last // 60 * 60) - 3600: int(last // 60 * 60) - 60]
    if prev.empty or len(ref) < 20:
        return False
    rng = lambda d: (d.h - d.l) / d.c  # noqa: E731
    return float(rng(prev).iloc[-1]) > float(rng(ref).median())


p_calm.__name__ = "hasta que el mercado se calme (máx. 30 min)"

POLICIES = [p_none, p_fixed(5), p_fixed(2), p_fixed(15), p_side(5), p_side(15), p_escalating, p_calm]


def load(root: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    led = sqlite3.connect(f"file:{root / 'ledger.sqlite'}?mode=ro", uri=True)
    q = ",".join("?" * len(STRATEGIES))
    t = pd.read_sql_query(f"SELECT * FROM round_trips WHERE status='closed' AND strategy IN ({q}) ORDER BY entry_ts",
                          led, params=STRATEGIES)
    if t.empty:
        raise SystemExit("No hay operaciones cerradas de microtransacciones")
    t["side"] = np.where(t["note"].str.startswith("long"), 1, -1)
    t["exit"] = t["note"].str.split().str[1].str.replace("taker-", "", regex=False)
    losses = t[t.net_ret < 0][["inst", "exit_ts", "side", "strategy"]].sort_values("exit_ts")
    t["key"] = t.inst + "|" + t.side.astype(str) + "|" + t.entry_ts.round().astype(int).astype(str)
    e = t.drop_duplicates("key").reset_index(drop=True)  # una entrada por moneda, lado y segundo
    return e, losses


def annotate(e: pd.DataFrame, losses: pd.DataFrame, candles: dict) -> pd.DataFrame:
    """Resultado común (reglas de la v4), markouts y relación con la última pérdida previa en la moneda."""
    out = []
    for r in e.itertuples():
        c = candles.get(r.inst)
        tgt = r.ideal_ret if r.ideal_ret and r.ideal_ret > 0 else 0.0014
        net, how = D.simulate(r, c, tgt, V4["stop"], V4["hold"], SLIP, extra=V4["extra"]) if c is not None \
            else (np.nan, "sin datos")
        mk = {}
        for w in (5, 15):
            p = D.path_after(c, r.entry_ts, w) if c is not None else pd.DataFrame()
            mk[w] = r.side * (p.c.iloc[-1] / r.entry_px - 1) if len(p) else np.nan
        prev = losses[(losses.inst == r.inst) & (losses.exit_ts <= r.entry_ts)]
        if prev.empty:
            dt, same = np.nan, None
        else:
            dt = (r.entry_ts - prev.exit_ts.iloc[-1]) / 60
            same = bool(prev.side.iloc[-1] == r.side)
        out.append(dict(net=net, how=how, mk5=mk[5], mk15=mk[15], dt=dt, same=same))
    return pd.concat([e, pd.DataFrame(out, index=e.index)], axis=1)


def evaluate(a: pd.DataFrame, losses: pd.DataFrame, candles: dict) -> pd.DataFrame:
    a = a.dropna(subset=["net"]).sort_values("entry_ts")
    half = a.entry_ts.median()
    by_inst = {i: list(zip(g.exit_ts, g.side)) for i, g in losses.groupby("inst")}
    rows = []
    for pol in POLICIES:
        blk = np.array([pol(r.entry_ts, r.side, by_inst.get(r.inst, []), candles.get(r.inst))
                        for r in a.itertuples()])
        keep = a[~blk]
        h1, h2 = keep[keep.entry_ts <= half].net.sum(), keep[keep.entry_ts > half].net.sum()
        b = a[blk]
        rows.append(dict(politica=pol.__name__, operan=len(keep), bloqueadas=len(b), neto_total=keep.net.sum(),
                         mitad_1=h1, mitad_2=h2, media_bloqueadas=b.net.mean() if len(b) else np.nan,
                         mk15_bloqueadas=b.mk15.mean() if len(b) else np.nan))
    r = pd.DataFrame(rows).set_index("politica")
    base = r.iloc[0]
    r["mejora_2_mitades"] = np.where((r.mitad_1 > base.mitad_1) & (r.mitad_2 > base.mitad_2), "sí", "no")
    r.iloc[0, r.columns.get_loc("mejora_2_mitades")] = ""
    return r


def main() -> None:
    e, losses = load(ROOT)
    print(f"Entradas distintas: {len(e)} · pérdidas (todas las versiones): {len(losses)} · "
          f"monedas: {', '.join(e.inst.value_counts().head(5).index)}")
    candles = {}
    for inst in e.inst.unique():
        sub = e[e.inst == inst]
        candles[inst] = D.fetch_1m(inst, sub.entry_ts.min() - 3700, min(time.time(), sub.exit_ts.max() + 5 * 3600))
    a = annotate(e, losses, candles)
    a.to_csv(ROOT / "mm_cooldown.csv", index=False)

    print("\n== 1. Entradas según el tiempo desde la última pérdida en esa moneda (resultado con las reglas de la v4)")
    d = a.dropna(subset=["net"]).copy()
    d["tramo"] = pd.cut(d.dt.fillna(1e9), [-0.01, 1, 5, 15, 60, 1e10],
                        labels=["0-1 min", "1-5 min", "5-15 min", "15-60 min", "> 60 min o nunca"])
    g = d.groupby("tramo", observed=False).agg(n=("net", "size"), neto_medio=("net", "mean"),
                                               malas=("how", lambda x: (x != "maker").mean()),
                                               mk5=("mk5", "mean"), mk15=("mk15", "mean"))
    print(g.round(4))
    print("-- en los primeros 15 min: mismo lado que la pérdida o contrario")
    near = d[d.dt <= 15]
    if len(near):
        print(near.groupby("same").agg(n=("net", "size"), neto_medio=("net", "mean"),
                                       malas=("how", lambda x: (x != "maker").mean()),
                                       mk15=("mk15", "mean")).rename(index={True: "mismo lado", False: "contrario"})
              .round(4))
    print("  (malas = no cerró en el objetivo; mk = movimiento del precio a favor a los 5/15 min)")

    print("\n== 2. Políticas de pausa (suma de rentabilidades de las entradas que se dejan operar)")
    print(evaluate(a, losses, candles).round(4).to_string())
    print("  media_bloqueadas > 0: la pausa quita operaciones que habrían ganado.")
    print("  Regla fijada: una política solo cuenta si mejora a 'sin pausa' en LAS DOS mitades.")
    n_near = int((d.dt <= 15).sum())
    if n_near < 50:
        print(f"  Atención: solo {n_near} entradas en los 15 min siguientes a una pérdida; es un indicio, no una prueba.")


if __name__ == "__main__":
    main()
