"""Ensayo de cortes de conexión del módulo real de las micro, en la cuenta de prueba de OKX Europe (30-12-2026).

Sigue a `research/okx_ensayo_mm.py` (§184, la mecánica: 10 de 10). Aquí, lo que pasa si algo se corta, con el mismo código del bot
(`edge_lab/mm_real.py`) y en DOGE (o la moneda que se pase):

A. **El bot se cuelga** (deja de dar señales de vida): se pone el «cancelar todo si me caigo» de OKX a 10 s (el mínimo) con la etiqueta
   del ensayo, una compra «solo maker» lejos del precio con esa etiqueta, y se deja de renovar. OKX debe quitar la orden sola, entre los
   10 s y unos pocos más, y decir que la quitó por eso (cancelSource 20).
B. **Se corta el WebSocket** con una orden puesta: el bucle del bot (`OkxMMBridge.run`) debe reconectar, quitar lo que dejó puesto y volver a
   poner la orden que quiere la estrategia: al final, **una sola** orden puesta (ninguna repetida ni olvidada).
C. Limpieza: la estrategia ya no quiere nada → no queda nada puesto, y se apaga el aviso de la etiqueta.

Solo en el modo de prueba (dinero de juguete): EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE en el .env. Registro aparte (data/ensayo_corte.sqlite).
Sus órdenes llevan la etiqueta «enc»: el bot no las toca.

Uso (en el VPS, como deploy):  .venv/bin/python research/okx_ensayo_corte.py [MONEDA]
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab import mm_real  # noqa: E402
from edge_lab.config import Settings  # noqa: E402
from edge_lab.ledger import Ledger  # noqa: E402
from edge_lab.market import MarketState  # noqa: E402
from edge_lab.mm_real import HOST, MarketMakerV16XPerpReal, OkxMMBridge  # noqa: E402
from edge_lab.strategies.market_maker_v2 import MMOrder, SpreadScanner  # noqa: E402

TAG = "enc"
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
    db = data / "ensayo_corte.sqlite"
    db.unlink(missing_ok=True)
    ledger = Ledger(db)
    strat = MarketMakerV16XPerpReal(ledger, MarketState(), SpreadScanner(ledger), 100.0, 0.0002, 0.0005)
    http = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
    b = OkxMMBridge(strat, "demo", s.okx_demo_key, s.okx_demo_secret, s.okx_demo_passphrase, data / "ensayo_sin_parar",
                    max_usd=35.0, http=http)
    b.prefix = TAG
    inst = f"{coin}-USD_UM_XPERP"
    sp = await b.spec(inst)
    if not sp:
        print(f"{coin} no tiene X-Perp en la cuenta de prueba.")
        return
    print(f"Ensayo de cortes en {sp['id']} (cuenta de prueba)")

    async def far_px() -> float:
        r = await http.get(f"{HOST}/api/v5/market/ticker", params={"instId": sp["id"]}, headers={"x-simulated-trading": "1"}, timeout=20)
        bid = float(r.json()["data"][0]["bidPx"])
        return round(bid * 0.97 / sp["tick"]) * sp["tick"]

    async def pending() -> list[dict]:
        return [o for o in await b.rest("GET", "trade/orders-pending", {"instId": sp["id"]})
                if (o.get("clOrdId") or "").startswith(TAG)]

    qty = sp["ct"] * max(sp["min"], 1)
    try:
        # A) el bot se cuelga: OKX quita la orden sola
        px = await far_px()
        r = await b.rest("POST", "trade/cancel-all-after", body={"timeOut": "10", "tag": TAG})
        armed = time.time()
        paso("poner el «cancelar todo si me caigo» a 10 s con la etiqueta del ensayo", bool(r and r[0].get("triggerTime")),
             f"salta a las {time.strftime('%H:%M:%S', time.gmtime(int(r[0]['triggerTime']) / 1000))} UTC" if r else "")
        cl = b._cl()
        await b.rest("POST", "trade/order", body={"instId": sp["id"], "tdMode": "isolated", "side": "buy", "ordType": "post_only",
                                                  "px": f"{px:.10g}", "sz": f"{max(sp['min'], 1):.10g}", "clOrdId": cl, "tag": TAG})
        p = await pending()
        paso("compra «solo maker» puesta con la etiqueta", len(p) == 1 and p[0].get("tag") == TAG, f"{len(p)} puestas")
        print("   Sin renovar el aviso: esperando a que OKX la quite sola (hasta 25 s)…", flush=True)
        gone = None
        while time.time() - armed < 25:
            await asyncio.sleep(0.5)
            if not await pending():
                gone = time.time() - armed
                break
        info = (await b.rest("GET", "trade/order", {"instId": sp["id"], "clOrdId": cl}) or [{}])[0]
        paso("OKX la quita sola por el aviso (cancelSource 20)", gone is not None and info.get("cancelSource") == "20",
             f"a los {gone:.1f} s · estado {info.get('state')} · cancelSource {info.get('cancelSource')}" if gone else "sigue puesta")

        # B) se corta el WebSocket con una orden puesta
        mm_real.CAA_TIMEOUT, mm_real.CAA_EVERY = 30, 5.0
        strat.orders[inst] = {"buy": MMOrder("buy", await far_px(), qty, time.time(), 0.0)}
        task = asyncio.create_task(b.run())
        t0 = time.time()
        while time.time() - t0 < 20 and not ((b.live.get(inst, {}).get("buy") or {}).get("ordId")):
            await asyncio.sleep(0.1)
        first = (b.live.get(inst, {}).get("buy") or {}).get("clOrdId")
        paso("el bucle del bot se conecta y pone la orden que quiere la estrategia", first is not None,
             f"{(time.time() - t0):.1f} s")
        if first and b.ws is not None:
            print("   Cortando el WebSocket a propósito…", flush=True)
            t1 = time.time()
            await b.ws.close()
            second = None
            while time.time() - t1 < 30:
                await asyncio.sleep(0.2)
                o = (b.live.get(inst, {}) or {}).get("buy") or {}
                if b.ready and o.get("ordId") and o.get("clOrdId") != first:
                    second = o["clOrdId"]
                    break
            await asyncio.sleep(1.5)
            p = await pending()
            paso("reconecta, quita la vieja y vuelve a poner la orden: una sola puesta", second is not None and len(p) == 1
                 and p[0]["clOrdId"] == second, f"{(time.time() - t1):.1f} s · {len(p)} puestas · reconexiones {b.counts.get('reconexiones', 0)}")
            old = (await b.rest("GET", "trade/order", {"instId": sp["id"], "clOrdId": first}) or [{}])[0]
            paso("la orden de antes del corte ya no está", old.get("state") == "canceled", f"estado {old.get('state')}")

        # C) limpieza
        strat.orders[inst] = {}
        t2 = time.time()
        while time.time() - t2 < 10 and await pending():
            await asyncio.sleep(0.5)
        paso("la estrategia ya no quiere nada: no queda nada puesto", not await pending())
        task.cancel()
    finally:
        for o in await pending():
            await b.rest("POST", "trade/cancel-order", body={"instId": sp["id"], "ordId": o["ordId"]})
        try:
            await b.rest("POST", "trade/cancel-all-after", body={"timeOut": "0", "tag": TAG})
        except Exception as e:  # noqa: BLE001
            print("   apagar el aviso:", e)
        await http.aclose()
    bad = [n for n, ok, _ in RESULT if not ok]
    print(f"\n{len(RESULT) - len(bad)} de {len(RESULT)} pasos bien." + (f" Fallan: {'; '.join(bad)}" if bad else ""))
    print("Contadores:", json.dumps(b.counts, ensure_ascii=False))
    out = data / f"ensayo_corte_{time.strftime('%Y%m%d_%H%M')}.json"
    out.write_text(json.dumps({"moneda": coin, "pasos": RESULT, "contadores": b.counts}, ensure_ascii=False, indent=1))
    print(f"Guardado en {out}. Pégame lo de arriba (no lleva la clave).")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "DOGE"))
