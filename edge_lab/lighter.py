"""Datos públicos de Lighter (DEX de perpetuos; idea lighter-coste-cero, RESULTS §213). Sin claves: solo papel.

Leído en su documentación oficial (docs.lighter.xyz, 31-12-2026):
- Cuentas estándar: 0 % maker y 0 % taker en perpetuos y contado; el taker y las cancelaciones llevan 300 ms de retraso.
- REST https://mainnet.zklighter.elliot.ai/api/v1: **60 peticiones por minuto y por IP** sin cuenta de pago. Por eso el libro y
  los precios llegan por WebSocket y el REST se reserva para velas, funding y la lista de mercados (con un freno de ritmo).
- WebSocket wss://mainnet.zklighter.elliot.ai/stream: el canal `market_stats` con `market_ids` (hasta 500) y `partial: true` da
  mejor compra y venta, precio de marca, índice y funding de los mercados pedidos (los 256 a la vez son ~84 kB/s; los ~30
  nuestros, ~4 kB/s). Hay que mandar algo cada 2 min (los ping del protocolo valen y no cuentan en el límite de mensajes).
- Velas: /candles (hasta 500 por llamada; t en ms; o, h, l, c en minúsculas). Funding: /fundings, cada hora, `rate` en % por
  hora; si es positivo pagan los largos (en las pruebas solo aparece `direction` = "long": se toma como que paga el largo,
  y "short" como que cobra).
- Claves de API (para el dinero real, no aquí): una clave con lista de mercados no puede retirar (error 71003).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

import httpx
import websockets

log = logging.getLogger(__name__)

REST = "https://mainnet.zklighter.elliot.ai/api/v1"
WS_URL = "wss://mainnet.zklighter.elliot.ai/stream?readonly=true"
FEE_MAKER = FEE_TAKER = 0.0  # cuenta estándar (docs «Trading fees», 31-12-2026)
MAX_PER_MIN = 40  # nuestro tope de REST (el de Lighter es 60 por IP; la grabadora de la cola usa ~28 cuando corre)
SYMBOL = {"PEPE": "1000PEPE", "BONK": "1000BONK"}  # nuestro nombre -> el de Lighter (precio ×1000)


class LighterRest:
    """REST con un freno de ritmo común a todo el proceso (el límite es por IP)."""

    _stamps: list[float] = []
    _lock = asyncio.Lock()
    _details: dict | None = None
    _details_ts = 0.0

    def __init__(self, http: httpx.AsyncClient | None):
        self.http = http

    async def get(self, path: str, params: dict | None = None) -> dict:
        async with LighterRest._lock:
            now = time.time()
            LighterRest._stamps = [t for t in LighterRest._stamps if t > now - 60]
            if len(LighterRest._stamps) >= MAX_PER_MIN:
                await asyncio.sleep(60 - (now - LighterRest._stamps[0]) + 0.1)
            LighterRest._stamps.append(time.time())
        r = await self.http.get(f"{REST}/{path}", params=params, timeout=20, headers={"User-Agent": "edge-lab"})
        r.raise_for_status()
        d = r.json()
        if d.get("code") not in (None, 200):
            raise RuntimeError(f"Lighter {path}: {d.get('code')} {d.get('message')}")
        return d

    async def details(self, max_age: float = 6 * 3600) -> dict[str, dict]:
        """Mercados perpetuos activos: símbolo de Lighter -> ficha (market_id, decimales, mínimos, márgenes)."""
        if LighterRest._details is None or time.time() - LighterRest._details_ts > max_age:
            d = await self.get("orderBookDetails")
            LighterRest._details = {m["symbol"]: m for m in d["order_book_details"]
                                    if m.get("market_type") == "perp" and m.get("status") == "active"}
            LighterRest._details_ts = time.time()
        return LighterRest._details

    async def market(self, coin: str) -> dict:
        return (await self.details())[SYMBOL.get(coin, coin)]

    async def candles_1m(self, coin: str, now: float, n: int = 6) -> list[tuple[int, float, float]]:
        """Velas de 1 min CERRADAS: (apertura en s, mínimo, cierre), de la más antigua a la más nueva."""
        mid = (await self.market(coin))["market_id"]
        d = await self.get("candles", {"market_id": mid, "resolution": "1m", "start_timestamp": int((now - 60 * (n + 1)) * 1000),
                                       "end_timestamp": int(now * 1000), "count_back": n + 1})
        out = []
        for c in d.get("c") or []:
            t = int(c["t"]) // 1000
            if t + 60 <= now and "l" in c and "c" in c:
                out.append((t, float(c["l"]), float(c["c"])))
        return sorted(out)

    async def funding_paid_by_long(self, coin: str, since: float, now: float | None = None) -> float:
        """Suma (en fracción del nocional) de lo que pagó un largo desde `since` (positivo = pagó)."""
        now = now or time.time()
        mid = (await self.market(coin))["market_id"]
        d = await self.get("fundings", {"market_id": mid, "resolution": "1h", "start_timestamp": int(since),
                                        "end_timestamp": int(now), "count_back": 0})
        tot = 0.0
        for f in d.get("fundings") or []:
            if since < int(f["timestamp"]) <= now:
                r = float(f["rate"]) / 100
                tot += r if f.get("direction", "long") == "long" else -r
        return tot


class LighterFeed:
    """Un WebSocket para todo el proceso: mejor compra y venta, marca e índice de los mercados pedidos."""

    def __init__(self, http: httpx.AsyncClient | None, coins: list[str]):
        self.rest = LighterRest(http)
        self.coins = sorted(set(coins))
        self.stats: dict[str, dict] = {}  # símbolo nuestro -> {"bid", "ask", "mark", "index", "ts"}
        self.ids: dict[int, str] = {}
        self.connected = False
        self.reconnects = 0

    def quote(self, coin: str, max_age: float = 30, now: float | None = None) -> tuple[float, float] | None:
        s = self.stats.get(coin)
        if not s or not s.get("bid") or not s.get("ask") or (now or time.time()) - s["ts"] > max_age:
            return None
        return s["bid"], s["ask"]

    def index(self, coin: str, max_age: float = 120) -> float | None:
        s = self.stats.get(coin)
        return s.get("index") if s and time.time() - s["ts"] <= max_age else None

    def apply(self, msg: dict, now: float) -> None:
        ms = msg.get("market_stats")
        if not isinstance(ms, dict):
            return
        rows = ms.values() if "market_id" not in ms else [ms]
        for r in rows:
            if not isinstance(r, dict) or r.get("market_id") not in self.ids:
                continue
            s = self.stats.setdefault(self.ids[r["market_id"]], {})
            for k, f in (("best_bid_price", "bid"), ("best_ask_price", "ask"), ("mark_price", "mark"), ("index_price", "index")):
                if r.get(k) not in (None, ""):
                    s[f] = float(r[k])
            s["ts"] = now

    async def run(self) -> None:
        while True:
            try:
                det = await self.rest.details()
                self.ids = {det[SYMBOL.get(c, c)]["market_id"]: c for c in self.coins if SYMBOL.get(c, c) in det}
                async with websockets.connect(WS_URL, ping_interval=30, open_timeout=20, close_timeout=2, max_size=2**22) as ws:
                    await ws.send(json.dumps({"type": "subscribe", "channel": "market_stats",
                                              "market_ids": sorted(self.ids), "partial": True}))
                    self.connected = True
                    async for raw in ws:
                        m = json.loads(raw)
                        if m.get("error"):
                            log.warning("[lighter] %s", m["error"])
                        self.apply(m, time.time())
            except Exception as e:  # noqa: BLE001
                log.warning("[lighter] WebSocket: %s", e)
            self.connected = False
            self.reconnects += 1
            await asyncio.sleep(min(60, 5 * self.reconnects))
