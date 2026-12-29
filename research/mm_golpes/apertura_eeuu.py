"""mm-apertura-eeuu (29-12-2026): ¿pierden las micro al abrir Nueva York en los perpetuos de acciones? Primera pasada.

Uso:  python research/mm_golpes/apertura_eeuu.py SPECS.json T1.pkl T2.pkl ...   (pkl de fase_b, por tramo)

Quita las operaciones que entran en un perpetuo de acciones (instCategory 3) entre la apertura y 15 min después
(13:30 UTC con horario de verano de EE. UU., 14:30 sin él). Cuenta lo que se deja de ganar y lo que se evita.
"""
import json
import pickle
import sys
from datetime import datetime, timezone

WINDOW = 15 * 60


def us_dst(d) -> bool:  # horario de verano de EE. UU.: del 2.º domingo de marzo al 1.er domingo de noviembre
    def nth_sunday(y, m, n):
        from datetime import date, timedelta
        x = date(y, m, 1)
        x += timedelta(days=(6 - x.weekday()) % 7)
        return x + timedelta(weeks=n - 1)
    return nth_sunday(d.year, 3, 2) <= d.date() < nth_sunday(d.year, 11, 1)


def at_open(ts: float) -> bool:
    d = datetime.fromtimestamp(ts, timezone.utc)
    if d.weekday() >= 5:
        return False
    o = d.replace(hour=13 if us_dst(d) else 14, minute=30, second=0, microsecond=0).timestamp()
    return o <= ts < o + WINDOW


def main() -> None:
    specs = json.load(open(sys.argv[1]))
    stocks = {x["instId"] for x in specs["data"] if x.get("instCategory") == "3"}
    tot = [0.0, 0.0, 0, 0]
    for p in sys.argv[2:]:
        _, out, _, _ = pickle.load(open(p, "rb"))
        trades = [t for ph in out.values() for t in ph]
        stk = [t for t in trades if t[4] in stocks]
        hit = [t for t in stk if at_open(t[0])]
        pnl = sum(t[5] for t in hit)
        lost = [t for t in hit if t[5] < 0]
        print(f"{p.split('/')[-1]}: {len(trades)} operaciones, {len(stk)} en acciones, {len(hit)} al abrir NY · "
              f"suman {pnl:+.2f} $ · con pérdida {len(lost)} ({sum(t[5] for t in lost):+.2f} $) · "
              f"quitarlas {'MEJORA' if pnl < 0 else 'empeora'} {(-pnl):+.2f} $")
        tot[0] += pnl; tot[2] += len(hit); tot[3] += pnl < 0
        for t in sorted(hit, key=lambda t: t[5])[:3]:
            print(f"    {datetime.fromtimestamp(t[0], timezone.utc):%d-%m %H:%M} {t[4]} {t[5]:+.2f} $ ({t[3]})")
    print(f"TOTAL: {tot[2]} operaciones al abrir NY, suman {tot[0]:+.2f} $; quitarlas mejora en {tot[3]} de {len(sys.argv) - 2} tramos")


if __name__ == "__main__":
    main()
