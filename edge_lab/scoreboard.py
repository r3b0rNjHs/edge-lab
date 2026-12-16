"""Marcador del investigador (docs/investigador.md, paso E): qué ha propuesto, qué llegó a papel y si gana a la
versión de la que salió. Con él se decide en la revisión del 16-03-2027 si el investigador sirve.

Las propuestas son las ideas de `research/ideas.json` con `origen: "investigador"`. Cuando una se programa como
versión nueva, la idea lleva además `version` (nombre de la estrategia nueva) y `base` (la estrategia de la que sale).

Regla fijada el 16-12-2026, antes de la primera propuesta: una versión **gana a su base** si, desde que arrancó la
versión, su cuenta rinde más que la de la base en todo el periodo y en cada una de sus dos mitades, con al menos
MIN_DAYS días en común y MIN_TRIPS operaciones cerradas de la versión. Antes de eso: «⏳ midiendo».
Criterio del investigador (16-03-2027): al menos una versión suya gana a su base.
"""

from __future__ import annotations

from pathlib import Path

from .compare import _halves, _start, _trips, account
from .ledger import Ledger

MIN_DAYS = 14
MIN_TRIPS = 30


def _verdict(ledger: Ledger, version: str, base: str, now: float) -> dict:
    a = _start(ledger, version)
    b0 = _start(ledger, base)
    if a is None:
        return {"stage": "propuesta", "verdict": "sin arrancar"}
    if b0 is None:
        return {"stage": "papel", "verdict": "⚠ la base no tiene datos"}
    a = max(a, b0)
    days = (now - a) / 86400
    n = sum(1 for t in _trips(ledger, version) if t["exit_ts"] >= a)
    parts = []
    for label, x, y in _halves(a, now):
        v, bb = account(ledger, version, x, y), account(ledger, base, x, y)
        parts.append({"part": label, "version": v["ret"], "base": bb["ret"],
                      "better": None if v["ret"] is None or bb["ret"] is None else v["ret"] > bb["ret"]})
    out = {"stage": "papel", "since": a, "days": days, "trips": n, "parts": parts}
    if days < MIN_DAYS or n < MIN_TRIPS or any(p["better"] is None for p in parts):
        out["verdict"] = f"⏳ midiendo ({days:.0f} de {MIN_DAYS} días · {n} de {MIN_TRIPS} operaciones)"
    elif all(p["better"] for p in parts):
        out["verdict"] = "✅ gana a su base"
    else:
        out["verdict"] = "❌ no gana a su base"
    return out


def build(ideas: list[dict], ledger_db: Path | None, now: float) -> dict:
    mine = [i for i in ideas if i.get("origen") == "investigador"]
    ledger = Ledger(ledger_db) if ledger_db and ledger_db.exists() else None
    rows = []
    for i in mine:
        r = {"id": i["id"], "fecha": i["fecha"], "idea": i["idea"], "estado": i["estado"],
             "version": i.get("version"), "base": i.get("base")}
        if not i.get("version"):
            r.update(stage="idea", verdict=i["estado"])
        elif i["estado"] == "descartada":
            r.update(stage="rechazada", verdict="descartada")
        elif ledger is None:
            r.update(stage="propuesta", verdict="sin registro")
        else:
            r.update(_verdict(ledger, i["version"], i["base"], now))
        rows.append(r)
    count = lambda f: sum(1 for r in rows if f(r))  # noqa: E731
    totals = {"ideas": len(rows), "propuestas": count(lambda r: r["version"]),
              "papel": count(lambda r: r["stage"] == "papel"),
              "ganan": count(lambda r: r.get("verdict", "").startswith("✅")),
              "no_ganan": count(lambda r: r.get("verdict", "").startswith("❌")),
              "rechazadas": count(lambda r: r["stage"] == "rechazada")}
    return {"rows": rows, "totals": totals, "rule": f"gana si rinde más que su base en todo el periodo y en las dos "
            f"mitades, con ≥ {MIN_DAYS} días y ≥ {MIN_TRIPS} operaciones", "goal": "16-03-2027: ≥ 1 versión que gane"}


def summary_line(board: dict) -> str | None:
    t = board["totals"]
    if not t["ideas"]:
        return None
    return (f"🔬 Investigador: {t['ideas']} ideas · {t['propuestas']} propuestas · {t['papel']} en papel · "
            f"{t['ganan']} ganan a su base")


def report(board: dict) -> str:
    t = board["totals"]
    out = ["===== Marcador del investigador", f"Regla (fijada el 16-12-2026): {board['rule']}. Objetivo: {board['goal']}.",
           f"Ideas suyas: {t['ideas']} · propuestas: {t['propuestas']} · en papel: {t['papel']} · ganan: {t['ganan']} · "
           f"no ganan: {t['no_ganan']} · rechazadas: {t['rechazadas']}"]
    if not board["rows"]:
        out.append("Todavía no hay ideas del investigador.")
    for r in board["rows"]:
        out.append(f"  {r['fecha']} · {r['idea']}")
        if r["version"]:
            out.append(f"     {r['version']} frente a {r['base']}: {r['verdict']}")
            for p in r.get("parts", []):
                f = lambda x: "—" if x is None else f"{x:+.2%}"  # noqa: E731
                out.append(f"       {p['part']:8s} versión {f(p['version'])} · base {f(p['base'])}")
        else:
            out.append(f"     {r['verdict']}")
    return "\n".join(out)
