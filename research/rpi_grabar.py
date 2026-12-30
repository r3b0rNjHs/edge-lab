"""Graba las órdenes RPI ocultas de las X-Perps de OKX Europe (idea mm-rpi-oculto, §178; 29-12-2026).

Cada 3 s, el libro `books-rpi` (3 niveles por lado: precio, total, orgánico) de las 15 X-Perps con más volumen y de las que mira el
escáner de la v16 en X-Perps (la lista se rehace cada hora), y por WebSocket todas sus operaciones (`trades`). El precio orgánico va en el propio libro (columna 3). Con eso se cuenta luego cuántas
ejecuciones del papel de la v16_xp tenían RPI a su precio o mejor.

Uso (cola del VPS):  python research/rpi_grabar.py {OUT} [horas=120]
Escribe {OUT}/rpi_<día>.jsonl.gz (un archivo por día UTC; ~5 MB). Solo datos públicos.
"""
from __future__ import annotations

import asyncio
import gzip
import json
import os
import sys
import time
from pathlib import Path

import httpx
import websockets

HOST = "https://eea.okx.com"
WS = "wss://wseea.okx.com/ws/v5/public"
N, EVERY = 15, 3.0
STATE = "https://edge.yoqze.com/state.json"
MAX_V16 = 12


class Out:
    def __init__(self, d: Path):
        self.d, self.day, self.f = d, None, None

    def w(self, rec: dict) -> None:
        day = time.strftime("%Y%m%d", time.gmtime())
        if day != self.day:
            if self.f:
                self.f.close()
            self.day, self.f = day, gzip.open(self.d / f"rpi_{day}.jsonl.gz", "at")
        self.f.write(json.dumps(rec, separators=(",", ":")) + "\n")


async def top(h: httpx.AsyncClient) -> list[str]:
    """Las 15 X-Perps con más volumen y, además (30-12), las que mira el escáner de la v16 en X-Perps (sale en el panel público):
    las de la v16 son pequeñas y casi nunca están entre las 15 primeras, y la pregunta (a) es sobre ellas."""
    r = (await h.get(f"{HOST}/api/v5/market/tickers", params={"instType": "FUTURES"}, timeout=20)).json()["data"]
    r = [t for t in r if "XPERP" in t["instId"]]
    r.sort(key=lambda t: -float(t.get("volCcy24h") or 0) * float(t.get("last") or 0))
    out = [t["instId"] for t in r[:N]]
    try:
        local = Path(os.environ.get("EDGE_PUBLIC_DIR", "/var/www/edge-lab")) / "state.json"
        try:  # en el VPS, el panel público no siempre contesta a la propia máquina (30-12): se lee el archivo
            st = json.loads(local.read_text())
        except OSError:
            st = (await h.get(STATE, timeout=20)).json()
        sc = st["strategies"]["market_maker_v16_xp"]["scanner"]
        live = {t["instId"] for t in r}
        out += [i for i in list(sc.get("selected") or []) + list(sc.get("candidates") or [])
                if isinstance(i, str) and i in live and i not in out][:MAX_V16]
    except Exception as e:  # noqa: BLE001 — sin el panel, solo las 15
        print("sin las monedas de la v16:", e, flush=True)
    return out


async def books(h: httpx.AsyncClient, out: Out, insts: list[str]) -> None:
    for i in insts:
        t0 = time.time()
        try:
            d = (await h.get(f"{HOST}/api/v5/market/books-rpi", params={"instId": i, "sz": 3}, timeout=10)).json()["data"][0]
            out.w({"k": "b", "i": i, "t": int(d["ts"]), "b": [x[:3] for x in d["bids"]], "a": [x[:3] for x in d["asks"]]})
        except Exception:  # noqa: BLE001 — un fallo suelto no para la grabación
            pass
        await asyncio.sleep(max(0.0, EVERY / len(insts) - (time.time() - t0)))


async def stream(out: Out, insts: list[str], until: float) -> None:
    async with websockets.connect(WS, max_size=2 ** 23, ping_interval=20) as ws:
        args = [{"channel": c, "instId": i} for i in insts for c in ("trades",)]
        await ws.send(json.dumps({"op": "subscribe", "args": args}))
        while time.time() < until:
            try:
                m = json.loads(await asyncio.wait_for(ws.recv(), 30))
            except asyncio.TimeoutError:
                continue
            a, d = m.get("arg") or {}, m.get("data")
            if not d:
                continue
            if a["channel"] == "trades":
                for t in d:
                    out.w({"k": "t", "i": a["instId"], "t": int(t["ts"]), "p": t["px"], "s": t["sz"], "d": t["side"]})
            else:
                x = d[0]
                out.w({"k": "o", "i": a["instId"], "t": int(x["ts"]), "b": x["bids"][0][:2], "a": x["asks"][0][:2]})


async def main(outdir: Path, hours: float) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    out, end = Out(outdir), time.time() + hours * 3600
    async with httpx.AsyncClient(headers={"User-Agent": "edge-lab"}) as h:
        while time.time() < end:
            insts = await top(h)
            out.w({"k": "l", "t": int(time.time() * 1000), "insts": insts})
            hour_end = min(end, time.time() + 3600)
            ws_task = asyncio.create_task(stream(out, insts, hour_end))
            while time.time() < hour_end and not ws_task.done():
                await books(h, out, insts)
            if ws_task.done() and ws_task.exception():
                print("WebSocket caído:", ws_task.exception(), flush=True)
                await asyncio.sleep(5)
            ws_task.cancel()
            print(time.strftime("%H:%M"), "hora grabada", len(insts), "monedas", flush=True)
    if out.f:
        out.f.close()


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 120))
