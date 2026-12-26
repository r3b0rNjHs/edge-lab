"""Funding de Hyperliquid que la v13 de Hyperliquid no simula (26-12-2026, vigilante a130; decisión del usuario: no tocar
la versión en marcha y corregirlo en su revisión del 23-01).

Suma a cada operación cerrada el funding real de Hyperliquid de los cobros horarios que caen dentro (los largos pagan si la
tasa es positiva; los cortos cobran). Lee una copia del ledger.
  python research/mm_hl_funding.py COPIA.sqlite [estrategia]
"""
import bisect
import sqlite3
import sys
import time
from collections import defaultdict

import httpx

URL = "https://api.hyperliquid.xyz/info"


def history(c, coin, t0, t1):
    out, start = [], int(t0 * 1000)
    while start < t1 * 1000:
        rows = c.post(URL, json={"type": "fundingHistory", "coin": coin, "startTime": start,
                                 "endTime": int(t1 * 1000)}, timeout=20).json()
        if not rows:
            break
        out += [(r["time"] / 1000, float(r["fundingRate"])) for r in rows]
        start = rows[-1]["time"] + 1
        time.sleep(0.3)
        if len(rows) < 500:
            break
    return sorted(out)


def main(path, strategy="market_maker_v13_hl"):
    db = sqlite3.connect(path)
    rows = db.execute("SELECT inst, entry_ts, exit_ts, entry_px, exit_px, qty, gross_ret, net_ret FROM round_trips "
                      "WHERE strategy=? AND exit_ts IS NOT NULL ORDER BY entry_ts", (strategy,)).fetchall()
    if not rows:
        print("sin operaciones")
        return
    t0, t1 = min(r[1] for r in rows) - 3600, max(r[2] for r in rows) + 3600
    coins = sorted({r[0].split(":", 1)[-1] for r in rows})
    with httpx.Client() as c:
        H = {k: history(c, k, t0, t1) for k in coins}
    pnl = fund = 0.0
    per = defaultdict(lambda: [0, 0.0, 0.0])
    for inst, a, b, e, x, q, gross, net in rows:
        coin = inst.split(":", 1)[-1]
        move = x / e - 1
        sign = 1 if (move == 0 or gross / move > 0) else -1  # el ledger guarda la cantidad sin signo
        ts = [h[0] for h in H[coin]]
        f = -sign * sum(h[1] for h in H[coin][bisect.bisect_right(ts, a):bisect.bisect_right(ts, b)]) * q * e
        p = net * q * e
        pnl += p
        fund += f
        v = per[coin]
        v[0] += 1; v[1] += p; v[2] += f
    print(f"{strategy}: {len(rows)} operaciones · resultado sin funding {pnl:+.2f} $ · funding {fund:+.2f} $ · "
          f"con funding {pnl + fund:+.2f} $")
    for coin, (n, p, f) in sorted(per.items(), key=lambda kv: kv[1][2])[:8]:
        print(f"  {coin}: {n} ops · {p:+.2f} $ · funding {f:+.2f} $")


if __name__ == "__main__":
    main(*sys.argv[1:])
