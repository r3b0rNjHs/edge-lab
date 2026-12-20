"""Datos públicos de los perpetuos de Kraken (Kraken Derivatives EEA: Payward Europe Digital Solutions (CY) Ltd, MiFID II,
CNMV n.º 4474). Sin claves: solo libro (mejor compra y venta) y operaciones, para el gemelo en papel de la v10.

- REST: https://futures.kraken.com/derivatives/api/v3 (instrumentos y tickers).
- WebSocket: wss://futures.kraken.com/ws/v1, canales `ticker_lite` (mejor compra y venta) y `trade` (operaciones; `side`
  es el lado del agresor, como en OKX). Los perpetuos lineales se llaman PF_<MONEDA>USD; contractSize 1 (en monedas).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Callable

import httpx

from .market import MarketState, Quote, Trade

log = logging.getLogger(__name__)

REST = "https://futures.kraken.com/derivatives/api/v3"
WS_URL = "wss://futures.kraken.com/ws/v1"
# Kraken Pro / API, nivel base (feeschedules públicos, 19-12-2026). La app «Consumer» cobra 0,25 %: no sirve.
FEE_MAKER, FEE_TAKER = 0.0002, 0.0005
TRADE_TYPES = {"fill", "liquidation"}  # operaciones del libro; fuera bloques y cierres de contrato


class KrakenRest:
    def __init__(self, http: httpx.AsyncClient | None = None):
        self.http = http

    async def get(self, path: str) -> dict:
        if self.http is not None:
            r = await self.http.get(f"{REST}/{path}", timeout=30)
        else:
            async with httpx.AsyncClient() as h:
                r = await h.get(f"{REST}/{path}", timeout=30)
        r.raise_for_status()
        return r.json()

    async def perp_specs(self) -> dict[str, dict]:
        d = await self.get("instruments")
        return {x["symbol"]: {"ct": float(x.get("contractSize") or 1.0), "tick": float(x["tickSize"])}
                for x in d.get("instruments", [])
                if x.get("symbol", "").startswith("PF_") and x.get("tradeable") and x.get("tickSize")}

    async def perp_tickers(self) -> list[dict]:
        out = []
        for x in (await self.get("tickers")).get("tickers", []):
            if x.get("tag") != "perpetual" or x.get("suspended"):
                continue
            try:
                out.append({"inst": x["symbol"], "bid": float(x["bid"]), "ask": float(x["ask"]),
                            "vol_usd": float(x.get("volumeQuote") or 0.0)})
            except (KeyError, TypeError, ValueError):
                continue
        return out


def parse_message(msg: dict, state: MarketState, now: float | None = None) -> None:
    feed = msg.get("feed")
    if feed == "ticker_lite" and "bid" in msg and "ask" in msg:
        try:
            bid, ask = float(msg["bid"]), float(msg["ask"])
        except (TypeError, ValueError):
            return
        if 0 < bid < ask:
            state.on_quote(Quote(msg["product_id"], bid, ask, 0.0, 0.0, now if now is not None else time.time()))
    elif feed == "trade" and msg.get("type") in TRADE_TYPES:
        try:
            state.on_trade(Trade(msg["product_id"], float(msg["price"]), float(msg["qty"]), msg["side"],
                                 float(msg["time"]) / 1000, str(msg.get("uid", ""))))
        except (KeyError, TypeError, ValueError):
            return
    # trade_snapshot (las 100 últimas al suscribirse) se ignora: son anteriores a cualquier orden nuestra


async def run_ws(state: MarketState, extra: Callable[[], set[str]], url: str = WS_URL) -> None:
    """WebSocket público de Kraken: se suscribe y desuscribe sobre la marcha a lo que devuelve `extra`."""
    import websockets

    backoff = 1.0
    while True:
        try:
            async with websockets.connect(url, ping_interval=20, open_timeout=20, close_timeout=2, max_size=2**22) as ws:
                await ws.send(json.dumps({"event": "subscribe", "feed": "heartbeat"}))  # mantiene viva la conexión
                state.connected = True
                backoff = 1.0
                log.info("WebSocket Kraken conectado")
                subs: set[str] = set()
                last_check = 0.0
                while True:
                    now = time.time()
                    if now - last_check >= 5:
                        last_check = now
                        want = set(extra())
                        add, drop = want - subs, subs - want
                        for feed in ("ticker_lite", "trade"):
                            if add:
                                await ws.send(json.dumps({"event": "subscribe", "feed": feed, "product_ids": sorted(add)}))
                            if drop:
                                await ws.send(json.dumps({"event": "unsubscribe", "feed": feed,
                                                          "product_ids": sorted(drop)}))
                        if add:
                            log.info("WebSocket Kraken: suscrito a %s", ", ".join(sorted(add)))
                        for i in drop:
                            state.quotes.pop(i, None)
                        subs = want
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=5)
                    except asyncio.TimeoutError:
                        continue
                    msg = json.loads(raw)
                    if msg.get("event") == "error":
                        log.error("WebSocket Kraken: %s", msg)
                    else:
                        parse_message(msg, state)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 — reconectar siempre
            log.warning("WebSocket Kraken caído: %s — reconectando en %.0fs", e, backoff)
        state.connected = False
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 60)


class KrakenPerpClient:
    """Un perpetuo concreto de Kraken (p. ej. PF_SOXLUSD): libro, índice, paso de cantidad y funding real."""

    def __init__(self, http: httpx.AsyncClient | None, symbol: str):
        self.rest = KrakenRest(http)
        self.http = http
        self.symbol = symbol
        self.precision: int | None = None

    async def _spec(self) -> None:
        if self.precision is None:
            for x in (await self.rest.get("instruments")).get("instruments", []):
                if x.get("symbol") == self.symbol:
                    self.precision = int(x.get("contractValueTradePrecision") or 0)
                    return
            raise RuntimeError(f"Kraken no tiene {self.symbol}")

    def step(self) -> float:
        """Cantidad mínima (en unidades del subyacente; contrato de 1) que se puede comprar o vender."""
        return 10.0 ** -(self.precision if self.precision is not None else 0)

    async def ticker(self) -> dict:
        await self._spec()
        t = (await self.rest.get(f"tickers/{self.symbol}")).get("ticker") or {}
        if t.get("suspended"):
            raise RuntimeError(f"{self.symbol} suspendido")
        return t

    async def book(self) -> tuple[float, float]:
        t = await self.ticker()
        return float(t["bid"]), float(t["ask"])

    async def index(self) -> float:
        return float((await self.ticker())["indexPrice"])

    async def funding_sum(self, since: float) -> float:
        """Suma del funding relativo (cada hora) desde `since`: positivo = paga el largo."""
        url = f"https://futures.kraken.com/derivatives/api/v4/historicalfundingrates?symbol={self.symbol}"
        if self.http is not None:
            r = await self.http.get(url, timeout=30)
        else:
            async with httpx.AsyncClient() as h:
                r = await h.get(url, timeout=30)
        r.raise_for_status()
        from datetime import datetime
        return sum(float(x.get("relativeFundingRate") or 0.0) for x in r.json().get("rates", [])
                   if datetime.fromisoformat(x["timestamp"].replace("Z", "+00:00")).timestamp() >= since)
