"""Grabadora de las opciones de OKX Europe en USDC (§220, 1-1-2027). Solo API pública, sin clave.

  python research/grabar_opciones.py <carpeta de salida> [horas=336]

Cada 2 minutos, para BTC, ETH, SOL y HYPE en USDC (vencimientos a ≤ 40 días, precios de ejercicio a ±35 % del índice) guarda:
- el mejor precio de compra y de venta con sus tamaños, y el precio de marca y la volatilidad implícita (compra, venta y marca) de OKX;
- cada minuto, las operaciones que ha habido (quién compró o vendió, a qué precio), sin repetir.
Sirve para medir la horquilla real, el sesgo (las opciones de venta lejanas, más caras) y si una orden «solo maker» en el medio se
habría llenado. Un archivo .csv.gz por día y tipo.
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
import time
import urllib.request
from pathlib import Path

API = "https://eea.okx.com/api/v5/"
FAMILIES = ("BTC-USD_UM", "ETH-USD_UM", "SOL-USD_UM", "HYPE-USD_UM")
MAX_DAYS, BAND = 40, 0.35
QUOTE_COLS = ["ts", "inst", "idx", "bid", "bid_sz", "ask", "ask_sz", "mark", "bid_vol", "ask_vol", "mark_vol", "delta", "fwd"]
TRADE_COLS = ["ts", "inst", "trade_id", "side", "px", "sz", "mark", "fill_vol", "idx"]


def get(path: str) -> list[dict]:
    req = urllib.request.Request(API + path, headers={"User-Agent": "edge-lab-research"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("code") != "0":
        raise RuntimeError(f"{path}: {d.get('msg')}")
    return d["data"]


def write(path: Path, cols: list[str], rows: list[list]) -> None:
    if not rows:
        return
    new = not path.exists()
    with gzip.open(path, "at", newline="") as fh:  # cada vuelta añade un trozo gzip; se leen juntos
        w = csv.writer(fh)
        if new:
            w.writerow(cols)
        w.writerows(rows)


def keep(inst: str, idx: float, now: float) -> bool:
    _, _, exp, strike, _ = inst.split("-")  # BTC-USD_UM-270108-44000-P
    t = time.mktime(time.strptime("20" + exp, "%Y%m%d")) - time.timezone
    return t - now <= MAX_DAYS * 86400 and abs(float(strike) / idx - 1) <= BAND


def main(out: Path, hours: float) -> None:
    out.mkdir(parents=True, exist_ok=True)
    seen: set[tuple[str, str]] = set()
    end, n = time.time() + hours * 3600, 0
    while time.time() < end:
        t0 = time.time()
        day = time.strftime("%Y-%m-%d", time.gmtime(t0))
        quotes, trades = [], []
        for fam in FAMILIES:
            try:
                idx = float(get(f"market/index-tickers?instId={fam.split('_')[0]}")[0]["idxPx"])
                if not n % 2:  # precios cada 2 minutos (un archivo de ~20 MB al día); operaciones cada minuto
                    summ = {r["instId"]: r for r in get(f"public/opt-summary?instFamily={fam}")}
                    mark = {r["instId"]: r["markPx"] for r in get(f"public/mark-price?instType=OPTION&instFamily={fam}")}
                    for tk in get(f"market/tickers?instType=OPTION&instFamily={fam}"):
                        inst = tk["instId"]
                        if not keep(inst, idx, t0):
                            continue
                        s = summ.get(inst, {})
                        quotes.append([int(t0), inst, idx, tk.get("bidPx"), tk.get("bidSz"), tk.get("askPx"), tk.get("askSz"),
                                       mark.get(inst, ""), s.get("bidVol"), s.get("askVol"), s.get("markVol"), s.get("delta"), s.get("fwdPx")])
                for tr in get(f"public/option-trades?instFamily={fam}"):
                    k = (tr["instId"], tr["tradeId"])
                    if k not in seen:
                        seen.add(k)
                        trades.append([int(tr["ts"]) // 1000, tr["instId"], tr["tradeId"], tr["side"], tr["px"], tr["sz"],
                                       tr.get("markPx"), tr.get("fillVol"), tr.get("idxPx")])
            except Exception as e:  # noqa: BLE001
                print(time.strftime("%H:%M"), fam, str(e)[:160], flush=True)
        write(out / f"opciones_{day}.csv.gz", QUOTE_COLS, quotes)
        write(out / f"opciones_operaciones_{day}.csv.gz", TRADE_COLS, trades)
        if len(seen) > 200_000:
            seen = set(list(seen)[-50_000:])
        n += 1
        time.sleep(max(1.0, 60 - (time.time() - t0)))


if __name__ == "__main__":
    main(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 336)
