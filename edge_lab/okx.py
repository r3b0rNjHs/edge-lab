"""Cliente mínimo de la API pública REST de OKX (no necesita cuenta ni claves)."""

from __future__ import annotations

import asyncio
import logging

import httpx

from .market import Funding, Liquidation, Quote, Trade

log = logging.getLogger(__name__)

BASE_URL = "https://www.okx.com"
USER_AGENT = "edge-lab/0.1"


class OkxError(RuntimeError):
    pass


class OkxRest:
    def __init__(self, client: httpx.AsyncClient | None = None, base_url: str = BASE_URL):
        self._own_client = client is None
        self.client = client or httpx.AsyncClient(
            timeout=10.0, headers={"User-Agent": USER_AGENT}, trust_env=True
        )
        self.base_url = base_url

    async def close(self) -> None:
        if self._own_client:
            await self.client.aclose()

    async def get(self, path: str, params: dict | None = None, retries: int = 3) -> list:
        last: Exception | None = None
        for attempt in range(retries):
            try:
                r = await self.client.get(self.base_url + path, params=params)
                if r.status_code == 429:
                    raise OkxError("rate limited (429)")
                r.raise_for_status()
                body = r.json()
                if body.get("code") != "0":
                    raise OkxError(f"{path}: {body.get('code')} {body.get('msg')}")
                return body["data"]
            except (httpx.HTTPError, OkxError, ValueError) as e:
                last = e
                await asyncio.sleep(0.5 * 2**attempt)
        raise OkxError(f"GET {path} failed: {last}")

    async def quote(self, inst: str) -> Quote:
        data = await self.get("/api/v5/market/books", {"instId": inst, "sz": "1"})
        book = data[0]
        bid_px, bid_sz = float(book["bids"][0][0]), float(book["bids"][0][1])
        ask_px, ask_sz = float(book["asks"][0][0]), float(book["asks"][0][1])
        return Quote(inst, bid_px, ask_px, bid_sz, ask_sz, int(book["ts"]) / 1000)

    async def trades(self, inst: str, limit: int = 100) -> list[Trade]:
        data = await self.get("/api/v5/market/trades", {"instId": inst, "limit": str(limit)})
        out = [
            Trade(inst, float(d["px"]), float(d["sz"]), d["side"], int(d["ts"]) / 1000, d["tradeId"])
            for d in data
        ]
        out.sort(key=lambda t: int(t.trade_id))
        return out

    async def funding(self, inst: str) -> Funding:
        d = (await self.get("/api/v5/public/funding-rate", {"instId": inst}))[0]
        return Funding(inst, float(d["fundingRate"]), int(d["fundingTime"]) / 1000, int(d.get("ts") or d["fundingTime"]) / 1000)

    async def liquidations(self, inst_family: str, limit: int = 100) -> list[Liquidation]:
        data = await self.get(
            "/api/v5/public/liquidation-orders",
            {"instType": "SWAP", "instFamily": inst_family, "state": "filled", "limit": str(limit)},
        )
        out: list[Liquidation] = []
        for block in data:
            for d in block.get("details", []):
                out.append(
                    Liquidation(
                        block["instId"], d["side"], d.get("posSide", ""), float(d["bkPx"]), float(d["sz"]), int(d["ts"]) / 1000
                    )
                )
        return out

    async def spot_instruments(self) -> set[str]:
        data = await self.get("/api/v5/public/instruments", {"instType": "SPOT"})
        return {d["instId"] for d in data if d.get("state") == "live"}

    async def minute_bars(self, inst: str, n: int = 32) -> list[tuple[int, float, float]]:
        """Últimas velas de 1 min: (inicio en s, máximo, mínimo). La del minuto en curso también viene."""
        data = await self.get("/api/v5/market/candles", {"instId": inst, "bar": "1m", "limit": str(min(n, 300))})
        return [(int(c[0]) // 1000, float(c[2]), float(c[3])) for c in data]

    async def history_minutes(self, inst: str, since: float, until: float) -> list[tuple[int, float, float, float, float]]:
        """Velas de 1 min cerradas entre `since` y `until` (s): (inicio, apertura, máximo, mínimo, cierre), de antigua a
        reciente. Como mucho 24 h hacia atrás (para el reinicio de las microtransacciones)."""
        since = max(since, until - 86400)
        out: dict[int, tuple] = {}
        after = int(until * 1000)
        for _ in range(20):
            data = await self.get("/api/v5/market/history-candles", {"instId": inst, "bar": "1m", "limit": "100",
                                                                     "after": str(after)})
            if not data:
                break
            for c in data:
                t = int(c[0]) // 1000
                if since - 60 < t and t + 60 <= until:
                    out[t] = (t, float(c[1]), float(c[2]), float(c[3]), float(c[4]))
            after = int(data[-1][0])
            if after / 1000 <= since:
                break
        return sorted(out.values())

    async def daily_candles(self, inst: str, n: int = 30) -> list[tuple[int, float, float, float, float, bool]]:
        """Últimas velas diarias UTC (ts, apertura, máximo, mínimo, cierre, cerrada), de antigua a reciente.

        La última suele ser la del día en curso (cerrada=False): solo se usa su apertura.
        """
        data = await self.get("/api/v5/market/candles", {"instId": inst, "bar": "1Dutc", "limit": str(min(n, 300))})
        return sorted((int(c[0]), float(c[1]), float(c[2]), float(c[3]), float(c[4]), c[8] == "1") for c in data)

    async def open_interest(self) -> list[tuple[str, float, float, float]]:
        """Interés abierto de todos los perpetuos (una sola llamada): (inst, contratos, moneda, USD)."""
        f = lambda x: float(x) if x not in (None, "") else float("nan")
        return [(r["instId"], f(r.get("oi")), f(r.get("oiCcy")), f(r.get("oiUsd")))
                for r in await self.get("/api/v5/public/open-interest", {"instType": "SWAP"})]

    async def swap_specs(self) -> dict[str, dict]:
        """Perpetuos en USDT activos: tamaño de contrato y salto mínimo de precio."""
        data = await self.get("/api/v5/public/instruments", {"instType": "SWAP"})
        return {d["instId"]: {"ct": float(d["ctVal"]), "tick": float(d["tickSz"])} for d in data
                if d.get("state") == "live" and d["instId"].endswith("-USDT-SWAP") and d.get("ctVal")}

    async def swap_tickers(self) -> list[dict]:
        """Mejor compra/venta y volumen de 24 h (en USDT) de todos los perpetuos."""
        data = await self.get("/api/v5/market/tickers", {"instType": "SWAP"})
        out = []
        for d in data:
            try:
                out.append({"inst": d["instId"], "bid": float(d["bidPx"]), "ask": float(d["askPx"]),
                            "vol_usd": float(d["volCcy24h"]) * float(d["last"])})
            except (KeyError, TypeError, ValueError):
                continue
        return out

    async def contract_values(self, inst_type: str = "SWAP") -> dict[str, float]:
        """Tamaño de cada contrato en unidades de la moneda (p. ej. ADA-USDT-SWAP: 100 ADA)."""
        data = await self.get("/api/v5/public/instruments", {"instType": inst_type})
        return {d["instId"]: float(d["ctVal"]) for d in data if d.get("ctVal")}

    async def daily_closes(self, inst: str, days: int = 260) -> list[tuple[int, float]]:
        """Cierres diarios (velas UTC ya cerradas), del más antiguo al más reciente."""
        rows: dict[int, float] = {}
        after: str | None = None
        while len(rows) < days:
            params = {"instId": inst, "bar": "1Dutc", "limit": "100"}
            if after:
                params["after"] = after
            data = await self.get("/api/v5/market/history-candles", params)
            if not data:
                break
            for c in data:
                # c = [ts, o, h, l, c, vol, volCcy, volCcyQuote, confirm]
                if c[8] == "1":
                    rows[int(c[0])] = float(c[4])
            after = data[-1][0]
            if len(data) < 100:
                break
        return sorted(rows.items())[-days:]
