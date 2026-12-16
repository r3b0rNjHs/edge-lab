"""Microtransacciones adaptativa (15-12-2026): piezas A y B de docs/capa_adaptativa.md.

Entra igual que la v2, la v3 y la v4 (mismo escáner, mismas cotizaciones). Lo que aprende es, en cada moneda:

A. Selector: con qué reglas de salida operar (las de la v2, la v3 o la v4) o NO operar. Aprende del resultado neto de
   esas tres versiones en papel en esa moneda, con olvido (vida media de HALF_LIFE operaciones). Elige la de mejor
   cota inferior (media menos su incertidumbre, Z de confianza) y solo opera si esa cota es positiva y hay al menos
   MIN_TRADES operaciones de esa versión en esa moneda.
B. Freno por moneda: CUSUM (variante de Page-Hinkley) sobre sus propias operaciones en esa moneda, en una ventana
   corta y otra larga. Si saltan las dos, la moneda se pausa. Vuelve cuando, con operaciones posteriores a la pausa,
   alguna versión en papel tiene otra vez cota inferior positiva.

Todos los parámetros se fijaron antes de arrancar (no se ajustan viendo resultados).
"""

from __future__ import annotations

import math

from .market_maker_v2 import MarketMakerV2, MarketMakerV3, MarketMakerV4, MarketMakerV5, MarketMakerV6, MarketMakerV7, MarketMakerV8, MarketMakerV9, MMv2Config

VERSIONS: dict[str, tuple[str, MMv2Config]] = {
    "v2": ("market_maker_v2", MarketMakerV2.DEFAULT_CFG),
    "v3": ("market_maker_v3", MarketMakerV3.DEFAULT_CFG),
    "v4": ("market_maker_v4", MarketMakerV4.DEFAULT_CFG),
    "v5": ("market_maker_v5", MarketMakerV5.DEFAULT_CFG),
    "v6": ("market_maker_v6", MarketMakerV6.DEFAULT_CFG),
    "v7": ("market_maker_v7", MarketMakerV7.DEFAULT_CFG),
    "v8": ("market_maker_v8", MarketMakerV8.DEFAULT_CFG),
    "v9": ("market_maker_v9", MarketMakerV9.DEFAULT_CFG),
}
HALF_LIFE = 50  # operaciones: el peso de una operación se reduce a la mitad cada 50 operaciones más nuevas
MIN_TRADES = 30  # mínimo de operaciones de una versión en una moneda para fiarse de ella
Z = 0.8416  # cota inferior al 80 % de confianza (una cola)
REFRESH_SECS = 60.0
# Freno (pieza B): suma de pérdidas por encima de DELTA por operación, en dos ventanas
DELTA = 0.0005
SHORT_N, SHORT_H = 20, 0.03
LONG_N, LONG_H = 100, 0.05
RESUME_MIN = 20  # operaciones en papel posteriores a la pausa para poder volver


def discounted_stats(xs: list[float], half_life: float = HALF_LIFE) -> dict:
    """Media, desviación, n efectivo y cota inferior de una serie (la más antigua primero) con olvido."""
    n = len(xs)
    if n == 0:
        return {"n": 0, "mean": None, "sd": None, "n_eff": 0.0, "lcb": None}
    w = [0.5 ** ((n - 1 - i) / half_life) for i in range(n)]
    sw = sum(w)
    mean = sum(wi * x for wi, x in zip(w, xs)) / sw
    var = sum(wi * (x - mean) ** 2 for wi, x in zip(w, xs)) / sw
    n_eff = sw * sw / sum(wi * wi for wi in w)
    sd = math.sqrt(var)
    return {"n": n, "mean": mean, "sd": sd, "n_eff": n_eff, "lcb": mean - Z * sd / math.sqrt(n_eff)}


def cusum_loss(xs: list[float], delta: float = DELTA) -> float:
    """Pérdida acumulada por encima de delta por operación (vuelve a 0 con las ganancias). Más alto = peor."""
    g = 0.0
    for x in xs:
        g = max(0.0, g - x - delta)
    return g


class MarketMakerAdaptive(MarketMakerV2):
    name = "market_maker_adapt"
    TITLE = "🧠 Microtransacciones adaptativa"
    SUBTITLE = "En cada moneda usa la versión (v2, v3, v4) que mejor va últimamente, o no opera; se pausa sola si deja de funcionar"
    DEFAULT_CFG = MarketMakerV4.DEFAULT_CFG  # solo para lo común (escáner, tamaño, freno general)

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        st = self.ledger.kv_get(f"{self.name}.adapt", {}) or {}
        self.paused: dict[str, float] = st.get("paused", {})  # moneda -> desde cuándo
        self.resume_ts: dict[str, float] = st.get("resume_ts", {})  # moneda -> sus operaciones cuentan desde aquí
        self.choice: dict[str, str | None] = st.get("choice", {})
        self.detail: dict[str, dict] = {}
        self._checked: dict[str, float] = {}

    def _save(self) -> None:
        self.ledger.kv_set(f"{self.name}.adapt",
                           {"paused": self.paused, "resume_ts": self.resume_ts, "choice": self.choice})
        super()._save()

    # --- A: selector ---------------------------------------------------------------
    def _versions(self, inst: str, since: float = 0.0) -> dict[str, dict]:
        return {v: discounted_stats([r for _, r in self.ledger.closed_returns(strat, inst, since)])
                for v, (strat, _) in VERSIONS.items()}

    @staticmethod
    def _best(stats: dict[str, dict], min_trades: int) -> str | None:
        ok = {v: s for v, s in stats.items() if s["n"] >= min_trades and s["lcb"] is not None and s["lcb"] > 0}
        return max(ok, key=lambda v: ok[v]["lcb"]) if ok else None

    def decide(self, inst: str, now: float) -> str | None:
        if now - self._checked.get(inst, 0.0) < REFRESH_SECS and inst in self.choice:
            return self.choice[inst]
        self._checked[inst] = now
        stats = self._versions(inst)
        brake = self._brake(inst, now)
        if inst in self.paused:
            since = self._versions(inst, self.paused[inst])
            if self._best(since, RESUME_MIN):
                del self.paused[inst]
                self.resume_ts[inst] = now
                self._event(f"{inst}: vuelve a operar (las versiones en papel van bien otra vez)", now, notify=True)
        new = None if inst in self.paused else self._best(stats, MIN_TRADES)
        if new != self.choice.get(inst):
            self._event(f"{inst}: {'opera con las reglas de la ' + new if new else 'no opera'}", now)
            self._dirty = True
        self.choice[inst] = new
        self.detail[inst] = {"choice": new, "paused": inst in self.paused, "brake": brake,
                             "versions": {v: {k: s[k] for k in ("n", "mean", "lcb")} for v, s in stats.items()}}
        return new

    # --- B: freno por moneda -------------------------------------------------------
    def _brake(self, inst: str, now: float) -> dict:
        own = [r for _, r in self.ledger.closed_returns(self.name, inst, self.resume_ts.get(inst, 0.0))]
        short, long_ = cusum_loss(own[-SHORT_N:]), cusum_loss(own[-LONG_N:])
        if inst not in self.paused and short > SHORT_H and long_ > LONG_H:
            self.paused[inst] = now
            self._event(f"{inst}: en pausa, ha dejado de funcionar (pérdida acumulada {long_:.1%} en sus últimas "
                        f"{min(len(own), LONG_N)} operaciones)", now, notify=True, level="warning")
            self._dirty = True
        return {"short": short, "long": long_, "own_n": len(own)}

    # --- integración con la v2 -----------------------------------------------------
    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        if self.decide(inst, now) is None:
            orders.clear()
            return
        super()._quote_flat(inst, q, orders, now)

    def _fill(self, inst: str, o, ts: float, qty: float | None = None) -> None:
        super()._fill(inst, o, ts, qty)
        inv = self.inv.get(inst)
        if inv is not None and "ver" not in inv:
            inv["ver"] = self.choice.get(inst) or "v4"

    def _exit_cfg(self, inst: str) -> MMv2Config:
        v = (self.inv.get(inst) or {}).get("ver")
        return VERSIONS[v][1] if v in VERSIONS else self.cfg

    def _close_trip(self, inst: str, px: float, ts: float, fee: float, how: str) -> None:
        v = (self.inv.get(inst) or {}).get("ver")
        super()._close_trip(inst, px, ts, fee, f"{how} {v}" if v else how)

    def summary(self, now: float) -> dict:
        out = super().summary(now)
        out["adaptive"] = {i: d for i, d in self.detail.items() if now - self._checked.get(i, 0) < 3600}
        out["paused"] = self.paused
        out["params"] = {"half_life": HALF_LIFE, "min_trades": MIN_TRADES, "confidence": 0.80,
                         "short": [SHORT_N, SHORT_H], "long": [LONG_N, LONG_H]}
        return out
