"""Resultado de cada oportunidad con las reglas de la v4 (la etiqueta que aprende el cerebro).

Dos simuladores con las mismas reglas: objetivo al otro lado del spread de entrada, empate a los 30 min, como mucho
4 h, stop de catástrofe 10 %, comisiones de OKX; si en el mismo paso coinciden stop y objetivo, gana el stop.
- `simulate_micro`: con la grabadora (cada segundo). La orden solo se ejecuta si en los 60 s siguientes alguien opera
  ATRAVESANDO nuestro precio: incluye la selección adversa (como research/mm_book.py).
- `simulate_bars`: con velas de 1 min del historial. Da por ejecutada la orden (optimista: no ve la selección
  adversa); sirve para aprender qué caminos del precio acaban en catástrofe.
MAL (`bad` = 1) = no cerró en el objetivo ni en el empate. Grande (`big` = 1) = neto < −2 %.
"""

from __future__ import annotations

import numpy as np

from .features import Bars, Micro

MAKER, TAKER, SLIP = 0.0002, 0.0005, 0.0013
FILL_SECS, HOLD, MAX_HOLD, STOP = 60, 1800, 4 * 3600, 0.10
BIG = -0.02


def _result(net: float, how: str, fill_ts: float) -> dict:
    return {"filled": 1, "net": float(net), "how": how, "fill_ts": float(fill_ts),
            "bad": int(how not in ("objetivo", "empate")), "big": int(net < BIG)}


def simulate_micro(m: Micro, t1: int, side: int, bid: float, ask: float) -> dict | None:
    """None si todavía no hay datos suficientes después (se etiqueta más tarde)."""
    ts_, hi, lo = m.t_ts, m.hi, m.lo
    if not len(ts_) or ts_[-1] < t1 + FILL_SECS:
        return None
    j0, j1 = np.searchsorted(ts_, t1), np.searchsorted(ts_, t1 + FILL_SECS)
    entry = bid if side > 0 else ask
    cross = (lo[j0:j1] < entry) if side > 0 else (hi[j0:j1] > entry)
    if not cross.any():
        return {"filled": 0, "net": None, "how": "sin ejecutar", "fill_ts": None, "bad": None, "big": None}
    k = j0 + int(np.argmax(cross))
    tf = ts_[k]
    if tf + MAX_HOLD > ts_[-1]:
        return None
    tgt = ask if side > 0 else bid
    even = entry * (1 + side * 2.5 * MAKER)
    stp = entry * (1 - side * STOP)
    a, z = k + 1, np.searchsorted(ts_, tf + MAX_HOLD, side="right")
    secs = ts_[a:z] - tf
    goal = np.where(secs <= HOLD, tgt, even)
    h, l_ = hi[a:z], lo[a:z]
    hit_stop = l_ <= stp if side > 0 else h >= stp
    hit_goal = h > goal if side > 0 else l_ < goal
    ks = int(np.argmax(hit_stop)) if hit_stop.any() else len(secs)
    kg = int(np.argmax(hit_goal)) if hit_goal.any() else len(secs)
    if ks <= kg and ks < len(secs):
        return _result(-STOP - SLIP - MAKER - TAKER, "stop", tf)
    if kg < len(secs):
        return _result(side * (goal[kg] / entry - 1) - 2 * MAKER, "objetivo" if secs[kg] <= HOLD else "empate", tf)
    mb = np.searchsorted(m.b_ts, tf + MAX_HOLD, side="right") - 1
    mid = (m.bid[mb] + m.ask[mb]) / 2
    return _result(side * (mid / entry - 1) - MAKER - TAKER - SLIP / 2, "4 h", tf)


def simulate_bars(b: Bars, i: int, side: int, spread: float) -> dict | None:
    """Entrada al cierre de la vela i (precio c[i]); objetivo a un spread; reglas de la v4 por velas siguientes."""
    entry = b.c[i]
    tgt = entry * (1 + side * spread)
    even = entry * (1 + side * 2.5 * MAKER)
    stp = entry * (1 - side * STOP)
    t0 = b.ts[i] + 60
    z = np.searchsorted(b.ts, t0 + MAX_HOLD - 60, side="right")
    if z >= len(b.ts) or b.ts[z - 1] < t0 + MAX_HOLD - 120:
        return None
    for j in range(i + 1, z):
        early = b.ts[j] + 60 - t0 <= HOLD
        goal = tgt if early else even
        stop_hit = b.l[j] <= stp if side > 0 else b.h[j] >= stp
        goal_hit = b.h[j] > goal if side > 0 else b.l[j] < goal
        if stop_hit:
            return _result(-STOP - SLIP - MAKER - TAKER, "stop", t0)
        if goal_hit:
            return _result(side * (goal / entry - 1) - 2 * MAKER, "objetivo" if early else "empate", t0)
    return _result(side * (b.c[z - 1] / entry - 1) - MAKER - TAKER - SLIP / 2, "4 h", t0)
