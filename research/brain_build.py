"""Llena la memoria del cerebro con lo que ya se puede reconstruir (docs/cerebro.md, fase 1).

Uso (en el VPS, desde ~/edge-lab):
    .venv/bin/python research/brain_build.py grabadora [--cada 60] [--datos data]
    .venv/bin/python research/brain_build.py historial [--dias 30] [--monedas TRUTH,JELLYJELLY,...] [--datos data]
    .venv/bin/python -m edge_lab cerebro           # qué hay en la memoria

- grabadora: cada N s, en cada moneda grabada con spread ≥ 0,14 % (como research/mm_book.py), una oportunidad de
  compra y otra de venta con TODAS las variables (libro, operaciones, liquidaciones, velas, contexto), calculadas con
  el mismo código que en vivo, y su resultado con las reglas de la v4 (solo se ejecuta si alguien atraviesa el precio:
  incluye la selección adversa).
- historial: velas de 1 min de OKX (caché en data/regime_cache), oportunidades cada 5 min cuando la moneda mueve
  ≥ 5 M$ en 24 h (como research/mm_regime.py), solo variables de velas y contexto, resultado con las reglas de la v4
  dando la orden por ejecutada (optimista: es el «conocimiento previo» de los caminos del precio).
Repetir no duplica (una fila por fuente, moneda, lado y segundo).
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research"))

from edge_lab.brain import features as F  # noqa: E402
from edge_lab.brain.data import instruments, load_micro  # noqa: E402
from edge_lab.brain.label import MAX_HOLD, simulate_bars, simulate_micro  # noqa: E402
from edge_lab.brain.memory import Memory, load_context  # noqa: E402

MIN_SPREAD_BP = 14.0
SKIP = ("BTC-", "ETH-", "KRAKEN:", "BITVAVO:", "xyz:", "HL:")
HIST_SPREAD = 0.0014
HIST_STEP_MIN = 5
MIN_VOL_USD = 5e6
BTC = "BTC-USDT-SWAP"


def all_bars(m: F.Micro) -> F.Bars:
    if not len(m.b_ts):
        return F.Bars(*(np.zeros(0),) * 6)
    t_end = int(m.b_ts[-1]) + 61
    minutes = int((t_end - int(m.b_ts[0])) // 60) + 2
    return F.bars_from_micro(m, t_end, minutes)


def from_recorder(datos: Path, every: int, mem: Memory) -> None:
    market = datos / "market"
    ctx = load_context(datos / "news.sqlite", datos / "ledger.sqlite")
    btc = all_bars(load_micro(market, BTC))
    insts = [i for i in instruments(market) if not i.startswith(SKIP) and i.endswith("-SWAP")]
    print(f"Monedas grabadas: {len(insts)}")
    for inst in insts:
        m = load_micro(market, inst)
        if len(m.b_ts) < 3600:
            continue
        bars = all_bars(m)
        rows, n_fill, n_try = [], 0, 0
        start = int(m.b_ts[0]) + F.MICRO_LOOKBACK
        stop = int(m.b_ts[-1]) - MAX_HOLD - 120
        for t1 in range(start - start % every + every, stop, every):
            mf = F.micro_features(m, t1)
            if mf is None or mf["spread_bp"] < MIN_SPREAD_BP:
                continue
            for side in (1, -1):
                f = F.snapshot(t1, inst, side, bars, btc, m, ctx)
                if f is None:
                    continue
                n_try += 1
                out = simulate_micro(m, t1, side, f["_bid"], f["_ask"])
                if out is None:
                    continue
                n_fill += out["filled"] == 1
                rows.append((t1, inst, side, "grabadora", "market_maker_v4", F.VERSION, f, out))
        mem.add_many(rows)
        print(f"  {inst}: {n_try} oportunidades · {n_fill} ejecutadas")


def from_history(datos: Path, days: int, coins: list[str], mem: Memory) -> None:
    import mm_regime as R

    cache = datos / "regime_cache"
    ctx = load_context(datos / "news.sqlite", datos / "ledger.sqlite")

    def bars_of(inst):
        t = time.time()
        print(f"  {inst}: descargando velas (o leyendo la caché)…")
        c = R.fetch(inst, days, cache)
        print(f"  {inst}: {len(c)} velas en {time.time() - t:.0f} s; calculando…")
        ts = c.index.to_numpy(dtype=float)
        return F.Bars(ts, *(c[k].to_numpy(dtype=float) for k in ("o", "h", "l", "c", "usd"))), c

    btc, _ = bars_of(BTC)
    for coin in coins:
        inst = f"{coin}-USDT-SWAP"
        try:
            b, c = bars_of(inst)
        except SystemExit as e:
            print(f"  {inst}: {e}")
            continue
        if len(b.ts) < 3000:
            print(f"  {inst}: pocas velas ({len(b.ts)})")
            continue
        vol24 = c["usd"].rolling(1440, min_periods=1000).sum().to_numpy()
        rows, n_big = [], 0
        for i in range(1440, len(b.ts), HIST_STEP_MIN):
            if not vol24[i] >= MIN_VOL_USD or b.ts[i] - b.ts[i - 60] != 3600:  # sin huecos en la última hora
                continue
            t1 = int(b.ts[i]) + 60  # al cierre de la vela i
            for side in (1, -1):
                out = simulate_bars(b, i, side, HIST_SPREAD)
                if out is None:
                    continue
                f = F.snapshot(t1, inst, side, b, btc, None, ctx, spread=HIST_SPREAD)
                f["_bid"] = f["_ask"] = float(b.c[i])
                n_big += out["big"]
                rows.append((t1, inst, side, "historial", "market_maker_v4", F.VERSION, f, out))
        mem.add_many(rows)
        print(f"  {inst}: {len(rows)} oportunidades · {n_big} pérdidas grandes")


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)  # que cada línea salga en cuanto se escribe (también con sudo o nohup)
    ap = argparse.ArgumentParser()
    ap.add_argument("fuente", choices=["grabadora", "historial"])
    ap.add_argument("--datos", default="data")
    ap.add_argument("--cada", type=int, default=60)
    ap.add_argument("--dias", type=int, default=30)
    ap.add_argument("--monedas", default="TRUTH,JELLYJELLY,O,ACT,CAP,RAVE,STRN,PI,WLD,GRVT")
    a = ap.parse_args()
    datos = Path(a.datos)
    mem = Memory(datos / "brain" / "memory.sqlite")
    t = time.time()
    if a.fuente == "grabadora":
        from_recorder(datos, a.cada, mem)
    else:
        from_history(datos, a.dias, [x.strip() for x in a.monedas.split(",") if x.strip()], mem)
    print(f"Hecho en {time.time() - t:.0f} s")
    for r in mem.counts():
        print(f"  {r['src']:<13} {r['n']:>7} oportunidades · {r['filled'] or 0} ejecutadas · {r['big'] or 0} grandes")
    mem.close()


if __name__ == "__main__":
    main()
