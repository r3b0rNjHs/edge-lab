"""¿Cuánto libro de órdenes hay grabado de las monedas del escáner? (para la prueba del cerebro del 22-12)

Uso (VPS): .venv/bin/python research/recorder_coverage.py [--datos data]
Por día: tamaño del archivo y horas de libro (segundos con fila en bbo_1s / 3600) de cada moneda, separando las fijas
(BTC, ETH, Kraken, Bitvavo, Hyperliquid) de las que elige el escáner. Al final, cuántas oportunidades podría construir
brain_build.py grabadora con lo que hay (spread ≥ 14 pb, una cada 60 s).
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

FIXED = ("BTC-", "ETH-", "KRAKEN:", "BITVAVO:", "xyz:", "HL:")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default="data")
    a = ap.parse_args()
    files = sorted((Path(a.datos) / "market").glob("*.sqlite"))
    if not files:
        raise SystemExit("No hay archivos de la grabadora en data/market")
    tot_h, tot_opp = 0.0, 0
    for f in files:
        c = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        rows = c.execute("SELECT inst, COUNT(DISTINCT ts), SUM((ask-bid)/((ask+bid)/2) >= 0.0014) FROM bbo_1s "
                         "GROUP BY inst ORDER BY 2 DESC").fetchall()
        c.close()
        scan = [(i, n, w or 0) for i, n, w in rows if not i.startswith(FIXED)]
        fixed = [(i, n) for i, n, _ in rows if i.startswith(FIXED)]
        h = sum(n for _, n, _ in scan) / 3600
        opp = sum(w for _, _, w in scan) // 60
        tot_h += h
        tot_opp += opp
        print(f"\n{f.stem} · {f.stat().st_size / 1e6:.0f} MB · fijas {len(fixed)} · escáner {len(scan)} monedas, "
              f"{h:.1f} h de libro · ~{opp} oportunidades con spread ≥ 14 pb")
        for i, n, w in scan[:12]:
            print(f"    {i:<24} {n / 3600:5.1f} h   con spread ≥ 14 pb {w / 3600:5.1f} h")
    print(f"\nTotal monedas del escáner: {tot_h:.1f} h de libro · ~{tot_opp} oportunidades (una por minuto con spread "
          f"≥ 14 pb). Referencia: el historial tiene 57.666 y la regla del cerebro pide ≥ 4 bloques de 5 días.")


if __name__ == "__main__":
    main()
