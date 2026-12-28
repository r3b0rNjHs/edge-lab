"""Archivo de estrategias terminadas (28-12-2026, docs/ciclo_de_vida.md).

Una estrategia con decisión final sale del bot y deja aquí su foto final: lo único útil de su papel. El panel enseña el archivo
(pestaña «Archivo») sin calcular nada; el historial en `data/ledger.sqlite` no se borra.

  foto = export(db, "market_maker_v3", motivo="...")      # de una copia del registro (solo lectura)
  python -m edge_lab archivar REGISTRO.sqlite CARPETA nombre[:motivo] ...
"""

from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from .metrics import max_drawdown

DIR = Path(__file__).resolve().parent.parent / "research" / "archivo"


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def export(db: Path | str, name: str, motivo: str, now: float | None = None) -> dict:
    """Foto final de una estrategia desde el registro: resumen, operaciones cerradas y curva de capital diaria."""
    from . import registry, summary  # aquí: summary importa medio laboratorio
    now = now or time.time()
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    acc = c.execute("select cash, positions, start_capital, created_ts from accounts where strategy=?", (name,)).fetchone()
    cols = ("inst", "day", "status", "entry_ts", "exit_ts", "entry_px", "exit_px", "qty", "gross_ret", "net_ret", "fees", "note")
    trips = [dict(zip(cols, r)) for r in c.execute(
        f"select {','.join(cols)} from round_trips where strategy=? order by id", (name,))]
    eq = c.execute("select ts, equity from equity where strategy=? order by ts", (name,)).fetchall()
    fees = c.execute("select coalesce(sum(fee), 0) from fills where strategy=?", (name,)).fetchone()[0]
    c.close()
    daily: dict[str, float] = {}
    for ts, v in eq:
        daily[_day(ts)] = v  # el último valor de cada día
    closed = [t for t in trips if t["status"] == "closed"]
    start = acc[2] if acc else None
    final = eq[-1][1] if eq else start
    rets = [t["net_ret"] for t in closed if t["net_ret"] is not None]
    created = registry.created(name)
    return {
        "nombre": name,
        "titulo": summary.LABELS.get(name, name),
        "creada": created[0] if created else (_day(acc[3]) if acc and acc[3] else None),
        "que_era": created[1] if created else "",
        "archivada": _day(now),
        "motivo": motivo,
        "resumen": {
            "capital_inicial": start,
            "capital_final": final,
            "rentabilidad": (final / start - 1) if start and final else None,
            "caida_maxima": max_drawdown([v for _, v in eq]) if eq else None,
            "operaciones": len(closed),
            "ganadoras": sum(1 for r in rets if r > 0) / len(rets) if rets else None,
            "media_por_operacion": sum(rets) / len(rets) if rets else None,
            "comisiones": fees,
            "primera": _day(closed[0]["entry_ts"]) if closed else None,
            "ultima": _day(closed[-1]["exit_ts"]) if closed and closed[-1]["exit_ts"] else None,
            "abiertas_al_archivar": json.loads(acc[1]) if acc and acc[1] else {},
        },
        "curva_diaria": [[d, round(v, 4)] for d, v in daily.items()],
        "operaciones": closed,
    }


def write(foto: dict, out: Path = DIR) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{foto['nombre']}.json"
    p.write_text(json.dumps(foto, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    return p


def load(path: Path = DIR) -> list[dict]:
    """Para el panel: el resumen de cada estrategia archivada (sin las operaciones ni la curva entera)."""
    out = []
    for p in sorted(path.glob("*.json")):
        try:
            f = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out.append({k: f.get(k) for k in ("nombre", "titulo", "creada", "que_era", "archivada", "motivo", "resumen")}
                   | {"curva": [v for _, v in f.get("curva_diaria", [])][-120:]})
    return sorted(out, key=lambda f: (f.get("archivada") or "", f.get("creada") or ""), reverse=True)
