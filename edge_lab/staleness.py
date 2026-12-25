"""Lo que se ha quedado desfasado (25-12-2026, petición del usuario: «no puede ser que no esté parejo a lo real»).

El calendario (`reviews.py`) y el registro de ideas (`research/ideas.json`) se mantienen a mano. Si una revisión pasa de
fecha o una idea sigue «pendiente» o «probando» cuando su revisión ya fue, el panel lo enseñaría como si nada. Aquí se
detecta solo, con reglas fijas, y lo usan:
- el auditor de cada noche, como hallazgo «desfase» (que el investigador revisa por la mañana y resuelve en su PR);
- el panel, en la pestaña Investigación, con lo que hay que corregir.
"""

from __future__ import annotations

import re
from datetime import date

OPEN = ("pendiente", "probando", "reabierta")
QUIET_DAYS = 21  # una idea abierta sin resultado tanto tiempo: o se prueba, o se dice por qué espera
_DATE = re.compile(r"(\d{1,2})-(\d{1,2})-(20\d\d)")
_REV = re.compile(r"revisi[oó]n[^.;]{0,40}?(\d{1,2}-\d{1,2}-20\d\d)", re.I)


def _parse(s: str) -> date | None:
    m = _DATE.fullmatch(s)
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None
    except ValueError:
        return None


def check(today: date, reviews: list[tuple] | None = None, ideas: list[dict] | None = None) -> list[dict]:
    """[{kind, what, days, fix}], de lo más atrasado a lo menos."""
    if reviews is None:
        from .reviews import REVIEWS as reviews
    if ideas is None:
        from .ideas import load
        ideas = load()
    out = []
    for when, what, how in reviews:
        late = (today - when).days
        if late > 0:
            out.append({"kind": "revisión atrasada", "what": what, "days": late,
                        "fix": f"Hacerla ({how}) y quitarla de reviews.py y del ROADMAP, o moverla con el motivo."})
    for i in ideas:
        if i.get("estado") not in OPEN:
            continue
        res = str(i.get("resultado") or "")
        dates = [d for d in (_parse(x) for x in _REV.findall(res)) if d]
        if dates and max(dates) < today:
            out.append({"kind": "idea desfasada", "what": f"{i['id']}: {i.get('idea', '')[:120]}",
                        "days": (today - max(dates)).days,
                        "fix": f"Su revisión era el {max(dates):%d-%m-%Y} y sigue «{i['estado']}»: poner el resultado y el estado."})
            continue
        try:
            age = (today - date.fromisoformat(str(i.get("fecha"))[:10])).days
        except ValueError:
            continue
        if not res.strip() and age > QUIET_DAYS:
            out.append({"kind": "idea desfasada", "what": f"{i['id']}: {i.get('idea', '')[:120]}", "days": age - QUIET_DAYS,
                        "fix": f"«{i['estado']}» desde hace {age} días sin resultado: probarla o apuntar por qué espera."})
    return sorted(out, key=lambda x: -x["days"])
