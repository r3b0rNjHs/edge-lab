"""IBS ejecutada en las acciones tokenizadas del contado de OKX Europe (idea ibs-contado-okx, RESULTS §59).

OKX Europe (MiCA, Malta; en la lista de la CNMV) tiene 245 acciones y ETF tokenizados en su contado, grupo de comisiones 12:
0,10 % maker y 0,20 % taker. El estudio de §59 dice que, con 0,20 % por lado, solo la IBS de SOXL conserva su ventaja
(opera ~25 veces al año y gana mucho por operación); las demás no. Misma regla que ibs_hl_soxl, sin parámetros nuevos:
- libro real de XSOXL-USDT en OKX Europe a las 15:58:30 de Nueva York (taker: compra al ask, vende al bid);
- comisión taker de contado 0,20 % por lado (EDGE_SPOT_EEA_TAKER_FEE), sin funding (es contado);
- cantidades redondeadas hacia abajo al lote real;
- no opera si el token se separa > 1 % del precio de la acción en Yahoo.
Solo papel.
"""

from __future__ import annotations

import logging
import math

from .ibs_hl import IbsHlSoxlStrategy

log = logging.getLogger(__name__)

EEA = "https://eea.okx.com/api/v5"


class OkxSpotExecution:
    """Ejecución en el contado de OKX Europe; se combina con una estrategia de ibs_hl.py (va delante)."""

    SPOT = ""
    REF_SYM = ""
    FEE = 0.0020

    def __init__(self, *a, fee: float | None = None, **kw):
        kw["executor"] = None  # solo papel
        super().__init__(*a, **kw)
        if fee is not None:
            self.FEE = fee
        self._lot: float | None = None

    async def _get(self, path: str, **params) -> list:
        r = await self.http.get(f"{EEA}{path}", params=params, timeout=15)
        r.raise_for_status()
        d = r.json()
        if d.get("code") != "0" or not d.get("data"):
            raise RuntimeError(f"OKX {path}: {d.get('msg') or 'sin datos'}")
        return d["data"]

    async def current_fee(self, now: float) -> float:
        return self.FEE

    def size(self, ask: float, fee: float) -> float:
        step = self._lot or 0.01
        return math.floor(self.account.cash / ask / (1 + fee) / step + 1e-9) * step

    async def book(self, now: float) -> tuple[float, float] | None:
        try:
            if self._lot is None:
                self._lot = float((await self._get("/public/instruments", instType="SPOT", instId=self.SPOT))[0]["lotSz"])
            t = (await self._get("/market/ticker", instId=self.SPOT))[0]
            bid, ask = float(t["bidPx"]), float(t["askPx"])
            self.st["last_mid"] = (bid + ask) / 2
            return bid, ask
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] libro: %s", self.NAME, e)
            return None

    async def oracle(self) -> float | None:
        try:
            bars = await self.yahoo.bars(self.REF_SYM, interval="1m", rng="1d")
            return bars[-1][4] if bars else None
        except Exception as e:  # noqa: BLE001
            log.warning("[%s] referencia: %s", self.NAME, e)
            return None

    async def funding_rate_sum(self, since: float) -> float:
        return 0.0

    def prices(self) -> dict[str, float]:
        mid = self.st.get("last_mid")
        return {self.INST: mid} if mid and self.INST in self.account.positions else {}

    def summary(self, now: float) -> dict:
        out = super().summary(now)
        out["subtitle"] = (f"Señal a las 15:58 de Nueva York ({self.SIGNAL_SYM}); ejecución en el contado {self.SPOT} de "
                           f"OKX Europe (MiCA) al precio real del libro, sin funding · comisión taker "
                           f"{self.FEE * 100:.2f} % · solo papel")
        return out


class IbsSpSoxlStrategy(OkxSpotExecution, IbsHlSoxlStrategy):
    NAME = "ibs_sp_soxl"
    SPOT = "XSOXL-USDT"
    REF_SYM = "SOXL"
    INST = "OKXEU:XSOXL-USDT"
    LABEL = "SOXL ×3 (contado OKX Europe)"
    TITLE = "📊 IBS SOXL en el contado de OKX Europe"


SPOT_TWINS = {"ibs_sp_soxl": "ibs_hl_soxl"}
