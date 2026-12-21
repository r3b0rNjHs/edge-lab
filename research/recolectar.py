"""Recolector: lo que el contenedor del investigador no puede descargar, lo baja el VPS y lo deja en la copia.

Uso (VPS):
    .venv/bin/python research/recolectar.py bybit-anuncios ~/edge-lab-backup/externos
Después, subir la copia (o esperar a la copia de las 04:20 UTC, que hace `git add -A`).

- `upbit-avisos`: avisos de operaciones de Upbit (altas de monedas en wones, BTC y USDT; su web está tras
  Cloudflare para el contenedor). Escribe upbit_avisos.jsonl.
- `bybit-anuncios`: todo el historial de la sección «New Listings» de Bybit (su API está bloqueada en el contenedor y
  no hay archivo público). Escribe bybit_anuncios.jsonl (una línea por anuncio, ordenadas por fecha) y lo reescribe
  entero en cada pasada (unos cientos de KB): git solo guarda lo nuevo.
- `dukascopy-fx`: velas horarias (BID) de EURUSD, USDJPY y GBPUSD desde 2004 (Dukascopy no responde al contenedor).
  Escribe fx/<PAR>_<AÑO>.csv (hora UTC, apertura, máximo, mínimo, cierre, volumen) y fx/estado.json con los meses
  ya bajados: cada pasada solo pide los meses que faltan (el mes en curso no existe hasta que acaba).
- `gdelt-tono`: tono medio diario y número de artículos de la prensa en inglés sobre «bitcoin OR cryptocurrency»
  desde 2017-06 (API de GDELT; desde el contenedor responde que se pase de cinco en cinco segundos aunque se espere).
  Escribe gdelt_tono.csv (dia, tono, articulos); cada pasada pide solo los días que faltan y para en cuanto
  GDELT bloquea (la copia de cada noche lo vuelve a lanzar, así los huecos se rellenan solos).
- `bls-fechas`: fechas de publicación del IPC (cpi) y del empleo (empsit) de EE. UU. desde el archivo de BLS (cada
  publicación lleva su fecha en el nombre del archivo; bls.gov da 403 al contenedor). Escribe bls_fechas.csv (tipo, día).
- `fred-fechas`: las mismas fechas (IPC = release 10, empleo = release 50; y desde el 21-12 PCE = 54, IPP = 46) desde la API oficial de FRED, para cuando
  bls.gov da 403 también al VPS. Necesita una clave gratuita de FRED en el .env: EDGE_FRED_API_KEY. Escribe bls_fechas.csv.
El investigador lo lee con `research/externos.py` (`bybit_announcements`, `fx_hourly`).
"""

from __future__ import annotations

import argparse
import json
import lzma
import struct
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

BYBIT = "https://api.bybit.com/v5/announcements/index"
UPBIT = "https://api-manager.upbit.com/api/v1/announcements"
DUKASCOPY = "https://datafeed.dukascopy.com/datafeed/{pair}/{y}/{m:02d}/BID_candles_hour_1.bi5"  # mes desde 0
FX_PAIRS = ("EURUSD", "USDJPY", "GBPUSD")
FX_START = 2004


def decode_candles(raw: bytes, base: float, point: float) -> list[tuple]:
    """Velas de Dukascopy (.bi5 = LZMA): registros de 24 bytes big-endian: segundos desde `base`, apertura,
    cierre, mínimo, máximo (enteros en puntos) y volumen (float)."""
    if not raw:
        return []
    data = lzma.decompress(raw)
    out = []
    for i in range(0, len(data) - 23, 24):
        t, o, c, lo, hi, v = struct.unpack(">5if", data[i:i + 24])
        out.append((int(base + t), o * point, hi * point, lo * point, c * point, round(v, 2)))
    return out


def dukascopy_fx(out: Path, pairs=FX_PAIRS, pause: float = 1.0, get=None, budget_s: float = 2400,
                 max_fail: int = 6) -> int:
    """Baja los meses que faltan y guarda tras cada mes (se puede cortar y reanudar). Para tras `budget_s`
    segundos o tras `max_fail` meses fallidos seguidos (Dukascopy limitando): la copia de la noche sigue."""
    out = out / "fx"
    out.mkdir(parents=True, exist_ok=True)
    st_path = out / "estado.json"
    st = json.loads(st_path.read_text()) if st_path.exists() else {}
    now = datetime.now(timezone.utc)
    client = None
    if get is None:
        client = httpx.Client(timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        get = client.get
    t0, new, fails = time.monotonic(), 0, 0
    try:
        for pair in pairs:
            point = 1e-3 if pair.endswith("JPY") else 1e-5
            done = set(st.get(pair, []))
            for y in range(FX_START, now.year + 1):
                todo = [m for m in range(12) if (y, m) < (now.year, now.month - 1) and f"{y}-{m:02d}" not in done]
                if not todo:
                    continue
                path = out / f"{pair}_{y}.csv"
                rows = ([tuple(float(x) for x in ln.split(",")) for ln in path.read_text().splitlines()[1:]]
                        if path.exists() else [])
                for m in todo:
                    if time.monotonic() - t0 > budget_s:
                        print(f"  tiempo agotado: {new} meses nuevos en esta pasada; sigue en la próxima", flush=True)
                        return new
                    r, why = None, ""
                    for k in range(3):
                        try:
                            r = get(DUKASCOPY.format(pair=pair, y=y, m=m))
                            why = str(r.status_code)
                            if r.status_code in (200, 404):
                                break
                        except httpx.HTTPError as e:
                            r, why = None, type(e).__name__
                        time.sleep(5 * (k + 1))
                    if r is None or r.status_code != 200:  # un 404 tampoco cuenta: se reintenta en la próxima pasada
                        fails += 1
                        print(f"  {pair} {y}-{m + 1:02d}: {why}; se reintentará", flush=True)
                        if fails >= max_fail:
                            print(f"  {fails} fallos seguidos: Dukascopy no responde; sigue en la próxima pasada", flush=True)
                            return new
                        continue
                    fails = 0
                    base = datetime(y, m + 1, 1, tzinfo=timezone.utc).timestamp()
                    got = decode_candles(r.content, base, point)
                    if got and not new:
                        print(f"  primera vela {pair}: {datetime.fromtimestamp(got[0][0], timezone.utc):%Y-%m-%d %H:%M} "
                              f"apertura {got[0][1]:.5g} cierre {got[0][4]:.5g}", flush=True)
                    rows = sorted({int(x[0]): x for x in rows + got}.values())
                    done.add(f"{y}-{m:02d}")
                    new += 1
                    path.write_text("t,open,high,low,close,volume\n" + "".join(
                        f"{int(x[0])},{x[1]:.6g},{x[2]:.6g},{x[3]:.6g},{x[4]:.6g},{x[5]:g}\n" for x in rows))
                    st[pair] = sorted(done)
                    st_path.write_text(json.dumps(st))
                    print(f"  {pair} {y}-{m + 1:02d}: {len(got)} velas ({time.monotonic() - t0:.0f} s)", flush=True)
                    time.sleep(pause)
    finally:
        if client is not None:
            client.close()
    return new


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


def upbit_anuncios(out: Path, budget_s: float = 1200, pause: float = 10.0) -> int:
    """Avisos de la categoría «거래» (operaciones) de Upbit: ahí están las altas de monedas («신규 거래지원 안내»,
    «디지털 자산 추가»). Se guardan todos tal cual (id, título, fechas): el filtro de listados se hace al leerlos.

    Upbit deja muy pocas peticiones seguidas (429), así que cada pasada hace dos cosas dentro de `budget_s` segundos:
    1. lo nuevo: desde la página 1 hasta encontrar avisos ya guardados;
    2. el relleno hacia atrás: sigue desde la página donde se quedó la pasada anterior (upbit_estado.json).
    Noche a noche completa el historial sin repetir páginas."""
    seen: dict[str, dict] = {}
    old = out / "upbit_avisos.jsonl"
    if old.exists():
        for line in old.read_text(encoding="utf-8").splitlines():
            if line.strip():
                x = json.loads(line)
                seen[str(x.get("id"))] = x
    st_file = out / "upbit_estado.json"
    st = json.loads(st_file.read_text()) if st_file.exists() else {"next_page": None, "done": False, "per_page": 100}
    t0 = time.time()

    def fetch(c, page: int) -> list[dict] | None:
        """Una página; None si Upbit sigue limitando tras esperar o se acaba el tiempo."""
        for wait in (15, 30, 60, 120, 0):
            r = c.get(UPBIT, params={"os": "web", "page": page, "per_page": st["per_page"], "category": "trade"})
            if r.status_code != 429:
                break
            if not wait or time.time() - t0 + wait > budget_s:
                return None
            wait = max(wait, int(r.headers.get("Retry-After") or 0))
            print(f"  Upbit pide esperar: {wait} s", flush=True)
            time.sleep(wait)
        if r.status_code == 429:
            return None
        if r.status_code == 400 and st["per_page"] > 20:  # no acepta páginas grandes: volver a 20
            st["per_page"] = 20
            return fetch(c, page)
        r.raise_for_status()
        d = r.json()
        data = d.get("data") or {}
        items = data["notices"] if "notices" in data else data.get("list")
        if items is None:
            raise SystemExit(f"Upbit: respuesta inesperada: {str(d)[:300]}")
        for a in items:
            seen[str(a.get("id"))] = {"id": a.get("id"), "title": a.get("title", ""),
                                      "listed_at": a.get("listed_at"), "first_listed_at": a.get("first_listed_at"),
                                      "category": a.get("category")}
        return items

    with httpx.Client(timeout=30, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"}) as c:
        page = 1
        while time.time() - t0 < budget_s:  # 1. lo nuevo
            before = len(seen)
            items = fetch(c, page)
            if items is None:
                break
            print(f"  nuevo, página {page}: {len(items)} avisos (total {len(seen)})", flush=True)
            if st["next_page"] is None:  # primera vez: el relleno empieza justo después de lo leído
                st["next_page"] = page + 1
            if not items or len(seen) == before:
                break
            st["next_page"] = max(st["next_page"], page + 1)
            page += 1
            time.sleep(pause)
        while not st["done"] and st["next_page"] and time.time() - t0 < budget_s:  # 2. relleno hacia atrás
            time.sleep(pause)
            items = fetch(c, st["next_page"])
            if items is None:
                print(f"  Upbit sigue limitando: el relleno sigue la próxima vez en la página {st['next_page']}",
                      flush=True)
                break
            print(f"  relleno, página {st['next_page']}: {len(items)} avisos (total {len(seen)})", flush=True)
            if not items:
                st["done"] = True
                break
            st["next_page"] += 1
            _save_upbit(out, seen)
            st_file.write_text(json.dumps(st))
    st_file.parent.mkdir(parents=True, exist_ok=True)
    st_file.write_text(json.dumps(st))
    return _save_upbit(out, seen)


def _save_upbit(out: Path, seen: dict) -> int:
    rows = sorted(seen.values(), key=lambda x: str(x.get("first_listed_at") or x.get("listed_at") or ""))
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "upbit_avisos.jsonl", "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    return len(rows)


GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_Q = "(bitcoin OR cryptocurrency) sourcelang:english"


def gdelt_series(get, mode: str, start: datetime, end: datetime) -> dict[str, float]:
    """Una serie diaria de GDELT (timelinetone o timelinevolraw) entre dos fechas: día AAAA-MM-DD -> valor."""
    r = get(GDELT, params={"query": GDELT_Q, "mode": mode, "format": "json", "timelinesmooth": 0,
                           "startdatetime": start.strftime("%Y%m%d%H%M%S"),
                           "enddatetime": end.strftime("%Y%m%d%H%M%S")}, timeout=60)
    r.raise_for_status()
    out = {}
    for series in r.json().get("timeline", []):
        for p in series.get("data", []):
            out[p["date"][:4] + "-" + p["date"][4:6] + "-" + p["date"][6:8]] = float(p["value"])
        break  # la primera serie: tono medio o número de artículos
    return out


def gdelt_tono(out: Path, get=None, pause: float = 10.0, step_days: int = 90, waits=(60, 120, 240, 300)) -> int:
    """Tono y volumen diarios de GDELT en tramos de 90 días. Cada serie se pide por separado, con una pausa de 10 s
    entre peticiones; si GDELT corta (429), se espera y se reintenta. Solo se piden los tramos con huecos, así que
    cada pasada rellena lo que faltó en la anterior. Un dato que falta se guarda vacío, nunca como 0."""
    from datetime import timedelta
    get = get or httpx.get
    out.mkdir(parents=True, exist_ok=True)
    f = out / "gdelt_tono.csv"
    tone: dict[str, float] = {}
    vol: dict[str, float] = {}
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines()[1:]:
            d, t, n = (line.split(",") + ["", ""])[:3]
            if t:
                tone[d] = float(t)
            if n and float(n) > 0:  # las pasadas antiguas guardaban 0 cuando faltaba el dato
                vol[d] = float(n)
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    last = today.strftime("%Y-%m-%d")
    before = len(tone) + len(vol)

    def save() -> None:
        days = sorted(set(tone) | set(vol))
        f.write_text("dia,tono,articulos\n" + "".join(
            f"{d},{tone.get(d, '')},{vol[d]:g}\n" if d in vol else f"{d},{tone.get(d, '')},\n" for d in days),
            encoding="utf-8")

    def fetch(mode: str, start: datetime, end: datetime) -> dict[str, float]:
        for k, w in enumerate((0,) + tuple(waits)):
            if w:
                print(f"  GDELT {mode} {start:%Y-%m-%d}: corta; espero {w} s", flush=True)
                time.sleep(w)
            try:
                r = gdelt_series(get, mode, start, end)
                time.sleep(pause)
                return r
            except Exception:  # noqa: BLE001
                continue
        return None  # GDELT nos tiene bloqueados: se para y sigue la próxima pasada

    start = datetime(2017, 6, 1, tzinfo=timezone.utc)
    while start < today:
        end = min(start + timedelta(days=step_days), today)
        days = [(start + timedelta(days=i)).strftime("%Y-%m-%d") for i in range((end - start).days)]
        days = [d for d in days if d < last]
        got = []
        blocked = False
        for mode, store in (("timelinetone", tone), ("timelinevolraw", vol)):
            if any(d not in store for d in days):
                vals = fetch(mode, start, end)
                if vals is None:
                    blocked = True
                    break
                for d, v in vals.items():
                    if d < last and (mode == "timelinetone" or v > 0):
                        store[d] = v
                got.append(f"{mode[8:]} {len(vals)}")
        if got:
            print(f"  {start:%Y-%m-%d} → {end:%Y-%m-%d}: " + ", ".join(got), flush=True)
            save()  # en cada tramo: si se corta, la siguiente pasada sigue
        if blocked:
            save()
            print(f"  GDELT bloquea desde {start:%Y-%m-%d}: se guarda lo que hay y la copia de la noche sigue", flush=True)
            break
        start = end
    miss_t = sum(1 for d in _days_between("2017-06-01", last) if d not in tone)
    print(f"  días sin tono: {miss_t} · sin número de artículos: "
          f"{sum(1 for d in _days_between('2017-06-01', last) if d not in vol)}", flush=True)
    return len(tone) + len(vol) - before


BLS_PAGES = {"cpi": "https://www.bls.gov/bls/news-release/cpi.htm",
             "empleo": "https://www.bls.gov/bls/news-release/empsit.htm"}
BLS_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
               "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en-US,en;q=0.9"}


def parse_bls_archive(html: str, prefix: str) -> list[str]:
    """Días (AAAA-MM-DD) de publicación sacados de los enlaces del archivo: /news.release/archives/cpi_01112024.htm."""
    import re
    out = set()
    for mm, dd, yyyy in re.findall(rf"archives/{prefix}_(\d{{2}})(\d{{2}})(\d{{4}})\.htm", html):
        out.add(f"{yyyy}-{mm}-{dd}")
    return sorted(out)


def bls_fechas(out: Path, get=None) -> int:
    import httpx
    get = get or httpx.get
    rows = []
    for kind, url in BLS_PAGES.items():
        r = get(url, headers=BLS_HEADERS, timeout=30, follow_redirects=True)
        r.raise_for_status()
        days = parse_bls_archive(r.text, "cpi" if kind == "cpi" else "empsit")
        print(f"  {kind}: {len(days)} publicaciones ({days[0] if days else '-'} → {days[-1] if days else '-'})", flush=True)
        rows += [(kind, d) for d in days]
    if not rows:
        raise SystemExit("BLS no devolvió ninguna fecha")
    out.mkdir(parents=True, exist_ok=True)
    (out / "bls_fechas.csv").write_text("tipo,dia\n" + "".join(f"{k},{d}\n" for k, d in sorted(rows, key=lambda x: x[1])))
    return len(rows)


FRED_RELEASES = {"cpi": 10, "empleo": 50, "pce": 54, "ipp": 46}  # 54: Personal Income and Outlays; 46: PPI (§65)


def fred_fechas(out: Path, key: str | None = None, get=None) -> int:
    """Fechas de publicación pasadas del IPC y del empleo según FRED (API oficial, con clave gratuita)."""
    import os

    import httpx
    if key is None:
        from edge_lab.config import load_dotenv
        load_dotenv(Path(__file__).resolve().parent.parent / ".env")
        key = os.environ.get("EDGE_FRED_API_KEY")
    if not key:
        raise SystemExit("Falta EDGE_FRED_API_KEY en el .env (clave gratuita: fredaccount.stlouisfed.org → API Keys)")
    get = get or httpx.get
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows = []
    for kind, rid in FRED_RELEASES.items():
        r = get("https://api.stlouisfed.org/fred/release/dates",
                params={"release_id": rid, "api_key": key, "file_type": "json", "realtime_start": "2015-01-01",
                        "realtime_end": today, "limit": 10000, "sort_order": "asc",
                        "include_release_dates_with_no_data": "false"}, timeout=30)
        r.raise_for_status()
        days = sorted({d["date"] for d in r.json().get("release_dates", []) if d["date"] <= today})
        print(f"  {kind}: {len(days)} publicaciones ({days[0] if days else '-'} → {days[-1] if days else '-'})", flush=True)
        rows += [(kind, d) for d in days]
    if not rows:
        raise SystemExit("FRED no devolvió ninguna fecha")
    out.mkdir(parents=True, exist_ok=True)
    (out / "bls_fechas.csv").write_text("tipo,dia\n" + "".join(f"{k},{d}\n" for k, d in sorted(rows, key=lambda x: x[1])))
    return len(rows)


def _days_between(a: str, b: str) -> list[str]:
    from datetime import date, timedelta
    d0, d1 = date.fromisoformat(a), date.fromisoformat(b)
    return [(d0 + timedelta(days=i)).isoformat() for i in range((d1 - d0).days)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=["bybit-anuncios", "upbit-avisos", "dukascopy-fx", "gdelt-tono", "bls-fechas", "fred-fechas"])
    ap.add_argument("destino", type=Path)
    a = ap.parse_args()
    if a.que == "fred-fechas":
        n = fred_fechas(a.destino)
        print(f"Hecho: {n} fechas → {a.destino / 'bls_fechas.csv'}")
        return
    if a.que == "bls-fechas":
        n = bls_fechas(a.destino)
        print(f"Hecho: {n} fechas → {a.destino / 'bls_fechas.csv'}")
        return
    if a.que == "gdelt-tono":
        n = gdelt_tono(a.destino)
        print(f"Hecho: {n} datos nuevos → {a.destino / 'gdelt_tono.csv'}")
        return
    if a.que == "dukascopy-fx":
        n = dukascopy_fx(a.destino)
        print(f"Hecho: {n} meses nuevos → {a.destino / 'fx'}")
        return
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
