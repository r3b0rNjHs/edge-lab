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


CHAIN_GAP = 6 * 3600.0


def by_chain(rts: list, gap: float = CHAIN_GAP) -> list[str]:
    """Operaciones agrupadas en cadenas de la misma moneda: si vuelve a entrar en la misma moneda menos de `gap` después
    de cerrar (el funding sigue extremo, el mismo anuncio…), es la misma racha (vigilante a111, 24-12-2026: O y BTW
    perdieron −36 % dos veces seguidas). El resultado de cada cadena es la suma de sus operaciones. Solo informa: no
    cambia ninguna regla fijada."""
    by: dict[str, list] = {}
    for r in rts:
        if r[1] is not None and r[7] is not None:
            by.setdefault(r[0], []).append(r)
    chains: list[float] = []
    for rows in by.values():
        rows.sort(key=lambda r: r[1])
        cur, end = None, None
        for r in rows:
            if cur is not None and end is not None and r[1] - end <= gap:
                cur += r[7]
            else:
                if cur is not None:
                    chains.append(cur)
                cur = r[7]
            end = r[2] if r[2] is not None else r[1]
        chains.append(cur)
    if not chains:
        return []
    t = (statistics.mean(chains) / statistics.stdev(chains) * len(chains) ** 0.5
         if len(chains) > 2 and statistics.stdev(chains) > 0 else float("nan"))
    return [f"  por cadenas de la misma moneda (reentrada < {gap / 3600:.0f} h = la misma racha): {len(chains)} cadenas · "
            f"media {statistics.mean(chains):+.3%} · mediana {statistics.median(chains):+.3%} · ganadoras "
            f"{sum(c > 0 for c in chains)}/{len(chains)} · t por cadenas "
            + (f"{t:.2f}" if t == t else "— (hacen falta 3 o más)")]


def regime_days(closes: dict[str, float]) -> dict[str, str]:
    """Día (AAAA-MM-DD, UTC) → «tranquilo» o «nervioso»: volatilidad de 30 días de BTC frente a su mediana de los 365
    días anteriores (de §52; sin mirar al futuro: la del día usa cierres hasta el día anterior)."""
    days = sorted(closes)
    import math
    rets = [math.log(closes[days[i]] / closes[days[i - 1]]) for i in range(1, len(days))]
    vols: list[float] = []
    out = {}
    for i in range(30, len(rets) + 1):   # rets[i - 30:i] acaba en el cierre de days[i]: etiqueta el día siguiente
        vols.append(statistics.stdev(rets[i - 30:i]))
        if len(vols) >= 180:   # al menos medio año de referencia
            ref = statistics.median(vols[-366:-1])
            nxt = (dt.date.fromisoformat(days[i]) + dt.timedelta(days=1)).isoformat()
            out[nxt] = "nervioso" if vols[-1] > ref else "tranquilo"
    return out


def by_regime(rts: list, regime: dict[str, str]) -> list[str]:
    """Resultado por régimen del día de entrada (hacia delante, de §52: ¿debería ser más fuerte el control de
    volatilidad?). Medias por día, como by_day."""
    days: dict[str, list[float]] = {}
    for r in rts:
        if r[1] is not None and r[7] is not None:
            days.setdefault(dt.datetime.fromtimestamp(r[1], dt.timezone.utc).strftime("%Y-%m-%d"), []).append(r[7])
    parts = []
    for name in ("tranquilo", "nervioso"):
        means = [statistics.mean(v) for d, v in days.items() if regime.get(d) == name]
        if means:
            parts.append(f"{name}s {len(means)} días, media por día {statistics.mean(means):+.3%}, "
                         f"ganadores {sum(m > 0 for m in means)}/{len(means)}")
    unk = sum(1 for d in days if d not in regime)
    if not parts:
        return []
    return ["  por régimen de BTC (volatilidad de 30 días frente a su mediana de un año): " + " · ".join(parts)
            + (f" · sin dato {unk} días" if unk else "")]


def btc_regime(http_get=None) -> dict[str, str]:
    """Cierres diarios de BTC-USDT de OKX (unos 500 días, datos públicos) → régimen por día. Sin red: {}."""
    import urllib.request

    def get(url):
        if http_get:
            return http_get(url)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edge-lab"}), timeout=20) as r:
            return json.load(r)

    closes: dict[str, float] = {}
    after = ""
    try:
        for _ in range(5):
            d = get("https://www.okx.com/api/v5/market/history-candles?instId=BTC-USDT&bar=1Dutc&limit=100"
                    + (f"&after={after}" if after else ""))["data"]
            if not d:
                break
            for row in d:
                if row[8] == "1":   # solo velas cerradas
                    closes[dt.datetime.fromtimestamp(int(row[0]) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")] = float(row[4])
            after = d[-1][0]
    except Exception:  # noqa: BLE001
        return {}
    return regime_days(closes)


def report(name: str, state: dict, db: Path, robust: dict | None = None, n_events: int = 25,
           regime: dict[str, str] | None = None) -> list[str]:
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
        out += by_chain(rts)
        out += by_regime(rts, regime or {})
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
