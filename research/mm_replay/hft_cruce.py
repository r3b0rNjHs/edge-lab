"""Cruce de nuestro simulador con hftbacktest (29-12-2026): ¿llena nuestras órdenes con la misma regla que un motor de fuera?

Uso:  python research/mm_replay/hft_cruce.py CT_DAY.json DIA.npz [DIA.npz ...]

Una estrategia sencilla e idéntica en los dos motores, sobre el mismo día y la misma moneda (libro por segundo + todas las
operaciones de OKX): sin posición y con spread interior ≥ 12 pb, compra un tick por encima de la mejor compra y vende un tick
por debajo de la mejor venta; con posición, solo la orden que cierra, a entrada ± 12 pb (o un tick dentro del libro si es
mejor). 30 $ por orden, latencia de 0,3 s, maker 0,02 %, sin stops; al final del día se valora a precio medio.

  A) la regla de mm_replay: se llena si una operación atraviesa el precio, o llega a él desde el otro lado (vamos primeros
     en un precio nuevo); parcial con lo que haya.
  B) hftbacktest con la cola «risk_adverse» (solo llena si el precio se atraviesa o se come toda la cola de delante).
  C) hftbacktest con la cola probabilística power_prob(3).
No es la v16: mide solo si la forma de llenar de nuestro simulador es más optimista que la de un motor conocido.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from hftbacktest import (BUY, NEW, NONE, BUY_EVENT, DEPTH_EVENT, EXCH_EVENT, GTX, LIMIT, LOCAL_EVENT, SELL_EVENT, TRADE_EVENT,
                         BacktestAsset, HashMapMarketDepthBacktest, event_dtype)
from numba import njit

LAT, MIN_BP, GAP, USD, FEE = 0.3, 12.0, 0.0012, 30.0, 0.0002
NS = 1_000_000_000


def inner_bp(bid, ask, tick):
    return ((ask - bid) - 2 * tick) / ((bid + ask) / 2) * 1e4


def close_px(pos, entry, bid, ask, tick):
    if pos > 0:
        return max(math.ceil(entry * (1 + GAP) / tick - 1e-9) * tick, round(bid / tick) * tick + tick)
    return min(math.floor(entry * (1 - GAP) / tick + 1e-9) * tick, round(ask / tick) * tick - tick)


# --- A) la regla de mm_replay -------------------------------------------------------------------------------------
def ours(z, ct):
    t0, tick = float(z["t0"]), float(z["tick"])
    bid, ask, tt, tp, tsz, tbuy = z["bid"], z["ask"], z["tt"], z["tp"], z["tsz"], z["tbuy"]
    pos = entry = cash = 0.0
    fills = trips = 0
    orders = {}
    j = 0
    for i in range(len(bid) - 1):
        now = t0 + i + 1.0
        b, a = bid[i], ask[i]
        if not (b > 0 and a > b):
            orders = {}
        elif pos == 0:
            if inner_bp(b, a, tick) >= MIN_BP:
                q = USD / ((b + a) / 2)
                new = {"buy": round(b / tick) * tick + tick, "sell": round(a / tick) * tick - tick}
                orders = {s: (px, q, orders[s][2] if s in orders and abs(orders[s][0] - px) < 1e-12 else now + LAT)
                          for s, px in new.items()}
            else:
                orders = {}
        else:
            s = "sell" if pos > 0 else "buy"
            px = close_px(pos, entry, b, a, tick)
            old = orders.get(s)
            orders = {s: (px, abs(pos), old[2] if old and abs(old[0] - px) < 1e-12 else now + LAT)}
        end = now + 1.0
        while j < len(tt) and tt[j] < end:
            ts, px_t, sz, buy_t = tt[j], tp[j], float(tsz[j]) * ct, bool(tbuy[j])
            j += 1
            for s, (px, q, placed) in list(orders.items()):
                if ts < placed:
                    continue
                hit = (px_t < px - 1e-12 or (abs(px_t - px) <= 1e-12 and not buy_t)) if s == "buy" else \
                      (px_t > px + 1e-12 or (abs(px_t - px) <= 1e-12 and buy_t))
                if not hit:
                    continue
                qty = min(q, sz)
                sign = 1 if s == "buy" else -1
                if pos == 0:
                    entry = px
                cash -= sign * qty * px + qty * px * FEE
                pos += sign * qty
                fills += 1
                if abs(pos) < 1e-12:
                    pos, trips = 0.0, trips + 1
                    orders = {}
                else:
                    orders = {}  # la siguiente decisión pone la orden que cierra (o completa)
                break
    m = (bid[-1] + ask[-1]) / 2
    return fills, trips, cash + pos * m, pos * m


# --- B y C) hftbacktest ---------------------------------------------------------------------------------------------
def events(z, ct):
    t0 = int(z["t0"])
    bid, ask, bsz, asz = z["bid"], z["ask"], z["bsz"].astype(float) * ct, z["asz"].astype(float) * ct
    rows = []
    pb = pa = None
    for i in range(len(bid)):
        ts = (t0 + i) * NS + 500_000_000
        if not (bid[i] > 0 and ask[i] > bid[i]):
            continue
        if pb is not None and bid[i] != pb:
            rows.append((DEPTH_EVENT | BUY_EVENT, ts, pb, 0.0))
        if pa is not None and ask[i] != pa:
            rows.append((DEPTH_EVENT | SELL_EVENT, ts, pa, 0.0))
        rows.append((DEPTH_EVENT | BUY_EVENT, ts, bid[i], max(bsz[i], 1e-9)))
        rows.append((DEPTH_EVENT | SELL_EVENT, ts, ask[i], max(asz[i], 1e-9)))
        pb, pa = bid[i], ask[i]
    for ts, px, sz, b in zip(z["tt"], z["tp"], z["tsz"].astype(float) * ct, z["tbuy"]):
        rows.append((TRADE_EVENT | (BUY_EVENT if b else SELL_EVENT), int(ts * NS), px, sz))
    rows.sort(key=lambda r: r[1])
    ev = np.zeros(len(rows), event_dtype)
    for k, (e, ts, px, q) in enumerate(rows):
        ev[k] = (e | EXCH_EVENT | LOCAL_EVENT, ts, ts, px, q, 0, 0, 0.0)
    return ev


@njit
def strat(hbt, tick, min_bp, gap, usd, n_steps):
    oid = 0
    entry = 0.0
    last_pos = 0.0
    fills = 0
    trips = 0
    for _ in range(n_steps):
        if hbt.elapse(1_000_000_000) != 0:
            break
        hbt.clear_inactive_orders(0)
        d = hbt.depth(0)
        b, a = d.best_bid, d.best_ask
        pos = hbt.position(0)
        if abs(pos - last_pos) > 1e-12:
            fills += 1
            if abs(last_pos) < 1e-12:
                # entrada: el precio de la orden que se llenó
                orders = hbt.orders(0)
                vals = orders.values()
                entry = 0.0
                while vals.has_next():
                    o = vals.get()
                    if o.exec_qty > 0:
                        entry = o.exec_price
                if entry == 0.0:
                    entry = b if pos > 0 else a
            if abs(pos) < 1e-12:
                trips += 1
            last_pos = pos
        if not (b > 0 and a > b):
            continue
        want_b = 0.0
        want_s = 0.0
        if abs(pos) < 1e-12:
            if ((a - b) - 2 * tick) / ((a + b) / 2) * 1e4 >= min_bp:
                want_b = round(b / tick) * tick + tick
                want_s = round(a / tick) * tick - tick
        elif pos > 0:
            want_s = max(math.ceil(entry * (1 + gap) / tick - 1e-9) * tick, round(b / tick) * tick + tick)
        else:
            want_b = min(math.floor(entry * (1 - gap) / tick + 1e-9) * tick, round(a / tick) * tick - tick)
        orders = hbt.orders(0)
        vals = orders.values()
        have_b = 0.0
        have_s = 0.0
        while vals.has_next():
            o = vals.get()
            if o.status != NEW:
                continue
            if o.side == BUY:
                if o.req != NONE:
                    have_b = -1.0  # petición en camino: esperar
                elif abs(o.price - want_b) > 1e-12 or want_b == 0.0:
                    hbt.cancel(0, o.order_id, False)
                    have_b = -1.0  # la nueva, cuando llegue la cancelación
                else:
                    have_b = o.price
            else:
                if o.req != NONE:
                    have_s = -1.0
                elif abs(o.price - want_s) > 1e-12 or want_s == 0.0:
                    hbt.cancel(0, o.order_id, False)
                    have_s = -1.0
                else:
                    have_s = o.price
        mid = (a + b) / 2
        if want_b > 0 and have_b == 0.0:
            q = usd / mid if abs(pos) < 1e-12 else abs(pos)
            oid += 1
            hbt.submit_buy_order(0, oid, want_b, q, GTX, LIMIT, False)
        if want_s > 0 and have_s == 0.0:
            q = usd / mid if abs(pos) < 1e-12 else abs(pos)
            oid += 1
            hbt.submit_sell_order(0, oid, want_s, q, GTX, LIMIT, False)
    return fills, trips


def theirs(z, ct, queue):
    tick = float(z["tick"])
    ev = events(z, ct)  # hftbacktest lee el arreglo por puntero: hay que mantenerlo vivo hasta close()
    a = (BacktestAsset().data([ev]).linear_asset(1.0)
         .constant_latency(int(LAT * NS), int(LAT * NS)).trading_value_fee_model(-0.0 + FEE, 0.0005)
         .tick_size(tick).lot_size(1e-9).partial_fill_exchange())
    a = a.risk_adverse_queue_model() if queue == "risk" else a.power_prob_queue_model(3.0)
    hbt = HashMapMarketDepthBacktest([a])
    fills, trips = strat(hbt, tick, MIN_BP, GAP, USD, len(z["bid"]) - 2)
    st = hbt.state_values(0)
    mid = (z["bid"][-1] + z["ask"][-1]) / 2
    pnl = st.balance + st.position * mid - st.fee
    out = (fills, trips, pnl, st.position * mid)
    hbt.close()
    return out


def main() -> None:
    ctd = json.load(open(sys.argv[1]))
    tot = {k: np.zeros(3) for k in "ABC"}
    print(f"{'moneda-día':34s} {'A mm_replay':>24s} {'B risk_adverse':>24s} {'C power_prob':>24s}   (llenados / vueltas / $)")
    for f in sys.argv[2:]:
        p = Path(f)
        inst, day = p.stem, p.parent.name
        ct = float(ctd.get(inst, {}).get(day, 1.0))
        z = dict(np.load(p))
        r = {"A": ours(z, ct), "B": theirs(z, ct, "risk"), "C": theirs(z, ct, "prob")}
        print(f"{day} {inst:23s} " + " ".join(f"{x[0]:6d} {x[1]:6d} {x[2]:+9.2f}" for x in r.values()))
        for k, x in r.items():
            tot[k] += x[:3]
    print("TOTAL" + " " * 30 + " ".join(f"{int(x[0]):6d} {int(x[1]):6d} {x[2]:+9.2f}" for x in tot.values()))


if __name__ == "__main__":
    main()
