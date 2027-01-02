"""Microtransacciones v2: market making solo donde el spread deja margen, y en primera posición de la cola.

Diagnóstico de la v1 (14-12-2026, research/mm_diagnose.py, 708 operaciones, −20 %):

- Un segundo después de cada ejecución el precio ya se había movido en contra todo el spread: al llegar los
  últimos a la cola solo nos ejecutaban cuando el nivel se agotaba, justo antes de moverse el precio.
- Las comisiones (0,04 % ida y vuelta) eran tan grandes como el spread (0,05-0,08 %).
- Muchas operaciones cerraban al mismo precio de entrada (bruto 0) porque la orden de cierre perseguía al precio:
  la comisión las convertía en pérdida.

Cambios de la v2 (fijados antes de probarla):

1. **Escáner**: cada minuto revisa todos los perpetuos en USDT de OKX. Una moneda vale si, dejando un salto de
   precio (tick) a cada lado, el spread sigue siendo ≥ 0,12 % (el triple de las comisiones) y mueve ≥ 5 M$ al día.
   Se cotiza en las 3 de más volumen que cumplan (regla fija, no elegidas a mano).
2. **Primeros de la cola**: se cotiza un tick por dentro del spread (mejor precio que nadie), así que somos los
   primeros a ese precio.
3. **Cierre fijo con beneficio**: la orden de cierre se queda en el otro lado del spread de entrada y nunca se
   mueve a un precio que no cubra las dos comisiones. No hay cierres "a cero".
4. **Salidas de emergencia**: a mercado si no se cierra en 10 min o si el precio va un 1 % en contra.
5. **Pausa de 5 min** en una moneda tras una operación con pérdida. Freno general si la cuenta cae un 20 %.
"""

from __future__ import annotations

import json
import logging
import math
from array import array
import time
from dataclasses import replace, dataclass
from pathlib import Path
from typing import Callable

import numpy as np

from ..brain.features import CRASH_HIST, crash_features
from ..ledger import Ledger
from ..market import MarketState, Trade
from ..metrics import trade_stats
from .common import FundingSettler, utc_day
from .market_maker import MMOrder

log = logging.getLogger(__name__)

NAME = "market_maker_v2"
MIN_DAYS = 30
MIN_TRIPS = 200


@dataclass(frozen=True)
class MMv2Config:
    min_inner_bp: float = 12.0
    min_volume_usd: float = 5e6
    max_instruments: int = 3
    # candidatas: solo se graban (no se operan) para que el cerebro vea los momentos en que el spread se abre
    candidates: int = 10
    candidate_min_bp: float = 6.0
    max_hold_secs: float = 600.0
    stop_bp: float = 100.0
    cooldown_secs: float = 300.0
    lot_fraction: float = 0.9
    max_quote_age: float = 5.0
    kill_drawdown: float = 0.20
    breakeven_after_secs: float | None = None  # pasado este tiempo, el cierre baja al precio de empate (v4)
    stop_on_mid: bool = False  # el stop mira el precio medio en vez del precio al que se cerraría (v5)
    partial_fills: bool = True  # una operación del mercado solo nos ejecuta lo que mide (16-12-2026)
    size_by_active: bool = False  # todo el capital repartido entre las monedas activas, con lo ganado (v10)
    lot_cap_frac: float = 0.0  # > 0: tope del lote por moneda = esa fracción de la base (v15: 1/3, idea mm-tope-tamano)
    # freno de volatilidad (v12, RESULTS §55): no abre si en los últimos vol_brake_secs alguna vela de 1 min de OKX
    # tuvo un rango (máximo/mínimo − 1) ≥ vol_brake_range. 0 = sin freno
    vol_brake_range: float = 0.0
    vol_brake_secs: float = 1800.0
    # spread exigido según la volatilidad (v13, RESULTS §98-§99): solo abre si el spread que queda dejando un tick a cada
    # lado es ≥ min_inner_bp + vol_widen_k · σ, con σ la desviación típica de los cambios de 1 s del precio medio (en pb)
    # en los últimos vol_secs segundos. 0 = sin esta regla
    vol_widen_k: float = 0.0
    vol_secs: int = 60


def inner_spread_bp(bid: float, ask: float, tick: float) -> float:
    """Spread que queda si nos ponemos un tick por dentro a cada lado."""
    mid = (bid + ask) / 2
    return (ask - bid - 2 * tick) / mid * 1e4 if mid > 0 else 0.0


class SpreadScanner:
    """Revisa todos los perpetuos y apunta cuántos cumplen la regla y durante cuánto tiempo."""

    KEY = f"{NAME}.scanner"

    def __init__(self, ledger: Ledger, cfg: MMv2Config = MMv2Config()):
        self.ledger = ledger
        self.cfg = cfg
        self.specs: dict[str, dict] = {}
        self.specs_ts = 0.0
        self.selected: list[str] = []
        self.candidates: list[str] = []  # las que más se acercan a la regla: se graban, no se operan
        self.stats: dict = ledger.kv_get(self.KEY, {}) or {}
        self.stats.setdefault("scans", 0)
        self.stats.setdefault("scans_with_any", 0)
        self.stats.setdefault("qualifying_total", 0)
        self.stats.setdefault("minutes_by_inst", {})
        self.stats.setdefault("hourly", {})  # hora UTC -> escaneos con alguna moneda válida
        self.last: list[dict] = []
        self.last_tickers: list[dict] = []

    SCAN_ROW_MIN_BP = 6.0

    def scan_rows(self, now: float) -> list[tuple]:
        """Lo que vio el escáner en su última pasada, para la grabadora (`scanner_1m`, RESULTS §98): cada perpetuo con
        spread interior ≥ 6 pb, cumpla o no el volumen. Es lo único que no se puede descargar después. El segundo del
        minuto en que pasa el escáner (la fase) queda en `ts`."""
        sel = set(self.selected)
        out = []
        for t in self.last_tickers:
            spec = self.specs.get(t["inst"])
            if spec is None or t["bid"] <= 0 or t["ask"] <= t["bid"]:
                continue
            inner = inner_spread_bp(t["bid"], t["ask"], spec["tick"])
            if inner >= self.SCAN_ROW_MIN_BP:
                out.append((int(now), t["inst"], t["bid"], t["ask"], round(t["vol_usd"]), round(inner, 2),
                            int(t["inst"] in sel)))
        return out

    def evaluate(self, tickers: list[dict], now: float) -> list[str]:
        ok = []
        for t in tickers:
            spec = self.specs.get(t["inst"])
            if spec is None or t["bid"] <= 0 or t["ask"] <= t["bid"]:
                continue
            inner = inner_spread_bp(t["bid"], t["ask"], spec["tick"])
            if inner >= self.cfg.min_inner_bp and t["vol_usd"] >= self.cfg.min_volume_usd:
                ok.append({"inst": t["inst"], "inner_bp": round(inner, 1), "vol_musd": round(t["vol_usd"] / 1e6, 1)})
        ok.sort(key=lambda r: -r["vol_musd"])
        near = []
        for t in tickers:
            spec = self.specs.get(t["inst"])
            if spec is None or t["bid"] <= 0 or t["ask"] <= t["bid"] or t["vol_usd"] < self.cfg.min_volume_usd:
                continue
            inner = inner_spread_bp(t["bid"], t["ask"], spec["tick"])
            if inner >= self.cfg.candidate_min_bp:
                near.append((inner, t["inst"]))
        near.sort(reverse=True)
        self.candidates = [i for _, i in near[: self.cfg.candidates]]
        st = self.stats
        st["scans"] += 1
        st["qualifying_total"] += len(ok)
        if ok:
            st["scans_with_any"] += 1
            hour = str(int(now // 3600 % 24))
            st["hourly"][hour] = st["hourly"].get(hour, 0) + 1
        for r in ok:
            st["minutes_by_inst"][r["inst"]] = st["minutes_by_inst"].get(r["inst"], 0) + 1
        self.last = ok
        self.selected = [r["inst"] for r in ok[: self.cfg.max_instruments]]
        self.ledger.kv_set(self.KEY, st)
        return self.selected

    async def scan(self, rest, now: float) -> list[str]:
        if now - self.specs_ts > 3600 or not self.specs:
            self.specs = await rest.swap_specs()
            self.specs_ts = now
        self.last_tickers = await rest.swap_tickers()  # la v11 los reusa (mismo minuto, sin otra llamada a OKX)
        return self.evaluate(self.last_tickers, now)

    def summary(self) -> dict:
        st = self.stats
        top = sorted(st["minutes_by_inst"].items(), key=lambda kv: -kv[1])[:8]
        return {
            "scans": st["scans"],
            "share_with_any": st["scans_with_any"] / st["scans"] if st["scans"] else None,
            "avg_qualifying": st["qualifying_total"] / st["scans"] if st["scans"] else None,
            "top": [{"inst": i, "minutes": m} for i, m in top],
            "now": self.last[:5],
            "selected": self.selected,
            "candidates": self.candidates,
        }


class MarketMakerV2:
    name = NAME
    TITLE = "🔁 Microtransacciones v2"
    SUBTITLE = "Solo donde el spread deja ≥ 0,12 % · un tick por delante de la cola · cierre fijo con beneficio"
    DEFAULT_CFG = MMv2Config()
    # Latencia de las órdenes (29-12-2026, decisión del usuario: «lo que den los datos reales»). Medido desde el VPS con
    # research/okx_latencia.py en OKX Europe: confirmar una orden o una cancelación tarda 171/166 ms de mediana y ~200-220 ms
    # en el p90 (ida y vuelta), así que la ida hasta el motor es ~85 ms de mediana y ~110 ms en el p90. Se usa el p90.
    # Una orden nueva solo vale desde ahora + ORDER_LATENCY, y una orden de entrada retirada o movida sigue pudiendo
    # llenarse hasta ahora + ORDER_LATENCY (la cancelación aún no ha llegado). El retraso del precio (~85-100 ms) ya está
    # en el papel, que recibe los datos reales con su retraso real.
    ORDER_LATENCY = 0.11

    def __init__(self, ledger: Ledger, state: MarketState, scanner: SpreadScanner, capital: float,
                 maker_fee: float, taker_fee: float, cfg: MMv2Config | None = None,
                 notify: Callable[[str], None] | None = None):
        cfg = cfg or self.DEFAULT_CFG
        self.ledger = ledger
        self.state = state
        self.scanner = scanner
        self.cfg = cfg
        self.maker_fee = maker_fee
        self.taker_fee = taker_fee
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(self.name, capital)
        self.account.allow_short = True
        self.funding = FundingSettler(ledger, state, self.account, self.name)
        self.orders: dict[str, dict[str, MMOrder]] = {}
        self._ghosts: dict[str, list[tuple[MMOrder, float]]] = {}  # órdenes de entrada retiradas cuya cancelación aún viaja
        self.inv: dict = ledger.kv_get(f"{self.name}.inv", {}) or {}
        self.counters: dict = ledger.kv_get(f"{self.name}.counters", {}) or {}
        self.cooldown: dict[str, float] = {}
        self.halted = bool(ledger.kv_get(f"{self.name}.halted", False))
        # pausa del vigilante (docs/autonomia.md §6): no abre operaciones nuevas, pero gestiona y cierra lo abierto
        self.paused = bool(ledger.kv_get(f"{self.name}.paused", False))
        self.hold = False  # el mando del dinero real (edge_lab/real_control.py): no abre nuevas, como la pausa, pero aparte de la del vigilante
        # última vez que el laboratorio estaba vivo y vigilando (para el reinicio: reconcile_gap)
        self.alive_ts: float | None = ledger.kv_get(f"{self.name}.alive", None)
        self.last_prices: dict[str, float] = {}
        # velas de 1 min para el freno de volatilidad: {moneda: {inicio: (máximo, mínimo)}} y cuándo se bajaron
        self.bars: dict[str, dict[int, tuple[float, float]]] = {}
        self.bars_ts: dict[str, float] = {}
        # precio medio de cada segundo para la σ de la v13: {moneda: (último segundo, [medios])}
        self.mids: dict[str, tuple[int, list[float]]] = {}
        self._dirty = False
        state.subscribe_trades(self.on_trade)

    # --- freno de volatilidad (v12) --------------------------------------------------
    def seed_bars(self, inst: str, candles: list[tuple[int, float, float]], now: float) -> None:
        """Guarda velas de 1 min (inicio en s, máximo, mínimo) bajadas por REST."""
        keep = now - self.cfg.vol_brake_secs - 180
        b = {k: v for k, v in self.bars.get(inst, {}).items() if k >= keep}
        b.update({int(k): (h, lo) for k, h, lo in candles if k >= keep})
        self.bars[inst], self.bars_ts[inst] = b, now

    def braked(self, inst: str, now: float) -> str | None:
        """Motivo para no abrir por el freno de volatilidad (None = puede abrir)."""
        r = self.cfg.vol_brake_range
        if r <= 0:
            return None
        if now - self.bars_ts.get(inst, 0.0) > 180:
            return "sin-datos"  # sin velas recientes no se sabe: no abre
        m = int(now // 60) * 60
        for k, (h, lo) in self.bars.get(inst, {}).items():
            if m - self.cfg.vol_brake_secs <= k < m and lo > 0 and h / lo - 1 >= r:
                return "agitada"
        return None

    # --- spread según la volatilidad (v13) ---------------------------------------------
    def note_mid(self, inst: str, mid: float, now: float) -> None:
        """Apunta el precio medio de este segundo; los segundos sin dato repiten el último (como la grabadora)."""
        if self.cfg.vol_widen_k <= 0 or mid <= 0:
            return
        sec = int(now)
        last, xs = self.mids.get(inst, (sec - 1, []))
        if sec <= last and xs:
            xs[-1] = mid
        else:
            gap = sec - last - 1
            if xs and 0 < gap:
                xs.extend([xs[-1]] * min(gap, self.cfg.vol_secs + 1))
            xs.append(mid)
        del xs[: max(0, len(xs) - self.cfg.vol_secs - 1)]
        self.mids[inst] = (sec, xs)

    def vol_bp(self, inst: str, now: float) -> float | None:
        """σ de los cambios de 1 s del precio medio en los últimos vol_secs (pb); None si no hay datos suficientes."""
        last, xs = self.mids.get(inst, (0, []))
        if now - last > 5 or len(xs) < self.cfg.vol_secs // 2 + 1:
            return None
        r = [math.log(b / a) * 1e4 for a, b in zip(xs, xs[1:]) if a > 0 and b > 0]
        if not r:
            return None
        m = sum(r) / len(r)
        return math.sqrt(max(0.0, sum(x * x for x in r) / len(r) - m * m))

    def too_narrow(self, inst: str, inner_bp: float, now: float) -> str | None:
        """Motivo para no abrir por spread corto frente a la volatilidad (None = puede abrir)."""
        k = self.cfg.vol_widen_k
        if k <= 0:
            return None
        sg = self.vol_bp(inst, now)
        if sg is None:
            return "sin-datos-vol"
        return "spread-vol" if inner_bp < self._min_bp(inst, now) + k * sg else None

    def _min_bp(self, inst: str, now: float) -> float:
        """Spread mínimo por dentro para cotizar en esta moneda (la v24 lo cambia según cómo le fue a cada moneda)."""
        return self.cfg.min_inner_bp

    # --- utilidades ------------------------------------------------------------
    def wanted(self) -> set[str]:
        """Instrumentos que necesitan datos en vivo: los elegidos y los que tienen posición u órdenes."""
        return set(self.scanner.selected) | set(self.account.positions) | {i for i, o in self.orders.items() if o}

    def _lot_usd(self, inst: str) -> float:
        """Tamaño de cada entrada en USDT. Por defecto, un tercio del capital inicial (pensado para 3 monedas a la
        vez). Con size_by_active (v10): el capital de ahora, con lo ganado o perdido, repartido entre las monedas
        activas, sin pasar nunca del capital en total."""
        base = self.account.start_capital * self.cfg.lot_fraction
        if not self.cfg.size_by_active:
            return base / self.cfg.max_instruments
        prices = self.prices()
        if all(i in prices for i in self.account.positions):
            base = max(self.account.equity(prices), 0.0) * self.cfg.lot_fraction
        active = set(self.scanner.selected) | set(self.account.positions) | {inst}
        used = sum(abs(q) * prices.get(i, 0.0) for i, q in self.account.positions.items() if i != inst)
        lot = max(0.0, min(base / max(len(active), 1), base - used))
        if self.cfg.lot_cap_frac > 0:  # v15: nunca más de 1/3 en una moneda aunque el escáner elija solo una
            lot = min(lot, base * self.cfg.lot_cap_frac)
        return lot

    def capital_use(self, now: float) -> dict | None:
        """Qué parte del capital estuvo de verdad operando (media en el tiempo) y la rentabilidad sobre esa parte."""
        created = self.ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (self.name,)).fetchone()
        t0 = float(created["created_ts"]) if created else now
        if now - t0 < 60:
            return None
        used = sum(t["qty"] * t["entry_px"] * (min(t["exit_ts"], now) - max(t["entry_ts"], t0))
                   for t in self.ledger.round_trips(self.name) if t.get("exit_ts"))
        used += sum(v["qty"] * v["entry_px"] * (now - max(v["entry_ts"], t0)) for v in self.inv.values())
        share = used / ((now - t0) * self.account.start_capital)
        prices = self.prices()
        if not all(i in prices for i in self.account.positions):
            return {"avg_share": share, "return_on_used": None}
        ret = self.account.equity(prices) / self.account.start_capital - 1
        return {"avg_share": share, "return_on_used": ret / share if share > 1e-6 else None}

    def _exit_cfg(self, inst: str) -> MMv2Config:
        """Reglas de salida de la operación abierta en inst (la adaptativa las elige por moneda)."""
        return self.cfg

    def _spec(self, inst: str) -> dict:
        return self.scanner.specs.get(inst, {"tick": 0.0, "ct": 1.0})

    def _save(self) -> None:
        self.ledger.kv_set(f"{self.name}.alive", time.time())
        self.ledger.kv_set(f"{self.name}.inv", self.inv)
        self.ledger.kv_set(f"{self.name}.counters", self.counters)
        self.ledger.save_account(self.account)
        self._dirty = False

    def _event(self, msg: str, ts: float, notify: bool = False, level: str = "info") -> None:
        log.info("[%s] %s", self.name, msg)
        self.ledger.event(level, self.name, msg, ts)
        if notify:
            self.notify(f"{self.TITLE}: {msg}")

    def _count(self, key: str, n: float = 1) -> None:
        self.counters[key] = self.counters.get(key, 0) + n

    def prices(self) -> dict[str, float]:
        out = {}
        for inst in self.account.positions:
            q = self.state.quote(inst)
            if q is not None:
                out[inst] = q.mid
            elif inst in self.last_prices:
                out[inst] = self.last_prices[inst]
        return out

    # --- bucle de 1 s ------------------------------------------------------------
    def tick(self, now: float) -> None:
        self.funding.check(now)
        if not self.halted:
            self._check_kill(now)
        elif not self.account.positions and not any(self.orders.values()):
            # parada por su freno y sin nada abierto (28-12): no puede abrir nada, así que no se recorren sus monedas
            if self._dirty:
                self._save()
            return
        before = {i: dict(o) for i, o in self.orders.items()} if self.ORDER_LATENCY > 0 else None
        for inst in sorted(self.wanted()):
            q = self.state.quote(inst, max_age=self.cfg.max_quote_age, now=now)
            orders = self.orders.setdefault(inst, {})
            if q is None or q.bid <= 0 or q.ask <= q.bid:
                if not self.account.positions.get(inst):
                    orders.clear()
                continue
            self.last_prices[inst] = q.mid
            self.note_mid(inst, q.mid, now)
            pos = self.account.positions.get(inst, 0.0)
            if pos == 0:
                self._quote_flat(inst, q, orders, now)
            else:
                self._manage_inventory(inst, q, pos, orders, now)
        if before is not None:
            self._apply_latency(before, now)
        if self._dirty or int(now) % 60 == 0:
            self._save()

    def _apply_latency(self, before: dict, now: float) -> None:
        """Órdenes nuevas: valen desde ahora + latencia. Entradas retiradas (sin posición en la moneda): fantasmas hasta
        ahora + latencia. Las de cierre no: su precio no se mueve y solo se retiran al cerrar la posición."""
        lat = self.ORDER_LATENCY
        for inst, sides in before.items():
            cur = self.orders.get(inst, {})
            if self.account.positions.get(inst, 0.0):
                continue
            for side, o in sides.items():
                if cur.get(side) is not o and inst not in self.inv:
                    self._ghosts.setdefault(inst, []).append((o, now + lat))
        for inst, sides in self.orders.items():
            old = before.get(inst, {})
            for side, o in sides.items():
                if old.get(side) is not o and o.placed_ts >= now - 1e-9:
                    o.placed_ts = now + lat
        for inst in list(self._ghosts):
            g = [x for x in self._ghosts[inst] if x[1] > now - 5.0]  # las operaciones llegan con ~0,1 s de retraso
            if g:
                self._ghosts[inst] = g
            else:
                del self._ghosts[inst]

    def _ghost_fill(self, t: Trade) -> None:
        """Una entrada ya retirada que el mercado llena antes de que llegue la cancelación (como en el simulador)."""
        gs = self._ghosts.get(t.inst)
        if not gs or self.account.positions.get(t.inst, 0.0):
            return
        for k, (o, until) in enumerate(gs):
            if t.ts > until or t.ts < o.placed_ts:
                continue
            hit = (t.px < o.px - 1e-12 or (abs(t.px - o.px) <= 1e-12 and t.side == "sell")) if o.side == "buy" else \
                  (t.px > o.px + 1e-12 or (abs(t.px - o.px) <= 1e-12 and t.side == "buy"))
            if not hit:
                continue
            qty = min(o.qty, t.sz * self._spec(t.inst).get("ct", 1.0)) if self.cfg.partial_fills else o.qty
            if qty <= 0:
                return
            del self._ghosts[t.inst]
            orders = self.orders.setdefault(t.inst, {})
            orders.pop(o.side, None)  # la orden nueva del mismo lado se retira: ya tenemos la entrada
            self._count("ghost_fills")
            self._fill(t.inst, o, t.ts, qty)
            return

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        tick = self._spec(inst)["tick"]
        ok = (not self.halted and not self.paused and not self.hold and inst in self.scanner.selected and tick > 0
              and now >= self.cooldown.get(inst, 0)
              and inner_spread_bp(q.bid, q.ask, tick) >= self._min_bp(inst, now))
        if not ok:
            orders.clear()
            return
        why = self.braked(inst, now) or self.too_narrow(inst, inner_spread_bp(q.bid, q.ask, tick), now)
        if why:
            orders.clear()
            self._count(f"brake_secs.{why}")
            return
        self._count(f"quoted_secs.{inst}")
        lot = self._lot_usd(inst) / q.mid
        if lot <= 0:
            orders.clear()
            return
        for side, px in (("buy", q.bid + tick), ("sell", q.ask - tick)):
            o = orders.get(side)
            # Se mantiene si sigue siendo el mejor precio: un tick por delante, o el mismo precio si otros se han
            # sumado después (seguimos primeros). Si nos superan o el mercado se aleja, se recoloca.
            keep = o is not None and (abs(o.px - px) < 1e-12 or abs(o.px - (q.bid if side == "buy" else q.ask)) < 1e-12)
            if keep:
                o.qty = lot
            else:
                orders[side] = MMOrder(side, px, lot, now, queue=0.0)

    def _manage_inventory(self, inst: str, q, pos: float, orders: dict, now: float) -> None:
        inv = self.inv.get(inst)
        orders.pop("buy" if pos > 0 else "sell", None)  # con inventario no se abre más
        if inv is None:  # no debería pasar: cerrar a mercado
            self._taker_close(inst, q, now, "sin-datos")
            return
        held = now - inv["entry_ts"]
        cfg = self._exit_cfg(inst)
        be = cfg.breakeven_after_secs
        if be is not None and held > be and not inv.get("even"):
            # objetivo al precio de empate (cubre las dos comisiones maker), nunca más exigente que el original
            f = 2.5 * self.maker_fee
            even = inv["entry_px"] * (1 + f) if pos > 0 else inv["entry_px"] * (1 - f)
            inv["target"] = min(inv["target"], even) if pos > 0 else max(inv["target"], even)
            inv["even"] = True
            orders.pop("sell" if pos > 0 else "buy", None)  # orden nueva: vuelve al final de la cola
            self._dirty = True
        if cfg.stop_on_mid:  # el mercado se ha movido en contra (no solo el spread que separa entrada y cierre)
            mid = (q.bid + q.ask) / 2
            lo_px = hi_px = mid
        else:
            lo_px, hi_px = q.bid, q.ask
        adverse = (lo_px < inv["entry_px"] * (1 - cfg.stop_bp / 1e4) if pos > 0
                   else hi_px > inv["entry_px"] * (1 + cfg.stop_bp / 1e4))
        if held > cfg.max_hold_secs or adverse or self.halted:
            self._taker_close(inst, q, now, "stop" if adverse else ("halt" if self.halted else "timeout"))
            return
        side = "sell" if pos > 0 else "buy"
        if side not in orders:
            orders[side] = MMOrder(side, inv["target"], abs(pos), now, queue=0.0)
        orders[side].qty = abs(pos)  # el precio de cierre no se mueve nunca

    # --- ejecuciones -------------------------------------------------------------
    def on_trade(self, t: Trade) -> None:
        if self._ghosts:
            self._ghost_fill(t)
        orders = self.orders.get(t.inst)
        if not orders:
            return
        for side, o in list(orders.items()):
            if t.ts < o.placed_ts:
                continue
            # Somos los primeros a nuestro precio: nos ejecuta cualquier operación del lado contrario a ese precio
            # o peor (si alguien vendió por debajo de nuestra compra, antes nos habría vendido a nosotros).
            if side == "buy":
                hit = t.px < o.px - 1e-12 or (abs(t.px - o.px) <= 1e-12 and t.side == "sell")
            else:
                hit = t.px > o.px + 1e-12 or (abs(t.px - o.px) <= 1e-12 and t.side == "buy")
            if hit:
                # Una operación del mercado solo puede ejecutarnos lo que mide (t.sz va en contratos). Antes se daba
                # por ejecutada la orden entera, que con órdenes grandes es optimista.
                qty = o.qty
                if self.cfg.partial_fills:
                    qty = min(o.qty, t.sz * self._spec(t.inst).get("ct", 1.0))
                if qty <= 0:
                    return
                flat = self.account.positions.get(t.inst, 0.0) == 0
                if qty >= o.qty * (1 - 1e-9) or flat:
                    orders.pop(side)  # entera, o entrada parcial: nos quedamos con lo ejecutado y se retira el resto
                else:
                    o.qty -= qty  # cierre parcial: el resto sigue en la cola al mismo precio
                self._fill(t.inst, o, t.ts, qty)
                return

    def _fill(self, inst: str, o: MMOrder, ts: float, qty: float | None = None) -> None:
        qty = o.qty if qty is None else qty
        pos = self.account.positions.get(inst, 0.0)
        fee = self.account.apply_fill(o.side, inst, qty, o.px, self.maker_fee)
        self.ledger.record_fill(self.name, inst, o.side, qty, o.px, fee, "maker", ts)
        if pos == 0:
            other = self.orders[inst].get("sell" if o.side == "buy" else "buy")
            # objetivo de cierre: la otra orden (lado opuesto del spread), y nunca peor que cubrir las comisiones
            min_gap = 2.5 * self.maker_fee
            if o.side == "buy":
                floor = o.px * (1 + min_gap)
                target = max(other.px, floor) if other else floor
            else:
                cap = o.px * (1 - min_gap)
                target = min(other.px, cap) if other else cap
            self.inv[inst] = {"side": "long" if o.side == "buy" else "short", "qty": qty, "entry_px": o.px,
                              "entry_ts": ts, "fee": fee, "target": target,
                              "spread": abs(target / o.px - 1)}
            self.orders[inst].pop("sell" if o.side == "buy" else "buy", None)
            self._count("opens")
            hook = getattr(self, "on_entry", None)  # el cerebro apunta lo que se veía al entrar
            if hook:
                hook(inst, 1 if o.side == "buy" else -1, ts)
        elif inst in self.account.positions and inst in self.inv:  # cierre parcial: se acumula hasta cerrar del todo
            inv = self.inv[inst]
            inv["x_qty"] = inv.get("x_qty", 0.0) + qty
            inv["x_val"] = inv.get("x_val", 0.0) + qty * o.px
            inv["x_fee"] = inv.get("x_fee", 0.0) + fee
        else:
            self._close_trip(inst, o.px, ts, fee, "maker-empate" if self.inv.get(inst, {}).get("even") else "maker")
        self._dirty = True

    def reconcile_gap(self, inst: str, bars: list[tuple[int, float, float, float, float]], now: float) -> str | None:
        """Tras un reinicio (23-12-2026, RESULTS §96): lo que habrían hecho en el exchange las órdenes de una posición
        abierta mientras el laboratorio estaba caído. Con dinero real el cierre límite y el stop siguen puestos en OKX;
        en papel no existían, y el 25 % de las pérdidas grandes atravesaban un reinicio. `bars` son velas de 1 min
        cerradas (inicio, apertura, máximo, mínimo, cierre). Si en el mismo minuto se tocan el objetivo y el stop, cuenta
        el stop (lo prudente); el objetivo solo si el precio lo atraviesa. Devuelve cómo se cerró, o None."""
        inv = self.inv.get(inst)
        pos = self.account.positions.get(inst, 0.0)
        if not inv or not pos:
            return None
        cfg = self._exit_cfg(inst)
        long = pos > 0
        since = max(inv["entry_ts"], self.alive_ts or 0.0)
        entry = inv["entry_px"]
        f = 2.5 * self.maker_fee
        even = entry * (1 + f) if long else entry * (1 - f)
        stop = entry * (1 - cfg.stop_bp / 1e4) if long else entry * (1 + cfg.stop_bp / 1e4)
        for t, o, h, lo, c in sorted(bars):
            if t + 60 <= since or t + 60 > now:
                continue
            target = inv["target"]
            if cfg.breakeven_after_secs is not None and t - inv["entry_ts"] > cfg.breakeven_after_secs:
                target = min(target, even) if long else max(target, even)
            if (lo <= stop) if long else (h >= stop):
                px = min(stop, o) if long else max(stop, o)  # si abrió más allá del stop, a la apertura
                how = "stop-reinicio"
                fee_rate, liq = self.taker_fee, "taker"
            elif (h > target) if long else (lo < target):
                px, how, fee_rate, liq = target, "reinicio", self.maker_fee, "maker"
            elif t + 60 - inv["entry_ts"] > cfg.max_hold_secs:
                px, how, fee_rate, liq = c, "timeout-reinicio", self.taker_fee, "taker"
            else:
                continue
            side = "sell" if long else "buy"
            ts = float(t + 60)
            self.orders.get(inst, {}).clear()
            fee = self.account.apply_fill(side, inst, abs(pos), px, fee_rate)
            self.ledger.record_fill(self.name, inst, side, abs(pos), px, fee, liq, ts, note=how)
            self._close_trip(inst, px, ts, fee, f"{liq}-{how}")
            self._count(f"reinicio.{how}")
            self._dirty = True
            return how
        return None

    def close_retired(self, inst: str, px: float, now: float, reason: str = "retirado") -> bool:
        """Contrato retirado (o a punto de retirarse): cierra la posición a `px` a mercado (31-12-2026, `edge_lab/retired.py`)."""
        pos = self.account.positions.get(inst, 0.0)
        if not pos:
            return False
        side = "sell" if pos > 0 else "buy"
        self.orders.get(inst, {}).clear()
        fee = self.account.apply_fill(side, inst, abs(pos), px, self.taker_fee)
        self.ledger.record_fill(self.name, inst, side, abs(pos), px, fee, "taker", now, note=reason)
        self._close_trip(inst, px, now, fee, f"taker-{reason}")
        self.last_prices.pop(inst, None)
        self._count(f"taker.{reason}")
        self._event(f"{inst}: {reason}, cerrada a {px:g}", now, notify=True, level="warning")
        self._save()
        return True

    def block_open(self, inst: str, until: float) -> None:
        """Sin abrir en esa moneda hasta `until` (su retirada anunciada); lo que ya está abierto se sigue gestionando."""
        self.cooldown[inst] = max(self.cooldown.get(inst, 0.0), until)

    def _taker_close(self, inst: str, q, now: float, reason: str) -> None:
        pos = self.account.positions.get(inst, 0.0)
        side, px = ("sell", q.bid) if pos > 0 else ("buy", q.ask)
        self.orders.get(inst, {}).clear()
        fee = self.account.apply_fill(side, inst, abs(pos), px, self.taker_fee)
        self.ledger.record_fill(self.name, inst, side, abs(pos), px, fee, "taker", now, note=reason)
        self._close_trip(inst, px, now, fee, f"taker-{reason}")
        self._count(f"taker.{reason}")
        self._dirty = True

    def _close_trip(self, inst: str, px: float, ts: float, fee: float, how: str) -> None:
        cooldown = self._exit_cfg(inst).cooldown_secs  # antes de quitar el inventario (la adaptativa lo usa)
        inv = self.inv.pop(inst, None)
        if inv is None:
            return
        sign = 1 if inv["side"] == "long" else -1
        notional = inv["qty"] * inv["entry_px"]
        # precio medio de salida si se cerró en varias partes (lo último, a px)
        rest = max(inv["qty"] - inv.get("x_qty", 0.0), 0.0)
        exit_px = (inv.get("x_val", 0.0) + rest * px) / inv["qty"]
        fees = inv["fee"] + inv.get("x_fee", 0.0) + fee
        gross = sign * (exit_px / inv["entry_px"] - 1)
        net = (sign * inv["qty"] * (exit_px - inv["entry_px"]) - fees) / notional
        self.ledger.record_round_trip(
            strategy=self.name, inst=inst, day=utc_day(ts), status="closed", entry_ts=inv["entry_ts"],
            entry_px=inv["entry_px"], exit_ts=ts, exit_px=exit_px, qty=inv["qty"], gross_ret=gross, net_ret=net,
            fees=fees, ideal_ret=inv.get("spread"), note=f"{inv['side']} {how}",
        )
        if net < 0 and cooldown > 0:
            # nunca acorta una pausa más larga (la del vigilante, a168 del 30-12: la pisaba con los 5 min normales)
            self.cooldown[inst] = max(self.cooldown.get(inst, 0.0), ts + cooldown)
        self._count("trips")

    def _check_kill(self, now: float) -> None:
        prices = self.prices()
        if any(inst not in prices for inst in self.account.positions):
            return
        eq = self.account.equity(prices)
        if eq < self.account.start_capital * (1 - self.cfg.kill_drawdown):
            self.halted = True
            self.ledger.kv_set(f"{self.name}.halted", True)
            self._event(f"detenido: la cuenta ha caído un {1 - eq / self.account.start_capital:.0%}", now,
                        notify=True, level="error")

    # --- panel -------------------------------------------------------------------
    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(self.name)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        created = self.ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (self.name,)).fetchone()
        days = (now - float(created["created_ts"])) / 86400 if created else 0.0
        prices = self.prices()
        complete = all(i in prices for i in self.account.positions)
        account_ret = self.account.equity(prices) / self.account.start_capital - 1 if complete else None
        maker = sum(1 for t in trips if ((t.get("note") or "").split() + ["", ""])[1].startswith("maker"))
        by_inst: dict = {}
        for t in trips:
            b = by_inst.setdefault(t["inst"].split("-")[0], {"n": 0, "sum": 0.0})
            b["n"] += 1
            b["sum"] += t["net_ret"] or 0
        spreads = [t["ideal_ret"] for t in trips if t.get("ideal_ret") is not None]
        grosses = [t["gross_ret"] for t in trips if t.get("gross_ret") is not None]
        return {
            "avg_spread": sum(spreads) / len(spreads) if spreads else None,
            "avg_gross": sum(grosses) / len(grosses) if grosses else None,
            "title": self.TITLE,
            "subtitle": self.SUBTITLE,
            "trades": stats,
            "maker_exit_rate": maker / len(trips) if trips else None,
            "by_inst": {k: {"n": v["n"], "avg": v["sum"] / v["n"]} for k, v in by_inst.items()},
            "inventory": self.inv,
            "capital_use": self.capital_use(now),
            "halted": self.halted,
            "paused": self.paused,
            "scanner": self.scanner.summary(),
            "round_trips": trips[:20],
            "criteria": [
                {"label": f"≥ {MIN_DAYS} días funcionando", "ok": days >= MIN_DAYS, "value": round(days, 1)},
                {"label": f"≥ {MIN_TRIPS} operaciones completas", "ok": len(trips) >= MIN_TRIPS, "value": len(trips)},
                {"label": "Gana después de comisiones", "ok": bool(trips) and (account_ret or 0) > 0,
                 "value": account_ret},
            ],
        }


class MarketMakerV4(MarketMakerV2):
    """Microtransacciones v4 (15-12-2026): sin stop ajustado; a los 30 min el cierre baja al empate; máximo 4 h.

    Duda del usuario: las pérdidas salen de los stops y de los cierres por tiempo. Sección 10 de
    research/mm2_diagnose.py con las 360 entradas reales de la v2 y precios de OKX minuto a minuto: aguantar sin stop
    hasta 4 h da +0,334 de suma de rentabilidades frente a −0,113 de la configuración de la v3, mejor en las dos
    mitades; la peor operación −4,3 %. Límites conocidos: casi un solo día y una sola moneda (TRUTH) que volvía
    siempre; la simulación no acumula posiciones. Por eso: stop de catástrofe al 10 % (no habría saltado nunca en la
    muestra) y una sola posición por moneda. Corre en paralelo a la v2 y la v3, mismos mercados y días.
    """

    name = "market_maker_v4"
    TITLE = "🔁 Microtransacciones v4"
    SUBTITLE = "Sin stop ajustado: a los 30 min cierra al precio de empate; como mucho 4 h; stop de catástrofe al 10 %"
    DEFAULT_CFG = MMv2Config(stop_bp=1000.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0)


# v3, v5-v9 y v11 (y la adaptativa, mm_adaptive.py): archivadas el 28-12-2026 (research/archivo/; su código, en el historial
# de git). La v10 se archivó como estrategia pero su clase sigue: es la base de la v11-v21 y de los gemelos.

class MarketMakerV10(MarketMakerV4):
    """Microtransacciones v10 (16-12-2026): la v4 usando todo el capital.

    Las demás versiones ponen un tercio del capital inicial en cada entrada (pensado para 3 monedas a la vez) y, como
    el escáner casi siempre encuentra una moneda o ninguna, unos 70 $ se quedan quietos. La v10 reparte el capital de
    cada momento (con lo ganado o perdido) entre las monedas activas: con una, ~90 $; con tres, ~30 $ cada una; nunca
    más del capital en total. La rentabilidad de cada operación es la misma que la v4; lo que cambia es cuánto pesa
    cada una en la cuenta, para bien y para mal. Pedida por el usuario el 16-12-2026.
    """

    name = "market_maker_v10"
    TITLE = "🔁 Microtransacciones v10"
    SUBTITLE = "La v4 usando todo el capital (con lo ganado) repartido entre las monedas activas"
    DEFAULT_CFG = MMv2Config(stop_bp=1000.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0,
                             size_by_active=True)


XPERP_CFG = MMv2Config(stop_bp=1000.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0, size_by_active=True,
                       min_volume_usd=0.5e6)


class XPerpScanner(SpreadScanner):
    """La regla del escáner de la v2 aplicada a las X-Perps de OKX Europe (idea mm-v10-xperps): volumen ≥ 0,5 M$/día."""

    KEY = "market_maker_v10_xp.scanner"

    def __init__(self, ledger: Ledger, cfg: MMv2Config = XPERP_CFG):
        super().__init__(ledger, cfg)
        # monedas que OKX no deja operar a la cuenta REAL (51155; edge_lab/mm_real.py, 1-1-2027): ni el papel ni la de verdad las
        # eligen. Vacío en el modo de prueba: esa cuenta restringe SUI, LINK, DOT, ARB, TRIA y XPL y la real no (research/okx_comprobar_real.py).
        self.excluded: dict | set = set()

    async def scan(self, rest, now: float) -> list[str]:
        """`rest` es un OkxRest apuntando a eea.okx.com."""
        from ..xperps import TAG
        if now - self.specs_ts > 3600 or not self.specs:
            data = await rest.get("/api/v5/public/instruments", {"instType": "FUTURES"})
            self.specs = {d["instId"]: {"ct": float(d["ctVal"]), "tick": float(d["tickSz"])} for d in data
                          if d.get("state") == "live" and TAG in d.get("instFamily", "") and d.get("ctVal")}
            self.specs_ts = now
        out = []
        for d in await rest.get("/api/v5/market/tickers", {"instType": "FUTURES"}):
            if d.get("instId") not in self.specs or d["instId"].split("-")[0] in self.excluded:
                continue
            try:
                out.append({"inst": d["instId"], "bid": float(d["bidPx"]), "ask": float(d["askPx"]),
                            "vol_usd": float(d["volCcy24h"]) * float(d["last"])})
            except (KeyError, TypeError, ValueError):
                continue
        return self.evaluate(out, now)


class MarketMakerV12(MarketMakerV10):
    """Microtransacciones v12 (20-12-2026, idea mm-v12-freno): la v10 con freno de volatilidad.

    RESULTS §54-§55: las peores pérdidas de la familia son desplomes de segundos en monedas que ya venían agitadas
    (JELLYJELLY −30 % en una vela de 1 min el 19-12); ningún stop los corta. No entrar si en los últimos 30 min alguna
    vela de 1 min tuvo un rango ≥ 3 % pasaba de −135 % a −37 % (y de −27 % a +28 %) en la suma de 2.133 operaciones,
    pero saltándose el ~40 % y sin pasar su regla; en las operaciones de la v10 no ayudaba. Se mide hacia delante en
    papel, pedido por el usuario. Todo lo demás igual que la v10, que no se toca.
    """

    name = "market_maker_v12"
    TITLE = "🔁 Microtransacciones v12"
    SUBTITLE = "La v10 con freno de volatilidad: no entra si algún minuto de la última media hora se movió un 3 % o más"
    DEFAULT_CFG = MMv2Config(stop_bp=1000.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0,
                             size_by_active=True, vol_brake_range=0.03, vol_brake_secs=1800.0)


class MarketMakerV13(MarketMakerV10):
    """Microtransacciones v13 (24-12-2026, idea mm-sim-historia): la v10 exigiendo más spread cuando la moneda se agita.

    RESULTS §98-§99: con el simulador y el historial completo de OKX (cada operación y el libro), de 46 formas de entrar
    solo sale bien exigir un spread ≥ 12 pb + 2·σ de los últimos 60 s. En octubre y noviembre de 2026, meses que nadie
    había mirado y con la regla fijada antes: +0,243 % y +0,151 % por operación (v10: −0,120 % y −0,008 %), positiva con
    comisiones ×1,5 y en las 4 fases, t 6,3, la mitad de sustos; no pasa porque opera poco (72 y 322 por mes). Se mide
    hacia delante en papel. Todo lo demás igual que la v10, que no se toca.
    """

    name = "market_maker_v13"
    TITLE = "🔁 Microtransacciones v13"
    SUBTITLE = "La v10 exigiendo más spread cuando la moneda se agita (≥ 0,12 % + 2 veces su volatilidad del último minuto)"
    DEFAULT_CFG = MMv2Config(stop_bp=1000.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0,
                             size_by_active=True, vol_widen_k=2.0, vol_secs=60)



class MarketMakerV14(MarketMakerV13):
    """Microtransacciones v14 (26-12-2026, idea mm-esperar-empate, propuesta del usuario): la v13 esperando a que se recupere.

    RESULTS §115-§121: casi toda la pérdida de la v13 son unas pocas operaciones que se cierran a las 4 h, o en el stop al
    10 %, justo antes de volver. Con el simulador, aguantar hasta 24 h con el stop de catástrofe al 20 % (S20): agosto
    +14,33 $ y septiembre +10,87 $ (v13: +3,13 y −8,20), t 3,06; diciembre con la grabadora −2,07 $ (v13 −10,99); fuera de
    muestra, octubre +3,45 $ y noviembre +24,61 $ (v13 +5,48 y +18,09), t 5,13. No pasa la regla por un criterio (octubre
    por debajo de la v13); el usuario decidió probarla en papel. Todo lo demás igual que la v13, que no se toca.
    """

    name = "market_maker_v14"
    TITLE = "🔁 Microtransacciones v14"
    SUBTITLE = "La v13 esperando a que se recupere: hasta 24 h dentro y stop de seguridad al 20 %"
    DEFAULT_CFG = MMv2Config(stop_bp=2000.0, max_hold_secs=24 * 3600.0, breakeven_after_secs=1800.0,
                             size_by_active=True, vol_widen_k=2.0, vol_secs=60)



class MarketMakerV15(MarketMakerV14):
    """Microtransacciones v15 (26-12-2026, idea mm-tope-tamano): la v14 con un tope de 1/3 del capital por moneda.

    RESULTS §133-§134: en la v13 real los golpes son las posiciones más grandes (73 $ de mediana frente a 19 $): cuando el
    escáner elige una sola moneda, el reparto «por monedas activas» mete casi todo el capital en ella. Con el simulador y
    los tres tramos (agosto-diciembre), el tope de 1/3 da t por días 2,06 (v14: 1,92), mejor peor día y menor caída
    máxima en los tres (diciembre −7,51 $ frente a −11,39 $), a cambio de ganar menos (+29,46 $ frente a +47,94 $). La
    preferencia del usuario es la fiabilidad. Todo lo demás igual que la v14, que no se toca.
    """

    name = "market_maker_v15"
    TITLE = "🔁 Microtransacciones v15"
    SUBTITLE = "La v14 con un tope de 1/3 del capital por moneda (un golpe no se lleva la cuenta)"
    DEFAULT_CFG = replace(MarketMakerV14.DEFAULT_CFG, lot_cap_frac=1 / 3)


class MarketMakerV16(MarketMakerV15):
    """Microtransacciones v16 (26-12-2026, idea mm-aparcar): la v15 aparcando el golpe hasta 7 días.

    RESULTS §133-§135: cortar antes empeora siempre (también con un stop distinto por moneda), y los golpes de las monedas
    pequeñas suelen deshacerse en unos días. Con el simulador y los tres tramos (agosto-diciembre), aguantar hasta 7 días con
    el stop de catástrofe al 40 % y el tope de 1/3 de la v15: t por días 3,95 (v14: 1,92), 98 % de días ganadores, caída
    máxima −2,54 $, y el capital sube en los tres tramos (+18,26, +17,70 y +4,25 $; la v14 pierde en diciembre). El
    peor caso de una operación es −40 % de 30 $. Todo lo demás igual que la v15, que no se toca.
    """

    name = "market_maker_v16"
    TITLE = "🔁 Microtransacciones v16"
    SUBTITLE = "La v15 aparcando el golpe: hasta 7 días dentro, stop de seguridad al 40 % y tope de 1/3 por moneda"
    DEFAULT_CFG = replace(MarketMakerV15.DEFAULT_CFG, stop_bp=4000.0, max_hold_secs=7 * 86400.0)

class MarketMakerV17(MarketMakerV16):
    """La v16 con lote doble cuando Binance ya se ha ido en contra (idea mm-gap-lote-doble, RESULTS §147-§148).

    gap de una compra = −(cambio del precio de Binance − cambio del medio de OKX) de hace 11 s a hace 1 s, en pb (para una venta, el
    signo contrario), como `research/mm_binance/adelanta.py`. Si es ≥ GAP_BP, esa orden lleva el doble de lote. En el simulador quedó en
    empate con la v16 (capital final +32,0 $ frente a +32,6 $ en cuatro tramos; las entradas con gap no tuvieron ningún golpe): va a papel
    por decisión del usuario (27-12, «los empates a papel»). El precio de Binance llega de la grabadora Binance-OKX (`leadlag.py`).
    """

    name = "market_maker_v17"
    TITLE = "🔁 Microtransacciones v17"
    SUBTITLE = "La v16 con lote doble cuando Binance ya se ha movido ≥ 0,10 % en contra en los últimos 10 s"
    GAP_BP, GAP_SECS, BN_MAX_AGE = 10.0, 10, 60.0

    def __init__(self, *a, bn_source=None, **kw):
        super().__init__(*a, **kw)
        self.bn_source = bn_source  # función moneda → (compra, venta, hora de Binance en ms) o None
        self.hist: dict[str, list[tuple[int, float, float]]] = {}  # inst → [(segundo, medio de Binance, medio de OKX)]

    def _note(self, inst: str, okx_mid: float, now: float) -> None:
        b = self.bn_source(inst.split("-")[0]) if self.bn_source else None
        if not b or b[0] <= 0 or b[1] <= 0 or (b[2] and now - b[2] / 1000 > self.BN_MAX_AGE):
            return
        sec, xs = int(now), self.hist.setdefault(inst, [])
        if xs and xs[-1][0] == sec:
            xs[-1] = (sec, (b[0] + b[1]) / 2, okx_mid)
        else:
            xs.append((sec, (b[0] + b[1]) / 2, okx_mid))
        while xs and xs[0][0] < sec - self.GAP_SECS - 5:
            xs.pop(0)

    def gap_bp(self, inst: str, now: float) -> float | None:
        """Gap para una compra (positivo = Binance ha bajado más que OKX). None si faltan precios de hace 1 y 11 s."""
        xs = {s: (b, o) for s, b, o in self.hist.get(inst, [])}
        sec = int(now)
        a, z = xs.get(sec - 1 - self.GAP_SECS), xs.get(sec - 1)
        if not a or not z:
            return None
        return -(math.log(z[0] / a[0]) - math.log(z[1] / a[1])) * 1e4

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        self._note(inst, q.mid, now)
        super()._quote_flat(inst, q, orders, now)
        g = self.gap_bp(inst, now) if orders else None
        if g is None:
            return
        for side, o in orders.items():
            if (g if side == "buy" else -g) >= self.GAP_BP:
                o.qty *= 2
                self._count("gap_doubled_secs")


class MarketMakerV18(MarketMakerV16):
    """La v16 con la puerta de desplomes (idea mm-v18-puerta-desplomes, RESULTS §149).

    Cada segundo calcula, para las monedas que cotiza, las variables de desplome de `brain/features.py` (las mismas del historial)
    con su última hora de libro y operaciones, y pregunta a dos modelos (caída y subida ≥ 5 % en el próximo minuto, entrenados con
    los cinco tramos del historial). Si el de caída pasa de su umbral (el que marca el 0,5 % de los segundos) no pone la compra; si
    pasa el de subida, no pone la venta. No sale de las posiciones: salir al avisar perdía (§149). Con menos de 5 min de datos de una
    moneda, o sin LightGBM, cotiza como la v16 (contador `crash_no_model` o `crash_warmup_secs`).
    En el simulador: t por días 3,75 frente a 3,36 de la v16, caída −4,87 frente a −5,12, 6,8 $ menos en cuatro tramos (empate a favor
    de la fiabilidad; a papel por decisión del usuario, «los empates a papel»).
    """

    name = "market_maker_v18"
    TITLE = "🔁 Microtransacciones v18"
    SUBTITLE = "La v16 que no entra en una moneda cuando el modelo ve venir un desplome en el próximo minuto"
    BUF = 3600
    GATE = 1.0  # bloquea con peligro ≥ GATE (1 = el umbral que marca el 0,5 % de los segundos)
    MODEL_DIR = Path(__file__).resolve().parents[1] / "brain" / "models"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cbuf: dict[str, dict] = {}  # inst → {"sec0", listas por segundo}
        self.ctr: dict[str, dict[str, array]] = {}  # inst → arrays por segundo: sec, flujo $, volumen $, operaciones
        self.danger: dict[str, tuple[int, float, float]] = {}  # inst → (segundo, caída/umbral, subida/umbral)
        self._models = None

    _SHARED: dict = {}  # el modelo se carga una vez para todas las versiones con puerta (24 MB)

    def _load_models(self):
        if self._models is None and "m" in MarketMakerV18._SHARED:
            self._models = MarketMakerV18._SHARED["m"]
        if self._models is None:
            try:
                import lightgbm as lgb
                th = json.loads((self.MODEL_DIR / "desplome_thr.json").read_text())
                self._models = (lgb.Booster(model_file=str(self.MODEL_DIR / "desplome_down.txt")),
                                lgb.Booster(model_file=str(self.MODEL_DIR / "desplome_up.txt")), th)
            except Exception as e:  # noqa: BLE001
                log.warning("v18: sin modelo de desplomes (%s); cotiza como la v16", e)
                self._models = False
            MarketMakerV18._SHARED["m"] = self._models
        return self._models

    def on_trade(self, t: Trade) -> None:
        super().on_trade(t)
        b = self.cbuf.get(t.inst)
        if b is None:
            return
        sec = int(t.ts)
        d = self.ctr.setdefault(t.inst, {"sec": array("q"), "f": array("d"), "v": array("d"), "n": array("d")})
        j = len(d["sec"]) - 1
        while j >= 0 and d["sec"][j] > sec:  # operaciones fuera de orden: casi nunca más de un par de segundos
            j -= 1
        if j < 0 or d["sec"][j] != sec:
            j += 1
            d["sec"].insert(j, sec)
            for k in ("f", "v", "n"):
                d[k].insert(j, 0.0)
        usd = t.px * t.sz  # las variables usan cocientes (flujo / volumen medio): el tamaño del contrato se anula
        d["f"][j] += usd if t.side == "buy" else -usd
        d["v"][j] += usd
        d["n"][j] += 1
        if j == len(d["sec"]) - 1 and d["sec"][0] < sec - self.BUF - 60:  # recorte también sin cotizar la moneda (28-12)
            cut = 0
            while cut < len(d["sec"]) and d["sec"][cut] < sec - self.BUF:
                cut += 1
            for k in d:
                del d[k][:cut]

    def note_mid(self, inst: str, mid: float, now: float) -> None:
        super().note_mid(inst, mid, now)
        q = self.state.quote(inst, max_age=self.cfg.max_quote_age, now=now)
        if q is None or q.bid <= 0 or q.ask <= q.bid:
            return
        sec = int(now)
        if sec % 600 == 0:
            self.forget_stale(now)
        b = self.cbuf.setdefault(inst, {"sec": array("q"), "bid": array("d"), "ask": array("d"), "bsz": array("d"),
                                        "asz": array("d")})  # 8 bytes por número en vez de ~32 (memoria, 28-12)
        if b["sec"] and b["sec"][-1] == sec:
            for k, v in (("bid", q.bid), ("ask", q.ask), ("bsz", q.bid_sz), ("asz", q.ask_sz)):
                b[k][-1] = v
        else:
            b["sec"].append(sec)
            for k, v in (("bid", q.bid), ("ask", q.ask), ("bsz", q.bid_sz), ("asz", q.ask_sz)):
                b[k].append(v)
        cut = 0
        while cut < len(b["sec"]) and b["sec"][cut] < sec - self.BUF:
            cut += 1
        if cut:
            for k in b:
                del b[k][:cut]
        d = self.ctr.get(inst)
        if d:
            cut = 0
            while cut < len(d["sec"]) and d["sec"][cut] < sec - self.BUF:
                cut += 1
            if cut:
                for k in d:
                    del d[k][:cut]

    def forget_stale(self, now: float) -> None:
        """Olvida las monedas sin libro desde hace más de BUF (dejaron de cotizarse): su historia ya no sirve."""
        for inst in [i for i, b in self.cbuf.items() if not b["sec"] or b["sec"][-1] < now - self.BUF]:
            self.cbuf.pop(inst, None)
            self.ctr.pop(inst, None)
            self.danger.pop(inst, None)

    def crash_danger(self, inst: str, now: float) -> tuple[float, float] | None:
        """(caída/umbral, subida/umbral) del último segundo; None sin modelo o sin 5 min de datos."""
        sec = int(now)
        c = self.danger.get(inst)
        if c and c[0] == sec:
            return c[1], c[2]
        m = self._load_models()
        b = self.cbuf.get(inst)
        if not m:
            self._count("crash_no_model")
            return None
        if not b or len(b["sec"]) < 2 or sec - b["sec"][0] < CRASH_HIST:
            self._count("crash_warmup_secs")
            return None
        s0 = b["sec"][0]
        n = sec - s0 + 1
        idx = np.clip(np.searchsorted(np.array(b["sec"]), np.arange(s0, sec + 1), side="right") - 1, 0, None)
        ok = np.isin(np.arange(s0, sec + 1), b["sec"])
        bid, ask = np.array(b["bid"])[idx], np.array(b["ask"])[idx]
        bsz, asz = np.array(b["bsz"])[idx], np.array(b["asz"])[idx]
        mid = (bid + ask) / 2
        flow, vol, cnt = np.zeros(n), np.zeros(n), np.zeros(n)
        c = self.ctr.get(inst)
        if c and len(c["sec"]):
            cs = np.frombuffer(c["sec"], dtype=np.int64)
            m_ = (cs >= s0) & (cs <= sec)
            ix = cs[m_] - s0
            flow[ix] = np.frombuffer(c["f"], dtype=np.float64)[m_]
            vol[ix] = np.frombuffer(c["v"], dtype=np.float64)[m_]
            cnt[ix] = np.frombuffer(c["n"], dtype=np.float64)[m_]
        X = crash_features(mid, bid, ask, ok, bsz, asz, flow, vol, cnt, s0)[-1:]
        down, up, th = m
        # un solo hilo: con una fila no gana nada, y los hilos de OpenMP fragmentan la memoria (28-12, memwatch)
        r = (float(down.predict(X, num_threads=1)[0]) / th["down"], float(up.predict(X, num_threads=1)[0]) / th["up"])
        self.danger[inst] = (sec, *r)
        return r

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        super()._quote_flat(inst, q, orders, now)
        if not orders:
            return
        d = self.crash_danger(inst, now)
        if d is None:
            return
        for side, v in (("buy", d[0]), ("sell", d[1])):
            if v >= self.GATE and side in orders:
                orders.pop(side)
                self._count(f"crash_block_secs.{side}")


class MarketMakerV19(MarketMakerV16):
    """La v16 con el VPIN rápido como cortacircuitos (idea mm-vpin, RESULTS §150; empate, a papel por decisión del usuario, 28-12).

    Por moneda: las operaciones de OKX se juntan en paquetes de igual volumen (volumen de 24 h del escáner / 1000, unos 70 min por
    50 paquetes). VPIN = media de |compras − ventas| / paquete en los 50 últimos paquetes cerrados. Umbral = percentil 95 del VPIN de
    esa moneda en sus últimas ~24 h (histograma con olvido, muestreado cada 10 s). Con VPIN ≥ umbral, si ganan las ventas no pone la
    compra; si ganan las compras, no pone la venta. No sale de posiciones. Hasta juntar 12 h de muestras de una moneda cotiza como la
    v16 (en el simulador el umbral salía del día anterior). El estado se guarda cada minuto, así que un despliegue no lo borra.
    """

    name = "market_maker_v19"
    TITLE = "🔁 Microtransacciones v19"
    SUBTITLE = "La v16 que no se pone delante cuando el flujo de una moneda va todo hacia un lado (VPIN)"
    DIV, WIN, BINS, SAMPLE, READY = 1000, 50, 100, 10, 4320
    DECAY = math.exp(-10 / 86400)  # una muestra cada 10 s: el histograma recuerda ~1 día

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.vp: dict = self.ledger.kv_get(f"{self.name}.vpin", {}) or {}
        self._vol: dict[str, float] = {}
        self._tick_ref = None

    def _vol24(self, inst: str) -> float:
        t = self.scanner.last_tickers
        if t is not self._tick_ref:
            self._vol = {x["inst"]: float(x.get("vol_usd") or 0.0) for x in t}
            self._tick_ref = t
        return self._vol.get(inst, 0.0)

    def on_trade(self, t: Trade) -> None:
        super().on_trade(t)
        if ":" in t.inst or not t.inst.endswith("-SWAP"):
            return
        vol = self._vol24(t.inst)
        if vol <= 0:
            return
        st = self.vp.setdefault(t.inst, {"cur": 0.0, "imb": 0.0, "done": [], "bucket": vol / self.DIV, "hist": [0.0] * self.BINS,
                                          "n": 0, "last": 0})
        usd = t.px * t.sz * self._spec(t.inst).get("ct", 1.0)
        sgn = 1.0 if t.side == "buy" else -1.0
        while usd > 0:
            room = st["bucket"] - st["cur"]
            take = min(usd, room)
            st["cur"] += take
            st["imb"] += sgn * take
            usd -= take
            if st["cur"] >= st["bucket"] * (1 - 1e-9):
                st["done"] = (st["done"] + [st["imb"]])[-self.WIN:]
                st["cur"], st["imb"] = 0.0, 0.0
                st["bucket"] = vol / self.DIV  # el siguiente paquete con el volumen de 24 h de ahora
        sec = int(t.ts)
        if sec - st["last"] >= self.SAMPLE and len(st["done"]) == self.WIN:
            st["last"] = sec
            v = self._vpin(st)[0]
            h = st["hist"]
            for k in range(self.BINS):
                h[k] *= self.DECAY
            h[min(self.BINS - 1, int(v * self.BINS))] += 1.0
            st["n"] += 1

    def _vpin(self, st) -> tuple[float, float]:
        d = st["done"]
        return sum(abs(x) for x in d) / (self.WIN * st["bucket"]), math.copysign(1.0, sum(d)) if sum(d) else 0.0

    def vpin_danger(self, inst: str) -> tuple[float, float] | None:
        """(peligro de compra, peligro de venta) = VPIN / umbral del lado afectado; None sin datos suficientes."""
        st = self.vp.get(inst)
        if not st or len(st["done"]) < self.WIN or st["n"] < self.READY:
            self._count("vpin_warmup_secs")
            return None
        h = st["hist"]
        tot, acc, thr = sum(h), 0.0, 1.0
        for k, c in enumerate(h):
            acc += c
            if acc >= 0.95 * tot:
                thr = (k + 1) / self.BINS
                break
        v, sg = self._vpin(st)
        r = v / thr if thr > 0 else 0.0
        return (r if sg < 0 else 0.0, r if sg > 0 else 0.0)

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        super()._quote_flat(inst, q, orders, now)
        if not orders:
            return
        d = self.vpin_danger(inst)
        if d is None:
            return
        for side, v in (("buy", d[0]), ("sell", d[1])):
            if v >= 1.0 and side in orders:
                orders.pop(side)
                self._count(f"vpin_block_secs.{side}")

    def _save(self) -> None:
        super()._save()
        now = time.time()
        if now - getattr(self, "_vp_saved", 0.0) >= 60:  # ~100 KB: como mucho una vez por minuto (atascos del bucle, 25-12)
            self._vp_saved = now
            self.ledger.kv_set(f"{self.name}.vpin", self.vp)


class MarketMakerV20(MarketMakerV18, MarketMakerV19):
    """Las dos puertas a la vez: la de desplomes (v18) y el VPIN rápido (v19); no pone un lado si cualquiera de las dos avisa.
    Idea mm-puerta-y-vpin, RESULTS §151: empata con la v16 a favor de la fiabilidad (mismo dinero, t por días 4,08 frente a 3,36)."""

    name = "market_maker_v20"
    TITLE = "🔁 Microtransacciones v20"
    SUBTITLE = "La v16 con las dos puertas: desplomes (v18) y flujo de un solo lado (v19)"


class MarketMakerV21(MarketMakerV18):
    """La v18 con la puerta de desplomes el doble de exigente (bloquea con peligro ≥ 2). Idea mm-puerta-umbral-2, RESULTS §151:
    gana a la de umbral 1 en los cuatro tramos y las 16 fases (+4,14 $) con la misma fiabilidad."""

    name = "market_maker_v21"
    TITLE = "🔁 Microtransacciones v21"
    SUBTITLE = "La v18 con la puerta de desplomes más exigente: solo bloquea con el doble de peligro"
    GATE = 2.0


class LowSpreadScanner(SpreadScanner):
    """La regla del escáner de la v2 con otro spread mínimo (la v11 lo usó con 10 pb hasta su archivo; la v22 desde el 28-12).
    Reusa los datos del escáner principal de cada minuto: no hace ninguna llamada más a OKX."""

    KEY = "market_maker_v22.scanner"

    def __init__(self, ledger: Ledger, cfg: MMv2Config = MMv2Config(min_inner_bp=10.0)):
        super().__init__(ledger, cfg)

    def follow(self, main: SpreadScanner, now: float) -> list[str]:
        self.specs = main.specs
        return self.evaluate(main.last_tickers, now)


class MarketMakerV22(MarketMakerV16):
    """La v16 con el spread mínimo en 10 pb en vez de 12 (más 2σ de la volatilidad de 60 s, como la v13-v16), con su propio
    escáner de 10 pb. Idea mm-v16-spread-10, RESULTS §155: el verificador da EMPATE (gana en 2 de 3 tramos, +7,23 $, pero la
    diferencia descansa en 24 golpes); los empates van a papel (decisión del usuario, 27-12)."""

    name = "market_maker_v22"
    TITLE = "🔁 Microtransacciones v22"
    SUBTITLE = "La v16 conformándose con un spread ≥ 0,10 % (más su volatilidad): más ocasiones, aparcando los golpes"
    DEFAULT_CFG = replace(MarketMakerV16.DEFAULT_CFG, min_inner_bp=10.0)


class MarketMakerV23(MarketMakerV16):
    """La v16 con un seguro contra los desplomes (idea mm-cortar-largos-sacudon, RESULTS §158-§160).

    Con 4.607 sacudones del mercado, tras una bajada brusca el precio sigue cayendo de media (−5,2 % en 72 h, en los cuatro tramos).
    Si estamos comprados y el precio medio cae ≥ SHOCK_PCT desde el máximo de los últimos 60 s, se cierra a mercado SHOCK_WAIT
    segundos después. Los cortos tras una subida se aguantan como en la v16. En el simulador: junio-julio de −5,92 $ a +15,88 $
    (sale a tiempo de LAB), y cuesta ~1 $ en ago-sep y oct-nov; el verificador da empate en contra de la fiabilidad. A papel por
    decisión del usuario (29-12). Todo lo demás igual que la v16, que no se toca.
    """

    name = "market_maker_v23"
    TITLE = "🔁 Microtransacciones v23"
    SUBTITLE = "La v16 con seguro: si está comprada y la moneda cae un 5 % en un minuto, cierra a los 5 minutos"
    SHOCK_PCT = 0.05
    SHOCK_WAIT = 300.0

    def _manage_inventory(self, inst: str, q, pos: float, orders: dict, now: float) -> None:
        inv = self.inv.get(inst)
        if inv is not None and pos > 0:
            if "shock_t" not in inv:
                last, xs = self.mids.get(inst, (0, []))
                mx = max(xs) if xs and now - last <= 5 else 0.0
                if mx > 0 and q.mid / mx - 1 <= -self.SHOCK_PCT:
                    inv["shock_t"] = now
                    self._dirty = True
                    self._count("seguro.saltos")
            elif now >= inv["shock_t"] + self.SHOCK_WAIT:
                self._taker_close(inst, q, now, "sacudon")
                return
        super()._manage_inventory(inst, q, pos, orders, now)


V13_HL_CFG = MMv2Config(stop_bp=1000.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0, size_by_active=True,
                        vol_widen_k=2.0, vol_secs=60, min_volume_usd=1e6)


class HLScanner(SpreadScanner):
    """La regla de la v13 en los perpetuos de cripto de Hyperliquid (≥ 1 M$/día, idea mm-hyperliquid). El salto de
    precio de Hyperliquid depende del precio (5 cifras significativas): se recalcula en cada escaneo."""

    KEY = "market_maker_v13_hl.scanner"

    def __init__(self, ledger: Ledger, cfg: MMv2Config = V13_HL_CFG):
        super().__init__(ledger, cfg)

    async def scan(self, rest, now: float) -> list[str]:
        """`rest` es un hyperliquid.HLRest."""
        from ..hyperliquid import hl_tick

        if now - self.specs_ts > 3600 or not self.specs:
            self.specs = await rest.perp_specs()
            self.specs_ts = now
        tickers = await rest.perp_tickers(self.cfg.min_volume_usd, self.cfg.candidate_min_bp)
        for t in tickers:
            sp = self.specs.get(t["inst"])
            if sp is not None and t["ask"] > t["bid"] > 0:
                sp["tick"] = hl_tick((t["bid"] + t["ask"]) / 2, sp.get("sz", 0))
        self.last_tickers = tickers
        return self.evaluate(tickers, now)


class CoinScanner(LowSpreadScanner):
    """Escáner de la v24: las de spread ≥ 10 pb del escáner principal, y de ellas solo las que pasan el umbral de su moneda
    (strategy._min_bp), las 3 de más volumen. No hace ninguna llamada más a OKX."""

    KEY = "market_maker_v24.scanner"

    def __init__(self, ledger: Ledger):
        super().__init__(ledger)
        self.strategy = None

    def follow(self, main: SpreadScanner, now: float) -> list[str]:
        super().follow(main, now)
        if self.strategy is not None:
            ok = [r["inst"] for r in self.last if r["inner_bp"] >= self.strategy._min_bp(r["inst"], now)]
            self.selected = ok[: self.cfg.max_instruments]
        return self.selected


class MarketMakerV24(MarketMakerV16):
    """La v16 con un umbral de spread propio de cada moneda (idea mm-escaner-por-moneda, RESULTS §169). Una moneda que «cumple»
    (≥ 5 operaciones cerradas en los 7 días anteriores, ninguna aguantada más de 1 h ni con pérdida) se cotiza desde 10 pb; el resto,
    desde 12 pb como la v16 (más 2σ de la volatilidad de 60 s en las dos). En el simulador (variante F2) empata a favor de la
    fiabilidad: +3,26 $ en cuatro tramos, t por días 3,36 → 3,58 y caída máxima −5,12 → −2,75 $."""

    name = "market_maker_v24"
    TITLE = "🔁 Microtransacciones v24"
    SUBTITLE = "La v16 con un umbral por moneda: a las que cumplen les basta un spread ≥ 0,10 %"
    RELAX_BP = 10.0
    WINDOW = 7 * 86400
    MIN_TRIPS = 5
    MAX_HOLD_OK = 3600

    def __init__(self, ledger: Ledger, market, scanner, *a, **kw):
        super().__init__(ledger, market, scanner, *a, **kw)
        scanner.strategy = self
        self.hist: dict[str, list] = {k: [tuple(x) for x in v] for k, v in (ledger.kv_get(f"{self.name}.hist") or {}).items()}

    def _min_bp(self, inst: str, now: float) -> float:
        h = [x for x in self.hist.get(inst, ()) if now - self.WINDOW <= x[0] <= now]
        if len(h) >= self.MIN_TRIPS and all(hold <= self.MAX_HOLD_OK and net >= 0 for _, hold, net in h):
            return self.RELAX_BP
        return self.cfg.min_inner_bp

    def _close_trip(self, inst: str, px: float, ts: float, fee: float, how: str) -> None:
        inv = self.inv.get(inst)
        n0 = self.counters.get("trips", 0)
        super()._close_trip(inst, px, ts, fee, how)
        if inv is None or self.counters.get("trips", 0) == n0:
            return
        sign = 1 if inv["side"] == "long" else -1
        rest = max(inv["qty"] - inv.get("x_qty", 0.0), 0.0)
        exit_px = (inv.get("x_val", 0.0) + rest * px) / inv["qty"]
        fees = inv["fee"] + inv.get("x_fee", 0.0) + fee
        net = (sign * inv["qty"] * (exit_px - inv["entry_px"]) - fees) / (inv["qty"] * inv["entry_px"])
        h = [x for x in self.hist.get(inst, []) if ts - x[0] <= self.WINDOW] + [(ts, ts - inv["entry_ts"], net)]
        self.hist[inst] = h
        self.ledger.kv_set(f"{self.name}.hist", self.hist)


class MarketMakerV13HL(MarketMakerV13):
    """La v13 en papel en Hyperliquid (24-12-2026, ideas mm-hyperliquid y mm-v13-papel).

    La revisión del medidor de spreads pasó el 24-12 (14 monedas con ≥ 9 pb el 30 % del tiempo), pero en muchas el
    spread es un solo salto de precio y no se puede cotizar por dentro; con hueco de ≥ 12 pb dejando un salto a cada
    lado: XTEN y PURR (62 % del tiempo), RESOLV (51 %), MNT (30 %), CASHCAT (20 %), INIT (15 %). Comisiones del nivel
    base: 0,015 % maker y 0,045 % taker. Sin funding simulado; tras un reinicio no se reconcilia el hueco (velas de OKX).
    """

    name = "market_maker_v13_hl"
    TITLE = "🔁 Microtransacciones v13 en Hyperliquid"
    SUBTITLE = "La v13 en los perpetuos de cripto de Hyperliquid: 0,015 % maker · 0,045 % taker, ≥ 1 M$/día"
    DEFAULT_CFG = V13_HL_CFG


class MarketMakerV16HL(MarketMakerV16):
    """La v16 en papel en Hyperliquid (28-12-2026, idea mm-v16-hl; decisión del usuario el 28-12).

    Propuesta del investigador: en OKX la v14-v21 operan poco (una o dos monedas cumplen la regla), mientras que la v13 de
    Hyperliquid hizo 87 operaciones del 26 al 28-12. Misma regla que la v16 (aparcar el golpe hasta 7 días, stop al 40 %,
    tope de 1/3 por moneda) sobre la configuración y el escáner de la v13 de Hyperliquid. Como en la v13 de Hyperliquid:
    sin funding simulado (con hasta 7 días dentro puede pesar más: medir con `research/mm_hl_funding.py`) y sin reconciliar
    el hueco tras un reinicio.
    """

    name = "market_maker_v16_hl"
    TITLE = "🔁 Microtransacciones v16 en Hyperliquid"
    SUBTITLE = "La v16 en los perpetuos de cripto de Hyperliquid: aparcar el golpe hasta 7 días, stop al 40 %, tope 1/3"
    DEFAULT_CFG = replace(V13_HL_CFG, stop_bp=4000.0, max_hold_secs=7 * 86400.0, lot_cap_frac=1 / 3)


class MarketMakerV16XPerp(MarketMakerV16):
    """La v16 en papel en las X-Perps de OKX Europe (29-12-2026, idea mm-v16-xperps; decisión del usuario el 29-12).

    Desde España la vía regulada para operar perpetuos es OKX Europe (MiFID II, CNMV 5024), con sus X-Perps. La v10_xp
    perdió −20 % en 8 días, pero era la v10. Misma regla que la v16, sin tocar nada; cambia dónde: libros y operaciones de
    las X-Perps (WebSocket de eea.okx.com), el escáner de X-Perps (volumen ≥ 0,5 M$/día, como tenía la v10_xp: con los
    5 M$ de OKX global casi ninguna X-Perp cumpliría) y las comisiones de X-Perps (0,02 % maker, 0,05 % taker). Sin funding
    simulado (cada 8 h en las X-Perps), como la v16 en OKX.
    """

    name = "market_maker_v16_xp"
    TITLE = "🔁 Microtransacciones v16 en X-Perps"
    SUBTITLE = "La v16 en las X-Perps de OKX Europe (MiFID II, CNMV 5024): aparcar el golpe hasta 7 días, stop al 40 %, tope 1/3"
    DEFAULT_CFG = replace(MarketMakerV16.DEFAULT_CFG, min_volume_usd=XPERP_CFG.min_volume_usd)


class ScannerTopN:
    """El mismo escáner con hasta `n` monedas a la vez (1-1-2027, idea mm-xp-6-monedas, petición del usuario): mismo filtro y mismo
    orden por volumen que `base`, sin pedir nada al exchange (usa su última pasada, con las monedas excluidas ya fuera)."""

    def __init__(self, base, n: int):
        self.base, self.n = base, n

    @property
    def selected(self) -> list[str]:
        return [r["inst"] for r in self.base.last[: self.n]]

    def summary(self) -> dict:
        return {**self.base.summary(), "selected": self.selected}

    def __getattr__(self, k):  # specs, last_tickers, candidates… los del escáner de base
        return getattr(self.base, k)


class MarketMakerV16XPerp6(MarketMakerV16XPerp):
    """La v16_xp con hasta 6 monedas a la vez en vez de 3 (1-1-2027, idea mm-xp-6-monedas, petición del usuario: «probar si operar
    con más monedas a la vez con micro se puede»). En las X-Perps pasan el filtro 4,1 monedas de media por pasada (en el mercado del
    simulador, 0,31: por eso allí 6 monedas no cambiaba nada, §168). Todo lo demás igual: el lote sigue siendo el capital entre las
    monedas activas (con 6, 1/6 cada una) y el tope de 1/3 por moneda. Se le pasa un ScannerTopN(escáner de X-Perps, 6)."""

    name = "market_maker_v16_xp6"
    TITLE = "🔁 Microtransacciones v16 en X-Perps con 6 monedas"
    SUBTITLE = "La v16_xp con hasta 6 monedas a la vez (lote = capital entre las activas, tope 1/3): ¿más monedas, más ganancia?"
    DEFAULT_CFG = replace(MarketMakerV16XPerp.DEFAULT_CFG, max_instruments=6)


class MarketMakerV23XPerp(MarketMakerV23):
    """La v23 (la v16 con seguro contra desplomes) en las X-Perps de OKX Europe (1-1-2027, idea mm-v23-xp, petición del usuario).
    En OKX global la v13-v23 llevaban desde las 10:29 sin ninguna moneda que cumpliera la regla (≥ 12 pb y ≥ 5 M$/día), así que la
    v23 casi no juntaba datos para su revisión del 29-01. Aquí opera donde opera el dinero real: mismo escáner de X-Perps
    (≥ 0,5 M$/día), mismas comisiones y la misma regla que la v16_xp; lo único distinto es el seguro de la v23."""

    name = "market_maker_v23_xp"
    TITLE = "🔁 Microtransacciones v23 en X-Perps"
    SUBTITLE = "La v16_xp con el seguro de la v23: si está comprada y la moneda cae un 5 % en un minuto, cierra a los 5 minutos"
    DEFAULT_CFG = MarketMakerV16XPerp.DEFAULT_CFG


# --- Gemelas de las flaquezas vistas en el real (02-01-2027, petición del usuario: «Medida y tres gemelas») -----------------
# En ~19 h de dinero real: 103 operaciones, 92 % ganadas, +2,50 $ cerrados, pero 5 compras abiertas a la vez (~90 $ de 100) con
# −7,38 $ en un mercado que caía y 317 órdenes sin saldo. Cada gemela es la v16_xp (mismo escáner, capital de papel y reglas) con
# UN solo cambio, fijado antes de arrancar (ROADMAP, «Flaquezas de la micro vistas en el real»; ideas mm-xp-tope-lado,
# mm-xp-pausa-btc y mm-xp-aguantar-propio). El real no se toca: sigue con la v16 hasta que el usuario decida.

BTC_INST = "BTC-USDT-SWAP"  # precio de BTC: el perpetuo de OKX global, siempre suscrito por el bot (las X-Perps no tienen BTC)


class _BtcWatch:
    """Precio de BTC para las gemelas. `btc_source()` da el precio medio de BTC ahora (o None). Se guarda el primer precio visto
    en cada minuto de la última hora y poco más; tras un reinicio, hasta que pase una hora no hay «BTC en la última hora»."""

    def __init__(self, *a, btc_source=None, **kw):
        super().__init__(*a, **kw)
        self.btc_source = btc_source or (lambda: None)
        self.btc_hist: dict[int, float] = {}
        self.btc_now: float | None = None

    def _btc_note(self, now: float) -> None:
        try:
            px = self.btc_source()
        except Exception:  # noqa: BLE001 — sin precio de BTC la gemela se porta como la v16_xp
            px = None
        self.btc_now = px if px and px > 0 else None
        if self.btc_now is None:
            return
        m = int(now // 60)
        self.btc_hist.setdefault(m, self.btc_now)
        for k in [k for k in self.btc_hist if k < m - 70]:
            del self.btc_hist[k]

    def btc_ret_1h(self, now: float) -> float | None:
        """Cambio de BTC en la última hora (ahora frente al minuto de hace 60, ±2 min); None si no se sabe."""
        if self.btc_now is None:
            return None
        m = int(now // 60) - 60
        p0 = next((self.btc_hist[k] for k in (m, m - 1, m + 1, m - 2, m + 2) if k in self.btc_hist), None)
        return self.btc_now / p0 - 1 if p0 else None

    def tick(self, now: float) -> None:
        self._btc_note(now)
        super().tick(now)


class MarketMakerV16XPerpLado(MarketMakerV16XPerp):
    """Flaqueza 1: todo del mismo lado. La v16_xp, pero nunca más de SIDE_CAP (la mitad) del capital en compras abiertas a la vez,
    ni en ventas. Si la entrada nueva no cabe entera, se pone lo que cabe; si cabe menos de un cuarto del lote, esa orden no se pone.
    Cuenta las posiciones abiertas, como el lote de la v16 (dos entradas pendientes del mismo lado podrían llenarse a la vez)."""

    name = "market_maker_v16_xp_lado"
    TITLE = "🔁 Microtransacciones v16 en X-Perps con tope por lado"
    SUBTITLE = "La v16_xp sin pasar nunca de la mitad del capital en compras (o en ventas) abiertas a la vez"
    SIDE_CAP = 0.5
    MIN_PART = 0.25

    def _side_room_usd(self, side: str) -> float:
        prices = self.prices()
        if not all(i in prices for i in self.account.positions):
            return 0.0  # sin precio de lo abierto no se sabe cuánto hay: no abre más de ningún lado
        base = max(self.account.equity(prices), 0.0) * self.cfg.lot_fraction
        sign = 1 if side == "buy" else -1
        used = sum(abs(q) * prices[i] for i, q in self.account.positions.items() if q * sign > 0)
        return base * self.SIDE_CAP - used

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        super()._quote_flat(inst, q, orders, now)
        for side in ("buy", "sell"):
            o = orders.get(side)
            if o is None or q.mid <= 0:
                continue
            fit = max(self._side_room_usd(side), 0.0) / q.mid
            if fit < self.MIN_PART * o.qty:
                orders.pop(side)
                self._count(f"lado.sin_sitio_secs.{side}")
            elif fit < o.qty:
                o.qty = fit
                self._count(f"lado.recortada_secs.{side}")


class MarketMakerV16XPerpBTC(_BtcWatch, MarketMakerV16XPerp):
    """Flaqueza 2: compra en plena caída del mercado. La v16_xp, pero sin poner compras nuevas mientras BTC vaya BTC_DROP (−2 %) o
    peor en la última hora (la variante C de mm-exposicion-btc, RESULTS §228). Las ventas y lo ya abierto, igual que la v16_xp.
    Sin precio de BTC de hace una hora (p. ej. tras un reinicio), se porta como la v16_xp y lo cuenta."""

    name = "market_maker_v16_xp_btc"
    TITLE = "🔁 Microtransacciones v16 en X-Perps con pausa si BTC cae"
    SUBTITLE = "La v16_xp sin comprar mientras BTC baje un 2 % o más en la última hora"
    BTC_DROP = -0.02

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        super()._quote_flat(inst, q, orders, now)
        if "buy" not in orders:
            return
        r = self.btc_ret_1h(now)
        if r is None:
            self._count("btc.sin_datos_secs")
        elif r <= self.BTC_DROP:
            orders.pop("buy")
            self._count("btc.pausa_compra_secs")


class MarketMakerV16XPerpPropio(_BtcWatch, MarketMakerV16XPerp):
    """Flaqueza 4: aguantar sin mirar por qué cae. La v16_xp, pero si una posición va OWN_MIN (3 %) o más en contra desde la entrada,
    BTC se ha movido BTC_MIN (1,5 %) o más en el mismo sentido desde la entrada y BTC explica al menos MKT_SHARE (la mitad) del
    movimiento (con beta 1), se cierra a mercado: la parte que va con todo el mercado suele seguir, la propia de la moneda suele
    volver (docs/direccion_aparcadas.md; Baldi-Lanfranchi, Collin-Dufresne y Daniel 2026). Si es sobre todo propia, se aguanta como
    la v16_xp. Vale para compras y ventas. Las posiciones abiertas antes de arrancar (sin precio de BTC de entrada), como la v16_xp."""

    name = "market_maker_v16_xp_propio"
    TITLE = "🔁 Microtransacciones v16 en X-Perps que solo aguanta lo propio"
    SUBTITLE = "La v16_xp que cierra si la caída viene sobre todo de BTC y aguanta si es de la propia moneda"
    OWN_MIN = 0.03
    BTC_MIN = 0.015
    MKT_SHARE = 0.5

    def on_entry(self, inst: str, sign: int, ts: float) -> None:
        inv = self.inv.get(inst)
        if inv is not None and self.btc_now:
            inv["btc0"] = self.btc_now

    def _manage_inventory(self, inst: str, q, pos: float, orders: dict, now: float) -> None:
        inv = self.inv.get(inst)
        if inv is not None and inv.get("btc0") and self.btc_now and inv.get("entry_px", 0) > 0:
            s = 1 if pos > 0 else -1
            rc = s * (q.mid / inv["entry_px"] - 1)    # < 0: la moneda va en contra
            rb = s * (self.btc_now / inv["btc0"] - 1)  # < 0: BTC va en contra de nuestra posición
            if rc <= -self.OWN_MIN and rb <= -self.BTC_MIN and rb / rc >= self.MKT_SHARE:
                self._taker_close(inst, q, now, "mercado")
                return
        super()._manage_inventory(inst, q, pos, orders, now)


class MarketMakerV16XPerpLibro(MarketMakerV16XPerp):
    """Entrada con el libro en contra (idea mm-entrada-libro, RESULTS §233; usuario 02-01-2027: «si nos la cuelan un poco al principio
    ya es algo malo»). La v16_xp, pero sin orden de compra mientras el primer nivel del libro esté casi vacío de compradores frente a
    vendedores ((bid_sz − ask_sz)/(bid_sz + ask_sz) ≤ −IMB_MIN), ni de venta en el caso contrario. En 418 entradas, las que entraron
    así iban −31,8 pb a los 60 s cerrando a mercado, frente a −13,2 pb el resto. El umbral (el quinto peor) salió de esos datos: solo
    cuentan los días nuevos. Lo ya abierto, igual que la v16_xp."""

    name = "market_maker_v16_xp_libro"
    TITLE = "🔁 Microtransacciones v16 en X-Perps sin entrar con el libro en contra"
    SUBTITLE = "La v16_xp que no compra si casi no hay compradores en el primer nivel del libro (ni vende en el caso contrario)"
    IMB_MIN = 0.945

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        super()._quote_flat(inst, q, orders, now)
        tot = (q.bid_sz or 0.0) + (q.ask_sz or 0.0)
        if tot <= 0:
            self._count("libro.sin_tamano_secs")
            return
        imb = (q.bid_sz - q.ask_sz) / tot
        for side, bad in (("buy", imb <= -self.IMB_MIN), ("sell", imb >= self.IMB_MIN)):
            if bad and orders.pop(side, None) is not None:
                self._count(f"libro.quitada_secs.{side}")


class MarketMakerV16XPerpCorte(MarketMakerV16XPerp):
    """Corte temprano (usuario, 02-01-2027, tras §231-§232: «16 de 99 … sería calculable»). La v16_xp, pero a los CUT_SECS (60 s) de
    entrar mira una sola vez cuánto daría cerrar a mercado (bid si está comprada, ask si está vendida): si es CUT_BP (25 pb) o peor,
    cierra a mercado. Si no, sigue como la v16_xp. En las 112 entradas del real ese corte habría dado +2,47 $, pero en las micros de papel
    salió mezclado (de −1,62 a +1,97 $): empate, a papel. El umbral se eligió mirando esos datos: solo cuentan los días nuevos."""

    name = "market_maker_v16_xp_corte"
    TITLE = "🔁 Microtransacciones v16 en X-Perps con corte al minuto"
    SUBTITLE = "La v16_xp que cierra a mercado si al minuto de entrar ya va 25 pb o más en contra"
    CUT_SECS = 60.0
    CUT_BP = 25.0

    def _manage_inventory(self, inst: str, q, pos: float, orders: dict, now: float) -> None:
        inv = self.inv.get(inst)
        if inv is not None and not inv.get("corte_visto") and now - inv["entry_ts"] >= self.CUT_SECS and inv.get("entry_px", 0) > 0:
            inv["corte_visto"] = True
            self._dirty = True
            out_px = q.bid if pos > 0 else q.ask
            r_bp = (1 if pos > 0 else -1) * (out_px / inv["entry_px"] - 1) * 1e4
            if r_bp <= -self.CUT_BP:
                self._taker_close(inst, q, now, "corte60")
                return
        super()._manage_inventory(inst, q, pos, orders, now)


SPOT_CFG = XPERP_CFG
SPOT_QUOTES = ("USDT", "USDC")



class MarketMakerV16XPerpEspejo(MarketMakerV16XPerp):
    """El espejo en papel de la v16 con dinero real (petición del usuario 1-1-2027): mismo capital (50 $), mismo escáner y
    misma regla, para comparar papel y real día a día."""

    name = "market_maker_v16_xp_espejo"
    TITLE = "🔁 Microtransacciones v16 en X-Perps (espejo en papel del dinero real)"
    SUBTITLE = "La v16_xp en papel con el mismo capital que la de dinero real: lo que debería pasar, para compararlo con lo que pasa"

class SpotScanner(SpreadScanner):
    """La regla del gemelo de X-Perps aplicada al contado de OKX Europe (pares en USDT/USDC, ≥ 0,5 M$/día)."""

    KEY = "market_maker_v10_spot.scanner"

    def __init__(self, ledger: Ledger, cfg: MMv2Config = SPOT_CFG):
        super().__init__(ledger, cfg)

    async def scan(self, rest, now: float) -> list[str]:
        """`rest` es un OkxRest apuntando a eea.okx.com. En contado el tamaño va en monedas (ct = 1)."""
        if now - self.specs_ts > 3600 or not self.specs:
            data = await rest.get("/api/v5/public/instruments", {"instType": "SPOT"})
            self.specs = {d["instId"]: {"ct": 1.0, "tick": float(d["tickSz"])} for d in data
                          if d.get("state") == "live" and d.get("quoteCcy") in SPOT_QUOTES}
            self.specs_ts = now
        out = []
        for d in await rest.get("/api/v5/market/tickers", {"instType": "SPOT"}):
            if d.get("instId") not in self.specs:
                continue
            try:  # en contado volCcy24h ya va en la moneda de cotización (USDT/USDC)
                out.append({"inst": d["instId"], "bid": float(d["bidPx"]), "ask": float(d["askPx"]),
                            "vol_usd": float(d["volCcy24h"])})
            except (KeyError, TypeError, ValueError):
                continue
        return self.evaluate(out, now)


class MarketMakerV16Spot(MarketMakerV16):
    """La v16 en papel en el contado de OKX Europe (30-12-2026, decisión del usuario; sustituye a la v10 de contado).

    Misma regla que la v16 (aparcar el golpe hasta 7 días, stop al 40 %, tope de 1/3 por moneda) con lo que impone el contado: solo se
    compra para abrir (no se puede vender lo que no se tiene), y el objetivo de venta es el mismo que tendría la v16 (un tick por dentro
    del ask al entrar, nunca menos que cubrir 2,5 veces la comisión maker). Libros y operaciones reales de eea.okx.com, escáner de
    contado (≥ 0,5 M$/día, como el de X-Perps) y las comisiones reales del contado de la cuenta (0,08/0,10 %, §178). Ojo: la v10 de
    contado pagó 18 $ de comisiones de sus 20 $ de pérdida (research/archivo/market_maker_v10_spot.json).
    """

    name = "market_maker_v16_spot"
    TITLE = "🔁 Microtransacciones v16 en contado"
    SUBTITLE = "La v16 en el contado de OKX Europe (MiCA): solo compra para abrir · comisiones de contado 0,08/0,10 %"
    DEFAULT_CFG = replace(MarketMakerV16.DEFAULT_CFG, min_volume_usd=SPOT_CFG.min_volume_usd)

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.account.allow_short = False
        self.ref_sell: dict[str, float] = {}

    def _quote_flat(self, inst: str, q, orders: dict, now: float) -> None:
        super()._quote_flat(inst, q, orders, now)
        o = orders.pop("sell", None)  # en contado no se abre vendiendo: se guarda el precio como objetivo
        if o is not None:
            self.ref_sell[inst] = o.px

    def _fill(self, inst: str, o: MMOrder, ts: float, qty: float | None = None) -> None:
        if (o.side == "buy" and self.account.positions.get(inst, 0.0) == 0 and inst in self.ref_sell
                and "sell" not in self.orders.get(inst, {})):
            # la v16 usa la otra orden como objetivo de cierre: se pone (sin cantidad) solo para ese cálculo
            self.orders.setdefault(inst, {})["sell"] = MMOrder("sell", self.ref_sell[inst], 0.0, ts, queue=0.0)
        super()._fill(inst, o, ts, qty)


class KrakenScanner(SpreadScanner):
    """La regla del gemelo de X-Perps aplicada a los perpetuos de Kraken (idea mm-v10-kraken): ≥ 0,5 M$/día."""

    KEY = "market_maker_v10_kr.scanner"

    def __init__(self, ledger: Ledger, cfg: MMv2Config = XPERP_CFG):
        super().__init__(ledger, cfg)

    async def scan(self, rest, now: float) -> list[str]:
        """`rest` es un KrakenRest."""
        if now - self.specs_ts > 3600 or not self.specs:
            self.specs = await rest.perp_specs()
            self.specs_ts = now
        return self.evaluate(await rest.perp_tickers(), now)


class MarketMakerV16Kraken(MarketMakerV16):
    """La v16 en papel en los perpetuos de Kraken (30-12-2026, decisión del usuario; sustituye a la v10 de Kraken).

    Misma regla que la v16, sin tocar nada; cambia dónde: libros y operaciones reales de los perpetuos de Kraken (WebSocket público),
    su escáner (≥ 0,5 M$/día, como el de X-Perps) y las comisiones de Kraken Pro/API de nivel base (0,02 % maker, 0,05 % taker). Kraken es
    la segunda vía regulada para perpetuos desde España (MiFID II, CNMV 4474; §183). Sin funding simulado y sin reconciliar el hueco tras
    un reinicio (otra API de velas), como la v10 de Kraken.
    """

    name = "market_maker_v16_kr"
    TITLE = "🔁 Microtransacciones v16 en Kraken"
    SUBTITLE = "La v16 en los perpetuos de Kraken (MiFID II, CNMV 4474): aparcar el golpe hasta 7 días, stop al 40 %, tope 1/3"
    DEFAULT_CFG = replace(MarketMakerV16.DEFAULT_CFG, min_volume_usd=XPERP_CFG.min_volume_usd)


LIGHTER_CFG = replace(MarketMakerV16.DEFAULT_CFG, min_volume_usd=XPERP_CFG.min_volume_usd)


class LighterScanner(SpreadScanner):
    """La regla de la v16 en los perpetuos de Lighter (≥ 0,5 M$/día, como Kraken y X-Perps). Los precios llegan por el WebSocket
    de Lighter (`edge_lab/lighter.py`): su REST no tiene un listado de precios de todos los mercados y admite 60 peticiones por minuto."""

    KEY = "market_maker_v16_lt.scanner"

    def __init__(self, ledger: Ledger, cfg: MMv2Config = LIGHTER_CFG):
        super().__init__(ledger, cfg)

    async def scan(self, feed, now: float) -> list[str]:
        """`feed` es un lighter.LighterFeed."""
        if now - self.specs_ts > 3600 or not self.specs:
            self.specs = await feed.perp_specs()
            self.specs_ts = now
        self.last_tickers = await feed.perp_tickers(now)
        return self.evaluate(self.last_tickers, now)


class MarketMakerV16Lighter(MarketMakerV16):
    """La v16 en papel en Lighter (31-12-2026, petición del usuario; ideas mm-lighter-cero y lighter-coste-cero, RESULTS §213).

    Misma regla que la v16, sin tocar nada; cambia dónde: libros y operaciones reales de Lighter (WebSocket público), su escáner
    (≥ 0,5 M$/día) y sus comisiones: 0 % maker y 0 % taker en la cuenta estándar. Dos diferencias de Lighter que se simulan:
    - la cuenta estándar retrasa 300 ms las cancelaciones y los cambios de orden (y las órdenes taker): la latencia de las órdenes
      pasa de 0,11 s a 0,41 s (una orden retirada puede llenarse 0,41 s más, y una nueva no vale hasta 0,41 s después);
    - funding de cada hora con la estimación que publica Lighter para la hora en curso (las de Kraken y Hyperliquid no lo llevan).
    Sin reconciliar el hueco tras un reinicio (otra API de velas), como la de Kraken.
    """

    name = "market_maker_v16_lt"
    TITLE = "🔁 Microtransacciones v16 en Lighter"
    SUBTITLE = "La v16 en los perpetuos de Lighter (DEX, comisión 0): aparcar el golpe hasta 7 días, stop al 40 %, tope 1/3"
    DEFAULT_CFG = LIGHTER_CFG
    ORDER_LATENCY = 0.41
