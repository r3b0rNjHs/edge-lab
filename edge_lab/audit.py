"""El auditor (docs/investigador.md §3.1): cada noche busca puntos débiles y fuertes con reglas FIJAS, sin IA.

Siempre mira lo mismo y de la misma forma, para que lo que diga no dependa de cómo se pregunte:

1. Resultado de cada estrategia (últimas 24 h y total).
2. Atribución: dónde se gana y dónde se pierde (motivo de cierre, moneda, hora, lado y duración).
3. Cambio de comportamiento: últimos 7 días frente a lo anterior.
4. Pérdidas grandes del día.
5. Selección adversa en las microtransacciones: cómo se mueve el precio justo después de cada ejecución.
6. Salud: errores, reinicios, estrategias que dejaron de apuntar su capital, cerebro.

Cada hallazgo lleva su número de casos y la etiqueta «evidencia» (≥ 30 casos y |t| ≥ 2) o «indicio». Escribe
data/audit/AAAA-MM-DD.json y .md (van a la copia de seguridad, y de ahí al investigador) y latest.json, que lee el
resumen diario. Los umbrales se fijaron el 16-12-2026 y no se cambian a la vista de lo que salga.
"""

from __future__ import annotations

import json
import math
import sqlite3
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

DAY = 86400
MIN_TRIPS = 10              # operaciones mínimas para atribuir
CONCENTRATED = 0.5          # un grupo con ≥ 50 % de lo perdido …
CONC_MAX_SHARE = 0.3        # … con ≤ 30 % de las operaciones es un punto débil
BIG_LOSS = -0.06            # operación peor que −6 % (el aviso fijado con la v4)
ADVERSE_SECS = 60           # selección adversa: precio 60 s después de ejecutar
ADVERSE_MIN = 20            # ejecuciones mínimas para medirla
ADVERSE_BAD_BP = 5.0        # en contra más de 5 pb de media
STALE_SECS = 12 * 3600      # una estrategia que no apunta su capital en 12 h (con mercado cerrado y posición
                            # abierta no hay precio y no se apunta: el fin de semana puede saltar sin ser un fallo)
EVIDENCE_N, EVIDENCE_T = 30, 2.0
COMMON_MIN = 3              # el mismo punto débil en ≥ 3 estrategias es un patrón común
# 22-12-2026 (auditoría de estrategias mudas): fallos que no dan error, solo hacen cosas raras en silencio
MISSED_MIN, MISSED_SHARE = 20, 0.5   # variante de sucesos que pierde ≥ 50 % de ≥ 20 sucesos atendidos
OBVIOUS_STRONG = ("motivo de cierre", "duración")



def archived() -> set[str]:
    """Estrategias archivadas (tienen foto final en research/archivo/): ya no están en el bot y no se les pide que apunten su capital
    (30-12: el auditor avisaba de que la adaptativa, archivada el 28-12, «no apunta su capital»)."""
    folder = Path(__file__).resolve().parents[1] / "research" / "archivo"
    return {p.stem for p in folder.glob("*.json")} if folder.is_dir() else set()

def _t(xs: list[float]) -> float:
    if len(xs) < 2:
        return 0.0
    sd = statistics.pstdev(xs)
    return statistics.mean(xs) / (sd / math.sqrt(len(xs))) if sd > 0 else 0.0


def _level(n: int, t: float) -> str:
    return "evidencia" if n >= EVIDENCE_N and abs(t) >= EVIDENCE_T else "indicio"


def _hold_bucket(secs: float) -> str:
    for lim, name in ((60, "< 1 min"), (600, "1-10 min"), (1800, "10-30 min"), (4 * 3600, "30 min-4 h")):
        if secs < lim:
            return name
    return "> 4 h"


def _reason(note: str | None) -> str:
    parts = (note or "").split()
    return " ".join(parts[1:]) if len(parts) > 1 and parts[0] in ("buy", "sell", "long", "short") else (note or "—")


def _side(note: str | None) -> str:
    p = (note or "").split()
    return p[0] if p and p[0] in ("buy", "sell", "long", "short") else "—"


DIMENSIONS = {
    "motivo de cierre": lambda r: _reason(r["note"]),
    "moneda": lambda r: r["inst"],
    # algunas operaciones antiguas de la rejilla no tienen hora de entrada: se agrupan aparte, sin romper la auditoría
    "hora UTC": lambda r: (f"{datetime.fromtimestamp(r['entry_ts'], timezone.utc).hour:02d} h"
                           if r["entry_ts"] is not None else "—"),
    "lado": lambda r: _side(r["note"]),
    "duración": lambda r: (_hold_bucket((r["exit_ts"] or r["entry_ts"]) - r["entry_ts"])
                           if r["entry_ts"] is not None else "—"),
}


def attribution(trips: list[dict]) -> list[dict]:
    """Para cada dimensión, el grupo que más pierde y el que más gana."""
    out = []
    loss_total = -sum(r["net_ret"] for r in trips if r["net_ret"] < 0)
    for dim, key in DIMENSIONS.items():
        groups: dict[str, list[float]] = defaultdict(list)
        for r in trips:
            groups[key(r)].append(r["net_ret"])
        if len(groups) < 2:
            continue
        stats = {g: (sum(v), len(v), -sum(x for x in v if x < 0)) for g, v in groups.items()}
        worst = min(stats, key=lambda g: stats[g][0])
        best = max(stats, key=lambda g: stats[g][0])
        s, n, lost = stats[worst]
        share_loss = lost / loss_total if loss_total > 0 else 0.0
        out.append({"dim": dim, "worst": worst, "worst_sum": s, "worst_n": n, "worst_share_loss": share_loss,
                    "worst_share_n": n / len(trips), "worst_t": _t(groups[worst]),
                    "best": best, "best_sum": stats[best][0], "best_n": stats[best][1], "best_t": _t(groups[best])})
    return out


def adverse_selection(market_dir: Path, fills: list[dict]) -> dict | None:
    """Movimiento del precio medio ADVERSE_SECS después de cada ejecución maker, en pb y con signo: < 0 = en contra."""
    if not fills or not market_dir.exists():
        return None
    from .brain.data import load_micro

    moves = []
    by_inst: dict[str, list[dict]] = defaultdict(list)
    for f in fills:
        by_inst[f["inst"]].append(f)
    for inst, fs in by_inst.items():
        t0, t1 = min(f["ts"] for f in fs), max(f["ts"] for f in fs) + ADVERSE_SECS + 5
        try:
            m = load_micro(market_dir, inst, t0 - 5, t1)
        except sqlite3.Error:
            continue
        if not len(m.b_ts):
            continue
        mid = (m.bid + m.ask) / 2
        for f in fs:
            k = np.searchsorted(m.b_ts, f["ts"] + ADVERSE_SECS)
            if k >= len(m.b_ts) or m.b_ts[k] - (f["ts"] + ADVERSE_SECS) > 5:
                continue
            sign = 1 if f["side"] == "buy" else -1
            moves.append(sign * (mid[k] / f["px"] - 1) * 1e4)
    if not moves:
        return None
    return {"n": len(moves), "mean_bp": float(np.mean(moves)), "t": _t(moves),
            "share_against": float(np.mean(np.array(moves) < 0))}


OPEN_LOSS = -0.02  # pérdida abierta que se señala: ≤ −2 % del capital inicial (29-12)


def open_positions(c, s: str, trips: list[dict], equity_last: float | None) -> dict:
    """Lo abierto ahora de una estrategia: cuántas posiciones, en qué y cuánto van (capital de ahora − inicial − lo ya cerrado).

    Lo cerrado en $ es la suma de net_ret · qty · precio de entrada de sus operaciones; la diferencia con el capital es lo que va
    abierto (sin la comisión de salida). Sobre lo invertido, si la estrategia guarda su inventario (kv «<nombre>.inv»)."""
    acc = c.execute("SELECT positions, start_capital FROM accounts WHERE strategy=?", (s,)).fetchone()
    if not acc or equity_last is None:
        return {}
    pos = {k: v for k, v in json.loads(acc[0] or "{}").items() if v}
    out = {"open_n": len(pos), "open_insts": sorted(pos), "start": acc[1], "open_usd": None, "open_ret": None}
    if not pos:
        out["open_usd"] = 0.0
        return out
    from .strategies.liquidity import POOL_LABEL
    if any(r.get("inst") == POOL_LABEL for r in trips):
        return out  # liquidez: «qty» son unidades de liquidez, no monedas; lo cerrado no se puede sumar así (auditor-abierto-lp, 31-12)
    closed = sum(r["net_ret"] * (r.get("qty") or 0) * (r.get("entry_px") or 0) for r in trips)
    out["open_usd"] = equity_last - acc[1] - closed
    try:
        kv = c.execute("SELECT value FROM kv WHERE key=?", (f"{s}.inv",)).fetchone()
    except sqlite3.Error:
        kv = None
    inv = json.loads(kv[0]) if kv and kv[0] else {}
    cost = sum(abs(v.get("qty", 0)) * v.get("entry_px", 0) for k, v in inv.items() if k in pos and isinstance(v, dict))
    out["open_ret"] = out["open_usd"] / cost if cost > 0 else None
    return out


def _f(kind: str, importance: str, strategy: str | None, text: str, n: int | None = None,
       level: str | None = None, **data) -> dict:
    return {"kind": kind, "importance": importance, "strategy": strategy, "text": text, "n": n, "level": level,
            "data": data}


def run(data_dir: Path, now: float, labels: dict | None = None) -> dict:
    labels = labels or {}
    lab = lambda s: labels.get(s, s)  # noqa: E731
    db = data_dir / "ledger.sqlite"
    findings: list[dict] = []
    tables: dict = {"strategies": {}}
    if not db.exists():
        return {"date": _day(now), "ts": now, "findings": [], "tables": tables}
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    trips_all = [dict(r) for r in c.execute(
        "SELECT strategy, inst, entry_ts, exit_ts, net_ret, note, qty, entry_px FROM round_trips "
        "WHERE status='closed' AND net_ret IS NOT NULL ORDER BY exit_ts")]
    big_losses: list[dict] = []
    weak: list[dict] = []
    by_strat: dict[str, list[dict]] = defaultdict(list)
    for r in trips_all:
        by_strat[r["strategy"]].append(r)

    for s, trips in sorted(by_strat.items()):
        day = [r for r in trips if r["exit_ts"] >= now - DAY]
        nets = [r["net_ret"] for r in trips]
        row = {"n": len(trips), "sum": sum(nets), "mean": statistics.mean(nets), "wins": sum(x > 0 for x in nets),
               "n_24h": len(day), "sum_24h": sum(r["net_ret"] for r in day)}
        eq = c.execute("SELECT (SELECT equity FROM equity WHERE strategy=? ORDER BY ts LIMIT 1), "
                       "(SELECT equity FROM equity WHERE strategy=? ORDER BY ts DESC LIMIT 1)", (s, s)).fetchone()
        row["account"] = (eq[1] / eq[0] - 1) if eq and eq[0] and eq[1] else None
        row.update(open_positions(c, s, trips, eq[1] if eq else None))
        tables["strategies"][s] = row
        # 5. pérdida abierta (29-12): desde que las micro aparcan, una posición puede ir muy en contra sin cerrarse
        if row.get("open_usd") is not None and row.get("start") and row["open_usd"] <= OPEN_LOSS * row["start"]:
            findings.append(_f("pérdida abierta", "alta" if s.startswith("market_maker") else "media", s,
                               f"{lab(s)}: {row['open_n']} posición(es) abierta(s) ({', '.join(row['open_insts'])}) van "
                               f"{row['open_usd']:+.2f} $ ({row['open_usd'] / row['start']:+.1%} de la cuenta)"
                               + (f", {row['open_ret']:+.1%} sobre lo invertido" if row.get("open_ret") is not None else "")
                               + "; las ganadoras de la tabla solo cuentan lo cerrado", row["open_n"], "indicio",
                               insts=row["open_insts"]))
        # 4. pérdidas grandes del día (se agrupan después: varias versiones caen en la misma a la vez)
        for r in day:
            if r["net_ret"] < BIG_LOSS:
                big_losses.append({**r, "strategy": s})
        if len(trips) < MIN_TRIPS:
            continue
        # 2. atribución
        att = attribution(trips)
        row["attribution"] = att
        conc = [a for a in att if a["worst_sum"] < 0 and a["worst_share_loss"] >= CONCENTRATED
                and a["worst_share_n"] <= CONC_MAX_SHARE]
        for a in conc:
            weak.append({"strategy": s, "dim": a["dim"], "group": a["worst"], "share": a["worst_share_loss"],
                         "n": a["worst_n"], "of": len(trips), "t": a["worst_t"]})
        for a in att:
            # «gana con cierres maker» o «con operaciones de < 1 min» es cierto por definición: no se señala
            if a["dim"] in OBVIOUS_STRONG:
                continue
            if a["best_sum"] > 0 and row["sum"] <= 0 and a["best_n"] >= MIN_TRIPS:
                findings.append(_f("punto fuerte", "media", s,
                                   f"{lab(s)}: pierde en total pero gana con {a['dim']} = {a['best']} "
                                   f"({a['best_n']} operaciones, {a['best_sum'] / a['best_n']:+.3%} de media)",
                                   a["best_n"], _level(a["best_n"], a["best_t"]), dim=a["dim"], group=a["best"]))
        # 3. cambio de comportamiento
        recent = [r["net_ret"] for r in trips if r["exit_ts"] >= now - 7 * DAY]
        before = [r["net_ret"] for r in trips if r["exit_ts"] < now - 7 * DAY]
        if len(recent) >= MIN_TRIPS and len(before) >= MIN_TRIPS:
            diff = statistics.mean(recent) - statistics.mean(before)
            se = math.sqrt(statistics.pvariance(recent) / len(recent) + statistics.pvariance(before) / len(before))
            t = diff / se if se > 0 else 0.0
            if abs(t) >= EVIDENCE_T:
                findings.append(_f("cambio", "media", s,
                                   f"{lab(s)}: en los últimos 7 días gana {statistics.mean(recent):+.3%} por operación "
                                   f"frente a {statistics.mean(before):+.3%} antes ({'mejor' if diff > 0 else 'peor'})",
                                   len(recent), _level(len(recent), t), t=t))

    # pérdidas grandes: una por moneda y momento (±2 min), con las versiones afectadas
    big_losses.sort(key=lambda r: (r["inst"], r["exit_ts"]))
    groups: list[list[dict]] = []
    for r in big_losses:
        if groups and groups[-1][0]["inst"] == r["inst"] and r["exit_ts"] - groups[-1][0]["exit_ts"] <= 120:
            groups[-1].append(r)
        else:
            groups.append([r])
    for g in groups:
        r = g[0]
        names = ", ".join(lab(x["strategy"]) for x in g)
        findings.append(_f("pérdida grande", "alta", r["strategy"],
                           f"{r['inst']} {min(x['net_ret'] for x in g):+.2%} ({_reason(r['note'])}, "
                           f"{_hold_bucket(r['exit_ts'] - r['entry_ts']) if r['entry_ts'] is not None else 'duración —'}, "
                           f"{datetime.fromtimestamp(r['exit_ts'], timezone.utc):%d/%m %H:%M} UTC) en {names}",
                           len(g), "indicio", inst=r["inst"], strategies=[x["strategy"] for x in g]))
    # puntos débiles: el mismo en muchas estrategias es un patrón común (un solo hallazgo); el resto, por estrategia
    by_group: dict[tuple, list[dict]] = defaultdict(list)
    for w in weak:
        by_group[(w["dim"], w["group"])].append(w)
    common = {k for k, v in by_group.items() if len(v) >= COMMON_MIN}
    for (dim, group) in sorted(common, key=lambda k: -len(by_group[k])):
        ws = by_group[(dim, group)]
        n = sum(w["n"] for w in ws)
        findings.append(_f("patrón común", "alta", None,
                           f"En {len(ws)} estrategias, entre el {min(w['share'] for w in ws):.0%} y el "
                           f"{max(w['share'] for w in ws):.0%} de lo perdido viene de {dim} = {group}, con solo "
                           f"{n} operaciones de {sum(w['of'] for w in ws)}: "
                           + ", ".join(lab(w["strategy"]) for w in ws),
                           n, _level(n, max((abs(w["t"]) for w in ws), default=0.0)), dim=dim, group=group))
    per: dict[str, list[dict]] = defaultdict(list)
    for w in weak:
        if (w["dim"], w["group"]) not in common:
            per[w["strategy"]].append(w)
    for st, ws in sorted(per.items()):
        findings.append(_f("punto débil", "media", st,
                           f"{lab(st)}: lo perdido se concentra en "
                           + " · ".join(f"{w['dim']} = {w['group']} ({w['share']:.0%} con {w['n']} de {w['of']})"
                                        for w in ws), max(w["n"] for w in ws),
                           _level(max(w["n"] for w in ws), max(abs(w["t"]) for w in ws))))

    # 5. selección adversa (microtransacciones, ejecuciones maker de las últimas 24 h)
    fills = [dict(r) for r in c.execute(
        "SELECT ts, strategy, inst, side, px FROM fills WHERE ts>=? AND liquidity='maker' AND strategy LIKE "
        "'market_maker%'", (now - DAY,))]
    seen: dict[tuple, dict] = {}
    for f in fills:  # varias versiones ejecutan a la vez en la misma moneda: contar cada ejecución de mercado una vez
        seen.setdefault((f["inst"], f["side"], round(f["ts"]), f["px"]), f)
    adv = adverse_selection(data_dir / "market", list(seen.values()))
    tables["adverse_selection"] = adv
    if adv and adv["n"] >= ADVERSE_MIN and adv["mean_bp"] <= -ADVERSE_BAD_BP:
        findings.append(_f("selección adversa", "alta", None,
                           f"Microtransacciones: {ADVERSE_SECS} s después de cada ejecución el precio va en contra "
                           f"{-adv['mean_bp']:.1f} pb de media ({adv['share_against']:.0%} de las veces en contra)",
                           adv["n"], _level(adv["n"], adv["t"]),
                           **{k: v for k, v in adv.items() if k not in ("n", "level")}))  # «n» ya va arriba (01-01-2027: fallaba)

    # 6. salud
    ev = [dict(r) for r in c.execute("SELECT ts, level, strategy, message FROM events WHERE ts>=? ORDER BY ts",
                                     (now - DAY,))]
    errors = [e for e in ev if e["level"] == "error"]
    starts = [e for e in ev if "laboratorio iniciado" in (e["message"] or "")]
    tables["health"] = {"errors_24h": len(errors), "restarts_24h": len(starts)}
    if errors:
        findings.append(_f("salud", "alta", None, f"{len(errors)} errores en 24 h. Último: {lab(errors[-1]['strategy']) + ': ' if errors[-1]['strategy'] else ''}"
                           f"{errors[-1]['message'][:140]}",
                           len(errors)))
    if len(starts) >= 3:
        findings.append(_f("salud", "media", None, f"{len(starts)} reinicios del laboratorio en 24 h", len(starts)))
    last_eq = {r[0]: r[1] for r in c.execute("SELECT strategy, MAX(ts) FROM equity GROUP BY strategy")}
    halted = {e["strategy"] for e in c.execute("SELECT strategy FROM events WHERE message LIKE 'detenido%'")}
    gone = archived()
    live = {s: ts for s, ts in last_eq.items() if s not in halted and s not in gone and now - ts < 30 * DAY}
    newest = max(live.values(), default=now)
    if live and now - newest > 3600:  # nada apunta desde hace más de 1 h: el laboratorio está parado
        findings.append(_f("salud", "alta", None, f"El laboratorio no apunta nada desde hace "
                                                  f"{(now - newest) / 3600:.0f} h: ¿está parado?", None))
    else:
        for s, ts in sorted(live.items()):
            if now - ts > STALE_SECS:
                findings.append(_f("salud", "media", s, f"{lab(s)}: no apunta su capital desde hace "
                                                        f"{(now - ts) / 3600:.0f} h", None))
    findings += silent_checks(c, data_dir, tables, lab)
    findings += multiple_testing(c, now, tables, lab)
    c.close()

    # cerebro
    brain = data_dir / "brain" / "memory.sqlite"
    if brain.exists():
        from .brain.memory import Memory
        from .brain.shadow import summary_line

        mem = Memory(brain)
        rows = mem.conn.execute("SELECT src, COUNT(*) FROM opportunities WHERE ts>=? AND src LIKE 'vivo%' GROUP BY src",
                                (now - DAY,)).fetchall()
        tables["brain"] = {r[0]: r[1] for r in rows}
        line = summary_line(mem, now, now - 7 * DAY)
        mem.close()
        if line:
            findings.append(_f("cerebro", "baja", None, line.removeprefix("🧠 ")))

    try:  # calendario e ideas desfasados (staleness.py): el investigador lo resuelve por la mañana
        from .reviews import today as _today
        from .staleness import check as _stale

        for x in _stale(_today(now, "UTC")):
            findings.append(_f("desfase", "alta" if x["kind"] == "revisión atrasada" else "media", None,
                               f"{x['kind'].capitalize()} ({x['days']} d): {x['what']}. {x['fix']}"))
    except Exception:  # noqa: BLE001 — una comprobación de mantenimiento nunca debe tumbar la auditoría
        pass

    order = {"alta": 0, "media": 1, "baja": 2}
    kinds = {"salud": 0, "desfase": 0.5, "patrón común": 1, "selección adversa": 2, "pérdida grande": 3, "punto débil": 4,
             "cambio": 5, "punto fuerte": 6, "pruebas múltiples": 6.5, "cerebro": 7}
    findings.sort(key=lambda f: (order[f["importance"]], kinds.get(f["kind"], 9)))
    return {"date": _day(now), "ts": now, "findings": findings, "tables": tables}


def silent_checks(c, data_dir: Path, tables: dict, lab) -> list[dict]:
    """Fallos silenciosos (22-12-2026): posiciones repetidas en la misma moneda (s005), variantes que pierden la
    mayoría de sus sucesos (s005: tope lleno por repeticiones; s010/s011: entrada tardía que nunca llegaba) y
    estrategias paradas por su freno desde la auditoría anterior."""
    out = []
    kv = {k: v for k, v in c.execute("SELECT key, value FROM kv WHERE key LIKE '%.halted' OR key LIKE 'suceso_%.state'")}
    for k, v in sorted(kv.items()):
        if not k.endswith(".state"):
            continue
        s, st = k[:-6], json.loads(v)
        syms = [p.get("sym") for p in (st.get("open") or {}).values()]
        dups = sorted({x for x in syms if syms.count(x) > 1})
        if dups:
            out.append(_f("salud", "alta", s, f"{lab(s)}: varias posiciones abiertas en la misma moneda ({', '.join(dups)})",
                          len(syms)))
        n, missed = len(st.get("done") or []), int(st.get("missed") or 0)
        if n >= MISSED_MIN and missed / n >= MISSED_SHARE:
            out.append(_f("salud", "media", s, f"{lab(s)}: pierde {missed} de {n} sucesos ({missed / n:.0%}): "
                                               "¿tope de abiertas lleno, precio que falta o entrada que no llega?", n))
    halted = sorted(k[:-7] for k, v in kv.items() if k.endswith(".halted") and json.loads(v))
    tables["halted"] = halted
    prev_file = data_dir / "audit" / "latest.json"
    try:
        prev = json.loads(prev_file.read_text(encoding="utf-8"))["tables"].get("halted")
    except Exception:  # noqa: BLE001
        prev = None
    if prev is not None:
        for s in halted:
            if s not in prev:
                out.append(_f("salud", "media", s, f"{lab(s)}: parada por su freno desde la auditoría anterior", None))
    return out


MT_MIN_DAYS, MT_T, MT_OK = 14, 2.0, 0.95


def multiple_testing(c, now: float, tables: dict, lab) -> list[dict]:
    """Sharpe deflactado de cada estrategia viva con ≥ 14 días (edge_lab/multitest.py). Señala las que parecen buenas (t ≥ 2) y dice
    si aguantan la corrección por todo lo que se ha probado en su familia."""
    from .multitest import daily_returns, deflated_sharpe, family_of, trials

    live = [r[0] for r in c.execute("SELECT strategy FROM equity GROUP BY strategy HAVING MAX(ts) >= ?", (now - 30 * DAY,))]
    n_by_fam = trials(live)
    out, tab = [], {}
    for s in sorted(live):
        fam = family_of(s)
        res = deflated_sharpe(daily_returns(c, s), max(n_by_fam.get(fam, n_by_fam[None]), 1))
        if res is None or res["days"] < MT_MIN_DAYS:
            continue
        res["family"] = fam
        tab[s] = res
        if res["t"] < MT_T:
            continue
        ok = res["dsr"] >= MT_OK
        out.append(_f("pruebas múltiples", "baja" if ok else "media", s,
                      f"{lab(s)}: t {res['t']:.1f} en {res['days']} días. Contando las {res['n_trials']} pruebas de su familia "
                      f"({fam or 'todas'}), la probabilidad de que no sea suerte es del {res['dsr']:.0%} (sin contarlas, "
                      f"{res['psr']:.0%}): " + ("aguanta la corrección." if ok else "todavía puede ser suerte."),
                      res["days"], "evidencia" if ok else "indicio"))
    tables["multitest"] = tab
    return out


def _day(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def to_markdown(rep: dict, labels: dict | None = None) -> str:
    labels = labels or {}
    lines = [f"# Auditoría {rep['date']}", "",
             "Reglas fijas (edge_lab/audit.py). «evidencia» = ≥ 30 casos y |t| ≥ 2; si no, «indicio».", ""]
    lines.append("## Hallazgos")
    if not rep["findings"]:
        lines.append("- Nada que señalar.")
    for f in rep["findings"]:
        extra = f" · {f['n']} casos · {f['level']}" if f.get("n") and f.get("level") else ""
        lines.append(f"- **{f['importance']}** · {f['kind']}: {f['text']}{extra}")
    lines += ["", "## Estrategias", "", "| Estrategia | Cuenta | Operaciones | Media por operación | Ganadoras (cerradas) | Abierto ahora | 24 h | Media 24 h |",
              "|---|---|---|---|---|---|---|---|"]
    rows = sorted(rep["tables"].get("strategies", {}).items(), key=lambda x: -(x[1]["account"] if x[1].get("account") is not None else x[1]["mean"]))
    for s, r in rows:
        acc = f"{r['account']:+.2%}" if r.get("account") is not None else "—"
        m24 = f"{r['sum_24h'] / r['n_24h']:+.3%}" if r["n_24h"] else "—"
        op = (f"{r['open_n']} · {r['open_usd']:+.2f} $" if r.get("open_n") and r.get("open_usd") is not None
              else ("nada" if r.get("open_n") == 0 else "—"))
        lines.append(f"| {labels.get(s, s)} | {acc} | {r['n']} | {r['mean']:+.3%} | "
                     f"{r['wins'] / r['n']:.0%} | {op} | {r['n_24h']} | {m24} |")
    lines += ["", "Cuenta = cambio del capital de papel desde que arrancó. Media por operación = rendimiento medio de cada "
                  "operación sobre lo que se puso en ella (en microtransacciones, unos 30 $ de 100). Ganadoras solo cuenta lo cerrado: "
                  "una posición aparcada en contra aparece en «Abierto ahora» (cuántas y cuánto van)."]
    adv = rep["tables"].get("adverse_selection")
    if adv:
        lines += ["", f"Selección adversa (microtransacciones, 24 h): {adv['n']} ejecuciones · precio a los "
                      f"{ADVERSE_SECS} s {adv['mean_bp']:+.1f} pb de media a nuestro favor (negativo = en contra) · "
                      f"{adv['share_against']:.0%} de las veces en contra"]
    h = rep["tables"].get("health")
    if h:
        lines.append(f"Salud: {h['errors_24h']} errores y {h['restarts_24h']} reinicios en 24 h")
    if rep["tables"].get("brain") is not None:
        lines.append(f"Cerebro (24 h): {rep['tables']['brain'] or 'sin oportunidades en vivo'}")
    return "\n".join(lines) + "\n"


def write(data_dir: Path, rep: dict, labels: dict | None = None) -> Path:
    out = data_dir / "audit"
    out.mkdir(parents=True, exist_ok=True)
    js = json.dumps(rep, ensure_ascii=False, indent=1, default=float)
    (out / f"{rep['date']}.json").write_text(js, encoding="utf-8")
    (out / "latest.json").write_text(js, encoding="utf-8")
    p = out / f"{rep['date']}.md"
    p.write_text(to_markdown(rep, labels), encoding="utf-8")
    return p


def summary_lines(data_dir: Path, now: float, max_items: int = 4) -> list[str]:
    """Para el resumen diario: lo más importante de la última auditoría (si es de las últimas 30 h)."""
    p = data_dir / "audit" / "latest.json"
    if not p.exists():
        return []
    try:
        rep = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if now - rep.get("ts", 0) > 30 * 3600:
        return []
    fs = [f for f in rep["findings"] if f["importance"] != "baja"]
    if not fs:
        return [f"🔎 Auditor ({rep['date']}): nada que señalar."]
    alta = sum(1 for f in fs if f["importance"] == "alta")
    out = [f"🔎 Auditor ({rep['date']}): {len(fs)} hallazgos, {alta} importantes"]
    for f in fs[:max_items]:
        tag = f" ({f['n']} casos, {f['level']})" if f.get("n") and f.get("level") else ""
        out.append(f"  • {f['text'][:170]}{tag}")
    if len(fs) > max_items:
        out.append(f"  … y {len(fs) - max_items} más: python -m edge_lab auditar")
    return out
