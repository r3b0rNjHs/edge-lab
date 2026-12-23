"""Medición de arbitraje entre exchanges: ¿se puede comprar en uno y vender en otro más caro, ganando?

Cada segundo compara, para cada par (BTC-EUR, ETH-EUR, BTC-USDT, ETH-USDT) y cada combinación de exchanges
(OKX, Kraken, Bitvavo), el precio de compra en uno (ask) con el de venta en el otro (bid), restando la comisión
de taker de los dos:

    margen neto = bid_B × (1 − comisión_B) / (ask_A × (1 + comisión_A)) − 1

Una "oportunidad" empieza cuando el margen neto pasa a ser positivo. Para parecerse a lo que podría hacer un bot
de un particular (más lento que los profesionales), solo se "ejecuta" si la oportunidad sigue viva 2 segundos
después, con el tamaño disponible en el mejor precio y como mucho la mitad del capital (la otra mitad estaría
en el otro exchange). Una ejecución por oportunidad.

Limitaciones (a favor de la estrategia, hay que tenerlas en cuenta al leer los resultados):

- Se supone que ya hay dinero y monedas en los dos exchanges; mover fondos entre ellos cuesta y tarda.
- Se supone que las dos órdenes se ejecutan al precio visto, sin que nadie se adelante.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Callable

from ..ledger import Ledger
from ..market import MarketState
from .common import utc_day

log = logging.getLogger(__name__)

NAME = "arbitrage"
MIN_DAYS = 30
MIN_OPPS_PER_DAY = 1.0
MIN_EDGE = 0.0005  # 0,05 %
GUARD_KEY = f"{NAME}.lag_guard_since"  # antes «guard_since» (15-12); cambiar la clave reinicia la medición una vez


@dataclass(frozen=True)
class ArbConfig:
    persist_secs: float = 2.0
    max_quote_age: float = 3.0
    notional_fraction: float = 0.5
    # el mercado tiene que estar operando de verdad en los dos exchanges: una operación real en los últimos 2 min.
    # El 15-12-2026 Kraken estuvo 22 min sin operaciones (parado) mientras su precio seguía publicado: 20 de las 22
    # «oportunidades» del primer día eran precios congelados, imposibles de operar.
    max_trade_age: float = 120.0
    # 23-12-2026: los precios se fechan al llegar, no con la hora de la bolsa. En los saltos el laboratorio va segundos por
    # detrás (p99 de 1,5 s en calma) y un precio viejo parecía fresco: el 20-12 el EUR de OKX se movió en el mismo segundo
    # que el USDT, pero aquí salían «oportunidades» de ≥ 2 s. Solo cuenta si los dos exchanges llegan con < 0,5 s de retraso.
    max_feed_lag: float = 0.5


def venue_inst(venue: str, pair: str) -> str:
    return pair if venue == "OKX" else f"{venue}:{pair}"


class ArbitrageMonitor:
    def __init__(self, ledger: Ledger, market: MarketState, routes: dict[str, tuple[str, ...]],
                 fees: dict[str, float], capital: float, cfg: ArbConfig = ArbConfig(),
                 notify: Callable[[str], None] | None = None):
        """routes: par -> exchanges donde se compara (p. ej. "BTC-EUR": ("OKX", "KRAKEN", "BITVAVO"))."""
        self.ledger = ledger
        self.market = market
        self.routes = routes
        self.fees = fees
        self.cfg = cfg
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(NAME, capital)
        self.stats: dict = ledger.kv_get(f"{NAME}.stats", {}) or {}
        self.open: dict[str, dict] = {}  # ruta -> oportunidad en curso
        # La medición cuenta desde que existe el control de mercado parado (max_trade_age): lo anterior incluía
        # precios congelados de Kraken. Las operaciones antiguas se quedan en el registro, pero no cuentan.
        # 23-12-2026: segundo reinicio, con el control de retraso (max_feed_lag): lo anterior contaba precios viejos.
        self.since = ledger.kv_get(GUARD_KEY, None)
        if self.since is None:
            self.since = time.time()
            self.stats = {}
            self.account.cash, self.account.positions = self.account.start_capital, {}
            ledger.kv_set(GUARD_KEY, self.since)
            ledger.kv_set(f"{NAME}.stats", self.stats)
            ledger.save_account(self.account)
            ledger.event("info", NAME, "medición reiniciada: ahora solo cuenta si los dos exchanges están operando "
                                       "(las oportunidades anteriores incluían precios congelados de Kraken)",
                         self.since)

    @property
    def instruments(self) -> tuple[str, ...]:
        """Instrumentos que hay que recibir (solo los de OKX; los demás llegan por venues.py)."""
        return tuple(p for p, vs in self.routes.items() if "OKX" in vs)

    def _route_stats(self, key: str) -> dict:
        return self.stats.setdefault(key, {"secs": 0, "pos_secs": 0, "opps": 0, "opps_2s": 0, "best": None,
                                           "gap_sum": 0.0, "profit": 0.0, "executed": 0})

    def tick(self, now: float) -> None:
        for pair, venues in self.routes.items():
            quotes = {v: self.market.quote(venue_inst(v, pair), max_age=self.cfg.max_quote_age, now=now)
                      if self._live(v, pair, now) else None for v in venues}
            for a in venues:
                for b in venues:
                    if a == b or quotes[a] is None or quotes[b] is None:
                        continue
                    self._check(pair, a, b, quotes[a], quotes[b], now)
        if int(now) % 60 == 0:
            self._save()

    def _live(self, venue: str, pair: str, now: float) -> bool:
        """El exchange está en marcha (no anuncia mantenimiento) y ese par ha tenido operaciones hace poco."""
        status = self.market.venue_status.get(venue)
        if status not in (None, "online"):
            return False
        last = self.market.last_trade_ts.get(venue_inst(venue, pair), 0.0)
        return now - last <= self.cfg.max_trade_age

    def _fresh(self, venue: str) -> bool:
        lag = self.market.recent_lag(venue)
        return lag is not None and lag <= self.cfg.max_feed_lag

    def _check(self, pair: str, a: str, b: str, qa, qb, now: float) -> None:
        key = f"{pair} {a}→{b}"
        st = self._route_stats(key)
        if not (self._fresh(a) and self._fresh(b)):
            st["lagged"] = st.get("lagged", 0) + 1  # segundos sin poder fiarse de los precios: no cuentan
            self.open.pop(key, None)
            return
        st["secs"] += 1
        gross = qb.bid / qa.ask - 1
        net = qb.bid * (1 - self.fees[b]) / (qa.ask * (1 + self.fees[a])) - 1
        st["gap_sum"] += gross
        st["best"] = net if st["best"] is None else max(st["best"], net)
        opp = self.open.get(key)
        if net <= 0:
            self.open.pop(key, None)
            return
        st["pos_secs"] += 1
        if opp is None:
            st["opps"] += 1
            self.open[key] = {"start": now, "edge0": net, "done": False}
            return
        if not opp["done"] and now - opp["start"] >= self.cfg.persist_secs:
            opp["done"] = True
            st["opps_2s"] += 1
            size_cap = min(qa.ask_sz * qa.ask if qa.ask_sz else 0.0, qb.bid_sz * qb.bid if qb.bid_sz else 0.0)
            notional = min(self.account.start_capital * self.cfg.notional_fraction, size_cap or 0.0)
            if notional <= 0:
                return
            profit = notional * net
            self.account.charge(-profit)
            st["profit"] += profit
            st["executed"] += 1
            self.ledger.record_round_trip(
                strategy=NAME, inst=key, day=utc_day(now), status="closed", entry_ts=opp["start"], entry_px=qa.ask,
                exit_ts=now, exit_px=qb.bid, qty=notional / qa.ask, gross_ret=gross, net_ret=net,
                fees=notional * (self.fees[a] + self.fees[b]), ideal_ret=opp["edge0"], note=f"{notional:.2f}",
            )
            self._event(f"oportunidad {key}: {net:+.3%} neto durante ≥{self.cfg.persist_secs:.0f} s "
                        f"({notional:.2f} → +{profit:.4f})", now)
            self._save()

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.stats", self.stats)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)

    def prices(self) -> dict[str, float]:
        return {}

    def summary(self, now: float) -> dict:
        days = (now - float(self.since)) / 86400
        trips = [t for t in self.ledger.round_trips(NAME) if (t["exit_ts"] or 0) >= self.since]
        routes = []
        for key, st in sorted(self.stats.items()):
            routes.append({
                "route": key, "hours": round(st["secs"] / 3600, 1),
                "pos_share": st["pos_secs"] / st["secs"] if st["secs"] else None,
                "opps": st["opps"], "opps_2s": st["opps_2s"], "best": st["best"],
                "avg_gap": st["gap_sum"] / st["secs"] if st["secs"] else None, "profit": st["profit"],
            })
        good = [t for t in trips if (t["net_ret"] or 0) >= MIN_EDGE]
        per_day = len(good) / days if days >= 1 else None
        total_profit = sum(st["profit"] for st in self.stats.values())
        return {
            "title": "🔀 Arbitraje entre exchanges (medición)",
            "subtitle": "OKX, Kraken y Bitvavo · compra donde está más barato y vende donde está más caro, "
                        "si la diferencia supera las dos comisiones",
            "routes": routes,
            "fees": self.fees,
            "round_trips": trips[:20],
            "since": self.since,
            "criteria": [
                {"label": f"≥ {MIN_DAYS} días midiendo", "ok": days >= MIN_DAYS, "value": round(days, 1)},
                {"label": f"≥ {MIN_OPPS_PER_DAY:.0f} oportunidad al día que dure ≥ 2 s con margen ≥ {MIN_EDGE:.2%}",
                 "ok": per_day is not None and per_day >= MIN_OPPS_PER_DAY,
                 "value": round(per_day, 2) if per_day is not None else None, "fmt": "num"},
                {"label": "Beneficio simulado positivo", "ok": total_profit > 0,
                 "value": total_profit / self.account.start_capital},
            ],
        }
