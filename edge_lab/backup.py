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
    # una base nueva que se rehace entera: sin diario ni espera a disco en cada fila (30-12: de más de 2 min a unos segundos)
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA journal_mode=OFF")
    for f in sorted(sql_dir.glob("*.sql")):
        conn.executescript(f.read_text(encoding="utf-8"))
    conn.commit()
    conn.close()


def export_brain(db: Path, out: Path, now: float, redo_days: int = 3) -> int:
    """Memoria del cerebro de lo apuntado en VIVO, un CSV comprimido por día UTC (brain/AAAA-MM-DD.csv.gz).
    Los días ya copiados no se reescriben, salvo los últimos `redo_days` (cuyos resultados llegan después). Lo que
    se reconstruye desde la grabadora o el historial no se copia: se puede volver a calcular."""
    import csv
    import gzip
    import io
    from datetime import datetime, timezone

    out.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cols = [r[1] for r in c.execute("PRAGMA table_info(opportunities)")]
    days = [r[0] for r in c.execute("SELECT DISTINCT ts/86400 FROM opportunities WHERE src LIKE 'vivo%' ORDER BY 1")]
    today = int(now // 86400)
    n = 0
    for d in days:
        f = out / f"{datetime.fromtimestamp(d * 86400, timezone.utc):%Y-%m-%d}.csv.gz"
        if f.exists() and today - d > redo_days:
            continue
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(cols)
        w.writerows(c.execute("SELECT * FROM opportunities WHERE src LIKE 'vivo%' AND ts/86400=? "
                              "ORDER BY src, inst, side, ts", (d,)))
        data = gzip.compress(buf.getvalue().encode(), mtime=0)  # mtime fijo: mismo contenido, mismo archivo
        if not f.exists() or f.read_bytes() != data:
            f.write_bytes(data)
            n += 1
    c.close()
    return n


def run(data_dir: Path, repo: Path, public_dir: Path | None = None) -> list[str]:
    import time

    done = []
    state = public_dir / "state.json" if public_dir else None
    if state and state.exists():  # foto del panel: la usan `report` y `analizar` (también el investigador)
        (repo / "state").mkdir(parents=True, exist_ok=True)
        (repo / "state" / "state.json").write_bytes(state.read_bytes())
        done.append("estado del panel: copiado")
    brain = data_dir / "brain" / "memory.sqlite"
    if brain.exists():
        done.append(f"cerebro: {export_brain(brain, repo / 'brain', time.time())} días actualizados")
    audit = data_dir / "audit"
    if audit.exists():  # auditorías del auditor nocturno (las lee el investigador)
        import shutil

        (repo / "audit").mkdir(parents=True, exist_ok=True)
        n = 0
        for f in audit.glob("20*.*"):
            dst = repo / "audit" / f.name
            if not dst.exists() or dst.read_bytes() != f.read_bytes():
                shutil.copyfile(f, dst)
                n += 1
        done.append(f"auditorías: {n} archivos nuevos o cambiados")
    for name in DATABASES:
        db = data_dir / name
        if db.exists():
            n = dump(db, repo / Path(name).stem)
            done.append(f"{name}: {n} tablas")
    return done
