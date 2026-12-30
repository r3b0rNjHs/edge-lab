"""¿Cabe el lote de las micro en el libro? Profundidad de los 5 mejores niveles en dólares (tarea del ROADMAP, 30-12-2026).

Sale del ensayo del 30-12 (§184): en la cuenta de prueba, vender 1.000.000 DOGE a mercado bajó el precio un 7 % de media. Antes de pasar de
35 $ por orden o de usar apalancamiento hay que saber cuánto hay en el libro de las monedas que eligen las micro.

Con la grabadora (book5_1s: tamaño total de los 5 mejores niveles de cada lado, cada segundo; bbo_1s: mejor precio y su tamaño), por
moneda: profundidad mediana y del 10 % peor de los segundos, en dólares, del lado contra el que se cerraría (comprador para vender un largo,
vendedor para cerrar un corto). Y lo mismo solo en los segundos «agitados» (el precio se movió ≥ 2 % en el minuto anterior), que es cuando
salta un stop. Una orden a mercado que no pasa de lo que hay en los 5 niveles se come como mucho esos 5 niveles; la que pasa, más.

Uso:  python research/profundidad_libro.py instrumentos_swap.json grabadora_dia.sqlite [...]
(instrumentos_swap.json = GET https://www.okx.com/api/v5/public/instruments?instType=SWAP; la grabadora viene de edge-lab-backup, en .xz)
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import defaultdict

import numpy as np

SIZES = (30, 100, 300, 1000)


def main(spec_path: str, dbs: list[str]) -> None:
    ct = {i["instId"]: float(i["ctVal"]) for i in json.load(open(spec_path))["data"]}
    depth: dict = defaultdict(lambda: {"bid": [], "ask": [], "bid_agit": [], "ask_agit": [], "top_bid": [], "top_ask": []})
    for db in dbs:
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = c.execute("SELECT b.inst, b.ts, b.bid, b.ask, b.bid_sz, b.ask_sz, k.bid5_sz, k.ask5_sz FROM book5_1s k "
                         "JOIN bbo_1s b ON b.inst = k.inst AND b.ts = k.ts ORDER BY b.inst, b.ts").fetchall()
        c.close()
        last: dict = {}
        for inst, ts, bid, ask, bsz, asz, b5, a5 in rows:
            v = ct.get(inst)
            if not v or not bid or not ask:
                continue
            mid = (bid + ask) / 2
            hist = last.setdefault(inst, [])
            hist.append((ts, mid))
            while hist and hist[0][0] < ts - 60:
                hist.pop(0)
            agit = max(m for _, m in hist) / min(m for _, m in hist) - 1 >= 0.02
            d = depth[inst]
            d["bid"].append(b5 * v * mid)
            d["ask"].append(a5 * v * mid)
            d["top_bid"].append(bsz * v * bid)
            d["top_ask"].append(asz * v * ask)
            if agit:
                d["bid_agit"].append(b5 * v * mid)
                d["ask_agit"].append(a5 * v * mid)
    print(f"{len(depth)} monedas · días: {', '.join(x.rsplit('/', 1)[-1] for x in dbs)}\n")
    print(f"{'moneda':22} {'s':>7} {'5 niv. med':>10} {'5 niv. p10':>10} {'agit. p10':>9} {'s agit.':>7} {'mejor p10':>9}  "
          + "  ".join(f"<{x}$" for x in SIZES))
    allp = defaultdict(list)
    for inst, d in sorted(depth.items(), key=lambda kv: -len(kv[1]["bid"])):
        both = np.minimum(np.array(d["bid"]), np.array(d["ask"]))  # el lado más fino de cada segundo
        top = np.minimum(np.array(d["top_bid"]), np.array(d["top_ask"]))
        ag = np.minimum(np.array(d["bid_agit"]), np.array(d["ask_agit"])) if d["bid_agit"] else np.array([])
        share = [float((both < x).mean()) for x in SIZES]
        for x, sh in zip(SIZES, share):
            allp[x].append(sh)
        print(f"{inst:22} {len(both):7d} {np.median(both):10,.0f} {np.percentile(both, 10):10,.0f} "
              f"{(np.percentile(ag, 10) if len(ag) else float('nan')):9,.0f} {len(ag):7d} {np.percentile(top, 10):9,.0f}  "
              + "  ".join(f"{sh:5.1%}" for sh in share))
    print("\nMediana entre monedas del % de segundos en que el lado más fino de los 5 niveles no llega a: "
          + " · ".join(f"{x} $ → {np.median(v):.1%}" for x, v in allp.items()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
