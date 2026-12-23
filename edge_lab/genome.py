"""Genoma: variantes de una familia de estrategias definidas como DATOS, para que el laboratorio evolucione solo
(docs/autonomia.md §4).

Una variante es la versión base de su familia con algunos parámetros cambiados, siempre dentro de rangos fijos.
El investigador las añade en `research/genoma.json` de la rama `genoma` del repositorio; el VPS la lee cada
30 min, valida cada variante y arranca las nuevas EN PAPEL, sin desplegar. El torneo (`edge_lab/tournament.py`)
decide con reglas fijas cuáles se retiran y cuáles ganan.

Garantías (las impone el VPS, no el archivo):
- Solo familias y parámetros de `FAMILIES`, dentro de su rango. Nada de código.
- Una variante se congela la primera vez que se ve: cambiarle un parámetro después no tiene efecto (sería una idea
  nueva, con otro id).
- Como mucho MAX_ALIVE vivas por familia (sucesos: 16, MAX_ALIVE_BY_FAMILY) y MAX_NEW_PER_DAY nuevas al día; el resto espera.
- Todas en papel. El dinero real sigue dependiendo del director y de las reglas de éxito.
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
from dataclasses import replace
from pathlib import Path

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "research" / "genoma.json"
BRANCH = "genoma"
MAX_ALIVE = 12
# 23-12-2026 (decisión del usuario): sucesos sube a 16. Sus variantes comparten una sola lectura de las fuentes por minuto
# (events.EventHub) y apenas gastan; con 12 se quedaron en espera s014 (control del filtro de flujo) y s015 (Coinbase).
MAX_ALIVE_BY_FAMILY = {"sucesos": 16}


def max_alive(familia: str) -> int:
    return MAX_ALIVE_BY_FAMILY.get(familia, MAX_ALIVE)

MAX_NEW_PER_DAY = 3
ID_RE = re.compile(r"^g\d{3}$")
EVENT_ID_RE = re.compile(r"^s\d{3}$")  # variantes de la familia «sucesos»

# familia -> base y parámetros que se pueden cambiar: (tipo, mínimo, máximo); None en mínimo = admite «nulo»
FAMILIES: dict[str, dict] = {
    "microtransacciones": {
        "base": "market_maker_v4",
        "params": {
            "min_inner_bp": (float, 12.0, 40.0),          # spread por dentro mínimo para operar (el escáner pide 12)
            "stop_bp": (float, 0.0, 1000.0),             # stop en pb (1000 = catástrofe del 10 %)
            "stop_on_mid": (bool, None, None),           # el stop mira el precio medio
            "max_hold_secs": (float, 600.0, 86400.0),    # plazo máximo de una operación
            "breakeven_after_secs": (float, 300.0, 14400.0),  # cuándo el cierre baja al empate (nulo = nunca)
            "cooldown_secs": (float, 0.0, 3600.0),       # pausa en la moneda tras una pérdida
            "lot_fraction": (float, 0.1, 0.9),           # parte del capital por entrada
            "size_by_active": (bool, None, None),        # todo el capital repartido entre las monedas activas
        },
    },
    # estrategias de sucesos como datos (edge_lab/events.py): sin base; el torneo las juzga con reglas absolutas
    "sucesos": {"base": None, "params": None},  # se rellena abajo con events.PARAMS
}
NULLABLE = {"breakeven_after_secs"}


def _event_params() -> dict:
    from .events import PARAMS
    out = {}
    for k, spec in PARAMS.items():
        if spec[0] is str:
            out[k] = (str, list(spec[1]), None)
        elif spec[0] is bool:
            out[k] = (bool, None, None)
        else:
            out[k] = (spec[0], spec[1], spec[2])
    return out


FAMILIES["sucesos"]["params"] = _event_params()


def name_of(vid: str) -> str:
    return f"suceso_{vid}" if EVENT_ID_RE.match(vid or "") else f"market_maker_{vid}"


def validate(v: dict) -> list[str]:
    errs = []
    vid = v.get("id")
    events = v.get("familia") == "sucesos"
    if not isinstance(vid, str) or not (EVENT_ID_RE if events else ID_RE).match(vid):
        errs.append(f"id {vid!r} no válido ({'s000-s999' if events else 'g000-g999'})")
    fam = FAMILIES.get(v.get("familia"))
    if fam is None:
        return errs + [f"{vid}: familia desconocida {v.get('familia')!r}"]
    for f in ("fecha", "idea", "regla"):
        if not isinstance(v.get(f), str) or not v.get(f).strip():
            errs.append(f"{vid}: falta {f}")
    params = v.get("params")
    if not isinstance(params, dict) or not params:
        return errs + [f"{vid}: sin parámetros"]
    if events:
        from .events import validate_params
        return errs + [f"{vid}: {e}" for e in validate_params(params)]
    for k, x in params.items():
        spec = fam["params"].get(k)
        if spec is None:
            errs.append(f"{vid}: parámetro no permitido {k!r}")
            continue
        typ, lo, hi = spec
        if x is None and k in NULLABLE:
            continue
        if typ is bool:
            if not isinstance(x, bool):
                errs.append(f"{vid}: {k} tiene que ser true/false")
        elif isinstance(x, bool) or not isinstance(x, (int, float)) or not lo <= x <= hi:
            errs.append(f"{vid}: {k}={x!r} fuera de rango [{lo}, {hi}]")
    return errs


def read_branch_file(branch: str, path: str, repo: Path = ROOT, timeout: float = 60) -> str | None:
    """Un archivo de una rama de origin (None si la rama no existe o no hay red). Usa una referencia propia para no
    pisar FETCH_HEAD de otras lecturas."""
    ref = f"refs/edge-lab/{branch}"
    try:
        subprocess.run(["git", "-C", str(repo), "fetch", "-q", "origin", f"+{branch}:{ref}"], check=True,
                       timeout=timeout, capture_output=True)
        out = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{path}"], check=True, timeout=timeout,
                             capture_output=True)
        return out.stdout.decode("utf-8")
    except (subprocess.SubprocessError, OSError) as e:  # rama inexistente, sin red…
        log.info("no se pudo leer %s de la rama %s (%s)", path, branch, type(e).__name__)
        return None


def read_remote(repo: Path = ROOT, timeout: float = 60) -> str | None:
    """research/genoma.json de la rama `genoma`."""
    return read_branch_file(BRANCH, "research/genoma.json", repo, timeout)


def parse(text: str | None) -> list[dict]:
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError:
        log.warning("genoma: el archivo no es JSON válido")
        return []
    vs = data.get("variantes") if isinstance(data, dict) else None
    return vs if isinstance(vs, list) else []


def admit(known: dict, candidates: list[dict], day: str) -> tuple[dict, list[str]]:
    """Añade a `known` (id -> variante congelada) las candidatas válidas y nuevas, respetando los límites.
    Devuelve (known, mensajes)."""
    msgs = []
    new_today = sum(1 for v in known.values() if v.get("admitted_day") == day)
    for v in candidates:
        if not isinstance(v, dict):
            continue
        vid = v.get("id")
        if vid in known:
            continue  # congelada: los cambios posteriores no cuentan
        errs = validate(v)
        if errs:
            msgs.append("rechazada: " + "; ".join(errs))
            continue
        alive = sum(1 for k in known.values() if k["familia"] == v["familia"] and k.get("status", "viva") == "viva")
        if alive >= max_alive(v["familia"]):
            msgs.append(f"{vid}: en espera (ya hay {max_alive(v['familia'])} vivas en {v['familia']})")
            continue
        if new_today >= MAX_NEW_PER_DAY:
            msgs.append(f"{vid}: en espera (máximo {MAX_NEW_PER_DAY} nuevas al día)")
            continue
        known[vid] = {"id": vid, "familia": v["familia"], "base": FAMILIES[v["familia"]]["base"],
                      "fecha": v["fecha"], "idea": v["idea"].strip()[:300], "regla": v["regla"].strip()[:500],
                      "params": dict(v["params"]), "admitted_day": day, "status": "viva"}
        new_today += 1
        msgs.append(f"{vid}: admitida ({v['idea'].strip()[:80]})")
    return known, msgs


def build_strategy(v: dict, ledger, state, scanner, capital: float, maker_fee: float, taker_fee: float, notify=None):
    """Crea la estrategia en papel de una variante: la clase base de su familia con sus parámetros."""
    if v["familia"] == "sucesos":
        from .events import EventVariant
        params = ", ".join(f"{k}={x}" for k, x in v["params"].items())
        return EventVariant(name_of(v["id"]), f"🧬 Suceso {v['id']}",
                            f"Variante del genoma ({v['fecha']}): {v['idea'][:120]} · {params}", dict(v["params"]),
                            ledger, capital, taker_fee, notify=notify, maker_fee=maker_fee)
    from .strategies.market_maker_v2 import MarketMakerV4

    base_cfg = MarketMakerV4.DEFAULT_CFG
    cfg = replace(base_cfg, **{k: (None if x is None else bool(x) if isinstance(x, bool) else float(x))
                               for k, x in v["params"].items()})
    params = ", ".join(f"{k}={x}" for k, x in v["params"].items())
    cls = type(f"Genome_{v['id']}", (MarketMakerV4,), {
        "name": name_of(v["id"]), "TITLE": f"🧬 Microtransacciones {v['id']}",
        "SUBTITLE": f"Variante del genoma ({v['fecha']}): {v['idea'][:120]} · v4 con {params}", "DEFAULT_CFG": cfg})
    return cls(ledger, state, scanner, capital, maker_fee, taker_fee, notify=notify)


def as_ideas(known: dict) -> list[dict]:
    """Las variantes como propuestas del investigador, para el marcador."""
    return [{"id": v["id"], "fecha": v["fecha"], "idea": v["idea"], "estado": "descartada" if v.get("status") ==
             "retirada" else "papel", "origen": "investigador", "version": name_of(v["id"]), "base": v["base"],
             "regla": v["regla"], "resultado": v.get("why", ""), "donde": "research/genoma.json (rama genoma)",
             "familia": v["familia"]} for v in known.values()]
