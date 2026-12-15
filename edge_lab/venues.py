"""Precios en directo de otros exchanges (Kraken y Bitvavo) para medir el arbitraje entre exchanges.

Las cotizaciones se guardan en el mismo MarketState que las de OKX, con el nombre del exchange delante:
"KRAKEN:BTC-EUR", "BITVAVO:ETH-EUR". Solo datos públicos: no hace falta cuenta.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime

import httpx

from .market import MarketState, Quote, Trade

log = logging.getLogger(__name__)

KRAKEN_WS = "wss://ws.kraken.com/v2"
BITVAVO_WS = "wss://ws.bitvavo.com/v2/"


def kraken_symbol(pair: str) -> str:
    return pair.replace("-", "/")  # BTC-EUR -> BTC/EUR


def _iso_ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def parse_kraken(msg: dict, state: MarketState, now: float | None = None) -> None:
    """Mensajes de Kraken (API v2): ticker (mejor precio), trade (operaciones reales) y status (estado del sistema)."""
    ch = msg.get("channel")
    if ch == "status":
        for d in msg.get("data") or []:
            if d.get("system"):
                state.venue_status["KRAKEN"] = d["system"]
        return
    if ch == "trade" and msg.get("type") in ("snapshot", "update"):
        for d in msg.get("data") or []:
            try:
                state.on_trade(Trade(f"KRAKEN:{d['symbol'].replace('/', '-')}", float(d["price"]), float(d["qty"]),
                                     d.get("side", ""), _iso_ts(d["timestamp"]), str(d.get("trade_id", ""))))
            except (KeyError, TypeError, ValueError):
                continue
        return
    if ch != "ticker" or msg.get("type") not in ("snapshot", "update"):
        return
    now = now or time.time()
    for d in msg.get("data") or []:
        try:
            pair = d["symbol"].replace("/", "-")
            q = Quote(f"KRAKEN:{pair}", float(d["bid"]), float(d["ask"]), float(d.get("bid_qty") or 0),
                      float(d.get("ask_qty") or 0), now)
        except (KeyError, TypeError, ValueError):
            continue
        if q.bid > 0 and q.ask > 0:
            state.on_quote(q)


class BitvavoBook:
    """Bitvavo manda en sus actualizaciones solo los campos que cambian: hay que combinarlos."""

    def __init__(self) -> None:
        self.books: dict[str, dict] = {}

    def parse(self, msg: dict, state: MarketState, now: float | None = None) -> None:
        if msg.get("event") == "trade" and "market" in msg:
            try:
                state.on_trade(Trade(f"BITVAVO:{msg['market']}", float(msg["price"]), float(msg["amount"]),
                                     msg.get("side", ""), float(msg["timestamp"]) / 1000, str(msg.get("id", ""))))
            except (KeyError, TypeError, ValueError):
                pass
            return
        if msg.get("event") != "ticker" or "market" not in msg:
            return
        b = self.books.setdefault(msg["market"], {})
        for k in ("bestBid", "bestBidSize", "bestAsk", "bestAskSize"):
            if msg.get(k) not in (None, ""):
                b[k] = float(msg[k])
        if "bestBid" in b and "bestAsk" in b:
            state.on_quote(Quote(f"BITVAVO:{msg['market']}", b["bestBid"], b["bestAsk"], b.get("bestBidSize", 0.0),
                                 b.get("bestAskSize", 0.0), now or time.time()))


async def _ws_loop(name: str, url: str, subscribe: dict | list[dict], handle) -> None:
    import websockets

    backoff = 1.0
    while True:
        try:
            async with websockets.connect(url, ping_interval=20, open_timeout=20, close_timeout=2, max_size=2**22) as ws:
                for sub in subscribe if isinstance(subscribe, list) else [subscribe]:
                    await ws.send(json.dumps(sub))
                log.info("%s conectado", name)
                backoff = 1.0
                async for raw in ws:
                    try:
                        msg = json.loads(raw)
                    except ValueError:
                        continue
                    if isinstance(msg, dict):
                        handle(msg)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 — reconectar siempre
            log.warning("%s desconectado: %s (reintento en %.0f s)", name, e, backoff)
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 60)


async def run_kraken_ws(state: MarketState, pairs: tuple[str, ...]) -> None:
    syms = [kraken_symbol(p) for p in pairs]
    sub = [{"method": "subscribe", "params": {"channel": "ticker", "symbol": syms, "event_trigger": "bbo"}},
           {"method": "subscribe", "params": {"channel": "trade", "symbol": syms, "snapshot": False}}]
    await _ws_loop("Kraken", KRAKEN_WS, sub, lambda m: parse_kraken(m, state))


async def run_bitvavo_ws(state: MarketState, markets: tuple[str, ...]) -> None:
    book = BitvavoBook()
    sub = {"action": "subscribe", "channels": [{"name": "ticker", "markets": list(markets)},
                                                {"name": "trades", "markets": list(markets)}]}
    await _ws_loop("Bitvavo", BITVAVO_WS, sub, lambda m: book.parse(m, state))


async def run_rest(state: MarketState, kraken_pairs: tuple[str, ...], bitvavo_markets: tuple[str, ...],
                   interval: float = 2.0) -> None:
    """Sondeo REST (para pruebas: el WebSocket es más rápido y completo)."""
    kraken_alias = {"BTC": "XBT"}
    async with httpx.AsyncClient(timeout=10, headers={"User-Agent": "edge-lab/0.1"}, trust_env=True) as c:
        while True:
            now = time.time()
            try:
                if kraken_pairs:
                    names = {}
                    for p in kraken_pairs:
                        base, quote = p.split("-")
                        names[kraken_alias.get(base, base) + quote] = p
                    r = (await c.get("https://api.kraken.com/0/public/Ticker",
                                     params={"pair": ",".join(names)})).json()
                    for key, d in (r.get("result") or {}).items():
                        # Kraken devuelve nombres antiguos: XXBTZEUR, XETHZEUR (y XBTUSDT, ETHUSDT tal cual)
                        norm = key[1:4] + key[5:] if len(key) == 8 and key[0] in "XZ" and key[4] in "XZ" else key
                        pair = names.get(norm)
                        if pair is None:
                            continue
                        state.on_quote(Quote(f"KRAKEN:{pair}", float(d["b"][0]), float(d["a"][0]),
                                             float(d["b"][2]), float(d["a"][2]), time.time()))
                for m in bitvavo_markets:
                    d = (await c.get("https://api.bitvavo.com/v2/ticker/book", params={"market": m})).json()
                    state.on_quote(Quote(f"BITVAVO:{m}", float(d["bid"]), float(d["ask"]), float(d["bidSize"]),
                                         float(d["askSize"]), time.time()))
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
                log.warning("REST de otros exchanges: %s", e)
            await asyncio.sleep(max(0.0, interval - (time.time() - now)))
