"""Lectura en directo de un fondo Uniswap v3 desde la blockchain (JSON-RPC público, solo lectura)."""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

# Selectores de las funciones de solo lectura del contrato del fondo (Uniswap v3)
SEL_SLOT0 = "0x3850c7bd"
SEL_LIQUIDITY = "0x1a686502"
SEL_FG0 = "0xf3058399"  # feeGrowthGlobal0X128
SEL_FG1 = "0x46141319"  # feeGrowthGlobal1X128

Q96 = 2**96


class ChainError(Exception):
    pass


@dataclass(frozen=True)
class PoolState:
    ts: float
    block: int
    sqrt_price_x96: int
    tick: int
    liquidity: int
    fee_growth0: int  # comisiones acumuladas por unidad de liquidez activa (token0), en X128
    fee_growth1: int

    def price(self, dec0: int, dec1: int) -> float:
        """Precio de token0 en token1 (p. ej. USDC por ETH)."""
        return (self.sqrt_price_x96 / Q96) ** 2 * 10 ** (dec0 - dec1)


def _int(word: str, signed: bool = False) -> int:
    v = int(word, 16)
    if signed and v >= 2**255:
        v -= 2**256
    return v


class UniV3PoolReader:
    """Lee el fondo con una sola petición (lote JSON-RPC) y cambia de nodo público si uno falla."""

    def __init__(self, rpc_urls: str | list[str], address: str, client: httpx.AsyncClient | None = None):
        self.rpc_urls = [u.strip() for u in rpc_urls.split(",")] if isinstance(rpc_urls, str) else list(rpc_urls)
        self.address = address
        self.client = client or httpx.AsyncClient(timeout=20, headers={"User-Agent": "edge-lab/0.1"}, trust_env=True)
        self._i = 0

    async def _batch(self, url: str) -> dict[int, str]:
        calls = [("eth_blockNumber", [])] + [
            ("eth_call", [{"to": self.address, "data": sel}, "latest"])
            for sel in (SEL_SLOT0, SEL_LIQUIDITY, SEL_FG0, SEL_FG1)
        ]
        payload = [{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(calls)]
        try:
            r = await self.client.post(url, json=payload)
            r.raise_for_status()
            body = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise ChainError(f"{url}: {e}") from e
        if not isinstance(body, list):
            raise ChainError(f"{url}: respuesta inesperada {str(body)[:200]}")
        out = {}
        for item in body:
            if "error" in item:
                raise ChainError(f"{url}: {item['error']}")
            out[int(item["id"])] = item["result"]
        if len(out) != len(calls):
            raise ChainError(f"{url}: respuesta incompleta")
        return out

    async def read(self) -> PoolState:
        errors = []
        for k in range(len(self.rpc_urls)):
            url = self.rpc_urls[(self._i + k) % len(self.rpc_urls)]
            try:
                res = await self._batch(url)
            except ChainError as e:
                errors.append(str(e))
                continue
            self._i = (self._i + k) % len(self.rpc_urls)
            slot0 = res[1]
            if len(slot0) < 130:
                raise ChainError("respuesta de slot0 inesperada")
            return PoolState(
                ts=time.time(),
                block=int(res[0], 16),
                sqrt_price_x96=_int(slot0[2:66]),
                tick=_int(slot0[66:130], signed=True),
                liquidity=_int(res[2][2:]),
                fee_growth0=_int(res[3][2:]),
                fee_growth1=_int(res[4][2:]),
            )
        raise ChainError(" | ".join(errors))

    async def close(self) -> None:
        await self.client.aclose()
