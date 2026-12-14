"""Copia de seguridad del registro en texto (un .sql por tabla), para un repositorio git aparte.

En texto, git solo guarda lo que cambia de un día a otro: la copia diaria ocupa unos KB y el repositorio
puede crecer durante años. La grabadora de mercado NO se copia (~200 MB/día).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DATABASES = ("ledger.sqlite", "news.sqlite")


def dump(db: Path, out: Path) -> int:
    """Vuelca `db` a out/<tabla>.sql (esquema + filas en orden estable). Devuelve el número de tablas."""
    out.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    mem = sqlite3.connect(":memory:")
    src.backup(mem)  # foto coherente aunque el laboratorio esté escribiendo
    src.close()
    tables = [r[0] for r in mem.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    for old in out.glob("*.sql"):
        if old.stem not in tables:
            old.unlink()
    for t in tables:
        schema = mem.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0]
        cols = [r[1] for r in mem.execute(f'PRAGMA table_info("{t}")')]
        with open(out / f"{t}.sql", "w", encoding="utf-8") as f:
            f.write(schema + ";\n")
            for row in mem.execute(f'SELECT * FROM "{t}" ORDER BY rowid'):
                vals = ",".join("NULL" if v is None else repr(v) if isinstance(v, (int, float))
                                else "'" + str(v).replace("'", "''") + "'" for v in row)
                f.write(f'INSERT INTO "{t}" ({",".join(cols)}) VALUES ({vals});\n')
    mem.close()
    return len(tables)


def restore(sql_dir: Path, db: Path) -> None:
    """Reconstruye una base de datos a partir de los .sql de una copia."""
    conn = sqlite3.connect(db)
    for f in sorted(sql_dir.glob("*.sql")):
        conn.executescript(f.read_text(encoding="utf-8"))
    conn.commit()
    conn.close()


def run(data_dir: Path, repo: Path) -> list[str]:
    done = []
    for name in DATABASES:
        db = data_dir / name
        if db.exists():
            n = dump(db, repo / Path(name).stem)
            done.append(f"{name}: {n} tablas")
    return done
