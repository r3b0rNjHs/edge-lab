"""¿Pierden menos las microtransacciones sin monedas coreanas o con prima coreana alta? (idea `mm-filtro-corea`)

Uso (desde la raíz):  python research/mm_filtro_corea.py ../edge-lab-backup/ledger/round_trips.sql
                   o: python research/mm_filtro_corea.py data/ledger.sqlite

Regla fijada en research/ideas.json antes de ejecutar esto (22-12-2026). Mismo método y aprobación que
research/mm_coin_filter.py. Prima relativa = (Bithumb / OKX) / (BTC Bithumb / BTC OKX) − 1 en el último cierre de
Bithumb (15:00 UTC) anterior a la entrada; precio de OKX = cierre de la vela de 1 h que acaba a las 15:00 UTC.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

BIG = -0.05
H, DAY = 3600, 86400
BT = "https://api.bithumb.com/v1"
OKX = "https://www.okx.com/api/v5/market/history-candles"


def get(url: str):
    for k in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edge-lab-research"}),
                                        timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(1 + 2 * k)
    return None


def load(src: Path) -> pd.DataFrame:
    if src.suffix == ".sql":
        c = sqlite3.connect(":memory:")
        c.executescript(src.read_text())
    else:
        c = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
    t = pd.read_sql_query("SELECT strategy, inst, entry_ts, entry_px, qty, gross_ret, net_ret, fees, note "
                          "FROM round_trips WHERE strategy LIKE 'market_maker_%' AND status='closed' "
                          "AND inst LIKE '%-USDT-SWAP'", c)
    t["fee_ret"] = t.fees / (t.entry_px * t.qty).abs()
    t["side"] = np.sign(t.qty)
    return t


def bithumb_closes(coin: str, start: float, end: float) -> dict[int, float]:
    """Cierre diario de Bithumb → segundos UTC del cierre (15:00 UTC)."""
    to = datetime.fromtimestamp(end + 2 * DAY, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    d = get(f"{BT}/candles/days?market=KRW-{coin}&count=200&to={to}") or []
    out = {}
    for c in d if isinstance(d, list) else []:
        s = datetime.fromisoformat(c["candle_date_time_utc"]).replace(tzinfo=timezone.utc)
        ts = int((s + timedelta(days=1)).timestamp())
        if start - 3 * DAY <= ts <= end + DAY:
            out[ts] = float(c["trade_price"])
    return out


def okx_close_at(inst: str, ts_list: list[int]) -> dict[int, float]:
    """Cierre de la vela de 1 h de OKX que acaba en cada ts (abre a ts − 1 h)."""
    out = {}
    for ts in ts_list:
        d = get(f"{OKX}?instId={inst}&bar=1H&limit=1&after={(ts - H) * 1000 + 1}") or {}
        rows = d.get("data") or []
        if rows and int(rows[0][0]) // 1000 == ts - H:
            out[ts] = float(rows[0][4])
        time.sleep(0.12)
    return out


def main() -> None:
    src = Path(sys.argv[1] if len(sys.argv) > 1 else "data/ledger.sqlite")
    t = load(src)
    start, end = float(t.entry_ts.min()), float(t.entry_ts.max())
    up = {m["market"].split("-")[1] for m in get("https://api.upbit.com/v1/market/all") if m["market"].startswith("KRW-")}
    bt = {m["market"].split("-")[1] for m in get(f"{BT}/market/all") if m["market"].startswith("KRW-")}
    t["coin"] = t.inst.str.split("-").str[0]
    t["krw"] = t.coin.isin(up | bt)
    closes = {c: bithumb_closes(c, start, end) for c in sorted(set(t.coin) & bt | {"BTC"})}
    days = sorted(closes["BTC"])
    okx = {c: okx_close_at(f"{c}-USDT-SWAP", sorted(closes[c])) for c in closes}
    prem = {}
    for c in closes:
        if c == "BTC":
            continue
        for ts, p in closes[c].items():
            if ts in okx[c] and ts in okx["BTC"] and ts in closes["BTC"]:
                prem[(c, ts)] = (p / okx[c][ts]) / (closes["BTC"][ts] / okx["BTC"][ts]) - 1

    def last_prem(c: str, e: float) -> float:
        prev = [ts for ts in days if ts <= e]
        return prem.get((c, prev[-1]), np.nan) if prev else np.nan

    t["prem"] = [last_prem(c, e) for c, e in zip(t.coin, t.entry_ts)]
    t["mitad"] = np.where(t.entry_ts <= t.entry_ts.median(), 1, 2)
    print(f"Operaciones: {len(t)} · versiones: {t.strategy.nunique()} · monedas: {t.coin.nunique()} "
          f"({t[t.krw].coin.nunique()} cotizan en won) · pérdidas < −5 %: {int((t.net_ret < BIG).sum())} · "
          f"con prima calculada: {int(t.prem.notna().sum())}")
    print(f"Del {datetime.fromtimestamp(start, timezone.utc):%d-%m %H:%M} al {datetime.fromtimestamp(end, timezone.utc):%d-%m %H:%M} UTC")
    g = t.groupby("coin").agg(n=("net_ret", "size"), suma=("net_ret", "sum"), krw=("krw", "first"),
                              prima_med=("prem", "median"), grandes=("net_ret", lambda x: int((x < BIG).sum())))
    print("\n-- Por moneda")
    print(g.sort_values("suma").to_string(float_format=lambda x: f"{x:+.3f}"))
    print("\n-- Pérdidas < −5 %")
    print(t[t.net_ret < BIG][["strategy", "coin", "side", "net_ret", "krw", "prem"]]
          .to_string(index=False, float_format=lambda x: f"{x:+.3f}"))

    filters = [("cotiza en won", t.krw), ("prima ≥ +5 %", t.prem >= 0.05), ("prima ≥ +10 %", t.prem >= 0.10),
               ("|prima| ≥ 5 %", t.prem.abs() >= 0.05), ("largos con prima ≥ +5 %", (t.prem >= 0.05) & (t.side > 0))]
    versions = [v for v, gg in t.groupby("strategy") if len(gg) >= 30]
    wins = t.loc[t.net_ret > 0, "net_ret"].sum()
    nbig = int((t.net_ret < BIG).sum())
    rows = []
    for name, drop in filters:
        drop = drop.fillna(False)
        res = {}
        for fm in (1, 2):
            net = t.net_ret - (fm - 1) * t.fee_ret
            res[fm], res[f"all{fm}"] = net.where(~drop, 0.0), net

        def better(v: str) -> bool:
            m = t.strategy == v
            return all(res[fm][m & (t.mitad == h)].sum() > res[f"all{fm}"][m & (t.mitad == h)].sum()
                       for fm in (1, 2) for h in (1, 2))
        a = better("market_maker_v4")
        nb = sum(better(v) for v in versions)
        b = nb >= np.ceil(2 / 3 * len(versions))
        big_removed = int((drop & (t.net_ret < BIG)).sum())
        win_removed = t.loc[drop & (t.net_ret > 0), "net_ret"].sum() / wins if wins else 0
        c = big_removed >= nbig / 2 and win_removed <= 0.30
        m4 = t.strategy == "market_maker_v4"
        rows.append({"filtro": name, "quita_ops": int(drop.sum()), "quita_%": drop.mean() * 100,
                     "suma_quitada": t.net_ret[drop].sum(), "v4_todas": t.net_ret[m4].sum(), "v4_filtro": res[1][m4].sum(),
                     "total_todas": t.net_ret.sum(), "total_filtro": res[1].sum(),
                     "grandes": f"{big_removed}/{nbig}", "ganancia_quitada_%": win_removed * 100,
                     "a": "sí" if a else "no", "b": f"{nb}/{len(versions)}", "c": "sí" if c else "no",
                     "veredicto": ("PASA" + (" (indicio)" if nbig < 30 else "")) if a and b and c else "no pasa"})
    print(f"\n-- Filtros (versiones con ≥ 30 operaciones: {len(versions)})")
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:+.3f}"))
    print("  Muchas versiones comparten las mismas entradas: no son independientes.")


if __name__ == "__main__":
    main()
