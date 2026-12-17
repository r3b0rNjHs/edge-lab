"""Hyperliquid: ~370 mercados con datos públicos y gratuitos, abiertos 24/7.

Además de cripto, el "dex" xyz (HIP-3) lista perpetuos de acciones (NVDA, AAPL, TSLA…), índices (XYZ100 =
Nasdaq-100, SP500, JP225, KR200…), materias primas (oro, plata, petróleo, gas, cobre, trigo…) y divisas.

Dos capas:
- **Radar** (REST, cada minuto): una foto de todos los mercados con volumen (precio, funding, interés abierto,
  volumen, precios de impacto) en la tabla hl_ctx_1m de la grabadora. Sirve para investigar dónde hay
  oportunidades sin tener que suscribirse a todo.
- **En vivo** (WebSocket): mejor compra/venta y operaciones de una lista corta de mercados, con el prefijo "HL:"
  en MarketState (p. ej. "HL:BTC", "HL:xyz:GOLD").
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

import httpx

from .market import MarketState, Quote, Trade

log = logging.getLogger(__name__)

INFO_URL = "https://api.hyperliquid.xyz/info"
WS_URL = "wss://api.hyperliquid.xyz/ws"
PREFIX = "HL:"
DEXES = ("", "xyz")  # "" = perpetuos de cripto principales


async def contexts(client: httpx.AsyncClient, dex: str = "") -> list[dict]:
    """Foto de todos los mercados de un dex: [{"coin", "mark", "mid", "oracle", "funding", "oi", "vlm", "ib", "ia"}]."""
    body = {"type": "metaAndAssetCtxs"}
    if dex:
        body["dex"] = dex
    r = await client.post(INFO_URL, json=body)
    r.raise_for_status()
    meta, ctxs = r.json()
    out = []
    for u, c in zip(meta["universe"], ctxs):
        if u.get("isDelisted"):
            continue
        try:
            imp = c.get("impactPxs") or [None, None]
            f = lambda x: float(x) if x not in (None, "") else None  # noqa: E731
            out.append({"coin": u["name"], "mark": f(c.get("markPx")), "mid": f(c.get("midPx")),
                        "oracle": f(c.get("oraclePx")), "funding": f(c.get("funding")),
                        "oi": f(c.get("openInterest")), "vlm": f(c.get("dayNtlVlm")) or 0.0,
                        "prev": f(c.get("prevDayPx")),
                        "ib": f(imp[0]), "ia": f(imp[1])})
        except (TypeError, ValueError):
            continue
    return out


SPREAD_MIN_VLM = 1e6  # medidor de spreads (idea mm-hyperliquid): perpetuos de cripto con ≥ 1 M$/día


async def spreads(client: httpx.AsyncClient, rows: list[dict], pause: float = 0.2) -> list[tuple]:
    """Mejor compra y venta de los perpetuos de cripto con volumen: filas para la tabla hl_spread."""
    out = []
    for r in rows:
        if r["vlm"] < SPREAD_MIN_VLM or ":" in r["coin"]:
            continue
        try:
            resp = await client.post(INFO_URL, json={"type": "l2Book", "coin": r["coin"]})
            bids, asks = resp.json()["levels"]
            if bids and asks:
                out.append((int(time.time()), r["coin"], float(bids[0]["px"]), float(asks[0]["px"]),
                            float(bids[0]["sz"]), float(asks[0]["sz"]), r["vlm"]))
        except Exception as e:  # noqa: BLE001
            log.debug("spread %s: %s", r["coin"], e)
        await asyncio.sleep(pause)
    return out


def radar_summary(rows: list[dict], min_volume: float, top: int = 5) -> dict:
    """Resumen para el panel: cuántos mercados hay y cuáles destacan (funding extremo, mayores movimientos)."""
    liquid = [r for r in rows if r["vlm"] >= min_volume and r.get("mark")]
    for r in liquid:
        r["chg"] = (r["mark"] / r["prev"] - 1) if r.get("prev") else None
        r["fund_y"] = r["funding"] * 24 * 365 if r.get("funding") is not None else None  # funding horario
    pick = lambda key, rs: [{"coin": r["coin"], key: r[key], "vlm": r["vlm"]}  # noqa: E731
                            for r in sorted(rs, key=lambda r: -abs(r[key]))[:top]]
    return {"markets": len(rows), "liquid": len(liquid),
            "funding": pick("fund_y", [r for r in liquid if r["fund_y"] is not None]),
            "movers": pick("chg", [r for r in liquid if r["chg"] is not None])}


def parse_ws(msg: dict, state: MarketState) -> None:
    ch, data = msg.get("channel"), msg.get("data")
    if ch == "bbo" and data:
        bid, ask = (data.get("bbo") or [None, None])[:2]
        if bid and ask:
            state.on_quote(Quote(PREFIX + data["coin"], float(bid["px"]), float(ask["px"]), float(bid["sz"]),
                                 float(ask["sz"]), data.get("time", time.time() * 1000) / 1000))
    elif ch == "trades" and data:
        for t in data:
            state.on_trade(Trade(PREFIX + t["coin"], float(t["px"]), float(t["sz"]),
                                 "buy" if t.get("side") == "B" else "sell", t["time"] / 1000, str(t.get("tid", ""))))


async def run_ws(state: MarketState, coins: tuple[str, ...]) -> None:
    import websockets

    backoff = 1.0
    while True:
        try:
            async with websockets.connect(WS_URL, ping_interval=None, open_timeout=20, close_timeout=2, max_size=2**22) as ws:
                for coin in coins:
                    for kind in ("bbo", "trades"):
                        await ws.send(json.dumps({"method": "subscribe", "subscription": {"type": kind, "coin": coin}}))
                log.info("Hyperliquid conectado (%d mercados en vivo)", len(coins))
                backoff = 1.0
                last = time.time()
                while True:
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=20)
                    except asyncio.TimeoutError:
                        raw = None
                    if time.time() - last > 45:
                        await ws.send(json.dumps({"method": "ping"}))
                        last = time.time()
                    if raw:
                        msg = json.loads(raw)
                        if msg.get("channel") == "error":
                            log.warning("Hyperliquid: %s", msg.get("data"))
                        else:
                            parse_ws(msg, state)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 — reconectar siempre
            log.warning("Hyperliquid desconectado: %s — reconectando en %.0fs", e, backoff)
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 60)


async def run_rest(state: MarketState, coins: tuple[str, ...], client: httpx.AsyncClient, interval: float = 2.0) -> None:
    """Alternativa sin WebSocket (pruebas): libro de cada mercado cada `interval` segundos."""
    while True:
        for coin in coins:
            try:
                r = await client.post(INFO_URL, json={"type": "l2Book", "coin": coin})
                levels = r.json()["levels"]
                if levels[0] and levels[1]:
                    b, a = levels[0][0], levels[1][0]
                    state.on_quote(Quote(PREFIX + coin, float(b["px"]), float(a["px"]), float(b["sz"]), float(a["sz"]),
                                         time.time()))
            except Exception as e:  # noqa: BLE001
                log.debug("Hyperliquid REST %s: %s", coin, e)
        await asyncio.sleep(interval)
