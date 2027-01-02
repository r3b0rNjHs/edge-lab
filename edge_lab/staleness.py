"""Lo que se ha quedado desfasado (25-12-2026, petición del usuario: «no puede ser que no esté parejo a lo real»).

El calendario (`reviews.py`) y el registro de ideas (`research/ideas.json`) se mantienen a mano. Si una revisión pasa de
fecha o una idea sigue «pendiente» o «probando» cuando su revisión ya fue, el panel lo enseñaría como si nada. Aquí se
detecta solo, con reglas fijas, y lo usan:
- el auditor de cada noche, como hallazgo «desfase» (que el investigador revisa por la mañana y resuelve en su PR);
- el panel, en la pestaña Investigación, con lo que hay que corregir.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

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
    default = reviews is None and ideas is None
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
    if default:
        out += foto(today)
    return sorted(out, key=lambda x: -x["days"])


ROOT = Path(__file__).resolve().parents[1]
_SEEN = re.compile(r"Repasado hasta: §(\d+)")
_BOLD = re.compile(r"\*\*(\d{2})-(\d{2})\*\*")
_SEC = re.compile(r"^## (\d+)\.", re.M)


def _near(today: date, d: int, m: int) -> date | None:
    """Una fecha «dd-mm» sin año: la del año que la deja más cerca de hoy."""
    try:
        cands = [date(today.year + k, m, d) for k in (-1, 0, 1)]
    except ValueError:
        return None
    return min(cands, key=lambda x: abs((x - today).days))


def foto(today: date, text: str | None = None, results: str | None = None) -> list[dict]:
    """docs/lo_que_vale.md (la foto corta que pidió el usuario el 02-01-2027: «me da miedo perder cosas por el camino»):
    desfasada si RESULTS tiene secciones nuevas sin repasar en ella, o si alguna de sus fechas en negrita ya pasó."""
    if text is None:
        p = ROOT / "docs" / "lo_que_vale.md"
        text = p.read_text() if p.exists() else ""
    if results is None:
        p = ROOT / "research" / "RESULTS.md"
        results = p.read_text() if p.exists() else ""
    out = []
    secs = [int(x) for x in _SEC.findall(results)]
    m = _SEEN.search(text)
    seen = int(m.group(1)) if m else 0
    if secs and max(secs) > seen:
        out.append({"kind": "foto corta desfasada", "what": f"docs/lo_que_vale.md está repasado hasta §{seen} y RESULTS llega a §{max(secs)}",
                    "days": max(secs) - seen,
                    "fix": "Pasar a la foto corta lo que valga de las secciones nuevas (o decir que no cambian nada) y subir «Repasado hasta»."})
    past = set()
    dated = re.sub(r"^## 0\..*?(?=^## )", "", text, flags=re.M | re.S)  # §0 es un diario de lo dicho, sus fechas no son citas
    for d, mo in _BOLD.findall(dated):
        when = _near(today, int(d), int(mo))
        if when and when < today and when > today - timedelta(days=200):
            past.add(when)
    for when in sorted(past):
        out.append({"kind": "foto corta desfasada", "what": f"docs/lo_que_vale.md tiene la fecha {when:%d-%m} y ya pasó",
                    "days": (today - when).days,
                    "fix": "Poner lo que salió (pasarlo a confirmado, a «ya sabemos que no» o a la fecha nueva)."})
    return out
