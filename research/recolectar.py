"""Recolector: lo que el contenedor del investigador no puede descargar, lo baja el VPS y lo deja en la copia.

Uso (VPS):
    .venv/bin/python research/recolectar.py bybit-anuncios ~/edge-lab-backup/externos
Después, subir la copia (o esperar a la copia de las 04:20 UTC, que hace `git add -A`).

- `upbit-avisos`: avisos de operaciones de Upbit (altas de monedas en wones, BTC y USDT; su web está tras
  Cloudflare para el contenedor). Escribe upbit_avisos.jsonl.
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
UPBIT = "https://api-manager.upbit.com/api/v1/announcements"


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


def upbit_anuncios(out: Path, max_pages: int = 400) -> int:
    """Avisos de la categoría «거래» (operaciones) de Upbit: ahí están las altas de monedas («디지털 자산 추가»).
    Se guardan todos tal cual (id, título, fechas): el filtro de listados se hace al leerlos."""
    seen: dict[str, dict] = {}
    old = out / "upbit_avisos.jsonl"
    if old.exists():  # lo ya descargado se conserva: cada pasada solo añade
        for line in old.read_text(encoding="utf-8").splitlines():
            if line.strip():
                x = json.loads(line)
                seen[str(x.get("id"))] = x
    known = len(seen)
    with httpx.Client(timeout=30, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}) as c:
        for page in range(1, max_pages + 1):
            for wait in (5, 15, 30, 60, 120, 0):  # Upbit limita el ritmo (429): esperar y reintentar
                r = c.get(UPBIT, params={"os": "web", "page": page, "per_page": 20, "category": "trade"})
                if r.status_code != 429 or not wait:
                    break
                wait = max(wait, int(r.headers.get("Retry-After") or 0))
                print(f"  Upbit pide esperar: {wait} s", flush=True)
                time.sleep(wait)
            if r.status_code == 429:
                print(f"  Upbit sigue limitando en la página {page}: se guarda lo que hay", flush=True)
                break
            r.raise_for_status()
            d = r.json()
            data = d.get("data") or {}
            items = data.get("notices") or data.get("list") or []
            if page == 1 and not items:
                raise SystemExit(f"Upbit: respuesta inesperada: {str(d)[:300]}")
            if not items:
                break
            new = sum(str(a.get("id")) not in seen for a in items)
            for a in items:
                seen[str(a.get("id"))] = {"id": a.get("id"), "title": a.get("title", ""),
                                          "listed_at": a.get("listed_at"), "first_listed_at": a.get("first_listed_at"),
                                          "category": a.get("category")}
            print(f"  página {page}: {len(items)} avisos (total {len(seen)})", flush=True)
            if known and not new:
                break  # ya teníamos esta página y las anteriores: la pasada diaria acaba aquí
            if page % 10 == 0:
                _save_upbit(out, seen)
            if data.get("total_pages") and page >= int(data["total_pages"]):
                break
            time.sleep(2.0)
    return _save_upbit(out, seen)


def _save_upbit(out: Path, seen: dict) -> int:
    rows = sorted(seen.values(), key=lambda x: str(x.get("first_listed_at") or x.get("listed_at") or ""))
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "upbit_avisos.jsonl", "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return len(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=["bybit-anuncios", "upbit-avisos"])
    ap.add_argument("destino", type=Path)
    a = ap.parse_args()
    if a.que == "upbit-avisos":
        n = upbit_anuncios(a.destino)
        lines = (a.destino / "upbit_avisos.jsonl").read_text(encoding="utf-8").splitlines()
        f0 = json.loads(lines[0]) if lines else {}
        f1 = json.loads(lines[-1]) if lines else {}
        print(f"Hecho: {n} avisos, del {f0.get('first_listed_at') or f0.get('listed_at')} al "
              f"{f1.get('first_listed_at') or f1.get('listed_at')} → {a.destino / 'upbit_avisos.jsonl'}")
        return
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
