#!/usr/bin/env python3
"""Que no se pierda nada entre sesiones ni al compactar (petición del usuario, 02-01-2027: «me da miedo perder cosas por
el camino»; «investiga cómo mejorar todo este ciclo de vida»).

Lo que se ha visto que funciona (guía de Anthropic para agentes largos y documentación de Claude Code): el estado vive en
archivos del repositorio, se relee al empezar y tras cada compactación, y lo que tiene que pasar siempre va en un hook, no en
una nota. Tres momentos (.claude/settings.json):

  start       SessionStart (inicio, reanudar y tras compactar): mete en el contexto lo que decide el usuario, lo abierto sin
              empezar, lo desfasado (edge_lab/staleness.py) y los últimos commits. Así una sesión nueva o compactada no
              arranca a ciegas.
  precompact  PreCompact: lo que imprime son instrucciones para el resumen: que copie literal lo que el usuario decide u
              opina y las preguntas abiertas, y que avise si algo aún no está apuntado.
  prompt      UserPromptSubmit: cada mensaje del usuario se guarda tal cual en docs/diario/AAAA-MM.md (en git, para que una
              sesión nueva lo tenga; el usuario, 02-01-2027: «prefiero que no tengas en cuenta que es público»; se quitan
              claves, tokens y correos, que nunca se suben) y se le recuerda a Claude que, si el mensaje trae una
              decisión, una opinión, una idea o una tarea, la apunte EN ESTE MISMO TURNO (docs/lo_que_vale.md §0 y, si toca,
              ROADMAP o ideas.json) y la suba antes de acabar. Lo que pasa en la conversación no espera a un resultado.
              Tras compactar, «start» enseña los últimos mensajes del diario.
  stop        Stop: sube solo el diario (commit y push sin tests: es documentación y el agente del VPS no redespliega por ella).
              Si además quedan otros cambios sin subir, no deja parar una vez (el contenedor se borra y lo no subido se
              pierde). No vuelve a frenar si ya frenó (stop_hook_active).

Nunca rompe la sesión: cualquier fallo sale con 0 y sin decir nada.
"""
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
FOTO = ROOT / "docs" / "lo_que_vale.md"
DIARIO_DIR = ROOT / "docs" / "diario"
_SECRET = re.compile(r"(?i)(key|token|secret|pass(word|phrase)?|clave)\s*[=:]\s*\S+|\b[A-Za-z0-9_\-+/]{32,}\b"
                     r"|[\w.+-]+@[\w-]+\.[\w.]+")


def _diario() -> Path:
    return DIARIO_DIR / f"{datetime.now(timezone.utc):%Y-%m}.md"
MAX_LINES = 60


def _section(text: str, start: str) -> list[str]:
    """Las líneas de la sección «## …start…» hasta la siguiente «## »."""
    out, on = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            if on:
                break
            on = start in line
        if on and line.strip():
            out.append(line)
    return out


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.rstrip()
    except Exception:  # noqa: BLE001
        return ""


def _entries(n: int) -> list[str]:
    files = sorted(DIARIO_DIR.glob("20*.md"))[-2:] if DIARIO_DIR.exists() else []
    text = "".join(f.read_text() for f in files)
    parts = [x.strip() for x in text.split("\n### ")[1:] if x.strip()]
    return parts[-n:]


def prompt(payload: dict) -> str:
    msg = str(payload.get("prompt") or "").strip()
    if msg:
        msg = _SECRET.sub("[quitado]", msg)[:4000]
        path = _diario()
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(f"# Diario de la conversación, {path.stem}\n\nCada mensaje del usuario tal cual (lo escribe "
                            "`.claude/hooks/memoria.py`). Sin claves ni correos. Lo que decide u opina va además a "
                            "`docs/lo_que_vale.md` §0.\n")
        with path.open("a") as f:
            f.write(f"\n### {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC\n{msg}\n")
    return ("[memoria] Si este mensaje del usuario trae una decisión, una opinión, una preferencia, una idea o una tarea, apúntala EN "
            "ESTE TURNO: una línea fechada en docs/lo_que_vale.md §0 (con sus palabras, breves) y, si toca, en el ROADMAP (lista única) "
            "o en research/ideas.json; y súbelo antes de acabar el turno. No esperes a tener un resultado.")


def start(source: str = "") -> str:
    text = FOTO.read_text() if FOTO.exists() else ""
    lines = [f"[memoria del proyecto, {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC] Antes de nada: leer docs/lo_que_vale.md "
             "(foto corta) y ponerla al día en el mismo commit que cada resultado o decisión del usuario."]
    for name in ("Decides tú", "Abierto, sin empezar"):
        sec = _section(text, name)
        if sec:
            lines += sec[: MAX_LINES // 3]
    try:
        sys.path.insert(0, str(ROOT))
        from edge_lab.staleness import check

        stale = check(date.today())
        if stale:
            lines.append("## Desfasado (edge_lab/staleness.py): resolverlo hoy")
            lines += [f"- {x['kind']} ({x['days']} d): {x['what'][:140]}" for x in stale[:8]]
    except Exception:  # noqa: BLE001
        pass
    if source in ("compact", "resume"):
        last = _entries(8)
        if last:
            lines.append("## Últimos mensajes del usuario (docs/diario/, literal): comprobar que todo lo que pide o decide está apuntado")
            lines += [("- " + e.replace("\n", " "))[:300] for e in last]
    log = _git("log", "--oneline", "-5")
    if log:
        lines += ["## Últimos commits", *log.splitlines()]
    return "\n".join(lines[:MAX_LINES + 10])


PRECOMPACT = """Instrucciones para el resumen (hook .claude/hooks/memoria.py, petición del usuario: «que no se pierda»):
1. Copia LITERAL cada mensaje del usuario con una decisión, una opinión, una preferencia o una petición de tarea.
2. Haz una lista de las preguntas que Claude le ha hecho y siguen sin respuesta, y de lo que el usuario dijo que respondería más tarde.
3. Para cada tarea, resultado o decisión de esta parte, di si ya está en el repositorio (docs/lo_que_vale.md, ROADMAP, research/ideas.json,
   RESULTS) con su commit, o si AÚN NO está apuntado. Lo que no esté apuntado, márcalo como «PENDIENTE DE APUNTAR» arriba del todo.
4. Los trabajos en marcha (cola del VPS, procesos en segundo plano, recordatorios programados) con su id y qué se espera de cada uno."""


def _push_diary() -> None:
    if not _git("status", "--porcelain", "--", "docs/diario"):
        return
    _git("add", "--", "docs/diario")
    _git("commit", "-q", "-m", "diario: mensajes del usuario (hook memoria.py)", "--", "docs/diario")
    _git("pull", "-q", "--rebase", "--autostash")
    _git("push", "-q")


def stop(payload: dict) -> dict | None:
    _push_diary()
    if payload.get("stop_hook_active"):
        return None
    dirty = [x for x in _git("status", "--porcelain", "--untracked-files=no").splitlines() if x.strip()]
    if not dirty:
        return None
    files = ", ".join(x[3:] for x in dirty[:6])
    return {"decision": "block",
            "reason": (f"Hay cambios sin subir en el repositorio ({files}). El contenedor se borra y lo no subido se pierde: "
                       "haz commit (con los tests) o, si es a propósito, dile al usuario qué queda sin subir y por qué.")}


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except Exception:  # noqa: BLE001
        payload = {}
    try:
        if mode == "start":
            print(start(str(payload.get("source") or "")))
        elif mode == "prompt":
            print(prompt(payload))
        elif mode == "precompact":
            print(PRECOMPACT)
        elif mode == "stop":
            out = stop(payload)
            if out:
                print(json.dumps(out, ensure_ascii=False))
    except Exception:  # noqa: BLE001 — una ayuda de memoria nunca debe romper la sesión
        pass


if __name__ == "__main__":
    main()
