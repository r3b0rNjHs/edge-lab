"""¿Las microtransacciones pierden más en monedas con euforia en Coinbase o Corea? (idea mm-euforia, regla fijada el 25-12-2026).

Uso:  python research/mm_euforia.py LEDGER.sqlite [--cache carpeta]

Para cada operación cerrada de las market_maker: la última foto diaria ANTERIOR a la entrada de la prima relativa a BTC
(Coinbase: cierre de las 00:00 UTC; Bithumb: cierre de las 15:00 UTC), con el cierre horario del perpetuo de OKX a esa hora
como referencia mundial. Euforia = Coinbase ≥ +5 % o Bithumb ≥ +15 %.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sqlite3
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

DAY, H = 86400, 3600
CB_UP, BT_UP, HIT = 0.05, 0.15, -0.05


def get(url: str):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edge-lab-research"}), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):  # la moneda no existe en ese exchange: no reintentar
                return None
            time.sleep(1 + 2 * k)
        except Exception:  # noqa: BLE001
            time.sleep(1 + 2 * k)
    return None


def cached(cache: Path, name: str, fn):
    f = cache / name
    if f.exists():
        return {int(k): v for k, v in json.loads(f.read_text()).items()}
    d = fn()
    f.write_text(json.dumps(d))
    return {int(k): v for k, v in d.items()}


def base_of(inst: str) -> str:
    if inst.startswith("HL:"):
        return inst[3:]
    if inst.startswith("PF_"):
        return inst[3:].removesuffix("USD")
    return re.split(r"[-_]", inst)[0]


def okx_hourly(coin: str, t0: float, t1: float) -> dict:
    """Cierre horario del perpetuo de OKX → {segundos UTC del cierre: precio}."""
    out, after = {}, int(t1 * 1000)
    while True:
        d = get(f"https://www.okx.com/api/v5/market/history-candles?instId={coin}-USDT-SWAP&bar=1H&limit=100&after={after}")
        rows = (d or {}).get("data") or []
        if not rows:
            break
        for r in rows:
            out[str(int(r[0]) // 1000 + H)] = float(r[4])
        after = int(rows[-1][0])
        if after / 1000 < t0:
            break
        time.sleep(0.12)
    return out


def coinbase_daily(coin: str, t0: float, t1: float) -> dict:
    s = datetime.fromtimestamp(t0, timezone.utc)
    e = datetime.fromtimestamp(t1, timezone.utc)
    d = get(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles?granularity=86400"
            f"&start={s:%Y-%m-%dT%H:%M:%SZ}&end={e:%Y-%m-%dT%H:%M:%SZ}")
    return {str(int(r[0]) + DAY): float(r[4]) for r in d} if isinstance(d, list) else {}


def bithumb_daily(coin: str, t1: float) -> dict:
    to = datetime.fromtimestamp(t1, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    d = get(f"https://api.bithumb.com/v1/candles/days?market=KRW-{coin}&count=40&to={to}")
    out = {}
    for c in d if isinstance(d, list) else []:
        st = datetime.fromisoformat(c["candle_date_time_utc"]).replace(tzinfo=timezone.utc)
        out[str(int((st + timedelta(days=1)).timestamp()))] = float(c["trade_price"])
    return out


def last_before(series: dict, ts: float):
    ks = [k for k in series if k <= ts]
    return max(ks) if ks else None


def prem(venue: dict, okx: dict, vbtc: dict, obtc: dict, ts: float):
    k = last_before(venue, ts)
    if k is None or k not in vbtc or k not in okx or k not in obtc or (ts - k) > 2 * DAY:
        return None
    return (venue[k] / okx[k]) / (vbtc[k] / obtc[k]) - 1


def stats(v):
    n = [a for a, _ in v]
    if not n:
        return None
    m = sum(n) / len(n)
    var = sum((a - m) ** 2 for a in n) / max(1, len(n) - 1)
    return {"n": len(n), "m": m, "var": var, "hit": sum(a <= HIT for a in n) / len(n), "usd": sum(a * u for a, u in v)}


def welch(a, b):
    if not a or not b or a["n"] < 2 or b["n"] < 2:
        return float("nan")
    return (a["m"] - b["m"]) / math.sqrt(a["var"] / a["n"] + b["var"] / b["n"])


def line(lab, s):
    return f"{lab:34s} {s['n']:6d} ops · media {s['m']*100:+.3f} % · golpes {s['hit']*100:4.1f} % · $ {s['usd']:+8.2f}" if s else f"{lab:34s} —"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ledger", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/mm_euforia"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(a.ledger)
    rows = c.execute("SELECT strategy, inst, entry_ts, net_ret, qty*entry_px, note FROM round_trips "
                     "WHERE strategy LIKE 'market_maker%' AND exit_ts IS NOT NULL ORDER BY entry_ts").fetchall()
    t0, t1 = rows[0][2] - 4 * DAY, rows[-1][2] + DAY
    coins = sorted({base_of(r[1]) for r in rows} | {"BTC"})
    tag = f"{int(t0)//DAY}_{int(t1)//DAY}"
    okx = {k: cached(a.cache, f"okx_{k}_{tag}.json", lambda k=k: okx_hourly(k, t0, t1)) for k in coins}
    cb = {k: cached(a.cache, f"cb_{k}_{tag}.json", lambda k=k: coinbase_daily(k, t0, t1)) for k in coins}
    bt = {k: cached(a.cache, f"bt_{k}_{tag}.json", lambda k=k: bithumb_daily(k, t1)) for k in coins}
    print(f"{len(rows)} operaciones · {len(coins)-1} monedas · con OKX {sum(1 for k in coins if okx[k])} · "
          f"en Coinbase {sum(1 for k in coins if cb[k])} · en Bithumb {sum(1 for k in coins if bt[k])}")
    groups = defaultdict(list)
    per = defaultdict(lambda: defaultdict(list))
    for strat, inst, ts, net, usd, note in rows:
        k = base_of(inst)
        pc = prem(cb[k], okx[k], cb["BTC"], okx["BTC"], ts) if cb[k] else None
        pb = prem(bt[k], okx[k], bt["BTC"], okx["BTC"], ts) if bt[k] else None
        if pc is not None and abs(pc) > 0.5:
            pc = None  # nombres repetidos en otro exchange (mismo filtro que el laboratorio)
        if pb is not None and abs(pb) > 0.5:
            pb = None
        side = "corto" if (note or "").startswith("short") else "largo"
        e_cb, e_bt = pc is not None and pc >= CB_UP, pb is not None and pb >= BT_UP
        eu = e_cb or e_bt
        groups["euforia" if eu else "resto"].append((net, usd))
        groups[f"{'euforia' if eu else 'resto'} · {side}"].append((net, usd))
        if e_cb:
            groups["euforia Coinbase"].append((net, usd))
        if e_bt:
            groups["euforia Bithumb"].append((net, usd))
        if pc is None and pb is None:
            groups["sin prima medible"].append((net, usd))
        per[strat]["eu" if eu else "re"].append((net, usd))
    S = {k: stats(v) for k, v in groups.items()}
    for k in ("euforia", "resto", "euforia · largo", "resto · largo", "euforia · corto", "resto · corto",
              "euforia Coinbase", "euforia Bithumb", "sin prima medible"):
        print(line(k, S.get(k)))
    eu, re_ = S.get("euforia"), S.get("resto")
    print(f"t de Welch (euforia − resto): {welch(eu, re_):+.2f}")
    print("\npor estrategia (euforia | resto):")
    worse = 0
    for s, d in sorted(per.items()):
        e, r = stats(d["eu"]), stats(d["re"])
        if e and r and e["n"] >= 5:
            w = e["m"] < r["m"] and e["hit"] >= r["hit"]
            worse += w
            print(f"  {s:26s} {e['n']:4d} ops {e['m']*100:+.3f} % golpes {e['hit']*100:4.1f} % | {r['n']:5d} ops {r['m']*100:+.3f} % "
                  f"golpes {r['hit']*100:4.1f} %{'  ← peor' if w else ''}")
    if eu and re_:
        ok = {"≥ 30 con euforia": eu["n"] >= 30, "t ≤ −2": welch(eu, re_) <= -2,
              "golpes ×2": re_["hit"] > 0 and eu["hit"] >= 2 * re_["hit"], "≥ 3 estrategias peor": worse >= 3,
              "quitarlas no cuesta": eu["usd"] < 0}
        print("\nregla:", " · ".join(f"{k} {'sí' if v else 'no'}" for k, v in ok.items()),
              "→", "PASA" if all(ok.values()) else "NO PASA")


if __name__ == "__main__":
    main()
