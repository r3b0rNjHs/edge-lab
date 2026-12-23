"""LP en pares que se mueven juntos (idea lp-par-correlado, regla fijada el 23-12-2026).

Uso:  python research/lp_pares.py [--cache carpeta]

Reutiliza la lectura y la simulación de research/lp_historia.py (§81) con otro fondo: el valor se mide en la moneda 1
del fondo (WETH o la del par) y el gas se pone como el 0,1 % del capital por transacción (0,10 $ sobre 100 $).
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lp_historia as H  # noqa: E402

POOLS = (
    ("wstETH/WETH 0,01 %", "0x20e068d76f9e90b90604500b84c7e19dcb923e7e"),
    ("cbETH/WETH 0,01 %", "0xa9dafa443a02fbc907cb0093276b3e6f4ef02a46"),
)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/lp_pares"))
    ap.add_argument("--hasta", default="2026-12-20")
    a = ap.parse_args()
    end_ts = datetime.fromisoformat(a.hasta).replace(tzinfo=timezone.utc).timestamp()
    H.GAS, H.FEE_TIER, H.DEC0, H.DEC1 = 0.10, 0.0001, 18, 18
    for name, pool in POOLS:
        H.POOL = pool
        cache = a.cache / pool[:10]
        cache.mkdir(parents=True, exist_ok=True)
        rows = H.fetch(cache, 365, end_ts)
        ps = [r["p"] for r in rows]
        print(f"\n######## {name}: {len(rows)} horas · precio de {ps[0]:.5f} a {ps[-1]:.5f} (mín {min(ps):.5f}, máx {max(ps):.5f})")
        half = len(rows) // 2
        for w in (0.005, 0.01, 0.02):
            ok = True
            for lab, part in (("año entero", rows), ("1.ª mitad", rows[:half + 1]), ("2.ª mitad", rows[half:])):
                s = H.simulate(part, w)
                lp, hodl, _ = s["series"][-1]
                days = (part[-1]["t"] - part[0]["t"]) / 86400
                ok = ok and lp > hodl
                print(f"  ±{w:.1%} · {lab}: LP − HODL {lp - hodl:+.2f} pp ({(lp - hodl) * 365 / days:+.1f} % anual) · "
                      f"comisiones {s['fees']:.2f} ({s['fees'] * 365 / days:.1f} % anual) · costes {s['costs']:.2f} · "
                      f"recolocaciones {s['reb']} · en rango {s['in']:.0%}")
            print(f"  ±{w:.1%}: {'PASA' if ok else 'no pasa'}{'  ← el de la regla' if w == 0.01 else ''}")


if __name__ == "__main__":
    main()
