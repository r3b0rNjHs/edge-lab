"""¿Hay sitio para microtransacciones en las X-Perps de OKX Europe? (idea mm-xperps, regla fijada el 18-12-2026)

Uso (VPS): .venv/bin/python research/xperp_spreads.py [--datos data]
Lee la tabla xperp_spread de la grabadora (cada 10 min, las X-Perps y el perpetuo global de la misma moneda). Usa
solo días completos. Una X-Perp «sirve» si tiene ≥ 0,5 M$/día de media y spread ≥ 12 pb (3× las dos comisiones de
maker, 0,02 %) en ≥ 30 % de las fotos. Pasa (se construye una versión en papel) si sirven ≥ 3 monedas con ≥ 5 días
completos. El cociente con el spread del perpetuo global (mediana X-Perp / mediana global) es solo informativo.
"""

from __future__ import annotations

import argparse
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

MIN_BP, MIN_SHARE, MIN_COINS, MIN_DAYS, MIN_VLM = 12.0, 0.30, 3, 5, 5e5


def load(datos: str) -> list[tuple]:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = []
    for f in sorted((Path(datos) / "market").glob("*.sqlite")):
        if f.stem >= today:
            continue  # el día de hoy no está completo
        c = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
        try:
            rows += [(f.stem, *r) for r in c.execute("SELECT ts, inst, venue, bid, ask, day_vlm FROM xperp_spread")]
        except sqlite3.OperationalError:
            pass  # día anterior al medidor
        c.close()
    return rows


def judge(rows: list[tuple]) -> dict:
    days = sorted({r[0] for r in rows})
    by = defaultdict(list)
    glob = defaultdict(list)
    for _, _, inst, venue, bid, ask, vlm in rows:
        if not (bid and ask and ask > bid):
            continue
        coin = inst.split("-")[0]
        bp = (ask - bid) / ((ask + bid) / 2) * 1e4
        (by if venue == "xperp" else glob)[coin].append((bp, vlm or 0.0))
    table = []
    for coin, xs in by.items():
        sp = sorted(x[0] for x in xs)
        share = sum(x >= MIN_BP for x in sp) / len(sp)
        vlm = sum(x[1] for x in xs) / len(xs)
        g = sorted(x[0] for x in glob.get(coin, []))
        med, gmed = sp[len(sp) // 2], (g[len(g) // 2] if g else None)
        table.append({"coin": coin, "fotos": len(sp), "mediana_pb": med, "parte_12pb": share, "vol_M": vlm / 1e6,
                      "global_pb": gmed, "cociente": (med / gmed) if gmed else None,
                      "sirve": share >= MIN_SHARE and vlm >= MIN_VLM})
    table.sort(key=lambda r: (-r["sirve"], -r["parte_12pb"] * r["vol_M"]))
    ok = [r["coin"] for r in table if r["sirve"]]
    return {"dias": days, "monedas": table, "sirven": ok,
            "pasa": len(days) >= MIN_DAYS and len(ok) >= MIN_COINS}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default="data")
    r = judge(load(ap.parse_args().datos))
    print(f"Días completos: {len(r['dias'])} ({', '.join(r['dias']) or '—'}) · X-Perps medidas: {len(r['monedas'])}")
    print(f"{'moneda':<12}{'fotos':>7}{'mediana pb':>12}{'≥ 12 pb':>9}{'vol M$':>9}{'global pb':>11}{'×global':>9}  sirve")
    for m in r["monedas"][:30]:
        g = f"{m['global_pb']:.1f}" if m["global_pb"] is not None else "—"
        q = f"{m['cociente']:.1f}" if m["cociente"] is not None else "—"
        print(f"{m['coin']:<12}{m['fotos']:>7}{m['mediana_pb']:>12.1f}{m['parte_12pb']:>9.0%}{m['vol_M']:>9.2f}"
              f"{g:>11}{q:>9}  {'sí' if m['sirve'] else ''}")
    print(f"\nSirven {len(r['sirven'])}: {', '.join(r['sirven']) or 'ninguna'}")
    print("Veredicto:", "PASA: construir microtransacciones en papel sobre X-Perps" if r["pasa"] else
          f"no pasa (hace falta ≥ {MIN_DAYS} días completos y ≥ {MIN_COINS} monedas que sirvan)")


if __name__ == "__main__":
    main()
