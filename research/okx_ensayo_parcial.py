"""Ensayo de llenados a medias en la cuenta de prueba de OKX Europe (30-12-2026, lo que faltaba de la mecánica).

Usa EL MISMO código que mandará las órdenes de verdad (`edge_lab/mm_real.py`) en DOGE (o la moneda que se diga):

1. una compra «solo maker» grande (≈ 250 $ de juguete: con 30 $ se llenó entera de golpe) al mejor precio de compra (con el spread
   ancho, un tick por dentro, como la v16); espera hasta 5 min a que OKX la llene EN PARTE;
2. con la orden a medias, la mueve un tick: OKX pide en «newSz» el tamaño TOTAL (lo llenado más lo que queda); se comprueba que el
   tamaño total no cambia, que lo llenado sigue ahí y que la orden sigue viva;
3. la estrategia pasa a cerrar: quita lo que queda de la entrada (lo que se llene mientras tanto se suma) y su posición cuadra con la de OKX;
4. la venta de cierre va por la posición entera; un stop la cierra a mercado; cuadre a cero.

Solo en el modo de prueba (dinero de juguete). Registro aparte (data/ensayo_parcial.sqlite); órdenes con el prefijo «enp».

Uso (en el VPS, como deploy):  .venv/bin/python research/okx_ensayo_parcial.py [MONEDA] [DÓLARES de juguete, 250 por defecto]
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
CTX: dict = {}


def paso(nombre: str, ok: bool, detalle: str = "") -> None:
    RESULT.append((nombre, ok, detalle))
    print(f"  {'✅' if ok else '❌'} {nombre}{' · ' + detalle if detalle else ''}", flush=True)


async def main(coin: str, usd: float = 250.0) -> None:
    root = Path(__file__).resolve().parents[1]
    s = Settings.from_env(root)
    if not (s.okx_demo_key and s.okx_demo_secret and s.okx_demo_passphrase):
        print("Falta la clave del modo de prueba (EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE en el .env).")
        return
    data = Path(s.data_dir)
    db = data / "ensayo_parcial.sqlite"
    db.unlink(missing_ok=True)
    ledger = Ledger(db)
    market = MarketState()
    strat = MarketMakerV16XPerpReal(ledger, market, SpreadScanner(ledger), 100.0, 0.0002, 0.0005)
    http = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
    b = OkxMMBridge(strat, "demo", s.okx_demo_key, s.okx_demo_secret, s.okx_demo_passphrase, data / "ensayo_sin_parar",
                    max_usd=usd * 1.2, http=http)  # dinero de juguete: una orden grande se llena a medias más a menudo
    b.prefix = "enp"
    CTX.update(b=b, data=data, coin=coin, http=http)  # para el resumen final, también si el ensayo acaba antes
    inst = f"{coin}-USD_UM_XPERP"
    sp = await b.spec(inst)
    if not sp:
        print(f"{coin} no tiene X-Perp en la cuenta de prueba.")
        return
    print(f"Ensayo de llenados a medias en {sp['id']} (cuenta de prueba): contrato {sp['ct']} {coin}, tick {sp['tick']}")

    async def book() -> tuple[float, float]:
        r = await http.get(f"{HOST}/api/v5/market/ticker", params={"instId": sp["id"]},
                           headers={"x-simulated-trading": "1"}, timeout=20)
        t = r.json()["data"][0]
        return float(t["bidPx"]), float(t["askPx"])

    async def entry_px() -> float:
        """Como la v16: con el spread ancho, un tick por dentro del mejor precio de compra (así es la primera en la cola)."""
        bid, ask = await book()
        return bid + sp["tick"] if ask - bid > 2.5 * sp["tick"] else bid

    async def pending() -> list[dict]:
        return [o for o in await b.rest("GET", "trade/orders-pending", {"instId": sp["id"]})
                if (o.get("clOrdId") or "").startswith("enp")]

    async def order(cl: str) -> dict:
        r = await b.rest("GET", "trade/order", {"instId": sp["id"], "clOrdId": cl})
        return r[0] if r else {}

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
        if r.get("code") != "0":
            print("No se pudo entrar en el WebSocket privado de prueba:", r.get("msg"))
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
        fills: list[dict] = []
        orig = b.on_order

        def spy(d: dict) -> None:
            if float(d.get("fillSz") or 0) > 0:
                fills.append({k: d.get(k) for k in ("clOrdId", "state", "fillSz", "accFillSz", "fillPx", "fillFee", "execType", "tradeId")})
            orig(d)
        b.on_order = spy
        rd = asyncio.create_task(reader())
        await asyncio.sleep(1)
        pos0 = (await b.okx_positions()).get(inst, 0.0)
        if pos0:
            print(f"   La cuenta de prueba ya tiene {pos0:+g} {coin}: se cierra antes de empezar.")
            b.on_order = lambda d: None  # no es de la estrategia del ensayo: sus llenados no se le apuntan
            b.market_close(inst, pos0, "limpieza")
            await b.flush()
            await asyncio.sleep(5)
            b.on_order = spy
        try:
            # 1) entrada grande al mejor precio de compra
            bid = await entry_px()
            n = max(sp["min"], int(usd / (bid * sp["ct"]) / sp["lot"]) * sp["lot"])
            qty = n * sp["ct"]
            strat.orders[inst] = {"buy": MMOrder("buy", bid, qty, time.time(), 0.0)}
            await b.sync()
            t0 = time.time()
            ok = await wait(lambda: (b.live.get(inst, {}).get("buy") or {}).get("ordId") is not None, 15)
            cur = b.live.get(inst, {}).get("buy") or {}
            cl = cur.get("clOrdId", "")
            if not ok:  # la respuesta de OKX no llegó o no se entendió: se mira la orden por REST y se dice qué pasó
                st0 = await order(cl) if cl else {}
                print(f"   Sin respuesta a los {time.time() - t0:.0f} s · en OKX: estado {st0.get('state')} · "
                      f"en el puente: {cur} · contadores {b.counts} · último error {b.last_error}", flush=True)
                if st0.get("state") == "live":
                    cur.update(ordId=st0.get("ordId"), pending=None)
                    ok = True
            paso("poner una compra «solo maker» grande al mejor precio", ok, f"{n:g} contratos = {qty:g} {coin} ≈ {qty * bid:.2f} $ a {bid}")
            if not ok:
                return
            print("   Esperando hasta 5 min a que OKX la llene en parte (si sube el precio, se va detrás)…", flush=True)
            t_end, st, again = time.time() + 300, {}, 0
            while time.time() < t_end:
                st = await order(cl)
                if st.get("state") == "canceled" and float(st.get("accFillSz") or 0) == 0:
                    # al ir detrás del precio, OKX quita la orden «solo maker» si el precio nuevo ya cruza (cxlOnFail): se pone otra
                    again += 1
                    print(f"   OKX quitó la orden sin llenar nada · cancelSource {st.get('cancelSource')} "
                          f"{st.get('cancelSourceReason') or ''} · último error del puente {b.last_error} · {b.counts}", flush=True)
                    bid = await entry_px()
                    strat.orders[inst]["buy"] = MMOrder("buy", bid, qty, time.time(), 0.0)
                    await wait(lambda: not (b.live.get(inst, {}).get("buy") or {}).get("pending"), 5)
                    await b.sync()
                    await wait(lambda: (b.live.get(inst, {}).get("buy") or {}).get("ordId") is not None, 5)
                    cl = (b.live.get(inst, {}).get("buy") or {}).get("clOrdId", cl)
                    await asyncio.sleep(2)
                    continue
                if st.get("state") in ("partially_filled", "filled", "canceled"):
                    break
                top, _ = await book()
                if top > bid + sp["tick"] / 2 and st.get("state") == "live":  # alguien compra más caro: la sigue (no contra sí misma)
                    bid = await entry_px()
                    strat.orders[inst]["buy"] = MMOrder("buy", bid, qty, time.time(), 0.0)
                    await b.sync()
                await asyncio.sleep(2)
            state = st.get("state")
            acc = float(st.get("accFillSz") or 0)
            if again:
                print(f"   (OKX quitó la orden al moverla {again} veces y se volvió a poner)")
            if state == "filled":
                await asyncio.sleep(1.5)
                mine = [f for f in fills if f["clOrdId"] == cl]
                okx = (await b.okx_positions()).get(inst, 0.0)
                pos = strat.account.positions.get(inst, 0.0)
                print(f"   OKX mandó {len(mine)} llenado(s) para esta orden: "
                      + "; ".join(f"{f['fillSz']} a {f['fillPx']} (acumulado {f['accFillSz']}, {f['state']})" for f in mine[:12])
                      + (" …" if len(mine) > 12 else ""), flush=True)
                if len(mine) > 1:  # llegó a trozos aunque la consulta la viera ya entera: es el caso que se quería probar
                    paso("OKX la llena a trozos y la estrategia los suma bien", abs(pos - okx) < 1e-9 and abs(pos - n * sp["ct"]) < 1e-9,
                         f"{len(mine)} trozos · OKX {okx:+g} · estrategia {pos:+g} {coin}")
                else:
                    paso("OKX la llena en parte", False, f"se llenó entera de una vez ({n:g} contratos); la estrategia {pos:+g}, OKX {okx:+g}")
                return
            if state != "partially_filled":
                paso("OKX la llena en parte", False, f"estado {state}, llenado {acc:g} de {n:g}: no llegó ningún llenado; repetir con más movimiento")
                return
            await asyncio.sleep(1)
            pos = strat.account.positions.get(inst, 0.0)
            paso("OKX la llena en parte y la estrategia apunta solo lo llenado", abs(pos - acc * sp["ct"]) < 1e-9,
                 f"llenado {acc:g} de {n:g} contratos · estrategia {pos:g} {coin}")

            # 2) mover la orden a medias: newSz = total
            cur = b.live.get(inst, {}).get("buy") or {}
            px2 = round((float(st["px"]) - sp["tick"]) / sp["tick"]) * sp["tick"]
            new_sz = cur.get("sz", 0.0) + cur.get("filled", 0.0)
            b._queue("amend-order", {"instId": sp["id"], "instIdCode": sp["code"], "clOrdId": cl,
                                     "newPx": f"{px2:.10g}", "newSz": f"{new_sz:.10g}", "cxlOnFail": True})
            cur.update(pending="amend", want_px=px2, want_sz=cur.get("sz", 0.0))
            await b.flush()
            await asyncio.sleep(1.5)
            st2 = await order(cl)
            paso("moverla un tick con la orden a medias (newSz = total)",
                 st2.get("state") == "partially_filled" and abs(float(st2.get("sz") or 0) - n) < 1e-9
                 and abs(float(st2.get("px") or 0) - px2) < sp["tick"] / 2 and float(st2.get("accFillSz") or 0) >= acc,
                 f"estado {st2.get('state')} · total {st2.get('sz')} (antes {n:g}) · llenado {st2.get('accFillSz')} · precio {st2.get('px')}")

            # 3) la estrategia pasa a cerrar: quita lo que queda de la entrada
            bid, ask = await book()
            q = Quote(inst, bid, ask, 1.0, 1.0, time.time())
            strat.orders[inst].pop("buy", None)
            strat._manage_inventory(inst, q, strat.account.positions[inst], strat.orders.setdefault(inst, {}), time.time())
            await b.sync()
            await wait(lambda: not any(v.get("pending") for v in b.live.get(inst, {}).values()), 5)
            await asyncio.sleep(1.5)
            st3 = await order(cl)
            okx = (await b.okx_positions()).get(inst, 0.0)
            pos = strat.account.positions.get(inst, 0.0)
            paso("quita lo que queda de la entrada; la posición de la estrategia = la de OKX",
                 st3.get("state") == "canceled" and abs(okx - pos) < 1e-9 and abs(pos - float(st3.get("accFillSz") or 0) * sp["ct"]) < 1e-9,
                 f"entrada {st3.get('state')} con {st3.get('accFillSz')} llenados · OKX {okx:+g} · estrategia {pos:+g} {coin} · sumas {strat.counters.get('real_adds', 0)}")

            # 4) cierre por la posición entera y stop
            await b.sync()
            await wait(lambda: (b.live.get(inst, {}).get("sell") or {}).get("ordId") is not None, 5)
            await asyncio.sleep(0.5)
            close = [o for o in await pending() if o["side"] == "sell"]
            paso("la venta de cierre va por la posición entera, solo para reducir",
                 len(close) == 1 and close[0].get("reduceOnly") == "true" and abs(float(close[0]["sz"]) * sp["ct"] - pos) < 1e-9,
                 f"{close[0]['sz'] if close else '-'} contratos a {close[0]['px'] if close else '-'}")
            if strat.account.positions.get(inst, 0.0) > 0:
                strat._taker_close(inst, q, time.time(), "stop")
                await b.sync()
                ok = await wait(lambda: not strat.account.positions.get(inst), 10)
                rt = ledger.round_trips(strat.name)
                paso("stop a mercado; un solo viaje con todo lo llenado", ok and len(rt) == 1,
                     (f"neto {rt[0]['net_ret'] * 100:+.3f} % · comisiones {rt[0]['fees']:.6f} $" if rt else "sin viaje"))
        finally:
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


async def finish(b, data, coin, http) -> None:
    await http.aclose()
    bad = [n for n, ok, _ in RESULT if not ok]
    print(f"\n{len(RESULT) - len(bad)} de {len(RESULT)} pasos bien." + (f" Fallan: {'; '.join(bad)}" if bad else ""))
    print("Contadores:", json.dumps(b.counts, ensure_ascii=False))
    out = data / f"ensayo_parcial_{time.strftime('%Y%m%d_%H%M')}.json"
    out.write_text(json.dumps({"moneda": coin, "pasos": RESULT, "contadores": b.counts}, ensure_ascii=False, indent=1))
    print(f"Guardado en {out}. Pégame lo de arriba (no lleva la clave).")


if __name__ == "__main__":
    async def _run() -> None:
        await main(sys.argv[1] if len(sys.argv) > 1 else "DOGE", float(sys.argv[2]) if len(sys.argv) > 2 else 250.0)
        if CTX:
            await finish(**CTX)
    asyncio.run(_run())
