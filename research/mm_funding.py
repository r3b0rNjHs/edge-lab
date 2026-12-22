"""¿Pierden más las microtransacciones en monedas con funding extremo? (idea mm-filtro-funding, regla fijada el 22-12-2026)

Uso:  python research/mm_funding.py <ledger.sqlite de la copia> [--cache carpeta]

Marcada = |último funding liquidado de OKX antes de la entrada, normalizado a 8 h| ≥ 0,2 %. Operaciones de papel de v2-v12 y
gemelos, sin repetir moneda, lado y tramo de 5 min entre versiones (cuenta la primera). Corte por la mediana de la entrada.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

UMBRAL = 0.002
OUT = ("market_maker", "market_maker_adapt")  # v1 y la adaptativa


def base(inst: str) -> str:
    return inst[3:].removesuffix("USD") if inst.startswith("PF_") else inst.split("-")[0]


def funding(c: httpx.Client, cache: Path, coin: str, since_ms: int) -> pd.DataFrame:
    f = cache / f"{coin}.json"
    if f.exists():
        rows = json.loads(f.read_text())
    else:
        rows, after = [], ""
        while True:
            for k in range(6):
                r = c.get("https://www.okx.com/api/v5/public/funding-rate-history",
                          params={"instId": f"{coin}-USDT-SWAP", "limit": 100} | ({"after": after} if after else {}))
                if r.status_code != 429:
                    break
                time.sleep(1 + k)
            j = r.json()
            if j.get("code") not in ("0", "51001"):  # 51001: el contrato no existe
                raise RuntimeError(f"{coin}: {j}")
            d = j.get("data") or []
            rows += [[int(x["fundingTime"]), float(x["realizedRate"] or x["fundingRate"])] for x in d]
            time.sleep(0.2)
            if len(d) < 100 or int(d[-1]["fundingTime"]) < since_ms:
                break
            after = d[-1]["fundingTime"]
        f.write_text(json.dumps(rows))
    d = pd.DataFrame(rows, columns=["ms", "rate"]).sort_values("ms")
    d["n8"] = d.rate * 8 / (d.ms.diff() / 3.6e6)
    return d.dropna()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ledger")
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/mm_funding"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(f"file:{a.ledger}?mode=ro", uri=True)
    d = pd.read_sql("select strategy, inst, entry_ts, net_ret, fees, qty*entry_px as notional, note from round_trips "
                    "where strategy like 'market_maker%' and net_ret is not null", con)
    d = d[~d.strategy.isin(OUT)].sort_values("entry_ts")
    n0 = len(d)
    d["coin"] = d.inst.map(base)
    d["side"] = d.note.str.split().str[0]
    print("Lados:", d.side.value_counts().to_dict())
    d["slot"] = (d.entry_ts // 300).astype(int)
    d = d.drop_duplicates(["coin", "side", "slot"]).reset_index(drop=True)
    since = int((d.entry_ts.min() - 3 * 86400) * 1000)
    with httpx.Client(timeout=30) as c:
        fr = {x: funding(c, a.cache, x, since) for x in sorted(d.coin.unique())}
    val = []
    for r in d.itertuples():
        f = fr[r.coin]
        i = f.ms.searchsorted(r.entry_ts * 1000, side="right") - 1 if len(f) else -1
        val.append(f.n8.iloc[i] if i >= 0 and r.entry_ts * 1000 - f.ms.iloc[i] < 9 * 3.6e6 else np.nan)
    d["f8"] = val
    miss = d.f8.isna()
    print(f"Operaciones: {n0} · sin repetir: {len(d)} · sin dato de funding: {miss.sum()} (media {d[miss].net_ret.mean():+.3%})")
    d = d[~miss].copy()
    d["x2"] = d.net_ret - d.fees / d.notional
    d["hit"] = d.f8.abs() >= UMBRAL
    cut = d.entry_ts.median()
    print(f"Corte: {pd.to_datetime(cut, unit='s')} · pérdidas ≤ −5 %: {(d.net_ret <= -.05).sum()}, "
          f"marcadas {(d[d.hit].net_ret <= -.05).sum()}")
    ok = True
    for lab, h in (("total", d), ("mitad 1", d[d.entry_ts < cut]), ("mitad 2", d[d.entry_ts >= cut])):
        m, r = h[h.hit], h[~h.hit]
        trim = h.drop(m.net_ret.nsmallest(3).index)
        t_all, t_rest = trim.net_ret.mean(), trim[~trim.hit].net_ret.mean()
        print(f"{lab}: todas {len(h)} {h.net_ret.mean():+.3%} (×2 {h.x2.mean():+.3%}) · no marcadas {len(r)} "
              f"{r.net_ret.mean():+.3%} (×2 {r.x2.mean():+.3%}) · marcadas {len(m)} en {m.coin.nunique()} monedas "
              f"{m.net_ret.mean():+.3%} (≤ −5 %: {(m.net_ret <= -.05).sum()} de {(h.net_ret <= -.05).sum()}) · "
              f"sin las 3 peores marcadas: {t_all:+.3%} → {t_rest:+.3%}")
        ok &= t_rest > t_all
        if lab != "total":
            ok &= (len(m) >= 30 and r.net_ret.mean() > h.net_ret.mean() and r.x2.mean() > h.x2.mean()
                   and m.net_ret.mean() < 0)
    big = int((d.net_ret <= -.05).sum())
    print("Marcadas por moneda:")
    g = d[d.hit].groupby("coin").net_ret.agg(["size", "mean", "min", "sum"]).sort_values("sum")
    print(g.to_string(float_format=lambda v: f"{v:+.3%}"))
    print("Tasa de pérdidas ≤ −5 %: marcadas "
          f"{(d[d.hit].net_ret <= -.05).mean():.2%} · resto {(d[~d.hit].net_ret <= -.05).mean():.2%}")
    print(f"\nVeredicto: {('PASA' if big >= 30 else 'indicio') if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
