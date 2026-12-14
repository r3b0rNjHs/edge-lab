"""Experimento de proveedor de liquidez (LP) en Uniswap v3, simulado sobre un fondo real.

Fondo: WETH/USDC 0,05 % en la red Base (la de Coinbase, con costes de transacción de céntimos). El laboratorio lee
cada 30 s de la propia blockchain el precio del fondo y cuántas comisiones han cobrado sus proveedores por cada
unidad de liquidez (feeGrowthGlobal). Con eso calcula exactamente lo que habría cobrado nuestra posición,
sin necesidad de poner dinero.

Se eligió este fondo midiendo en directo (14-12-2026): el WETH/USDC 0,3 % de Uniswap en Base, que las webs de
estadísticas daban como el más rentable, no tuvo ni una compraventa en 5 minutos; el 0,05 % sí tiene actividad.

Cómo se gana y cómo se pierde:

- Se gana una parte de la comisión (0,05 %) de cada compraventa que pasa por el fondo mientras el precio está
  dentro de nuestro rango.
- Se pierde por la "pérdida impermanente": el fondo te va vendiendo la moneda que sube y comprando la que baja.
  Cuanto más estrecho el rango, más comisiones y más pérdida impermanente.
- Costes: comisión de la red por cada transacción (se suponen 0,10 $, varias veces lo habitual en Base) y la
  comisión del fondo al cambiar USDC por ETH al abrir o recolocar la posición.

Variantes:

- **Sin cubrir**: la posición tiene ~50 % de ETH, así que también gana o pierde con su precio. Se compara con
  haber guardado esa misma mezcla (HODL).
- **Cubierta**: abre además un corto en el perpetuo ETH de OKX del mismo tamaño que el ETH de la posición, para
  quedarse solo con las comisiones. Paga comisión de taker y funding por el corto.

Simulación conservadora: solo se cuentan las comisiones de un intervalo si el precio estaba dentro del rango al
principio y al final de él; si sale del rango durante 1 h seguida, se recoloca centrado en el precio actual
pagando todos los costes.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Callable

from ..chain import PoolState
from ..ledger import Ledger
from ..market import MarketState
from ..metrics import max_drawdown
from .common import FundingSettler, utc_day

log = logging.getLogger(__name__)

POOL_LABEL = "WETH-USDC (Base)"
MIN_DAYS = 60
HEDGED_MAX_DD = -0.10
Q128 = 2**128


# --- matemáticas de Uniswap v3 (unidades humanas: ETH, USDC, precio USDC/ETH) ----------------------
def amounts(L: float, p: float, pa: float, pb: float) -> tuple[float, float]:
    """Cantidad de ETH (x) y USDC (y) de una posición de liquidez L en el rango [pa, pb] al precio p."""
    sp, sa, sb = math.sqrt(p), math.sqrt(pa), math.sqrt(pb)
    if p <= pa:
        return L * (1 / sa - 1 / sb), 0.0
    if p >= pb:
        return 0.0, L * (sb - sa)
    return L * (1 / sp - 1 / sb), L * (sp - sa)


def liquidity_for_value(value: float, p: float, pa: float, pb: float) -> float:
    x1, y1 = amounts(1.0, p, pa, pb)
    return value / (x1 * p + y1)


def raw_liquidity(L: float, dec0: int = 18, dec1: int = 6) -> float:
    """Liquidez en las unidades del contrato (para multiplicar por feeGrowth)."""
    return L * math.sqrt(10 ** dec0 * 10 ** dec1)


def fees_from_growth(L: float, dfg0: int, dfg1: int, dec0: int = 18, dec1: int = 6) -> tuple[float, float]:
    Lr = raw_liquidity(L, dec0, dec1)
    return Lr * dfg0 / Q128 / 10 ** dec0, Lr * dfg1 / Q128 / 10 ** dec1


@dataclass(frozen=True)
class LPConfig:
    name: str
    title: str
    width: float  # rango [p/(1+w), p·(1+w)]
    hedge: bool = False
    lp_fraction: float = 1.0  # parte del capital en el fondo (el resto, margen del corto)
    fee_tier: float = 0.0005
    gas_usd: float = 0.10
    rebalance_after: float = 3600.0
    hedge_inst: str = "ETH-USDT-SWAP"
    hedge_band: float = 0.10
    hedge_min_usd: float = 2.0
    dec0: int = 18
    dec1: int = 6


class LiquidityStrategy:
    def __init__(self, ledger: Ledger, market: MarketState, capital: float, cfg: LPConfig, taker_fee: float = 0.0005,
                 notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.market = market
        self.cfg = cfg
        self.name = cfg.name
        self.taker_fee = taker_fee
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(cfg.name, capital)
        self.account.allow_short = True
        self.funding = FundingSettler(ledger, market, self.account, cfg.name)
        self.st: dict = ledger.kv_get(f"{cfg.name}.state", {}) or {}
        self.st.setdefault("pos", None)
        self.st.setdefault("last", None)
        self.st.setdefault("out_since", None)
        self.st.setdefault("hodl", None)
        self.st.setdefault("totals", {"fees_usd": 0.0, "gas": 0.0, "swap_fees": 0.0, "secs_in": 0.0, "secs": 0.0,
                                      "rebalances": 0})
        self.price: float | None = (self.st["last"] or {}).get("price")

    # --- utilidades ------------------------------------------------------------
    def _save(self) -> None:
        self.ledger.kv_set(f"{self.name}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float, notify: bool = False, level: str = "info") -> None:
        log.info("[%s] %s", self.name, msg)
        self.ledger.event(level, self.name, msg, ts)
        if notify:
            self.notify(f"💧 {msg}")

    def _range(self, p: float) -> tuple[float, float]:
        return p / (1 + self.cfg.width), p * (1 + self.cfg.width)

    def lp_value(self, p: float | None = None) -> float:
        pos = self.st["pos"]
        p = p or self.price
        if not pos or not p:
            return 0.0
        x, y = amounts(pos["L"], p, pos["pa"], pos["pb"])
        return (x + pos["fees_eth"]) * p + y + pos["fees_usdc"]

    def lp_eth(self, p: float) -> float:
        pos = self.st["pos"]
        if not pos:
            return 0.0
        return amounts(pos["L"], p, pos["pa"], pos["pb"])[0] + pos["fees_eth"]

    def prices(self) -> dict[str, float]:
        out = {}
        for inst in self.account.positions:
            q = self.market.quote(inst)
            if q is not None:
                out[inst] = q.mid
            elif self.price:
                out[inst] = self.price
        return out

    def total_equity(self) -> float:
        return self.account.equity(self.prices()) + self.lp_value()

    # --- apertura y recolocación ---------------------------------------------------
    def _mint(self, budget: float, eth_have: float, p: float, now: float, txs: int) -> dict:
        """Coloca `budget` USD en el rango centrado en p. eth_have: ETH que ya se tiene (recolocación)."""
        pa, pb = self._range(p)
        costs = txs * self.cfg.gas_usd
        swap_fee = 0.0
        for _ in range(3):  # el coste del cambio depende de la posición y viceversa
            L = liquidity_for_value(budget - costs - swap_fee, p, pa, pb)
            x, _y = amounts(L, p, pa, pb)
            swap_fee = abs(x - eth_have) * p * self.cfg.fee_tier
        self.st["totals"]["gas"] += costs
        self.st["totals"]["swap_fees"] += swap_fee
        self.ledger.record_fill(self.name, POOL_LABEL, "buy" if x >= eth_have else "sell", abs(x - eth_have), p,
                                swap_fee + costs, "pool", now, note=f"{txs} transacciones")
        return {"L": L, "pa": pa, "pb": pb, "open_ts": now, "open_px": p, "open_value": budget,
                "fees_eth": 0.0, "fees_usdc": 0.0, "fees_usd": 0.0}

    def _open(self, p: float, now: float) -> None:
        budget = self.account.cash * self.cfg.lp_fraction
        self.account.cash -= budget
        pos = self._mint(budget, 0.0, p, now, txs=2)  # cambio + depósito
        self.st["pos"] = pos
        if self.st["hodl"] is None:
            # Referencia: la misma mezcla ETH/USDC con todo el dinero, sin los costes de la posición
            x, y = amounts(pos["L"], p, pos["pa"], pos["pb"])
            k = budget / (x * p + y)
            self.st["hodl"] = {"eth": x * k, "usdc": y * k + self.account.cash, "px": p}
        self._event(f"posición abierta: {budget:.2f} $ en {pos['pa']:.0f}-{pos['pb']:.0f} USDC/ETH", now)

    def _rebalance(self, p: float, now: float) -> None:
        old = self.st["pos"]
        value = self.lp_value(p)
        x_old, y_old = amounts(old["L"], p, old["pa"], old["pb"])
        price_only = x_old * p + y_old
        self.ledger.record_round_trip(
            strategy=self.name, inst=POOL_LABEL, day=utc_day(now), status="closed", entry_ts=old["open_ts"],
            entry_px=old["open_px"], exit_ts=now, exit_px=p, qty=old["L"], gross_ret=price_only / old["open_value"] - 1,
            net_ret=value / old["open_value"] - 1, fees=old["fees_usd"], ideal_ret=old["fees_usd"] / old["open_value"],
            note=f"rango {old['pa']:.0f}-{old['pb']:.0f}",
        )
        self.st["pos"] = self._mint(value, x_old + old["fees_eth"], p, now, txs=3)  # retirar, cambiar, depositar
        self.st["totals"]["rebalances"] += 1
        self.st["out_since"] = None
        self._event(f"recolocada en {self.st['pos']['pa']:.0f}-{self.st['pos']['pb']:.0f} (el precio salió del rango)",
                    now)

    # --- ciclo (cada lectura del fondo) ----------------------------------------------
    def on_pool(self, ps: PoolState, now: float) -> None:
        p = ps.price(self.cfg.dec0, self.cfg.dec1)
        if not (p > 0):
            return
        self.price = p
        pos, last, tot = self.st["pos"], self.st["last"], self.st["totals"]
        if pos is None:
            self._open(p, now)
            pos = self.st["pos"]
        else:
            in_now = pos["pa"] <= p <= pos["pb"]
            if last is not None and 0 < now - last["ts"] <= 300:
                dt = now - last["ts"]
                tot["secs"] += dt
                in_before = pos["pa"] <= last["price"] <= pos["pb"]
                if in_now and in_before:
                    tot["secs_in"] += dt
                    dfg0 = (ps.fee_growth0 - int(last["fg0"])) % 2**256
                    dfg1 = (ps.fee_growth1 - int(last["fg1"])) % 2**256
                    fe, fu = fees_from_growth(pos["L"], dfg0, dfg1, self.cfg.dec0, self.cfg.dec1)
                    pos["fees_eth"] += fe
                    pos["fees_usdc"] += fu
                    pos["fees_usd"] += fe * p + fu
                    tot["fees_usd"] += fe * p + fu
            if in_now:
                self.st["out_since"] = None
            else:
                self.st["out_since"] = self.st["out_since"] or now
                if now - self.st["out_since"] >= self.cfg.rebalance_after:
                    self._rebalance(p, now)
        # feeGrowth es uint256: se guarda como texto para no perder precisión en JSON
        self.st["last"] = {"ts": now, "price": p, "fg0": str(ps.fee_growth0), "fg1": str(ps.fee_growth1),
                           "block": ps.block}
        if self.cfg.hedge:
            self._hedge(p, now)
            self.funding.check(now)
        self._save()

    def _hedge(self, p: float, now: float) -> None:
        q = self.market.quote(self.cfg.hedge_inst, max_age=30, now=now)
        if q is None:
            return
        target = self.lp_eth(p)  # ETH que hay que tener en corto
        short = -self.account.positions.get(self.cfg.hedge_inst, 0.0)
        diff = target - short
        if abs(diff) * q.mid < self.cfg.hedge_min_usd or abs(diff) <= self.cfg.hedge_band * max(target, 1e-12):
            return
        side, px = ("sell", q.bid) if diff > 0 else ("buy", q.ask)
        fee = self.account.apply_fill(side, self.cfg.hedge_inst, abs(diff), px, self.taker_fee)
        self.ledger.record_fill(self.name, self.cfg.hedge_inst, side, abs(diff), px, fee, "taker", now, note="cobertura")

    # --- panel ------------------------------------------------------------------------
    def summary(self, now: float) -> dict:
        tot, pos, hodl = self.st["totals"], self.st["pos"], self.st["hodl"]
        p = self.price
        equity = self.total_equity()
        start = self.account.start_capital
        hodl_value = hodl["eth"] * p + hodl["usdc"] if hodl and p else None
        created = self.ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (self.name,)).fetchone()
        days = (now - float(created["created_ts"])) / 86400 if created else 0.0
        hedge_fees = sum(f["fee"] for f in self.ledger.fills(self.name, 100000) if f["inst"] == self.cfg.hedge_inst)
        dd = max_drawdown([v for _, v in self.ledger.equity_series(self.name)] + [equity])
        x = self.lp_eth(p) if p else 0.0
        out = {
            "title": self.cfg.title,
            "subtitle": f"Uniswap v3 · {POOL_LABEL} {self.cfg.fee_tier:.2%} · rango ±{self.cfg.width:.0%}"
                        + (" · corto en OKX para quitar el riesgo de precio" if self.cfg.hedge else " · sin cubrir"),
            "equity": equity,
            "return": equity / start - 1,
            "price": p,
            "range": [pos["pa"], pos["pb"]] if pos else None,
            "in_range": bool(pos and p and pos["pa"] <= p <= pos["pb"]),
            "time_in_range": tot["secs_in"] / tot["secs"] if tot["secs"] else None,
            "fees_earned": tot["fees_usd"],
            "fee_apr": (tot["fees_usd"] / start) / (tot["secs"] / (365 * 86400)) if tot["secs"] > 3600 else None,
            "costs": {"gas": tot["gas"], "swaps": tot["swap_fees"], "hedge": hedge_fees},
            "rebalances": tot["rebalances"],
            "hodl_value": hodl_value,
            "vs_hodl": equity - hodl_value if hodl_value is not None else None,
            "eth_exposure": x - (-self.account.positions.get(self.cfg.hedge_inst, 0.0)),
            "round_trips": self.ledger.round_trips(self.name, 20),
        }
        crit = [{"label": f"≥ {MIN_DAYS} días funcionando", "ok": days >= MIN_DAYS, "value": round(days, 1)},
                {"label": "Gana después de todos los costes", "ok": days >= 1 and equity > start,
                 "value": equity / start - 1}]
        if self.cfg.hedge:
            crit.append({"label": f"Peor caída ≥ {HEDGED_MAX_DD:.0%} (el riesgo de precio está cubierto)",
                         "ok": dd >= HEDGED_MAX_DD, "value": dd})
        else:
            crit.append({"label": "Mejor que guardar la misma mezcla ETH/USDC (comisiones > pérdida impermanente)",
                         "ok": out["vs_hodl"] is not None and out["vs_hodl"] > 0,
                         "value": out["vs_hodl"] / start if out["vs_hodl"] is not None else None})
        out["criteria"] = crit
        return out


VARIANTS = (
    LPConfig(name="lp_wide", title="💧 Liquidez ±20 % (sin cubrir)", width=0.20),
    LPConfig(name="lp_hedged", title="💧 Liquidez ±10 % cubierta", width=0.10, hedge=True, lp_fraction=0.75),
)
