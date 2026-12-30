"""Reconstruye un directorio de datos del laboratorio a partir del repositorio de copias (edge-lab-backup), para
que el investigador (docs/investigador.md) trabaje con los mismos comandos que en el VPS.

Uso: python research/investigador/datos.py ../edge-lab-backup data
     EDGE_DATA_DIR=data EDGE_PUBLIC_DIR=data/public python -m edge_lab report | analizar … | comparar | cerebro sombra | ideas
No incluye la grabadora de mercado (no va en la copia): lo que la necesite se propone como script para el VPS.
"""

from __future__ import annotations

import csv
import gzip
import io
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from edge_lab.backup import restore  # noqa: E402
from edge_lab.brain.memory import OUTCOME, Memory  # noqa: E402


def build(backup: Path, data: Path) -> list[str]:
    data.mkdir(parents=True, exist_ok=True)
    done = []
    for name in ("ledger", "news"):
        src = backup / name
        if src.exists():
            db = data / f"{name}.sqlite"
            db.unlink(missing_ok=True)
            restore(src, db)
            done.append(f"{db.name}: {len(list(src.glob('*.sql')))} tablas")
    brain = backup / "brain"
    if brain.exists():
        db = data / "brain" / "memory.sqlite"
        db.parent.mkdir(parents=True, exist_ok=True)
        db.unlink(missing_ok=True)
        mem = Memory(db)
        mem.conn.execute("PRAGMA synchronous=OFF")  # base desechable: sin esperar al disco en cada fila
        n = 0
        for f in sorted(brain.glob("*.csv.gz")):
            rows = list(csv.DictReader(io.StringIO(gzip.decompress(f.read_bytes()).decode())))
            with mem.conn:
                cols = list(rows[0]) if rows else []
                for r in rows:
                    mem.conn.execute(f"INSERT OR REPLACE INTO opportunities ({','.join(cols)}) VALUES "
                                     f"({','.join('?' * len(cols))})",
                                     [None if r[c] == "" else r[c] for c in cols])
            n += len(rows)
        mem.close()
        done.append(f"cerebro: {n} oportunidades en vivo")
    state = backup / "state" / "state.json"
    if state.exists():  # para `report` y `analizar`: EDGE_PUBLIC_DIR=<data>/public
        (data / "public").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(state, data / "public" / "state.json")
        done.append(f"estado del panel: {data / 'public' / 'state.json'} (export EDGE_PUBLIC_DIR={data / 'public'})")
    audit = backup / "audit"
    if audit.exists():
        shutil.copytree(audit, data / "audit", dirs_exist_ok=True)
        done.append(f"auditorías: {len(list(audit.glob('*.md')))}")
    return done


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    for line in build(Path(sys.argv[1]), Path(sys.argv[2])):
        print(line)
