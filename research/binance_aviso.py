"""¿Avisa Binance antes de que OKX se mueva en las monedas de las microtransacciones? (idea `binance-aviso-mm`, §58)

Uso:  python research/binance_aviso.py [--cache carpeta]

Regla fijada en research/ideas.json ANTES de mirar los datos (commit 9014238). Datos: operaciones de OKX (archivo diario
público de okx.com/cdn, días en hora de Pekín) y aggTrades de Binance USDT-M (data.binance.vision), 14-12 a 20-12-2026 UTC.
Precio = último trade de cada segundo.
- Golpe en OKX: |p(t)/p(t−10 s) − 1| ≥ 1 %, uno por moneda cada 60 s.
- Aviso: |p_Binance(t)/p_Binance(t−5 s) − 1| ≥ 0,5 %; retira las órdenes 30 s.
- Golpe avisado: aviso del mismo sentido entre 30 s y 1 s antes del segundo en que OKX cruza el 0,5 % desde p(t−10 s).
- PASA si en 14-17 y en 18-20 por separado: ≥ 30 golpes, ≥ 50 % avisados y órdenes retiradas ≤ 5 % del tiempo.
"""

from __future__ import annotations

import argparse
import io
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

COINS = ["JELLYJELLY", "O", "TRUTH", "CAP", "RESOLV", "WOO", "GRVT", "NOT", "WLD", "ZIL", "ARX"]
D0, D1 = date(2026, 12, 14), date(2026, 12, 21)  # [D0, D1) en UTC
T0 = int(pd.Timestamp(D0).timestamp())
T1 = int(pd.Timestamp(D1).timestamp())
SPLIT = int(pd.Timestamp(date(2026, 12, 18)).timestamp())
HIT, WIN, ALARM, AWIN, PULL, HALF = 0.01, 10, 0.005, 5, 30, 0.005


def fetch(url: str) -> bytes | None:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edge-lab-research"}),
                                    timeout=120) as r:
            return r.read()
    except Exception:  # noqa: BLE001
        return None


def per_second(cache: Path, name: str, urls: list[str], tcol: str, pcol: str) -> pd.Series:
    f = cache / f"{name}.csv.gz"
    if f.exists():
        s = pd.read_csv(f, index_col=0).iloc[:, 0]
    else:
        parts = []
        for u in urls:
            raw = fetch(u)
            if raw is None:
                print(f"    falta {u.rsplit('/', 1)[-1]}")
                continue
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                df = pd.read_csv(z.open(z.namelist()[0]), usecols=[tcol, pcol])
            sec = df[tcol].to_numpy() // 1000
            parts.append(pd.Series(df[pcol].to_numpy(), index=sec).groupby(level=0).last())
        s = pd.concat(parts).groupby(level=0).last() if parts else pd.Series(dtype=float)
        s.to_csv(f, compression="gzip")
    s = s[(s.index >= T0) & (s.index < T1)]
    return s.reindex(range(T0, T1)).ffill()


def load(cache: Path, coin: str) -> tuple[pd.Series, pd.Series]:
    days = [D0 + timedelta(d) for d in range((D1 - D0).days)]
    okx_days = days + [D1]  # los archivos de OKX van en hora de Pekín (UTC+8)
    okx = per_second(cache, f"okx_{coin}", [
        f"https://www.okx.com/cdn/okex/traderecords/trades/daily/{d:%Y%m%d}/{coin}-USDT-SWAP-trades-{d:%Y-%m-%d}.zip"
        for d in okx_days], "created_time", "price")
    bn = per_second(cache, f"bn_{coin}", [
        f"https://data.binance.vision/data/futures/um/daily/aggTrades/{coin}USDT/{coin}USDT-aggTrades-{d:%Y-%m-%d}.zip"
        for d in days], "transact_time", "price")
    return okx, bn


def study(coin: str, okx: pd.Series, bn: pd.Series) -> tuple[list[dict], pd.Series]:
    po, pb = okx.to_numpy(), bn.to_numpy()
    r10 = po[WIN:] / po[:-WIN] - 1
    rb = np.full(len(pb), np.nan)
    rb[AWIN:] = pb[AWIN:] / pb[:-AWIN] - 1
    up, dn = rb >= ALARM, rb <= -ALARM
    pulled = np.zeros(len(pb), bool)
    for i in np.flatnonzero(up | dn):
        pulled[i:i + PULL] = True
    rows, last = [], -10**9
    for j in np.flatnonzero(np.abs(np.nan_to_num(r10)) >= HIT):
        t = j + WIN
        if t - last < 60:
            continue
        last = t
        d = 1 if r10[j] > 0 else -1
        ref = po[t - WIN]
        seg = d * (po[t - WIN:t + 1] / ref - 1)
        xo = t - WIN + int(np.argmax(seg >= HALF))
        a = up if d > 0 else dn
        warned = bool(a[max(0, xo - PULL):max(0, xo - 1) + 1].any()) if xo >= 1 else False
        refb = pb[t - WIN]
        segb = d * (pb[t - WIN - 60:t + 61] / refb - 1) if t - WIN - 60 >= 0 and t + 61 <= len(pb) else np.array([])
        later = np.flatnonzero(segb[60:] >= HALF) if len(segb) else np.array([])
        lead = (xo - (t - WIN + int(later[0]))) if len(later) else np.nan
        rows.append({"coin": coin, "t": T0 + t, "dir": d, "warned": warned, "lead_s": lead,
                     "bn_move10": d * (pb[t] / pb[t - WIN] - 1) if not np.isnan(pb[t - WIN]) else np.nan})
    return rows, pd.Series(pulled, index=okx.index)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/binance_aviso"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    rows, pulls = [], {}
    for coin in COINS:
        okx, bn = load(cache, coin)
        r, p = study(coin, okx, bn)
        rows += r
        pulls[coin] = p
        print(f"  {coin}: golpes {len(r)} · avisados {sum(x['warned'] for x in r)} · retirado "
              f"{p[p.index < SPLIT].mean():.1%} / {p[p.index >= SPLIT].mean():.1%}")
    e = pd.DataFrame(rows)
    verdict = []
    for name, m, pm in (("14-17", e.t < SPLIT, lambda s: s[s.index < SPLIT]),
                        ("18-20", e.t >= SPLIT, lambda s: s[s.index >= SPLIT])):
        s = e[m]
        pull = float(np.mean([pm(p).mean() for p in pulls.values()]))
        w = s.warned.mean() if len(s) else 0.0
        ok = len(s) >= 30 and w >= 0.5 and pull <= 0.05
        verdict.append(ok)
        print(f"\n{name}: golpes {len(s)} · avisados {w:.0%} · órdenes retiradas {pull:.1%} del tiempo · adelanto "
              f"mediano de Binance {s.lead_s.median():+.0f} s (positivo = Binance antes; {s.lead_s.notna().mean():.0%} "
              f"con cruce en Binance) · Binance acompaña en los 10 s: {s.bn_move10.median():+.2%} mediana → "
              f"{'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    if len(e):
        print("\nAdelanto (s) de Binance, reparto:", e.lead_s.describe().round(1).to_dict())
        print("Por moneda:")
        print(e.groupby("coin").agg(golpes=("t", "size"), avisados=("warned", "mean"),
                                    adelanto=("lead_s", "median")).round(2).to_string())


if __name__ == "__main__":
    main()
