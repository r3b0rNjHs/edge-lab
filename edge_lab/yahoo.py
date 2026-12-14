"""Precios de Yahoo Finance (futuros del CME y ETF), con unos 10-15 min de retraso.

Sirve para estrategias que operan a horas fijas (cierre y apertura de la bolsa de Nueva York): la simulación en
papel se calcula cuando el dato ya está publicado, con el precio de la vela de esa hora exacta.
"""

from __future__ import annotations

import logging

import httpx

log = logging.getLogger(__name__)

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"


class YahooClient:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self.client = client or httpx.AsyncClient(timeout=20, headers={"User-Agent": "Mozilla/5.0 edge-lab"})

    async def bars(self, sym: str, interval: str = "5m", rng: str = "5d") -> list[tuple[float, float, float, float, float]]:
        """Velas (inicio en segundos UTC, apertura, máximo, mínimo, cierre), de la más antigua a la más reciente."""
        r = await self.client.get(URL.format(sym=sym), params={"interval": interval, "range": rng})
        r.raise_for_status()
        res = r.json()["chart"]["result"][0]
        q = res["indicators"]["quote"][0]
        out = []
        for i, ts in enumerate(res.get("timestamp") or []):
            o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
            if None not in (o, h, l, c):
                out.append((float(ts), float(o), float(h), float(l), float(c)))
        return out

    async def close(self) -> None:
        await self.client.aclose()
