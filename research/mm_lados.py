"""¿Las microtransacciones pierden por el lado comprador? (idea mm-solo-cortos, regla fijada el 23-12-2026)

Uso:  python research/mm_lados.py LEDGER.sqlite   (copia del laboratorio; operaciones reales, sin simular)
"""
from __future__ import annotations

import sqlite3
import sys

SPLIT = 1797681600  # 19-12-2026 12:00 UTC
SKIP = {"market_maker_v10", "market_maker_v10_spot", "market_maker"}


def main() -> None:
    c = sqlite3.connect(sys.argv[1])
    vs = [s for (s, n) in c.execute("select strategy, count(*) from round_trips where strategy like 'market_maker%' "
                                    "group by 1") if n >= 300 and s not in SKIP]
    wins, tot = 0, {0: 0.0, 1: 0.0}
    print(f"{'versión':24s} {'mitad':6s} {'largos $':>9s} {'n':>4s} {'cortos $':>9s} {'n':>4s}")
    for s in sorted(vs):
        both = True
        for h, cond in ((0, "entry_ts < ?"), (1, "entry_ts >= ?")):
            r = {side: c.execute(f"select coalesce(sum(net_ret*qty*entry_px),0), count(*) from round_trips where strategy=? "
                                 f"and note like ? and {cond}", (s, side + "%", SPLIT)).fetchone() for side in ("long", "short")}
            print(f"{s:24s} {h + 1:5d}ª {r['long'][0]:+9.2f} {r['long'][1]:4d} {r['short'][0]:+9.2f} {r['short'][1]:4d}")
            both = both and r["short"][1] > 0 and r["short"][0] > r["long"][0]
            tot[h] += r["short"][0]
        wins += both
    need = -(-2 * len(vs) // 3)
    print(f"\nVersiones donde los cortos suman más en las dos mitades: {wins}/{len(vs)} (hace falta {need})")
    print(f"Solo cortos, todas juntas: mitad 1 {tot[0]:+.2f} $ · mitad 2 {tot[1]:+.2f} $")
    print(f"Veredicto: {'PASA' if wins >= need and tot[0] > 0 and tot[1] > 0 else 'no pasa'}")


if __name__ == "__main__":
    main()
