"""Precios de Yahoo Finance (futuros del CME y ETF), con unos 10-15 min de retraso.

Sirve para estrategias que operan a horas fijas (cierre y apertura de la bolsa de Nueva York): la simulación en
papel se calcula cuando el dato ya está publicado, con el precio de la vela de esa hora exacta.
"""

from __future__ import annotations

import logging
import time

import httpx

log = logging.getLogger(__name__)

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
UA = {"User-Agent": "Mozilla/5.0"}  # la cookie y el crumb de Yahoo no salen con otro agente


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

    async def earnings_dates(self, sym: str) -> list[float]:
        """Próximas fechas de resultados de la empresa (segundos UTC; Yahoo da el día, a menudo estimado), con caché de 12 h.
        Usa la página de resumen de Yahoo, que pide una cookie y un «crumb» (30-12-2026, filtro de resultados de §189)."""
        cache = self.__dict__.setdefault("_earn", {})
        hit = cache.get(sym)
        if hit and time.time() - hit[0] < 12 * 3600:
            return hit[1]
        crumb = self.__dict__.get("_crumb")
        for attempt in range(2):
            if not crumb:
                await self.client.get("https://fc.yahoo.com", headers=UA)
                r = await self.client.get("https://query2.finance.yahoo.com/v1/test/getcrumb", headers=UA)
                r.raise_for_status()
                crumb = self._crumb = r.text.strip()
            r = await self.client.get(f"https://query2.finance.yahoo.com/v10/finance/quoteSummary/{sym}",
                                      params={"modules": "calendarEvents", "crumb": crumb}, headers=UA)
            if r.status_code in (401, 403) and attempt == 0:
                crumb = self._crumb = None
                continue
            r.raise_for_status()
            ev = (r.json()["quoteSummary"]["result"] or [{}])[0].get("calendarEvents", {}).get("earnings", {})
            out = sorted(float(x["raw"]) for x in ev.get("earningsDate", []) if x.get("raw"))
            cache[sym] = (time.time(), out)
            return out
        return []

    async def close(self) -> None:
        await self.client.aclose()
