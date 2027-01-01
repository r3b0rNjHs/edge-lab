"""Funding extremo en OKX: contra los apalancados cuando el funding se dispara (idea `funding-extremo`).

Base: research/funding_extreme.py (RESULTS §32). En 117 perpetuos de OKX (15-09 → 17-12-2026) la misma regla salió
elegida en las dos mitades: funding ≥ 0,2 % por 8 h → corto 72 h; +3,1 % y +3,7 % por suceso, mitad funding cobrado y
mitad vuelta del precio. No pasó por pocos casos (t diario < 2, < 100 sucesos) y en Hyperliquid no hubo sucesos
suficientes: esto es la prueba hacia delante, con la regla exacta y sin tocar.

Regla: en cada liquidación de funding de un perpetuo USDT con volumen 24 h ≥ 5 M$, si la tasa normalizada a 8 h es
≥ +0,2 % se abre un corto (≤ −0,2 %: largo) al precio de ese momento, si se ve en la primera hora tras la liquidación;
se cierra a las 72 h de la liquidación. Mientras está abierta se cobra o paga el funding de cada liquidación. Una
posición a la vez por moneda y como mucho MAX_POS a la vez, cada una de 1/MAX_POS del capital inicial.
Costes: comisión taker de OKX + 5 pb de deslizamiento por lado (20 pb ida y vuelta, como en la prueba).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Callable

import numpy as np

from ..ledger import Ledger
from ..metrics import trade_stats
from .common import utc_day

log = logging.getLogger(__name__)

NAME = "funding_extreme"
OKX = "https://www.okx.com/api/v5"
X = 0.002            # tasa a 8 h
HOLD = 72 * 3600
MAX_LAG = 3600       # si la liquidación se ve más tarde, no se entra (la prueba entraba en la vela de la liquidación)
MAX_POS = 10
MIN_VOL = 5e6
SLIP = 0.0005        # por lado
MIN_TRADES = 100
MAX_DD = -0.25


class FundingExtremeStrategy:
    def __init__(self, ledger: Ledger, http, capital: float, taker_fee: float,
                 notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.http = http
        self.notify = notify or (lambda msg: None)
        self.cost_side = taker_fee + SLIP
        self.account = ledger.account(NAME, capital)
        self.account.allow_short = True
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.st.setdefault("open", {})       # inst -> {t, side, qty, px, rate8, funding, last_fund_t}
        self.st.setdefault("seen", {})       # inst -> última liquidación vista
        self.st.setdefault("next_check", {})  # inst -> cuándo volver a mirar su funding
        self.st.setdefault("last_px", {})
        self.st.setdefault("universe", 0)

    # --- datos de OKX ----------------------------------------------------------------------------------------------
    async def _get(self, path: str, **params) -> list:
        r = await self.http.get(f"{OKX}{path}", params=params, timeout=15)
        d = r.json()
        if d.get("code") != "0":
            raise RuntimeError(f"OKX {path}: {d.get('msg')}")
        return d["data"]

    async def tickers(self) -> dict[str, tuple[float, float]]:
        out = {}
        for x in await self._get("/market/tickers", instType="SWAP"):
            if x["instId"].endswith("-USDT-SWAP") and x.get("last"):
                last = float(x["last"])
                out[x["instId"]] = (last, float(x.get("volCcy24h") or 0) * last)
        return out

    async def latest_funding(self, inst: str) -> tuple[int, float, float] | None:
        """(hora de la última liquidación, tasa, horas entre liquidaciones)."""
        d = await self._get("/public/funding-rate-history", instId=inst, limit=2)
        if not d:
            return None
        t = int(d[0]["fundingTime"]) // 1000
        gap = (t - int(d[1]["fundingTime"]) // 1000) / 3600 if len(d) > 1 else 8.0
        return t, float(d[0]["realizedRate"] or d[0]["fundingRate"]), max(1.0, gap)

    async def step(self, now: float) -> None:
        tick = await self.tickers()
        due = [i for i, (_, v) in tick.items() if v >= MIN_VOL or i in self.st["open"]]
        due = [i for i in due if self.st["next_check"].get(i, 0) <= now]
        fund = {}
        for inst in due:
            try:
                f = await self.latest_funding(inst)
            except Exception as e:  # noqa: BLE001 — una moneda que falla no para las demás
                log.debug("funding %s: %s", inst, e)
                continue
            if f:
                fund[inst] = f
            await asyncio.sleep(0.12)  # límite de OKX: 10 peticiones / 2 s
        self.process(tick, fund, now)

    # --- lógica (sin red, para los tests) --------------------------------------------------------------------------
    def process(self, tick: dict[str, tuple[float, float]], fund: dict[str, tuple[int, float, float]],
                now: float) -> None:
        self.st["universe"] = sum(1 for _, v in tick.values() if v >= MIN_VOL)
        for inst, (px, _) in tick.items():
            if inst in self.st["open"]:
                self.st["last_px"][inst] = px
        first_run = not self.st["seen"]
        for inst, (t, rate, gap) in fund.items():
            self.st["next_check"][inst] = t + gap * 3600 + 60
            pos = self.st["open"].get(inst)
            if pos and t > pos["last_fund_t"]:  # liquidación con la posición abierta
                amount = pos["qty"] * tick.get(inst, (pos["px"], 0))[0] * rate  # largos pagan si la tasa es positiva
                self.account.charge(amount)
                pos["funding"] -= amount
                pos["last_fund_t"] = t
            if self.st["seen"].get(inst, 0) >= t:
                continue
            self.st["seen"][inst] = t
            rate8 = rate * 8 / gap
            if (first_run or pos or abs(rate8) < X or now - t > MAX_LAG or inst not in tick
                    or tick[inst][1] < MIN_VOL or len(self.st["open"]) >= MAX_POS):
                continue
            self._open(inst, t, -1 if rate8 > 0 else 1, tick[inst][0], rate8, now)
        for inst, pos in list(self.st["open"].items()):
            if now >= pos["t"] + HOLD and inst in tick:
                self._close(inst, tick[inst][0], now)
        self._save()

    def _open(self, inst: str, t: int, side: int, px: float, rate8: float, now: float) -> None:
        notional = self.account.start_capital / MAX_POS
        qty = notional / px
        fee = self.account.apply_fill("buy" if side > 0 else "sell", inst, qty, px, self.cost_side)
        self.ledger.record_fill(NAME, inst, "buy" if side > 0 else "sell", qty, px, fee, "taker", now,
                                note=f"funding {rate8:+.3%}/8 h")
        self.st["open"][inst] = {"t": t, "side": side, "qty": side * qty, "px": px, "rate8": rate8, "funding": 0.0,
                                 "last_fund_t": t, "entry_ts": now}
        self.st["last_px"][inst] = px
        self._event(f"{'corto' if side < 0 else 'largo'} {inst} a {px:g} · funding {rate8:+.3%} por 8 h; cierre en 72 h",
                    now)

    def _close(self, inst: str, px: float, now: float) -> None:
        pos = self.st["open"].pop(inst)
        qty = abs(pos["qty"])
        fee = self.account.apply_fill("sell" if pos["side"] > 0 else "buy", inst, qty, px, self.cost_side)
        self.ledger.record_fill(NAME, inst, "sell" if pos["side"] > 0 else "buy", qty, px, fee, "taker", now,
                                note="72 h")
        notional = qty * pos["px"]
        gross = pos["side"] * (px / pos["px"] - 1)
        net = gross + pos["funding"] / notional - 2 * self.cost_side
        self.ledger.record_round_trip(
            strategy=NAME, inst=inst, day=utc_day(pos["entry_ts"]), status="closed", entry_ts=pos["entry_ts"],
            exit_ts=now, entry_px=pos["px"], exit_px=px, qty=qty, gross_ret=gross, net_ret=net,
            fees=2 * self.cost_side * notional, ideal_ret=gross,
            note=f"{'short' if pos['side'] < 0 else 'long'} funding {pos['rate8']:+.3%} · cobrado {pos['funding'] / notional:+.2%}")
        self.st["last_px"].pop(inst, None)
        self._event(f"cierre {inst} a {px:g}: {net:+.2%} (precio {gross:+.2%}, funding {pos['funding'] / notional:+.2%})",
                    now)

    def close_retired(self, inst: str, px: float, now: float, reason: str = "retirado") -> bool:
        """Contrato retirado: cierra al último precio conocido (31-12-2026, `edge_lab/retired.py`)."""
        if inst not in self.st["open"]:
            return False
        self._close(inst, px, now)
        self._save()
        return True

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)  # sin Telegram (usuario, 1-1-2027): queda en los eventos y en la web

    def prices(self) -> dict[str, float]:
        return {i: self.st["last_px"][i] for i in self.account.positions if i in self.st["last_px"]}

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        eq = self.ledger.equity_series(NAME)
        peak, dd = 0.0, 0.0
        for _, v in eq:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1) if peak else dd
        days = {}
        for t in trips:
            days.setdefault(t["day"], []).append(t["net_ret"])
        dm = np.array([np.mean(v) for v in days.values()])
        tday = float(dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm)))) if len(dm) > 1 and dm.std() > 0 else None
        return {
            "title": "🔥 Funding extremo",
            "subtitle": "Contra los apalancados: funding ≥ 0,2 % por 8 h → corto 72 h (≤ −0,2 %: largo) en perpetuos de OKX",
            "trades": stats,
            "positions": [{"inst": i, "side": "corto" if p["side"] < 0 else "largo", "px": p["px"],
                           "funding_8h": p["rate8"], "hasta": p["t"] + HOLD} for i, p in self.st["open"].items()],
            "universe": self.st["universe"],
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {MIN_TRADES} sucesos cerrados (~2 meses)", "ok": stats["n"] >= MIN_TRADES,
                 "value": stats["n"], "fmt": "num"},
                {"label": "Gana después de costes y funding (media por suceso > 0)",
                 "ok": stats["expectancy"] is not None and stats["expectancy"] > 0, "value": stats["expectancy"]},
                {"label": "t ≥ 2 con las medias de cada día", "ok": tday is not None and tday >= 2,
                 "value": tday, "fmt": "num"},
                {"label": "Peor caída mejor que −25 %", "ok": dd > MAX_DD, "value": dd},
            ],
        }
