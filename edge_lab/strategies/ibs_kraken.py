"""IBS ejecutadas en los perpetuos de acciones de Kraken (idea ibs-kraken, palanca 4b).

Kraken (Payward Europe, CySEC 342/17; CNMV n.º 4474) ofrece perpetuos de SOXL, Intel, EWY, QQQ y Tesla en su MTF,
regulados desde España. Misma regla que cada versión de Hyperliquid (ibs_hl.py), sin parámetros nuevos; solo cambia
dónde se ejecuta:
- libro real del perpetuo de Kraken a las 15:58:30 de Nueva York (taker: se compra al ask y se vende al bid);
- comisión taker de Kraken Pro/API de nivel base, 0,05 % por lado;
- cantidades redondeadas hacia abajo a la precisión real del contrato;
- funding real de Kraken (cada hora) cobrado al cerrar;
- no opera si el precio medio se separa > 1 % del índice de Kraken.
Solo papel: no hay módulo de dinero real para Kraken.
"""

from __future__ import annotations

import logging
import math

from ..kraken import FEE_TAKER, KrakenPerpClient
from .ibs_hl import (IbsHlIntelStrategy, IbsHlKoreaStrategy, IbsHlSoxlStrategy, IbsHlStrategy,
                     ReversalHlTeslaStrategy, VixHlSoxlStrategy)

log = logging.getLogger(__name__)


class KrakenExecution:
    """Ejecución en un perpetuo de Kraken; se combina con cualquier estrategia de ibs_hl.py (va delante)."""

    SYMBOL = ""

    def __init__(self, *a, **kw):
        kw["executor"] = None  # solo papel: nunca el módulo de dinero real de Hyperliquid
        super().__init__(*a, **kw)
        self.kr = KrakenPerpClient(self.http, self.SYMBOL)

    async def current_fee(self, now: float) -> float:
        return FEE_TAKER

    def size(self, ask: float, fee: float) -> float:
        step = self.kr.step()
        return math.floor(self.account.cash / ask / (1 + fee) / step + 1e-9) * step

    async def book(self, now: float) -> tuple[float, float] | None:
        try:
            bk = await self.kr.book()
            self.st["last_mid"] = (bk[0] + bk[1]) / 2
            return bk
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] libro: %s", self.NAME, e)
            return None

    async def oracle(self) -> float | None:
        try:
            return await self.kr.index()
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] índice: %s", self.NAME, e)
            return None

    async def funding_rate_sum(self, since: float) -> float:
        return await self.kr.funding_sum(since)

    def prices(self) -> dict[str, float]:
        mid = self.st.get("last_mid")
        return {self.INST: mid} if mid and self.INST in self.account.positions else {}

    def summary(self, now: float) -> dict:
        out = super().summary(now)
        out["subtitle"] = (f"Señal a las 15:58 de Nueva York ({self.SIGNAL_SYM}); ejecución en el perpetuo {self.SYMBOL} "
                           f"de Kraken (MiFID II, regulado desde España) al precio real del libro, con funding real · "
                           f"comisión taker 0,05 % · solo papel")
        return out


class IbsKrQqqStrategy(KrakenExecution, IbsHlStrategy):
    NAME = "ibs_kr_qqq"
    SYMBOL = "PF_QQQXUSD"
    INST = "KR:PF_QQQXUSD"
    LABEL = "Nasdaq-100 QQQ (Kraken)"
    TITLE = "📊 IBS Nasdaq-100 en Kraken"


class IbsKrKoreaStrategy(KrakenExecution, IbsHlKoreaStrategy):
    NAME = "ibs_kr_ewy"
    SYMBOL = "PF_EWYUSD"
    INST = "KR:PF_EWYUSD"
    LABEL = "Corea EWY (Kraken)"
    TITLE = "📊 IBS Corea en Kraken"


class IbsKrIntelStrategy(KrakenExecution, IbsHlIntelStrategy):
    NAME = "ibs_kr_intc"
    SYMBOL = "PF_INTCUSD"
    INST = "KR:PF_INTCUSD"
    LABEL = "Intel (Kraken)"
    TITLE = "📊 IBS Intel en Kraken"


class IbsKrSoxlStrategy(KrakenExecution, IbsHlSoxlStrategy):
    NAME = "ibs_kr_soxl"
    SYMBOL = "PF_SOXLUSD"
    INST = "KR:PF_SOXLUSD"
    LABEL = "SOXL ×3 (Kraken)"
    TITLE = "📊 IBS SOXL en Kraken"


class VixKrSoxlStrategy(KrakenExecution, VixHlSoxlStrategy):
    NAME = "vix_kr_soxl"
    SYMBOL = "PF_SOXLUSD"
    INST = "KR:PF_SOXLUSD"
    LABEL = "SOXL ×3 con VIX alto (Kraken)"
    TITLE = "😨 VIX alto → SOXL en Kraken"


class RevKrTeslaStrategy(KrakenExecution, ReversalHlTeslaStrategy):
    NAME = "rev_kr_tsla"
    SYMBOL = "PF_TSLAXUSD"
    INST = "KR:PF_TSLAXUSD"
    LABEL = "Tesla (Kraken)"
    TITLE = "↩️ Reversión Tesla en Kraken"


KRAKEN_TWINS = {"ibs_kr_qqq": "ibs_hl", "ibs_kr_ewy": "ibs_hl_ewy", "ibs_kr_intc": "ibs_hl_intc",
                "ibs_kr_soxl": "ibs_hl_soxl", "vix_kr_soxl": "vix_hl_soxl", "rev_kr_tsla": "rev_hl_tsla"}
