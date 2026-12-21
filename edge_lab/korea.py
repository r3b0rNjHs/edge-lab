"""Etiquetas de riesgo de Upbit y Bithumb sobre las monedas que operamos (para el vigilante; RESULTS §60).

Upbit y Bithumb marcan monedas «en vigilancia» o «con precaución» (volumen o depósitos disparados, precio distinto del
mundial, concentración en pocas cuentas). §60 vio que hoy casi no coinciden con lo que operan las microtransacciones, pero
es barato vigilarlo: si coinciden, el vigilante lo ve en su resumen y decide. Solo lectura, APIs públicas.
"""

from __future__ import annotations

import time

UPBIT = "https://api.upbit.com/v1/market/all"
BITHUMB = "https://api.bithumb.com/v1/market/all"
KEY = "korea.tags"
CHANGES = "korea.changes"   # historial de etiquetas puestas y quitadas (hacia delante; Bithumb no da su historial)
MAX_CHANGES = 5000
CAUTIONS = {"PRICE_FLUCTUATIONS": "precio muy volátil", "TRADING_VOLUME_SOARING": "volumen disparado",
            "DEPOSIT_AMOUNT_SOARING": "depósitos disparados", "GLOBAL_PRICE_DIFFERENCES": "precio distinto del mundial",
            "CONCENTRATION_OF_SMALL_ACCOUNTS": "concentrado en pocas cuentas"}


def base(inst: str) -> str:
    """AXIS-USDT-SWAP → AXIS; O-USD_UM_XPERP-310620 → O; PF_EGLDUSD → EGLD; OKXEU:XSOXL-USDT → XSOXL."""
    inst = inst.split(":")[-1]
    if inst.startswith("PF_"):
        return inst[3:].removesuffix("USD")
    return inst.split("-")[0]


def parse(upbit: list[dict], bithumb: list[dict]) -> dict[str, list[str]]:
    tags: dict[str, set[str]] = {}
    for m in upbit:
        sym = m["market"].split("-")[-1]
        ev = m.get("market_event") or {}
        if ev.get("warning"):
            tags.setdefault(sym, set()).add("Upbit: en vigilancia")
        for k, on in (ev.get("caution") or {}).items():
            if on:
                tags.setdefault(sym, set()).add(f"Upbit: {CAUTIONS.get(k, k)}")
    for m in bithumb:
        w = m.get("market_warning")
        if w and w != "NONE":
            tags.setdefault(m["market"].split("-")[-1], set()).add(f"Bithumb: {'precaución' if w == 'CAUTION' else w}")
    return {k: sorted(v) for k, v in tags.items()}


async def refresh(http, ledger, now: float | None = None) -> int:
    up = (await http.get(UPBIT, params={"is_details": "true"}, timeout=20)).json()
    bt = (await http.get(BITHUMB, params={"isDetails": "true"}, timeout=20)).json()
    tags = parse(up, bt)
    now = now or time.time()
    prev = ledger.kv_get(KEY)
    if prev:  # la primera lectura solo apunta lo que hay (no son cambios)
        log = ledger.kv_get(CHANGES) or []
        old = prev["tags"]
        for sym in sorted(set(old) | set(tags)):
            a, b = set(old.get(sym, [])), set(tags.get(sym, []))
            log += [[now, sym, "+", t] for t in sorted(b - a)] + [[now, sym, "-", t] for t in sorted(a - b)]
        ledger.kv_set(CHANGES, log[-MAX_CHANGES:])
    ledger.kv_set(KEY, {"ts": now, "tags": tags})
    return len(tags)


def lines(ledger, now: float) -> list[str]:
    """Monedas operadas por las microtransacciones en las últimas 24 h que tienen etiqueta en Corea."""
    st = ledger.kv_get(KEY) or {}
    insts = [r[0] for r in ledger.conn.execute(
        "SELECT DISTINCT inst FROM round_trips WHERE strategy LIKE 'market_maker%' AND exit_ts > ?", (now - 86400,))]
    if not st or not insts:
        return []
    age = (now - st["ts"]) / 3600
    hit = {base(i): st["tags"].get(base(i)) for i in insts}
    hit = {k: v for k, v in hit.items() if v}
    head = f"ETIQUETAS DE COREA en monedas operadas en 24 h (Upbit y Bithumb, hace {age:.1f} h):"
    if not hit:
        return [head, "- ninguna"]
    return [head] + [f"- {k}: {', '.join(v)}" for k, v in sorted(hit.items())]
