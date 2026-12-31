"""Grabadora del libro de Lighter (idea lighter-coste-cero, RESULTS §213; 31-12-2026).

  python research/lighter_grabar.py <carpeta de salida> [horas=168]

Cada minuto, para los mercados de nuestras estrategias (IBS, cazar mechas, micro), guarda el mejor precio de compra y venta, el
spread y el libro a ±0,1 % y ±0,5 %. Solo API pública, sin clave. Un archivo CSV por día. Con esto se mide el coste real de operar
en Lighter dentro y fuera del horario de EE. UU., y en los minutos agitados.
"""
from __future__ import annotations

import csv, json, sys, time, urllib.request
from pathlib import Path

API = "https://mainnet.zklighter.elliot.ai/api/v1"
WANT = ("BTC ETH SOL XRP DOGE SUI LINK AVAX NEAR DOT ARB HYPE ZEC "
        "SPY QQQ NVDA SOXL TSLA AAPL INTC MU META GOOGL AMZN COIN US500 US100 XAU").split()


def get(path):
    req = urllib.request.Request(f"{API}/{path}", headers={"User-Agent": "edge-lab-research"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def main(out: Path, hours: float):
    out.mkdir(parents=True, exist_ok=True)
    ids = {m["symbol"]: m["market_id"] for m in get("orderBookDetails")["order_book_details"] if m["symbol"] in WANT}
    print("mercados:", len(ids), sorted(ids), flush=True)
    end = time.time() + hours * 3600
    while time.time() < end:
        t0 = time.time()
        day = time.strftime("%Y-%m-%d", time.gmtime(t0))
        f = out / f"lighter_{day}.csv"; new = not f.exists()
        with open(f, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["ts", "symbol", "bid", "ask", "spread_pb", "bid_01", "ask_01", "bid_05", "ask_05"])
            for sym, mid_id in ids.items():
                try:
                    d = get(f"orderBookOrders?market_id={mid_id}&limit=100")
                    a = sorted((float(x["price"]), float(x["remaining_base_amount"])) for x in d["asks"])
                    b = sorted(((float(x["price"]), float(x["remaining_base_amount"])) for x in d["bids"]), reverse=True)
                    if not a or not b:
                        continue
                    mid = (a[0][0] + b[0][0]) / 2
                    dep = lambda L, x: round(sum(p * q for p, q in L if abs(p / mid - 1) <= x))
                    w.writerow([int(t0), sym, b[0][0], a[0][0], round((a[0][0] - b[0][0]) / mid * 1e4, 3),
                                dep(b, 0.001), dep(a, 0.001), dep(b, 0.005), dep(a, 0.005)])
                except Exception as e:  # noqa: BLE001
                    print(sym, e, flush=True)
        time.sleep(max(1.0, 60 - (time.time() - t0)))


if __name__ == "__main__":
    main(Path(sys.argv[1]), float(sys.argv[2]) if len(sys.argv) > 2 else 168)
