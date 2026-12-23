"""Un año de historia del proveedor de liquidez de Base (idea lp-historia-base, regla fijada el 23-12-2026).

Uso:  python research/lp_historia.py [--cache carpeta] [--dias 365]

Lee de la blockchain (RPC público de archivo) el fondo WETH/USDC 0,05 % de Base cada hora: precio (slot0) y
feeGrowthGlobal0/1. Simula con las mismas cuentas que edge_lab/strategies/liquidity.py (amounts, fees_from_growth,
recolocar tras ≥ 1 h fuera del rango) y compara con HODL de la misma mezcla.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from edge_lab.chain import SEL_FG0, SEL_FG1, SEL_SLOT0, Q96, _int  # noqa: E402
from edge_lab.strategies.liquidity import amounts, fees_from_growth, liquidity_for_value  # noqa: E402

RPCS = ("https://mainnet.base.org",)  # publicnode pide token para bloques antiguos (23-12)
POOL = "0xd0b53d9277642d899df5c87a3966a349a798f224"
HOUR = 3600  # una lectura por hora, buscando el bloque por su FECHA (23-12: Base pasó de 2 s a 0,2 s por bloque)
GAS, FEE_TIER = 0.10, 0.0005
DEC0, DEC1 = 18, 6


def rpc_batch(calls: list[tuple[str, int]]) -> list[str | None]:
    body = [{"jsonrpc": "2.0", "id": i, "method": "eth_call", "params": [{"to": POOL, "data": sel}, hex(b)]}
            for i, (sel, b) in enumerate(calls)]
    for k in range(12):
        url = RPCS[k % len(RPCS)]
        try:
            r = httpx.post(url, json=body, timeout=60)
            res = {x["id"]: x.get("result") for x in r.json()}
            if all(res.get(i) for i in range(len(calls))):
                return [res[i] for i in range(len(calls))]
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1.5 * (k + 1))
    return [None] * len(calls)


def block_ts(b: int) -> int:
    for k in range(12):
        try:
            r = httpx.post(RPCS[k % len(RPCS)], json={"jsonrpc": "2.0", "id": 1, "method": "eth_getBlockByNumber",
                                                       "params": [hex(b), False]}, timeout=30).json()
            return int(r["result"]["timestamp"], 16)
        except Exception:  # noqa: BLE001
            time.sleep(1 + k)
    raise RuntimeError(f"sin fecha del bloque {b}")


def block_at(t: float, lo: int, hi: int) -> int:
    """Último bloque con fecha ≤ t (búsqueda binaria)."""
    while hi - lo > 1:
        m = (lo + hi) // 2
        if block_ts(m) <= t:
            lo = m
        else:
            hi = m
    return lo


def hourly_blocks(cache: Path, t0: float, t1: float, head: int) -> list[tuple[int, int]]:
    """(hora, bloque) cada hora: anclas exactas cada 7 días e interpolación lineal entre ellas."""
    f = cache / f"anclas_{int(t0)}_{int(t1)}.json"
    if f.exists():
        anchors = [tuple(x) for x in json.loads(f.read_text())]
    else:
        anchors, lo = [], 1
        t = t0
        while t < t1 + 7 * 86400:
            tt = min(t, t1)
            b = block_at(tt, lo, head)
            anchors.append((int(tt), b))
            lo = b
            print(f"  ancla {time.strftime('%Y-%m-%d', time.gmtime(tt))}: bloque {b}", flush=True)
            if tt >= t1:
                break
            t += 7 * 86400
        f.write_text(json.dumps(anchors))
    out = []
    for (ta, ba), (tb, bb) in zip(anchors, anchors[1:]):
        for t in range(ta, tb, HOUR):
            out.append((t, int(ba + (bb - ba) * (t - ta) / (tb - ta))))
    return out


def fetch(cache: Path, days: int, end_ts: float) -> list[dict]:
    f = cache / f"lp_{days}_{int(end_ts)}.json"
    if f.exists():
        return json.loads(f.read_text())
    head = int(httpx.post(RPCS[0], json={"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []},
                          timeout=30).json()["result"], 16)
    hb = hourly_blocks(cache, end_ts - days * 86400, end_ts, head)
    rows, part = [], cache / f"lp_{days}_{int(end_ts)}.part.json"
    if part.exists():
        rows = json.loads(part.read_text())
    done = {r["b"] for r in rows}
    todo = [(t, b) for t, b in hb if b not in done]
    for i in range(0, len(todo), 6):  # el nodo admite 25 consultas por segundo: 18 por lote y 1,1 s de pausa
        chunk = todo[i:i + 6]
        res = rpc_batch([(s, b) for _, b in chunk for s in (SEL_SLOT0, SEL_FG0, SEL_FG1)])
        for j, (t, b) in enumerate(chunk):
            s0, f0, f1 = res[3 * j:3 * j + 3]
            if not (s0 and f0 and f1):
                continue
            sp = _int(s0[2:66])
            rows.append({"t": t, "b": b, "p": (sp / Q96) ** 2 * 10 ** (DEC0 - DEC1), "fg0": str(_int(f0[2:])),
                         "fg1": str(_int(f1[2:]))})
        if i % 300 == 0:
            part.write_text(json.dumps(rows))
            print(f"  {len(rows)}/{len(hb)} horas leídas", flush=True)
        time.sleep(1.1)
    rows.sort(key=lambda r: r["b"])
    f.write_text(json.dumps(rows))
    part.unlink(missing_ok=True)
    return rows


def calm_flags(rows: list[dict]) -> list[bool]:
    """Calma en la hora i: volatilidad de las 168 h anteriores por debajo de la mediana de esa volatilidad en los 30 días
    anteriores. Solo datos pasados."""
    r = [0.0] + [math.log(b["p"] / a["p"]) for a, b in zip(rows[:-1], rows[1:])]
    vol = [None] * len(rows)
    for i in range(168, len(rows)):
        w = r[i - 167:i + 1]
        m = sum(w) / len(w)
        vol[i] = math.sqrt(sum((x - m) ** 2 for x in w) / len(w))
    out = [False] * len(rows)
    for i in range(168 + 720, len(rows)):
        hist = sorted(v for v in vol[i - 720:i] if v is not None)
        out[i] = vol[i] < hist[len(hist) // 2]
    return out


def simulate(rows: list[dict], w: float, capital: float = 100.0, rebalance: bool = True, calm: bool = False) -> dict:
    """Misma lógica que LiquidityStrategy.on_pool, con una lectura por hora. rebalance=False: nunca se recoloca.
    calm=True: dentro del fondo solo en calma (calm_flags); fuera se guardan las monedas tal cual."""
    def rng(p):
        return p / (1 + w), p * (1 + w)

    def mint(budget, eth_have, p, txs):
        pa, pb = rng(p)
        cost, swap = txs * GAS, 0.0
        for _ in range(3):
            L = liquidity_for_value(budget - cost - swap, p, pa, pb)
            x, _ = amounts(L, p, pa, pb)
            swap = abs(x - eth_have) * p * FEE_TIER
        return {"L": L, "pa": pa, "pb": pb, "fe": 0.0, "fu": 0.0}, cost + swap

    p0 = rows[0]["p"]
    pos, costs = mint(capital, 0.0, p0, 2)
    x0, y0 = amounts(pos["L"], p0, pos["pa"], pos["pb"])
    k = capital / (x0 * p0 + y0)
    hodl = (x0 * k, y0 * k)
    fees_usd, out_h, reb, hours_in = 0.0, 0, 0, 0
    series = []
    flags = calm_flags(rows) if calm else None
    held = None  # (eth, usdc) cuando se está fuera del fondo
    for idx, (a, b) in enumerate(zip(rows[:-1], rows[1:]), start=1):
        p = b["p"]
        if calm:
            if held is None and not flags[idx - 1]:  # sale: retira y se queda las monedas
                x, y = amounts(pos["L"], a["p"], pos["pa"], pos["pb"])
                held = (x + pos["fe"], y + pos["fu"] - 3 * GAS)
                costs += 3 * GAS
            elif held is not None and flags[idx - 1]:  # entra: rango nuevo centrado en el precio
                pos, c = mint(held[0] * a["p"] + held[1], held[0], a["p"], 3)
                costs += c
                reb += 1
                held = None
            if held is not None:
                series.append((held[0] * p + held[1], hodl[0] * p + hodl[1], p))
                continue
        in_a = pos["pa"] <= a["p"] <= pos["pb"]
        in_b = pos["pa"] <= p <= pos["pb"]
        if in_a and in_b:
            hours_in += 1
            fe, fu = fees_from_growth(pos["L"], (int(b["fg0"]) - int(a["fg0"])) % 2**256,
                                      (int(b["fg1"]) - int(a["fg1"])) % 2**256, DEC0, DEC1)
            pos["fe"] += fe
            pos["fu"] += fu
            fees_usd += fe * p + fu
        out_h = 0 if in_b else out_h + 1
        if rebalance and out_h >= 1 and not in_a and not in_b:  # ≥ 1 h fuera: recolocar
            x, y = amounts(pos["L"], p, pos["pa"], pos["pb"])
            value = (x + pos["fe"]) * p + y + pos["fu"]
            pos, c = mint(value, x + pos["fe"], p, 3)
            costs += c
            reb += 1
            out_h = 0
        x, y = amounts(pos["L"], p, pos["pa"], pos["pb"])
        series.append(((x + pos["fe"]) * p + y + pos["fu"], hodl[0] * p + hodl[1], p))
    return {"series": series, "fees": fees_usd, "costs": costs, "reb": reb, "in": hours_in / max(len(rows) - 1, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/lp_historia"))
    ap.add_argument("--dias", type=int, default=365)
    ap.add_argument("--hasta", default="2026-12-20", help="fecha final (UTC)")
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    from datetime import datetime, timezone
    end_ts = datetime.fromisoformat(a.hasta).replace(tzinfo=timezone.utc).timestamp()
    rows = fetch(a.cache, a.dias, end_ts)
    print(f"Horas leídas: {len(rows)} · ETH de {rows[0]['p']:.0f} a {rows[-1]['p']:.0f} USDC "
          f"(mín {min(r['p'] for r in rows):.0f}, máx {max(r['p'] for r in rows):.0f})")
    half = len(rows) // 2
    verdict = None
    for w in (0.10, 0.20, 0.30):
        print(f"\n== Rango ±{w:.0%}")
        for lab, part in (("año entero", rows), ("1.ª mitad", rows[:half + 1]), ("2.ª mitad", rows[half:])):
            s = simulate(part, w)
            lp, hodl, _ = s["series"][-1]
            days = (part[-1]["t"] - part[0]["t"]) / 86400
            print(f"  {lab}: LP {lp - 100:+.1f} % · HODL {hodl - 100:+.1f} % · LP − HODL {lp - hodl:+.1f} pp · "
                  f"comisiones {s['fees']:.1f} $ ({s['fees'] / 100 * 365 / days:.0%} anual) · costes {s['costs']:.2f} $ · "
                  f"recolocaciones {s['reb']} · en rango {s['in']:.0%}")
            if w == 0.20:
                verdict = (verdict if verdict is not None else True) and lp > hodl
    print(f"\nVeredicto (±20 %, el de lp_wide): {'PASA' if verdict else 'no pasa'}")
    print("\n== Idea lp-ancho-sin-recolocar (regla del 23-12)")
    for lab, w, kw in (("A) ±30 % sin recolocar", 0.30, {"rebalance": False}),
                       ("B) ±50 % sin recolocar", 0.50, {"rebalance": False}),
                       ("C) ±20 % solo en calma", 0.20, {"calm": True})):
        ok = True
        for plab, part in (("año entero", rows), ("1.ª mitad", rows[:half + 1]), ("2.ª mitad", rows[half:])):
            s = simulate(part, w, **kw)
            lp, hodl, _ = s["series"][-1]
            ok = ok and lp > hodl
            print(f"  {lab} · {plab}: LP − HODL {lp - hodl:+.1f} pp (LP {lp - 100:+.1f} %) · comisiones {s['fees']:.1f} $ · "
                  f"costes {s['costs']:.2f} $ · entradas/recolocaciones {s['reb']} · en rango {s['in']:.0%}")
        print(f"  {lab}: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
