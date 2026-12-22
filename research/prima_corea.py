"""Subidones de la prima coreana (idea prima-corea-subidon, regla fijada el 22-12-2026).

Corrección de medida (22-12, tras la primera pasada): solo cuentan horas con volumen > 0 en Binance; los perpetuos retirados
dejaban el precio congelado y daban primas falsas (17 % de los subidones, 80 % de los descuentos).

Uso:  python research/prima_corea.py [--cache carpeta]

Mercados KRW de Bithumb con perpetuo USDT en Binance (sin BTC ni estables), 2022-01 → 2026-11. Cada día a las 15:00 UTC:
prima relativa = (Bithumb / Binance) / (BTC Bithumb / BTC Binance) − 1. Suceso: ≥ +10 % con la del día anterior < +5 %,
uno por moneda cada 7 días. Operación en Binance de las 16:00 UTC a las 16:00 del día siguiente, costes 13 / 26 pb.
Sentido elegido en 2022-01 → 2024-06 y probado en 2024-07 → 2026-11.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from externos import BV, CACHE, _cached, binance_klines  # noqa: E402
import regimen_c as RC  # noqa: E402
from edge_lab.leadlag import base_of  # noqa: E402

BT = "https://api.bithumb.com/v1"
START, END = datetime(2022, 1, 1, tzinfo=timezone.utc), datetime(2026, 11, 30, tzinfo=timezone.utc)
SPLIT = datetime(2024, 7, 1, tzinfo=timezone.utc).timestamp()
UP, CALM, GAP_D = 0.10, 0.05, 7
C1, C2 = 0.0013, 0.0026
STABLES = {"USDT", "USDC", "USDS", "USDE", "DAI", "TUSD", "FDUSD", "USD1", "PYUSD", "BTC"}
H = 3600


def get(url: str):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edge-lab-research"}),
                                        timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(1 + 2 * k)
    return None


def bithumb_daily(cache: Path, coin: str) -> pd.Series:
    """Cierre de Bithumb a las 15:00 UTC (índice = segundos UTC del cierre)."""
    f = cache / f"bt_{coin}.json"
    if f.exists():
        rows = json.loads(f.read_text())
    else:
        rows, to = {}, (END + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%S")
        for _ in range(15):
            d = get(f"{BT}/candles/days?market=KRW-{coin}&count=200&to={to}") or []
            if not isinstance(d, list) or not d:
                break
            for c in d:
                start = datetime.fromisoformat(c["candle_date_time_utc"]).replace(tzinfo=timezone.utc)
                rows[str(int((start + timedelta(days=1)).timestamp()))] = c["trade_price"]
            first = d[-1]["candle_date_time_utc"]
            if datetime.fromisoformat(first).replace(tzinfo=timezone.utc) < START - timedelta(days=3):
                break
            to = first
            time.sleep(0.08)
        f.write_text(json.dumps(rows))
    s = pd.Series({int(k): float(v) for k, v in rows.items()}).sort_index()
    return s


def months() -> list[str]:
    out, m = [], datetime(START.year, START.month, 1)
    while m <= END.replace(tzinfo=None):
        out.append(f"{m:%Y-%m}")
        m = (m + timedelta(days=32)).replace(day=1)
    return out


def bn_hourly(sym: str) -> pd.DataFrame:
    k = binance_klines(sym, "1h", START.strftime("%Y-%m-%d"), (END + timedelta(days=4)).strftime("%Y-%m-%d"))
    if k.empty:
        return k
    k.index = ((k.index - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(seconds=1)).astype(int)
    return k[["open", "close", "volume"]]


def tstat(x: np.ndarray, day: np.ndarray) -> float:
    s = pd.Series(x).groupby(day).mean()
    return float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))) if len(s) > 2 and s.std() > 0 else float("nan")


def show(lab: str, x: np.ndarray, day: np.ndarray) -> str:
    if not len(x):
        return f"{lab}: n 0"
    return (f"{lab}: n {len(x)} · media {x.mean():+.2%} · mediana {np.median(x):+.2%} · t {tstat(x, day):+.2f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/prima_corea"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    krw = {m["market"].split("-")[1] for m in get(f"{BT}/market/all") if m["market"].startswith("KRW-")}
    bn = {}
    for s in RC.symbols():
        if s.endswith("USDT") and "_" not in s:
            bn.setdefault(base_of(s), s)
    coins = sorted(c for c in krw if c in bn and c not in STABLES)
    print(f"Monedas en Bithumb (KRW) y en los perpetuos de Binance: {len(coins)}", flush=True)
    urls = [f"{BV}/monthly/klines/{bn[c]}/1h/{bn[c]}-1h-{m}.zip" for c in coins + ["BTC"] for m in months()]
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda u: _cached(u, CACHE), urls))
    with ThreadPoolExecutor(6) as ex:
        bt = dict(zip(coins + ["BTC"], ex.map(lambda c: bithumb_daily(cache, c), coins + ["BTC"])))
    btc_bn = bn_hourly("BTCUSDT")
    btc_ratio = {}
    for t, p in bt["BTC"].items():
        if t - H in btc_bn.index:
            btc_ratio[t] = p / btc_bn.at[t - H, "close"]
    lo, hi = START.timestamp(), END.timestamp()
    ev_up, ev_dn, prem_close = [], [], []
    for c in coins:
        k = bn_hourly(bn[c])
        if k.empty or bt[c].empty:
            continue
        prem = {}
        for t, p in bt[c].items():
            # solo horas con negociación real en Binance: un perpetuo retirado deja el precio congelado y una prima falsa
            if lo <= t <= hi and t in btc_ratio and t - H in k.index and k.at[t - H, "volume"] > 0 \
                    and t + H in k.index and k.at[t + H, "volume"] > 0:
                prem[t] = (p / k.at[t - H, "close"]) / btc_ratio[t] - 1
        last_up = last_dn = -1e18
        for t, r in prem.items():
            prev = prem.get(t - 86400)
            if prev is None:
                continue
            for sign, lst in ((1, ev_up), (-1, ev_dn)):
                big = r >= UP if sign == 1 else r <= -UP
                calm = prev < CALM if sign == 1 else prev > -CALM
                last = last_up if sign == 1 else last_dn
                if not (big and calm) or t - last < GAP_D * 86400:
                    continue
                a, b1, b3 = t + H, t + H + 86400, t + H + 3 * 86400
                if a in k.index and b1 in k.index:
                    row = {"coin": c, "t": t, "prem": r, "r24": k.at[b1, "open"] / k.at[a, "open"] - 1,
                           "r72": (k.at[b3, "open"] / k.at[a, "open"] - 1) if b3 in k.index else np.nan,
                           "prem24": prem.get(t + 86400)}
                    lst.append(row)
                    if sign == 1:
                        last_up = t
                    else:
                        last_dn = t
    for name, ev in (("SUBIDÓN (prima ≥ +10 %)", ev_up), ("DESCUENTO (prima ≤ −10 %, informativo)", ev_dn)):
        d = pd.DataFrame(ev)
        print(f"\n== {name}: {len(d)} sucesos en {d.coin.nunique() if len(d) else 0} monedas")
        if len(d):
            d.to_csv(cache / f"sucesos_{'sub' if name.startswith('SUB') else 'desc'}.csv", index=False)
            print(f"  con el precio de Binance quieto 24 h (r24 = 0): {(d.r24 == 0).mean():.0%}")
        if d.empty:
            continue
        des, val = d[d.t < SPLIT], d[d.t >= SPLIT]
        day_d, day_v = (des.t // 86400).to_numpy(), (val.t // 86400).to_numpy()
        seguir = des.r24.to_numpy() - C1
        contra = -des.r24.to_numpy() - C1
        print("  " + show("diseño, seguir", seguir, day_d))
        print("  " + show("diseño, en contra", contra, day_d))
        side = 1 if seguir.mean() >= contra.mean() else -1
        print(f"  elegido: {'seguir' if side == 1 else 'en contra'}")
        v1, v2 = side * val.r24.to_numpy() - C1, side * val.r24.to_numpy() - C2
        print("  " + show("VALIDACIÓN 24 h ×1", v1, day_v))
        print("  " + show("VALIDACIÓN 24 h ×2", v2, day_v))
        v72 = val.dropna(subset=["r72"])
        print("  " + show("informativo, 72 h en validación", side * v72.r72.to_numpy() - C1, (v72.t // 86400).to_numpy()))
        p24 = d.dropna(subset=["prem24"])
        print(f"  la prima a las 24 h: de {p24.prem.median():+.1%} a {p24.prem24.median():+.1%} (medianas)")
        if name.startswith("SUBIDÓN"):
            ok = len(v1) >= 40 and v1.mean() > 0 and v2.mean() > 0 and tstat(v1, day_v) >= 2 and np.median(v1) > 0
            print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
