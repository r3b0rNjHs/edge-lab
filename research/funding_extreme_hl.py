"""Confirmación fuera de muestra de `funding-extremo` en Hyperliquid (idea `funding-extremo-hl`).

Uso:  python research/funding_extreme_hl.py [--cache carpeta]

Regla (fijada en research/ideas.json ANTES de mirar estos datos, commit dd46715): configuración ÚNICA elegida en OKX y
sin tocar: funding a 8 h (horario × 8) ≥ +0,2 % → corto; ≤ −0,2 % → largo; entrada a la apertura de la vela de 1 h de la
liquidación; salida a las 72 h; precio + funding − costes (×1 20 pb, ×2 40 pb); una posición a la vez por moneda.
Perpetuos de Hyperliquid con volumen diario ≥ 5 M$ hoy, SOLO hasta el 14-09-2026. Pasa si: media > 0 con ×1 y ×2;
t ≥ 2 sobre medias diarias; ≥ 100 sucesos y ≥ 30 días; ≥ la mitad de las monedas con ≥ 3 sucesos positivas; ninguna
moneda > 30 % de la ganancia; y media > 0 en cada mitad del periodo.
Hyperliquid solo sirve las últimas ~5.000 velas por moneda: el periodo real empieza hacia el 23-05-2026.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.funding_extreme import COST, daily_t  # noqa: E402

HL = "https://api.hyperliquid.xyz/info"
X, H = 0.002, 72
END = 1789430400  # 15-09-2026 00:00 UTC: nada desde aquí (es lo que se vio en OKX)
MIN_VOL = 5e6


def post(body: dict):
    for attempt in range(6):
        try:
            req = urllib.request.Request(HL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(2 + attempt * 3)
    raise SystemExit(f"Hyperliquid no responde: {body}")


def universe() -> list[str]:
    meta, ctx = post({"type": "metaAndAssetCtxs"})
    return sorted(u["name"] for u, c in zip(meta["universe"], ctx)
                  if not u.get("isDelisted") and float(c.get("dayNtlVlm") or 0) >= MIN_VOL)


def funding(coin: str, t0: int) -> pd.DataFrame:
    rows, start = [], t0 * 1000
    while True:
        d = post({"type": "fundingHistory", "coin": coin, "startTime": start, "endTime": END * 1000})
        if not d:
            break
        rows += [(int(x["time"]) // 1000 // 3600 * 3600, float(x["fundingRate"])) for x in d]
        start = int(d[-1]["time"]) + 1
        if len(d) < 500:
            break
        time.sleep(0.2)
    f = pd.DataFrame(rows, columns=["t", "rate"]).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    f["rate8"] = f.rate * 8
    return f


def candles(coin: str) -> pd.DataFrame:
    d = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h", "startTime": 0,
                                                 "endTime": (END + 4 * 86400) * 1000}})
    return pd.DataFrame({"o": [float(x["o"]) for x in d], "c": [float(x["c"]) for x in d]},
                        index=[int(x["t"]) // 1000 for x in d]).sort_index()


def events(coin: str, f: pd.DataFrame, c: pd.DataFrame) -> list[tuple]:
    out, busy = [], -1
    for r in f.itertuples():
        if r.t <= busy or abs(r.rate8) < X or r.t + H * 3600 > END:
            continue
        t_exit = r.t + (H - 1) * 3600
        if r.t not in c.index or t_exit not in c.index:
            continue
        side = -1 if r.rate8 > 0 else 1
        px = side * (c.at[t_exit, "c"] / c.at[r.t, "o"] - 1)
        held = f[(f.t > r.t) & (f.t <= r.t + H * 3600)].rate.sum()
        out.append((coin, r.t, side, r.rate8, px, -side * held))
        busy = r.t + H * 3600
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/funding_hl"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    coins = universe()
    print(f"Perpetuos de Hyperliquid con volumen ≥ 5 M$: {len(coins)}")
    rows = []
    for coin in coins:
        pf, pc = cache / f"{coin}.funding.csv", cache / f"{coin}.1h.csv"
        if pf.exists() and pc.exists():
            f, c = pd.read_csv(pf), pd.read_csv(pc, index_col=0)
        else:
            c = candles(coin)
            f = funding(coin, int(c.index.min()) - 3600) if len(c) else pd.DataFrame(columns=["t", "rate", "rate8"])
            f.to_csv(pf, index=False)
            c.to_csv(pc)
        if len(c) and len(f):
            rows += events(coin, f, c[c.index < END + 3 * 86400])
    e = pd.DataFrame(rows, columns=["inst", "t", "side", "rate8", "px", "fund"])
    if e.empty:
        print("Sin sucesos.")
        return
    print(f"Periodo: {pd.Timestamp(e.t.min(), unit='s'):%d/%m/%Y} → {pd.Timestamp(e.t.max(), unit='s'):%d/%m/%Y} · "
          f"sucesos {len(e)} (cortos {int((e.side < 0).sum())}, largos {int((e.side > 0).sum())})")
    net1, net2 = e.px + e.fund - COST, e.px + e.fund - 2 * COST
    tt, nd = daily_t(e, COST)
    per = net1.groupby(e.inst)
    coins_ok = per.mean()[per.size() >= 3]
    gains = per.sum()
    top = float(gains.max() / gains[gains > 0].sum()) if (gains > 0).any() else 1.0
    mid = e.t.median()
    h1, h2 = net1[e.t <= mid].mean(), net1[e.t > mid].mean()
    print(f"Media neta ×1 {net1.mean() * 100:+.3f} % (precio {e.px.mean() * 100:+.3f} %, funding {e.fund.mean() * 100:+.3f} %) · "
          f"×2 {net2.mean() * 100:+.3f} % · t diario {tt:+.2f} ({nd} días)")
    print(f"Por mitades: {h1 * 100:+.3f} % y {h2 * 100:+.3f} % · monedas positivas {int((coins_ok > 0).sum())}/{len(coins_ok)}"
          f" · mayor moneda {top:.0%}")
    print(f"Cortos: {net1[e.side < 0].mean() * 100:+.3f} % (n {int((e.side < 0).sum())}) · "
          f"largos: {net1[e.side > 0].mean() * 100:+.3f} % (n {int((e.side > 0).sum())})")
    print("\n-- Por moneda (≥ 3 sucesos)")
    print(pd.DataFrame({"n": per.size(), "media_%": per.mean() * 100, "suma_%": per.sum() * 100})
          .query("n >= 3").sort_values("suma_%").to_string(float_format=lambda v: f"{v:+.2f}"))
    ok = (net1.mean() > 0 and net2.mean() > 0 and tt >= 2 and len(e) >= 100 and nd >= 30 and len(coins_ok) > 0
          and (coins_ok > 0).mean() >= 0.5 and top <= 0.30 and h1 > 0 and h2 > 0)
    print(f"\n== Veredicto: {'PASA' if ok else 'no pasa'}")
    print("  Límites: supervivencia (solo monedas vivas hoy); 10 pb de deslizamiento supuestos; monedas correlacionadas.")


if __name__ == "__main__":
    main()
