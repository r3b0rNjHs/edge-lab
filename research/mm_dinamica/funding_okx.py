"""Historial de funding de OKX (API pública, ~3 meses hacia atrás) para las monedas de una simulación.

  python funding_okx.py <out.json> <desde_iso> <hasta_iso> INST [INST...]
Guarda {inst: [[ts, tasa], ...]} con ts en segundos (hora de cobro).
"""
import json
import sys
import time
from datetime import datetime, timezone

import httpx

URL = "https://www.okx.com/api/v5/public/funding-rate-history"


def fetch(c, inst, t0, t1):
    out, after = [], int(t1 * 1000)
    while True:
        for k in range(4):
            try:
                r = c.get(URL, params={"instId": inst, "after": str(after), "limit": "100"}, timeout=20).json()
                break
            except Exception:  # noqa: BLE001
                time.sleep(2 * (k + 1))
        else:
            return out
        rows = r.get("data") or []
        if not rows:
            return out
        for x in rows:
            ts = int(x["fundingTime"]) / 1000
            if ts >= t0:
                out.append([ts, float(x.get("realizedRate") or x["fundingRate"])])
        after = int(rows[-1]["fundingTime"])
        time.sleep(0.25)
        if after / 1000 < t0:
            return out


def main(path, d0, d1, *insts):
    t0 = datetime.fromisoformat(d0).replace(tzinfo=timezone.utc).timestamp()
    t1 = datetime.fromisoformat(d1).replace(tzinfo=timezone.utc).timestamp()
    res = {}
    with httpx.Client() as c:
        for i, inst in enumerate(insts):
            res[inst] = sorted(fetch(c, inst, t0, t1))
            print(f"{i + 1}/{len(insts)} {inst} {len(res[inst])}", file=sys.stderr, flush=True)
    json.dump(res, open(path, "w"))


if __name__ == "__main__":
    main(*sys.argv[1:])
