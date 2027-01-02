"""Registro de ideas (docs/investigador.md §4): todo lo probado y lo pendiente, para no repetir y para contar
cuántas cosas se han probado. Antes de probar una idea se apunta aquí con su regla y su fecha."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / "research" / "ideas.json"
STATES = ("pendiente", "probando", "probada", "papel", "aprobada", "descartada", "reabierta")
FIELDS = ("id", "fecha", "familia", "idea", "regla", "estado", "resultado", "donde", "origen")


def load(path: Path = PATH) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["ideas"]


def validate(ideas: list[dict]) -> list[str]:
    errs, seen = [], set()
    for i in ideas:
        missing = [f for f in FIELDS if f not in i]
        if missing:
            errs.append(f"{i.get('id')}: faltan {missing}")
        if i.get("estado") not in STATES:
            errs.append(f"{i.get('id')}: estado desconocido {i.get('estado')!r}")
        if i.get("version") and not i.get("base"):
            errs.append(f"{i.get('id')}: tiene version pero no base (la estrategia de la que sale)")
        if i.get("estado") in ("pendiente", "probando", "reabierta") and not i.get("siguiente"):
            # 26-12-2026 (petición del usuario): lo abierto tiene que decir qué falta y cuándo, para que no parezca olvidado
            errs.append(f"{i.get('id')}: abierta sin «siguiente» (qué falta y cuándo)")
        if i.get("estado") in ("pendiente", "probando", "reabierta"):
            # 02-01-2027 (petición del usuario): qué datos usa y cuáles le faltan (docs/datos.md §6), para no bajar dos veces lo mismo
            dat = i.get("datos")
            if not isinstance(dat, dict) or not dat.get("usa") or not dat.get("falta"):
                errs.append(f"{i.get('id')}: abierta sin «datos» {{usa, falta}} (docs/datos.md §6; «—» si no usa o no le falta nada)")
        if i.get("id") in seen:
            errs.append(f"{i.get('id')}: repetida")
        seen.add(i.get("id"))
    return errs


def table(ideas: list[dict], state: str | None = None) -> str:
    c = Counter(i["estado"] for i in ideas)
    out = [f"Registro de ideas: {len(ideas)} · " + " · ".join(f"{s} {c[s]}" for s in STATES if c[s])]
    for s in STATES:
        rows = [i for i in ideas if i["estado"] == s and (state is None or state == s)]
        if not rows:
            continue
        out += ["", f"== {s} ({len(rows)})"]
        for i in rows:
            out.append(f"  {i['fecha']} · {i['familia']} · {i['idea']}")
            out.append(f"     → {i['resultado']}" + (f"  [{i['donde']}]" if i["donde"] else ""))
    return "\n".join(out)
