"""El vigilante (docs/autonomia.md §6): un oyente con reglas en el VPS que despierta a la IA cuando pasa algo serio,
y un buzón por el que la IA actúa sin entrar en el servidor.

1. Oyente: cada minuto mira el registro. Sucesos: una operación que pierde más de BIG_LOSS, un aviso de error de una
   estrategia (p. ej. detenida por su freno), un cambio de estado del director, la parada del dinero real, una racha
   de errores. Lo urgente ya lo hicieron los frenos; esto es para pensar.
2. Despertador: llama a la tarea «Vigilante» de Claude Code (POST …/routines/{id}/fire con un token que solo puede
   disparar esa tarea) con el suceso y una foto del laboratorio. Topes: MAX_PER_DAY al día y una vez cada
   COOLDOWN_SECS por tipo de suceso; nunca reintenta (cada llamada crea una sesión). Sin token: solo lo apunta.
3. Buzón: la IA añade acciones a `acciones.json` en la rama `acciones`. El VPS lo lee cada 2 min y ejecuta solo
   acciones de ACTIONS (todas quitan riesgo o deshacen una pausa suya), recientes (≤ MAX_AGE_SECS) y una sola vez.
   Cada una se apunta y se avisa por Telegram; `/deshacer <id>` la revierte.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone

from . import korea

log = logging.getLogger(__name__)

BIG_LOSS = -0.06
MIN_LOSS_FRAC = 0.005  # a156 (29-12): una pérdida de menos del 0,5 % de la cuenta no despierta a la IA; queda en el registro
MAX_PER_DAY = 6
COOLDOWN_SECS = 3 * 3600
ERROR_BURST = 5          # errores en una hora que cuentan como suceso por sí mismos
MAX_AGE_SECS = 6 * 3600  # una acción más vieja que esto ya no se ejecuta
MAX_COIN_PAUSE_H = 24
PAYLOAD_MAX = 60_000
BRANCH = "acciones"
FILE = "acciones.json"
ACTIONS = {
    "pausar": "deja de abrir operaciones nuevas (gestiona y cierra lo que tenga). Solo microtransacciones y variantes",
    "reanudar": "quita una pausa puesta por el vigilante (nunca la de un freno)",
    "pausar_moneda": "no abre en esa moneda durante `horas` (≤ 24)",
    "cerrar": "cierra a mercado la posición en papel de esa moneda",
    "parar_real": "parada de emergencia del dinero real (solo el usuario la quita con /reanudar)",
    "avisar": "solo manda el mensaje al usuario",
    "apuntar": "propone una tarea para la lista única del ROADMAP (no cambia nada; el investigador la pasa allí)",
}
TASKS = "watcher.tasks"  # tareas propuestas por el vigilante: [[ts, id, motivo]] (las recoge el investigador)
COIN_PAUSES = "watcher.coin_pauses"  # {estrategia: {moneda: hasta}}: las pausas por moneda sobreviven a los reinicios
RESTART_LIMIT = 3       # más de 3 reinicios en una hora con la misma versión (los despliegues no cuentan)
NOISE = ("radar de Hyperliquid",)  # errores de fuentes externas que no merecen despertar a nadie


# --- oyente ----------------------------------------------------------------------------------------------------
def record_boot(ledger, now: float, version: str) -> str | None:
    """Apunta un arranque. Si con esta misma versión ya van más de RESTART_LIMIT reinicios en la última hora
    (un bucle: memoria, un error al arrancar…), devuelve el aviso (como mucho uno por hora). Un despliegue trae
    versión nueva y empieza la cuenta de cero."""
    st = ledger.kv_get("watcher.boots", {}) or {}
    boots = [b for b in st.get("boots", []) if b[0] > now - 86400] + [[now, version]]
    same = [b for b in boots if b[0] > now - 3600 and b[1] == version]
    restarts = len(same) - 1
    msg = None
    if restarts > RESTART_LIMIT and now - st.get("last_alert", 0) >= 3600:
        msg = (f"reinicios: el laboratorio se ha reiniciado {restarts} veces en la última hora sin desplegar nada "
               f"(versión {version[:7]}). Posible bucle: memoria o un error al arrancar. Mira «pm2 logs edge-lab»")
        ledger.event("error", "app", msg, now)
        st["last_alert"] = now
    st["boots"] = boots
    ledger.kv_set("watcher.boots", st)
    return msg


def detect(ledger, since: float, now: float) -> list[dict]:
    """Sucesos desde `since`. Cada uno: kind (para el tope por tipo), strategy, text."""
    out = []
    rows = ledger.conn.execute("SELECT t.strategy, t.inst, t.net_ret, t.exit_ts, t.qty, t.entry_px, a.start_capital "
                               "FROM round_trips t LEFT JOIN accounts a ON a.strategy = t.strategy WHERE t.exit_ts > ? AND "
                               "t.exit_ts <= ? AND t.net_ret < ?", (since, now, BIG_LOSS)).fetchall()
    for r in rows:
        usd = r["net_ret"] * (r["qty"] or 0) * (r["entry_px"] or 0)
        cap = r["start_capital"] or 0
        text = f"{r['strategy']} perdió {r['net_ret']:.1%} en {r['inst']} ({usd:+.2f} $" + (f", {usd / cap:+.1%} de la cuenta)" if cap else ")")
        if cap and usd > -MIN_LOSS_FRAC * cap:  # mucho en % pero poco dinero: se apunta y no despierta
            ledger.event("info", "watcher", f"pérdida pequeña, no despierta: {text}", now)
            continue
        out.append({"kind": f"perdida:{r['strategy']}", "strategy": r["strategy"], "inst": r["inst"], "text": text})
    ev = ledger.conn.execute("SELECT ts, level, strategy, message FROM events WHERE ts > ? AND ts <= ? ORDER BY ts",
                             (since, now)).fetchall()
    errors = [e for e in ev if e["level"] == "error" and not any(n in e["message"] for n in NOISE)]
    for e in errors:
        if "detenid" in e["message"] or "PARADA" in e["message"]:
            out.append({"kind": f"freno:{e['strategy']}", "strategy": e["strategy"],
                        "text": f"{e['strategy']}: {e['message']}"})
    for e in errors:
        if e["strategy"] == "app" and e["message"].startswith("reinicios"):
            out.append({"kind": "reinicios", "strategy": None, "text": e["message"][:200]})
    for e in ev:
        if e["strategy"] == "director" and "→" in e["message"]:
            out.append({"kind": "director", "strategy": "director", "text": f"director: {e['message']}"})
    hour = ledger.conn.execute("SELECT COUNT(*) FROM events WHERE level='error' AND ts > ?", (now - 3600,)).fetchone()[0]
    if hour >= ERROR_BURST:
        out.append({"kind": "errores", "strategy": None, "text": f"{hour} errores en la última hora"})
    return out


def throttle(ledger, events: list[dict], now: float) -> list[dict]:
    """Los sucesos que pueden despertar ahora (tope diario y uno por tipo cada COOLDOWN_SECS)."""
    st = ledger.kv_get("watcher.state", {}) or {}
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    fired_today = st.get("fired", {}).get(day, 0)
    last = st.get("last_by_kind", {})
    ok = [e for e in events if now - last.get(e["kind"], 0) >= COOLDOWN_SECS]
    seen, uniq = set(), []
    for e in ok:
        if e["kind"] not in seen:
            seen.add(e["kind"])
            uniq.append(e)
    return uniq if fired_today < MAX_PER_DAY else []


def mark_fired(ledger, events: list[dict], now: float) -> None:
    st = ledger.kv_get("watcher.state", {}) or {}
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    st.setdefault("fired", {})
    st["fired"] = {d: n for d, n in st["fired"].items() if d >= time.strftime("%Y-%m-%d", time.gmtime(now - 7 * 86400))}
    st["fired"][day] = st["fired"].get(day, 0) + 1
    st.setdefault("last_by_kind", {}).update({e["kind"]: now for e in events})
    ledger.kv_set("watcher.state", st)


def macro_lines(state: dict, now: float, hours: float = 24) -> list[str]:
    """Datos de alto impacto de EE. UU. en las próximas horas (calendario de Forex Factory que ya graba news.py).
    §65: antes del IPC, el empleo, el PCE o el IPP no hay una dirección fiable, pero son horas de más movimiento."""
    up = ((state.get("news") or {}).get("upcoming")) or []
    rows = [e for e in up if e.get("country") == "USD" and now - 3600 <= (e.get("event_ts") or 0) <= now + hours * 3600]
    head = f"DATOS DE EE. UU. DE ALTO IMPACTO (próximas {hours:g} h, calendario de Forex Factory):"
    if not rows:
        return [head, "- ninguno"]
    out = [head]
    for e in rows:
        extra = " · ".join(x for x in (f"previsto {e['forecast']}" if e.get("forecast") else "",
                                       f"anterior {e['previous']}" if e.get("previous") else "") if x)
        out.append(f"- {datetime.fromtimestamp(e['event_ts'], timezone.utc):%d/%m %H:%M} UTC {e.get('title')}"
                   + (f" ({extra})" if extra else ""))
    return out


# --- foto del laboratorio para la IA -----------------------------------------------------------------------------
def payload(ledger, state: dict, events: list[dict], now: float, audit_lines: list[str] | None = None) -> str:
    strategies = state.get("strategies") or {}
    involved = {e["strategy"] for e in events if e.get("strategy") in strategies}
    lines = [f"SUCESOS ({datetime.fromtimestamp(now, timezone.utc):%Y-%m-%d %H:%M} UTC):"]
    lines += [f"- {e['text']}" for e in events]
    lines += ["", "ESTRATEGIAS (cuenta en papel, % total, peor caída, detenida/pausada):"]
    for name, s in sorted(strategies.items()):
        lines.append(f"- {name}: {s.get('equity', 0):.2f} $ · {(s.get('return') or 0):+.2%} · caída "
                     f"{(s.get('max_drawdown') or 0):+.2%}" + (" · DETENIDA" if s.get("halted") else "") +
                     (" · PAUSADA por el vigilante" if s.get("paused") else ""))
    for name in sorted(involved):
        lines += ["", f"DETALLE {name}:"]
        for t in ledger.round_trips(name)[:15]:
            lines.append(f"  {t['inst']} {t.get('note') or ''} neto {(t['net_ret'] or 0):+.3%} "
                         f"salida {datetime.fromtimestamp(t['exit_ts'] or 0, timezone.utc):%d/%m %H:%M}")
        pos = (strategies[name].get("positions") or strategies[name].get("inventory") or {})
        lines.append(f"  abierto: {json.dumps(pos, default=str)[:800]}")
    lines += ["", *coin_table(ledger, now, events=events)]
    lines += open_table(strategies)
    lines += ["", *korea.lines(ledger, now)]
    lines += ["", *macro_lines(state, now), *korea.steth_lines(ledger, now), *korea.weekend_lines(ledger, now),
              *korea.prima_lines(ledger, now)]
    from .loopwatch import summary as loop_summary  # 23-12: atascos del propio laboratorio (datos que llegan tarde)
    lines += ["", *loop_summary(ledger.kv_get("loop.blocks"), now)]
    lines += ["", "ÚLTIMOS EVENTOS:"]
    for e in ledger.events(40):
        lines.append(f"  {datetime.fromtimestamp(e['ts'], timezone.utc):%d/%m %H:%M} {e['level']} {e['strategy']}: "
                     f"{e['message'][:200]}")
    if audit_lines:
        lines += ["", "AUDITORÍA DE ESTA NOCHE:", *audit_lines]
    lines += ["", "ACCIONES PERMITIDAS: " + "; ".join(f"{k} ({v})" for k, v in ACTIONS.items())]
    text = "\n".join(lines)
    return text[:PAYLOAD_MAX]


def open_table(strategies: dict, max_rows: int = 15) -> list[str]:
    """Lo ABIERTO ahora en las micro, de lo más en contra a lo menos (a166, 30-12: la tabla de monedas solo cuenta lo cerrado y el
    vigilante no vio que BANANA llevaba horas en contra en la v16 de Hyperliquid)."""
    rows = []
    for name, s in strategies.items():
        if not name.startswith("market_maker"):
            continue
        for p in s.get("open_positions") or []:
            if isinstance(p, dict) and p.get("inst"):
                rows.append((p.get("pnl_pct") or 0.0, name.replace("market_maker", "mm"), p))
    if not rows:
        return []
    rows.sort(key=lambda r: r[0])
    out = ["", "ABIERTO AHORA EN LAS MICRO (sin cerrar; de lo más en contra a lo menos):"]
    for pct, name, p in rows[:max_rows]:
        side = "corto" if p.get("side") == "short" else "largo"
        out.append(f"- {p['inst']} {name} {side}: {pct:+.1%} ({(p.get('pnl') or 0):+.2f} $ sobre {(p.get('value') or 0):.2f} $), "
                   f"entrada {p.get('entry')} · ahora {p.get('price')}")
    return out


def coin_table(ledger, now: float, days: int = 7, max_coins: int = 10, events: list[dict] | None = None) -> list[str]:
    """Resultado de cada estrategia de microtransacciones en cada moneda operada en las últimas 24 h (para que el
    vigilante pause una moneda solo donde pierde, no a todas en bloque). Las 10 peores y, siempre, las monedas de los
    sucesos que lo despiertan (a096, 23-12: O no salía)."""
    rows = ledger.conn.execute(
        "SELECT inst, strategy, COUNT(*) n, SUM(net_ret*qty*entry_px) eur FROM round_trips "
        "WHERE strategy LIKE 'market_maker%' AND net_ret IS NOT NULL AND exit_ts > ? "
        "AND inst IN (SELECT inst FROM round_trips WHERE strategy LIKE 'market_maker%' AND exit_ts > ?) "
        "GROUP BY inst, strategy ORDER BY inst, strategy", (now - days * 86400, now - 86400)).fetchall()
    if not rows:
        return []
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["inst"], []).append((r["strategy"].replace("market_maker", "mm"), r["n"], r["eur"] or 0.0))
    worst = sorted(by, key=lambda i: sum(x[2] for x in by[i]))[:max_coins]
    texts = " ".join(e.get("text") or "" for e in events or [])
    worst += sorted(i for i in by if i not in worst and (i in texts or any(e.get("inst") == i for e in events or [])))
    out = [f"RESULTADO POR MONEDA Y ESTRATEGIA ({days} días, € netos y operaciones; monedas operadas en las últimas 24 h):"]
    for inst in worst:
        out.append(f"- {inst}: " + " · ".join(f"{s} {e:+.2f} ({n})" for s, n, e in by[inst]))
    return out


def fire(http_post, url: str, token: str, text: str) -> dict:
    """Despierta a la tarea «Vigilante». `http_post` es httpx.post o uno falso en los tests. Nunca reintenta."""
    r = http_post(url, headers={"Authorization": f"Bearer {token}", "anthropic-version": "2026-10-21",
                                "anthropic-beta": "experimental-cc-routine-2026-04-01",
                                "Content-Type": "application/json"},
                  json={"text": text}, timeout=30)
    r.raise_for_status()
    return r.json()


# --- buzón -------------------------------------------------------------------------------------------------------
def parse_actions(text: str | None) -> list[dict]:
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError:
        return []
    acts = data.get("acciones") if isinstance(data, dict) else None
    return [a for a in acts if isinstance(a, dict)] if isinstance(acts, list) else []


def _ts(a: dict) -> float | None:
    try:
        return datetime.fromisoformat(str(a.get("ts")).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def check(a: dict, strategies: dict, now: float) -> str | None:
    """Motivo por el que NO se ejecuta (None = se puede)."""
    kind = a.get("accion")
    if kind not in ACTIONS:
        return f"acción no permitida {kind!r}"
    ts = _ts(a)
    if ts is None or not (now - MAX_AGE_SECS <= ts <= now + 300):
        return "sin fecha válida o demasiado vieja"
    if not str(a.get("motivo") or "").strip():
        return "sin motivo"
    if kind in ("avisar", "parar_real", "apuntar"):
        return None
    s = strategies.get(a.get("objetivo"))
    if s is None or not hasattr(s, "paused"):
        return f"estrategia {a.get('objetivo')!r} desconocida o sin pausa (solo microtransacciones y variantes)"
    if kind in ("pausar_moneda", "cerrar") and not a.get("moneda"):
        return "falta la moneda"
    if kind == "pausar_moneda" and not 0 < float(a.get("horas") or 0) <= MAX_COIN_PAUSE_H:
        return f"horas fuera de rango (0-{MAX_COIN_PAUSE_H})"
    if kind == "reanudar" and not s.paused:
        return "no está pausada por el vigilante (las paradas de un freno no se quitan)"
    return None


def apply(a: dict, strategies: dict, ledger, market, executor, now: float) -> str:
    """Ejecuta una acción ya comprobada. Devuelve la frase para el aviso."""
    kind, name = a["accion"], a.get("objetivo")
    s = strategies.get(name)
    if kind == "pausar":
        s.paused = True
        ledger.kv_set(f"{name}.paused", True)
        return f"{name} en pausa (no abre nuevas)"
    if kind == "reanudar":
        s.paused = False
        ledger.kv_set(f"{name}.paused", False)
        return f"{name} reanudada"
    if kind == "pausar_moneda":
        inst = a["moneda"]
        until = max(s.cooldown.get(inst, 0), now + float(a["horas"]) * 3600)
        s.cooldown[inst] = until
        saved = ledger.kv_get(COIN_PAUSES, {}) or {}
        saved.setdefault(name, {})[inst] = until
        ledger.kv_set(COIN_PAUSES, saved)
        return f"{name}: {inst} en pausa {float(a['horas']):g} h"
    if kind == "cerrar":
        inst = a["moneda"]
        q = market.quote(inst)
        if not s.account.positions.get(inst) or q is None:
            return f"{name}: nada que cerrar en {inst}"
        s._taker_close(inst, q, now, "vigilante")
        return f"{name}: posición de {inst} cerrada a mercado"
    if kind == "parar_real":
        executor.halt(f"vigilante: {a['motivo'][:120]}")
        return "dinero real PARADO (quítalo tú con /reanudar)"
    if kind == "apuntar":
        ledger.kv_set(TASKS, ((ledger.kv_get(TASKS) or []) + [[now, a.get("id"), a["motivo"][:500]]])[-500:])
        return "📝 tarea propuesta (el investigador la pasa a la lista única del ROADMAP)"
    return "aviso"


def undo(a: dict, strategies: dict, ledger) -> str | None:
    """Revierte una acción (para /deshacer). None si no tiene vuelta atrás."""
    kind, name = a["accion"], a.get("objetivo")
    s = strategies.get(name)
    if kind == "pausar" and s is not None:
        s.paused = False
        ledger.kv_set(f"{name}.paused", False)
        return f"{name} reanudada"
    if kind == "reanudar" and s is not None:
        s.paused = True
        ledger.kv_set(f"{name}.paused", True)
        return f"{name} vuelve a estar en pausa"
    if kind == "pausar_moneda" and s is not None:
        s.cooldown.pop(a["moneda"], None)
        saved = ledger.kv_get(COIN_PAUSES, {}) or {}
        saved.get(name, {}).pop(a["moneda"], None)
        ledger.kv_set(COIN_PAUSES, saved)
        return f"{name}: {a['moneda']} sin pausa"
    return None


def restore_coin_pauses(strategies: dict, ledger, now: float) -> int:
    """Al arrancar: vuelve a poner las pausas por moneda que siguen vigentes (antes se perdían al reiniciar: el
    19-12-2026 la v11 volvió a entrar en AXIS tras un despliegue y perdió un −10,4 %). Devuelve cuántas."""
    saved = ledger.kv_get(COIN_PAUSES, {}) or {}
    # también desde el historial del buzón (las pausas puestas antes de que existiera COIN_PAUSES)
    for a in (ledger.kv_get("watcher.done", {}) or {}).values():
        if (a.get("accion") != "pausar_moneda" or a.get("undone") or str(a.get("result", "")).startswith("rechazada")
                or not a.get("objetivo") or not a.get("moneda")):
            continue
        ts = _ts(a)
        if ts is None:
            continue
        until = ts + float(a.get("horas") or 0) * 3600
        coins = saved.setdefault(a["objetivo"], {})
        coins[a["moneda"]] = max(coins.get(a["moneda"], 0), until)
    kept: dict = {}
    n = 0
    for name, coins in saved.items():
        s = strategies.get(name)
        for inst, until in coins.items():
            if until <= now:
                continue
            kept.setdefault(name, {})[inst] = until
            if s is not None and hasattr(s, "cooldown"):
                s.cooldown[inst] = max(s.cooldown.get(inst, 0), until)
                n += 1
    ledger.kv_set(COIN_PAUSES, kept)
    return n
