"""¿Hay sitio para microtransacciones en Hyperliquid? (idea mm-hyperliquid, regla fijada el 17-12-2026)

Uso (VPS): .venv/bin/python research/hl_mm_spreads.py [--datos data]
Lee la tabla hl_spread de la grabadora (cada 10 min, perpetuos de cripto con ≥ 1 M$/día). Usa solo días completos.
Una moneda «sirve» si tiene ≥ 1 M$/día de media y spread ≥ 9 pb (3× las dos comisiones de maker, 0,015 %) en ≥ 30 %
de las fotos. Pasa (se construye una versión en papel) si sirven ≥ 3 monedas con ≥ 5 días completos.
"""

from __future__ import annotations

import argparse
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

MIN_BP, MIN_SHARE, MIN_COINS, MIN_DAYS, MIN_VLM = 9.0, 0.30, 3, 5, 1e6


def load(datos: str) -> list[tuple]:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = []
    for f in sorted((Path(datos) / "market").glob("*.sqlite")):
        if f.stem >= today:
            continue  # el día de hoy no está completo
        c = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        try:
            rows += [(f.stem, *r) for r in c.execute("SELECT ts, coin, bid, ask, day_vlm FROM hl_spread")]
        except sqlite3.OperationalError:
            pass  # día anterior al medidor
        c.close()
    return rows


def judge(rows: list[tuple]) -> dict:
    days = sorted({r[0] for r in rows})
    by = defaultdict(list)
    for _, _, coin, bid, ask, vlm in rows:
        if bid and ask and ask > bid:
            by[coin].append(((ask - bid) / ((ask + bid) / 2) * 1e4, vlm or 0.0))
    table = []
    for coin, xs in by.items():
        sp = sorted(x[0] for x in xs)
        share = sum(x >= MIN_BP for x in sp) / len(sp)
        vlm = sum(x[1] for x in xs) / len(xs)
        table.append({"coin": coin, "fotos": len(sp), "mediana_pb": sp[len(sp) // 2], "parte_9pb": share,
                      "vol_M": vlm / 1e6, "sirve": share >= MIN_SHARE and vlm >= MIN_VLM})
    table.sort(key=lambda r: -r["parte_9pb"])
    ok = [r["coin"] for r in table if r["sirve"]]
    return {"dias": days, "monedas": table, "sirven": ok,
            "pasa": len(days) >= MIN_DAYS and len(ok) >= MIN_COINS}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default="data")
    r = judge(load(ap.parse_args().datos))
    print(f"Días completos: {len(r['dias'])} ({', '.join(r['dias']) or '—'}) · monedas medidas: {len(r['monedas'])}")
    print(f"{'moneda':<12}{'fotos':>7}{'mediana pb':>12}{'≥ 9 pb':>9}{'vol M$':>9}  sirve")
    for m in r["monedas"][:25]:
        print(f"{m['coin']:<12}{m['fotos']:>7}{m['mediana_pb']:>12.1f}{m['parte_9pb']:>9.0%}{m['vol_M']:>9.1f}  "
              f"{'sí' if m['sirve'] else ''}")
    print(f"\nSirven {len(r['sirven'])}: {', '.join(r['sirven']) or 'ninguna'}")
    print("Veredicto:", "PASA: construir microtransacciones en papel para Hyperliquid" if r["pasa"] else
          f"no pasa (hace falta ≥ {MIN_DAYS} días completos y ≥ {MIN_COINS} monedas que sirvan)")


if __name__ == "__main__":
    main()
