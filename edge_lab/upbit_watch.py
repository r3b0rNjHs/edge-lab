"""Medidor de latencia de los avisos de Upbit (idea `upbit-avisos-segundos`, regla fijada el 21-12-2026).

§56 vio que el golpe de precio de un aviso de Upbit dura 1-2 minutos: solo sería operable si el VPS lo ve a tiempo.
Esto lo mide hacia delante. **Desde el 21-12 (noche) no lee Upbit por su cuenta:** una segunda lectura desde la misma
IP hizo que Upbit frenara 37 veces en una hora al lector de sucesos. Ahora lo alimenta EventHub (events.py) y, por cada
aviso nuevo de alta o de riesgo, apunta cuándo se publicó, cuándo lo vimos y el precio del perpetuo de Hyperliquid al
verlo y a +1, +5 y +15 minutos. No opera. Todo queda en el kv `upbit.latency`.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime

from .events import parse_upbit, parse_upbit_risk
from .hyperliquid import INFO_URL

log = logging.getLogger(__name__)

KEY = "upbit.latency"     # {"rows": [...], "stats": {...}}
MAX_ROWS = 2000
OFFSETS = (0, 60, 300, 900)   # segundos tras verlo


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


def observe(ledger, notice: dict, now: float) -> dict | None:
    """Lo llama el lector de sucesos (EventHub) con cada aviso NUEVO de Upbit que ve: apunta la latencia."""
    rows = new_rows([notice], set(), now)
    if not rows:
        return None
    st = ledger.kv_get(KEY) or {"rows": [], "stats": {}}
    if any(r["id"] == rows[0]["id"] for r in st["rows"]):
        return None
    st["rows"] = (st["rows"] + rows)[-MAX_ROWS:]
    ledger.kv_set(KEY, st)
    log.info("Upbit: aviso %s %s visto con %.0f s de retraso", rows[0]["tipo"], ",".join(rows[0]["syms"]),
             rows[0]["latency"])
    return rows[0]


def count_read(ledger, status: int, every: float) -> None:
    """Cuenta cada lectura del lector de sucesos (y las respuestas 429) para la regla."""
    st = ledger.kv_get(KEY) or {"rows": [], "stats": {}}
    s = st["stats"]
    if s.get("mode") != "pasivo":  # las lecturas del medidor activo (21-12, 4 con 3 respuestas 429) no cuentan
        s.clear()
        s["mode"] = "pasivo"
    s["reads"] = s.get("reads", 0) + 1
    s["r429"] = s.get("r429", 0) + (status == 429)
    s["every"] = every
    ledger.kv_set(KEY, st)


def due(st: dict, now: float) -> list[tuple[dict, int]]:
    """Fotos de precio que tocan: (fila, desfase) con desfase en OFFSETS, aún sin tomar."""
    return [(r, off) for r in st["rows"] for off in OFFSETS
            if str(off) not in r["px"] and now >= r["seen"] + off and now - (r["seen"] + off) < 600]


async def run(http, ledger) -> None:
    """Toma las fotos de precio de Hyperliquid de los avisos apuntados (no lee Upbit: lo hace EventHub)."""
    while True:
        now = time.time()
        st = ledger.kv_get(KEY) or {"rows": [], "stats": {}}
        todo = due(st, now)
        if todo:
            try:
                mids = await _mids(http)
                for row, off in todo:
                    row["px"][str(off)] = {s: mids.get(s) for s in row["syms"]}
                fresh = ledger.kv_get(KEY) or st   # por si EventHub apuntó algo mientras tanto
                byid = {r["id"]: r for r in st["rows"]}
                for r in fresh["rows"]:
                    if r["id"] in byid:
                        r["px"] = byid[r["id"]]["px"]
                ledger.kv_set(KEY, fresh)
            except Exception as e:  # noqa: BLE001
                log.debug("Hyperliquid (latencia Upbit): %s", e)
        await asyncio.sleep(5)
