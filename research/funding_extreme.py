"""¿Se da la vuelta el precio tras un funding extremo? (idea `funding-extremo`, territorio «sucesos»)

Uso:  python research/funding_extreme.py [--cache carpeta]

Regla (fijada en research/ideas.json ANTES de mirar los datos, commit 6d38ce9):
- Perpetuos USDT de OKX con volumen 24 h ≥ 5 M$ hoy (supervivencia: no están los retirados). Funding liquidado ~90 días
  y velas de 1 h.
- Suceso en cada liquidación T: funding normalizado a 8 h ≥ +X → corto; ≤ −X → largo. X ∈ {0,05 %, 0,1 %, 0,2 %}.
- Entrada a la apertura de la vela que empieza en T; salida al cierre a las H ∈ {8, 24, 72} h. Resultado = precio +
  funding cobrado/pagado durante la posición − costes (×1: 20 pb ida y vuelta; ×2: 40 pb). Una posición a la vez.
- Elegir la mejor de 9 en una mitad, probarla sin tocar en la otra, en los dos sentidos. Pasa si en los dos: media > 0
  con ×1 y ×2; t ≥ 2 sobre medias diarias; ≥ 100 sucesos y ≥ 30 días; positiva en ≥ la mitad de las monedas con ≥ 3
  sucesos; ninguna moneda > 30 % de la ganancia.
"""

from __future__ import annotations

import argparse
import itertools
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

OKX = "https://www.okx.com/api/v5"
XS, HS = (0.0005, 0.001, 0.002), (8, 24, 72)
COST = 0.0020
MIN_VOL = 5e6


def get(path: str, **params) -> list:
    q = urllib.parse.urlencode(params)
    for attempt in range(6):
        try:
            req = urllib.request.Request(f"{OKX}{path}?{q}", headers={"User-Agent": "edge-lab-research"})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.load(r)
            if d.get("code") == "0":
                return d["data"]
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1 + attempt * 2)
    raise SystemExit(f"OKX no responde: {path} {params}")


def universe() -> list[str]:
    t = get("/market/tickers", instType="SWAP")
    return sorted(x["instId"] for x in t if x["instId"].endswith("-USDT-SWAP")
                  and float(x["volCcy24h"]) * float(x["last"]) >= MIN_VOL)


def funding(inst: str) -> pd.DataFrame:
    rows, after = [], None
    while True:
        p = {"instId": inst, "limit": 100} | ({"after": after} if after else {})
        d = get("/public/funding-rate-history", **p)
        if not d:
            break
        rows += [(int(x["fundingTime"]) // 1000, float(x["realizedRate"] or x["fundingRate"])) for x in d]
        after = d[-1]["fundingTime"]
        time.sleep(0.12)
    f = pd.DataFrame(rows, columns=["t", "rate"]).drop_duplicates("t").sort_values("t").reset_index(drop=True)
    gap = f.t.diff().shift(-1).fillna(f.t.diff()).clip(lower=3600) / 3600
    f["rate8"] = f.rate * 8 / gap
    return f


def candles(inst: str, t0: int) -> pd.DataFrame:
    rows, after = {}, None
    while True:
        p = {"instId": inst, "bar": "1H", "limit": 100} | ({"after": after} if after else {})
        d = get("/market/history-candles", **p)
        if not d:
            break
        for c in d:
            if c[8] == "1":
                rows[int(c[0]) // 1000] = (float(c[1]), float(c[4]))
        after = d[-1][0]
        if int(after) // 1000 < t0:
            break
        time.sleep(0.12)
    return pd.DataFrame.from_dict(rows, orient="index", columns=["o", "c"]).sort_index()


def load(cache: Path) -> dict[str, tuple[pd.DataFrame, pd.DataFrame]]:
    cache.mkdir(parents=True, exist_ok=True)
    out = {}
    insts = universe()
    print(f"Perpetuos USDT con volumen ≥ 5 M$: {len(insts)}")
    for k, inst in enumerate(insts):
        pf, pc = cache / f"{inst}.funding.csv", cache / f"{inst}.1h.csv"
        if pf.exists() and pc.exists():
            f, c = pd.read_csv(pf), pd.read_csv(pc, index_col=0)
        else:
            f = funding(inst)
            c = candles(inst, int(f.t.min()) - 3600) if len(f) else pd.DataFrame(columns=["o", "c"])
            f.to_csv(pf, index=False)
            c.to_csv(pc)
        out[inst] = (f, c)
        if k % 20 == 0:
            print(f"  {k + 1}/{len(insts)} {inst}: {len(f)} liquidaciones, {len(c)} velas")
    return out


def events(data, x: float, h: int) -> pd.DataFrame:
    rows = []
    for inst, (f, c) in data.items():
        if c.empty or f.empty:
            continue
        busy = -1
        for r in f.itertuples():
            if r.t <= busy or abs(r.rate8) < x:
                continue
            side = -1 if r.rate8 > 0 else 1
            t_exit = r.t + (h - 1) * 3600  # vela que cierra a T + h
            if r.t not in c.index or t_exit not in c.index:
                continue
            px = side * (c.at[t_exit, "c"] / c.at[r.t, "o"] - 1)
            held = f[(f.t > r.t) & (f.t <= r.t + h * 3600)].rate.sum()
            rows.append((inst, r.t, side, r.rate8, px, -side * held))
            busy = r.t + h * 3600
    return pd.DataFrame(rows, columns=["inst", "t", "side", "rate8", "px", "fund"])


def daily_t(e: pd.DataFrame, cost: float) -> tuple[float, int]:
    dm = (e.px + e.fund - cost).groupby(e.t // 86400).mean()
    n = len(dm)
    return (float(dm.mean() / (dm.std(ddof=1) / np.sqrt(n))) if n > 1 and dm.std() > 0 else 0.0), n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/funding"))
    data = load(ap.parse_args().cache)
    ev = {(x, h): events(data, x, h) for x, h in itertools.product(XS, HS)}
    allt = pd.concat([e.t for e in ev.values()])
    cut = float(ev[(min(XS), min(HS))].t.median())
    print(f"Desde {pd.Timestamp(allt.min(), unit='s'):%d/%m/%Y} · corte entre mitades {pd.Timestamp(cut, unit='s'):%d/%m/%Y %H:%M} UTC")

    grid = []
    for (x, h), e in ev.items():
        row = {"X_%": x * 100, "H_h": h}
        for k, m in ((1, e.t <= cut), (2, e.t > cut)):
            s = e[m]
            net = s.px + s.fund - COST
            tt, nd = daily_t(s, COST)
            row |= {f"n{k}": len(s), f"dias{k}": nd, f"media{k}_%": net.mean() * 100 if len(s) else np.nan,
                    f"precio{k}_%": s.px.mean() * 100 if len(s) else np.nan,
                    f"funding{k}_%": s.fund.mean() * 100 if len(s) else np.nan, f"t{k}": tt}
        grid.append(row)
    g = pd.DataFrame(grid)
    print("\n== Las 9 configuraciones (media neta por suceso con costes ×1; precio y funding por separado)")
    print(g.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))

    verdict = []
    for tr, te in ((1, 2), (2, 1)):
        cand = g[g[f"n{tr}"] >= 30]
        if cand.empty:
            print(f"\n{tr}→{te}: sin configuraciones con ≥ 30 sucesos")
            verdict.append(False)
            continue
        b = cand.sort_values(f"media{tr}_%", ascending=False).iloc[0]
        e = ev[(b["X_%"] / 100, int(b.H_h))]
        s = e[(e.t > cut) if te == 2 else (e.t <= cut)]
        m1, m2 = (s.px + s.fund - COST).mean(), (s.px + s.fund - 2 * COST).mean()
        tt, nd = daily_t(s, COST)
        per = (s.px + s.fund - COST).groupby(s.inst)
        coins = per.mean()[per.size() >= 3]
        gains = per.sum()
        top = float(gains.max() / gains[gains > 0].sum()) if (gains > 0).any() else 1.0
        ok = (m1 > 0 and m2 > 0 and tt >= 2 and len(s) >= 100 and nd >= 30 and len(coins) > 0
              and (coins > 0).mean() >= 0.5 and top <= 0.30)
        verdict.append(ok)
        print(f"\n{tr}→{te}: elegida X={b['X_%']:.2f} % H={int(b.H_h)} h (en {tr}: {b[f'media{tr}_%']:+.3f} %) → en {te}: "
              f"n={len(s)} · días {nd} · ×1 {m1 * 100:+.3f} % · ×2 {m2 * 100:+.3f} % · t diario {tt:+.2f} · "
              f"monedas positivas {int((coins > 0).sum())}/{len(coins)} · mayor moneda {top:.0%} → "
              f"{'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("  Límites: solo monedas vivas hoy (supervivencia); deslizamiento supuesto de 10 pb ida y vuelta; las monedas"
          " se mueven juntas (por eso el t se calcula por días).")


if __name__ == "__main__":
    main()
