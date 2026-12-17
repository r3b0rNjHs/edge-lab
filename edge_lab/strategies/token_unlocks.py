"""Desbloqueos de tokens en papel: vender antes de un cliff grande, cubierto con BTC (idea `desbloqueos-papel`).

Base: research/token_unlocks.py (RESULTS §34). En 489 cliffs ≥ 1 % desde 2020, corto en la moneda + largo en BTC de D−7 al
cierre de D+2 salió elegido en los dos sentidos: +5,06 % hasta 11-2025 y +0,75 % en el último año (t 0,66); frente a
días al azar de las mismas monedas añade +0,9 a +3,7 pp. No pasó por la mitad reciente: esto es la prueba hacia delante.

Regla (research/ideas.json, fijada antes): una vez al día se leen los calendarios de DefiLlama (cliffs sumados por moneda
y día UTC, ≥ 1 % del maxSupply, nunca el primer cliff; símbolo por CoinGecko; perpetuo USDT en OKX). El día D−7, en la
primera comprobación entre las 00:00 y las 12:00 UTC: corto 10 $ en la moneda + largo 10 $ en BTC. Salida a partir de las
00:00 UTC de D+3. Como mucho 5 abiertos. Costes: taker en las 4 patas + 5 pb por lado en la moneda; funding real.
"""

from __future__ import annotations

import asyncio
import json
import logging
import sys
import time
import urllib.parse
import urllib.request
from typing import Callable

import numpy as np

from ..ledger import Ledger
from ..metrics import trade_stats
from .common import utc_day

log = logging.getLogger(__name__)

NAME = "token_unlocks"
OKX = "https://www.okx.com/api/v5"
DL = "https://defillama-datasets.llama.fi"
CG = "https://api.coingecko.com/api/v3/coins/list"
BTC = "BTC-USDT-SWAP"
DAY = 86400
K, M = 7, 2
MIN_SIZE = 0.01
ENTRY_WINDOW = 12 * 3600
MAX_OPEN = 5
LEG = 10.0
SLIP = 0.0005
MIN_TRADES = 40
MAX_DD = -0.25


def cliffs_from_emission(d: dict, by_id: dict, by_addr: dict) -> tuple[str | None, list[tuple[int, float]]]:
    """(símbolo, [(día UTC, tamaño)]) de un calendario de DefiLlama, con el mismo filtro que research/token_unlocks.py."""
    md = d.get("metadata") or {}
    sym = by_id.get(d.get("gecko_id") or "")
    tok = md.get("token") or ""
    if not sym and tok.startswith("coingecko:"):
        sym = by_id.get(tok.split(":", 1)[1])
    if not sym and ":" in tok:
        sym = by_addr.get(tok.split(":", 1)[1].lower())
    supply = (d.get("supplyMetrics") or {}).get("maxSupply") or 0
    if not sym or not supply:
        return None, []
    days: dict[int, float] = {}
    for e in md.get("events", []):
        if e.get("unlockType") == "cliff" and e.get("timestamp"):
            day = int(e["timestamp"]) // DAY * DAY
            days[day] = days.get(day, 0.0) + sum(e.get("noOfTokens") or [0])
    out = sorted(days.items())[1:]  # fuera el primer cliff
    return sym, [(day, n / supply) for day, n in out if n / supply >= MIN_SIZE]


class TokenUnlocksStrategy:
    def __init__(self, ledger: Ledger, http, capital: float, taker_fee: float,
                 notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.http = http
        self.notify = notify or (lambda msg: None)
        self.fee = taker_fee
        self.account = ledger.account(NAME, capital)
        self.account.allow_short = True
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.st.setdefault("upcoming", {})   # "SYM|día" -> {sym, day, size}
        self.st.setdefault("open", {})       # clave -> {sym, day, t, px, btc_px, qty, btc_qty, funding, fund_t}
        self.st.setdefault("done", [])       # claves ya tratadas (entradas o saltadas)
        self.st.setdefault("last_refresh", 0)
        self.st.setdefault("last_px", {})
        self.st.setdefault("missed", 0)

    # --- red ------------------------------------------------------------------------------------------------------
    async def _json(self, url: str, **params):
        r = await self.http.get(url, params=params or None, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
        return r.json()

    async def refresh_schedule(self, now: float) -> None:
        """Lee los calendarios en un proceso aparte: hay calendarios de 17 MB y leerlos aquí subiría la memoria del
        laboratorio por encima del límite de PM2 (400 MB). El proceso hijo suelta toda su memoria al terminar."""
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "edge_lab.strategies.token_unlocks", str(int(now)),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await asyncio.wait_for(proc.communicate(), timeout=1800)
        if proc.returncode != 0:
            raise RuntimeError(f"calendario de desbloqueos: {err.decode()[-300:]}")
        self.st["upcoming"] = json.loads(out)
        self.st["last_refresh"] = now
        log.info("[%s] calendario: %d cliffs ≥ 1 %% en los próximos 30 días", NAME, len(self.st["upcoming"]))

    async def okx_prices(self) -> dict[str, float]:
        d = await self._json(f"{OKX}/market/tickers", instType="SWAP")
        return {x["instId"]: float(x["last"]) for x in d["data"] if x["instId"].endswith("-USDT-SWAP") and x.get("last")}

    async def funding(self) -> dict[str, tuple[int, float]]:
        insts = {f"{p['sym']}-USDT-SWAP" for p in self.st["open"].values()} | ({BTC} if self.st["open"] else set())
        out = {}
        for inst in insts:
            try:
                d = (await self._json(f"{OKX}/public/funding-rate-history", instId=inst, limit=1))["data"]
                if d:
                    out[inst] = (int(d[0]["fundingTime"]) // 1000, float(d[0]["realizedRate"] or d[0]["fundingRate"]))
            except Exception as e:  # noqa: BLE001
                log.debug("funding %s: %s", inst, e)
            await asyncio.sleep(0.12)
        return out

    async def step(self, now: float) -> None:
        if now - self.st["last_refresh"] > DAY:
            try:
                await self.refresh_schedule(now)
            except Exception:  # noqa: BLE001 — sin calendario nuevo se siguen gestionando las abiertas
                log.exception("[%s] no se pudo leer el calendario; se reintenta en 1 h", NAME)
                self.st["last_refresh"] = now - DAY + 3600
        px = await self.okx_prices()
        fund = await self.funding()
        self.process(px, fund, now)

    # --- lógica (sin red, para los tests) --------------------------------------------------------------------------
    def process(self, px: dict[str, float], fund: dict[str, tuple[int, float]], now: float) -> None:
        today = int(now) // DAY * DAY
        done = set(self.st["done"])
        for key, pos in self.st["open"].items():
            for inst, qty in ((f"{pos['sym']}-USDT-SWAP", -pos["qty"]), (BTC, pos["btc_qty"])):
                f = fund.get(inst)
                if f and f[0] > pos["fund_t"].get(inst, pos["t"]):
                    amount = qty * px.get(inst, 0.0) * f[1]  # los largos pagan si la tasa es positiva
                    self.account.charge(amount)
                    pos["funding"] -= amount
                    pos["fund_t"][inst] = f[0]
        for key, ev in sorted(self.st["upcoming"].items(), key=lambda kv: kv[1]["day"]):
            if key in done or key in self.st["open"]:
                continue
            entry_day = ev["day"] - K * DAY
            if today < entry_day:
                continue
            inst = f"{ev['sym']}-USDT-SWAP"
            if today > entry_day or now - entry_day > ENTRY_WINDOW or inst not in px or BTC not in px:
                self.st["missed"] += 1
                self.st["done"].append(key)
                continue
            if len(self.st["open"]) >= MAX_OPEN:
                self.st["missed"] += 1
                self.st["done"].append(key)
                continue
            self._open(key, ev, px[inst], px[BTC], now)
        for key, pos in list(self.st["open"].items()):
            inst = f"{pos['sym']}-USDT-SWAP"
            if now >= pos["day"] + (M + 1) * DAY and inst in px and BTC in px:
                self._close(key, px[inst], px[BTC], now)
        for key, pos in self.st["open"].items():
            for inst in (f"{pos['sym']}-USDT-SWAP", BTC):
                if inst in px:
                    self.st["last_px"][inst] = px[inst]
        self.st["done"] = self.st["done"][-500:]
        self._save()

    def _open(self, key: str, ev: dict, apx: float, bpx: float, now: float) -> None:
        inst = f"{ev['sym']}-USDT-SWAP"
        qty, bqty = LEG / apx, LEG / bpx
        f1 = self.account.apply_fill("sell", inst, qty, apx, self.fee + SLIP)
        f2 = self.account.apply_fill("buy", BTC, bqty, bpx, self.fee)
        self.ledger.record_fill(NAME, inst, "sell", qty, apx, f1, "taker", now, note=f"desbloqueo {ev['size']:.1%}")
        self.ledger.record_fill(NAME, BTC, "buy", bqty, bpx, f2, "taker", now, note=f"cobertura {ev['sym']}")
        self.st["open"][key] = {"sym": ev["sym"], "day": ev["day"], "size": ev["size"], "t": now, "px": apx,
                                "btc_px": bpx, "qty": qty, "btc_qty": bqty, "funding": 0.0, "fund_t": {}}
        self.st["done"].append(key)
        self._event(f"corto {inst} + largo BTC: desbloqueo del {ev['size']:.1%} el "
                    f"{utc_day(ev['day'])}; cierre al final de D+2", now)

    def _close(self, key: str, apx: float, bpx: float, now: float) -> None:
        pos = self.st["open"].pop(key)
        inst = f"{pos['sym']}-USDT-SWAP"
        f1 = self.account.apply_fill("buy", inst, pos["qty"], apx, self.fee + SLIP)
        f2 = self.account.apply_fill("sell", BTC, pos["btc_qty"], bpx, self.fee)
        self.ledger.record_fill(NAME, inst, "buy", pos["qty"], apx, f1, "taker", now, note="D+2")
        self.ledger.record_fill(NAME, BTC, "sell", pos["btc_qty"], bpx, f2, "taker", now, note="D+2")
        gross = -(apx / pos["px"] - 1) + (bpx / pos["btc_px"] - 1)
        cost = 2 * (self.fee + SLIP) + 2 * self.fee
        net = gross - cost + pos["funding"] / LEG
        self.ledger.record_round_trip(
            strategy=NAME, inst=inst, day=utc_day(pos["t"]), status="closed", entry_ts=pos["t"], exit_ts=now,
            entry_px=pos["px"], exit_px=apx, qty=pos["qty"], gross_ret=gross, net_ret=net, fees=cost * LEG,
            ideal_ret=gross, note=f"desbloqueo {pos['size']:.1%} · funding {pos['funding'] / LEG:+.2%}")
        for i in (inst, BTC):
            if i not in self.account.positions:
                self.st["last_px"].pop(i, None)
        self._event(f"cierre {inst}: {net:+.2%} (moneda {-(apx / pos['px'] - 1):+.2%}, BTC {bpx / pos['btc_px'] - 1:+.2%})",
                    now)

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)
        self.notify(f"🔓 {msg}")

    def prices(self) -> dict[str, float]:
        return {i: self.st["last_px"][i] for i in self.account.positions if i in self.st["last_px"]}

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        eq = self.ledger.equity_series(NAME)
        peak, dd = 0.0, 0.0
        for _, v in eq:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1) if peak else dd
        days: dict = {}
        for t in trips:
            days.setdefault(t["day"], []).append(t["net_ret"])
        dm = np.array([np.mean(v) for v in days.values()])
        tday = float(dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm)))) if len(dm) > 1 and dm.std() > 0 else None
        med = float(np.median([t["net_ret"] for t in trips])) if trips else None
        nxt = sorted((v for k, v in self.st["upcoming"].items() if k not in self.st["done"]), key=lambda v: v["day"])
        return {
            "title": "🔓 Desbloqueos de tokens",
            "subtitle": "Corto en la moneda + largo en BTC de 7 días antes de un desbloqueo ≥ 1 % a 2 días después (OKX)",
            "trades": stats,
            "positions": [{"inst": f"{p['sym']}-USDT-SWAP", "side": "corto + BTC", "px": p["px"],
                           "desbloqueo": utc_day(p["day"]), "tamaño": p["size"]} for p in self.st["open"].values()],
            "proximos": [{"moneda": v["sym"], "dia": utc_day(v["day"]), "tamaño": v["size"]} for v in nxt[:10]],
            "missed": self.st["missed"],
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {MIN_TRADES} sucesos cerrados (~2 meses)", "ok": stats["n"] >= MIN_TRADES,
                 "value": stats["n"], "fmt": "num"},
                {"label": "Gana después de costes y funding (media por suceso > 0)",
                 "ok": stats["expectancy"] is not None and stats["expectancy"] > 0, "value": stats["expectancy"]},
                {"label": "Mediana > 0", "ok": med is not None and med > 0, "value": med},
                {"label": "t ≥ 2 con las medias de cada día", "ok": tday is not None and tday >= 2,
                 "value": tday, "fmt": "num"},
                {"label": "Peor caída mejor que −25 %", "ok": dd > MAX_DD, "value": dd},
            ],
        }


# --- proceso hijo: lectura del calendario (python -m edge_lab.strategies.token_unlocks <ahora>) -----------------------
def _get(url: str, **params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{url}?{q}" if q else url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def read_schedule(now: float) -> dict:
    protos = _get(f"{DL}/emissionsProtocolsList")
    cg = _get(CG, include_platform="true")
    by_id = {c["id"]: c["symbol"].upper() for c in cg}
    by_addr: dict[str, str] = {}
    for c in cg:
        for a in (c.get("platforms") or {}).values():
            if a:
                by_addr.setdefault(a.lower(), c["symbol"].upper())
    del cg
    perps = {x["instId"] for x in _get(f"{OKX}/public/instruments", instType="SWAP")["data"]}
    up: dict = {}
    for pr in protos:
        try:
            d = _get(f"{DL}/emissions/{pr}")
        except Exception:  # noqa: BLE001 — un calendario roto no para los demás
            continue
        sym, cl = cliffs_from_emission(d, by_id, by_addr)
        del d
        if sym and f"{sym}-USDT-SWAP" in perps:
            for day, size in cl:
                if now - 3 * DAY < day < now + 30 * DAY:
                    key = f"{sym}|{day}"
                    if key not in up or size > up[key]["size"]:
                        up[key] = {"sym": sym, "day": day, "size": size}
        time.sleep(0.3)
    return up


if __name__ == "__main__":
    print(json.dumps(read_schedule(float(sys.argv[1]) if len(sys.argv) > 1 else time.time())))
