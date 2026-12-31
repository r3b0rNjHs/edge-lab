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


MM_PREFIX = "LT:"  # nombre de los perpetuos de Lighter en el MarketState de la micro (LT:DOGE)


def next_hour(now: float) -> float:
    return (int(now // 3600) + 1) * 3600.0


class LighterFeed:
    """Un WebSocket para todo el proceso (canales públicos, sin clave):
    - `market_stats` con `market_ids`: mejor compra y venta, marca, índice, volumen de 24 h y funding estimado de la hora en curso,
      de los mercados fijos (`coins`, las acciones de las IBS) y, si hay micro, de todos los perpetuos con ≥ `scan_volume` $ al día
      (los ~70 líquidos son ~10 kB/s);
    - para la micro (`mm_state` y `wanted`): `ticker/{id}` (mejor precio con tamaños) y `trade/{id}` (cada operación) de lo que pide,
      que se suscriben y desuscriben sobre la marcha, y el funding de esos mercados para el FundingSettler.
    """

    def __init__(self, http: httpx.AsyncClient | None, coins: list[str], mm_state=None, wanted=None, scan_volume: float = 0.5e6):
        self.rest = LighterRest(http)
        self.coins = sorted({SYMBOL.get(c, c) for c in coins})
        self.mm_state = mm_state
        self.wanted = wanted or (lambda: set())
        self.scan_volume = scan_volume
        self.stats: dict[str, dict] = {}  # símbolo de Lighter -> {"bid", "ask", "mark", "index", "vol", "fr", "ts"}
        self.ids: dict[int, str] = {}  # market_id -> símbolo, de lo suscrito a market_stats
        self.sym_ids: dict[str, int] = {}  # símbolo -> market_id, de todos los perpetuos activos
        self.connected = False
        self.reconnects = 0

    # --- lectura ---
    def quote(self, coin: str, max_age: float = 30, now: float | None = None) -> tuple[float, float] | None:
        s = self.stats.get(SYMBOL.get(coin, coin))
        if not s or not s.get("bid") or not s.get("ask") or (now or time.time()) - s["ts"] > max_age:
            return None
        return s["bid"], s["ask"]

    def index(self, coin: str, max_age: float = 120) -> float | None:
        s = self.stats.get(SYMBOL.get(coin, coin))
        return s.get("index") if s and time.time() - s["ts"] <= max_age else None

    async def perp_specs(self) -> dict[str, dict]:
        """Para el escáner de la micro: LT:SÍMBOLO -> {"ct": 1, "tick": salto de precio, "sz": decimales de la cantidad}."""
        return {MM_PREFIX + sym: {"ct": 1.0, "tick": 10.0 ** -int(m["price_decimals"]), "sz": int(m["size_decimals"])}
                for sym, m in (await self.rest.details()).items()}

    async def perp_tickers(self, now: float | None = None, max_age: float = 30) -> list[dict]:
        """Para el escáner de la micro: mejor compra y venta (WebSocket) y volumen de 24 h de los perpetuos seguidos."""
        now = now or time.time()
        return [{"inst": MM_PREFIX + sym, "bid": s["bid"], "ask": s["ask"], "vol_usd": s.get("vol") or 0.0}
                for sym, s in self.stats.items()
                if s.get("bid") and s.get("ask") and now - s["ts"] <= max_age and s.get("vol") is not None]

    async def history_minutes(self, inst: str, since: float, until: float) -> list[tuple[int, float, float, float, float]]:
        """Velas de 1 min cerradas entre `since` y `until` (s): (inicio, apertura, máximo, mínimo, cierre), de antigua a reciente.
        Como mucho 24 h hacia atrás, como en OKX (para el reinicio de la micro)."""
        since = max(since, until - 86400)
        mid = (await self.rest.market(inst[len(MM_PREFIX):]))["market_id"]
        out: dict[int, tuple] = {}
        t0 = int(since // 60) * 60 - 60
        while t0 < until:
            t1 = min(until, t0 + 480 * 60)
            d = await self.rest.get("candles", {"market_id": mid, "resolution": "1m", "start_timestamp": int(t0 * 1000),
                                                "end_timestamp": int(t1 * 1000), "count_back": 500})
            for c in d.get("c") or []:
                t = int(c["t"]) // 1000
                if since - 60 < t and t + 60 <= until and "c" in c:
                    cl = float(c["c"])
                    out[t] = (t, float(c.get("o", cl)), float(c.get("h", cl)), float(c.get("l", cl)), cl)
            t0 = t1
        return sorted(out.values())

    # --- mensajes ---
    def apply(self, msg: dict, now: float) -> None:
        ch = str(msg.get("channel", ""))
        if ch.startswith("ticker:"):
            self._ticker(msg, now)
            return
        if ch.startswith("trade:"):
            if msg.get("type", "").startswith("update/"):  # la foto al suscribirse es anterior a cualquier orden nuestra
                self._trades(msg)
            return
        ms = msg.get("market_stats")
        if not isinstance(ms, dict):
            return
        rows = ms.values() if "market_id" not in ms else [ms]
        for r in rows:
            if not isinstance(r, dict) or r.get("market_id") not in self.ids:
                continue
            sym = self.ids[r["market_id"]]
            s = self.stats.setdefault(sym, {})
            for k, f in (("best_bid_price", "bid"), ("best_ask_price", "ask"), ("mark_price", "mark"), ("index_price", "index"),
                         ("daily_quote_token_volume", "vol"), ("current_funding_rate", "fr")):
                if r.get(k) not in (None, ""):
                    s[f] = float(r[k])
            s["ts"] = now
            if self.mm_state is not None and "fr" in s:
                from .market import Funding
                self.mm_state.on_funding(Funding(MM_PREFIX + sym, s["fr"] / 100, next_hour(now), now))

    def _ticker(self, msg: dict, now: float) -> None:
        t = msg.get("ticker") or {}
        sym = t.get("s") or self.ids.get(int(str(msg["channel"]).split(":")[1]), "")
        try:
            bid, ask = float(t["b"]["price"]), float(t["a"]["price"])
            bsz, asz = float(t["b"]["size"]), float(t["a"]["size"])
        except (KeyError, TypeError, ValueError):
            return
        if self.mm_state is not None and sym and 0 < bid < ask:
            from .market import Quote
            self.mm_state.on_quote(Quote(MM_PREFIX + sym, bid, ask, bsz, asz, now))

    def _trades(self, msg: dict) -> None:
        if self.mm_state is None:
            return
        from .market import Trade
        for t in msg.get("trades") or []:
            if t.get("type") not in ("trade", "liquidation"):
                continue
            try:
                # is_maker_ask: el que estaba puesto vendía, así que el agresor compró
                self.mm_state.on_trade(Trade(MM_PREFIX + t["market_symbol"], float(t["price"]), float(t["size"]),
                                             "buy" if t.get("is_maker_ask") else "sell", float(t["timestamp"]) / 1000,
                                             str(t.get("trade_id", ""))))
            except (KeyError, TypeError, ValueError):
                continue

    # --- conexión ---
    async def _stats_ids(self) -> dict[int, str]:
        det = await self.rest.details()
        self.sym_ids = {sym: m["market_id"] for sym, m in det.items()}
        ids = {det[c]["market_id"]: c for c in self.coins if c in det}
        if self.mm_state is not None:
            ids.update({m["market_id"]: sym for sym, m in det.items() if (m.get("daily_quote_token_volume") or 0) >= self.scan_volume})
        return ids

    async def run(self) -> None:
        while True:
            try:
                self.ids = await self._stats_ids()
                async with websockets.connect(WS_URL, ping_interval=30, open_timeout=20, close_timeout=2, max_size=2**22) as ws:
                    await ws.send(json.dumps({"type": "subscribe", "channel": "market_stats",
                                              "market_ids": sorted(self.ids), "partial": True}))
                    self.connected = True
                    if self.mm_state is not None:
                        self.mm_state.connected = True
                    subs: set[int] = set()
                    last_check, last_ids = 0.0, time.time()
                    while True:
                        now = time.time()
                        if now - last_check >= 5:
                            last_check = now
                            want = {self.sym_ids[i[len(MM_PREFIX):]] for i in self.wanted()
                                    if i.startswith(MM_PREFIX) and i[len(MM_PREFIX):] in self.sym_ids}
                            for mid in sorted(want - subs):
                                for ch in ("ticker", "trade"):
                                    await ws.send(json.dumps({"type": "subscribe", "channel": f"{ch}/{mid}"}))
                            for mid in sorted(subs - want):
                                for ch in ("ticker", "trade"):
                                    await ws.send(json.dumps({"type": "unsubscribe", "channel": f"{ch}/{mid}"}))
                                if self.mm_state is not None:
                                    self.mm_state.quotes.pop(MM_PREFIX + self.sym_ids_rev(mid), None)
                            subs = want
                            if now - last_ids > 3600:  # cada hora, los perpetuos que pasan el volumen
                                last_ids = now
                                new = await self._stats_ids()
                                add = sorted(set(new) - set(self.ids))
                                self.ids.update(new)
                                if add:
                                    await ws.send(json.dumps({"type": "subscribe", "channel": "market_stats",
                                                              "market_ids": add, "partial": True}))
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=5)
                        except asyncio.TimeoutError:
                            continue
                        m = json.loads(raw)
                        if m.get("error"):
                            log.warning("[lighter] %s", m["error"])
                        self.apply(m, time.time())
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("[lighter] WebSocket: %s", e)
            self.connected = False
            if self.mm_state is not None:
                self.mm_state.connected = False
            self.reconnects += 1
            await asyncio.sleep(min(60, 5 * self.reconnects))

    def sym_ids_rev(self, mid: int) -> str:
        return next((s for s, i in self.sym_ids.items() if i == mid), "")
