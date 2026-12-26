"""Lectura para Claude (26-12-2026, petición del usuario): una foto de solo lectura del VPS en `lectura.json`.

La lanza cron cada 10 min (`deploy/setup_lectura.sh`), fuera del proceso del laboratorio: no toca su bucle. Abre la base
en solo lectura y no escribe nada salvo el propio archivo. Caddy la sirve a quien traiga la cabecera X-Lectura-Token
(la de Claude, guardada en su entorno; nunca en el repositorio). Lo que se ve con ella también es solo lectura: el panel.
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import time
from pathlib import Path

KEYS = ("loop.blocks", "loop.panel", "tokens.weekend", "director.status")
HOURS = 72


def _run(cmd: list[str], cwd: Path | None = None) -> str:
    try:
        return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001 — una pieza que falla no deja la foto sin las demás
        return ""


def pm2() -> dict | None:
    out = _run(["pm2", "jlist"])
    try:
        for p in json.loads(out or "[]"):
            if p.get("name") == "edge-lab":
                e = p.get("pm2_env", {})
                return {"status": e.get("status"), "restarts": e.get("restart_time"),
                        "uptime_s": round(time.time() - e.get("pm_uptime", 0) / 1000) if e.get("pm_uptime") else None,
                        "memory_mb": round(p.get("monit", {}).get("memory", 0) / 1e6)}
    except ValueError:
        pass
    return None


def snapshot(root: Path, db: Path, now: float | None = None) -> dict:
    now = now or time.time()
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
    kv = {k: v for k, v in c.execute("select key, value from kv where key in (%s) or key like '%%.counters'"
                                     % ",".join("?" * len(KEYS)), KEYS)}
    out: dict = {"ts": now, "commit": _run(["git", "log", "-1", "--format=%h %cI %s"], cwd=root), "pm2": pm2()}
    for k, v in kv.items():
        try:
            out.setdefault("kv", {})[k] = json.loads(v)
        except ValueError:
            out.setdefault("kv", {})[k] = v
    if "loop.blocks" in out.get("kv", {}):
        from .loopwatch import summary
        out["atascos"] = summary(out["kv"]["loop.blocks"], now)
    cols = ("strategy", "inst", "status", "entry_ts", "exit_ts", "entry_px", "exit_px", "qty", "gross_ret", "net_ret",
            "fees", "note")
    rows = c.execute(f"select {','.join(cols)} from round_trips where exit_ts >= ? order by exit_ts", (now - HOURS * 3600,))
    out["operaciones_72h"] = [dict(zip(cols, r)) for r in rows]
    out["eventos_24h"] = [dict(zip(("ts", "level", "strategy", "message"), r)) for r in
                          c.execute("select ts, level, strategy, message from events where ts >= ? and level != 'info' "
                                    "order by ts desc limit 200", (now - 86400,))]
    c.close()
    return out


def write(root: Path, db: Path, public: Path) -> Path:
    path = public / "lectura.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(snapshot(root, db), ensure_ascii=False, default=str))
    os.replace(tmp, path)
    return path
