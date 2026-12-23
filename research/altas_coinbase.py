"""Altas de contado en Coinbase (idea altas-coinbase, regla fijada el 23-12-2026).

Uso:  python research/altas_coinbase.py [--cache carpeta]

Suceso: primera vela horaria de un producto en USD de Coinbase Exchange (primera vela diaria ≥ 2022-01). Operación
principal: CORTO en el perpetuo USDT de Binance de la hora +1 a la +24 (debe cotizar con volumen las 24 h anteriores).
Sesgo apuntado: solo productos que siguen hoy en Coinbase (juega en contra del corto).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import prima_corea as PC  # noqa: E402
from externos import BV, CACHE, _cached  # noqa: E402
import regimen_c as RC  # noqa: E402
from edge_lab.leadlag import base_of  # noqa: E402

CB = "https://api.exchange.coinbase.com/products"
FIRST = datetime(2021, 6, 1, tzinfo=timezone.utc)
START, END, SPLIT = PC.START, PC.END, PC.SPLIT
C1, C2, H = 0.0013, 0.0026, 3600


def first_hour(cache: Path, pid: str) -> int | None:
    """Hora (s UTC) de la primera vela horaria del producto, o None si empezó antes de 2021-06 / no hay datos."""
    f = cache / f"cb_{pid}.json"
    if f.exists():
        return json.loads(f.read_text()).get("t")
    t0, first_day = FIRST, None
    now = datetime.now(timezone.utc)
    while t0 < now:
        t1 = min(t0 + timedelta(days=299), now)
        d = PC.get(f"{CB}/{pid}/candles?granularity=86400&start={t0:%Y-%m-%dT%H:%M:%SZ}&end={t1:%Y-%m-%dT%H:%M:%SZ}")
        time.sleep(0.15)
        if isinstance(d, list) and d:
            first_day = min(r[0] for r in d)
            break
        t0 = t1
    out = None
    if first_day is not None and first_day > FIRST.timestamp() + 2 * 86400:  # si ya cotizaba al empezar, no es alta
        a = datetime.fromtimestamp(first_day - 86400, timezone.utc)
        d = PC.get(f"{CB}/{pid}/candles?granularity=3600&start={a:%Y-%m-%dT%H:%M:%SZ}"
                   f"&end={a + timedelta(hours=72):%Y-%m-%dT%H:%M:%SZ}")
        time.sleep(0.15)
        if isinstance(d, list) and d:
            out = int(min(r[0] for r in d))
    f.write_text(json.dumps({"t": out}))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/altas_coinbase"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    prods = [p for p in PC.get(CB) if p["quote_currency"] == "USD" and p["base_currency"] not in PC.STABLES | {"EURC", "GUSD", "PAX"}]
    bn = {}
    for s in RC.symbols():
        if s.endswith("USDT") and "_" not in s:
            bn.setdefault(base_of(s), s)
    prods = [p for p in prods if p["base_currency"] in bn]
    print(f"Productos en USD de Coinbase con perpetuo en Binance: {len(prods)}", flush=True)
    with ThreadPoolExecutor(3) as ex:
        hours = dict(zip([p["base_currency"] for p in prods], ex.map(lambda p: first_hour(cache, p["id"]), prods)))
    ev = {c: t for c, t in hours.items() if t and START.timestamp() <= t <= END.timestamp()}
    print(f"Altas entre {START:%Y-%m} y {END:%Y-%m}: {len(ev)}", flush=True)
    urls = [f"{BV}/monthly/klines/{bn[c]}/1h/{bn[c]}-1h-{m}.zip" for c in ev for m in PC.months()]
    with ThreadPoolExecutor(16) as ex:
        list(ex.map(lambda u: _cached(u, CACHE), urls))
    rows, skip = [], {"sin perpetuo antes": 0, "sin precios": 0}
    for c, t in ev.items():
        k = PC.bn_hourly(bn[c])
        if k.empty or (t - 24 * H) not in k.index or k.loc[t - 24 * H:t - H, "volume"].min() <= 0:
            skip["sin perpetuo antes"] += 1
            continue
        if not all(x in k.index for x in (t, t + H, t + 24 * H)):
            skip["sin precios"] += 1
            continue
        o = k["open"]
        rows.append({"coin": c, "t": t, "pre24": o[t] / o[t - 24 * H] - 1, "l01": o[t + H] / o[t] - 1,
                     "s124": -(o[t + 24 * H] / o[t + H] - 1),
                     "s172": -(o[t + 72 * H] / o[t + H] - 1) if t + 72 * H in o.index else np.nan})
    d = pd.DataFrame(rows)
    print(f"Medidos: {len(d)} · descartados {skip}")
    if d.empty:
        print("Veredicto: no pasa (sin sucesos)")
        return
    d.to_csv(cache / "sucesos.csv", index=False)
    res = {}
    for lab, part in (("diseño", d[d.t < SPLIT]), ("validación", d[d.t >= SPLIT])):
        day = (part.t // 86400).to_numpy()
        s1, s2 = part.s124.to_numpy() - C1, part.s124.to_numpy() - C2
        res[lab] = (s1, s2, day)
        print("  " + PC.show(f"{lab}, CORTO h1→h24 ×1", s1, day))
        print("  " + PC.show(f"{lab}, CORTO h1→h24 ×2", s2, day))
        print("  " + PC.show(f"informativo, {lab}, largo h0→h1", part.l01.to_numpy() - C1, day))
        x = part.dropna(subset=["s172"])
        print("  " + PC.show(f"informativo, {lab}, corto h1→h72", x.s172.to_numpy() - C1, (x.t // 86400).to_numpy()))
        print(f"    subida en las 24 h previas (mediana): {part.pre24.median():+.2%}")
    for y, g in d.groupby(pd.to_datetime(d.t, unit="s").dt.year):
        print(f"  {y}: n {len(g)} · corto h1→h24 {(g.s124 - C1).mean():+.2%}")
    (d1, _, _), (v1, v2, vday) = res["diseño"], res["validación"]
    worst = (d.s124 - C1).min()
    ok = (len(d1) and d1.mean() > 0 and v1.mean() > 0 and v2.mean() > 0 and len(v1) >= 30
          and PC.tstat(v1, vday) >= 2 and np.median(v1) > 0 and worst > -0.6)
    print(f"  peor operación: {worst:+.1%}")
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
