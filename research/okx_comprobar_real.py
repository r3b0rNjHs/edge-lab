"""¿Qué X-Perps deja operar OKX a la cuenta REAL? (1-1-2027, petición del usuario: «probamos a hacer una operación con el dinero real»)

En la cuenta de prueba OKX rechaza con 51155 («normativa local») SUI, LINK, DOT, ARB, TRIA y XPL. En la app, la cuenta real parece
dejar. La documentación de OKX no trae forma de saberlo sin pedir una orden, así que se pide una por moneda que NO PUEDE LLENARSE:
- compra «solo maker» (post_only) del mínimo de contratos, a un 20 % por debajo del mejor precio de compra;
- si OKX la acepta, se quita en el acto; si la rechaza, se apunta el código (51155 = restringida).
No compra nada ni paga comisiones. Lo único que pasa con el dinero: mientras está puesta (menos de 1 s), OKX aparta como margen el
valor de la orden (~0,1-4 $ por moneda). Al final comprueba que no queda nada puesto ni ninguna posición.

Usa la clave real del .env (EDGE_OKX_API_KEY/SECRET/PASSPHRASE) y el mismo firmado que el puente (edge_lab/mm_real.py).
Sin «--si» solo enseña lo que haría. Uso (en el VPS, como deploy):
  .venv/bin/python research/okx_comprobar_real.py          # ver qué haría
  .venv/bin/python research/okx_comprobar_real.py --si     # hacerlo
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.config import Settings  # noqa: E402
from edge_lab.execution_okx import floor_to  # noqa: E402
from edge_lab.mm_real import HOST, OkxMMBridge  # noqa: E402
from edge_lab.strategies.wick_hunter import XP_COINS  # noqa: E402

COINS = list(XP_COINS) + ["TRIA", "XPL", "MINA"]
PREFIX = "chk"
BELOW = 0.80  # precio de la orden: 80 % del mejor precio de compra (no puede llenarse)


class _Dummy:  # el puente pide una estrategia; aquí no hace falta ninguna
    name = "comprobar_real"


async def post(b: OkxMMBridge, path: str, body: dict) -> dict:
    full = f"/api/v5/{path}"
    raw = json.dumps(body, separators=(",", ":"))
    r = await b.http.post(HOST + full, content=raw, headers=b._headers("POST", full, raw), timeout=20)
    return r.json()


async def main(do_it: bool) -> None:
    s = Settings.from_env(Path(__file__).resolve().parents[1])
    if not (s.okx_api_key and s.okx_api_secret and s.okx_api_passphrase):
        print("Falta la clave real (EDGE_OKX_API_KEY/SECRET/PASSPHRASE en el .env).")
        return
    http = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
    b = OkxMMBridge.__new__(OkxMMBridge)  # solo se usan el firmado y rest(); nada de su bucle
    b.mode, b.key, b.secret, b.passphrase, b.http = "real", s.okx_api_key, s.okx_api_secret, s.okx_api_passphrase, http
    rows = (await http.get(f"{HOST}/api/v5/public/instruments", params={"instType": "FUTURES"}, timeout=20)).json()["data"]
    xp = {}
    for i in sorted(rows, key=lambda x: x["instId"]):
        c = i["instId"].split("-")[0]
        if "_UM_XPERP" in i["instId"] and i.get("state") == "live" and c in COINS and c not in xp:
            xp[c] = i
    bal = await b.rest("GET", "account/balance", {"ccy": "USDC"})
    det = [x for x in (bal[0].get("details") or []) if x.get("ccy") == "USDC"] if bal else []
    avail = float((det[0] if det else {}).get("availBal") or 0)
    print(f"Cuenta REAL de OKX Europe · USDC libre {avail:.2f} · {len(xp)} de {len(COINS)} monedas con X-Perp"
          + ("" if do_it else " · SOLO MIRAR (añade --si para hacerlo)"), flush=True)
    res = {}
    for c in COINS:
        i = xp.get(c)
        if not i:
            res[c] = "sin X-Perp en OKX Europe"
            print(f"  · {c:5s} sin X-Perp", flush=True)
            continue
        inst = i["instId"]
        t = (await http.get(f"{HOST}/api/v5/market/ticker", params={"instId": inst}, timeout=20)).json()["data"][0]
        bid, tick = float(t["bidPx"]), float(i["tickSz"])
        sz = float(i.get("minSz") or i["lotSz"])
        px = floor_to(bid * BELOW, tick)
        usd = sz * float(i["ctVal"]) * px
        if usd > 0.9 * avail:  # no cabe en el saldo (p. ej. LINK: 1 contrato ≈ 6 $): más abajo, como mucho a la mitad del precio
            px = floor_to(max(0.9 * avail / (sz * float(i["ctVal"])), bid * 0.5), tick)
            usd = sz * float(i["ctVal"]) * px
        if not do_it:
            print(f"  · {c:5s} {inst}: compra solo maker de {sz:g} contratos a {px:g} (mejor compra {bid:g}) ≈ {usd:.2f} $ de margen")
            continue
        lev = await post(b, "account/set-leverage", {"instId": inst, "lever": "1", "mgnMode": "isolated"})
        d = await post(b, "trade/order", {"instId": inst, "tdMode": "isolated", "side": "buy", "ordType": "post_only",
                                           "px": f"{px:.12g}", "sz": f"{sz:g}", "clOrdId": f"{PREFIX}{int(time.time())}{c}"[:32],
                                           **({"instIdCode": int(i["instIdCode"])} if i.get("instIdCode") else {})})
        row = (d.get("data") or [{}])[0]
        code, msg = row.get("sCode") or d.get("code"), row.get("sMsg") or d.get("msg", "")
        if code == "0" and row.get("ordId"):
            cx = await post(b, "trade/cancel-order", {"instId": inst, "ordId": row["ordId"]})
            ok_cx = (cx.get("data") or [{}])[0].get("sCode") == "0"
            res[c] = "SE PUEDE OPERAR" + ("" if ok_cx else " (¡la cancelación falló, se revisa al final!)")
            print(f"  ✅ {c:5s} {inst}: aceptada y quitada · {usd:.2f} $ apartados un instante", flush=True)
        else:
            res[c] = f"rechazada {code} {msg}"[:140]
            tag = "⛔ RESTRINGIDA" if code == "51155" else "❓"
            extra = "" if lev.get("code") == "0" else f" · apalancamiento: {lev.get('msg') or lev.get('code')}"
            print(f"  {tag} {c:5s} {inst}: {code} {msg}{extra}", flush=True)
        await asyncio.sleep(0.3)
    if do_it:  # cuadre: nada nuestro puesto y ninguna posición abierta
        pend = [o for o in await b.rest("GET", "trade/orders-pending", {"instType": "FUTURES"})
                if (o.get("clOrdId") or "").startswith(PREFIX)]
        for o in pend:
            await post(b, "trade/cancel-order", {"instId": o["instId"], "ordId": o["ordId"]})
        pos = [p for p in await b.rest("GET", "account/positions", {"instType": "FUTURES"}) if float(p.get("pos") or 0)]
        print(f"\nCuadre: {len(pend)} órdenes de la prueba quedaban puestas ({'quitadas' if pend else 'ninguna'}) · "
              f"posiciones abiertas en futuros: {len(pos)}" + (f" {[p['instId'] for p in pos]}" if pos else ""))
        ok = [c for c, v in res.items() if v.startswith("SE PUEDE")]
        no = [c for c, v in res.items() if v.startswith("rechazada 51155")]
        print(f"Se pueden operar ({len(ok)}): {' '.join(ok) or '—'}\nRestringidas 51155 ({len(no)}): {' '.join(no) or '—'}")
        out = Path(s.data_dir) / f"comprobar_real_{time.strftime('%Y%m%d_%H%M', time.gmtime())}.json"
        out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(f"Guardado en {out}. Pégame lo de arriba (no lleva la clave).")
    await http.aclose()


if __name__ == "__main__":
    asyncio.run(main("--si" in sys.argv[1:]))
