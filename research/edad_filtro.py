"""Edad del perpetuo como filtro de los cortos tras euforia (idea edad-filtro-historia, regla fijada el 23-12-2026).

Uso:  python research/edad_filtro.py COREA.csv COINBASE.csv [--cache carpeta]

COREA.csv y COINBASE.csv son los sucesos_sub.csv que escriben research/prima_corea.py y research/prima_coinbase.py
(columnas coin, t, r24, r72). La edad del perpetuo sale de la primera vela diaria del perpetuo USDT en el archivo
público de Binance (data.binance.vision).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, BV_LIST, _csv_from_zip  # noqa: E402

YOUNG = 90  # días


def first_day(http: httpx.Client, coin: str) -> float | None:
    """Fecha (s) de la primera vela diaria del perpetuo COINUSDT en Binance, o None si no hay."""
    for sym in (f"{coin}USDT", f"1000{coin}USDT"):
        r = http.get(f"{BV_LIST}?prefix=data/futures/um/monthly/klines/{sym}/1d/&max-keys=1000").text
        ms = sorted(set(re.findall(r"-(\d{4}-\d{2})\.zip</Key>", r)))
        if not ms:
            continue
        b = http.get(f"{BV}/monthly/klines/{sym}/1d/{sym}-1d-{ms[0]}.zip")
        if b.status_code != 200:
            continue
        t = pd.to_numeric(_csv_from_zip(b.content).iloc[:, 0])
        t = t.where(t < 1e14, t // 1000)
        return float(t.min()) / 1000
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corea", type=Path)
    ap.add_argument("coinbase", type=Path)
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/edad_filtro"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    sets = {"Corea (§73, corto 72 h)": (pd.read_csv(a.corea), "r72"),
            "Coinbase (§75, corto 24 h)": (pd.read_csv(a.coinbase), "r24")}
    coins = sorted(set().union(*(set(d.coin) for d, _ in sets.values())))
    f = a.cache / "estrenos.json"
    known = json.loads(f.read_text()) if f.exists() else {}
    todo = [c for c in coins if c not in known]
    with httpx.Client(timeout=60, limits=httpx.Limits(max_connections=12)) as http, ThreadPoolExecutor(12) as ex:
        for c, d in zip(todo, ex.map(lambda c: first_day(http, c), todo)):
            known[c] = d
    f.write_text(json.dumps(known))
    verdict = True
    for name, (d, col) in sets.items():
        d = d.assign(short=-d[col], first=d.coin.map(known))
        d["age"] = (d.t - d["first"]) / 86400
        young, old, none = d[d.age < YOUNG], d[d.age >= YOUNG], d[d["first"].isna()]
        with_perp = d[d["first"].notna()]
        print(f"\n== {name}: {len(d)} sucesos ({len(none)} sin perpetuo en Binance)")
        for lab, g in (("todos", d), ("con perpetuo en Binance", with_perp), (f"perpetuo < {YOUNG} días", young),
                       (f"perpetuo ≥ {YOUNG} días", old), ("sin perpetuo en Binance", none)):
            if len(g):
                print(f"  {lab:28s} n {len(g):3d} · media del corto {g.short.mean():+.2%} · mediana {g.short.median():+.2%} · "
                      f"gana {(g.short > 0).mean():.0%} · peor {g.short.min():+.1%}")
        filt = d[~(d.age < YOUNG)]  # quitar solo los jóvenes (los que no tienen perpetuo se quedan)
        a_ok = len(young) > 0 and young.short.mean() < old.short.mean()
        b_ok = filt.short.mean() > d.short.mean() and filt.short.min() > d.short.min()
        print(f"  sin los jóvenes: n {len(filt)} · media {filt.short.mean():+.2%} · peor {filt.short.min():+.1%} → "
              f"(a) {'sí' if a_ok else 'no'} · (b) {'sí' if b_ok else 'no'}")
        verdict = verdict and a_ok and b_ok
    print(f"\nVeredicto: {'PASA' if verdict else 'no pasa'}")


if __name__ == "__main__":
    main()
