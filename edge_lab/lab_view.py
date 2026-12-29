"""Lo que el panel necesita del «laboratorio que piensa»: auditoría, cerebro, calendario, ideas, fechas y
comparador. Es caro de calcular (lee varias bases), así que el panel lo pide cada `EVERY` segundos y no cada 15 s."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger(__name__)
EVERY = 300
ROOT = Path(__file__).resolve().parents[1]


def calendar(now: float, tz: str) -> list[dict]:
    from .reviews import REVIEWS, today

    d = today(now, tz)
    return [{"date": w.isoformat(), "what": what, "how": how, "days": (w - d).days} for w, what, how in REVIEWS]


def reviews_by_strategy(cal: list[dict], names) -> dict:
    """Primera revisión de cada estrategia, sacada del comando «analizar …» del calendario."""
    import re

    out: dict = {}
    for r in sorted(cal, key=lambda x: x["date"]):
        m = re.search(r"analizar ([\w /]+)", r["how"])
        if not m:
            continue
        for tok in [t for t in re.split(r"[ /]+", m.group(1)) if t]:
            hits = ([n for n in names if re.fullmatch(r"market_maker_v\d+", n) or n == "market_maker_adapt"]
                    if tok == "market_maker_vN" else [tok] if tok in names else [])
            for n in hits:
                out.setdefault(n, {"date": r["date"], "days": r["days"], "what": r["what"]})
    return out


def stale(now: float, tz: str) -> list[dict]:
    from .reviews import today
    from .staleness import check

    return check(today(now, tz))


def registry() -> dict:
    from .registry import CHANGES, CREATED, DATA

    return {"created": {k: {"ts": v[0], "what": v[1]} for k, v in CREATED.items()},
            "changes": [{"ts": t, "strategies": list(s), "what": w} for t, s, w in CHANGES],
            "data": [{"ts": t, "what": w} for t, w in DATA]}


_FULL = re.compile(r"(\d{1,2})-(\d{1,2})-(20\d\d)")
_SHORT = re.compile(r"(?<![\d-])(\d{1,2})-(\d{1,2})(?![\d-])")
_WAIT = ("esperando", "medidor", "en papel", "revisión", "revision", "finales de", "mediados de", "grabando", "se retoma")


def idea_group(i: dict, today: date) -> tuple[str, str | None]:
    """Grupo de una idea para la web (28-12, docs/ciclo_de_vida.md): «por hacer», «esperando» (con su fecha si la dice
    su siguiente paso), «en papel» (la juzga la revisión de su estrategia) o «cerradas». Una espera con la fecha ya
    pasada vuelve a «por hacer»: alguien tiene que mirarla."""
    estado = i.get("estado", "")
    if estado in ("probada", "descartada"):
        return "cerradas", None
    nxt = str(i.get("siguiente") or "")
    found: list[tuple[date, bool, bool]] = []  # (fecha, ¿es una revisión?, ¿es la fecha en que se mira? «~27-01», «revisión el …»)
    for rx, full in ((_FULL, True), (_SHORT, False)):
        for m in rx.finditer(nxt):
            before = nxt[max(0, m.start() - 9):m.start()].lower()
            if "desde" in before:
                continue  # «desde el 14-12»: es cuándo empezó, no cuándo se mira
            try:
                y = int(m[3]) if full else today.year
                d = date(y, int(m[2]), int(m[1]))
                if not full and d < today - timedelta(days=60):
                    d = date(y + 1, int(m[2]), int(m[1]))
            except ValueError:
                continue
            rev = "revisi" in nxt[max(0, m.start() - 40):m.start()].lower()
            found.append((d, rev, rev or nxt[max(0, m.start() - 1):m.start()] == "~"))
        if found:
            break
    future = [d for d, _, key in found if d >= today and key] or [d for d, _, _ in found if d >= today]
    late = [d for d, rev, _ in found if d < today and rev]
    when = min(future) if future else (max(late) if late else None)
    iso = when.isoformat() if when else None
    if estado == "papel":
        return "en papel", iso
    low = nxt.lower()
    if not nxt or low.startswith("por hacer"):
        return "por hacer", iso
    if when and when < today:  # su revisión ya pasó: hay que mirarla
        return "por hacer", iso
    return ("esperando", iso) if any(w in low for w in _WAIT) else ("por hacer", iso)


def ideas(today: date | None = None) -> list[dict]:
    from .ideas import load

    today = today or datetime.now(timezone.utc).date()
    out = []
    for i in load():
        row = {k: i.get(k, "") for k in ("id", "fecha", "familia", "idea", "regla", "estado", "resultado", "donde",
                                          "origen", "siguiente")}
        row["grupo"], row["espera"] = idea_group(i, today)
        out.append(row)
    return out


REVIEWS = Path(__file__).resolve().parent.parent / "research" / "auditoria_revisada.json"


def attach_reviews(findings: list[dict], date: str | None, path: Path = REVIEWS) -> int:
    """Pone a cada hallazgo la revisión de Claude que le corresponde (misma fecha de auditoría y texto que coincide).
    Devuelve cuántos quedan revisados."""
    try:
        revs = [r for r in json.loads(path.read_text(encoding="utf-8")).get("revisiones", []) if r.get("auditoria") == date]
    except (OSError, ValueError):
        return 0
    n = 0
    for f in findings:
        text = (f.get("text") or "").lower()
        r = next((r for r in revs if r.get("contiene", "").lower() in text), None)
        if r:
            f["review"] = {"estado": r.get("estado", ""), "nota": r.get("nota", "")}
            n += 1
    return n


def audit(data_dir: Path) -> dict | None:
    p = data_dir / "audit" / "latest.json"
    if not p.exists():
        return None
    rep = json.loads(p.read_text(encoding="utf-8"))
    t = rep.get("tables", {})
    findings = [dict(f) for f in rep.get("findings", [])]
    reviewed = attach_reviews(findings, rep.get("date"))
    return {"date": rep.get("date"), "ts": rep.get("ts"), "findings": findings, "reviewed": reviewed,
            "adverse": t.get("adverse_selection"), "health": t.get("health"),
            "multitest": {k: {x: v.get(x) for x in ("days", "t", "n_trials", "dsr", "psr", "family")}
                          for k, v in (t.get("multitest") or {}).items()},
            "strategies": {k: {x: v.get(x) for x in ("n", "mean", "wins", "account", "n_24h", "sum_24h", "open_n", "open_usd", "open_ret")}
                           for k, v in (t.get("strategies") or {}).items()}}


def brain(data_dir: Path, engine=None) -> dict:
    from .brain.memory import Memory
    from .brain.shadow import evaluate, kinds

    from .brain.inventory import rows as inventory

    out: dict = {"live": engine.summary()["counts"] if engine else None, "models": [], "memory": [], "shadow": {},
                 "inventory": inventory(datetime.now(timezone.utc).date())}
    if engine is not None:
        out["shadow_models"] = engine.summary().get("shadow_models", [])
    for f in sorted((data_dir / "brain" / "models").glob("*_*.json")):
        try:
            m = json.loads(f.read_text())
            out["models"].append({"file": f.name, "kind": m.get("kind"), "valid": bool(m.get("valid")),
                                  "verdict": m.get("verdict"), "trained": m.get("trained"), "rows": m.get("rows"),
                                  "sources": m.get("sources"), "threshold": m.get("threshold")})
        except (OSError, ValueError):
            continue
    db = data_dir / "brain" / "memory.sqlite"
    if db.exists():
        mem = Memory(db)
        try:
            out["memory"] = mem.counts()
            rows = shadow_rows(mem, db, time.time())
            for k in kinds(rows):
                e = evaluate(rows, k)
                if e:
                    out["shadow"][k] = e
            out["live_24h"] = {r[0]: r[1] for r in mem.conn.execute(
                "SELECT src, COUNT(*) FROM opportunities WHERE ts>=? AND src LIKE 'vivo%' GROUP BY src",
                (time.time() - 86400,))}
        finally:
            mem.close()
    return out


_SHADOW: dict = {}  # ruta -> (corte, filas anteriores al corte)


def shadow_rows(mem, db, now: float) -> list[dict]:
    """Filas de la sombra sin releer todo cada vez (23-12: leerlo todo atascaba el bucle 4 s). Lo anterior a un corte
    se guarda; lo posterior se relee siempre, porque el resultado de una oportunidad llega horas después. El corte se
    renueva cada semana (a más de un día del presente)."""
    from .brain.shadow import load_rows
    c = _SHADOW.get(str(db))
    if c is None or now - c[0] > 8 * 86400:
        cut = now - 86400
        c = (cut, [r for r in load_rows(mem) if r["ts"] < cut])
        _SHADOW[str(db)] = c
    return c[1] + load_rows(mem, since=c[0])


def diaries(limit: int = 10) -> list[dict]:
    out = []
    for f in sorted((ROOT / "docs" / "investigador" / "diario").glob("20*.md"),
                    key=lambda f: (f.stem[:10], f.stem.endswith("tarde")), reverse=True)[:limit]:
        text = f.read_text(encoding="utf-8")
        out.append({"date": f.stem, "text": text[:4000]})
    return out


def genome_known(data_dir: Path) -> dict:
    from .ledger import Ledger

    db = data_dir / "ledger.sqlite"
    return (Ledger(db).kv_get("genome.variants", {}) or {}) if db.exists() else {}


def scoreboard(data_dir: Path, now: float) -> dict:
    from .genome import as_ideas
    from .ideas import load
    from .scoreboard import build

    return build(load() + as_ideas(genome_known(data_dir)), data_dir / "ledger.sqlite", now)


def genome(data_dir: Path) -> dict:
    from .genome import FAMILIES, MAX_ALIVE, MAX_NEW_PER_DAY
    from .tournament import MIN_RULE

    fams = {k: {"base": f["base"], "params": {p: [t.__name__, lo, hi] for p, (t, lo, hi) in f["params"].items()}}
            for k, f in FAMILIES.items()}
    return {"variants": sorted(genome_known(data_dir).values(), key=lambda v: v["id"]), "families": fams,
            "max_alive": MAX_ALIVE, "max_new_per_day": MAX_NEW_PER_DAY, "rule": MIN_RULE()}


COMPARE_TTL = 600.0  # 29-12: el comparador lee curvas y operaciones enteras (lo que más atascaba el bucle); cada 10 min basta
_COMPARE: dict = {}


def compare_lines(data_dir: Path, now: float) -> list[str] | None:
    from .compare import PARTIAL_CUTOFF, report

    hit = _COMPARE.get(str(data_dir))
    if hit and 0 <= now - hit[0] < COMPARE_TTL:
        return hit[1]
    db = data_dir / "ledger.sqlite"
    out = report(db, now, PARTIAL_CUTOFF) if db.exists() else None
    _COMPARE[str(data_dir)] = (now, out)
    return out


def build(data_dir: Path, now: float, tz: str = "Atlantic/Canary", engine=None, names=()) -> dict:
    gen = build_iter(data_dir, now, tz, engine, names)
    try:
        while True:
            next(gen)
    except StopIteration as e:
        return e.value


def archive_load() -> list[dict]:
    from .archive import load
    return load()


def build_iter(data_dir: Path, now: float, tz: str = "Atlantic/Canary", engine=None, names=()):
    """Por partes (un `yield` tras cada una), para que el bucle respire entre ellas (26-12-2026)."""
    out: dict = {"ts": now, "investigator": {"schedule": "cada día a las 05:43 y a las 17:43 UTC (la de la mañana, después de la auditoría de las "
                                                          "04:20)", "repo": "https://github.com/r3b0rNjHs/edge-lab/pulls"}}
    parts = {"calendar": lambda: calendar(now, tz), "registry": registry, "ideas": ideas, "stale": lambda: stale(now, tz),
             "audit": lambda: audit(data_dir), "brain": lambda: brain(data_dir, engine),
             "diaries": diaries, "compare": lambda: compare_lines(data_dir, now),
             "scoreboard": lambda: scoreboard(data_dir, now), "genome": lambda: genome(data_dir), "archive": archive_load}
    for k, fn in parts.items():
        try:
            out[k] = fn()
        except Exception:  # noqa: BLE001 — una pieza rota no deja al panel sin las demás
            log.exception("panel: no se pudo preparar %s", k)
            out[k] = None
        yield
    if out.get("calendar"):
        out["reviews"] = reviews_by_strategy(out["calendar"], list(names))
    return out
