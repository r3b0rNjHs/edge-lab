"""¿Se puede saber con las velas de ANTES de entrar qué entradas acabarán en stop? (idea `mm-cuando-cotizar-velas`)

Uso:  python research/mm_entry_timing.py [carpeta con ledger.sqlite]

Regla (fijada en research/ideas.json ANTES de ejecutar este script, commit 7cfff22):
- Entradas reales únicas (moneda, lado, tramo de 5 s) de v2-v10 y adaptativa. 'Tóxica' = acabó en taker-stop en la
  mayoría de las versiones que la tomaron.
- Variables: SOLO edge_lab/brain/features.py (bar_features + signed), velas de 1 min de OKX y BTC anteriores a la entrada.
- Corte por la mediana de la fecha; entrenar en una mitad y probar en la otra, en los dos sentidos.
- Modelos (3): logística estandarizada (C=1), LightGBM (100 árboles, prof. 3, mín. 20 por hoja), mejor variable sola.
- En prueba no se toman las entradas con el 20 % de puntuación más tóxica (umbral de la mitad de entrenamiento).
- Pasa si, en los dos sentidos: AUC ≥ 0,58; mejora la suma neta real de todas las versiones (comisiones ×1 y ×2);
  mejora en ≥ 2/3 de las versiones con ≥ 30 operaciones en esa mitad; quita ≤ 30 % de la ganancia de las ganadoras.
  Con < 30 tóxicas en una mitad de prueba: indicio.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.brain import features as F  # noqa: E402

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
SKIP = 0.20
SEED = 7


def fetch_1m(inst: str, t0: float, t1: float) -> F.Bars:
    """Velas de 1 min de OKX (con volumen) entre t0 y t1; solo las cerradas (confirm=1)."""
    rows, after = {}, str(int(t1 * 1000) + 60_000)
    while True:
        q = urllib.parse.urlencode({"instId": inst, "bar": "1m", "limit": "100", "after": after})
        for attempt in range(5):
            try:
                req = urllib.request.Request(f"https://www.okx.com/api/v5/market/history-candles?{q}",
                                             headers={"User-Agent": "edge-lab-research"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = json.load(r).get("data", [])
                break
            except Exception:  # noqa: BLE001
                time.sleep(1 + attempt * 2)
        else:
            raise SystemExit(f"OKX no responde para {inst}")
        if not data:
            break
        for c in data:
            if c[8] == "1":
                rows[int(c[0]) // 1000] = tuple(float(x) for x in c[1:6])
        after = data[-1][0]
        if int(after) / 1000 < t0:
            break
        time.sleep(0.12)
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["o", "h", "l", "c", "v"]).sort_index()
    df = df[df.index >= t0]
    return F.Bars(df.index.to_numpy(float), *(df[k].to_numpy(float) for k in ("o", "h", "l", "c", "v")))


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    led = sqlite3.connect(f"file:{ROOT / 'ledger.sqlite'}?mode=ro", uri=True)
    t = pd.read_sql_query("SELECT strategy, inst, entry_ts, entry_px, qty, net_ret, fees, note FROM round_trips "
                          "WHERE strategy LIKE 'market_maker_%' AND status='closed'", led)
    t["side"] = np.where(t.note.str.startswith("long"), 1, -1)
    t["stop"] = t.note.str.contains("stop")
    t["fee_ret"] = t.fees / (t.entry_px * t.qty).abs()
    t["key"] = t.inst + "|" + t.side.astype(str) + "|" + (t.entry_ts // 5).astype(int).astype(str)
    u = t.groupby("key").agg(inst=("inst", "first"), side=("side", "first"), ts=("entry_ts", "min"),
                             toxic=("stop", lambda x: x.mean() > 0.5)).reset_index()
    return t, u


def auc(y: np.ndarray, s: np.ndarray) -> float:
    """AUC por rangos (Mann-Whitney), con empates a medias."""
    y = np.asarray(y, int)
    n1 = int(y.sum())
    n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = pd.Series(s).rank().to_numpy()
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


class Logit:
    """Regresión logística con L2 (C=1, como sklearn): mediana para huecos, estandarizada, Newton."""

    def fit(self, X: pd.DataFrame, y: np.ndarray) -> "Logit":
        self.med = X.median()
        Z = X.fillna(self.med)
        self.mu, self.sd = Z.mean(), Z.std(ddof=0).replace(0, 1)
        A = np.c_[np.ones(len(Z)), ((Z - self.mu) / self.sd).to_numpy()]
        w = np.zeros(A.shape[1])
        reg = np.r_[0.0, np.ones(A.shape[1] - 1)]  # sin penalizar el término independiente
        for _ in range(50):
            p = 1 / (1 + np.exp(-A @ w))
            g = A.T @ (p - y) + reg * w
            H = (A * (p * (1 - p))[:, None]).T @ A + np.diag(reg)
            step = np.linalg.solve(H, g)
            w -= step
            if np.abs(step).max() < 1e-8:
                break
        self.w = w
        return self

    def score(self, X: pd.DataFrame) -> np.ndarray:
        Z = ((X.fillna(self.med) - self.mu) / self.sd).to_numpy()
        return 1 / (1 + np.exp(-(self.w[0] + Z @ self.w[1:])))


def models(Xa: pd.DataFrame, ya: np.ndarray):
    """Devuelve {nombre: función de puntuación} entrenados en (Xa, ya). Más alto = más tóxica."""
    import lightgbm as lgb

    out = {}
    lr = Logit().fit(Xa, ya)
    out["logística"] = lr.score
    gb = lgb.train({"objective": "binary", "max_depth": 3, "num_leaves": 8, "min_data_in_leaf": 20,
                    "learning_rate": 0.05, "seed": SEED, "verbose": -1}, lgb.Dataset(Xa, label=ya), num_boost_round=100)
    out["lightgbm"] = lambda X: gb.predict(X)
    best, bsc, bsign = None, 0.0, 1
    for k in Xa.columns:
        v = Xa[k].to_numpy()
        ok = ~np.isnan(v)
        if ok.sum() < 30:
            continue
        a = auc(ya[ok], v[ok])
        if np.isnan(a):
            continue
        if abs(a - 0.5) > bsc:
            best, bsc, bsign = k, abs(a - 0.5), (1 if a >= 0.5 else -1)
    med = float(Xa[best].median())
    out[f"sola: {best}"] = lambda X, k=best, s=bsign, m=med: s * X[k].fillna(m).to_numpy()
    return out


def main() -> None:
    t, u = load()
    print(f"Operaciones: {len(t)} · entradas únicas: {len(u)} · tóxicas: {int(u.toxic.sum())}")
    bars = {}
    for inst in list(u.inst.unique()) + ["BTC-USDT-SWAP"]:
        g = u[u.inst == inst] if inst != "BTC-USDT-SWAP" else u
        bars[inst] = fetch_1m(inst, g.ts.min() - 90 * 60, g.ts.max() + 60)
        print(f"  {inst}: {len(bars[inst].ts)} velas")
    feats = [F.signed(F.bar_features(bars[r.inst], int(r.ts), bars["BTC-USDT-SWAP"]), int(r.side))
             for r in u.itertuples()]
    X = pd.DataFrame(feats)[[k for k in F.BAR_FEATURES]].astype(float)
    print(f"  entradas sin velas suficientes: {int(X.isna().all(axis=1).sum())}")
    y = u.toxic.to_numpy(int)
    half = np.where(u.ts <= u.ts.median(), 1, 2)
    t["half"] = t.key.map(dict(zip(u.key, half)))

    rows = []
    verdict: dict[str, list[bool]] = {}
    for tr, te in ((1, 2), (2, 1)):
        A, B = half == tr, half == te
        ms = models(X[A], y[A])
        for name, score in ms.items():
            sa, sb = score(X[A]), score(X[B])
            thr = float(np.quantile(sa, 1 - SKIP))
            skip_keys = set(u.key[B][sb >= thr])
            tt = t[t.half == te]
            drop = tt.key.isin(skip_keys)
            ok_fee = all((tt.net_ret - (fm - 1) * tt.fee_ret)[~drop].sum() > (tt.net_ret - (fm - 1) * tt.fee_ret).sum()
                         for fm in (1, 2))
            vers = [v for v, g in tt.groupby("strategy") if len(g) >= 30]
            nv = sum(tt.net_ret[(tt.strategy == v) & ~drop].sum() > tt.net_ret[tt.strategy == v].sum() for v in vers)
            okv = nv >= np.ceil(2 / 3 * len(vers))
            wins = tt.net_ret[tt.net_ret > 0].sum()
            wq = tt.net_ret[(tt.net_ret > 0) & drop].sum() / wins if wins else 0.0
            a = auc(y[B], sb)
            ok = (a >= 0.58) and ok_fee and okv and wq <= 0.30
            key = name if not name.startswith("sola") else "sola"
            verdict.setdefault(key, []).append(ok)
            rows.append({"entrena→prueba": f"{tr}→{te}", "modelo": name, "auc": a,
                         "tóxicas_prueba": int(y[B].sum()), "entradas_prueba": int(B.sum()),
                         "quita_entradas": len(skip_keys), "tóxicas_quitadas": int(y[B][sb >= thr].sum()),
                         "suma_todas": tt.net_ret.sum(), "suma_filtro": tt.net_ret[~drop].sum(),
                         "versiones_mejoran": f"{nv}/{len(vers)}", "ganancia_quitada_%": wq * 100,
                         "cumple": "sí" if ok else "no"})
    print("\n== Resultados (en la mitad de prueba)")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:+.3f}"))
    print("\n== Veredicto (tiene que cumplir en los dos sentidos)")
    for k, v in verdict.items():
        print(f"  {k}: {'PASA' if all(v) else 'no pasa'}")
    print("  Nota: muchas versiones comparten entradas; el AUC se mide por entrada única, la suma por operación real.")


if __name__ == "__main__":
    main()
