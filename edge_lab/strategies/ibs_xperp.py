"""IBS ejecutada en las X-Perps de OKX Europe (MiFID II), la vía regulada desde España (palanca 1d, idea ibs-xperps).

Misma regla que su versión de Hyperliquid (ibs_hl.py), sin parámetros nuevos; solo cambia dónde se ejecuta:
- libro real de la X-Perp a las 15:58:30 de Nueva York (taker: se compra al precio de venta y se vende al de compra);
- comisión taker de la cuenta estándar de X-Perps, 0,05 % por lado;
- cantidades redondeadas hacia abajo al lote real del contrato;
- funding real de OKX (cada 8 h) cobrado al cerrar;
- no opera si el precio medio se separa > 1 % del índice de OKX.
Solo papel: el módulo de dinero real es de Hyperliquid.
"""

from __future__ import annotations

import math

import logging

from ..xperps import FEE_TAKER, XPerpClient
from .ibs_hl import IbsHlStrategy, VixHlSoxlStrategy

log = logging.getLogger(__name__)


class XPerpExecution:
    """Ejecución en una X-Perp de OKX Europe; se combina con cualquier estrategia de ibs_hl.py (va delante)."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.xp = XPerpClient(self.http, self.COIN)

    async def current_fee(self, now: float) -> float:
        return FEE_TAKER

    def size(self, ask: float, fee: float) -> float:
        step = self.xp.step()
        return math.floor(self.account.cash / ask / (1 + fee) / step + 1e-9) * step

    async def book(self, now: float) -> tuple[float, float] | None:
        try:
            bk = await self.xp.book()
            self.st["last_mid"] = (bk[0] + bk[1]) / 2
            return bk
        except Exception as e:  # noqa: BLE001
            self._warn(f"libro: {e}")
            return None

    async def oracle(self) -> float | None:
        try:
            return await self.xp.index()
        except Exception as e:  # noqa: BLE001
            self._warn(f"índice: {e}")
            return None

    async def funding_rate_sum(self, since: float) -> float:
        return await self.xp.funding_sum(since)

    def _warn(self, msg: str) -> None:
        log.warning("[%s] %s", self.NAME, msg)

    def prices(self) -> dict[str, float]:
        mid = self.st.get("last_mid")
        return {self.INST: mid} if mid and self.INST in self.account.positions else {}

    def summary(self, now: float) -> dict:
        out = super().summary(now)
        out["subtitle"] = (f"Señal a las 15:58 de Nueva York ({self.SIGNAL_SYM}); ejecución en la X-Perp {self.COIN} de "
                           f"OKX Europe (MiFID II, vía regulada desde España) al precio real del libro, con funding "
                           f"real · comisión taker 0,05 % · solo papel")
        return out


class IbsXPerpStrategy(XPerpExecution, IbsHlStrategy):
    """Aviso (ronda 6, RESULTS §45): con los costes de la X-Perp ×3 el Sharpe de validación cae a −0,12; es la más
    sensible al coste de las de X-Perps."""
    NAME = "ibs_xp_qqq"
    COIN = "QQQ"  # moneda de la X-Perp en OKX
    INST = "OKXEU:QQQ-XPERP"
    SIGNAL_SYM = "QQQ"
    LABEL = "Nasdaq-100 QQQ (X-Perp)"
    TITLE = "📊 IBS Nasdaq-100 en OKX Europe"
    THR = 0.3
    MIN_TRADES = 30


class IbsXPerpSoxlStrategy(IbsXPerpStrategy):
    NAME = "ibs_xp_soxl"
    COIN = "SOXL"
    INST = "OKXEU:SOXL-XPERP"
    SIGNAL_SYM = "SOXL"
    LABEL = "SOXL ×3 (X-Perp)"
    TITLE = "📊 IBS SOXL en OKX Europe"
    THR = 0.1
    MIN_TRADES = 20
    MAX_DD = -0.6
    DD_HIST = "−43 %"
    TRADES_HINT = "~9 meses; unas 26 al año"


class VixXPerpSoxlStrategy(XPerpExecution, VixHlSoxlStrategy):
    """VIX alto → SOXL en la X-Perp de OKX Europe (ronda 6 del escáner, RESULTS §45: robusta y con réplica 0,998)."""
    NAME = "vix_xp_soxl"
    COIN = "SOXL"
    INST = "OKXEU:SOXL-XPERP"
    LABEL = "SOXL ×3 con VIX alto (X-Perp)"
    TITLE = "😨 VIX alto → SOXL en OKX Europe"
