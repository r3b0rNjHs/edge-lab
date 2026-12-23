"""Subidones de la prima de BtcTurk (idea prima-turquia-subidon, regla fijada el 23-12-2026).

Uso:  python research/prima_turquia.py [--cache carpeta]

Tercera plaza minorista tras Bithumb (§73) y Coinbase (§75). Cada día a las 00:00 UTC: prima relativa =
(BtcTurk / Binance) / (BTC BtcTurk / BTC Binance) − 1. Suceso: ≥ +5 % desde < +2 %, uno por moneda cada 7 días.
El CORTO de 24 h está fijado de antemano (no se elige en el diseño): debe ganar en las dos mitades.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import prima_corea as PC  # noqa: E402
from externos import BV, CACHE, _cached  # noqa: E402
import regimen_c as RC  # noqa: E402
from edge_lab.leadlag import base_of  # noqa: E402

BTCTURK = "https://graph-api.btcturk.com/v1/klines/history"
START, END, SPLIT = PC.START, PC.END, PC.SPLIT
UP, CALM, GAP_D, PMAX = 0.05, 0.02, 7, 0.5
C1, C2 = 0.0013, 0.0026
STABLES = PC.STABLES | {"USDT", "USDC", "EURC", "DAI", "FDUSD", "TUSD", "EUR", "TRY"}
H, DAY = 3600, 86400


def btcturk_daily(cache: Path, coin: str) -> dict[int, tuple[float, float]]:
    """Vela diaria de BtcTurk → {segundos UTC del cierre (00:00 del día siguiente): (cierre, volumen)}."""
    f = cache / f"tr_{coin}.json"
    if f.exists():
        return {int(k): tuple(v) for k, v in json.loads(f.read_text()).items()}
    rows = {}
    a = int(START.timestamp()) - 5 * DAY
    while a < END.timestamp() + 3 * DAY:
        b = a + 365 * DAY
        d = PC.get(f"{BTCTURK}?symbol={coin}TRY&resolution=1D&from={a}&to={b}") or {}
        if d.get("s") == "ok":
            for t, c, v in zip(d["t"], d["c"], d["v"]):
                rows[str(int(t) + DAY)] = [float(c), float(v)]
        a = b
        time.sleep(0.2)
    f.write_text(json.dumps(rows))
    return {int(k): tuple(v) for k, v in rows.items()}


def tday(x: np.ndarray, day: np.ndarray) -> float:
    return PC.tstat(x, day)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/prima_turquia"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    info = PC.get("https://api.btcturk.com/api/v2/server/exchangeinfo")["data"]["symbols"]
    tr = {s["numerator"] for s in info if s["denominator"] == "TRY" and s["status"] == "TRADING"}
    bn = {}
    for s in RC.symbols():
        if s.endswith("USDT") and "_" not in s:
            bn.setdefault(base_of(s), s)
    coins = sorted(c for c in tr if c in bn and c not in STABLES)
    print(f"Monedas en BtcTurk (TRY) y en los perpetuos de Binance: {len(coins)}", flush=True)
    urls = [f"{BV}/monthly/klines/{bn[c]}/1h/{bn[c]}-1h-{m}.zip" for c in coins + ["BTC"] for m in PC.months()]
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda u: _cached(u, CACHE), urls))
    with ThreadPoolExecutor(4) as ex:
        trd = dict(zip(coins + ["BTC"], ex.map(lambda c: btcturk_daily(cache, c), coins + ["BTC"])))
    btc_bn = PC.bn_hourly("BTCUSDT")
    btc_ratio = {t: v[0] / btc_bn.at[t - H, "close"] for t, v in trd["BTC"].items() if t - H in btc_bn.index and v[1] > 0}
    lo, hi = START.timestamp(), END.timestamp()
    ev, dropped = [], 0
    for c in coins:
        k = PC.bn_hourly(bn[c])
        if k.empty or not trd[c]:
            continue
        prem = {}
        for t, (p, vol) in trd[c].items():
            if lo <= t <= hi and t in btc_ratio and vol > 0 and t - H in k.index and k.at[t - H, "volume"] > 0 \
                    and t + H in k.index and k.at[t + H, "volume"] > 0:
                r = (p / k.at[t - H, "close"]) / btc_ratio[t] - 1
                if abs(r) > PMAX:
                    dropped += 1
                    continue
                prem[t] = r
        last = -1e18
        for t, r in sorted(prem.items()):
            prev = prem.get(t - DAY)
            if prev is None or not (r >= UP and prev < CALM) or t - last < GAP_D * DAY:
                continue
            a, b1, b3 = t + H, t + H + DAY, t + H + 3 * DAY
            if a in k.index and b1 in k.index:
                ev.append({"coin": c, "t": t, "prem": r, "r24": k.at[b1, "open"] / k.at[a, "open"] - 1,
                           "r72": (k.at[b3, "open"] / k.at[a, "open"] - 1) if b3 in k.index else np.nan,
                           "prem24": prem.get(t + DAY)})
                last = t
    d = pd.DataFrame(ev)
    print(f"Primas de más de ±50 % descartadas (otra moneda con el mismo nombre): {dropped} días-moneda")
    print(f"\n== SUBIDÓN (prima ≥ +5 %): {len(d)} sucesos en {d.coin.nunique() if len(d) else 0} monedas")
    if d.empty:
        print("Veredicto: no pasa (sin sucesos)")
        return
    d.to_csv(cache / "sucesos_sub.csv", index=False)
    crowd = d.groupby(d.t // DAY).size()
    print(f"  días con ≥ 10 sucesos a la vez: {[str(pd.to_datetime(x * DAY, unit='s').date()) for x in crowd[crowd >= 10].index]}")
    des, val = d[d.t < SPLIT], d[d.t >= SPLIT]
    res = {}
    for lab, part in (("diseño", des), ("validación", val)):
        day = (part.t // DAY).to_numpy()
        s1, s2 = -part.r24.to_numpy() - C1, -part.r24.to_numpy() - C2
        res[lab] = (s1, s2, day)
        print("  " + PC.show(f"{lab}, CORTO 24 h ×1", s1, day))
        print("  " + PC.show(f"{lab}, CORTO 24 h ×2", s2, day))
        x = part.dropna(subset=["r72"])
        print("  " + PC.show(f"informativo, {lab}, corto 72 h", -x.r72.to_numpy() - C1, (x.t // DAY).to_numpy()))
        busy = part[part.t // DAY == crowd.idxmax()] if len(crowd) and crowd.max() >= 10 else part.iloc[:0]
        if len(busy):
            q = part.drop(busy.index)
            print("  " + PC.show(f"  {lab} sin el día más lleno, corto 24 h", -q.r24.to_numpy() - C1, (q.t // DAY).to_numpy()))
    p24 = d.dropna(subset=["prem24"])
    print(f"  la prima a las 24 h: de {p24.prem.median():+.1%} a {p24.prem24.median():+.1%} (medianas)")
    for y, g in d.groupby(pd.to_datetime(d.t, unit="s").dt.year):
        print(f"  {y}: n {len(g)} · corto 24 h media {(-g.r24 - C1).mean():+.2%}")
    (d1, d2, _), (v1, v2, vday) = res["diseño"], res["validación"]
    ok = (len(d1) and d1.mean() > 0 and d2.mean() > 0 and v1.mean() > 0 and v2.mean() > 0 and len(v1) >= 40
          and tday(v1, vday) >= 2 and np.median(v1) > 0)
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
