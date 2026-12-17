"""¿Se adelanta OKX a Hyperliquid, o al revés, en la misma moneda? (idea `adelanto-exchanges`)

Uso:  python research/lead_lag.py [--cache carpeta]

Regla fijada en research/ideas.json antes de mirar (commit 4729760): 20 monedas de más volumen en Hyperliquid con perpetuo
en OKX; velas de 1 min. Si el que va delante se mueve ≥ X en el minuto t, se opera el otro en el mismo sentido de la
apertura de t+1 al cierre de t+H. X ∈ {20, 40, 80} pb, H ∈ {1, 3, 5}, dos sentidos. Costes ×1: HL 13 pb, OKX 14 pb.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HL = "https://api.hyperliquid.xyz/info"
OKX = "https://www.okx.com/api/v5"
XS = (0.002, 0.004, 0.008)
HS = (1, 3, 5)
COST = {"HL": 0.0013, "OKX": 0.0014}


def post(body: dict):
    req = urllib.request.Request(HL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def get(url: str, **params):
    req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def coins() -> list[str]:
    meta, ctx = post({"type": "metaAndAssetCtxs"})
    vol = sorted(((float(c.get("dayNtlVlm") or 0), u["name"]) for u, c in zip(meta["universe"], ctx)), reverse=True)
    okx = {x["instId"] for x in get(f"{OKX}/public/instruments", instType="SWAP")["data"]}
    return [n for _, n in vol if f"{n}-USDT-SWAP" in okx][:20]


def hl_1m(coin: str) -> pd.DataFrame:
    now = int(time.time() * 1000)
    d = post({"type": "candleSnapshot", "req": {"coin": coin, "interval": "1m", "startTime": now - 5000 * 60_000,
                                                "endTime": now}})
    return pd.DataFrame({"o": [float(c["o"]) for c in d], "c": [float(c["c"]) for c in d]},
                        index=[int(c["t"]) // 1000 for c in d])


def okx_1m(inst: str, t0: int) -> pd.DataFrame:
    rows, after = {}, ""
    while True:
        p = {"instId": inst, "bar": "1m", "limit": 100}
        if after:
            p["after"] = after
        d = get(f"{OKX}/market/history-candles", **p).get("data") or []
        if not d:
            break
        for c in d:
            rows[int(c[0]) // 1000] = (float(c[1]), float(c[4]))
        after = d[-1][0]
        if int(after) // 1000 < t0:
            break
        time.sleep(0.11)
    return pd.DataFrame.from_dict(rows, orient="index", columns=["o", "c"]).sort_index()


def trades(lead: pd.DataFrame, fol: pd.DataFrame, x: float, h: int) -> pd.DataFrame:
    """Operaciones en `fol` cuando `lead` se mueve ≥ x en un minuto. Índices: minutos comunes consecutivos."""
    idx = lead.index.intersection(fol.index)
    lr = (lead.c / lead.o - 1).reindex(idx)
    out = []
    for t in idx[np.abs(lr.values) >= x]:
        a, b = t + 60, t + 60 * h
        if a in fol.index and b in fol.index:
            out.append((t, np.sign(lr.at[t]) * (fol.at[b, "c"] / fol.at[a, "o"] - 1)))
    return pd.DataFrame(out, columns=["t", "ret"])


def hourly_t(t: np.ndarray, net: np.ndarray) -> float:
    s = pd.Series(net).groupby(t // 3600).mean()
    return float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))) if len(s) > 1 and s.std() > 0 else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/leadlag"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    data = {}
    for c in coins():
        p = cache / f"{c}.pkl"
        if p.exists():
            data[c] = pd.read_pickle(p)
            continue
        h = hl_1m(c)
        o = okx_1m(f"{c}-USDT-SWAP", int(h.index.min()))
        data[c] = (h, o)
        pd.to_pickle(data[c], p)
        print(f"  {c}: HL {len(h)} min · OKX {len(o)} min", flush=True)
    corr = []
    for c, (h, o) in data.items():
        idx = h.index.intersection(o.index)
        rh, ro = (h.c / h.o - 1).reindex(idx), (o.c / o.o - 1).reindex(idx)
        corr.append({"moneda": c, "mismo min": rh.corr(ro), "OKX→HL t+1": ro.corr(rh.shift(-1)),
                     "HL→OKX t+1": rh.corr(ro.shift(-1))})
    print("\n-- Correlación de rendimientos de 1 min (informativo)")
    print(pd.DataFrame(corr).to_string(index=False, float_format=lambda v: f"{v:+.3f}"))

    all_t = sorted({t for h, o in data.values() for t in h.index})
    cut = all_t[len(all_t) // 2]
    rows, sets = [], {}
    for direction, (li, fi, venue) in {"OKX→HL": (1, 0, "HL"), "HL→OKX": (0, 1, "OKX")}.items():
        for x in XS:
            for hh in HS:
                tr = pd.concat([trades(v[li], v[fi], x, hh) for v in data.values()], ignore_index=True)
                tr["net"] = tr.ret - COST[venue]
                key = f"{direction} ≥{x * 1e4:.0f} pb {hh} min"
                sets[key] = (tr, COST[venue])
                for k, m in ((1, tr.t <= cut), (2, tr.t > cut)):
                    s = tr[m]
                    rows.append({"config": key, "mitad": k, "n": len(s), "media_pb": s.net.mean() * 1e4,
                                 "mediana_pb": s.net.median() * 1e4, "t": hourly_t(s.t.values, s.net.values)})
    tab = pd.DataFrame(rows)
    print(f"\n== Corte: {pd.Timestamp(cut, unit='s'):%d/%m %H:%M} UTC · costes ×1")
    print(tab.to_string(index=False, float_format=lambda v: f"{v:+.2f}"))
    verdict = []
    for tr_, te in ((1, 2), (2, 1)):
        best = tab[(tab.mitad == tr_) & (tab.n >= 10)].sort_values("media_pb", ascending=False).iloc[0].config
        tr, cost = sets[best]
        s = tr[(tr.t <= cut) if te == 1 else (tr.t > cut)]
        n1, n2 = s.net.values, s.net.values - cost
        g = n1[n1 > 0]
        top = float(g.max() / g.sum()) if len(g) else 1.0
        t = hourly_t(s.t.values, n1)
        ok = len(s) >= 40 and n1.mean() > 0 and n2.mean() > 0 and t >= 2 and np.median(n1) > 0 and top <= 0.25
        verdict.append(ok)
        print(f"\n{tr_}→{te}: elegida {best} → n={len(s)} · ×1 {n1.mean() * 1e4:+.1f} pb · ×2 {n2.mean() * 1e4:+.1f} pb"
              f" · mediana {np.median(n1) * 1e4:+.1f} pb · t {t:+.2f} · mayor {top:.0%} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("  Límites: ~3,5 días de velas de Hyperliquid; las velas de 1 min no dicen en qué segundo se movió cada"
          " exchange; entrada al precio de apertura (sin cola ni spread real).")


if __name__ == "__main__":
    sys.exit(main())
