"""Lo que han hecho las tareas programadas (investigador y vigilante), para el resumen diario.

Que nada de lo que encuentran se quede sin mirar: el resumen de cada mañana dice qué PR del investigador espera tu
revisión y qué acciones aplicó el vigilante en las últimas 24 h.
"""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)

REPO = "r3b0rNjHs/edge-lab"  # público: la API de GitHub responde sin clave


async def open_prs(http) -> list[dict]:
    """PR abiertos del investigador (ramas investigador/…). Lista vacía si GitHub no responde."""
    try:
        r = await http.get(f"https://api.github.com/repos/{REPO}/pulls", params={"state": "open", "per_page": 20},
                           headers={"Accept": "application/vnd.github+json"}, timeout=20)
        r.raise_for_status()
        return [{"number": p["number"], "title": p["title"], "created": p["created_at"]}
                for p in r.json() if str(p.get("head", {}).get("ref", "")).startswith("investigador/")]
    except Exception as e:  # noqa: BLE001
        log.warning("resumen: no se pudieron leer los PR de GitHub: %s", e)
        return []


def team_lines(ledger, since: float, prs: list[dict] | None) -> list[str]:
    out = []
    if prs:
        out += ["", "📬 Del investigador, esperando tu revisión (dile a Claude «revisa el PR N»):"]
        out += [f"  #{p['number']} · {p['title'][:110]}" for p in prs[:5]]
    acts = [e for e in ledger.events(500) if e["strategy"] == "vigilante" and e["ts"] >= since
            and e["message"].startswith("acción ")]
    if acts:
        out += ["", f"🛰️ Vigilante: {len(acts)} acciones en el periodo (detalle en los avisos; /deshacer N las quita):"]
        seen = []
        for e in acts:
            msg = e["message"].split(" · motivo:")[0].removeprefix("acción ")
            key = msg.split(":", 1)[-1].strip()
            if key not in seen:
                seen.append(key)
        out += [f"  {m[:120]}" for m in seen[:6]]
    return out
