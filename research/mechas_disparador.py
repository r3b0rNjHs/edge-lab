"""Cazar mechas con una orden con disparador (no aparta saldo) frente a la orden límite puesta (idea mechas-disparador, 01-01-2027, tarde).

  python research/mechas_disparador.py <carpeta con senales.json de mechas_mercado.py>

200 señales al azar de las 11 monedas del bot con las operaciones una a una de Binance (aggTrades diarios). Regla en research/ideas.json.
Los archivos de operaciones no se guardan: solo el precio de compra de cada señal (disparador.json).
"""
from __future__ import annotations

import io, json, random, sys, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from externos import BV, _get  # noqa: E402
from mechas_mercado import BOT, C_MERCADO, C_PUESTA, line  # noqa: E402

WAITS = ((0.3, 0.8), (1.0, 1.5), (3.0, 3.5))


def one(x):
    day = pd.Timestamp(x["ts"], unit="s").date()
    d = _get(f"{BV}/daily/aggTrades/{x['s']}/{x['s']}-aggTrades-{day}.zip")
    if not d:
        return None
    z = zipfile.ZipFile(io.BytesIO(d)); px, ts = [], []
    a, b = x["ts"] * 1000, (x["ts"] + 75) * 1000
    with z.open(z.namelist()[0]) as f:
        head = f.readline().decode().split(",")[0].isdigit()
        for df in pd.read_csv(f, header=None, usecols=[1, 5], chunksize=500_000):
            t = df[5].to_numpy(np.int64); t = t // 1000 if t[0] > 1e14 else t
            if t[-1] < a:
                continue
            q = (t >= a) & (t < b); px += df[1].to_numpy(float)[q].tolist(); ts += t[q].tolist()
            if t[-1] >= b:
                break
    px, ts = np.array(px), np.array(ts); hit = np.flatnonzero(px < x["lim"]) if len(px) else []
    if not len(hit):
        return None
    t0 = ts[hit[0]]; buy = []
    first = [float(px[min(np.searchsorted(ts, t0 + lo * 1000), len(px) - 1)]) for lo, _ in WAITS]
    again = bool((px[(ts >= t0 + 300) & (ts < a + 60_000)] < x["lim"]).any())  # ¿se llenaría un límite a −3 % puesto al saltar?
    for lo, hi in WAITS:
        q = (ts >= t0 + lo * 1000) & (ts <= t0 + hi * 1000); k = np.searchsorted(ts, t0 + lo * 1000)
        buy.append(float(px[q].max()) if q.any() else float(px[k]) if k < len(px) else None)
    return {**x, "buy": buy, "first": first, "again": again, "seg": (t0 - a) / 1000}


if __name__ == "__main__":
    F = Path(sys.argv[1]); out = F / "disparador.json"
    if not out.exists():
        sig = sorted((x for x in json.loads((F / "senales.json").read_text()) if x["s"] in BOT), key=lambda x: (x["ts"], x["s"]))
        smp = random.Random(7).sample(sig, min(200, len(sig)))
        with ProcessPoolExecutor(8) as ex:
            r = list(ex.map(one, smp))
        out.write_text(json.dumps([x for x in r if x])); print(f"{len(sig)} señales del bot · muestra {len(smp)} · sin datos {sum(x is None for x in r)}")
    T = [x for x in json.loads(out.read_text()) if None not in x["buy"]]; ts = np.array([x["ts"] for x in T]); mid = np.median(ts)
    base = np.array([x["out"] / x["lim"] - 1 - C_PUESTA for x in T])
    for n, q in (("todo", ts > 0), ("1.ª mitad", ts < mid), ("2.ª mitad", ts >= mid)):
        line(f"{n} · puesta a −3 %", base[q], ts[q])
        for i, (lo, _) in enumerate(WAITS):
            r = np.array([x["out"] / x["buy"][i] - 1 - C_MERCADO for x in T]); line(f"{n} · disparador, {lo} s", r[q], ts[q])
    for i, (lo, _) in enumerate(WAITS):
        s = np.array([x["buy"][i] / x["lim"] - 1 for x in T]) * 100; r = np.array([x["out"] / x["buy"][i] - 1 - C_MERCADO for x in T])
        print(f"   {lo} s: compra frente al límite media {s.mean():+.2f} %, mediana {np.median(s):+.2f} %, p90 {np.percentile(s, 90):+.2f} % · neto disparador / puesta {r.mean() / base.mean():.0%} · diferencia {np.mean(r - base) * 100:+.3f} %")
    print("   Informativo (no es la regla):")
    for i, (lo, _) in enumerate(WAITS):
        r = np.array([x["out"] / x["first"][i] - 1 - C_MERCADO for x in T]); line(f"primer precio a los {lo} s (no el más alto)", r, ts)
    ag = np.array([x["again"] for x in T]); r = base - (C_MERCADO - C_PUESTA)
    line("disparador + límite a −3 %: llena", r[ag], ts[ag]); line("   las que se escapan (como puesta)", base[~ag], ts[~ag])
    print(f"   disparador + límite: por señal {np.where(ag, r, 0).mean() * 100:+.2f} % frente a {base.mean() * 100:+.2f} % de la puesta")
    print(f"   la mecha llega a −3 % en el segundo {np.median([x['seg'] for x in T]):.0f} del minuto (mediana)")
