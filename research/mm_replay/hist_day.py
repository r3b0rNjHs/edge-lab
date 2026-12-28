"""Un día UTC de una moneda: descarga operaciones (D y D+1, por el corte de UTC+8) y libro L2 de OKX, reconstruye el
libro, guarda el formato mínimo del simulador comprimido y borra los crudos.

  hist_day.py OUT_DIR TMP_DIR INST AAAA-MM-DD

Salida OUT_DIR/AAAA-MM-DD/INST.npz:
  t0, tick (inferido del libro), spec_tick, ok12 (si el spread interior llegó alguna vez a ≥ umbral, 12 pb por defecto; 6.º argumento), keep_secs
  bbo: bid, ask (float64), bsz, asz (float32) por segundo, foto del libro en s + 0,5 (como okx_hist)
  trades: tt, tp (float64), tsz (float32), tbuy (bool)
Si el spread no llegó nunca al umbral, solo se guardan las primeras 4,5 h (para gestionar posiciones que crucen la
medianoche; ninguna entrada nueva es posible ese día). Imprime una línea JSON con el resultado.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import subprocess
import sys
import tarfile
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
try:
    import orjson
except ImportError:  # el VPS no lo tiene: json da lo mismo, más despacio
    import json as orjson

TRADES_URL = "https://static.okx.com/cdn/okex/traderecords/trades/daily/{d}/{inst}-trades-{D}.zip"
L2_URL = "https://static.okx.com/cdn/okx/match/orderbook/pro/L2/400lv/daily/{d}/{inst}-L2orderbook-400lv-{D}.tar.gz"
SAMPLE_OFFSET = 0.5
KEEP_SHORT = 16200


def get(url: str, dest: Path) -> bool:
    r = subprocess.run(["curl", "-sS", "-f", "--retry", "3", "--max-time", "900", "-o", str(dest), url], capture_output=True)
    if r.returncode != 0:
        dest.unlink(missing_ok=True)
        return False
    return True


def read_book(path: Path, t0: int, t1: int):
    T = t1 - t0
    bid = np.full(T, np.nan)
    ask = np.full(T, np.nan)
    bsz = np.full(T, np.nan, dtype=np.float32)
    asz = np.full(T, np.nan, dtype=np.float32)
    bids: dict[float, float] = {}
    asks: dict[float, float] = {}
    bb = ba = None
    nxt = t0
    last = None
    diffs = []
    with tarfile.open(path, "r:gz") as tar:
        for m in tar:
            fh = tar.extractfile(m)
            if fh is None:
                continue
            for line in fh:
                d = orjson.loads(line)
                ts = int(d["ts"]) / 1000.0
                while nxt + SAMPLE_OFFSET < ts and nxt < t1:
                    if last is not None and nxt >= t0:
                        k = nxt - t0
                        bid[k], ask[k], bsz[k], asz[k] = last
                    nxt += 1
                snap = d.get("action") == "snapshot"
                if snap:
                    bids.clear()
                    asks.clear()
                    bb = ba = None
                for px_s, sz_s, *_ in d.get("bids", ()):
                    px = float(px_s)
                    if float(sz_s) > 0:
                        bids[px] = float(sz_s)
                        if bb is not None and px > bb:  # si bb es None se recalcula al final del mensaje
                            bb = px
                    else:
                        bids.pop(px, None)
                        if px == bb:
                            bb = None
                for px_s, sz_s, *_ in d.get("asks", ()):
                    px = float(px_s)
                    if float(sz_s) > 0:
                        asks[px] = float(sz_s)
                        if ba is not None and px < ba:
                            ba = px
                    else:
                        asks.pop(px, None)
                        if px == ba:
                            ba = None
                if bb is None and bids:
                    bb = max(bids)
                if ba is None and asks:
                    ba = min(asks)
                if snap and len(diffs) < 20 and len(bids) > 5:
                    lv = sorted(bids)[-30:]
                    diffs.append(min(b - a for a, b in zip(lv, lv[1:])))
                if bb is None or ba is None or ba <= bb:
                    continue
                last = (bb, ba, bids[bb], asks[ba])
    while nxt < t1 and last is not None:
        k = nxt - t0
        bid[k], ask[k], bsz[k], asz[k] = last
        nxt += 1
    return bid, ask, bsz, asz, (min(diffs) if diffs else math.nan)


BOOK_BIN = Path(__file__).resolve().parent.parent / "cpp" / "book"


def read_book_fast(path: Path, t0: int, t1: int):
    """Lo mismo que read_book con el programa en C++ (cpp/book.cpp; comprobado idéntico): ~3 veces más rápido."""
    try:  # descompresión con isa-l (igzip): ~5 veces más rápida que gzip; mismo resultado (comprobado en SOL 07-08)
        import isal  # noqa: F401
        unz = f"{sys.executable!r} -m isal.igzip -d -c {str(path)!r} | tar xf - -O"
    except ImportError:
        unz = f"tar xzf {str(path)!r} -O"
    cmd = f"{unz} | {str(BOOK_BIN)!r} {t0} {t1}"
    r = subprocess.run(["bash", "-o", "pipefail", "-c", cmd], capture_output=True, check=True)
    a = np.frombuffer(r.stdout, dtype=np.float64)
    ti = float(a[-1])
    a = a[:-1].reshape(-1, 4)
    return a[:, 0].copy(), a[:, 1].copy(), a[:, 2].astype(np.float32), a[:, 3].astype(np.float32), ti


def read_trades(files, t0, t1):
    """Operaciones [t0, t1) ordenadas por tiempo (pandas; comprobado idéntico a la versión con csv en GRVT 02-08)."""
    import pandas as pd
    parts = []
    for f in files:
        with zipfile.ZipFile(f) as z:
            for m in z.namelist():
                parts.append(pd.read_csv(z.open(m), usecols=[2, 3, 4, 5],
                                         dtype={"side": str, "price": np.float64, "size": np.float64,
                                                "created_time": np.int64}))
    if not parts:
        return np.zeros(0), np.zeros(0), np.zeros(0, np.float32), np.zeros(0, bool)
    df = pd.concat(parts, ignore_index=True)
    ts = df.iloc[:, 3].to_numpy() / 1000.0
    sel = (ts >= t0) & (ts < t1)
    ts = ts[sel]
    px = df.iloc[:, 1].to_numpy()[sel]
    sz = df.iloc[:, 2].to_numpy()[sel].astype(np.float32)
    b = df.iloc[:, 0].to_numpy()[sel] == "buy"
    o = np.argsort(ts, kind="stable")
    return ts[o], px[o], sz[o], b[o]


def main(out_dir, tmp_dir, inst, day_s, spec_tick, thr=12.0):
    """spec_tick = 0: moneda sin especificación hoy (retirada); se usa el tick inferido del libro."""
    day = date.fromisoformat(day_s)
    out = Path(out_dir) / day_s / f"{inst}.npz"
    if out.exists():
        print(json.dumps({"inst": inst, "day": day_s, "status": "ya"}))
        return
    tmp = Path(tmp_dir) / f"{inst}-{day_s}-{os.getpid()}"
    tmp.mkdir(parents=True, exist_ok=True)
    t0 = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())
    t1 = t0 + 86400
    try:
        l2 = tmp / "l2.tar.gz"
        if not get(L2_URL.format(d=day.strftime("%Y%m%d"), inst=inst, D=day_s), l2):
            print(json.dumps({"inst": inst, "day": day_s, "status": "falta-libro"}))
            return
        mb = l2.stat().st_size / 1e6
        bid, ask, bsz, asz, tick_inf = (read_book_fast if BOOK_BIN.exists() else read_book)(l2, t0, t1)
        l2.unlink()
        tick = spec_tick if spec_tick > 0 else tick_inf
        if spec_tick > 0 and tick_inf == tick_inf and tick_inf > 0 and abs(tick_inf - spec_tick) > 1e-12 * max(1, spec_tick):
            tick = float(f"{tick_inf:.12g}") if tick_inf < spec_tick * 0.999 else spec_tick
        mid = (bid + ask) / 2
        with np.errstate(invalid="ignore"):
            inner = (ask - bid - 2 * tick) / mid * 1e4
        ok12 = bool(np.nanmax(inner) >= thr) if np.any(~np.isnan(inner)) else False
        tfiles = []
        for k, d in enumerate((day, day + timedelta(days=1))):
            f = tmp / f"t{k}.zip"
            if get(TRADES_URL.format(d=d.strftime("%Y%m%d"), inst=inst, D=d.isoformat()), f):
                tfiles.append(f)
        keep = 86400 if ok12 else KEEP_SHORT
        tt, tp, tsz, tb = read_trades(tfiles, t0, t0 + keep)
        out.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out.with_suffix(".tmp.npz"), t0=t0, tick=tick, spec_tick=spec_tick, tick_inf=tick_inf,
                            ok12=ok12, keep=keep, bid=bid[:keep], ask=ask[:keep], bsz=bsz[:keep], asz=asz[:keep],
                            tt=tt, tp=tp, tsz=tsz, tbuy=tb)
        os.replace(out.with_suffix(".tmp.npz"), out)
        print(json.dumps({"inst": inst, "day": day_s, "status": "ok", "ok12": ok12, "l2_mb": round(mb, 1),
                          "trades": int(len(tt)), "trade_files": len(tfiles), "tick": tick, "tick_inf": tick_inf,
                          "max_inner": float(np.nanmax(inner)) if np.any(~np.isnan(inner)) else None}))
    finally:
        for f in tmp.glob("*"):
            f.unlink()
        tmp.rmdir()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5]),
         float(sys.argv[6]) if len(sys.argv) > 6 else 12.0)
