"""Medidor de latencia de los avisos de Upbit (idea `upbit-avisos-segundos`, regla fijada el 21-12-2026).

§56 vio que el golpe de precio de un aviso de Upbit dura 1-2 minutos: solo sería operable si el VPS lo ve a tiempo.
Esto lo mide hacia delante: sondea la API de avisos con un ritmo que se adapta a lo que Upbit permite y, por cada
aviso nuevo de alta o de riesgo, apunta cuándo se publicó, cuándo lo vimos y el precio del perpetuo de Hyperliquid al
verlo y a +1, +5 y +15 minutos. No opera. Todo queda en el kv `upbit.latency`.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime

from .events import UPBIT, parse_upbit, parse_upbit_risk
from .hyperliquid import INFO_URL

log = logging.getLogger(__name__)

KEY = "upbit.latency"     # {"rows": [...], "stats": {...}}
MAX_ROWS = 2000
START, MIN_EVERY, MAX_EVERY, STEP, CALM = 60.0, 20.0, 600.0, 10.0, 3600.0
OFFSETS = (0, 60, 300, 900)   # segundos tras verlo


class Pacer:
    """Ritmo adaptativo: 429 → dobla la espera (máx. 10 min); 1 h sin 429 → baja 10 s (mín. 20 s)."""

    def __init__(self, every: float = START):
        self.every = every
        self.last_429 = 0.0
        self.last_step = 0.0

    def on_result(self, status: int, now: float) -> float:
        if status == 429:
            self.every = min(MAX_EVERY, self.every * 2)
            self.last_429 = self.last_step = now
        elif now - max(self.last_429, self.last_step) >= CALM and self.every > MIN_EVERY:
            self.every = max(MIN_EVERY, self.every - STEP)
            self.last_step = now
        return self.every


def new_rows(items: list[dict], seen: set[str], now: float) -> list[dict]:
    """Avisos nuevos con moneda (alta o riesgo). Marca todos como vistos."""
    out = []
    for a in items:
        nid = str(a.get("id"))
        if nid in seen:
            continue
        seen.add(nid)
        title = a.get("title", "")
        syms, tipo = parse_upbit(title), "alta"
        if not syms:
            syms, tipo = parse_upbit_risk(title), "riesgo"
        when = a.get("first_listed_at") or a.get("listed_at")
        if not syms or not when:
            continue
        pub = datetime.fromisoformat(when).timestamp()
        out.append({"id": nid, "tipo": tipo, "syms": syms, "title": title[:100], "pub": pub, "seen": now,
                    "latency": round(now - pub, 1), "px": {}})
    return out


def stats(st: dict) -> dict:
    lat = sorted(r["latency"] for r in st["rows"])
    reads, r429 = st["stats"].get("reads", 0), st["stats"].get("r429", 0)
    if not lat:
        return {"n": 0, "reads": reads, "r429": r429}
    return {"n": len(lat), "median": lat[len(lat) // 2], "under90": sum(x <= 90 for x in lat) / len(lat),
            "reads": reads, "r429": r429, "every": st["stats"].get("every")}


async def _mids(http) -> dict[str, float]:
    r = await http.post(INFO_URL, json={"type": "allMids"}, timeout=15)
    return {k: float(v) for k, v in r.json().items() if not k.startswith("@")}


async def run(http, ledger) -> None:
    st = ledger.kv_get(KEY) or {"rows": [], "stats": {}}
    seen = {r["id"] for r in st["rows"]}
    first = not seen
    pacer = Pacer(st["stats"].get("every") or START)
    pending: list[tuple[float, dict, int]] = []   # (cuándo, fila, desfase)
    next_read = 0.0
    while True:
        now = time.time()
        if now >= next_read:
            status = 0
            try:
                r = await http.get(UPBIT, params={"os": "web", "page": 1, "per_page": 20, "category": "trade"},
                                   headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}, timeout=20)
                status = r.status_code
                if status == 200:
                    items = (r.json().get("data") or {}).get("notices") or []
                    rows = new_rows(items, seen, now)
                    if not first:  # la primera lectura solo apunta lo que ya hay
                        for row in rows:
                            st["rows"].append(row)
                            pending += [(now + off, row, off) for off in OFFSETS]
                            log.info("Upbit: aviso %s %s visto con %.0f s de retraso", row["tipo"],
                                     ",".join(row["syms"]), row["latency"])
                    first = False
            except Exception as e:  # noqa: BLE001
                log.debug("Upbit (latencia): %s", e)
            s = st["stats"]
            s["reads"] = s.get("reads", 0) + 1
            s["r429"] = s.get("r429", 0) + (status == 429)
            s["every"] = pacer.on_result(status, now)
            next_read = now + s["every"]
            st["rows"] = st["rows"][-MAX_ROWS:]
            ledger.kv_set(KEY, st)
        due = [p for p in pending if p[0] <= now]
        if due:
            pending = [p for p in pending if p[0] > now]
            try:
                mids = await _mids(http)
                for _, row, off in due:
                    row["px"][str(off)] = {s: mids.get(s) for s in row["syms"]}
                ledger.kv_set(KEY, st)
            except Exception as e:  # noqa: BLE001
                log.debug("Hyperliquid (latencia Upbit): %s", e)
        await asyncio.sleep(5)
