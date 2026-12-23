"""Subidones de la prima de Coinbase (idea prima-coinbase-subidon, regla fijada el 23-12-2026).

Uso:  python research/prima_coinbase.py [--cache carpeta]

Gemela de research/prima_corea.py (§73) con Coinbase (USD) en lugar de Bithumb. Cada día a las 00:00 UTC:
prima relativa = (Coinbase / Binance) / (BTC Coinbase / BTC Binance) − 1. Suceso: ≥ +5 % con la del día anterior < +2 %,
uno por moneda cada 7 días. Operación en el perpetuo de Binance de 01:00 a 01:00 UTC, costes 13 / 26 pb.
Sentido elegido en 2022-01 → 2024-06 y probado en 2024-07 → 2026-11.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import prima_corea as PC  # noqa: E402
from externos import BV, CACHE, _cached  # noqa: E402
import regimen_c as RC  # noqa: E402
from edge_lab.leadlag import base_of  # noqa: E402

CB = "https://api.exchange.coinbase.com/products"
START, END, SPLIT = PC.START, PC.END, PC.SPLIT
UP, CALM, GAP_D = 0.05, 0.02, 7
C1, C2 = 0.0013, 0.0026
STABLES = PC.STABLES | {"USDT", "EURC", "PAX", "GUSD", "DAI", "PYUSD", "USDC"}
H, DAY = 3600, 86400


def coinbase_daily(cache: Path, coin: str) -> dict[int, tuple[float, float]]:
    """Vela diaria de Coinbase → {segundos UTC del cierre (00:00 del día siguiente): (cierre, volumen)}."""
    f = cache / f"cb_{coin}.json"
    if f.exists():
        return {int(k): tuple(v) for k, v in json.loads(f.read_text()).items()}
    rows, end = {}, END + timedelta(days=3)
    while end > START - timedelta(days=3):
        start = end - timedelta(days=299)
        d = PC.get(f"{CB}/{coin}-USD/candles?granularity=86400&start={start:%Y-%m-%dT%H:%M:%SZ}&end={end:%Y-%m-%dT%H:%M:%SZ}")
        if isinstance(d, list):
            for t, lo, hi, op, cl, vol in d:
                rows[str(int(t) + DAY)] = [float(cl), float(vol)]
        end = start
        time.sleep(0.2)
    f.write_text(json.dumps(rows))
    return {int(k): tuple(v) for k, v in rows.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/prima_coinbase"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    cb = {p["base_currency"] for p in PC.get(CB) if p["quote_currency"] == "USD" and p.get("status") == "online"}
    bn = {}
    for s in RC.symbols():
        if s.endswith("USDT") and "_" not in s:
            bn.setdefault(base_of(s), s)
    coins = sorted(c for c in cb if c in bn and c not in STABLES)
    print(f"Monedas en Coinbase (USD) y en los perpetuos de Binance: {len(coins)}", flush=True)
    urls = [f"{BV}/monthly/klines/{bn[c]}/1h/{bn[c]}-1h-{m}.zip" for c in coins + ["BTC"] for m in PC.months()]
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda u: _cached(u, CACHE), urls))
    with ThreadPoolExecutor(4) as ex:
        cbd = dict(zip(coins + ["BTC"], ex.map(lambda c: coinbase_daily(cache, c), coins + ["BTC"])))
    btc_bn = PC.bn_hourly("BTCUSDT")
    btc_ratio = {t: v[0] / btc_bn.at[t - H, "close"] for t, v in cbd["BTC"].items() if t - H in btc_bn.index}
    lo, hi = START.timestamp(), END.timestamp()
    ev_up, ev_dn = [], []
    for c in coins:
        k = PC.bn_hourly(bn[c])
        if k.empty or not cbd[c]:
            continue
        prem = {}
        for t, (p, vol) in cbd[c].items():
            if lo <= t <= hi and t in btc_ratio and vol > 0 and t - H in k.index and k.at[t - H, "volume"] > 0 \
                    and t + H in k.index and k.at[t + H, "volume"] > 0:
                prem[t] = (p / k.at[t - H, "close"]) / btc_ratio[t] - 1
        last = {1: -1e18, -1: -1e18}
        for t, r in sorted(prem.items()):
            prev = prem.get(t - DAY)
            if prev is None:
                continue
            for sign, lst in ((1, ev_up), (-1, ev_dn)):
                big = r >= UP if sign == 1 else r <= -UP
                calm = prev < CALM if sign == 1 else prev > -CALM
                if not (big and calm) or t - last[sign] < GAP_D * DAY:
                    continue
                a, b1, b3 = t + H, t + H + DAY, t + H + 3 * DAY
                if a in k.index and b1 in k.index:
                    lst.append({"coin": c, "t": t, "prem": r, "r24": k.at[b1, "open"] / k.at[a, "open"] - 1,
                                "r72": (k.at[b3, "open"] / k.at[a, "open"] - 1) if b3 in k.index else np.nan,
                                "prem24": prem.get(t + DAY)})
                    last[sign] = t
    for name, ev in (("SUBIDÓN (prima ≥ +5 %)", ev_up), ("DESCUENTO (prima ≤ −5 %, informativo)", ev_dn)):
        d = pd.DataFrame(ev)
        print(f"\n== {name}: {len(d)} sucesos en {d.coin.nunique() if len(d) else 0} monedas")
        if d.empty:
            continue
        d.to_csv(cache / f"sucesos_{'sub' if name.startswith('SUB') else 'desc'}.csv", index=False)
        print(f"  con el precio de Binance quieto 24 h (r24 = 0): {(d.r24 == 0).mean():.0%}")
        des, val = d[d.t < SPLIT], d[d.t >= SPLIT]
        day_d, day_v = (des.t // DAY).to_numpy(), (val.t // DAY).to_numpy()
        seguir, contra = des.r24.to_numpy() - C1, -des.r24.to_numpy() - C1
        print("  " + PC.show("diseño, seguir", seguir, day_d))
        print("  " + PC.show("diseño, en contra", contra, day_d))
        side = 1 if len(seguir) and seguir.mean() >= contra.mean() else -1
        print(f"  elegido: {'seguir' if side == 1 else 'en contra'}")
        v1, v2 = side * val.r24.to_numpy() - C1, side * val.r24.to_numpy() - C2
        print("  " + PC.show("VALIDACIÓN 24 h ×1", v1, day_v))
        print("  " + PC.show("VALIDACIÓN 24 h ×2", v2, day_v))
        v72 = val.dropna(subset=["r72"])
        print("  " + PC.show("informativo, 72 h en validación", side * v72.r72.to_numpy() - C1, (v72.t // DAY).to_numpy()))
        for lab, part in (("diseño", des), ("validación", val)):
            x = part.dropna(subset=["r72"])
            print(f"  informativo, corto 72 h en {lab}: " + PC.show("", -x.r72.to_numpy() - C1, (x.t // DAY).to_numpy())[2:])
        p24 = d.dropna(subset=["prem24"])
        print(f"  la prima a las 24 h: de {p24.prem.median():+.1%} a {p24.prem24.median():+.1%} (medianas)")
        if name.startswith("SUBIDÓN"):
            ok = len(v1) >= 40 and v1.mean() > 0 and v2.mean() > 0 and PC.tstat(v1, day_v) >= 2 and np.median(v1) > 0
            print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
