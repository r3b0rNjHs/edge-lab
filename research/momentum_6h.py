"""¿Anticipa el movimiento de las últimas horas el de las siguientes? (idea `momento-6h`, mejora 6 del plan)

Uso:  python research/momentum_6h.py [--cache carpeta]

Regla fijada en research/ideas.json antes de mirar (commit 06779b1): 30 perpetuos de OKX, velas de 1 h, 180 días.
Cada 6 h: sign(r_L) (momento) o −sign(r_L) (reversión), L ∈ {6, 24, 72} h, mantenida H ∈ {6, 24} h. Costes 20/40 pb.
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

OKX = "https://www.okx.com/api/v5"
LS, HS = (6, 24, 72), (6, 24)
COST = 0.0020
DAYS = 180


def get(path: str, **params):
    for attempt in range(5):
        try:
            req = urllib.request.Request(f"{OKX}{path}?{urllib.parse.urlencode(params)}",
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)["data"]
        except Exception:  # noqa: BLE001
            time.sleep(2 + 2 * attempt)
    return []


def universe() -> list[str]:
    t = [x for x in get("/market/tickers", instType="SWAP") if x["instId"].endswith("-USDT-SWAP") and x.get("last")]
    t.sort(key=lambda x: -float(x.get("volCcy24h") or 0) * float(x["last"]))
    return [x["instId"] for x in t[:30]]


def hourly(inst: str, cache: Path) -> pd.Series:
    p = cache / f"{inst}.csv"
    if p.exists():
        return pd.read_csv(p, index_col=0).iloc[:, 0]
    rows, after, t0 = {}, "", time.time() - DAYS * 86400 - 4 * 86400
    while True:
        prm = {"instId": inst, "bar": "1H", "limit": 100}
        if after:
            prm["after"] = after
        d = get("/market/history-candles", **prm)
        if not d:
            break
        for c in d:
            if c[8] == "1":  # solo velas cerradas
                rows[int(c[0]) // 1000] = float(c[4])
        after = d[-1][0]
        if int(after) / 1000 < t0:
            break
        time.sleep(0.11)
    s = pd.Series(rows, name="c").sort_index()
    s.to_csv(p)
    return s


def trades(close: pd.Series, L: int, H: int, sign: int) -> pd.DataFrame:
    """Operaciones de una moneda: en cada hora múltiplo de 6 (UTC), posición sign·signo(r_L) durante H horas."""
    idx = close.index
    t = idx[(idx % (6 * 3600) == 0)]
    out = []
    for x in t:
        a, b, e = x - L * 3600, x, x + H * 3600
        if a in close.index and e in close.index:
            r = close[b] / close[a] - 1
            if r != 0:
                out.append((x, sign * np.sign(r) * (close[e] / close[b] - 1)))
    return pd.DataFrame(out, columns=["t", "ret"])


def daily_t(t: np.ndarray, net: np.ndarray) -> float:
    s = pd.Series(net).groupby(t // 86400).mean()
    return float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))) if len(s) > 1 and s.std() > 0 else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/momentum6h"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    data = {}
    for inst in universe():
        data[inst] = hourly(inst, cache)
        print(f"  {inst}: {len(data[inst])} h", flush=True)
    allt = sorted({t for s in data.values() for t in s.index})
    cut = allt[len(allt) // 2]
    print(f"Monedas {len(data)} · {pd.Timestamp(allt[0], unit='s'):%d/%m/%Y} → {pd.Timestamp(allt[-1], unit='s'):%d/%m/%Y}"
          f" · corte {pd.Timestamp(cut, unit='s'):%d/%m/%Y}")
    sets, rows = {}, []
    for name, sign in (("momento", 1), ("reversión", -1)):
        for L in LS:
            for H in HS:
                tr = pd.concat([trades(s, L, H, sign).assign(inst=i) for i, s in data.items()], ignore_index=True)
                tr["net"] = tr.ret - COST
                key = f"{name} L={L} h H={H} h"
                sets[key] = tr
                for k, m in ((1, tr.t <= cut), (2, tr.t > cut)):
                    s = tr[m]
                    rows.append({"config": key, "mitad": k, "n": len(s), "media_pb": s.net.mean() * 1e4,
                                 "bruto_pb": s.ret.mean() * 1e4, "t": daily_t(s.t.values, s.net.values)})
    tab = pd.DataFrame(rows)
    print("\n== Costes ×1 (20 pb por operación)")
    print(tab.to_string(index=False, float_format=lambda v: f"{v:+.2f}"))
    verdict = []
    for tr_, te in ((1, 2), (2, 1)):
        best = tab[tab.mitad == tr_].sort_values("media_pb", ascending=False).iloc[0].config
        s = sets[best]
        s = s[(s.t <= cut) if te == 1 else (s.t > cut)]
        n1, n2 = s.net.values, s.net.values - COST
        by = s.groupby("inst").net.mean()
        pos = (by > 0).mean()
        g = s.groupby("inst").net.sum()
        top = float(g[g > 0].max() / g[g > 0].sum()) if (g > 0).any() else 1.0
        t = daily_t(s.t.values, n1)
        ok = n1.mean() > 0 and n2.mean() > 0 and t >= 2 and pos >= 0.6 and top <= 0.25
        verdict.append(ok)
        print(f"\n{tr_}→{te}: elegida {best} → n={len(s)} · ×1 {n1.mean() * 1e4:+.1f} pb · ×2 {n2.mean() * 1e4:+.1f} pb"
              f" · t {t:+.2f} · monedas positivas {pos:.0%} · mayor moneda {top:.0%} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    # informativo: después de las peores 24 h del mercado
    px = pd.DataFrame(data).dropna()
    mkt24 = px.pct_change(24).mean(axis=1)
    fwd24 = (px.shift(-24) / px - 1).mean(axis=1)
    worst = mkt24 <= mkt24.quantile(0.10)
    print(f"\n-- Informativo: tras el 10 % de peores 24 h del mercado (caída media {mkt24[worst].mean():+.2%}), las 24 h"
          f" siguientes: {fwd24[worst].mean():+.2%} de media (resto de horas: {fwd24[~worst].mean():+.2%})")
    print("Límites: 180 días; 30 monedas con más volumen HOY (sesgo de supervivencia); sin funding; cada señal paga costes"
          " completos aunque la posición no cambie.")


if __name__ == "__main__":
    sys.exit(main())
