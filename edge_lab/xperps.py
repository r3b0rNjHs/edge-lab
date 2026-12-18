"""X-Perps de OKX Europe (MiFID II): la vía regulada desde España para perpetuos (docs/palancas.md §1).

Son futuros con vencimiento a 5 años y funding cada 8 h, con id `<MONEDA>-USD_UM_XPERP-<AAMMDD>` (cada moneda tiene
su propia fecha). Datos públicos de eea.okx.com, sin clave.

- `snapshot()`: foto de mejor compra y venta de todas las X-Perps y del perpetuo global USDT-SWAP de la misma moneda,
  para la tabla `xperp_spread` de la grabadora (idea mm-xperps, palanca 1e).
- `XPerpClient`: libro, índice y funding de una X-Perp para las estrategias que se ejecutan en ellas (palanca 1d).
"""

from __future__ import annotations

import logging
import time

import httpx

log = logging.getLogger(__name__)

BASE = "https://eea.okx.com/api/v5"
TAG = "_UM_XPERP"
FEE_MAKER, FEE_TAKER = 0.0002, 0.0005  # cuenta estándar de X-Perps (okx.com/en-eu/x-perps, 18-12-2026)


async def _get(client: httpx.AsyncClient, path: str, **params) -> list[dict]:
    r = await client.get(f"{BASE}/{path}", params=params, timeout=20)
    r.raise_for_status()
    d = r.json()
    if d.get("code") != "0":
        raise RuntimeError(f"OKX {path}: {d.get('msg')}")
    return d["data"]


def coin_of(inst_id: str) -> str:
    return inst_id.split("-")[0]


def snapshot_rows(xp_inst: list[dict], xp_tick: list[dict], sw_inst: list[dict], sw_tick: list[dict],
                  ts: int) -> list[tuple]:
    """Filas (ts, inst, venue, bid, ask, bid_sz, ask_sz, ct_val, day_vlm en $) de X-Perps y perpetuos globales."""
    ct = {i["instId"]: float(i.get("ctVal") or 1) for i in xp_inst + sw_inst}
    xp_ids = {i["instId"] for i in xp_inst if TAG in i["instId"]}
    coins = {coin_of(i) for i in xp_ids}
    out = []
    for venue, ticks, keep in (("xperp", xp_tick, lambda t: t["instId"] in xp_ids),
                               ("swap", sw_tick, lambda t: t["instId"].endswith("-USDT-SWAP")
                                and coin_of(t["instId"]) in coins)):
        for t in ticks:
            if not keep(t):
                continue
            try:
                bid, ask, last = float(t["bidPx"]), float(t["askPx"]), float(t["last"] or 0)
                vlm = float(t.get("volCcy24h") or 0) * last
                out.append((ts, t["instId"], venue, bid, ask, float(t.get("bidSz") or 0), float(t.get("askSz") or 0),
                            ct.get(t["instId"], 1.0), vlm))
            except (TypeError, ValueError, KeyError):
                continue  # sin libro en ese instante
    return out


class Snapshotter:
    """Foto cada 10 min; las listas de instrumentos se refrescan una vez al día."""

    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.inst: tuple[list, list] | None = None
        self.inst_t = 0.0

    async def rows(self, now: float | None = None) -> list[tuple]:
        now = now or time.time()
        if self.inst is None or now - self.inst_t > 86400:
            self.inst = (await _get(self.client, "public/instruments", instType="FUTURES"),
                         await _get(self.client, "public/instruments", instType="SWAP"))
            self.inst_t = now
        xp_tick = await _get(self.client, "market/tickers", instType="FUTURES")
        sw_tick = await _get(self.client, "market/tickers", instType="SWAP")
        return snapshot_rows(self.inst[0], xp_tick, self.inst[1], sw_tick, int(now))


class XPerpClient:
    """Una X-Perp concreta (por moneda): resuelve el id vigente y da libro, índice y funding."""

    def __init__(self, client: httpx.AsyncClient, coin: str):
        self.client = client
        self.coin = coin
        self.inst_id: str | None = None
        self.ct_val = 1.0
        self.lot = 0.01

    async def resolve(self) -> str:
        if self.inst_id is None:
            fam = f"{self.coin}-USD{TAG}"
            rows = [i for i in await _get(self.client, "public/instruments", instType="FUTURES")
                    if i.get("instFamily") == fam and i.get("state") == "live"]
            if not rows:
                raise RuntimeError(f"no hay X-Perp viva de {self.coin}")
            i = sorted(rows, key=lambda r: r["instId"])[0]
            self.inst_id, self.ct_val, self.lot = i["instId"], float(i["ctVal"]), float(i["lotSz"])
        return self.inst_id

    def step(self) -> float:
        """Cantidad mínima (en unidades del subyacente) que se puede comprar o vender."""
        return self.lot * self.ct_val

    async def book(self) -> tuple[float, float]:
        t = (await _get(self.client, "market/ticker", instId=await self.resolve()))[0]
        return float(t["bidPx"]), float(t["askPx"])

    async def index(self) -> float:
        return float((await _get(self.client, "market/index-tickers", instId=f"{self.coin}-USD"))[0]["idxPx"])

    async def funding_sum(self, since: float) -> float:
        rows = await _get(self.client, "public/funding-rate-history", instId=await self.resolve(), limit="100")
        return sum(float(r["realizedRate"] or r["fundingRate"] or 0) for r in rows
                   if int(r["fundingTime"]) >= since * 1000)
