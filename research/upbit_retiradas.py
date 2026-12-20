"""Avisos malos de Upbit → corto (idea upbit-retiradas, regla fijada antes en research/ideas.json).

Uso (desde la raíz del repositorio):
    python research/upbit_retiradas.py --copia ../edge-lab-backup [--cache /tmp/listing_spot]

Sucesos: el primer aviso malo de cada episodio de una moneda en Upbit («유의 촉구» llamada a la cautela, «거래 유의 종목
지정» moneda de riesgo, «거래지원 종료» retirada), sin otro aviso malo de esa moneda en los 90 días anteriores. Precio:
perpetuo que ya cotizaba 10 min antes (research/listing_spot.prices: Binance, Bybit, OKX). Entrada a la apertura del
minuto siguiente a aviso + 120 s. Solo corto, 4 horizontes, coste 0,20 % ida y vuelta (×1) y 0,40 % (×2).
Regla: H elegida en la mitad 1, medida en la 2: media neta ×1 > 0 con t ≥ 2, ×2 > 0, mediana > 0; al revés > 0; últimos
12 meses > 0. Informativo: por tipo y el largo tras «지정 해제» (fin de la etiqueta de riesgo).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import binance_symbols  # noqa: E402
from research.funding_extreme import daily_t  # noqa: E402
from research.listing_spot import HS, LAG, prices  # noqa: E402

COST = 0.0020
EXCL = ("정정", "변경", "연기", "사유", "출금")
LAST12 = datetime(2025, 12, 19).timestamp()


def kind(t: str) -> str | None:
    if any(x in t for x in EXCL):
        return None
    if "유의 촉구" in t:
        return "cautela"
    if "유의 종목 지정" in t and "해제" in t:
        return "liberada"
    if "유의 종목 지정" in t and "연장" not in t:
        return "riesgo"
    if "거래지원 종료" in t or "거래 지원 종료" in t:
        return "retirada"
    return None


def events(copia: Path) -> pd.DataFrame:
    rows = []
    for line in (copia / "externos" / "upbit_avisos.jsonl").read_text(encoding="utf-8").splitlines():
        a = json.loads(line)
        t = a.get("title", "")
        k = kind(t)
        if k is None:
            continue
        ts = datetime.fromisoformat(a.get("first_listed_at") or a["listed_at"]).timestamp()
        if ts < datetime(2020, 1, 1).timestamp():
            continue
        for s in dict.fromkeys(re.findall(r"\(([A-Z0-9]{1,15})\)", t)):
            rows.append({"ts": ts, "sym": s, "tipo": k, "title": t})
    ev = pd.DataFrame(rows).sort_values("ts").reset_index(drop=True)
    bad = ev[ev.tipo != "liberada"]
    keep, last = [], {}
    for r in bad.itertuples():
        if r.sym not in last or r.ts - last[r.sym] > 90 * 86400:
            keep.append(r.Index)
        last[r.sym] = r.ts
    return pd.concat([ev.loc[keep], ev[ev.tipo == "liberada"]]).sort_values("ts").reset_index(drop=True)


def measure(ev: pd.DataFrame, cache: Path) -> pd.DataFrame:
    p = cache / "upbit_retiradas_moves.csv"
    if p.exists():
        return pd.read_csv(p)
    binance = set(binance_symbols(cache))
    out = []
    for k, r in enumerate(ev.itertuples()):
        t = float(r.ts)
        try:
            got = prices(r.sym, t, binance, cache)
        except Exception as e:  # noqa: BLE001
            print(f"  {r.sym}: {type(e).__name__}")
            got = None
        if got is not None:
            venue, m = got
            before = int(t // 60 * 60) - 600
            e_min = int((t + LAG) // 60 * 60) + (60 if (t + LAG) % 60 else 0)
            if before in m.index and e_min in m.index:
                entry = m.at[e_min, "o"]
                row = {"ts": t, "sym": r.sym, "tipo": r.tipo, "venue": venue, "entry": entry}
                pre, last = int(t // 60 * 60) - 3600, int(t // 60 * 60) - 60
                row["pre_60m"] = m.at[last, "c"] / m.at[pre, "o"] - 1 if pre in m.index and last in m.index else np.nan
                for name, h in HS.items():
                    x = e_min + h - 60
                    sub = m.loc[(m.index <= x) & (m.index >= x - 600)]
                    row[name] = sub.c.iloc[-1] / entry - 1 if len(sub) else np.nan
                out.append(row)
        if k % 20 == 0:
            print(f"  {k + 1}/{len(ev)} {pd.Timestamp(t, unit='s'):%d/%m/%Y} {r.tipo} {r.sym}: medidos {len(out)}",
                  flush=True)
    d = pd.DataFrame(out)
    d.to_csv(p, index=False)
    return d


def stats(x: pd.Series, ts: pd.Series, cost: float = COST) -> dict:
    x = x.dropna()
    ts = ts.loc[x.index]
    n = x - cost
    tt, _ = daily_t(pd.DataFrame({"t": ts, "px": x, "fund": 0.0}), cost)
    return {"n": len(x), "media": n.mean() * 100, "mediana": n.median() * 100, "t": tt,
            "x2": (x - 2 * cost).mean() * 100,
            "sin5": (n.sort_values().iloc[:-5].mean() * 100) if len(n) > 5 else np.nan}


def fmt(s: dict) -> str:
    return (f"n={s['n']} · media {s['media']:+.2f} % · mediana {s['mediana']:+.2f} % · t {s['t']:+.2f} · "
            f"×2 {s['x2']:+.2f} % · sin los 5 mejores {s['sin5']:+.2f} %")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--copia", type=Path, default=Path("../edge-lab-backup"))
    ap.add_argument("--cache", type=Path, default=Path("/tmp/listing_spot"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    ev = events(a.copia)
    print("Sucesos:", ev.tipo.value_counts().to_dict())
    d = measure(ev, a.cache)
    print("Medidos:", d.tipo.value_counts().to_dict(), "· precio:", d.venue.value_counts().to_dict())
    bad = d[d.tipo != "liberada"].sort_values("ts").reset_index(drop=True)
    for h in HS:  # corto: el rendimiento es −movimiento
        bad[h] = -bad[h]
    cut = bad.ts.median()
    halves = {1: bad[bad.ts < cut], 2: bad[bad.ts >= cut]}
    print(f"\nCorte de mitades: {pd.Timestamp(cut, unit='s'):%d-%m-%Y}")
    print("\n== Corto, por horizonte y mitad (costes ×1)")
    for h in HS:
        for k, s in halves.items():
            print(f"  {h:>6} · mitad {k}: {fmt(stats(s[h], s.ts))}")
    print("\n== Regla")
    ok = True
    for a_, b_ in ((1, 2), (2, 1)):
        best = max(HS, key=lambda h: stats(halves[a_][h], halves[a_].ts)["media"])
        s = stats(halves[b_][best], halves[b_].ts)
        print(f"  {a_}→{b_}: elegida {best} → {fmt(s)}")
        if a_ == 1:
            ok &= s["media"] > 0 and s["t"] >= 2 and s["x2"] > 0 and s["mediana"] > 0
            h1 = best
        else:
            ok &= s["media"] > 0
    rec = bad[bad.ts >= LAST12]
    s = stats(rec[h1], rec.ts)
    print(f"  Últimos 12 meses ({h1}): {fmt(s)}")
    ok &= s["media"] > 0
    print(f"  PASA: {ok}")
    print("\n== Informativo (no decide; corto, costes ×1)")
    for tp in ("cautela", "riesgo", "retirada"):
        s_ = bad[bad.tipo == tp]
        print(f"  {tp}: " + " · ".join(f"{h} {fmt(stats(s_[h], s_.ts))}" for h in ("1 h", "24 h")))
    print("  Movimiento 60 min antes del aviso (largo): "
          f"media {bad.pre_60m.mean() * 100:+.2f} % · mediana {bad.pre_60m.median() * 100:+.2f} %")
    lib = d[d.tipo == "liberada"]
    print("  Largo tras «지정 해제»: " + " · ".join(f"{h} {fmt(stats(lib[h], lib.ts))}" for h in ("1 h", "24 h")))
    print("\nLímites: sin funding; deslizamiento fijo; hora del aviso = first_listed_at de Upbit (KST);"
          " precios de Binance, Bybit u OKX, no de Upbit.")


if __name__ == "__main__":
    main()
