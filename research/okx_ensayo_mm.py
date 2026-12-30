"""Ensayo de la mecánica de las micro con órdenes de verdad, en la cuenta de prueba de OKX Europe (30-12-2026).

La «v16 en X-Perps (prueba)» casi no puede operar en la cuenta de prueba: las monedas que elige la v16 (pequeñas, de spread ancho) no
existen allí. Este ensayo usa EL MISMO código que mandará las órdenes de verdad (`edge_lab/mm_real.py`) en una moneda que sí está
(DOGE por defecto) y recorre el ciclo entero, comprobando cada paso con OKX:

1. poner una orden «solo maker» lejos del precio, moverla un tick y quitarla;
2. una entrada: compra «solo maker» al mejor precio de compra; si en 90 s no se llena, se quita y se entra a mercado (solo en el ensayo:
   lo que se prueba es lo que viene después). La estrategia apunta la entrada con el precio y la comisión de OKX;
3. la orden de cierre que pone la estrategia (venta «solo maker», solo para reducir);
4. un stop: cierre a mercado, solo para reducir; la estrategia apunta el viaje cuando OKX confirma el llenado;
5. cuadre: posición de OKX = posición de la estrategia = 0 y ninguna orden del ensayo puesta.

Solo en el modo de prueba (dinero de juguete): necesita EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE en el .env. Usa un registro aparte
(data/ensayo_mm.sqlite), no el del bot. Sus órdenes llevan el prefijo «ens» y el bot no las toca.

Uso (en el VPS, como deploy):  .venv/bin/python research/okx_ensayo_mm.py [MONEDA]
"""

from __future__ import annotations

import asyncio
import json
import socket
import sys
import time
from pathlib import Path

import httpx
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.config import Settings  # noqa: E402
from edge_lab.ledger import Ledger  # noqa: E402
from edge_lab.market import MarketState, Quote  # noqa: E402
from edge_lab.mm_real import HOST, WS, MarketMakerV16XPerpReal, OkxMMBridge, ws_sign  # noqa: E402
from edge_lab.strategies.market_maker_v2 import MMOrder, SpreadScanner  # noqa: E402

RESULT: list[tuple[str, bool, str]] = []


def paso(nombre: str, ok: bool, detalle: str = "") -> None:
    RESULT.append((nombre, ok, detalle))
    print(f"  {'✅' if ok else '❌'} {nombre}{' · ' + detalle if detalle else ''}", flush=True)


async def main(coin: str) -> None:
    root = Path(__file__).resolve().parents[1]
    s = Settings.from_env(root)
    if not (s.okx_demo_key and s.okx_demo_secret and s.okx_demo_passphrase):
        print("Falta la clave del modo de prueba (EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE en el .env).")
        return
    data = Path(s.data_dir)
    db = data / "ensayo_mm.sqlite"
    db.unlink(missing_ok=True)
    ledger = Ledger(db)
    market = MarketState()
    strat = MarketMakerV16XPerpReal(ledger, market, SpreadScanner(ledger), 100.0, 0.0002, 0.0005)
    http = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
    b = OkxMMBridge(strat, "demo", s.okx_demo_key, s.okx_demo_secret, s.okx_demo_passphrase, data / "ensayo_sin_parar",
                    max_usd=35.0, http=http)
    b.prefix = "ens"
    inst = f"{coin}-USD_UM_XPERP"
    sp = await b.spec(inst)
    if not sp:
        print(f"{coin} no tiene X-Perp en la cuenta de prueba.")
        return
    print(f"Ensayo en {sp['id']} (cuenta de prueba): contrato {sp['ct']} {coin}, tick {sp['tick']}")

    async def book() -> tuple[float, float]:
        r = await http.get(f"{HOST}/api/v5/market/ticker", params={"instId": sp["id"]},
                           headers={"x-simulated-trading": "1"}, timeout=20)
        t = r.json()["data"][0]
        return float(t["bidPx"]), float(t["askPx"])

    async def pending() -> list[dict]:
        return [o for o in await b.rest("GET", "trade/orders-pending", {"instId": sp["id"]})
                if (o.get("clOrdId") or "").startswith("ens")]

    async def wait(cond, secs: float) -> bool:
        end = time.time() + secs
        while time.time() < end:
            if cond():
                return True
            await asyncio.sleep(0.1)
        return cond()

    async with websockets.connect(WS["demo"], ping_interval=20, open_timeout=20, family=socket.AF_INET) as ws:
        ts = str(int(time.time()))
        await ws.send(json.dumps({"op": "login", "args": [{"apiKey": s.okx_demo_key, "passphrase": s.okx_demo_passphrase,
                                                           "timestamp": ts, "sign": ws_sign(s.okx_demo_secret, ts)}]}))
        r = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
        paso("entrar en el WebSocket privado de prueba", r.get("event") == "login" and r.get("code") == "0", r.get("msg", ""))
        if r.get("code") != "0":
            return
        await ws.send(json.dumps({"op": "subscribe", "args": [{"channel": "orders", "instType": "FUTURES"}]}))
        b.ws = ws

        async def reader():
            async for raw in ws:
                if raw != "pong":
                    m = json.loads(raw)
                    if m.get("event") == "error":
                        print("   OKX:", m)
                    b.on_message(m)
        rd = asyncio.create_task(reader())
        await asyncio.sleep(1)
        pos0 = (await b.okx_positions()).get(inst, 0.0)
        if pos0:
            print(f"   La cuenta de prueba ya tiene {pos0:+g} {coin}: se cierra antes de empezar.")
            b.market_close(inst, pos0, "limpieza")
            await b.flush()
            await asyncio.sleep(3)
        try:
            # 1) poner, mover, quitar
            bid, ask = await book()
            px = round(bid * 0.97 / sp["tick"]) * sp["tick"]
            qty = sp["ct"] * max(sp["min"], 1)
            strat.orders[inst] = {"buy": MMOrder("buy", px, qty, time.time(), 0.0)}
            t0 = time.time()
            await b.sync()
            ok = await wait(lambda: (b.live.get(inst, {}).get("buy") or {}).get("ordId") is not None, 5)
            paso("poner una compra «solo maker» lejos del precio", ok, f"{(time.time() - t0) * 1000:.0f} ms")
            p = await pending()
            paso("OKX la tiene puesta", len(p) == 1 and abs(float(p[0]["px"]) - px) < sp["tick"] / 2 and p[0]["ordType"] == "post_only",
                 f"{len(p)} puestas")
            strat.orders[inst]["buy"] = MMOrder("buy", px - sp["tick"], qty, time.time(), 0.0)
            t0 = time.time()
            await b.sync()
            ok = await wait(lambda: (b.live.get(inst, {}).get("buy") or {}).get("pending") is None, 5)
            p = await pending()
            paso("moverla un tick (un solo mensaje)", ok and len(p) == 1 and abs(float(p[0]["px"]) - (px - sp["tick"])) < sp["tick"] / 2,
                 f"{(time.time() - t0) * 1000:.0f} ms")
            strat.orders[inst] = {}
            t0 = time.time()
            await b.sync()
            ok = await wait(lambda: not b.live.get(inst), 5)
            await asyncio.sleep(0.5)
            paso("quitarla", ok and not await pending(), f"{(time.time() - t0) * 1000:.0f} ms")

            # 2) entrada
            bid, ask = await book()
            strat.orders[inst] = {"buy": MMOrder("buy", bid, qty, time.time(), 0.0),
                                  "sell": MMOrder("sell", ask + 20 * sp["tick"], qty, time.time(), 0.0)}
            await b.sync()
            print("   Esperando hasta 90 s a que se llene la compra «solo maker» al mejor precio…", flush=True)
            filled = await wait(lambda: strat.account.positions.get(inst, 0.0) > 0, 90)
            how = "solo maker"
            if not filled:
                strat.orders[inst] = {}
                await b.sync()
                await wait(lambda: not b.live.get(inst), 5)
                if strat.account.positions.get(inst, 0.0) <= 0:
                    b._queue("order", {"instId": sp["id"], "instIdCode": sp["code"], "tdMode": "isolated", "side": "buy",
                                       "ordType": "market", "sz": f"{max(sp['min'], 1):.10g}", "clOrdId": b._cl()})
                    await b.flush()
                    how = "a mercado (no se llenó en 90 s)"
                    filled = await wait(lambda: strat.account.positions.get(inst, 0.0) > 0, 10)
            inv = strat.inv.get(inst) or {}
            paso(f"entrada llenada {how}; la estrategia la apunta", filled and bool(inv),
                 f"{strat.account.positions.get(inst, 0.0):g} {coin} a {inv.get('entry_px')} · comisión {inv.get('fee', 0):.6f} $")
            await asyncio.sleep(1)
            await b.sync()
            await wait(lambda: not any(v.get("pending") for v in b.live.get(inst, {}).values()), 5)
            await asyncio.sleep(0.5)
            p = await pending()
            paso("la otra entrada se quita", not any(o["side"] == "sell" and o.get("reduceOnly") == "false" for o in p),
                 f"{len(p)} puestas")

            # 3) orden de cierre de la estrategia
            bid, ask = await book()
            q = Quote(inst, bid, ask, 1.0, 1.0, time.time())
            strat._manage_inventory(inst, q, strat.account.positions[inst], strat.orders.setdefault(inst, {}), time.time())
            await b.sync()
            await wait(lambda: (b.live.get(inst, {}).get("sell") or {}).get("ordId") is not None, 5)
            await asyncio.sleep(0.5)
            p = await pending()
            close = [o for o in p if o["side"] == "sell"]
            paso("la estrategia pone su venta de cierre «solo maker», solo para reducir",
                 len(close) == 1 and close[0]["ordType"] == "post_only" and close[0].get("reduceOnly") == "true",
                 f"a {close[0]['px'] if close else '-'} (objetivo {strat.inv.get(inst, {}).get('target', 0):.6g})")

            # 4) stop: cierre a mercado
            if strat.account.positions.get(inst, 0.0) > 0:
                t0 = time.time()
                strat._taker_close(inst, q, time.time(), "stop")
                await b.sync()
                ok = await wait(lambda: not strat.account.positions.get(inst), 10)
                rt = ledger.round_trips(strat.name)
                paso("stop: cierre a mercado, solo para reducir; la estrategia apunta el viaje", ok and len(rt) == 1,
                     f"{(time.time() - t0) * 1000:.0f} ms · " + (f"neto {rt[0]['net_ret'] * 100:+.3f} % · comisiones {rt[0]['fees']:.6f} $" if rt else "sin viaje"))
            else:
                paso("stop", True, "la venta de cierre se llenó antes: el viaje ya está cerrado")
        finally:
            # 5) limpieza y cuadre
            strat.orders[inst] = {}
            await b.sync()
            await asyncio.sleep(2)
            for o in await pending():
                await b.rest("POST", "trade/cancel-order", body={"instId": sp["id"], "ordId": o["ordId"]})
            okx = (await b.okx_positions()).get(inst, 0.0)
            if okx:
                b.market_close(inst, okx, "limpieza")
                await b.flush()
                await asyncio.sleep(3)
                okx = (await b.okx_positions()).get(inst, 0.0)
            mine = strat.account.positions.get(inst, 0.0)
            paso("cuadre: OKX y la estrategia a cero, nada puesto", abs(okx) < 1e-9 and abs(mine) < 1e-9 and not await pending(),
                 f"OKX {okx:+g}, estrategia {mine:+g}")
            rd.cancel()
    await http.aclose()
    bad = [n for n, ok, _ in RESULT if not ok]
    print(f"\n{len(RESULT) - len(bad)} de {len(RESULT)} pasos bien." + (f" Fallan: {'; '.join(bad)}" if bad else ""))
    print("Contadores:", json.dumps(b.counts, ensure_ascii=False))
    out = data / f"ensayo_mm_{time.strftime('%Y%m%d_%H%M')}.json"
    out.write_text(json.dumps({"moneda": coin, "pasos": RESULT, "contadores": b.counts}, ensure_ascii=False, indent=1))
    print(f"Guardado en {out}. Pégame lo de arriba (no lleva la clave).")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "DOGE"))
