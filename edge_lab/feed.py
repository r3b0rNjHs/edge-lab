"""Alimentación de datos de mercado: WebSocket (producción) o sondeo REST (pruebas)."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Callable

from .market import Funding, Liquidation, MarketState, Quote, Trade
from .okx import OkxError, OkxRest

log = logging.getLogger(__name__)

WS_URL = "wss://ws.okx.com:8443/ws/v5/public"
WS_EEA_URL = "wss://wseea.okx.com/ws/v5/public"  # OKX Europe (X-Perps); el 443, el 8443 no siempre llega


def parse_ws_message(msg: dict, state: MarketState) -> None:
    """Convierte un mensaje del WebSocket público de OKX en eventos del estado de mercado."""
    arg = msg.get("arg") or {}
    channel = arg.get("channel")
    data = msg.get("data") or []
    now = time.time()
    if channel == "bbo-tbt":
        inst = arg["instId"]
        for d in data:
            if not d.get("bids") or not d.get("asks"):
                continue
            state.on_quote(
                Quote(
                    inst,
                    float(d["bids"][0][0]),
                    float(d["asks"][0][0]),
                    float(d["bids"][0][1]),
                    float(d["asks"][0][1]),
                    now,
                )
            )
    elif channel == "books5":
        inst = arg["instId"]
        for d in data:
            b, a = d.get("bids") or [], d.get("asks") or []
            if b and a:
                state.depth5[inst] = (sum(float(x[1]) for x in b[:5]), sum(float(x[1]) for x in a[:5]), now)
    elif channel == "trades":
        for d in data:
            state.on_trade(
                Trade(d["instId"], float(d["px"]), float(d["sz"]), d["side"], int(d["ts"]) / 1000, d.get("tradeId", ""))
            )
    elif channel == "liquidation-orders":
        for block in data:
            for d in block.get("details", []):
                state.on_liquidation(
                    Liquidation(
                        block["instId"], d["side"], d.get("posSide", ""), float(d["bkPx"]), float(d["sz"]), int(d["ts"]) / 1000
                    )
                )
    elif channel == "funding-rate":
        for d in data:
            state.on_funding(
                Funding(d["instId"], float(d["fundingRate"]), int(d["fundingTime"]) / 1000, int(d.get("ts") or 0) / 1000 or now)
            )


def _inst_args(insts) -> list[dict]:
    # books5 solo en las monedas que cambian (las del escáner de las microtransacciones): desequilibrio en 5 niveles (§104)
    return ([{"channel": "bbo-tbt", "instId": i} for i in insts] + [{"channel": "trades", "instId": i} for i in insts]
            + [{"channel": "books5", "instId": i} for i in insts]
            + [{"channel": "funding-rate", "instId": i} for i in insts if i.endswith("-SWAP") or "_XPERP-" in i])


async def run_ws(state: MarketState, instruments: tuple[str, ...], funding_insts: tuple[str, ...],
                 extra: Callable[[], set[str]] | None = None, url: str = WS_URL, liquidations: bool = True) -> None:
    """WebSocket público de OKX. `extra` devuelve instrumentos que cambian con el tiempo (p. ej. los que elige el
    escáner del market making v2): se suscriben y desuscriben sobre la marcha."""
    import websockets

    args = [{"channel": "bbo-tbt", "instId": i} for i in instruments]
    args += [{"channel": "trades", "instId": i} for i in instruments]
    args += [{"channel": "funding-rate", "instId": i} for i in funding_insts]
    if liquidations:
        args.append({"channel": "liquidation-orders", "instType": "SWAP"})
    fixed = set(instruments)
    backoff = 1.0
    while True:
        try:
            async with websockets.connect(url, ping_interval=None, open_timeout=20, close_timeout=2, max_size=2**22) as ws:
                if args:
                    await ws.send(json.dumps({"op": "subscribe", "args": args}))
                state.connected = True
                backoff = 1.0
                log.info("WebSocket %s conectado (%d canales)", url.split("/")[2], len(args))
                dynamic: set[str] = set()
                last_rx = last_check = time.time()
                while True:
                    now = time.time()
                    if extra is not None and now - last_check >= 5:
                        last_check = now
                        want = set(extra()) - fixed
                        add, drop = want - dynamic, dynamic - want
                        if add:
                            await ws.send(json.dumps({"op": "subscribe", "args": _inst_args(sorted(add))}))
                            log.info("WebSocket %s: suscrito a %s", url.split("/")[2], ", ".join(sorted(add)))
                        if drop:
                            await ws.send(json.dumps({"op": "unsubscribe", "args": _inst_args(sorted(drop))}))
                            for i in drop:
                                state.quotes.pop(i, None)
                        dynamic = want
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=5)
                    except asyncio.TimeoutError:
                        if time.time() - last_rx > 25:
                            await ws.send("ping")  # OKX cierra la conexión tras 30 s sin tráfico
                            last_rx = time.time()
                        continue
                    last_rx = time.time()
                    if raw == "pong":
                        continue
                    msg = json.loads(raw)
                    if msg.get("event") == "error":
                        log.error("WebSocket error: %s", msg)
                    elif "data" in msg:
                        parse_ws_message(msg, state)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 — reconectar siempre
            log.warning("WebSocket %s caído: %s — reconectando en %.0fs", url.split("/")[2], e, backoff)
        state.connected = False
        await asyncio.sleep(backoff)
        backoff = min(backoff * 2, 60)


async def run_rest(
    state: MarketState, rest: OkxRest, instruments: tuple[str, ...], funding_insts: tuple[str, ...], interval: float = 1.0,
    extra: Callable[[], set[str]] | None = None,
) -> None:
    """Sondeo REST: menos completo que el WebSocket (puede perder operaciones en ráfagas)."""
    last_trade: dict[str, int] = {}
    seen_liq: set[tuple] = set()
    tick = 0
    while True:
        started = time.time()
        try:
            current = tuple(dict.fromkeys(instruments + tuple(sorted(extra() if extra else ()))))
            for inst in current:
                q = await rest.quote(inst)
                state.on_quote(Quote(q.inst, q.bid, q.ask, q.bid_sz, q.ask_sz, time.time()))
                trades = await rest.trades(inst)
                if inst not in last_trade:  # al arrancar no se reinyecta el histórico
                    last_trade[inst] = max((int(t.trade_id) for t in trades), default=0)
                    continue
                for t in trades:
                    tid = int(t.trade_id)
                    if tid > last_trade[inst]:
                        state.on_trade(t)
                        last_trade[inst] = tid
            if tick % 60 == 0:
                for inst in funding_insts:
                    state.on_funding(await rest.funding(inst))
                for inst in (i for i in instruments if i.endswith("-SWAP")):
                    family = inst.removesuffix("-SWAP")
                    for liq in await rest.liquidations(family):
                        key = (liq.inst, liq.ts, liq.px, liq.sz)
                        if key not in seen_liq:
                            seen_liq.add(key)
                            if tick > 0:
                                state.on_liquidation(liq)
            state.connected = True
        except OkxError as e:
            state.connected = False
            log.warning("REST: %s", e)
        tick += 1
        if len(seen_liq) > 50_000:
            seen_liq.clear()
        await asyncio.sleep(max(0.0, interval - (time.time() - started)))
