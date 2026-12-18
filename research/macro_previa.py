"""Macro antes de los datos (idea macro-previa-cripto; regla fijada en research/ideas.json antes de ver resultados).

¿Suben las criptos en las 24 h antes de que EE. UU. publique el IPC o el empleo, como antes de la Fed (RESULTS §47)?

- Fechas: research/recolectar.py bls-fechas (desde el VPS) → <copia>/externos/bls_fechas.csv. A las 8:30 de Nueva York.
- Ventana: con velas de 1 h, de las 8:00 NY del día anterior a las 8:00 NY del día del dato (media hora antes: la vela de
  las 8 ya incluiría el dato). Base: las mismas ventanas en días laborables sin IPC, empleo ni Fed.
- Precios: Coinbase (BTC principal; ETH y SOL de confirmación), caché en research/work/.
- Coste: 0,16 % ida y vuelta (0,05 % taker de X-Perps por lado + 0,03 % de diferencial).

Uso: python -m research.macro_previa <carpeta de la copia>
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

import pandas as pd

WORK = os.path.join(os.path.dirname(__file__), "work")
COST = 0.0016
SPLIT = pd.Timestamp("2021-01-01", tz="UTC")
NY = "America/New_York"


def coinbase(product: str) -> pd.Series:
    """Cierres horarios de Coinbase (UTC), con caché."""
    path = os.path.join(WORK, f"coinbase_{product.split('-')[0].lower()}_1h.csv")
    if os.path.exists(path):
        return pd.read_csv(path, index_col=0, parse_dates=True).close
    os.makedirs(WORK, exist_ok=True)
    rows, t = [], datetime(2016, 1, 1, tzinfo=timezone.utc)
    end = datetime.now(timezone.utc)
    while t < end:
        t2 = min(t + timedelta(hours=300), end)
        url = (f"https://api.exchange.coinbase.com/products/{product}/candles?granularity=3600"
               f"&start={t:%Y-%m-%dT%H:%M:%SZ}&end={t2:%Y-%m-%dT%H:%M:%SZ}")
        for i in range(5):
            try:
                rows += json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edge-lab"}),
                                                         timeout=30))
                break
            except Exception:  # noqa: BLE001
                time.sleep(2 ** i)
        t = t2
        time.sleep(0.2)
    df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "vol"]).drop_duplicates("t").sort_values("t")
    s = pd.Series(df.close.values, index=pd.to_datetime(df.t, unit="s", utc=True), name="close")
    s.to_frame().to_csv(path)
    return s


def window_returns(px: pd.Series, days: list[pd.Timestamp]) -> pd.Series:
    """Rentabilidad de 8:00 NY del día anterior a 8:00 NY del día (con velas que abren a esa hora: cierre de la anterior)."""
    out = {}
    for d in days:
        end = pd.Timestamp(datetime(d.year, d.month, d.day, 8, 0), tz=NY).tz_convert("UTC")
        start = end - pd.Timedelta(hours=24)
        a, b = px.asof(start - pd.Timedelta(seconds=1)), px.asof(end - pd.Timedelta(seconds=1))
        ia, ib = px.index.asof(start - pd.Timedelta(seconds=1)), px.index.asof(end - pd.Timedelta(seconds=1))
        if pd.isna(a) or pd.isna(b) or ia is pd.NaT or ib is pd.NaT:
            continue
        if (start - ia) > pd.Timedelta(hours=2) or (end - ib) > pd.Timedelta(hours=2):
            continue  # hueco en los datos
        out[end] = b / a - 1
    return pd.Series(out, dtype=float)


def after_returns(px: pd.Series, days: list[pd.Timestamp]) -> pd.Series:
    """Informativo: de las 9:00 NY del día (tras el dato) a 24 h después."""
    out = {}
    for d in days:
        start = pd.Timestamp(datetime(d.year, d.month, d.day, 9, 0), tz=NY).tz_convert("UTC")
        a, b = px.asof(start), px.asof(start + pd.Timedelta(hours=24))
        if not (pd.isna(a) or pd.isna(b)):
            out[start] = b / a - 1
    return pd.Series(out, dtype=float)


def welch_t(a: pd.Series, b: pd.Series) -> float:
    if len(a) < 3 or len(b) < 3:
        return float("nan")
    return (a.mean() - b.mean()) / math.sqrt(a.var() / len(a) + b.var() / len(b))


def t_of(a: pd.Series) -> float:
    return a.mean() / (a.std() / math.sqrt(len(a))) if len(a) > 2 and a.std() > 0 else float("nan")


def p_two(t: float) -> float:
    return math.erfc(abs(t) / math.sqrt(2)) if not math.isnan(t) else 1.0


def judge(name: str, ev: pd.Series, base: pd.Series) -> dict:
    halves = [("2016-2020", ev[ev.index < SPLIT], base[base.index < SPLIT]),
              ("2021-hoy", ev[ev.index >= SPLIT], base[base.index >= SPLIT])]
    t = welch_t(ev, base)
    ok_net = all((e.mean() - COST) > 0 for _, e, _ in halves if len(e))
    ok_vs = all(e.mean() > b.mean() for _, e, b in halves if len(e))
    print(f"\n{name}: n {len(ev)} · media bruta {ev.mean():+.3%} (base {base.mean():+.3%}, n {len(base)}) · "
          f"neta {ev.mean() - COST:+.3%} · t frente a base {t:+.2f}")
    for lab, e, b in halves:
        print(f"   {lab}: n {len(e)} · bruta {e.mean():+.3%} · neta {e.mean() - COST:+.3%} · base {b.mean():+.3%} · "
              f"sube {(e > 0).mean():.0%}")
    return {"name": name, "t": t, "p": p_two(t), "ok_net": ok_net, "ok_vs": ok_vs, "mean": ev.mean()}


def bh(ps: list[float], q: float = 0.10) -> list[bool]:
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    m, cut = len(ps), -1
    for k, i in enumerate(order, 1):
        if ps[i] <= q * k / m:
            cut = k
    keep = set(order[:cut]) if cut > 0 else set()
    return [i in keep for i in range(m)]


def main() -> None:
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/edge-lab-backup")
    f = os.path.join(root, "externos", "bls_fechas.csv")
    if not os.path.exists(f):
        raise SystemExit(f"Falta {f}: lanza en el VPS research/recolectar.py bls-fechas <copia>/externos")
    dates = pd.read_csv(f)
    dates["dia"] = pd.to_datetime(dates.dia)
    dates = dates[dates.dia >= "2016-01-04"]
    fomc = pd.to_datetime(pd.read_csv(os.path.join(os.path.dirname(__file__), "fomc_fechas.csv")).dia)
    cpi = sorted(dates[dates.tipo == "cpi"].dia)
    jobs = sorted(dates[dates.tipo == "empleo"].dia)
    both = sorted(set(cpi) | set(jobs))
    busy = set(both) | set(fomc) | {d + pd.Timedelta(days=1) for d in fomc}
    last = max(both)
    base_days = [d for d in pd.bdate_range("2016-01-04", last) if d not in busy]
    print(f"IPC: {len(cpi)} publicaciones · empleo: {len(jobs)} · base: {len(base_days)} días laborables sin dato ni Fed")

    px = {c: coinbase(f"{c}-USD") for c in ("BTC", "ETH", "SOL")}
    for c, s in px.items():
        print(f"  {c}: {s.index[0]:%Y-%m-%d} → {s.index[-1]:%Y-%m-%d} ({len(s)} velas)")
    base = {c: window_returns(s, base_days) for c, s in px.items()}

    results = []
    for lab, days in (("IPC", cpi), ("Empleo", jobs), ("IPC + empleo", both)):
        r = judge(f"BTC · 24 h antes del {lab}", window_returns(px["BTC"], days), base["BTC"])
        e = window_returns(px["ETH"], days)
        r["eth_same"] = (e.mean() - base["ETH"].mean()) * (r["mean"] - base["BTC"].mean()) > 0
        print(f"   ETH: n {len(e)} · bruta {e.mean():+.3%} (base {base['ETH'].mean():+.3%}) · "
              f"{'mismo sentido' if r['eth_same'] else 'sentido contrario'}")
        results.append(r)
    # §47 (Fed): sus pruebas entran en la corrección; su p de BTC 24 h antes con t 1,64
    p_fed = [p_two(1.64)]
    keep = bh([r["p"] for r in results] + p_fed)
    print("\n== Veredicto (regla fijada)")
    any_ok = False
    for r, k in zip(results, keep):
        ok = r["ok_net"] and r["ok_vs"] and r["t"] >= 2 and k and r["eth_same"]
        any_ok |= ok
        print(f"  {r['name']}: {'PASA' if ok else 'no pasa'} (neta>0 en las dos mitades {r['ok_net']}, mejor que la base "
              f"{r['ok_vs']}, t {r['t']:+.2f}, BH {k}, ETH {r['eth_same']})")

    print("\n== Informativo")
    sol = window_returns(px["SOL"], both)
    print(f"  SOL 24 h antes de IPC + empleo: n {len(sol)} · bruta {sol.mean():+.3%} (base {base['SOL'].mean():+.3%})")
    aft = after_returns(px["BTC"], both)
    print(f"  BTC 24 h después del dato: n {len(aft)} · bruta {aft.mean():+.3%} · t {t_of(aft):+.2f}")
    allm = window_returns(px["BTC"], sorted(set(both) | set(fomc)))
    print(f"  BTC 24 h antes de IPC, empleo o Fed: n {len(allm)} · bruta {allm.mean():+.3%} · t frente a base "
          f"{welch_t(allm, base['BTC']):+.2f}")
    print(f"\nVeredicto: {'pasa' if any_ok else 'no pasa'}")


if __name__ == "__main__":
    main()
