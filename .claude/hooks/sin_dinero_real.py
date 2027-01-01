#!/usr/bin/env python3
"""Freno de Claude Code: nada que encienda el dinero real sin un sí del usuario (31-12-2026).

Hook PreToolUse del repositorio (.claude/settings.json): lo cumplen esta sesión, el investigador y el vigilante.
Bloquea (sale con 2 y explica por qué):
  - Bash que ponga EDGE_EXEC_MODE / EDGE_OKX_EXEC_MODE / EDGE_MM_REAL_MODE / EDGE_MECHAS_REAL_MODE a «real» (variable o escrito en .env).
  - Bash que entre al VPS por ssh/scp/rsync (tocar el VPS es cosa del usuario).
  - Bash o Edit/Write que quiten la cabecera de cuenta de prueba («x-simulated-trading» a 0).
  - Edit/Write que escriban esas líneas «=real» en código o configuración (no en tests/ ni en documentación .md).
Para algo de verdad: el usuario lo hace a mano o dice «sí» y lo hace él en el VPS.
"""
import json
import re
import sys

MODO_REAL = re.compile(r"EDGE_(?:OKX_)?(?:EXEC|MM_REAL|MECHAS_REAL)_MODE\s*[=:]\s*[\"']?real\b", re.I)  # MECHAS: 1-1-2027
SIN_PRUEBA = re.compile(r"x-simulated-trading[\"'\]]*\s*[:=,]\s*[\"']?0\b", re.I)
VPS = re.compile(r"(^|[\s;&|(])(ssh|scp|rsync|sftp)\s[^\n]*(149\.202\.57\.157|ubuntu@|deploy@|yoqze)", re.I)
SOLO_LEER = re.compile(r"^\s*(grep|rg|git\s+(log|show|diff|grep))\b")

AVISO = ("FRENADO por .claude/hooks/sin_dinero_real.py: {motivo}. El dinero real necesita un «sí» explícito "
         "del usuario y lo enciende él en el VPS; no lo hago yo. Si es un falso aviso, díselo al usuario.")


def frenar(motivo: str) -> None:
    print(AVISO.format(motivo=motivo), file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        d = json.load(sys.stdin)
    except Exception:
        return
    tool = d.get("tool_name", "")
    ti = d.get("tool_input") or {}
    if tool == "Bash":
        cmd = ti.get("command") or ""
        if SOLO_LEER.search(cmd):
            return
        if MODO_REAL.search(cmd):
            frenar("la orden pone un modo de dinero real («…_MODE=real»)")
        if SIN_PRUEBA.search(cmd):
            frenar("la orden quita la marca de cuenta de prueba de OKX")
        if VPS.search(cmd):
            frenar("la orden entra al VPS; tocar el VPS es cosa del usuario")
    elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = ti.get("file_path") or ti.get("notebook_path") or ""
        if "/tests/" in path or path.endswith(".md") or path.endswith("sin_dinero_real.py"):
            return
        texto = ti.get("new_string") or ti.get("content") or ti.get("new_source") or ""
        texto += "".join(e.get("new_string", "") for e in ti.get("edits") or [])
        if MODO_REAL.search(texto):
            frenar(f"el cambio en {path} escribe un modo de dinero real («…_MODE=real»)")
        if SIN_PRUEBA.search(texto):
            frenar(f"el cambio en {path} quita la marca de cuenta de prueba de OKX")


if __name__ == "__main__":
    main()
