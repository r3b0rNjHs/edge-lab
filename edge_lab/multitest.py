"""Pruebas múltiples: ¿lo que gana una estrategia es ventaja o suerte, contando todo lo que hemos probado? (docs/mejoras_2026-12.md §3).

Con muchas pruebas, alguna sale bien por pura suerte: una t de 2 vale mucho tras 3 pruebas y poco tras 80. Aquí se calcula el
**Sharpe deflactado** (Bailey y López de Prado, 2014, https://papers.ssrn.com/abstract=2460551) con los resultados DIARIOS de cada
estrategia en papel:

- SR = media / desviación de los rendimientos diarios (sin anualizar), T = número de días.
- SR0 = el mejor Sharpe que se esperaría por suerte entre N pruebas sin ventaja:
  SR0 = √V · ((1 − γ) · Φ⁻¹(1 − 1/N) + γ · Φ⁻¹(1 − 1/(N·e))), con γ = 0,5772 (Euler-Mascheroni) y V = 1/T (la varianza del Sharpe
  estimado cuando no hay ventaja; no guardamos el Sharpe de cada prueba, así que se usa esta aproximación).
- DSR = Φ( (SR − SR0) · √(T − 1) / √(1 − asimetría · SR + (curtosis − 1) / 4 · SR²) ): la probabilidad de que el Sharpe de verdad
  sea mayor que el de la suerte. Con N = 1 es el Sharpe probabilístico (PSR).

N = ideas ya probadas de su familia en `research/ideas.json` (todo lo que no está «pendiente») + estrategias de esa familia en
papel. Es una cuenta prudente: las variantes del simulador que no se apuntaron como idea no cuentan, así que N se queda corto.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from statistics import NormalDist

EULER = 0.5772156649015329
IDEAS = Path(__file__).resolve().parents[1] / "research" / "ideas.json"

# familia → (prefijos de estrategia, familias de ideas.json que cuentan como pruebas de lo mismo)
FAMILIES = {
    "microtransacciones": (("market_maker", "lp_", "grid"),
                           ("microtransacciones", "liquidez", "Hyperliquid", "fondos de Hyperliquid", "microestructura")),
    "índices y acciones": (("ibs", "vix_", "rev_", "rsi2"),
                           ("índices y acciones", "acciones", "ibs", "índices", "reversion", "volatilidad", "diarias", "Corea",
                            "resultados de empresas", "corto plazo")),
    "nocturnas": (("overnight", "asia_overnight", "world_overnight", "night_hour"),
                  ("deriva nocturna", "calendario", "estacionalidad", "flujos obligados")),
    "tendencia": (("trend", "breakout"), ("tendencia", "momentum", "régimen")),
    "sucesos": (("suceso", "funding_extreme", "listing", "token_unlock", "news", "upbit"),
                ("sucesos", "noticias", "liquidaciones", "funding", "posicionamiento", "sentimiento")),
}


def family_of(strategy: str) -> str | None:
    for fam, (prefixes, _) in FAMILIES.items():
        if strategy.startswith(prefixes):
            return fam
    return None


def trials(strategies: list[str], ideas_path: Path = IDEAS) -> dict[str, int]:
    """Número de pruebas de cada familia. Sin familia conocida: todas las ideas probadas (lo más prudente)."""
    try:
        ideas = json.loads(Path(ideas_path).read_text())["ideas"]
    except Exception:  # noqa: BLE001
        ideas = []
    tested = [i for i in ideas if i.get("estado") != "pendiente"]
    out = {}
    for fam, (_, idea_fams) in FAMILIES.items():
        out[fam] = sum(i.get("familia") in idea_fams for i in tested) + sum(family_of(s) == fam for s in strategies)
    out[None] = len(tested) + len(strategies)
    return out


def expected_max_sr(n: int, var: float) -> float:
    if n <= 1 or var <= 0:
        return 0.0
    z = NormalDist().inv_cdf
    return math.sqrt(var) * ((1 - EULER) * z(1 - 1 / n) + EULER * z(1 - 1 / (n * math.e)))


def deflated_sharpe(rets: list[float], n_trials: int) -> dict | None:
    """{days, sr, t, sr0, dsr, psr} con los rendimientos diarios; None con menos de 10 días o sin variación."""
    T = len(rets)
    if T < 10:
        return None
    m = sum(rets) / T
    sd = math.sqrt(sum((x - m) ** 2 for x in rets) / (T - 1))
    if sd <= 0:
        return None
    sr = m / sd
    pm = sum((x - m) ** 2 for x in rets) / T
    skew = (sum((x - m) ** 3 for x in rets) / T) / pm ** 1.5 if pm > 0 else 0.0
    kurt = (sum((x - m) ** 4 for x in rets) / T) / pm ** 2 if pm > 0 else 3.0
    den = math.sqrt(max(1 - skew * sr + (kurt - 1) / 4 * sr ** 2, 1e-9))
    phi = NormalDist().cdf
    sr0 = expected_max_sr(n_trials, 1 / T)
    return {"days": T, "sr": sr, "t": sr * math.sqrt(T), "sr0": sr0, "n_trials": n_trials,
            "dsr": phi((sr - sr0) * math.sqrt(T - 1) / den), "psr": phi(sr * math.sqrt(T - 1) / den)}


def daily_returns(conn, strategy: str) -> list[float]:
    """Rendimiento de cada día UTC con el último capital apuntado de cada día (tabla equity)."""
    rows = conn.execute("SELECT CAST(ts / 86400 AS INTEGER) AS d, equity FROM equity WHERE strategy=? ORDER BY ts",
                        (strategy,)).fetchall()
    last: dict[int, float] = {}
    for d, e in rows:
        if e is not None and e > 0:
            last[int(d)] = float(e)
    ds = sorted(last)
    return [last[b] / last[a] - 1 for a, b in zip(ds, ds[1:])]
