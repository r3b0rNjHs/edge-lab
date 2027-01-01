"""¿Puede la cuenta REAL de OKX Europe operar opciones? (1-1-2027, línea 3 de docs/riesgo_ruina.md)

SOLO MIRA: no pone ninguna orden ni mueve dinero. Con la clave real del .env (que no tiene permiso de retiro) pregunta a OKX:
- la configuración de la cuenta (nivel de cuenta y si tiene activadas las opciones: «opAuth»);
- qué opciones en USDC de BTC, ETH, SOL y HYPE puede operar esta cuenta (/account/instruments, que solo da las que ESTA cuenta puede usar);
- para la opción de venta de BTC más cercana a un 10 % por debajo, a una semana: tamaño del contrato, mínimo y precio.
Uso (en el VPS, como deploy):  .venv/bin/python research/okx_opciones.py
"""
from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.config import Settings  # noqa: E402
from edge_lab.mm_real import HOST, OkxMMBridge  # noqa: E402

FAMILIES = ("BTC-USD_UM", "ETH-USD_UM", "SOL-USD_UM", "HYPE-USD_UM")  # en USDC (las «_UM»); las de BTC-USD se pagan en BTC


async def main() -> None:
    s = Settings.from_env(Path(__file__).resolve().parents[1])
    if not (s.okx_api_key and s.okx_api_secret and s.okx_api_passphrase):
        print("Falta la clave real (EDGE_OKX_API_KEY/SECRET/PASSPHRASE en el .env).")
        return
    http = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
    b = OkxMMBridge.__new__(OkxMMBridge)  # solo el firmado y rest(): nada de su bucle ni de órdenes
    b.mode, b.key, b.secret, b.passphrase, b.http = "real", s.okx_api_key, s.okx_api_secret, s.okx_api_passphrase, http
    try:
        cfg = (await b.rest("GET", "account/config"))[0]
        print(f"Cuenta: nivel {cfg.get('acctLv')} · opciones activadas (opAuth): {cfg.get('opAuth')} · "
              f"modo de posición {cfg.get('posMode')} · permisos de la clave {cfg.get('perm')}")
    except Exception as e:  # noqa: BLE001
        print(f"La configuración de la cuenta no se pudo leer: {str(e)[:200]}")
    for fam in FAMILIES:
        try:
            rows = await b.rest("GET", "account/instruments", {"instType": "OPTION", "instFamily": fam})
        except Exception as e:  # noqa: BLE001
            print(f"  {fam}: OKX no deja ver sus opciones a esta cuenta ({str(e)[:160]})")
            continue
        live = [r for r in rows if r.get("state") == "live"]
        print(f"  {fam}: {len(live)} opciones que esta cuenta puede operar")
        if fam != "BTC-USD_UM" or not live:
            continue
        spot = float((await http.get(f"{HOST}/api/v5/market/index-tickers", params={"instId": "BTC-USD"}, timeout=20)).json()["data"][0]["idxPx"])
        week = time.time() + 7 * 86400
        puts = [r for r in live if r["optType"] == "P"]
        exp = min({int(r["expTime"]) for r in puts}, key=lambda t: abs(t / 1000 - week))
        put = min((r for r in puts if int(r["expTime"]) == exp), key=lambda r: abs(float(r["stk"]) - 0.9 * spot))
        tk = (await http.get(f"{HOST}/api/v5/market/ticker", params={"instId": put["instId"]}, timeout=20)).json()["data"][0]
        size = float(put["ctVal"]) * float(put["ctMult"])
        ask = float(tk.get("askPx") or 0)
        print(f"    ejemplo: {put['instId']} (BTC a {spot:,.0f} $) · un contrato = {size:g} BTC · mínimo {put['minSz']} · "
              f"compra {tk.get('bidPx')} / venta {tk.get('askPx')} $ por BTC → un contrato cuesta {ask * size:.2f} $")
    await http.aclose()
    print("\nNo se ha puesto ninguna orden. Pégame lo de arriba (no lleva la clave).")


if __name__ == "__main__":
    asyncio.run(main())
