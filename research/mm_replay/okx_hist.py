"""Descarga los datos históricos públicos de OKX (operaciones y libro L2 de 400 niveles) y los convierte al esquema
de la grabadora (data/market/AAAA-MM-DD.sqlite: bbo_1s, trades_1s) más dos tablas extra para el simulador:

  trades_tick (ts REAL, inst TEXT, px REAL, sz REAL, side TEXT)   cada operación, con milisegundos (sz en contratos)
  bbo_ev      (ts REAL, inst TEXT, bid REAL, ask REAL, bid_sz REAL, ask_sz REAL)  cada cambio del mejor precio

Rutas comprobadas el 23-12-2026 desde el contenedor (sin claves):
  operaciones: https://static.okx.com/cdn/okex/traderecords/trades/daily/AAAAMMDD/INST-trades-AAAA-MM-DD.zip
     CSV instrument_name,trade_id,side,price,size,created_time(ms),source. ¡OJO! El archivo «D» va de D−1 16:00 UTC
     a D 16:00 UTC (día de Hong Kong): para un día UTC hacen falta los archivos D y D+1.
  libro L2:    https://static.okx.com/cdn/okx/match/orderbook/pro/L2/400lv/daily/AAAAMMDD/INST-L2orderbook-400lv-AAAA-MM-DD.tar.gz
     JSON por línea: snapshot cada 15 min y actualizaciones incrementales (precio, tamaño, nº órdenes; tamaño 0 =
     nivel borrado). Este sí va por día UTC. Las URL salen también de POST /priapi/v5/broker/public/trade-data/download-link
     (module 4 = 400 niveles, 5 = 5000 niveles), la API de la página https://www.okx.com/historical-data.
  Se publican al día siguiente (~07:00 UTC+8).

Uso:
  python okx_hist.py --out DIR --dl DIR --days 2026-12-16:2026-12-22 JELLYJELLY AXIS WOO O CYPH
"""

from __future__ import annotations

import argparse
import os
import csv
import io
import json
import sqlite3
import subprocess
import sys
import tarfile
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

TRADES_URL = "https://static.okx.com/cdn/okex/traderecords/trades/daily/{d}/{inst}-trades-{D}.zip"
L2_URL = "https://static.okx.com/cdn/okx/match/orderbook/pro/L2/400lv/daily/{d}/{inst}-L2orderbook-400lv-{D}.tar.gz"

SCHEMA = """
CREATE TABLE IF NOT EXISTS bbo_1s (ts INTEGER, inst TEXT, bid REAL, ask REAL, bid_sz REAL, ask_sz REAL);
CREATE TABLE IF NOT EXISTS trades_1s (ts INTEGER, inst TEXT, buy_vol REAL, sell_vol REAL, n INTEGER,
                                      vwap REAL, hi REAL, lo REAL);
CREATE TABLE IF NOT EXISTS trades_tick (ts REAL, inst TEXT, px REAL, sz REAL, side TEXT);
CREATE TABLE IF NOT EXISTS bbo_ev (ts REAL, inst TEXT, bid REAL, ask REAL, bid_sz REAL, ask_sz REAL);
"""

# la grabadora muestrea el libro una vez por segundo en un instante cualquiera del segundo; aquí, a mitad
SAMPLE_OFFSET = 0.5


def _get(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        return True
    tmp = dest.with_suffix(dest.suffix + f".{os.getpid()}.part")
    r = subprocess.run(["curl", "-sS", "-f", "--max-time", "600", "-o", str(tmp), url], capture_output=True)
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(dest)
    return True


def download(inst: str, day: date, dl: Path) -> tuple[list[Path], Path | None]:
    """Archivos de operaciones (D y D+1) y de libro (D) para el día UTC `day`."""
    dl.mkdir(parents=True, exist_ok=True)
    trades = []
    for d in (day, day + timedelta(days=1)):
        name = f"{inst}-trades-{d.isoformat()}.zip"
        if _get(TRADES_URL.format(d=d.strftime("%Y%m%d"), inst=inst, D=d.isoformat()), dl / name):
            trades.append(dl / name)
    name = f"{inst}-L2orderbook-400lv-{day.isoformat()}.tar.gz"
    ok = _get(L2_URL.format(d=day.strftime("%Y%m%d"), inst=inst, D=day.isoformat()), dl / name)
    return trades, (dl / name if ok else None)


def read_trades(files: list[Path], t0: float, t1: float) -> list[tuple]:
    out = []
    for f in files:
        with zipfile.ZipFile(f) as z:
            for member in z.namelist():
                with z.open(member) as fh:
                    rd = csv.reader(io.TextIOWrapper(fh, encoding="utf-8"))
                    next(rd, None)
                    for row in rd:
                        ts = int(row[5]) / 1000.0
                        if t0 <= ts < t1:
                            out.append((ts, row[0], float(row[3]), float(row[4]), row[2]))
    out.sort(key=lambda r: r[0])
    return out


def aggregate(trades: list[tuple]) -> list[tuple]:
    """Lo mismo que _Bucket de la grabadora: por segundo, volumen comprador/vendedor (contratos), nº, vwap, máx, mín."""
    rows, cur, b = [], None, None
    for ts, inst, px, sz, side in trades:
        s = int(ts)
        if s != cur:
            if b:
                rows.append(_close(cur, inst, b))
            cur, b = s, [0.0, 0.0, 0, 0.0, float("-inf"), float("inf")]
        if side == "buy":
            b[0] += sz
        else:
            b[1] += sz
        b[2] += 1
        b[3] += px * sz
        b[4] = max(b[4], px)
        b[5] = min(b[5], px)
    if b:
        rows.append(_close(cur, trades[-1][1], b))
    return rows


def _close(s, inst, b):
    vol = b[0] + b[1]
    return (s, inst, b[0], b[1], b[2], b[3] / vol if vol else 0.0, b[4], b[5])


def read_book(path: Path, inst: str, t0: float, t1: float) -> tuple[list[tuple], list[tuple]]:
    """Reconstruye el libro y devuelve (bbo_1s muestreado a s+0,5, cambios del mejor precio)."""
    bids: dict[float, float] = {}
    asks: dict[float, float] = {}
    best_b = best_a = None
    samples, events = [], []
    next_s = int(t0)
    last = None
    with tarfile.open(path, "r:gz") as tar:
        for m in tar:
            fh = tar.extractfile(m)
            if fh is None:
                continue
            for line in fh:
                d = json.loads(line)
                ts = int(d["ts"]) / 1000.0
                # antes de aplicar este mensaje, emitir las muestras de los segundos ya pasados
                while next_s + SAMPLE_OFFSET < ts and next_s < t1:
                    if last is not None and next_s >= t0:
                        samples.append((next_s, inst, *last))
                    next_s += 1
                if d.get("action") == "snapshot":
                    bids.clear()
                    asks.clear()
                for px_s, sz_s, *_ in d.get("bids", []):
                    px, sz = float(px_s), float(sz_s)
                    if sz > 0:
                        bids[px] = sz
                    else:
                        bids.pop(px, None)
                for px_s, sz_s, *_ in d.get("asks", []):
                    px, sz = float(px_s), float(sz_s)
                    if sz > 0:
                        asks[px] = sz
                    else:
                        asks.pop(px, None)
                best_b = max(bids) if bids else None
                best_a = min(asks) if asks else None
                if best_b is None or best_a is None or best_a <= best_b:
                    continue
                cur = (best_b, best_a, bids[best_b], asks[best_a])
                if cur != last:
                    events.append((ts, inst, *cur))
                    last = cur
    while next_s < t1 and last is not None:
        samples.append((next_s, inst, *last))
        next_s += 1
    return samples, events


def convert_day(insts: list[str], day: date, dl: Path, out: Path, tick_table: bool = True) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"{day.isoformat()}.sqlite"
    conn = sqlite3.connect(dest)
    conn.executescript(SCHEMA)
    t0 = datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp()
    t1 = t0 + 86400
    done = {r[0] for r in conn.execute("SELECT DISTINCT inst FROM bbo_1s")}
    for inst in insts:
        if inst in done:
            continue
        tf, bf = download(inst, day, dl)
        trades = read_trades(tf, t0, t1) if tf else []
        samples, events = read_book(bf, inst, t0, t1) if bf else ([], [])
        with conn:
            if tick_table:
                conn.executemany("INSERT INTO trades_tick VALUES (?,?,?,?,?)", trades)
            conn.executemany("INSERT INTO trades_1s VALUES (?,?,?,?,?,?,?,?)", aggregate(trades) if trades else [])
            conn.executemany("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)", samples)
            conn.executemany("INSERT INTO bbo_ev VALUES (?,?,?,?,?,?)", events)
        print(f"{day} {inst}: {len(trades)} operaciones, {len(samples)} segundos de libro, {len(events)} cambios",
              file=sys.stderr, flush=True)
    with conn:
        conn.execute("CREATE INDEX IF NOT EXISTS i_bbo ON bbo_1s(inst, ts)")
        conn.execute("CREATE INDEX IF NOT EXISTS i_tr ON trades_1s(inst, ts)")
        conn.execute("CREATE INDEX IF NOT EXISTS i_tt ON trades_tick(inst, ts)")
    conn.close()
    return dest


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--dl", required=True)
    ap.add_argument("--days", required=True, help="AAAA-MM-DD:AAAA-MM-DD")
    ap.add_argument("coins", nargs="+")
    a = ap.parse_args(argv)
    d0, d1 = (date.fromisoformat(x) for x in a.days.split(":"))
    insts = [c if c.endswith("-SWAP") else f"{c}-USDT-SWAP" for c in a.coins]
    d = d0
    while d <= d1:
        convert_day(insts, d, Path(a.dl), Path(a.out))
        d += timedelta(days=1)


if __name__ == "__main__":
    main()
