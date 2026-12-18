"""Carry en divisas: ¿hay prima y la paga el funding de los perpetuos de Hyperliquid? (idea carry-divisas-hl)

Regla fijada antes (commit d685b86).
A) Histórico 2004-2026: velas diarias de Dukascopy (las recoge el VPS) + tipos interbancarios a 3 meses de FRED
   (mensuales, con un mes de retraso). Cada día, en cada par, posición hacia la divisa de tipo más alto.
B) Perpetuos xyz:EUR, xyz:JPY, xyz:GBP: cada día, posición en el lado que COBRÓ funding los 7 días anteriores.
   Nota de datos: Hyperliquid solo da las 5.000 velas horarias más recientes, así que se usan velas de 4 h y el
   cierre diario es el de las 20:00 UTC (no las 21:00 de la ronda 5); se decidió antes de ver resultados.

Uso: python -m research.fx_carry <carpeta edge-lab-backup> <carpeta con los CSV de FRED> [carpeta caché HL]
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

from research.externos import fx_daily, fx_hourly
from research.scanner import run as R

COST = {"EURUSD": 0.00022, "USDJPY": 0.000225, "GBPUSD": 0.00038}
PERP = {"EURUSD": "xyz:EUR", "USDJPY": "xyz:JPY", "GBPUSD": "xyz:GBP"}
# base/cotizada: tipo de la base menos tipo de la cotizada = lo que cobra quien está largo del par
RATES = {"EURUSD": ("IR3TIB01EZM156N", "IR3TIB01USM156N"), "USDJPY": ("IR3TIB01USM156N", "IR3TIB01JPM156N"),
         "GBPUSD": ("IR3TIB01GBM156N", "IR3TIB01USM156N")}
HL = "https://api.hyperliquid.xyz/info"


def fred(folder: str, sid: str) -> pd.Series:
    s = pd.read_csv(f"{folder}/{sid}.csv", index_col=0, parse_dates=True).iloc[:, 0]
    s = pd.to_numeric(s, errors="coerce").dropna() / 100
    s.index = s.index + pd.offsets.MonthBegin(1)  # el dato de un mes se usa a partir del mes siguiente
    return s


def tstat(x: pd.Series) -> float:
    x = x.dropna()
    return x.mean() / (x.std() / math.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def part_a(backup: str, fred_dir: str) -> None:
    print("== A) Carry clásico 2004-2026 (Dukascopy + FRED)")
    legs = {}
    for pair, (base, quote) in RATES.items():
        d = fx_daily(fx_hourly(backup, pair))
        diff = (fred(fred_dir, base) - fred(fred_dir, quote)).reindex(d.index, method="ffill")
        side = np.sign(diff).fillna(0)
        days = d.index.to_series().diff().dt.days.fillna(1)
        held = side.shift(1).fillna(0)
        ret = held * (d.close.pct_change().fillna(0) + diff.shift(1).fillna(0) * days / 365)
        ret -= held.diff().abs().fillna(held.abs()) * COST[pair]
        legs[pair] = ret
        print(f"  {pair}: largo el {(side > 0).mean():.0%} de los días · diferencial medio {diff.abs().mean():.2%} "
              f"· anual {ret.mean() * 252:+.2%} · Sharpe {R.sharpe(ret, 252):.2f}")
    port = pd.DataFrame(legs).fillna(0).mean(axis=1)
    split = port.index[int(len(port) * R.DESIGN_FRAC)]
    val = port[split:]
    t, _ = R.monthly_t(val)
    cut = [0, len(port) // 3, 2 * len(port) // 3, len(port)]
    thirds = [R.sharpe(port.iloc[cut[i]:cut[i + 1]], 252) for i in range(3)]
    ok = R.sharpe(val, 252) > 0 and t > 2 and all(x > 0 for x in thirds)
    print(f"  Cartera: validación ({split.date()} →) anual {R.ann(val, 252):+.2%} · Sharpe {R.sharpe(val, 252):.2f} · "
          f"t mensual {t:.2f} · caída {R.maxdd(val):.0%} · tercios {' / '.join(f'{x:.2f}' for x in thirds)} → "
          f"{'PASA' if ok else 'no pasa'}")
    return ok


def post(body: dict):
    for k in range(6):
        try:
            req = urllib.request.Request(HL, data=json.dumps(body).encode(), headers={"content-type": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:  # noqa: BLE001
            time.sleep(2 ** k)
    raise RuntimeError(body)


def hl_data(coin: str, cache: str) -> tuple[pd.Series, pd.Series]:
    fn = os.path.join(cache, coin.replace(":", "_") + "_carry.json")
    if not os.path.exists(fn):
        start, now = int(pd.Timestamp("2025-06-01", tz="UTC").timestamp() * 1000), int(time.time() * 1000)
        fund, t = [], start
        while True:
            h = post({"type": "fundingHistory", "coin": coin, "startTime": t})
            if not h:
                break
            fund += h
            if len(h) < 500:
                break
            t = h[-1]["time"] + 1
            time.sleep(0.3)
        k = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "4h", "startTime": start, "endTime": now}})
        json.dump({"funding": [(x["time"], float(x["fundingRate"])) for x in fund],
                   "candles": [(x["t"], float(x["c"])) for x in k]}, open(fn, "w"))
    d = json.load(open(fn))
    f = pd.Series({pd.Timestamp(t, unit="ms", tz="UTC"): r for t, r in d["funding"]}).sort_index()
    c = pd.Series({pd.Timestamp(t, unit="ms", tz="UTC") + pd.Timedelta(hours=4): x for t, x in d["candles"]}).sort_index()
    return f, c


def part_b(cache: str, fred_dir: str) -> bool:
    print("\n== B) Carry con el funding de los perpetuos de Hyperliquid")
    legs, fund_net, costs = {}, 0.0, 0.0
    for pair, coin in PERP.items():
        f, c = hl_data(coin, cache)
        close = c[c.index.hour == 20]
        close.index = close.index.normalize()
        fd = f.groupby(f.index.floor("D") + pd.Timedelta(hours=0)).sum()
        # funding de cada día de decisión a decisión (20:00 → 20:00): se aproxima por día natural
        fd = fd.reindex(close.index).fillna(0)
        side = -np.sign(fd.rolling(7).sum())  # funding > 0: pagan los largos, cobran los cortos
        held = side.shift(1).fillna(0)
        ret = held * close.pct_change().fillna(0) - held * fd
        ret -= held.diff().abs().fillna(held.abs()) * COST[pair]
        legs[pair] = ret
        fund_net += float((-held * fd).sum())
        costs += float((held.diff().abs().fillna(held.abs()) * COST[pair]).sum())
        base, quote = RATES[pair]
        dif = (fred(fred_dir, base) - fred(fred_dir, quote)).reindex(close.index.tz_localize(None), method="ffill").mean()
        print(f"  {coin}: {len(close)} días desde {close.index[0].date()} · funding medio {f.mean() * 24 * 365:+.2%} al año "
              f"(positivo: pagan los largos) · diferencial de tipos del par {dif:+.2%} · cobrado neto {(-held * fd).sum():+.2%} "
              f"· cambios de lado {int(held.diff().abs().sum() / 2)} · neto {ret.sum():+.2%}")
    port = pd.DataFrame(legs).fillna(0).mean(axis=1)
    port = port[port.index >= port[port != 0].index[0]]
    half = port.index[len(port) // 2]
    a, b = port[port.index < half], port[port.index >= half]
    ok = a.mean() > 0 and b.mean() > 0 and fund_net > costs
    print(f"  Cartera: {len(port)} días · anual {port.mean() * 365:+.2%} · t {tstat(port):.2f} · mitades "
          f"{a.mean() * 365:+.2%} / {b.mean() * 365:+.2%} al año · funding cobrado {fund_net / 3:+.2%} frente a costes "
          f"{costs / 3:.2%} (por par, de media) → {'PASA' if ok else 'no pasa'}")
    return ok


def main() -> None:
    backup, fred_dir = sys.argv[1], sys.argv[2]
    cache = sys.argv[3] if len(sys.argv) > 3 else "/tmp/externos"
    os.makedirs(cache, exist_ok=True)
    a = part_a(backup, fred_dir)
    b = part_b(cache, fred_dir)
    print(f"\nVeredicto: A {'pasa' if a else 'no pasa'} · B {'pasa' if b else 'no pasa'} → "
          f"{'a papel' if a and b else 'no va a papel'}")


if __name__ == "__main__":
    main()
