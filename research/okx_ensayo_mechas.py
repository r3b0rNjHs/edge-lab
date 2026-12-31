"""Ensayo de cazar mechas con órdenes de verdad, en la cuenta de prueba de OKX Europe (31-12-2026, petición del usuario).

Usa EL MISMO código que mandará las órdenes de verdad (`edge_lab/wick_real.py`: la estrategia y su puente) con dos cambios para no
esperar a una mecha de verdad: la compra a −0,05 % del cierre (en vez de −3 %) y la venta a los 2 min (en vez de 60). Recorre:
1. la compra «solo maker» puesta tras cerrar el minuto, con la etiqueta del bot de mechas;
2. movida (un solo mensaje) al cerrar cada minuto, hasta que OKX la llene (hasta 12 min);
3. la estrategia apunta la compra con el precio y la comisión de OKX; lo que falte de una compra a medias se quita al cerrar el minuto;
4. la venta a mercado, solo para reducir, al cerrar el minuto 2; la estrategia apunta el viaje cuando OKX confirma el llenado;
5. cuadre: OKX y la estrategia a cero y nada puesto.

Solo en el modo de prueba (dinero de juguete; EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE en el .env). Registro aparte (data/ensayo_mechas.sqlite)
y prefijo «ens»: el bot no toca sus órdenes.

Uso (en el VPS, como deploy):  .venv/bin/python research/okx_ensayo_mechas.py [MONEDA=DOGE]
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
import edge_lab.wick_real as wr  # noqa: E402
from edge_lab.config import Settings  # noqa: E402
from edge_lab.ledger import Ledger  # noqa: E402
from edge_lab.mm_real import HOST, WS, ws_sign  # noqa: E402

RESULT: list[tuple[str, bool, str]] = []


def paso(nombre: str, ok: bool, detalle: str = "") -> None:
    RESULT.append((nombre, ok, detalle))
    print(f"  {'✅' if ok else '❌'} {nombre}" + (f" · {detalle}" if detalle else ""), flush=True)


async def main(coin: str) -> None:
    root = Path(__file__).resolve().parents[1]
    s = Settings.from_env(root)
    if not (s.okx_demo_key and s.okx_demo_secret and s.okx_demo_passphrase):
        print("Falta la clave del modo de prueba (EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE en el .env).")
        return
    wr.K, wr.HOLD_MIN = 0.0005, 2  # solo en el ensayo
    data = Path(s.data_dir)
    db = data / "ensayo_mechas.sqlite"
    db.unlink(missing_ok=True)
    http = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
    strat = wr.WickHunterXPerpReal(Ledger(db), http, 100.0, coins=[coin])
    b = wr.OkxWickBridge(strat, "demo", s.okx_demo_key, s.okx_demo_secret, s.okx_demo_passphrase, data / "ensayo_sin_parar",
                         max_usd=30.0, http=http)
    b.prefix = "ens"
    inst = strat.inst(coin)
    sp = await b.spec(inst)
    if not sp:
        print(f"{coin} no tiene X-Perp en la cuenta de prueba.")
        return
    print(f"Ensayo de cazar mechas en {sp['id']} (cuenta de prueba): contrato {sp['ct']} {coin}, mínimo {sp['min']}", flush=True)

    async def candles(c: str, now: float):  # las velas del libro de prueba (su precio no es exactamente el de verdad)
        r = await http.get(f"{HOST}/api/v5/market/candles", params={"instId": sp["id"], "bar": "1m", "limit": "5"},
                           headers={"x-simulated-trading": "1"}, timeout=15)
        return sorted((int(x[0]) // 1000, float(x[3]), float(x[4])) for x in r.json()["data"] if x[8] == "1")
    strat.candles = candles

    pos0 = (await b.okx_positions()).get(inst, 0.0)
    if pos0:
        print(f"   La cuenta de prueba ya tiene {pos0:+g} {coin}: se cierra antes de empezar.")
        for p in await b.rest("GET", "account/positions", {"instId": sp["id"]}):
            if float(p.get("pos") or 0):
                await b.rest("POST", "trade/close-position", body={"instId": sp["id"], "mgnMode": p.get("mgnMode", "isolated")})
        await asyncio.sleep(2)
    await b.start_checks()
    await b.balance()

    async with websockets.connect(WS["demo"], ping_interval=20, open_timeout=20, family=socket.AF_INET) as ws:
        ts = str(int(time.time()))
        await ws.send(json.dumps({"op": "login", "args": [{"apiKey": s.okx_demo_key, "passphrase": s.okx_demo_passphrase,
                                                           "timestamp": ts, "sign": ws_sign(s.okx_demo_secret, ts)}]}))
        r = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
        paso("entrar en el WebSocket privado de prueba", r.get("event") == "login" and r.get("code") == "0", r.get("msg", ""))
        if r.get("code") != "0":
            return
        await ws.send(json.dumps({"op": "subscribe", "args": [{"channel": "orders", "instType": "FUTURES"}]}))
        b.ws, b.ready = ws, True

        async def reader():
            async for raw in ws:
                if raw != "pong":
                    m = json.loads(raw)
                    if m.get("event") == "error":
                        print("   OKX:", m)
                    b.on_message(m)
        rd = asyncio.create_task(reader())
        placed = moved = False
        last_min = 0
        end = time.time() + 15 * 60
        bought_at = None
        while time.time() < end:
            now = time.time()
            if int(now - 3) // 60 != last_min and now % 60 >= 3:
                last_min = int(now - 3) // 60
                await strat.step(now)
                strat.retry_closes(now)
            await b.sync()
            cur = b.live.get(inst, {}).get("buy")
            if cur and cur.get("ordId") and not placed:
                placed = True
                paso("compra «solo maker» puesta tras cerrar el minuto", True, f"{cur['sz']:g} contratos a {cur['px']:g}")
            if b.counts.get("amend-order") and not moved:
                moved = True
                paso("movida al cerrar el minuto siguiente (un solo mensaje)", True)
            if strat.st["open"] and bought_at is None:
                op = strat.st["open"][coin]
                bought_at = time.time()
                paso("OKX la llena y la estrategia apunta la compra", True,
                     f"{op['qty']:g} {coin} a {op['px']:g} · comisión {op.get('fee', 0):.6f} $ · vende a las "
                     f"{time.strftime('%H:%M', time.gmtime(op['exit_ts'] + 60))} UTC")
            if bought_at and not strat.st["open"]:
                trip = strat.ledger.round_trips(strat.NAME)[-1]
                paso("venta a mercado al cerrar el minuto 2 y viaje apuntado", True,
                     f"a {trip['exit_px']:g} · neto {trip['net_ret']:+.3%} · {time.time() - bought_at:.0f} s después de comprar")
                break
            await asyncio.sleep(0.25)
        if not placed:
            paso("compra «solo maker» puesta tras cerrar el minuto", False, f"contadores {b.counts}")
        if bought_at is None:
            paso("OKX la llena y la estrategia apunta la compra", False, "sin llenado en 15 min; repetir")
        elif strat.st["open"]:
            paso("venta a mercado al cerrar el minuto 2 y viaje apuntado", False, f"contadores {b.counts}")
            strat._sell(coin, time.time(), "fin del ensayo")
            await b.flush()
            await asyncio.sleep(5)
        strat.orders.clear()
        await b.sync()
        await asyncio.sleep(3)
        rd.cancel()
    okx = (await b.okx_positions()).get(inst, 0.0)
    mine = strat.account.positions.get(inst, 0.0)
    left = [o for o in await b.rest("GET", "trade/orders-pending", {"instId": sp["id"]}) if (o.get("clOrdId") or "").startswith("ens")]
    paso("cuadre: OKX y la estrategia a cero, nada puesto", abs(okx) < sp["ct"] / 2 and abs(mine) < sp["ct"] / 2 and not left,
         f"OKX {okx:+g}, estrategia {mine:+g}, puestas {len(left)}")
    bad = [n for n, ok, _ in RESULT if not ok]
    print(f"\n{len(RESULT) - len(bad)} de {len(RESULT)} pasos bien." + (f" Fallan: {'; '.join(bad)}" if bad else ""))
    print("Contadores:", json.dumps(b.counts))
    out = data / f"ensayo_mechas_{time.strftime('%Y%m%d_%H%M')}.json"
    out.write_text(json.dumps({"pasos": RESULT, "contadores": b.counts}, ensure_ascii=False, indent=1))
    print(f"Guardado en {out}. Pégame lo de arriba (no lleva la clave).")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "DOGE"))
