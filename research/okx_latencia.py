"""Latencia de punta a punta con OKX Europe (X-Perps), medida desde el VPS (29-12-2026, decisión del usuario).

Para el papel en vivo (ROADMAP, «Latencia de punta a punta»): el papel llevará la latencia que salga de aquí, no una cifra
puesta a ojo. Mide las dos direcciones del viaje:

1. La vuelta (exchange → nosotros), sin tocar la cuenta: WebSocket público de eea.okx.com (bbo-tbt) de unas X-Perps durante
   60 s; retraso = hora local de llegada − hora de bolsa, corregida con el desfase del reloj (public/time).
2. La ida (nosotros → exchange), con la clave de OKX Europe (operar sí, retirar no): órdenes «post_only» de compra del
   tamaño mínimo, un 2 % por debajo de la mejor compra (no se llenan: si el precio llegara ahí en ese segundo, OKX la
   rechaza o la deja esperando, y se cancela al momento). Cada orden se cancela nada más confirmarse. Por REST con la
   conexión abierta y por el WebSocket privado (lo que usaría el dinero real). Con inTime/outTime de OKX se separa el
   viaje de lo que tarda el propio OKX.
   Al acabar: cancela cualquier orden que quede y, si por lo que fuera hubiera posición, la cierra (reduceOnly) y lo dice.

Uso en el VPS (lo lanza el usuario, una vez):
  cd ~/edge-lab && .venv/bin/python research/okx_latencia.py [N=10]
Escribe data/latencia_okx_<fecha>.json y un resumen. Nunca imprime la clave.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import socket
import statistics as st
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import websockets

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.config import Settings  # noqa: E402
from edge_lab.execution_okx import HOST, OkxEuExecutor, floor_to  # noqa: E402
from edge_lab.ledger import Ledger  # noqa: E402
from edge_lab.xperps import TAG  # noqa: E402

WS_PUB = "wss://wseea.okx.com/ws/v5/public"
WS_PRIV = "wss://wseea.okx.com/ws/v5/private"
FEED_COINS = ("BTC", "ETH", "NOT", "WLD", "ADA", "TRUMP")
ORDER_COINS = ("ADA", "NOT", "WLD", "TRUMP", "ETH", "BTC")  # la de menor importe mínimo
BELOW = 0.02


def ms() -> float:
    return time.time() * 1000


def q(xs: list[float]) -> dict:
    if not xs:
        return {}
    s = sorted(xs)
    pick = lambda f: round(s[min(len(s) - 1, int(f * len(s)))], 1)  # noqa: E731
    return {"n": len(s), "min": round(s[0], 1), "p50": pick(0.5), "p90": pick(0.9), "max": round(s[-1], 1)}


async def clock_offset(h: httpx.AsyncClient) -> tuple[float, float]:
    """Desfase del reloj del VPS frente a OKX (ms; positivo = OKX va por delante) y el mejor viaje de ida y vuelta."""
    best = None
    for _ in range(8):
        t0 = ms()
        r = await h.get(f"{HOST}/api/v5/public/time", timeout=10)
        t1 = ms()
        srv = float(r.json()["data"][0]["ts"])
        if best is None or t1 - t0 < best[1]:
            best = (srv - (t0 + t1) / 2, t1 - t0)
        await asyncio.sleep(0.2)
    return best


async def xperp(h: httpx.AsyncClient, coin: str) -> dict | None:
    r = await h.get(f"{HOST}/api/v5/public/instruments", params={"instType": "FUTURES", "instFamily": f"{coin}-USD{TAG}"},
                    timeout=10)
    rows = [i for i in r.json().get("data", []) if i.get("state") == "live"]
    if not rows:
        return None
    i = sorted(rows, key=lambda r: r["instId"])[0]
    return {"id": i["instId"], "ct": float(i["ctVal"]), "lot": float(i["lotSz"]), "min": float(i.get("minSz") or i["lotSz"]),
            "tick": float(i["tickSz"]), "code": i.get("instIdCode")}


async def feed_delay(insts: list[str], offset: float, secs: float = 60.0) -> dict:
    """Vuelta: hora local de llegada − hora de bolsa (corregida con el desfase), por mensaje de bbo-tbt."""
    lags: list[float] = []
    async with websockets.connect(WS_PUB, ping_interval=20, open_timeout=20) as ws:
        await ws.send(json.dumps({"op": "subscribe", "args": [{"channel": "bbo-tbt", "instId": i} for i in insts]}))
        end = time.time() + secs
        while time.time() < end:
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=5)
            except asyncio.TimeoutError:
                continue
            now = ms()
            d = json.loads(raw)
            for row in d.get("data") or []:
                if row.get("ts"):
                    lags.append(now + offset - float(row["ts"]))
    return q(lags)


def sign(secret: str, msg: str) -> str:
    return base64.b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode()


async def rest_orders(ex: OkxEuExecutor, inst: dict, n: int, offset: float) -> dict:
    out = {"place": [], "cancel": [], "okx_place": [], "errores": []}
    for k in range(n):
        bid, _ = await ex.book_inst(inst["id"])
        px = floor_to(bid * (1 - BELOW), inst["tick"])
        body = {"instId": inst["id"], "tdMode": "isolated", "side": "buy", "ordType": "post_only", "px": f"{px:.10g}",
                "sz": f"{inst['min']:.10g}", "clOrdId": f"lat{int(time.time() * 1000)}"}
        t0 = ms()
        try:
            d = await ex._private("POST", "trade/order", body=body)
        except Exception as e:  # noqa: BLE001
            out["errores"].append(f"orden {k}: {e}")
            await asyncio.sleep(1)
            continue
        t1 = ms()
        out["place"].append(t1 - t0)
        row = d[0]
        if row.get("inTime") and row.get("outTime"):
            out["okx_place"].append((float(row["outTime"]) - float(row["inTime"])) / 1000)
        t2 = ms()
        try:
            await ex._private("POST", "trade/cancel-order", body={"instId": inst["id"], "ordId": row["ordId"]})
            out["cancel"].append(ms() - t2)
        except Exception as e:  # noqa: BLE001
            out["errores"].append(f"cancelación {k}: {e}")
        await asyncio.sleep(1.5)
    return {k: (q(v) if k != "errores" else v) for k, v in out.items()}


async def ws_orders(s: Settings, ex: OkxEuExecutor, inst: dict, n: int) -> dict:
    out = {"place": [], "cancel": [], "okx_place": [], "errores": []}
    async with websockets.connect(WS_PRIV, ping_interval=20, open_timeout=20, family=socket.AF_INET) as ws:
        ts = str(int(time.time()))
        await ws.send(json.dumps({"op": "login", "args": [{"apiKey": s.okx_api_key, "passphrase": s.okx_api_passphrase,
                                                           "timestamp": ts,
                                                           "sign": sign(s.okx_api_secret, ts + "GET/users/self/verify")}]}))
        r = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
        if r.get("event") != "login" or r.get("code") != "0":
            return {"errores": [f"login del WebSocket privado: {r.get('msg')}"]}

        async def call(op: str, args: dict, rid: str) -> tuple[dict, float]:
            t0 = ms()
            await ws.send(json.dumps({"id": rid, "op": op, "args": [args]}))
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
                if m.get("id") == rid:
                    return m, ms() - t0

        for k in range(n):
            bid, _ = await ex.book_inst(inst["id"])
            px = floor_to(bid * (1 - BELOW), inst["tick"])
            m, dt = await call("order", {"instId": inst["id"], "instIdCode": inst["code"], "tdMode": "isolated", "side": "buy", "ordType": "post_only",
                                         "px": f"{px:.10g}", "sz": f"{inst['min']:.10g}"}, f"o{k}")
            row = (m.get("data") or [{}])[0]
            if m.get("code") != "0" or row.get("sCode") not in ("0", None):
                out["errores"].append(f"orden {k}: {m.get('msg')} {row.get('sMsg', '')}".strip())
                await asyncio.sleep(1)
                continue
            out["place"].append(dt)
            if m.get("inTime") and m.get("outTime"):
                out["okx_place"].append((float(m["outTime"]) - float(m["inTime"])) / 1000)
            m2, dt2 = await call("cancel-order", {"instId": inst["id"], "instIdCode": inst["code"], "ordId": row["ordId"]}, f"c{k}")
            if m2.get("code") == "0":
                out["cancel"].append(dt2)
            else:
                out["errores"].append(f"cancelación {k}: {m2.get('msg')}")
            await asyncio.sleep(1.5)
    return {k: (q(v) if k != "errores" else v) for k, v in out.items()}


async def cleanup(ex: OkxEuExecutor, inst: dict) -> list[str]:
    notes = []
    for o in await ex._private("GET", "trade/orders-pending", params={"instId": inst["id"]}):
        await ex._private("POST", "trade/cancel-order", body={"instId": inst["id"], "ordId": o["ordId"]})
        notes.append(f"cancelada una orden que quedaba ({o['ordId']})")
    for p in await ex._private("GET", "account/positions", params={"instId": inst["id"]}):
        pos = float(p.get("pos") or 0)
        if pos:
            await ex._private("POST", "trade/order", body={"instId": inst["id"], "tdMode": "isolated",
                                                           "side": "sell" if pos > 0 else "buy", "ordType": "market",
                                                           "sz": f"{abs(pos):.10g}", "reduceOnly": True})
            notes.append(f"⚠️ HABÍA POSICIÓN ({pos} contratos): cerrada a mercado")
    return notes


async def main(n: int) -> None:
    s = Settings.from_env(Path(__file__).resolve().parents[1])
    if not (s.okx_api_key and s.okx_api_secret and s.okx_api_passphrase):
        raise SystemExit("Faltan EDGE_OKX_API_KEY, EDGE_OKX_API_SECRET o EDGE_OKX_API_PASSPHRASE en .env")
    res: dict = {"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"), "n": n}
    async with httpx.AsyncClient() as h:
        offset, rtt = await clock_offset(h)
        res["reloj"] = {"desfase_ms": round(offset, 1), "mejor_ida_y_vuelta_ms": round(rtt, 1)}
        print(f"Reloj: OKX va {offset:+.0f} ms respecto al VPS (mejor ida y vuelta pública {rtt:.0f} ms)")
        specs = {c: await xperp(h, c) for c in set(FEED_COINS) | set(ORDER_COINS)}
        feed = [specs[c]["id"] for c in FEED_COINS if specs.get(c)]
        print(f"1/3 La vuelta: escuchando {len(feed)} X-Perps 60 s…")
        res["vuelta_ms"] = await feed_delay(feed, offset)
        print("   ", res["vuelta_ms"])

        ex = OkxEuExecutor(Ledger(s.data_dir / "ledger.sqlite"), h, s.data_dir, mode="real", key=s.okx_api_key,
                           secret=s.okx_api_secret, passphrase=s.okx_api_passphrase)

        async def book_inst(inst_id: str) -> tuple[float, float]:
            r = (await ex._public("market/ticker", instId=inst_id))[0]
            return float(r["bidPx"]), float(r["askPx"])
        ex.book_inst = book_inst
        cash = await ex.free_cash()
        bal = (await ex._private("GET", "account/balance", params={"ccy": "USDC"}))[0].get("details") or [{}]
        usdc = float(bal[0].get("availBal") or 0) if bal else 0.0
        print(f"   USDC disponible: {usdc:.2f} (las X-Perps usan USDC como margen; los euros no cuentan)")
        cash = min(cash, usdc)
        cands = []
        for c in ORDER_COINS:
            i = specs.get(c)
            if i:
                bid, _ = await book_inst(i["id"])
                cands.append((i["min"] * i["ct"] * bid, c, i))
        cands.sort(key=lambda x: x[0])
        need, coin, inst = cands[0]
        res["orden"] = {"moneda": coin, "inst": inst["id"], "importe_usd": round(need, 2), "saldo_libre_usd": round(cash, 2)}
        print(f"Órdenes en {inst['id']}: {inst['min']:g} contratos ≈ {need:.2f} $ (saldo libre {cash:.2f} $)")
        if cash < need * 1.05:
            print("   ⚠️ Sin saldo suficiente: no se envía ninguna orden (la medida sería la de un rechazo). Mete unos euros en la")
            print("      parte de X-Perps (derivados) de OKX Europe y vuelve a lanzarlo. Lo de arriba (la vuelta) sí vale.")
            res["ida"] = "sin saldo: no se envió ninguna orden"
            out = s.data_dir / f"latencia_okx_{datetime.now(timezone.utc):%Y%m%d_%H%M}.json"
            out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
            return
        try:
            await ex._ensure_lever_1(inst["id"])
            print(f"2/3 La ida por REST ({n} órdenes)…")
            res["ida_rest_ms"] = await rest_orders(ex, inst, n, offset)
            print("   ", res["ida_rest_ms"])
            print(f"3/3 La ida por WebSocket privado ({n} órdenes)…")
            res["ida_ws_ms"] = await ws_orders(s, ex, inst, n)
            print("   ", res["ida_ws_ms"])
        finally:
            res["limpieza"] = await cleanup(ex, inst)
            print("Limpieza:", res["limpieza"] or "nada que limpiar (ninguna orden ni posición)")
    out = s.data_dir / f"latencia_okx_{datetime.now(timezone.utc):%Y%m%d_%H%M}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"\nGuardado en {out}. Pégame el resumen de arriba (no lleva la clave).")


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 10))
