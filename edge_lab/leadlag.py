"""Grabadora Binance frente a OKX al cuarto de segundo (idea `adelanto-binance-ms`, 22-12-2026).

Pregunta: en monedas medianas, ¿se mueve antes el precio de Binance que el de OKX? Si es así, se podría operar en OKX
la moneda que va con retraso. Con velas de 1 min no se vio nada (§36); aquí se mira a otra escala.

Solo graba, no opera. Desde el contenedor de Claude no se llega a Binance: esto corre en el VPS.

- Monedas: BTC, ETH y SOL de referencia y las 15 siguientes a las 20 primeras por volumen de OKX que también estén en
  los perpetuos USDT de Binance. Se eligen una vez y se guardan en data/leadlag/coins.json, para que los días sean
  comparables.
- Binance: `bookTicker` de los perpetuos (fstream). OKX: `bbo-tbt` de los perpetuos (mejor compra y venta, al momento).
- Cada 250 ms se escribe una fila por moneda si cambió algo en alguno de los dos lados: hora local (ms), moneda, compra y
  venta de Binance con su hora de bolsa, compra y venta de OKX con su hora de bolsa.
- **Monedas de las micro (27-12, §145):** además de las fijas, cada 30 min se añaden las que mira el escáner de las micro y que
  tienen perpetuo en Binance (hasta MAX_DYN). Si la lista cambia, se reconectan los dos WebSocket.
- Un archivo por día, data/leadlag/AAAA-MM-DD.csv.gz (unos 10 MB/día). Se borran los de más de 45 días. No va a la copia.
"""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

BN_REST = "https://fapi.binance.com/fapi/v1/ticker/24hr"
BN_WS = "wss://fstream.binance.com/stream?streams="
OKX_REST = "https://www.okx.com/api/v5/market/tickers"
OKX_WS = "wss://ws.okx.com:8443/ws/v5/public"
REF = ("BTC", "ETH", "SOL")
SKIP, TAKE = 20, 15
STEP, KEEP_DAYS = 0.25, 45
REFRESH, MAX_DYN = 1800, 45
STATUS_KEY = "leadlag.status"
HEADER = "t_ms,coin,bn_bid,bn_ask,bn_ms,ok_bid,ok_ask,ok_ms\n"


def base_of(sym: str) -> str:
    """1000PEPEUSDT → PEPE, 1000000MOGUSDT → MOG, SOLUSDT → SOL."""
    b = sym[:-4]
    for p in ("1000000", "1000"):
        if b.startswith(p) and len(b) > len(p):
            return b[len(p):]
    return b


def pick(bn_tickers: list[dict], okx_tickers: list[dict]) -> dict[str, dict[str, str]]:
    bn = {}
    for x in bn_tickers:
        s = x.get("symbol", "")
        if s.endswith("USDT"):
            bn.setdefault(base_of(s), s)
    ranked = []
    for x in okx_tickers:
        inst = x.get("instId", "")
        if not inst.endswith("-USDT-SWAP"):
            continue
        c = inst.split("-")[0]
        try:
            vol = float(x.get("volCcy24h") or 0) * float(x.get("last") or 0)
        except ValueError:
            continue
        if c in bn:
            ranked.append((vol, c, inst))
    ranked.sort(reverse=True)
    out = {c: {"bn": bn[c], "okx": f"{c}-USDT-SWAP"} for c in REF if c in bn}
    for _, c, inst in [r for r in ranked if r[1] not in REF][SKIP:SKIP + TAKE]:
        out[c] = {"bn": bn[c], "okx": inst}
    return out


class LeadLagRecorder:
    def __init__(self, data_dir: Path, ledger=None, http: httpx.AsyncClient | None = None, extra=None):
        self.dir = Path(data_dir) / "leadlag"
        self.ledger, self.http = ledger, http
        self.extra = extra  # función → instrumentos de OKX (p. ej. las monedas del escáner de las micro)
        self.fixed: dict[str, dict[str, str]] = {}
        self.bn_syms: dict[str, str] = {}  # moneda → símbolo del perpetuo USDT de Binance
        self.gen = 0  # sube cuando cambia la lista: los WebSocket se reconectan
        self.coins: dict[str, dict[str, str]] = {}
        self.bn: dict[str, tuple[float, float, int]] = {}
        self.ok: dict[str, tuple[float, float, int]] = {}
        self.last: dict[str, tuple] = {}
        self.rows = 0
        self.msgs = {"bn": 0, "ok": 0}

    async def load_coins(self) -> None:
        f = self.dir / "coins.json"
        h = self.http or httpx.AsyncClient()
        bn = (await h.get(BN_REST, timeout=30)).json()
        for x in bn:
            s = x.get("symbol", "")
            if s.endswith("USDT"):
                self.bn_syms.setdefault(base_of(s), s)
        if f.exists():
            self.fixed = json.loads(f.read_text())
        else:
            okx = (await h.get(OKX_REST, params={"instType": "SWAP"}, timeout=30)).json()["data"]
            self.fixed = pick(bn, okx)
            self.dir.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(self.fixed, indent=1))
        self.refresh()
        log.info("grabadora Binance-OKX: %d monedas (%s)", len(self.coins), ", ".join(self.coins))

    def refresh(self) -> bool:
        """Fijas + las de `extra` que tiene Binance. Devuelve True si la lista ha cambiado."""
        coins = dict(self.fixed)
        dyn = sorted(i for i in (self.extra() if self.extra else ()) if i.endswith("-USDT-SWAP"))
        for inst in dyn:
            c = inst.split("-")[0]
            if c in self.bn_syms and c not in coins and len(coins) < len(self.fixed) + MAX_DYN:
                coins[c] = {"bn": self.bn_syms[c], "okx": inst}
        if set(coins) == set(self.coins):
            return False
        self.coins = coins
        self.gen += 1
        return True

    # --- mensajes -------------------------------------------------------------------------------------------------
    def on_bn(self, msg: dict, by_sym: dict[str, str]) -> None:
        d = msg.get("data") or {}
        c = by_sym.get(d.get("s", ""))
        if c:
            self.bn[c] = (float(d["b"]), float(d["a"]), int(d.get("T") or d.get("E") or 0))
            self.msgs["bn"] += 1

    def on_ok(self, msg: dict, by_inst: dict[str, str]) -> None:
        c = by_inst.get((msg.get("arg") or {}).get("instId", ""))
        for d in msg.get("data") or []:
            if c and d.get("bids") and d.get("asks"):
                self.ok[c] = (float(d["bids"][0][0]), float(d["asks"][0][0]), int(d.get("ts") or 0))
                self.msgs["ok"] += 1

    def snapshot(self, now_ms: int) -> list[str]:
        out = []
        for c in self.coins:
            b, o = self.bn.get(c), self.ok.get(c)
            if not b or not o:
                continue
            key = (b[0], b[1], o[0], o[1])
            if self.last.get(c) == key:
                continue
            self.last[c] = key
            out.append(f"{now_ms},{c},{b[0]:.10g},{b[1]:.10g},{b[2]},{o[0]:.10g},{o[1]:.10g},{o[2]}\n")
        return out

    # --- archivos -------------------------------------------------------------------------------------------------
    def path_for(self, t: float) -> Path:
        return self.dir / f"{datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d}.csv.gz"

    def prune(self, now: float) -> None:
        for f in self.dir.glob("*.csv.gz"):
            try:
                day = datetime.strptime(f.name[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()
            except ValueError:
                continue
            if now - day > KEEP_DAYS * 86400:
                f.unlink(missing_ok=True)

    async def writer(self) -> None:
        buf: list[str] = []
        last_flush = last_refresh = time.time()
        while True:
            await asyncio.sleep(STEP)
            now = time.time()
            buf += self.snapshot(int(now * 1000))
            if now - last_refresh >= REFRESH:
                last_refresh = now
                try:
                    if self.refresh():
                        log.info("grabadora Binance-OKX: ahora %d monedas", len(self.coins))
                except Exception:  # noqa: BLE001 — la lista vieja sigue valiendo
                    log.exception("grabadora Binance-OKX: fallo al renovar las monedas")
            if now - last_flush >= 60 and buf:
                f = self.path_for(now)
                new = not f.exists()
                with gzip.open(f, "at") as g:
                    if new:
                        g.write(HEADER)
                    g.writelines(buf)
                self.rows += len(buf)
                buf, last_flush = [], now
                if self.ledger is not None:
                    self.ledger.kv_set(STATUS_KEY, {"ts": now, "coins": list(self.coins), "rows": self.rows,
                                                    "msgs": dict(self.msgs), "file": f.name})
                self.prune(now)

    # --- conexiones -----------------------------------------------------------------------------------------------
    async def run_bn(self) -> None:
        import websockets

        backoff = 1.0
        while True:
            g = self.gen
            by_sym = {v["bn"]: c for c, v in self.coins.items()}
            url = BN_WS + "/".join(f"{s.lower()}@bookTicker" for s in by_sym)
            try:
                async with websockets.connect(url, ping_interval=20, open_timeout=20, close_timeout=2) as ws:
                    log.info("grabadora: WebSocket Binance conectado (%d monedas)", len(by_sym))
                    backoff = 1.0
                    while self.gen == g:
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=5)
                        except asyncio.TimeoutError:
                            continue
                        self.on_bn(json.loads(raw), by_sym)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("grabadora: Binance cortado (%s); reintento en %.0f s", type(e).__name__, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 300)

    async def run_ok(self) -> None:
        import websockets

        backoff = 1.0
        while True:
            g = self.gen
            by_inst = {v["okx"]: c for c, v in self.coins.items()}
            sub = {"op": "subscribe", "args": [{"channel": "bbo-tbt", "instId": i} for i in by_inst]}
            try:
                async with websockets.connect(OKX_WS, ping_interval=None, open_timeout=20, close_timeout=2) as ws:
                    await ws.send(json.dumps(sub))
                    log.info("grabadora: WebSocket OKX conectado (%d monedas)", len(by_inst))
                    backoff = 1.0
                    while self.gen == g:
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=20)
                        except asyncio.TimeoutError:
                            await ws.send("ping")
                            continue
                        if raw != "pong":
                            self.on_ok(json.loads(raw), by_inst)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001
                log.warning("grabadora: OKX cortado (%s); reintento en %.0f s", type(e).__name__, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 300)

    async def run(self) -> None:
        while not self.coins:
            try:
                await self.load_coins()
            except Exception as e:  # noqa: BLE001
                log.warning("grabadora Binance-OKX: no se pudieron elegir las monedas (%s); reintento en 10 min", e)
                await asyncio.sleep(600)
        await asyncio.gather(self.run_bn(), self.run_ok(), self.writer())
