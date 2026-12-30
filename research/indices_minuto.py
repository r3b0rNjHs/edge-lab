"""Velas de 1 minuto del S&P 500 y el Nasdaq 100 de Dukascopy (CFD de índice, precio de compra), para ideas dentro del día en
índices (tarea `datos-indices-minuto` del ROADMAP, 30-12-2026). En Hyperliquid operarlos cuesta ~1 pb o menos.

Uso:  python research/indices_minuto.py histdata <carpeta> [desde=2010] [PAR:nombre ...]   (un archivo por año, rápido; sin pares,
      S&P 500 y Nasdaq 100; otros de HistData: GRXEUR DAX, UKXGBP FTSE, JPXJPY Nikkei, ETXEUR Euro Stoxx, FRXEUR CAC...)
      python research/indices_minuto.py bajar <carpeta> [desde=2013-01-01] [hasta=ayer]   (Dukascopy: ~37 s por día desde aquí)
      python research/indices_minuto.py juntar <carpeta>                                   (Dukascopy → <carpeta>/<índice>.csv.gz)

HistData (www.histdata.com, gratis): SPXUSD y NSXUSD por minuto, un zip por año (el año en curso, por meses). Su documentación dice
«EST sin cambio de verano», pero comparado minuto a minuto con Dukascopy (30-12-2026: diferencia 0,0 en noviembre y en julio)
van en hora de Nueva York CON cambio de verano; `histdata` las pasa a UTC así. Es el mismo dato que Dukascopy.

Formato de Dukascopy (comprobado el 30-12): https://datafeed.dukascopy.com/datafeed/<INST>/<año>/<mes-1, 2 cifras>/<día>/BID_candles_min_1.bi5,
LZMA con registros de 24 bytes «>5if»: segundos desde las 00:00 UTC del día, apertura, cierre, mínimo, máximo (precio × 1.000) y volumen.
Datos desde ~2013 (S&P 500) y ~2014 (Nasdaq 100). El servidor corta a ratos (503 o sin respuesta): se reintenta con espera.
"""
from __future__ import annotations

import gzip
import lzma
import struct
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

INSTS = {"USA500IDXUSD": "sp500", "USATECHIDXUSD": "nasdaq100"}
URL = "https://datafeed.dukascopy.com/datafeed/{inst}/{y}/{m:02d}/{d:02d}/BID_candles_min_1.bi5"
SCALE = 1000.0


def fetch(inst: str, day: date) -> bytes | None:
    """Los bytes del día; b"" si el día no existe (404 o vacío); None si no responde tras los reintentos."""
    url = URL.format(inst=inst, y=day.year, m=day.month - 1, d=day.day)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for i in range(6):
        try:
            return urllib.request.urlopen(req, timeout=40).read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b""
            time.sleep(3 * (i + 1))
        except Exception:  # noqa: BLE001
            time.sleep(3 * (i + 1))
    return None


def bajar(folder: Path, d0: date, d1: date) -> None:
    for inst in INSTS:
        out = folder / inst
        out.mkdir(parents=True, exist_ok=True)
        day, miss = d0, 0
        while day <= d1:
            f = out / f"{day:%Y%m%d}.bi5"
            if not f.exists() and day.weekday() != 5:  # los sábados no hay mercado
                raw = fetch(inst, day)
                if raw is None:
                    miss += 1
                else:
                    f.write_bytes(raw)
                time.sleep(0.3)
            day += timedelta(days=1)
        have = len(list(out.glob("*.bi5")))
        print(f"{inst}: {have} días guardados · {miss} sin respuesta (volver a lanzar para reintentarlos)", flush=True)


HD = {"SPXUSD": "sp500", "NSXUSD": "nasdaq100"}
NY = ZoneInfo("America/New_York")
HD_PAGE = "https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/{pair}/{period}"


def _hd_get(pair: str, year: int, month: int | None) -> bytes | None:
    import http.cookiejar
    import re
    import urllib.parse
    period = f"{year}/{month}" if month else f"{year}"
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", "Mozilla/5.0")]
    page = HD_PAGE.format(pair=pair.lower(), period=period)
    for i in range(4):
        try:
            html = op.open(page, timeout=60).read().decode("utf-8", "replace")
            tk = re.search(r'name="tk" id="tk" value="([^"]+)"', html)
            if not tk:
                return None  # ese periodo no existe
            body = urllib.parse.urlencode({"tk": tk.group(1), "date": str(year), "datemonth": f"{year}{month:02d}" if month else str(year),
                                           "platform": "ASCII", "timeframe": "M1", "fxpair": pair}).encode()
            req = urllib.request.Request("https://www.histdata.com/get.php", data=body, headers={"Referer": page})
            raw = op.open(req, timeout=180).read()
            return raw if raw[:2] == b"PK" else None
        except Exception:  # noqa: BLE001
            time.sleep(5 * (i + 1))
    return None


def histdata(folder: Path, y0: int = 2010) -> None:
    import io
    import zipfile
    folder.mkdir(parents=True, exist_ok=True)
    today = date.today()
    for pair, name in HD.items():
        chunks = []
        for y in range(y0, today.year + 1):
            periods = [None] if y < today.year else list(range(1, today.month + 1))
            for m in periods:
                f = folder / f"{pair}_{y}{'' if m is None else f'{m:02d}'}.zip"
                if not f.exists():
                    raw = _hd_get(pair, y, m)
                    if raw is None:
                        continue
                    f.write_bytes(raw)
                    time.sleep(1)
                chunks.append(f)
        rows = 0
        with gzip.open(folder / f"{name}.csv.gz", "wt") as fo:
            fo.write("ts_utc,open,high,low,close\n")
            for f in chunks:
                z = zipfile.ZipFile(io.BytesIO(f.read_bytes()))
                n = [x for x in z.namelist() if x.endswith(".csv")][0]
                for line in z.read(n).decode().splitlines():
                    p = line.split(";")
                    if len(p) < 5:
                        continue
                    t = datetime.strptime(p[0], "%Y%m%d %H%M%S").replace(tzinfo=NY).timestamp()  # hora de Nueva York → UTC
                    fo.write(f"{int(t)},{p[1]},{p[2]},{p[3]},{p[4]}\n")
                    rows += 1
        print(f"{name}: {len(chunks)} archivos · {rows} minutos → {folder / f'{name}.csv.gz'}", flush=True)


def juntar(folder: Path) -> None:
    for inst, name in INSTS.items():
        rows = 0
        with gzip.open(folder / f"{name}.csv.gz", "wt") as fo:
            fo.write("ts_utc,open,high,low,close,volume\n")
            for f in sorted((folder / inst).glob("*.bi5")):
                raw = f.read_bytes()
                if not raw:
                    continue
                b = lzma.decompress(raw)
                t0 = datetime.strptime(f.stem, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()
                for i in range(len(b) // 24):
                    s, o, c, lo, hi, v = struct.unpack(">5if", b[i * 24:(i + 1) * 24])
                    if v <= 0:  # minuto sin operaciones (Dukascopy repite el último precio)
                        continue
                    fo.write(f"{int(t0 + s)},{o / SCALE:.3f},{hi / SCALE:.3f},{lo / SCALE:.3f},{c / SCALE:.3f},{v:.5f}\n")
                    rows += 1
        print(f"{name}: {rows} minutos con operaciones → {folder / f'{name}.csv.gz'}")


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "bajar":
        a = date.fromisoformat(sys.argv[3]) if len(sys.argv) > 3 else date(2013, 1, 1)
        b = date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else date.today() - timedelta(days=1)
        bajar(Path(sys.argv[2]), a, b)
    elif len(sys.argv) >= 3 and sys.argv[1] == "histdata":
        if len(sys.argv) > 4:  # otros índices: histdata <carpeta> <desde> PAR:nombre ...
            HD.clear()
            HD.update(dict(x.split(":") for x in sys.argv[4:]))
        histdata(Path(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 2010)
    elif len(sys.argv) == 3 and sys.argv[1] == "juntar":
        juntar(Path(sys.argv[2]))
    else:
        raise SystemExit(__doc__)
