"""Informe completo de una estrategia, para revisarla a fondo (python -m edge_lab analizar <estrategia>).

Junta lo que hay en el estado del panel (reglas, posición, datos propios de la estrategia) y en el registro SQLite
(operaciones cerradas, ejecuciones, comisiones, eventos y curva de capital). Solo lee: no cambia nada.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import time
import statistics
from pathlib import Path

SKIP = {"equity_series", "fills", "round_trips", "criteria", "title", "subtitle", "trades"}


def _t(ts: float | None) -> str:
    return dt.datetime.fromtimestamp(ts).strftime("%d/%m %H:%M") if ts else "—"


def _short(v, n: int = 160) -> str:
    s = json.dumps(v, ensure_ascii=False, default=str) if isinstance(v, (dict, list)) else str(v)
    return s if len(s) <= n else s[: n - 1] + "…"


def by_day(rts: list) -> list[str]:
    """Operaciones agrupadas por día de entrada (UTC): varias abiertas a la vez por una misma causa (una ráfaga de
    funding, un mismo anuncio) cuentan como un suceso (auditoría del 21-12-2026: 8 operaciones de funding_extreme del
    17-12 eran una sola ráfaga). La media y la t se calculan sobre las medias de cada día."""
    days: dict[str, list[float]] = {}
    for r in rts:
        if r[1] is not None and r[7] is not None:
            days.setdefault(dt.datetime.fromtimestamp(r[1], dt.timezone.utc).strftime("%Y-%m-%d"), []).append(r[7])
    if not days:
        return []
    means = [statistics.mean(v) for v in days.values()]
    t = (statistics.mean(means) / statistics.stdev(means) * len(means) ** 0.5
         if len(means) > 2 and statistics.stdev(means) > 0 else float("nan"))
    return [f"  por días (sucesos independientes): {len(days)} días con entradas · media por día "
            f"{statistics.mean(means):+.3%} · mediana {statistics.median(means):+.3%} · días ganadores "
            f"{sum(m > 0 for m in means)}/{len(means)} · t por días "
            + (f"{t:.2f}" if t == t else "— (hacen falta 3 días o más)")]


def report(name: str, state: dict, db: Path, robust: dict | None = None, n_events: int = 25) -> list[str]:
    strategies = state.get("strategies", {})
    if name not in strategies:
        return [f"No existe la estrategia «{name}». Disponibles: {', '.join(strategies)}"]
    s = strategies[name]
    from .summary import LABELS

    out = [f"===== {s.get('title') or LABELS.get(name, name)} ({name})", s.get("subtitle", "")]
    out.append(f"Capital {s.get('start_capital', 0):.2f} → {s.get('equity', 0):.2f} ({s.get('return', 0):+.2%}) · "
               f"peor caída {s.get('max_drawdown', 0):.2%} · comisiones {s.get('fees_paid', 0) or 0:.3f}")
    if s.get("halted"):
        out.append("⛔ DETENIDA por su freno")
    if db.exists():
        from .registry import lines as reg_lines

        with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as c0:
            first = c0.execute("select min(ts) from equity where strategy=?", (name,)).fetchone()[0]
        out += reg_lines(name, first, time.time())
    r = ((robust or {}).get("estrategias") or {}).get(name)
    if r:
        out.append(f"Robustez histórica: {r.get('nota')} · " + "; ".join(r.get("detalle", [])))

    out.append("\n-- Reglas de éxito")
    for c in s.get("criteria", []):
        out.append(f"  [{'x' if c.get('ok') else ' '}] {c.get('label')} → {c.get('value')}")

    out.append("\n-- Datos propios de la estrategia")
    for k, v in s.items():
        if k not in SKIP and k not in ("start_capital", "equity", "return", "max_drawdown", "fees_paid", "halted"):
            out.append(f"  {k}: {_short(v)}")
    if s.get("trades"):
        out.append(f"  operaciones (panel): {_short(s['trades'])}")

    if not db.exists():
        out.append(f"\n(no encuentro el registro {db})")
        return out
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)

    rts = c.execute("select inst, entry_ts, exit_ts, entry_px, exit_px, qty, gross_ret, net_ret, fees, ideal_ret, note "
                    "from round_trips where strategy=? and status='closed' order by exit_ts", (name,)).fetchall()
    out.append(f"\n-- Operaciones cerradas: {len(rts)}")
    if rts:
        net = [r[7] for r in rts if r[7] is not None]
        gross = [r[6] for r in rts if r[6] is not None]
        usd = sum((r[7] or 0) * (r[5] or 0) * (r[3] or 0) for r in rts)
        wins = sum(1 for x in net if x > 0)
        out.append(f"  ganadoras {wins}/{len(net)} · bruto medio {statistics.mean(gross):+.3%} · "
                   f"neto medio {statistics.mean(net):+.3%} · resultado {usd:+.2f} $")
        w = [x for x in net if x > 0]
        lo = [x for x in net if x <= 0]
        if w and lo:
            out.append(f"  ganancia media {statistics.mean(w):+.3%} · pérdida media {statistics.mean(lo):+.3%}")
        by: dict[tuple, list] = {}
        for r in rts:
            by.setdefault((r[0], (r[10] or "").split(" (")[0]), []).append(r)
        if len(by) > 1:
            out.append("  por mercado y tipo de cierre:")
            for (inst, note), rows in sorted(by.items()):
                nn = [x[7] or 0 for x in rows]
                out.append(f"    {inst:22s} {note[:22]:22s} n={len(rows):4d} neto medio {statistics.mean(nn):+.3%} "
                           f"total {sum((x[7] or 0) * (x[5] or 0) * (x[3] or 0) for x in rows):+.2f} $")
        out += by_day(rts)
        out.append("  últimas:")
        for r in rts[-12:]:
            hold = f"{(r[2] - r[1]) / 3600:5.1f} h" if r[1] and r[2] else "  ? h"
            out.append(f"    {_t(r[2])} {r[0]:20s} {r[3]:.6g} → {r[4]:.6g} · {hold} · bruto {r[6]:+.3%} · "
                       f"neto {r[7]:+.3%} · {r[10] or ''}")
    opens = c.execute("select inst, entry_ts, entry_px, qty from round_trips where strategy=? and status='open'",
                      (name,)).fetchall()
    for o in opens:
        out.append(f"  abierta: {o[0]} desde {_t(o[1])} a {o[2]:.6g} (cantidad {o[3]:.6g})")

    f = c.execute("select count(*), coalesce(sum(fee),0), coalesce(sum(notional),0), "
                  "sum(case when liquidity='maker' then 1 else 0 end) from fills where strategy=?", (name,)).fetchone()
    out.append(f"\n-- Ejecuciones: {f[0]} · volumen {f[2]:.2f} $ · comisiones {f[1]:.3f} $ · maker {f[3] or 0}")

    eq = c.execute("select ts, equity from equity where strategy=? order by ts", (name,)).fetchall()
    if eq:
        vals = [e[1] for e in eq]
        out.append(f"\n-- Curva de capital desde {_t(eq[0][0])}: mín {min(vals):.2f} · máx {max(vals):.2f} · "
                   f"ahora {vals[-1]:.2f}")
        day: dict[str, float] = {}
        for ts, v in eq:
            day[dt.datetime.fromtimestamp(ts).strftime("%d/%m")] = v
        out.append("  cierre por día: " + " · ".join(f"{d} {v:.2f}" for d, v in day.items()))

    ev = c.execute("select ts, level, message from events where strategy=? order by ts desc limit ?",
                   (name, n_events)).fetchall()
    out.append(f"\n-- Últimos {len(ev)} eventos")
    for ts, lvl, msg in reversed(ev):
        out.append(f"  {_t(ts)} {lvl}: {msg}")
    c.close()
    return out
