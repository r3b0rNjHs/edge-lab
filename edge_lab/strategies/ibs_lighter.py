"""IBS ejecutadas en los perpetuos de acciones de Lighter (idea ibs-lighter, RESULTS §213; petición del usuario 31-12-2026).

Misma regla que cada versión de Hyperliquid (ibs_hl.py), sin parámetros nuevos; solo cambia dónde se ejecuta:
- precio real de Lighter a las 15:58:30 de Nueva York (taker: se compra al ask y se vende al bid), por WebSocket;
- comisión 0 (cuenta estándar de Lighter);
- cantidades redondeadas hacia abajo a los decimales del mercado; orden mínima de 10 $;
- funding real de Lighter (cada hora) cobrado al cerrar;
- no opera si el precio medio se separa > 1 % del índice de Lighter.
Lighter no tiene SMH: van 6 de las 7 (Nasdaq-100 QQQ, Corea, Intel, SOXL, Alibaba, Tesla) y el VIX con SOXL.
Solo papel: no hay módulo de dinero real para Lighter.
"""

from __future__ import annotations

import logging
import math

from ..lighter import FEE_TAKER, LighterFeed, LighterRest
from .ibs_hl import (IbsHlBabaStrategy, IbsHlIntelStrategy, IbsHlKoreaStrategy, IbsHlSoxlStrategy, IbsHlStrategy,
                     ReversalHlTeslaStrategy, VixHlSoxlStrategy)

log = logging.getLogger(__name__)


class LighterExecution:
    """Ejecución en un perpetuo de Lighter; se combina con cualquier estrategia de ibs_hl.py (va delante)."""

    SYMBOL = ""
    feed: LighterFeed | None = None  # lo pone app.py: un solo WebSocket para todas

    def __init__(self, *a, **kw):
        kw["executor"] = None  # solo papel: nunca el módulo de dinero real de Hyperliquid
        super().__init__(*a, **kw)
        self.lt = LighterRest(self.http)

    async def current_fee(self, now: float) -> float:
        return FEE_TAKER

    async def size_step(self) -> float:
        return 10.0 ** -int((await self.lt.market(self.SYMBOL))["size_decimals"])

    def size(self, ask: float, fee: float) -> float:
        step = self.st.get("step") or 1e-4
        qty = round(math.floor(self.account.cash / ask / (1 + fee) / step + 1e-9) * step, 10)
        return qty if qty * ask >= 10 else 0.0  # orden mínima de Lighter: 10 $

    async def book(self, now: float) -> tuple[float, float] | None:
        try:
            self.st["step"] = await self.size_step()
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] ficha del mercado: %s", self.NAME, e)
        bk = self.feed.quote(self.SYMBOL, max_age=30, now=now) if self.feed else None
        if bk is None:
            log.warning("[%s] sin precio reciente de Lighter por WebSocket", self.NAME)
            return None
        self.st["last_mid"] = (bk[0] + bk[1]) / 2
        return bk

    async def oracle(self) -> float | None:
        return self.feed.index(self.SYMBOL) if self.feed else None

    async def funding_rate_sum(self, since: float) -> float:
        return await self.lt.funding_paid_by_long(self.SYMBOL, since)

    def prices(self) -> dict[str, float]:
        q = self.feed.quote(self.SYMBOL, max_age=600) if self.feed else None
        mid = (q[0] + q[1]) / 2 if q else self.st.get("last_mid")
        return {self.INST: mid} if mid and self.INST in self.account.positions else {}

    def summary(self, now: float) -> dict:
        out = super().summary(now)
        out["subtitle"] = (f"Señal a las 15:58 de Nueva York ({self.SIGNAL_SYM}); ejecución en el perpetuo {self.SYMBOL} de "
                           f"Lighter (DEX, sin regulador) al precio real, con funding real · comisión 0 · solo papel")
        return out


class IbsLtQqqStrategy(LighterExecution, IbsHlStrategy):
    NAME = "ibs_lt_qqq"
    SYMBOL = "QQQ"
    INST = "LT:QQQ"
    LABEL = "Nasdaq-100 QQQ (Lighter)"
    TITLE = "📊 IBS Nasdaq-100 en Lighter"


class IbsLtKoreaStrategy(LighterExecution, IbsHlKoreaStrategy):
    NAME = "ibs_lt_ewy"
    SYMBOL = "EWY"
    INST = "LT:EWY"
    LABEL = "Corea EWY (Lighter)"
    TITLE = "📊 IBS Corea en Lighter"


class IbsLtIntelStrategy(LighterExecution, IbsHlIntelStrategy):
    NAME = "ibs_lt_intc"
    SYMBOL = "INTC"
    INST = "LT:INTC"
    LABEL = "Intel (Lighter)"
    TITLE = "📊 IBS Intel en Lighter"


class IbsLtSoxlStrategy(LighterExecution, IbsHlSoxlStrategy):
    NAME = "ibs_lt_soxl"
    SYMBOL = "SOXL"
    INST = "LT:SOXL"
    LABEL = "SOXL ×3 (Lighter)"
    TITLE = "📊 IBS SOXL en Lighter"


class IbsLtBabaStrategy(LighterExecution, IbsHlBabaStrategy):
    NAME = "ibs_lt_baba"
    SYMBOL = "BABA"
    INST = "LT:BABA"
    LABEL = "Alibaba (Lighter)"
    TITLE = "📊 IBS Alibaba en Lighter"


class VixLtSoxlStrategy(LighterExecution, VixHlSoxlStrategy):
    NAME = "vix_lt_soxl"
    SYMBOL = "SOXL"
    INST = "LT:SOXL"
    LABEL = "SOXL ×3 con VIX alto (Lighter)"
    TITLE = "😨 VIX alto → SOXL en Lighter"


class RevLtTeslaStrategy(LighterExecution, ReversalHlTeslaStrategy):
    NAME = "rev_lt_tsla"
    SYMBOL = "TSLA"
    INST = "LT:TSLA"
    LABEL = "Tesla (Lighter)"
    TITLE = "↩️ Reversión Tesla en Lighter"


LIGHTER_IBS = (IbsLtQqqStrategy, IbsLtKoreaStrategy, IbsLtIntelStrategy, IbsLtSoxlStrategy, IbsLtBabaStrategy,
               VixLtSoxlStrategy, RevLtTeslaStrategy)
LIGHTER_TWINS = {"ibs_lt_qqq": "ibs_hl", "ibs_lt_ewy": "ibs_hl_ewy", "ibs_lt_intc": "ibs_hl_intc", "ibs_lt_soxl": "ibs_hl_soxl",
                 "ibs_lt_baba": "ibs_hl_baba", "vix_lt_soxl": "vix_hl_soxl", "rev_lt_tsla": "rev_hl_tsla"}
LIGHTER_SYMBOLS = sorted({c.SYMBOL for c in LIGHTER_IBS})
