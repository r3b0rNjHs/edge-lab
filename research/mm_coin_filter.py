"""¿Pierden menos las microtransacciones sin monedas recién listadas o con poco volumen? (idea `mm-filtro-monedas-nuevas`)

Uso:  python research/mm_coin_filter.py [carpeta con ledger.sqlite]

Regla (fijada en research/ideas.json ANTES de ejecutar este script, commit e66a890):
- Operaciones REALES cerradas de las versiones de microtransacciones (v2-v10, adaptativa y variantes del genoma), sin
  simular salidas: se quitan las que cumplen el filtro y se compara la suma neta de las que quedan con la de todas.
- Filtros (6): antigüedad del listado en OKX al entrar < 7 / < 14 / < 30 días; volumen en USDT de las 24 h ANTERIORES a
  la entrada (velas de 1 h de OKX, solo horas ya cerradas) < 10 / < 20 / < 50 M$.
- Pasa si: (a) en la v4 mejora en las DOS mitades con comisiones ×1 y ×2; (b) mejora en las dos mitades en ≥ 2/3 de las
  versiones con ≥ 30 operaciones; (c) quita ≥ la mitad de las pérdidas < −5 % y ≤ 30 % de la ganancia bruta de las
  ganadoras. Con < 30 pérdidas < −5 %: indicio.
"""

from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
OKX = "https://www.okx.com/api/v5"
BIG = -0.05
FILTERS = [("listado < 7 d", "age", 7), ("listado < 14 d", "age", 14), ("listado < 30 d", "age", 30),
           ("vol 24 h < 10 M$", "vol", 10e6), ("vol 24 h < 20 M$", "vol", 20e6), ("vol 24 h < 50 M$", "vol", 50e6)]


def get(client: httpx.Client, path: str, **params) -> list:
    for i in range(4):
        try:
            r = client.get(f"{OKX}{path}", params=params, timeout=20)
            d = r.json()
            if d.get("code") == "0":
                return d["data"]
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(1 + i)
    raise RuntimeError(f"OKX {path} {params}")


def list_time(client: httpx.Client, inst: str) -> float:
    d = get(client, "/public/instruments", instType="SWAP", instId=inst)
    return float(d[0]["listTime"]) / 1000 if d else np.nan


def hourly_quote_volume(client: httpx.Client, inst: str, start: float, end: float) -> pd.Series:
    """volCcyQuote (USDT) por hora, índice = inicio de la hora en segundos."""
    rows, after = [], int(end * 1000) + 3600_000
    while True:
        d = get(client, "/market/history-candles", instId=inst, bar="1H", after=after, limit=100)
        if not d:
            break
        rows += d
        after = int(d[-1][0])
        if after / 1000 < start:
            break
        time.sleep(0.15)
    s = pd.Series({int(r[0]) // 1000: float(r[7]) for r in rows if r[8] == "1"}).sort_index()
    return s


def load() -> pd.DataFrame:
    led = sqlite3.connect(f"file:{ROOT / 'ledger.sqlite'}?mode=ro", uri=True)
    t = pd.read_sql_query("SELECT strategy, inst, entry_ts, entry_px, qty, gross_ret, net_ret, fees, note "
                          "FROM round_trips WHERE strategy LIKE 'market_maker_%' AND status='closed'", led)
    t["fee_ret"] = t.fees / (t.entry_px * t.qty).abs()
    return t


def main() -> None:
    t = load()
    with httpx.Client(trust_env=True, headers={"User-Agent": "edge-lab-research"}) as client:
        lt = {i: list_time(client, i) for i in t.inst.unique()}
        vols = {i: hourly_quote_volume(client, i, g.entry_ts.min() - 26 * 3600, g.entry_ts.max())
                for i, g in t.groupby("inst")}
    t["age_d"] = [(e - lt[i]) / 86400 for i, e in zip(t.inst, t.entry_ts)]

    def vol24(i: str, e: float) -> float:
        s = vols[i]
        h0 = int(e // 3600 * 3600)  # hora en curso: aún no cerrada, no se usa
        w = s[(s.index >= h0 - 24 * 3600) & (s.index < h0)]
        return float(w.sum()) if len(w) >= 20 else np.nan

    t["vol24"] = [vol24(i, e) for i, e in zip(t.inst, t.entry_ts)]
    t["mitad"] = np.where(t.entry_ts <= t.entry_ts.median(), 1, 2)

    print(f"Operaciones: {len(t)} · versiones: {t.strategy.nunique()} · monedas: {t.inst.nunique()} · "
          f"pérdidas < −5 %: {int((t.net_ret < BIG).sum())} · sin volumen calculable: {int(t.vol24.isna().sum())}")
    coins = t.groupby("inst").agg(n=("net_ret", "size"), suma=("net_ret", "sum"), grandes=("net_ret", lambda x: int((x < BIG).sum())),
                                  dias_listado=("age_d", "min"), vol24_mediana_M=("vol24", lambda x: x.median() / 1e6))
    print("\n-- Por moneda (todas las versiones)")
    print(coins.sort_values("suma").to_string(float_format=lambda x: f"{x:.3f}"))
    big = t[t.net_ret < BIG].drop_duplicates(["inst", "note"]).copy()
    print("\n-- Pérdidas < −5 % (una por moneda y lado): días de listado y volumen 24 h previo")
    print(t[t.net_ret < BIG][["strategy", "inst", "note", "net_ret", "age_d", "vol24"]]
          .assign(vol24=lambda x: x.vol24 / 1e6).to_string(index=False, float_format=lambda x: f"{x:.3f}"))

    versions = [v for v, g in t.groupby("strategy") if len(g) >= 30]
    wins_gross = t.loc[t.net_ret > 0, "net_ret"].sum()
    print(f"\n-- Filtros (versiones con ≥ 30 operaciones: {len(versions)})")
    rows = []
    for name, kind, thr in FILTERS:
        drop = (t.age_d < thr) if kind == "age" else (t.vol24 < thr)
        drop = drop.fillna(False)
        res = {}
        for fm in (1, 2):
            net = t.net_ret - (fm - 1) * t.fee_ret
            res[fm] = net.where(~drop, 0.0)
            res[f"all{fm}"] = net
        def better(v: str) -> bool:
            m = t.strategy == v
            return all(res[fm][m & (t.mitad == h)].sum() > res[f"all{fm}"][m & (t.mitad == h)].sum()
                       for fm in (1, 2) for h in (1, 2))
        a = better("market_maker_v4")
        nb = sum(better(v) for v in versions)
        b = nb >= np.ceil(2 / 3 * len(versions))
        nbig = int((t.net_ret < BIG).sum())
        big_removed = int((drop & (t.net_ret < BIG)).sum())
        win_removed = t.loc[drop & (t.net_ret > 0), "net_ret"].sum() / wins_gross if wins_gross else 0
        c = big_removed >= nbig / 2 and win_removed <= 0.30
        m4 = t.strategy == "market_maker_v4"
        rows.append({"filtro": name, "quita_ops": int(drop.sum()), "quita_%": drop.mean() * 100,
                     "v4_todas": t.net_ret[m4].sum(), "v4_filtro": res[1][m4].sum(),
                     "total_todas": t.net_ret.sum(), "total_filtro": res[1].sum(),
                     "grandes_quitadas": f"{big_removed}/{nbig}", "ganancia_quitada_%": win_removed * 100,
                     "a_v4": "sí" if a else "no", "b_versiones": f"{nb}/{len(versions)}", "c": "sí" if c else "no",
                     "veredicto": "PASA (indicio)" if a and b and c else "no pasa"})
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:+.3f}"))
    print("  Indicio siempre que haya < 30 pérdidas < −5 %. Muchas versiones comparten las mismas entradas: no son independientes.")


if __name__ == "__main__":
    main()
