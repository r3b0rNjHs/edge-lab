"""Régimen contrario con datos nuevos (idea `regimen-contrario`, regla fijada el 22-12-2026 en ideas.json).

§52b dejó un indicio elegido a la vista: reversión (contra 3 días) cuando la moneda está nerviosa y tendencia (20 días)
cuando está tranquila. Aquí se prueba igual, sin tocar nada salvo el universo: todos los perpetuos USDT de Binance con
vela diaria en enero de 2021, menos los 24 de research/pares.py, las monedas estables y los índices compuestos (DEFI,
BTCDOM…, que no son monedas). Los que dejaron de cotizar cuentan mientras tienen dato (sin sesgo de supervivencia).

Uso (desde la raíz): python research/regimen_c.py
"""

from __future__ import annotations

import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import regimen_b as RB  # noqa: E402
from externos import BV, BV_LIST, CACHE, _cached, binance_funding, binance_klines  # noqa: E402
from pares import COINS, END, LAST12, SPLIT, START  # noqa: E402

STABLES = {"USDC", "BUSD", "TUSD", "FDUSD", "USDP", "DAI", "PAX", "USDS", "EUR", "GBP", "AUD"}
INDICES = {"DEFI", "BTCDOM", "FOOTBALL", "BLUEBIRD", "ALL"}


def symbols() -> list[str]:
    """Todos los perpetuos que data.binance.vision tiene en klines mensuales (paginando el listado de S3)."""
    out, marker = [], ""
    while True:
        q = {"prefix": "data/futures/um/monthly/klines/", "delimiter": "/", "marker": marker}
        with urllib.request.urlopen(f"{BV_LIST}?{urllib.parse.urlencode(q)}", timeout=30) as r:
            xml = r.read().decode()
        out += re.findall(r"<Prefix>data/futures/um/monthly/klines/([^/<]+)/</Prefix>", xml)
        m = re.search(r"<NextMarker>([^<]+)</NextMarker>", xml)
        if "<IsTruncated>true</IsTruncated>" not in xml or not m:
            break
        marker = m.group(1)
    return sorted(set(out))


def universe() -> list[str]:
    base = []
    for s in symbols():
        if not s.endswith("USDT") or "_" in s:
            continue
        c = s[:-4]
        if c in COINS or c in STABLES or c in INDICES:
            continue
        if _cached(f"{BV}/monthly/klines/{s}/1d/{s}-1d-2021-01.zip", CACHE):
            base.append(c)
    return base


def load(coins: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    cl, fu = {}, {}
    for c in coins:
        k = binance_klines(f"{c}USDT", "1d", START, END)
        if k.empty:
            continue
        cl[c] = k["close"]
        f = binance_funding(f"{c}USDT", START, END)["rate"]
        f.index = f.index.floor("1D")
        fu[c] = f.groupby(level=0).sum()
    C = pd.DataFrame(cl)
    C.index = C.index.floor("1D")
    F = pd.DataFrame(fu).reindex(index=C.index, columns=C.columns).fillna(0.0)
    return C, F


def main() -> None:
    coins = universe()
    print(f"Universo nuevo: {len(coins)} perpetuos con dato en enero de 2021 (fuera de los 24): {', '.join(coins)}")
    C, F = load(coins)
    alive = C.notna().sum(axis=1)
    print(f"Monedas con dato por día: inicio {alive.iloc[0]}, final {alive.iloc[-1]}, mínimo {alive.min()}")
    P = RB.positions(C)
    halves = {"diseño": lambda s: s[s.index < SPLIT], "validación": lambda s: s[s.index >= SPLIT],
              "desde 2025-12": lambda s: s[s.index >= LAST12]}
    res = {}
    for name in ["contrario", "tendencia", "reversion", "interruptor"]:
        for k in (1, 2):
            s = RB.daily(P[name], C, F, k)
            res[(name, k)] = s
            print(f"{name:12s} ×{k}: " + " | ".join(f"{h} {RB.stats(f(s))}" for h, f in halves.items()))

    def tt(s):
        return s.mean() / s.std() * len(s) ** 0.5 if len(s) > 2 else float("nan")

    c1, c2 = res[("contrario", 1)], res[("contrario", 2)]
    checks = {}
    for h in ("diseño", "validación"):
        f = halves[h]
        checks[f"×1 > 0 con t ≥ 2 ({h})"] = f(c1).mean() > 0 and tt(f(c1)) >= 2
        checks[f"×2 > 0 ({h})"] = f(c2).mean() > 0
        checks[f"supera a tendencia ({h})"] = f(c1).mean() > f(res[("tendencia", 1)]).mean()
        checks[f"supera a reversión ({h})"] = f(c1).mean() > f(res[("reversion", 1)]).mean()
    checks["> 0 desde 2025-12"] = halves["desde 2025-12"](c1).mean() > 0
    print("\nRegla:")
    for k, v in checks.items():
        print(f"  {'✅' if v else '❌'} {k}")
    print("Contrario ×1 por año:", {y: round(g.mean() * 1e4, 1) for y, g in c1.groupby(c1.index.year)})
    print(f"\nVeredicto: {'PASA' if all(checks.values()) else 'no pasa'}")


if __name__ == "__main__":
    main()
