"""¿Las mechas de OKX global también pasan en las X-Perps de OKX Europe? (comprobación de riesgo antes del dinero real de
cazar-mechas; petición del usuario, 31-12-2026). Sin historial propio de X-Perps descargable, se toman los minutos en que OKX global
cayó ≥ 2 % y se piden a X-Perps las velas de 1 min de esa hora (history-candles); en las dos series se aplica la regla de §206
(k 3 %, M 60) y se compara qué compras habría habido y qué habrían ganado.

    python research/mechas_riesgo.py <carpeta de zips de OKX (mechas_okx)> <salida.json>
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from cazar_mechas import read_okx, trades  # noqa: E402

EEA = "https://eea.okx.com/api/v5"
COINS = "BTC ETH SOL XRP DOGE SUI LINK AVAX DOT NEAR ARB".split()


def get(url: str):
    for _ in range(4):
        r = subprocess.run(["curl", "-s", "-m", "30", "-A", "Mozilla/5.0", url], capture_output=True, text=True)
        try:
            return json.loads(r.stdout)
        except json.JSONDecodeError:
            time.sleep(2)
    return {"data": []}


def xp_insts() -> dict[str, dict]:
    best = {}
    for i in get(f"{EEA}/public/instruments?instType=FUTURES")["data"]:
        fam = i.get("instFamily", "")
        c = fam.split("-")[0]
        if fam.endswith("-USD_UM_XPERP") and i["state"] == "live" and c in COINS:
            if c not in best or i["instId"] < best[c]["instId"]:
                best[c] = i
    return best


def xp_window(inst: str, t: int) -> list[tuple[int, float, float]]:
    """Velas cerradas de X-Perps de t−38 min a t+61 min."""
    d = get(f"{EEA}/market/history-candles?instId={inst}&bar=1m&limit=100&after={(t + 62 * 60) * 1000}")["data"]
    time.sleep(0.12)
    return sorted((int(c[0]) // 1000, float(c[3]), float(c[4])) for c in d)


def main(folder: Path, out: Path) -> None:
    ins = xp_insts()
    res = {"monedas": {}, "compras": []}
    for coin in COINS:
        i = ins[coin]
        start = int(i["listTime"]) // 1000 + 86400
        files = [f for f in sorted(folder.glob(f"{coin}-USDT-SWAP-candlesticks-2026-*.zip"))]
        tmp = folder.parent / "_riesgo_tmp"; tmp.mkdir(exist_ok=True)
        for f in tmp.glob("*"):
            f.unlink()
        for f in files:
            (tmp / f.name).symlink_to(f)
        rows = [r for r in read_okx(tmp).get(f"{coin}-USDT-SWAP", []) if r[0] >= start]
        okx3 = {t: r for t, r in trades(rows, 0.03, 60)}
        cand = sorted({t for t, _ in trades(rows, 0.02, 60)} | set(okx3))
        xp3, seen = {}, set()
        for t in cand:
            if any(abs(t - s) < 30 * 60 for s in seen):
                continue
            seen.add(t)
            w = xp_window(i["instId"], t)
            for tx, r in trades(w, 0.03, 60):
                if abs(tx - t) <= 30 * 60:
                    xp3[tx] = r
        both = [t for t in okx3 if any(abs(t - x) <= 120 for x in xp3)]
        only_okx = [t for t in okx3 if t not in both]
        only_xp = [x for x in xp3 if not any(abs(x - t) <= 120 for t in okx3)]
        m = lambda v: float(np.mean(v)) * 100 if v else float("nan")
        res["monedas"][coin] = dict(inst=i["instId"], desde=time.strftime("%Y-%m-%d", time.gmtime(start)), ventanas=len(seen),
                                    okx=len(okx3), xp=len(xp3), las_dos=len(both), solo_okx=len(only_okx), solo_xp=len(only_xp),
                                    media_okx=m(list(okx3.values())), media_xp=m(list(xp3.values())))
        res["compras"] += [dict(moneda=coin, ts=t, sitio="okx", neto=r) for t, r in okx3.items()]
        res["compras"] += [dict(moneda=coin, ts=t, sitio="xp", neto=r) for t, r in xp3.items()]
        print(coin, res["monedas"][coin], flush=True)
    a = [c["neto"] for c in res["compras"] if c["sitio"] == "okx"]; b = [c["neto"] for c in res["compras"] if c["sitio"] == "xp"]
    print(f"TOTAL okx: {len(a)} compras, media {np.mean(a)*100:+.2f} %, ganan {np.mean(np.array(a)>0):.0%} · "
          f"xp: {len(b)} compras, media {np.mean(b)*100:+.2f} %, ganan {np.mean(np.array(b)>0):.0%}")
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
