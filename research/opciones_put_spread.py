"""Put spread a crédito semanal en BTC (idea opciones-put-spread-btc, 1-1-2027; regla en research/ideas.json).

  python research/opciones_put_spread.py bajar CARPETA     # DVOL y precio horario de BTC de Deribit (datos públicos)
  python research/opciones_put_spread.py simular CARPETA

Cada viernes a las 08:00 UTC se vende una opción de venta a un a % por debajo del precio y se compra otra un 5 % más abajo, a 7 días.
Precio con Black-Scholes y la DVOL de ese momento (plana), costes conservadores. Se arriesga f de la cuenta por semana.
"""
from __future__ import annotations

import json
import math
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

API = "https://www.deribit.com/api/v2/public/"
T0 = 1617235200  # 01-04-2021
WIDTH, FEE, CAP, SELL, BUY = 0.05, 0.0003, 0.125, 0.90, 1.10


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "edge-lab-research"})
    return json.load(urllib.request.urlopen(req, timeout=60))["result"]


def bajar(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    now = int(time.time()) // 3600 * 3600  # fija: con la hora que avanza, la última vuelta no terminaba
    dvol, start = {}, T0
    while start < now:  # DVOL por tramos fijos de 999 horas (la paginación de Deribit se repite)
        stop = min(start + 999 * 3600, now)
        r = _get(f"{API}get_volatility_index_data?currency=BTC&start_timestamp={start * 1000}&end_timestamp={stop * 1000}&resolution=3600")
        for ts, o, h, lo, c in r["data"]:
            dvol[int(ts) // 1000] = float(c)
        start = stop
        time.sleep(0.2)
    print(f"DVOL: {len(dvol)} horas", flush=True)
    px, start = {}, T0
    while start < now:  # precio del perpetuo de Deribit, de 5000 horas en 5000 horas
        stop = min(start + 5000 * 3600, now)
        r = _get(f"{API}get_tradingview_chart_data?instrument_name=BTC-PERPETUAL&start_timestamp={start * 1000}&end_timestamp={stop * 1000}&resolution=60")
        for ts, c in zip(r.get("ticks", []), r.get("close", [])):
            px[int(ts) // 1000] = float(c)
        start = stop
        time.sleep(0.2)
    (out / "btc_dvol_1h.json").write_text(json.dumps({"dvol": dvol, "px": px}))
    print(f"DVOL {len(dvol)} horas · precio {len(px)} horas → {out / 'btc_dvol_1h.json'}")


def put(S: float, K: float, v: float, T: float) -> float:
    if v <= 0 or T <= 0:
        return max(K - S, 0.0)
    d1 = (math.log(S / K) + 0.5 * v * v * T) / (v * math.sqrt(T)); d2 = d1 - v * math.sqrt(T)
    N = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))  # noqa: E731
    return K * N(-d2) - S * N(-d1)


def cost(price: float, S: float) -> float:
    return min(FEE * S, CAP * price)


def weeks(path: Path, a: float):
    """Por semana: (inicio, lo cobrado neto, pérdida máx., resultado) por 1 BTC de tamaño."""
    if not path.exists() and path.with_suffix(".json.gz").exists():  # research/datos/ la guarda comprimida
        import gzip
        path = path.with_suffix(".json.gz"); d = json.loads(gzip.decompress(path.read_bytes()))
    else:
        d = json.loads(path.read_text())
    dvol = {int(k): v for k, v in d["dvol"].items()}; px = {int(k): v for k, v in d["px"].items()}
    t = T0 + ((4 - time.gmtime(T0).tm_wday) % 7) * 86400 + 8 * 3600  # primer viernes 08:00
    out = []
    while t + 7 * 86400 in px:
        if t in px and t in dvol:
            S, v, ST = px[t], dvol[t] / 100, px[t + 7 * 86400]
            K1, K2 = S * (1 - a), S * (1 - a - WIDTH)
            p1, p2 = put(S, K1, v, 7 / 365), put(S, K2, v, 7 / 365)
            credit = SELL * p1 - BUY * p2 - cost(p1, S) - cost(p2, S)
            maxloss = (K1 - K2) - credit
            pay = max(K1 - ST, 0) - max(K2 - ST, 0)
            out.append((t, credit, maxloss, credit - pay, v, ST / S - 1))
        t += 7 * 86400
    return out


def simular(folder: Path) -> None:
    path = folder / "btc_dvol_1h.json"
    for a in (0.05, 0.10):
        w = weeks(path, a)
        r = np.array([x[3] / x[2] for x in w])  # resultado por 1 de riesgo
        half = np.array([time.gmtime(x[0]).tm_year <= 2023 for x in w])
        t = r.mean() / (r.std(ddof=1) / math.sqrt(len(r)))
        print(f"\na {a:.0%} por debajo, anchura {WIDTH:.0%}: {len(r)} semanas · gana {np.mean(r > 0):.0%} · por 1 de riesgo: media {r.mean():+.3f} "
              f"(2021-23 {r[half].mean():+.3f} · 2024-26 {r[~half].mean():+.3f}) · t {t:.2f} · peor semana {r.min():+.2f} · "
              f"semanas con pérdida máx. {np.mean(r <= -0.99):.0%} · cobro medio {np.mean([x[1] / x[2] for x in w]):.3f} por 1 de riesgo")
        for f in (0.05, 0.10, 0.20):
            eq, peak, dd = 1.0, 1.0, 0.0
            for x in r:
                eq *= 1 + f * x; peak = max(peak, eq); dd = min(dd, eq / peak - 1)
            yrs = len(r) / 52
            print(f"   f {f:.0%}: ×{eq:.2f} en {yrs:.1f} años ({eq ** (1 / yrs) - 1:+.0%} al año) · caída máx. {dd:+.0%}")
    # ¿hay prima de varianza? DVOL frente a lo que luego se movió de verdad
    w = weeks(path, 0.05)
    imp = np.array([x[4] for x in w]); real = np.array([abs(x[5]) for x in w]) * math.sqrt(52) * math.sqrt(math.pi / 2)
    print(f"\nVolatilidad implícita media {imp.mean():.0%} · la realizada (de los movimientos semanales) {real.mean():.0%}")


if __name__ == "__main__":
    cmd, folder = sys.argv[1], Path(sys.argv[2])
    bajar(folder) if cmd == "bajar" else simular(folder)
