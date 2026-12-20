"""Freno de volatilidad para las microtransacciones (idea `mm-freno-volatilidad`, RESULTS §55).

Si en los N minutos anteriores a la entrada alguna vela de 1 min de OKX tuvo un rango (máximo/mínimo − 1) ≥ R, la
operación no se hace. Mismas operaciones que §54 (`research/mm_tope.py`); la regla está fijada en `research/ideas.json`
antes de ejecutar esto.

Uso (desde la raíz): python research/mm_freno.py ../edge-lab-backup/ledger/round_trips.sql
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_tope as T  # noqa: E402

RANGES = (0.02, 0.03, 0.05)
WINDOWS = (15, 30, 60)  # minutos


def hour_candles(inst: str, hour: int, store: dict) -> dict[int, tuple]:
    key = (inst, hour)
    if key not in store:
        store[key] = T.candles(inst, hour, hour + 3540)
    return store[key]


def max_range_before(t: dict, minutes: int, store: dict) -> float:
    start = (int(t["entry_ts"]) // 60) * 60      # minuto de entrada (no se incluye)
    worst = 0.0
    for k in range(start - minutes * 60, start, 60):
        v = hour_candles(t["inst"], (k // 3600) * 3600, store).get(k)
        if v:
            worst = max(worst, v[1] / v[2] - 1)
    return worst


def main() -> None:
    trips = T.load(sys.argv[1] if len(sys.argv) > 1 else "data/ledger.sqlite")
    store: dict = {}
    for i, t in enumerate(trips):
        t["rng"] = {n: max_range_before(t, n, store) for n in WINDOWS}
        if i % 200 == 0:
            print(f"  {i}/{len(trips)}", flush=True)
    cut = sorted(t["entry_ts"] for t in trips)[len(trips) // 2]
    halves = {1: [t for t in trips if t["entry_ts"] < cut], 2: [t for t in trips if t["entry_ts"] >= cut]}
    base = {m: sum(t["net_ret"] for t in halves[m]) for m in (1, 2)}
    print(f"{len(trips)} operaciones · corte {time.strftime('%d-%m %H:%M', time.gmtime(cut))} UTC · "
          f"real: mitad 1 {base[1] * 100:+.2f} %, mitad 2 {base[2] * 100:+.2f} %")

    grid = {}
    print(f"\n{'rango':>5} {'min':>4} | {'mitad 1':>8} {'evita':>6} | {'mitad 2':>8} {'evita':>6}")
    for r in RANGES:
        for n in WINDOWS:
            row = []
            for m in (1, 2):
                kept = [t for t in halves[m] if t["rng"][n] < r]
                skipped = [t for t in halves[m] if t["rng"][n] >= r]
                grid[(r, n, m)] = (sum(t["net_ret"] for t in kept), skipped)
                row.append(f"{grid[(r, n, m)][0] * 100:8.2f} {len(skipped):6d}")
            print(f"{r * 100:4.0f}% {n:4d} | {row[0]} | {row[1]}")

    def verdict(design, test):
        r, n = max(((r, n) for r in RANGES for n in WINDOWS), key=lambda k: grid[(k[0], k[1], design)][0])
        tot, skipped = grid[(r, n, test)]
        frac = len(skipped) / len(halves[test])
        top = min((t["net_ret"] for t in skipped), default=0.0)   # la evitada que más pesa (la más negativa)
        ok = {"mejora la suma": tot > base[test], "se salta < 30 %": frac < 0.30,
              "mejora sin la evitada que más pesa": tot + top > base[test]}
        print(f"\nElegida en la mitad {design}: rango {r * 100:.0f} % en {n} min → mitad {test}: {tot * 100:+.2f} % "
              f"frente a {base[test] * 100:+.2f} % real; evita {len(skipped)} ({frac:.0%}), "
              f"que sumaban {sum(t['net_ret'] for t in skipped) * 100:+.2f} %")
        for k, v in ok.items():
            print(f"  {'✅' if v else '❌'} {k}")
        return all(ok.values()), len(skipped), (r, n)

    a, n1, ch1 = verdict(1, 2)
    b, n2, ch2 = verdict(2, 1)
    print(f"\n{'PASA' if a and b else 'NO PASA'} la regla" + (" (indicio: < 30 evitadas)" if min(n1, n2) < 30 else ""))

    print("\nInformativo · la v10 en € (toda la copia), real y con el freno elegido en la mitad 1, solo y con stop 1 % · 1 h:")
    v10 = [t for t in trips if t["strategy"] == "market_maker_v10"]
    for t in v10:
        if t["exit_ts"] - t["entry_ts"] >= 120:
            t["c"] = T.candles(t["inst"], t["entry_ts"], t["exit_ts"])
    eur = lambda t, x: x * t["qty"] * t["entry_px"]  # noqa: E731
    r, n = ch1
    real = sum(eur(t, t["net_ret"]) for t in v10)
    fr = sum(eur(t, t["net_ret"]) for t in v10 if t["rng"][n] < r)
    both = sum(eur(t, T.counterfactual(t, t["c"], 0.01, 3600)[0] if "c" in t else t["net_ret"])
               for t in v10 if t["rng"][n] < r)
    print(f"  real {real:+.2f} € · con freno {fr:+.2f} € · con freno y stop 1 % · 1 h {both:+.2f} €")
    print("  por día (real → con freno):")
    days = sorted({t["day"] for t in v10})
    for dd in days:
        ts = [t for t in v10 if t["day"] == dd]
        print(f"    {dd}: {sum(eur(t, t['net_ret']) for t in ts):+6.2f} → "
              f"{sum(eur(t, t['net_ret']) for t in ts if t['rng'][n] < r):+6.2f} €")


if __name__ == "__main__":
    main()
