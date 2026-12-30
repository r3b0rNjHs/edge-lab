"""Modelos del cerebro (fase 2): estiman la probabilidad de que una oportunidad acabe en pérdida grande.

- `Logistic`: regresión logística con numpy (referencia; pocos parámetros, difícil de sobreajustar).
- `Boosted`: LightGBM (árboles), si está instalado; parámetros prudentes y fijos (no se ajustan a la vista de los
  resultados).
Los dos rellenan los huecos con la mediana del entrenamiento y se guardan en JSON para usarlos en vivo (fase 3).

Decisión (docs/cerebro.md §4.1): entrar solo si p_grande < g / (g + L), con g = lo que se gana de media cuando no es
una pérdida grande y L = lo que se pierde de media cuando sí lo es, ambos medidos en el ENTRENAMIENTO. El umbral sale
de la economía de la estrategia, no se busca el que mejor queda.
"""

from __future__ import annotations

import json
import math
import warnings

import numpy as np


def matrix(rows: list[dict], cols: list[str]) -> np.ndarray:
    return np.array([[np.nan if r.get(c) is None else float(r[c]) for c in cols] for r in rows], dtype=float)


def threshold(net: np.ndarray, big: np.ndarray) -> float:
    g = float(net[big == 0].mean()) if (big == 0).any() else 0.0
    loss = float(-net[big == 1].mean()) if (big == 1).any() else 0.0
    return g / (g + loss) if g > 0 and loss > 0 else 0.0


def auc(score: np.ndarray, y: np.ndarray) -> float:
    pos, neg = score[y == 1], score[y == 0]
    if not len(pos) or not len(neg):
        return float("nan")
    allv = np.r_[pos, neg]
    _, inv, counts = np.unique(allv, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(counts) - (counts - 1) / 2)[inv]  # empates: rango medio (una variable constante da 0,5)
    return float((ranks[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))



def nan_median(X: np.ndarray) -> np.ndarray:
    """Mediana por columna sin NaN. Una columna sin ningún dato queda en 0 (lo buscado), sin el aviso de numpy."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nan_to_num(np.nanmedian(X, axis=0))

class Logistic:
    kind = "logistica"

    def __init__(self, cols: list[str], l2: float = 1.0, iters: int = 400):
        self.cols, self.l2, self.iters = cols, l2, iters

    def _prep(self, X: np.ndarray) -> np.ndarray:
        X = np.where(np.isnan(X), self.med, X)
        return np.clip((X - self.mu) / self.sd, -6, 6)

    def fit(self, X: np.ndarray, y: np.ndarray) -> "Logistic":
        self.med = nan_median(X)
        Xf = np.where(np.isnan(X), self.med, X)
        self.mu, self.sd = Xf.mean(axis=0), Xf.std(axis=0)
        self.sd[self.sd == 0] = 1.0
        Z = self._prep(X)
        w, b = np.zeros(Z.shape[1]), math.log((y.mean() + 1e-6) / (1 - y.mean() + 1e-6))
        n, lr = len(y), 0.5
        for _ in range(self.iters):
            p = 1 / (1 + np.exp(-(Z @ w + b)))
            w -= lr * (Z.T @ (p - y) / n + self.l2 * w / n)
            b -= lr * float((p - y).mean())
        self.w, self.b = w, b
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return 1 / (1 + np.exp(-(self._prep(X) @ self.w + self.b)))

    def to_json(self) -> dict:
        return {"kind": self.kind, "cols": self.cols, "med": self.med.tolist(), "mu": self.mu.tolist(),
                "sd": self.sd.tolist(), "w": self.w.tolist(), "b": self.b}

    @classmethod
    def from_json(cls, d: dict) -> "Logistic":
        m = cls(d["cols"])
        m.med, m.mu, m.sd, m.w = (np.array(d[k], dtype=float) for k in ("med", "mu", "sd", "w"))
        m.b = float(d["b"])
        return m

    def importance(self) -> list[tuple[str, float]]:
        return sorted(zip(self.cols, self.w.tolist()), key=lambda x: -abs(x[1]))


BOOST_PARAMS = {"objective": "binary", "learning_rate": 0.05, "num_leaves": 15, "min_data_in_leaf": 200,
                "feature_fraction": 0.8, "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 10.0,
                "verbose": -1, "seed": 7, "num_threads": 1}
BOOST_ROUNDS = 200


def lightgbm_available() -> bool:
    try:
        import lightgbm  # noqa: F401
        return True
    except (ImportError, OSError):  # OSError: falta libgomp1 en el sistema
        return False


class Boosted:
    kind = "lightgbm"

    def __init__(self, cols: list[str]):
        self.cols = cols

    def fit(self, X: np.ndarray, y: np.ndarray) -> "Boosted":
        import lightgbm as lgb

        self.med = nan_median(X)
        self.booster = lgb.train(BOOST_PARAMS, lgb.Dataset(X, label=y), BOOST_ROUNDS)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.booster.predict(X)

    def to_json(self) -> dict:
        return {"kind": self.kind, "cols": self.cols, "model": self.booster.model_to_string()}

    @classmethod
    def from_json(cls, d: dict) -> "Boosted":
        import lightgbm as lgb

        m = cls(d["cols"])
        m.booster = lgb.Booster(model_str=d["model"])
        return m

    def importance(self) -> list[tuple[str, float]]:
        g = self.booster.feature_importance("gain")
        tot = g.sum() or 1.0
        return sorted(zip(self.cols, (g / tot).tolist()), key=lambda x: -x[1])


def load(path) -> Logistic | Boosted:
    d = json.loads(open(path).read())
    return (Boosted if d["kind"] == "lightgbm" else Logistic).from_json(d)
