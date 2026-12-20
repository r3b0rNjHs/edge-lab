"""Corto tras los avisos de Upbit (prudencia, vigilancia, retirada) — idea `upbit-retiradas-corto`.

Regla fijada antes en research/ideas.json (commit «Investigador: regla fijada para upbit-retiradas-corto»):
- Sucesos: avisos de edge-lab-backup/externos/upbit_avisos.jsonl desde 2020-01-01 con «유의 촉구» (aviso),
  «유의 종목 지정» sin «기간 연장» ni «해제» (vigilancia) o «거래지원 종료» (retirada; fuera las de mercados BTC/USDT/ETH
  que no mencionen KRW). Una vez por moneda y tipo cada 7 días.
- Corto en el perpetuo USDT de Binance a la apertura de la primera vela de 1 h tras el aviso; salida a H ∈ {1, 24, 72} h.
  Resultado = −movimiento + funding real − costes (×1 = 20 pb, ×2 = 40 pb ida y vuelta).
- 4 grupos × 3 plazos = 12 configuraciones. Corte por la mediana de la fecha; la mejor de una mitad se prueba en la
  otra, en los dos sentidos. Pasa si en las dos: media > 0 con ×1 y ×2, mediana > 0, t por días ≥ 2, ≥ 30 sucesos,
  ninguna moneda > 30 % de la ganancia.

Uso: python research/upbit_retiradas_corto.py ../edge-lab-backup
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import binance_funding, binance_klines, binance_symbols  # noqa: E402

HS = (1, 24, 72)
COST = {1: 0.0020, 2: 0.0040}
TIPOS = ("aviso", "vigilancia", "retirada")


def tipo(t: str) -> str | None:
    if "유의 촉구" in t:
        return "aviso"
    if ("유의 종목 지정" in t or "유의종목 지정" in t) and "기간 연장" not in t and "해제" not in t:
        return "vigilancia"
    if "거래지원 종료" in t or "거래 지원 종료" in t:
        if re.search(r"/(BTC|USDT|ETH)\b|(BTC|USDT|ETH) 마켓", t) and "KRW" not in t:
            return None
        return "retirada"
    return None


def sucesos(copia: Path) -> pd.DataFrame:
    rows = []
    for line in (copia / "externos" / "upbit_avisos.jsonl").read_text(encoding="utf-8").splitlines():
        a = json.loads(line)
        t = a.get("title", "")
        k = tipo(t)
        if not k:
            continue
        ts = datetime.fromisoformat(a.get("first_listed_at") or a["listed_at"]).astimezone(timezone.utc)
        if ts < datetime(2020, 1, 1, tzinfo=timezone.utc):
            continue
        syms = re.findall(r"\(([A-Z0-9]{1,15})\)", t)
        if not syms and k == "retirada":
            head = re.split(r"\s*거래\s?지원 종료", t)[0]
            syms = re.findall(r"\b([A-Z0-9]{2,15})\b", head)
        rows += [{"ts": pd.Timestamp(ts), "sym": s, "tipo": k, "title": t} for s in dict.fromkeys(syms)]
    ev = pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)
    keep, last = [], {}
    for i, r in ev.iterrows():
        key = (r.sym, r.tipo)
        if key in last and r.ts - last[key] < pd.Timedelta(days=7):
            continue
        last[key] = r.ts
        keep.append(i)
    return ev.loc[keep].reset_index(drop=True)


def month_span(ts: pd.Timestamp, hours: int) -> tuple[str, str]:
    return ts.strftime("%Y-%m-%d"), (ts + pd.Timedelta(hours=hours + 2)).strftime("%Y-%m-%d")


def medir(ev: pd.DataFrame) -> pd.DataFrame:
    perps = set(binance_symbols())
    out = []
    for r in ev.itertuples():
        bsym = next((s for s in (f"{r.sym}USDT", f"1000{r.sym}USDT") if s in perps), None)
        if not bsym:
            continue
        start, end = month_span(r.ts, max(HS))
        k = binance_klines(bsym, "1h", start, end)
        entry_t = r.ts.floor("h") + pd.Timedelta(hours=1)  # la primera vela que empieza DESPUÉS del aviso
        if k.empty or entry_t not in k.index:
            continue
        btc = binance_klines("BTCUSDT", "1h", start, end)
        fund = binance_funding(bsym, start, end)
        p0 = k.loc[entry_t, "open"]
        row = {"ts": r.ts, "sym": r.sym, "tipo": r.tipo, "bsym": bsym}
        for h in HS:
            exit_t = entry_t + pd.Timedelta(hours=h - 1)
            if exit_t not in k.index:
                row[f"r{h}"] = np.nan
                continue
            p1 = k.loc[exit_t, "close"]
            f = fund[(fund.index > entry_t) & (fund.index <= exit_t + pd.Timedelta(hours=1))].rate.sum() if len(fund) else 0.0
            row[f"r{h}"] = -(p1 / p0 - 1) + f  # el corto cobra el funding positivo
            if entry_t in btc.index and exit_t in btc.index:
                row[f"b{h}"] = btc.loc[exit_t, "close"] / btc.loc[entry_t, "open"] - 1
        out.append(row)
    return pd.DataFrame(out)


def stats(d: pd.DataFrame, h: int, c: int) -> dict:
    x = d[f"r{h}"].dropna() - COST[c]
    if len(x) < 2:
        return {"n": len(x), "mean": np.nan, "med": np.nan, "t": np.nan, "top": np.nan}
    days = x.groupby(d.loc[x.index, "ts"].dt.date).mean()
    t = days.mean() / days.std(ddof=1) * np.sqrt(len(days)) if len(days) > 1 and days.std(ddof=1) > 0 else np.nan
    by = x.groupby(d.loc[x.index, "sym"]).sum()
    top = by.max() / x.sum() if x.sum() > 0 else np.nan
    return {"n": len(x), "mean": x.mean(), "med": x.median(), "t": t, "top": top}


def grupo(d: pd.DataFrame, g: str) -> pd.DataFrame:
    return d if g == "todos" else d[d.tipo == g]


def main(copia: Path) -> None:
    ev = sucesos(copia)
    print(f"sucesos: {len(ev)} · " + " · ".join(f"{t} {int((ev.tipo == t).sum())}" for t in TIPOS))
    d = medir(ev)
    print(f"con perpetuo de Binance: {len(d)} · " + " · ".join(f"{t} {int((d.tipo == t).sum())}" for t in TIPOS))
    cut = d.ts.sort_values().iloc[len(d) // 2]
    halves = {"1": d[d.ts < cut], "2": d[d.ts >= cut]}
    print(f"corte: {cut:%Y-%m-%d}")
    configs = [(g, h) for g in ("todos",) + TIPOS for h in HS]
    print("\nTodas las configuraciones (×1; media, mediana, t por días, n):")
    for g, h in configs:
        s = [stats(grupo(halves[k], g), h, 1) for k in "12"]
        print(f"  {g:10s} {h:3d} h | " + " | ".join(
            f"{x['mean']*100:+.2f} % med {x['med']*100:+.2f} t {x['t']:+.2f} n {x['n']}" for x in s))
    for a, b in (("1", "2"), ("2", "1")):
        best = max(configs, key=lambda gh: np.nan_to_num(stats(grupo(halves[a], gh[0]), gh[1], 1)["mean"], nan=-9))
        s1, s2 = stats(grupo(halves[b], best[0]), best[1], 1), stats(grupo(halves[b], best[0]), best[1], 2)
        ok = (s1["mean"] > 0 and s2["mean"] > 0 and s1["med"] > 0 and s1["t"] >= 2 and s1["n"] >= 30
              and (np.isnan(s1["top"]) or s1["top"] <= 0.3))
        print(f"\nElegida en {a}: {best} → prueba en {b}: ×1 {s1['mean']*100:+.2f} % ×2 {s2['mean']*100:+.2f} % "
              f"mediana {s1['med']*100:+.2f} % t {s1['t']:+.2f} n {s1['n']} top {s1['top']:.2f} → "
              f"{'cumple' if ok else 'no cumple'}")
    print("\nInformativo (todos, ×1): cubierto con BTC y 2025-2026")
    for h in HS:
        if f"b{h}" in d:
            hed = (d[f"r{h}"] + d[f"b{h}"]).dropna() - COST[1]
            print(f"  {h:3d} h cubierto: {hed.mean()*100:+.2f} % med {hed.median()*100:+.2f} n {len(hed)}")
        rec = d[d.ts >= "2025-01-01"]
        s = stats(rec, h, 1)
        print(f"  {h:3d} h 2025-26: {s['mean']*100:+.2f} % med {s['med']*100:+.2f} t {s['t']:+.2f} n {s['n']}")
    print("\nPeores y mejores (72 h, ×1):")
    z = d.dropna(subset=["r72"]).sort_values("r72")
    for r in pd.concat([z.head(5), z.tail(5)]).itertuples():
        print(f"  {r.ts:%Y-%m-%d %H:%M} {r.sym:8s} {r.tipo:10s} 1 h {r.r1*100:+.1f} % 24 h {r.r24*100:+.1f} % 72 h {r.r72*100:+.1f} %")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "../edge-lab-backup"))
