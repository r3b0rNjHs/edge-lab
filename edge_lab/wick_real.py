"""Cazar mechas con órdenes de verdad en las X-Perps de OKX Europe (31-12-2026, petición del usuario; `docs/mechas_real.md`).

**El real se ajusta al papel** (decisión del usuario, 29-12): `cazar_mechas_xp_real` decide con la regla de `cazar_mechas_xp` (las mismas
velas cerradas de 1 min, el mismo −3 %, el mismo 10 % del capital, el mismo tope de 1× entre todas y la misma venta a los 60 min). Solo cambia
quién ejecuta:

1. Al cerrar cada minuto, la estrategia quiere en cada moneda una compra post_only («solo maker») a −3 % del cierre. El puente de las micro
   (`OkxMMBridge`, ya ensayado en la cuenta de prueba, §184) la pone o la mueve con un solo mensaje (amend). Si OKX la rechaza porque cruzaría
   (el precio ya está por debajo), no se compra: igual que la regla, que pide que el precio *atraviese* el límite.
2. Los llenados llegan de OKX. Un llenado a medias abre la posición y lo que falta sigue puesto hasta el cierre del minuto (como en papel,
   donde el minuto entero cuenta); después se quita.
3. Al cerrar el minuto 60 se vende a mercado con reduceOnly; si no llega el llenado en 15 s, se vuelve a mandar.

Diferencias que no se pueden quitar: la orden se mueve ~3 s después de cerrar cada minuto (lo que tarda la vela en estar cerrada), y la
venta es al precio de verdad, no al cierre menos 0,02 %.

Frenos del puente: `data/PARAR`, cancel-all-after por etiqueta («mh», 30 s), cuadre de posiciones con OKX cada 30 s (solo en sus 11 monedas),
1× y margen aislado, saldo en USDC, mantenimiento de OKX, tope por orden (contra un fallo, 1,2 × el 10 % del capital). En real, solo con
`cazar_mechas_xp` aprobada por el director y `EDGE_MECHAS_REAL_MODE` en real (por defecto off). Las monedas que use la v16 de verdad se
saltan (una sola posición por contrato en OKX).
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Callable

from .mm_real import CLOSE_RETRY, HOST, OkxMMBridge
from .strategies.common import utc_day
from .strategies.market_maker_v2 import MMOrder
from .strategies.wick_hunter import HOLD_MIN, K, WickHunterXPerp

log = logging.getLogger(__name__)

ORDER_TTL = 90  # s: una compra cuyo cierre de referencia tiene más de 90 s no se deja puesta (velas que no llegan)


class WickHunterXPerpReal(WickHunterXPerp):
    """cazar_mechas_xp con órdenes de verdad (ver el docstring del módulo)."""

    NAME = "cazar_mechas_xp_real"
    TITLE = "Cazar mechas en X-Perps (prueba)"
    name = NAME  # lo que lee el puente

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.orders: dict[str, dict[str, MMOrder]] = {}  # lo que la estrategia quiere puesto en OKX (lo lee el puente)
        self.closing: dict[str, tuple[float, str]] = {}  # inst → (cuándo se mandó la venta a mercado, motivo)
        self.bridge: OkxMMBridge | None = None

    # --- lo que en papel simula el llenado ---
    def process(self, coin: str, ts: int, low: float, close: float, now: float) -> str | None:
        """Una vela de 1 min cerrada: decide la venta de los 60 min y la compra que queda puesta durante el minuto siguiente."""
        self.st["prev"][coin] = [ts, close]
        self.st["last"][coin] = close
        inst = self.inst(coin)
        op = self.st["open"].get(coin)
        if op or self.account.positions.get(inst):
            self.orders.pop(inst, None)  # lo que faltara de una compra a medias, fuera
            if op is None:  # posición sin registro (p. ej. un llenado tras un corte): se vende
                return self._sell(coin, now, "sin registro")
            if ts >= op["exit_ts"]:
                return self._sell(coin, now, "60 min")
            return None
        return self._quote_buy(coin, ts, close, now)

    def _quote_buy(self, coin: str, ts: int, close: float, now: float) -> str | None:
        """La compra a −3 % del cierre de la vela ts, puesta para el minuto siguiente (como la que el papel da por puesta)."""
        inst = self.inst(coin)
        if self.hold:  # el mando: sin compras nuevas
            self.orders.pop(inst, None)
            return None
        self.st["recent"] = [x for x in self.st["recent"] if x > ts - 3600]
        if self.BRAKE and len(self.st["recent"]) >= self.BRAKE:
            self.orders.pop(inst, None)
            return None
        limit = close * (1 - K)
        used = sum(o.get("w", self.FRACTION) for o in self.st["open"].values())
        w = min(self.FRACTION, max(0.0, 1.0 - used))
        notional = min(w * self.equity(), self.account.cash / (1 + self.MAKER))
        if notional <= 0:
            self.orders.pop(inst, None)
            return None
        self.orders[inst] = {"buy": MMOrder("buy", limit, notional / limit, now, queue=0.0)}
        self.orders[inst]["buy"].w = w
        return "quote"

    def _sell(self, coin: str, now: float, reason: str) -> str | None:
        inst = self.inst(coin)
        sent = self.closing.get(inst)
        if sent and now - sent[0] < CLOSE_RETRY:
            return None
        self.closing[inst] = (now, reason)
        if self.bridge:
            self.bridge.market_close(inst, self.account.positions.get(inst, 0.0), reason)
        return "sell"

    def retry_closes(self, now: float) -> None:
        for inst, (t, reason) in list(self.closing.items()):
            if now - t >= CLOSE_RETRY:
                self._sell(inst.split(":", 1)[1], now, reason)

    def _lot_usd(self, inst: str) -> float:  # para el tope por orden del puente
        return self.FRACTION * self.equity()

    # --- llenados de verdad ---
    def real_fill(self, inst: str, side: str, px: float, qty: float, fee_usd: float, taker: bool, ts: float) -> None:
        coin = inst.split(":", 1)[1]
        rate = fee_usd / (qty * px) if qty > 0 and px > 0 else self.MAKER
        fee = self.account.apply_fill(side, inst, qty, px, rate)
        self.ledger.record_fill(self.NAME, inst, side, qty, px, fee, "taker" if taker else "maker", ts,
                                note=f"mecha −{K:.0%}" if side == "buy" else (self.closing.get(inst) or (0, "venta"))[1])
        op = self.st["open"].get(coin)
        if side == "buy":
            o = self.orders.get(inst, {}).get("buy")
            if o is not None:
                o.qty -= qty  # lo que falta sigue puesto hasta el cierre del minuto
                sp = (self.bridge.inst.get(inst) if self.bridge else None) or {}
                if o.qty * px < 0.01 or o.qty < sp.get("ct", 0.0) * sp.get("min", 0.0):  # menos de la orden mínima: fuera
                    self.orders.pop(inst, None)
            if op:
                tot = op["qty"] + qty
                op["px"] = (op["px"] * op["qty"] + px * qty) / tot
                op["qty"], op["fee"] = tot, op.get("fee", 0.0) + fee
            else:
                minute = int(ts // 60 * 60)
                self.st["open"][coin] = {"ts": ts, "exit_ts": minute + HOLD_MIN * 60, "px": px, "qty": qty, "coin": coin,
                                         "w": getattr(o, "w", self.FRACTION), "fee": fee}
                self.st["fills"] += 1
                self.st["recent"].append(minute)
                self._event(f"{coin}: compra DE VERDAD a {px:.6g} ({qty * px:.2f} $)", ts)
        else:
            pos = self.account.positions.get(inst, 0.0)
            if op is not None:
                op["x_qty"] = op.get("x_qty", 0.0) + qty
                op["x_val"] = op.get("x_val", 0.0) + qty * px
                op["x_fee"] = op.get("x_fee", 0.0) + fee
            if abs(pos) * px < 0.01:
                self.account.positions[inst] = 0.0
                self.closing.pop(inst, None)
                if op is not None:
                    xpx = op["x_val"] / op["x_qty"]
                    cost = op["px"] * op["qty"]
                    fees = op.get("fee", 0.0) + op["x_fee"]
                    self.ledger.record_round_trip(
                        strategy=self.NAME, inst=coin, day=utc_day(op["ts"]), status="closed", entry_ts=op["ts"], exit_ts=ts,
                        entry_px=op["px"], exit_px=xpx, qty=op["qty"], gross_ret=xpx / op["px"] - 1,
                        net_ret=(op["x_val"] - cost - fees) / cost, fees=fees, ideal_ret=xpx / op["px"] - 1,
                        note=f"mecha −{K:.0%} · de verdad")
                    del self.st["open"][coin]
                    self._event(f"{coin}: venta DE VERDAD a {xpx:.6g} ({(op['x_val'] - cost - fees) / cost:+.2%})", ts)
                # vendida: la compra de este minuto se pone ya, como la da por puesta el papel (1-1-2027: sin esto, el minuto
                # siguiente a cada venta se quedaba sin compra y en las cascadas el real compraba menos que su espejo)
                prev = self.st["prev"].get(coin)
                if prev and ts - (prev[0] + 60) <= ORDER_TTL:
                    self._quote_buy(coin, prev[0], prev[1], ts)
        self._save()

    # --- bucle ---
    async def step(self, now: float) -> None:
        await super().step(now)
        for coin in self.coins:  # una moneda cuya vela no ha llegado: su compra no se deja con un precio viejo
            prev = self.st["prev"].get(coin)
            if not prev or now - (prev[0] + 60) > ORDER_TTL:
                self.orders.pop(self.inst(coin), None)

    async def run(self) -> None:
        last_min = 0
        while True:
            now = time.time()
            nxt = (int(now) // 60 + 1) * 60 + 3
            await asyncio.sleep(max(0.5, min(nxt - now, 5.0)))
            now = time.time()
            try:
                if int(now - 3) // 60 != last_min:
                    last_min = int(now - 3) // 60
                    await self.step(now)
                self.retry_closes(now)
            except Exception:  # noqa: BLE001
                log.exception("[%s] error", self.NAME)

    def summary(self, now: float) -> dict:
        return {"okx": self.bridge.summary() if self.bridge else None,
                "abiertas": len(self.st["open"]), "compras": self.st["fills"]}


class OkxWickBridge(OkxMMBridge):
    """El puente de las X-Perps para cazar mechas: su etiqueta, su aprobación, sus monedas."""

    LABEL = "Cazar mechas de verdad"
    APPROVAL = "cazar_mechas_xp"

    def __init__(self, strategy: WickHunterXPerpReal, *a, busy: Callable[[], set[str]] | None = None, **kw):
        super().__init__(strategy, *a, **kw)
        self.prefix = "mh"  # clOrdId y etiqueta del cancel-all-after: distintas de las micro («mm»)
        self.backup_on = False  # cazar mechas no tiene stop (a 1×): sin stop de respaldo en OKX
        self.busy = busy or (lambda: set())
        self._rows: list[dict] | None = None
        self.rejected: dict[str, float] = {}  # inst → cuándo rechazó OKX su compra (post_only que cruzaría)

    def on_message(self, m: dict) -> None:
        """Una compra rechazada (el precio ya está por debajo del límite) no se vuelve a pedir hasta la vela siguiente: en papel
        tampoco habría compra (la orden tiene que estar puesta antes de que el precio la atraviese), y en una cascada no se
        mandan órdenes cuatro veces por segundo."""
        if m.get("op") == "order":
            for row in m.get("data") or []:
                key = self.by_cl.get(row.get("clOrdId", ""))
                if key and row.get("sCode") != "0":
                    self.rejected[key[0]] = time.time()
        super().on_message(m)

    async def spec(self, inst: str) -> dict | None:
        """inst = «xp:BTC» → la X-Perp viva más cercana de esa moneda (en el modo de prueba, la suya)."""
        if inst not in self.inst:
            if self._rows is None:
                r = await self.http.get(f"{HOST}/api/v5/public/instruments", params={"instType": "FUTURES"},
                                        headers={"x-simulated-trading": "1"} if self.mode == "demo" else None, timeout=20)
                self._rows = r.json().get("data") or []
            fam = f"{inst.split(':', 1)[1]}-USD_UM_XPERP"
            rows = [i for i in self._rows if i.get("instFamily") == fam and i.get("state", "live") == "live"]
            if not rows:
                self.inst[inst] = None
                self._count("sin_contrato")
            else:
                i = sorted(rows, key=lambda x: x["instId"])[0]
                self.inst[inst] = {"id": i["instId"], "ct": float(i["ctVal"]), "lot": float(i["lotSz"]),
                                   "min": float(i.get("minSz") or i["lotSz"]), "tick": float(i["tickSz"]),
                                   "code": int(i["instIdCode"]) if i.get("instIdCode") else None,
                                   "max_mkt": float(i.get("maxMktSz") or 0) or None}
                self.back[i["instId"]] = inst
        return self.inst[inst]

    async def start_checks(self) -> None:
        for c in self.s.coins:
            await self.spec(self.s.inst(c))
        await super().start_checks()

    async def okx_positions(self) -> dict[str, float]:
        """Solo las de sus monedas: las de otras estrategias (la v16 de verdad) no son cosa suya."""
        out = {}
        for p in await self.rest("GET", "account/positions", {"instType": "FUTURES"}):
            n = float(p.get("pos") or 0)
            inst = self.back.get(p["instId"])
            if n and inst:
                out[inst] = n * self.inst[inst]["ct"]
                self._note_pos(inst, p)
        for i in [i for i in self.pos_usd if i not in out]:
            self.pos_usd.pop(i, None)
        return out

    def desired(self) -> dict[str, dict[str, MMOrder]]:
        want = super().desired()
        now, busy = time.time(), self.busy()
        out = {}
        for inst, o in want.items():
            sp = self.inst.get(inst)
            if sp and sp["id"] in busy:
                self._count("ocupada")
                continue
            o = {k: v for k, v in o.items() if now - v.placed_ts <= ORDER_TTL and self.rejected.get(inst, 0) < v.placed_ts}
            if o:
                out[inst] = o
        return out
