"""Pieza C de docs/capa_adaptativa.md: ¿anuncian las condiciones del mercado al entrar qué operaciones acabarán mal?

Uso en el VPS (desde ~/edge-lab):  .venv/bin/python research/mm_features.py [carpeta_datos]

Qué hace:
1. Toma todas las operaciones cerradas de microtransacciones (v2, v3, v4 y adaptativa). Etiqueta: BIEN si cerró con
   orden límite (objetivo o empate), MAL si cerró a mercado (stop o tiempo).
2. Reconstruye con la grabadora (data/market/AAAA-MM-DD.sqlite, una foto por segundo) cómo estaba el mercado JUSTO
   ANTES de entrar (solo segundos anteriores a la entrada, nunca posteriores):
   - spread_bp: diferencia compra/venta en puntos básicos
   - imb_l1: desequilibrio de tamaños en el mejor precio (+ = a favor de nuestra posición)
   - ofi_10 / ofi_60: desequilibrio del flujo de órdenes en el mejor nivel (Cont, Kukanov y Stoikov), a favor (+)
   - flow_10 / flow_60: volumen comprador frente a vendedor, a favor (+)
   - ret_60 / ret_300 / ret_900: movimiento previo del precio, a favor (+)
   - vol_60 / vol_300: volatilidad segundo a segundo
   - n_60: número de operaciones del mercado en el último minuto (actividad)
   - hour: hora UTC
3. Análisis por variable (terciles): % de operaciones MAL y resultado medio; comprueba si se repite en las dos mitades.
4. Modelo sencillo (regresión logística, sin librerías extra) validado HACIA DELANTE: se entrena con lo anterior y se
   prueba con lo posterior, dejando 4 h de hueco. Se mide si saltarse las entradas que el modelo ve más arriesgadas
   habría mejorado el resultado en las partes de prueba.
5. Guarda la tabla en <carpeta_datos>/mm_features.csv para análisis posteriores.

Fijado antes de ver resultados: con pocas operaciones esto es un INDICIO. El modelo solo pasaría a papel si mejora en
todas las partes de prueba y con al menos ~2.000 operaciones (docs/capa_adaptativa.md, pieza C).
"""

from __future__ import annotations

import math
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
STRATEGIES = ("market_maker_v2", "market_maker_v3", "market_maker_v4", "market_maker_v5", "market_maker_v6", "market_maker_v7", "market_maker_v8", "market_maker_v9", "market_maker_v10", "market_maker_adapt")
FEATURES = ["spread_bp", "imb_l1", "ofi_10", "ofi_60", "flow_10", "flow_60", "ret_60", "ret_300", "ret_900",
            "vol_60", "vol_300", "n_60", "hour"]
LOOKBACK = 900  # segundos de historia antes de cada entrada
PURGE = 4 * 3600  # hueco entre entrenamiento y prueba (lo que puede durar una operación de la v4)
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


# --- datos -------------------------------------------------------------------------------------------------------
def load_trips(root: Path) -> pd.DataFrame:
    led = sqlite3.connect(f"file:{root / 'ledger.sqlite'}?mode=ro", uri=True)
    q = ("SELECT strategy, inst, entry_ts, exit_ts, entry_px, net_ret, note FROM round_trips "
         f"WHERE status='closed' AND strategy IN ({','.join('?' * len(STRATEGIES))}) ORDER BY entry_ts")
    t = pd.read_sql_query(q, led, params=STRATEGIES)
    if t.empty:
        return t
    parts = t["note"].fillna("").str.split()
    t["side"] = np.where(parts.str[0] == "long", 1, -1)
    t["exit"] = parts.str[1].fillna("")
    t["bad"] = (~t["exit"].str.startswith("maker")).astype(int)
    return t


class Recorder:
    """Lee las fotos por segundo de la grabadora, abriendo el archivo de cada día una sola vez."""

    def __init__(self, root: Path):
        self.dir = root / "market"
        self.conns: dict[str, sqlite3.Connection | None] = {}

    def _conn(self, day: str):
        if day not in self.conns:
            p = self.dir / f"{day}.sqlite"
            self.conns[day] = sqlite3.connect(f"file:{p}?mode=ro", uri=True) if p.exists() else None
        return self.conns[day]

    def window(self, table: str, cols: str, inst: str, t0: float, t1: float) -> pd.DataFrame:
        days = sorted({datetime.fromtimestamp(x, timezone.utc).strftime("%Y-%m-%d") for x in (t0, t1)})
        frames = []
        for d in days:
            c = self._conn(d)
            if c is None:
                continue
            frames.append(pd.read_sql_query(f"SELECT ts, {cols} FROM {table} WHERE inst=? AND ts>=? AND ts<? ORDER BY ts",
                                            c, params=(inst, int(t0), int(t1))))
        frames = [f for f in frames if len(f)]
        return pd.concat(frames, ignore_index=True).astype(float) if frames else pd.DataFrame()


def ofi(b: pd.DataFrame) -> np.ndarray:
    """Desequilibrio del flujo de órdenes en el mejor nivel, por segundo (Cont, Kukanov y Stoikov 2014)."""
    bid, ask, bs, az = (b[c].to_numpy(float) for c in ("bid", "ask", "bid_sz", "ask_sz"))
    e = np.zeros(len(b))
    if len(b) < 2:
        return e
    e[1:] = ((bid[1:] >= bid[:-1]) * bs[1:] - (bid[1:] <= bid[:-1]) * bs[:-1]
             - (ask[1:] <= ask[:-1]) * az[1:] + (ask[1:] >= ask[:-1]) * az[:-1])
    return e


def features(row, rec: Recorder) -> dict | None:
    t1 = math.floor(row.entry_ts)  # solo segundos completos ANTERIORES a la entrada
    b = rec.window("bbo_1s", "bid, ask, bid_sz, ask_sz", row.inst, t1 - LOOKBACK, t1)
    if len(b) < 60 or b.ts.iloc[-1] < t1 - 5:
        return None
    tr = rec.window("trades_1s", "buy_vol, sell_vol, n", row.inst, t1 - LOOKBACK, t1)
    s = row.side
    mid = (b.bid + b.ask) / 2
    last = b.iloc[-1]
    e = ofi(b)
    depth = float((b.bid_sz + b.ask_sz).tail(60).mean()) / 2 or 1.0
    r1 = np.diff(np.log(mid.to_numpy()))

    def ret(sec):
        old = mid[b.ts <= t1 - sec]
        return s * (mid.iloc[-1] / old.iloc[-1] - 1) if len(old) else np.nan

    def flow(sec):
        w = tr[tr.ts >= t1 - sec] if len(tr) else tr
        tot = float(w.buy_vol.sum() + w.sell_vol.sum()) if len(w) else 0.0
        return s * float(w.buy_vol.sum() - w.sell_vol.sum()) / tot if tot > 0 else 0.0

    return {
        "spread_bp": (last.ask - last.bid) / ((last.ask + last.bid) / 2) * 1e4,
        "imb_l1": s * (last.bid_sz - last.ask_sz) / (last.bid_sz + last.ask_sz) if last.bid_sz + last.ask_sz > 0 else 0.0,
        "ofi_10": s * e[b.ts.to_numpy() >= t1 - 10].sum() / depth,
        "ofi_60": s * e[b.ts.to_numpy() >= t1 - 60].sum() / depth,
        "flow_10": flow(10), "flow_60": flow(60),
        "ret_60": ret(60), "ret_300": ret(300), "ret_900": ret(LOOKBACK - 1),
        "vol_60": float(np.std(r1[-60:])) if len(r1) >= 10 else np.nan,
        "vol_300": float(np.std(r1[-300:])) if len(r1) >= 10 else np.nan,
        "n_60": math.log1p(float(tr[tr.ts >= t1 - 60].n.sum())) if len(tr) else 0.0,
        "hour": datetime.fromtimestamp(t1, timezone.utc).hour,
    }


# --- modelo ------------------------------------------------------------------------------------------------------
def fit_logistic(X: np.ndarray, y: np.ndarray, l2: float = 1.0, iters: int = 500) -> tuple[np.ndarray, float]:
    """Regresión logística con penalización L2 (Newton), sin dependencias."""
    n, k = X.shape
    w, b = np.zeros(k), float(np.log((y.mean() + 1e-3) / (1 - y.mean() + 1e-3)))
    for _ in range(iters):
        p = 1 / (1 + np.exp(-(X @ w + b)))
        g_w = X.T @ (p - y) / n + l2 * w / n
        g_b = float((p - y).mean())
        W = p * (1 - p)
        H = (X.T * W) @ X / n + l2 * np.eye(k) / n
        try:
            step = np.linalg.solve(H, g_w)
        except np.linalg.LinAlgError:
            break
        w -= step
        b -= g_b / max(float(W.mean()), 1e-6)
        if np.abs(step).max() < 1e-8:
            break
    return w, b


def auc(score: np.ndarray, y: np.ndarray) -> float:
    """Probabilidad de que una operación MAL tenga más riesgo previsto que una BIEN (0,5 = azar)."""
    pos, neg = score[y == 1], score[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    ranks = pd.Series(np.concatenate([pos, neg])).rank().to_numpy()
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def walk_forward(d: pd.DataFrame, folds: int = 4) -> pd.DataFrame:
    """Entrena con lo anterior y prueba con lo siguiente (con hueco de PURGE). En prueba se salta una entrada si la
    probabilidad prevista de acabar MAL hace negativo su valor esperado: p > ganancia media / (ganancia + pérdida
    media), con esas medias calculadas SOLO con datos de entrenamiento."""
    d = d.sort_values("entry_ts").reset_index(drop=True)
    edges = np.linspace(0, len(d), folds + 2).astype(int)  # la primera parte solo entrena
    rows = []
    for f in range(1, folds + 1):
        test = d.iloc[edges[f]:edges[f + 1]]
        train = d[d.entry_ts < test.entry_ts.min() - PURGE]
        if len(train) < 50 or train.bad.nunique() < 2 or test.empty:
            rows.append({"parte": f, "entrena": len(train), "prueba": len(test), "nota": "pocos datos para entrenar"})
            continue
        mu, sd = train[FEATURES].mean(), train[FEATURES].std().replace(0, 1)
        Xtr = ((train[FEATURES] - mu) / sd).fillna(0).to_numpy()
        Xte = ((test[FEATURES] - mu) / sd).fillna(0).to_numpy()
        w, b = fit_logistic(Xtr, train.bad.to_numpy(float))
        win = float(train.net_ret[train.bad == 0].mean())
        loss = float(-train.net_ret[train.bad == 1].mean())
        p_star = win / (win + loss) if win > 0 and loss > 0 else 0.5
        score = Xte @ w + b
        keep = 1 / (1 + np.exp(-score)) < p_star
        rows.append({"parte": f, "entrena": len(train), "prueba": len(test), "auc": auc(score, test.bad.to_numpy()),
                     "mal_%_todas": test.bad.mean(), "mal_%_quedan": test.bad[keep].mean() if keep.any() else np.nan,
                     "neto_todas": test.net_ret.sum(), "neto_quedan": test.net_ret[keep].sum(),
                     "se_salta": 1 - keep.mean(), "nota": ""})
    return pd.DataFrame(rows)


# --- informe -----------------------------------------------------------------------------------------------------
def main() -> None:
    t = load_trips(ROOT)
    if t.empty:
        raise SystemExit("No hay operaciones de microtransacciones")
    rec = Recorder(ROOT)
    feats, skipped = [], 0
    for r in t.itertuples():
        f = features(r, rec)
        if f is None:
            skipped += 1
            feats.append({k: np.nan for k in FEATURES})
        else:
            feats.append(f)
    d = pd.concat([t.reset_index(drop=True), pd.DataFrame(feats)], axis=1)
    d = d.dropna(subset=["spread_bp"])
    print(f"Operaciones: {len(t)} · con datos de la grabadora: {len(d)} · sin datos: {skipped} "
          f"(la grabación de las monedas del escáner empezó el 15-12 a mediodía)")
    if len(d) < 30:
        raise SystemExit("Muy pocas operaciones con datos grabados todavía: vuelve a ejecutarlo en unos días")
    print("Por estrategia:", d.groupby("strategy").agg(n=("bad", "size"), mal=("bad", "mean"),
                                                         neto=("net_ret", "sum")).round(4).to_dict("index"))
    print(f"Operaciones MAL (cerradas a mercado): {d.bad.mean():.1%} · resultado neto sumado {d.net_ret.sum():+.4f}")
    d.to_csv(ROOT / "mm_features.csv", index=False)

    print("\n== 1. Cada variable por terciles: % de operaciones MAL y resultado medio (+ = a favor de la posición)")
    half = d.entry_ts.median()
    summary = []
    for f in FEATURES:
        x = d[f]
        if x.nunique() < 2:
            continue
        tq = pd.qcut(x.rank(method="first"), 3, labels=["bajo", "medio", "alto"])  # rangos: siempre 3 grupos
        g = d.groupby(tq, observed=True).agg(n=("bad", "size"), mal=("bad", "mean"), neto_medio=("net_ret", "mean"))
        # ¿el tercil con menos MAL es el mismo en las dos mitades?
        same = []
        for part in (d.entry_ts < half, d.entry_ts >= half):
            gg = d[part].groupby(tq[part], observed=True).bad.mean()
            same.append(gg.idxmin() if len(gg) else None)
        a = auc(x.fillna(x.median()).to_numpy(), d.bad.to_numpy())
        summary.append({"variable": f, "auc": a, "mal_bajo": g.mal.iloc[0], "mal_alto": g.mal.iloc[-1],
                        "neto_bajo": g.neto_medio.iloc[0], "neto_alto": g.neto_medio.iloc[-1],
                        "mejor_tercil_mitad1": same[0], "mejor_tercil_mitad2": same[1],
                        "estable": "sí" if same[0] == same[1] else "no"})
    s = pd.DataFrame(summary)
    s["fuerza"] = (s.auc - 0.5).abs()
    print(s.sort_values("fuerza", ascending=False).drop(columns="fuerza").round(4).to_string(index=False))
    print("  (auc: 0,5 = no dice nada; por encima, valores ALTOS anuncian MAL; por debajo, valores BAJOS anuncian MAL)")

    print("\n== 2. Modelo validado hacia delante: ¿saltarse las entradas con valor esperado negativo habría mejorado?")
    wf = walk_forward(d)
    print(wf.round(4).to_string(index=False))
    ok = wf.dropna(subset=["auc"]) if "auc" in wf else wf.iloc[0:0]
    if len(ok):
        better = (ok.neto_quedan > ok.neto_todas).sum()
        print(f"  mejora en {better} de {len(ok)} partes de prueba · auc medio {ok.auc.mean():.3f}")
    print("  Recordatorio: con pocas operaciones es un indicio. Para pasar a papel: mejorar en TODAS las partes y ~2.000"
          " operaciones.")


if __name__ == "__main__":
    main()
