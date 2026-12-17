"""Recolector: lo que el contenedor del investigador no puede descargar, lo baja el VPS y lo deja en la copia.

Uso (VPS):
    .venv/bin/python research/recolectar.py bybit-anuncios ~/edge-lab-backup/externos
Después, subir la copia (o esperar a la copia de las 04:20 UTC, que hace `git add -A`).

- `bybit-anuncios`: todo el historial de la sección «New Listings» de Bybit (su API está bloqueada en el contenedor y
  no hay archivo público). Escribe bybit_anuncios.jsonl (una línea por anuncio, ordenadas por fecha) y lo reescribe
  entero en cada pasada (unos cientos de KB): git solo guarda lo nuevo.
El investigador lo lee con `research/externos.py` (`bybit_announcements`).
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import httpx

BYBIT = "https://api.bybit.com/v5/announcements/index"


def bybit_anuncios(out: Path, max_pages: int = 500) -> int:
    seen: dict[str, dict] = {}
    with httpx.Client(timeout=30, headers={"User-Agent": "Mozilla/5.0"}) as c:
        for page in range(1, max_pages + 1):
            r = c.get(BYBIT, params={"locale": "en-US", "type": "new_crypto", "page": page, "limit": 50})
            r.raise_for_status()
            d = r.json()
            if d.get("retCode") not in (0, None):
                raise SystemExit(f"Bybit respondió {d.get('retCode')}: {d.get('retMsg')}")
            items = (d.get("result") or {}).get("list") or []
            if not items:
                break
            for a in items:
                t = int(a.get("publishTime") or a.get("dateTimestamp") or 0)
                seen[f"{t}|{a.get('title', '')}"] = {
                    "t": t, "title": a.get("title", ""), "tags": a.get("tags") or [],
                    "start": a.get("startDateTimestamp"), "url": a.get("url")}
            print(f"  página {page}: {len(items)} anuncios (total {len(seen)})", flush=True)
            total = (d.get("result") or {}).get("total")
            if total and len(seen) >= int(total):
                break
            time.sleep(0.5)
    rows = sorted(seen.values(), key=lambda x: x["t"])
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "bybit_anuncios.jsonl", "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return len(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=["bybit-anuncios"])
    ap.add_argument("destino", type=Path)
    a = ap.parse_args()
    n = bybit_anuncios(a.destino)
    first = last = None
    with open(a.destino / "bybit_anuncios.jsonl", encoding="utf-8") as f:
        lines = f.readlines()
    if lines:
        first, last = json.loads(lines[0])["t"], json.loads(lines[-1])["t"]
    fmt = lambda t: time.strftime("%d-%m-%Y", time.gmtime(t / 1000)) if t else "—"  # noqa: E731
    print(f"Hecho: {n} anuncios, del {fmt(first)} al {fmt(last)} → {a.destino / 'bybit_anuncios.jsonl'}")


if __name__ == "__main__":
    main()
