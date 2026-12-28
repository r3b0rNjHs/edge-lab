"""Genera public/state.json, que lee el panel web (web/index.html)."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import __version__
from .ledger import Ledger
from .market import MarketState
from .metrics import max_drawdown, trade_stats


def latency(lags) -> dict | None:
    """Retraso de los datos de OKX hasta el VPS (ms): mediana, p95 y p99 de las últimas operaciones."""
    if len(lags) < 20:
        return None
    xs = sorted(lags)
    pick = lambda q: round(xs[min(len(xs) - 1, int(q * len(xs)))] * 1000)  # noqa: E731
    return {"p50": pick(0.5), "p95": pick(0.95), "p99": pick(0.99), "n": len(xs)}
from .recorder import MarketRecorder

# Reglas de éxito fijadas ANTES de ver resultados (ver README). No cambiarlas a la vista de los datos.
NIGHT_MIN_DAYS = 40  # ~8 semanas
NIGHT_MIN_FILL_RATE = 0.80
TREND_MIN_DAYS = 56


def _downsample(series: list[tuple[float, float]], max_points: int = 400) -> list[list[float]]:
    if len(series) <= max_points:
        return [[round(t), round(v, 4)] for t, v in series]
    step = len(series) / max_points
    out = [series[int(i * step)] for i in range(max_points)]
    out.append(series[-1])
    return [[round(t), round(v, 4)] for t, v in out]


# 26-12-2026: segundos acumulados por estrategia (y por _clean) al montar el panel; app.py los guarda en kv loop.panel.
PHASE_TIMES: dict[str, float] = {}


def _clean(x):
    if isinstance(x, float) and (x != x or x in (float("inf"), float("-inf"))):
        return None
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    return x


def build_state(ledger: Ledger, market: MarketState, recorder: MarketRecorder | None, strategies: dict,
                feed_mode: str, started_ts: float, extra: dict | None = None) -> dict:
    """El panel de una vez (resúmenes, cierre). El bucle usa build_state_iter, que suelta el bucle entre estrategias."""
    return run_steps(build_state_iter(ledger, market, recorder, strategies, feed_mode, started_ts, extra))


def run_steps(gen):
    """Recorre un generador de pasos y devuelve su resultado (el valor de su return)."""
    try:
        while True:
            next(gen)
    except StopIteration as e:
        return e.value


# Estrategias paradas por su freno y sin nada abierto (28-12, «recursos que gastamos sin usar»): su bloque no cambia, así que se
# rehace como mucho cada FROZEN_TTL en vez de cada 30 s. Eran 13 de las ~80 y ~0,012 s cada una por ciclo.
FROZEN: dict[str, tuple[float, dict, dict]] = {}
FROZEN_TTL = 600.0


def _frozen(strat) -> bool:
    return bool(getattr(strat, "halted", False)) and not strat.account.positions and not any(getattr(strat, "orders", {}).values())


def build_state_iter(ledger: Ledger, market: MarketState, recorder: MarketRecorder | None, strategies: dict,
                     feed_mode: str, started_ts: float, extra: dict | None = None):
    """26-12-2026: el panel por pasos (un `yield` tras cada estrategia y tras limpiar cada una). Montarlo de una vez
    tardaba 0,56 s de media y hasta 2,4 s en el VPS sin soltar el bucle (kv loop.panel): eran los atascos."""
    now = time.time()
    out: dict = {
        "version": __version__,
        "generated_ts": now,
        "started_ts": started_ts,
        "feed": {
            "mode": feed_mode,
            "connected": market.connected,
            "last_message_age": round(now - market.last_message_ts, 1) if market.last_message_ts else None,
            "latency_ms": latency(market.trade_lags),
            "latency_by_venue": {v: latency(l) for v, l in market.venue_lags.items() if latency(l)},
            "messages": market.messages,
            "quotes": {i: {"bid": q.bid, "ask": q.ask, "age": round(now - q.ts, 1)} for i, q in market.quotes.items()},
        },
        "recorder": recorder.stats() if recorder else None,
        "strategies": {},
        "events": ledger.events(60),
        "alerts_24h": ledger.alerts_since(now - 86400),
    }
    out.update(extra or {})
    reused: dict[str, dict] = {}
    for name, strat in strategies.items():
        t_strat = time.perf_counter()
        hit = FROZEN.get(name)
        if _frozen(strat) and hit and now - hit[0] < FROZEN_TTL:
            out["strategies"][name], reused[name] = hit[1], hit[2]
            continue
        acc = strat.account
        prices = strat.prices()
        eq_series = ledger.equity_series(name)
        since = getattr(strat, "since", None)  # medición reiniciada (arbitraje): la curva empieza ahí
        if since:
            eq_series = [(t, v) for t, v in eq_series if t >= float(since)]
        if hasattr(strat, "total_equity"):
            equity_now = strat.total_equity()
        else:
            complete = all(inst in prices for inst in acc.positions)
            equity_now = acc.equity(prices) if complete else (eq_series[-1][1] if eq_series else acc.start_capital)
        values = [v for _, v in eq_series] + [equity_now]
        open_pnl, open_rows = None, []  # lo que sigue abierto, a precio de ahora
        if not hasattr(strat, "total_equity") and all(i in prices for i in acc.positions):
            open_pnl = 0.0
            for inst, q in acc.positions.items():
                pos, avg = ledger.open_cost(name, inst)
                if abs(pos - q) > 1e-6 * max(abs(q), 1e-12) or avg <= 0:  # el historial no lo explica: no se adivina
                    open_pnl, open_rows = None, []
                    break
                pnl = (prices[inst] - avg) * q
                open_pnl += pnl
                open_rows.append({"inst": inst, "side": "long" if q > 0 else "short", "qty": abs(q), "entry": avg,
                                  "price": prices[inst], "value": abs(q) * prices[inst], "pnl": pnl,
                                  "pnl_pct": (prices[inst] / avg - 1) * (1 if q > 0 else -1)})
        block = {
            "start_capital": acc.start_capital,
            "equity": equity_now,
            "return": equity_now / acc.start_capital - 1,
            "cash": acc.cash,
            "positions": {i: {"qty": q, "value": q * prices.get(i, 0.0)} for i, q in acc.positions.items()},
            "max_drawdown": max_drawdown(values),
            "open_pnl": open_pnl,
            "open_positions": open_rows,
            "closed_pnl": None if open_pnl is None else equity_now - acc.start_capital - open_pnl,
            "fees_paid": ledger.fee_total(name),
            "equity_series": _downsample(eq_series + [(now, equity_now)]),
            "fills": ledger.fills(name, 30),
        }
        if name == "night_hour":
            trips = ledger.round_trips(name)
            closed = [t for t in trips if t["status"] == "closed"]
            missed = [t for t in trips if t["status"] == "missed"]
            attempted = len({t["day"] for t in closed + missed})  # noches (cada noche son dos patas)
            legs_tried = len(closed) + len(missed)
            fill_rate = len(closed) / legs_tried if legs_tried else None
            stats = trade_stats([t["net_ret"] for t in reversed(closed)])
            ideal = trade_stats([t["ideal_ret"] for t in reversed(trips) if t["ideal_ret"] is not None])
            block.update(
                trades=stats,
                ideal=ideal,
                fill_rate=fill_rate,
                days=attempted,
                round_trips=trips[:40],
                legs={i: vars(l) for i, l in strat.legs.items()},
                criteria=[
                    {"label": f"≥ {NIGHT_MIN_DAYS} días operados", "ok": attempted >= NIGHT_MIN_DAYS,
                     "value": attempted},
                    {"label": f"≥ {NIGHT_MIN_FILL_RATE:.0%} órdenes límite ejecutadas",
                     "ok": fill_rate is not None and fill_rate >= NIGHT_MIN_FILL_RATE, "value": fill_rate},
                    # resultado de la cuenta (las dos patas comparten el capital; sumar sus % lo exageraría)
                    {"label": "Gana después de comisiones reales", "ok": (block["return"] or 0) > 0,
                     "value": block["return"]},
                ],
            )
        elif name == "trend":
            last = ledger.kv_get("trend.last_run")
            days = (now - acc_created(ledger, name)) / 86400
            block.update(
                last_run=last,
                criteria=[
                    {"label": f"≥ {TREND_MIN_DAYS} días funcionando sin errores", "ok": days >= TREND_MIN_DAYS,
                     "value": round(days, 1)},
                    {"label": "Ejecuta lo que dice el modelo", "ok": last is not None and last.get("drift", 1) < 0.15,
                     "value": last.get("drift") if last else None},
                ],
            )
        elif hasattr(strat, "summary"):
            block.update(strat.summary(now))
        for c in block.get("criteria", []):
            if "día" in c["label"] or "operaciones" in c["label"]:
                c.setdefault("fmt", "num")  # recuentos, no porcentajes
        out["strategies"][name] = block
        PHASE_TIMES[name] = PHASE_TIMES.get(name, 0.0) + time.perf_counter() - t_strat
        yield
    # Reglas que comparan dos estrategias (p. ej. la rejilla frente a la liquidez)
    # en el mismo periodo: la otra se mide desde que arrancó esta
    for name, block in out["strategies"].items():
        for c in block.get("criteria", []):
            other_name = c.get("compare", "")
            other = out["strategies"].get(other_name)
            if other is None:
                continue
            since = acc_created(ledger, name)
            base = ledger.equity_series(other_name, since=since)
            if not base:
                continue
            other_ret = other["equity"] / base[0][1] - 1
            c["value"] = block["return"] - other_ret
            c["ok"] = c["value"] > 0
    cleaned = {}
    for name, block in out["strategies"].items():  # la limpieza también por partes: era 0,07 s de una vez
        t0 = time.perf_counter()
        if name in reused:
            cleaned[name] = reused[name]
            continue
        cleaned[name] = _clean(block)
        if _frozen(strategies[name]):
            FROZEN[name] = (now, block, cleaned[name])
        else:
            FROZEN.pop(name, None)
        PHASE_TIMES["_clean"] = PHASE_TIMES.get("_clean", 0.0) + time.perf_counter() - t0
        yield
    t0 = time.perf_counter()
    res = {k: (cleaned if k == "strategies" else _clean(v)) for k, v in out.items()}
    PHASE_TIMES["_clean"] = PHASE_TIMES.get("_clean", 0.0) + time.perf_counter() - t0
    return res


def acc_created(ledger: Ledger, strategy: str) -> float:
    row = ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (strategy,)).fetchone()
    return float(row["created_ts"]) if row else time.time()


def write_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, default=str), encoding="utf-8")
    os.replace(tmp, path)
