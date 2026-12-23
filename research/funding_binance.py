"""Funding extremo con todo el historial de Binance, y su vuelta: seguir a los cortos (idea `funding-extremo-binance`).

Uso (desde la raíz):  python -m research.funding_binance

Regla fijada en research/ideas.json antes de bajar datos. |funding por 8 h| ≥ 0,2 %, entrada a la apertura de la vela de 1 h
de la liquidación, salida a las 72 h, una posición por moneda, ≥ 5 M$ en las 24 h anteriores, 2020-01 → 14-09-2026, todos
los perpetuos USDT de Binance (también los retirados). Tres hipótesis: A en contra (dos lados), B corto tras funding
positivo, C corto tras funding negativo (pagándolo). Pasa con media > 0 a ×1 y ×2, t diario ≥ 2,4, ≥ 100 sucesos y ≥ 30 días,
las dos mitades y los últimos 12 meses > 0, ninguna moneda > 30 % de la ganancia y > 0 sin los 10 mejores sucesos.
La primera vez tarda ~10 min (baja ~27.000 archivos a la caché de externos.py).
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor

import httpx
import numpy as np
import pandas as pd

from .externos import BV, BV_LIST, CACHE, KCOLS, _cached, _csv_from_zip, binance_symbols

X, H, COST, MIN_VOL = 0.002, 72, 0.0020, 5e6
T0, T1, LAST12 = (pd.Timestamp(x, tz="UTC") for x in ("2020-01-01", "2026-09-14 23:59", "2025-09-15"))
THREADS = 24
HOUR = pd.Timedelta(hours=1)


def months_of(sym: str) -> list[str]:
    """Meses con archivo de funding (listado del cubo: evita pedir meses que no existen)."""
    f = CACHE / "funding_list" / sym
    if f.exists():
        return f.read_text().split()
    r = httpx.get(BV_LIST, params={"prefix": f"data/futures/um/monthly/fundingRate/{sym}/"}, timeout=60)
    r.raise_for_status()
    ms = sorted(set(re.findall(rf"{re.escape(sym)}-fundingRate-(\d{{4}}-\d\d)\.zip</Key>", r.text)))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("\n".join(ms))
    return ms


def funding_month(a: tuple[str, str]) -> pd.DataFrame | None:
    sym, m = a
    data = _cached(f"{BV}/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip", CACHE)
    if not data:
        return None
    d = _csv_from_zip(data)
    d.columns = ["calc_time", "hours", "rate"][: d.shape[1]]
    t = pd.to_datetime(pd.to_numeric(d.calc_time), unit="ms", utc=True).dt.round("1h")
    return pd.DataFrame({"sym": sym, "t": t, "rate": pd.to_numeric(d.rate), "hours": pd.to_numeric(d.hours)})


def klines_month(a: tuple[str, str]) -> pd.DataFrame | None:
    sym, m = a
    data = _cached(f"{BV}/monthly/klines/{sym}/1h/{sym}-1h-{m}.zip", CACHE)
    if not data:
        return None
    d = _csv_from_zip(data).set_axis(KCOLS, axis=1)
    ts = pd.to_numeric(d.open_time)
    ts = ts.where(ts < 1e14, ts // 1000)
    return pd.DataFrame({"sym": sym, "t": pd.to_datetime(ts, unit="ms", utc=True), "o": d.open.astype(float),
                         "h": d.high.astype(float), "c": d.close.astype(float), "qv": d.quote_volume.astype(float)})


def events(fund: pd.DataFrame, kl: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    rows, skipped = [], {"sin velas": 0, "poco volumen": 0}
    for sym, f in fund.groupby("sym"):
        ext = f[(f.rate8.abs() >= X) & (f.t >= T0) & (f.t <= T1)]
        k = kl.get(sym)
        busy = pd.Timestamp(0, tz="UTC")
        for r in ext.itertuples():
            if r.t < busy:
                continue
            if k is None or r.t not in k.index:
                skipped["sin velas"] += 1
                continue
            if k.qv[(k.index >= r.t - 24 * HOUR) & (k.index < r.t)].sum() < MIN_VOL:
                skipped["poco volumen"] += 1
                continue
            w = k[(k.index >= r.t) & (k.index < r.t + H * HOUR)]
            # sale a las 72 h o, si se retira antes, en la última vela con operaciones
            traded = w[w.qv > 0]
            end = traded.index[-1] if len(traded) else w.index[-1]
            held = f[(f.t > r.t) & (f.t <= end + HOUR)].rate.sum()
            rows.append((sym, r.t, r.rate8, w.at[end, "c"] / w.at[r.t, "o"] - 1, held, len(traded) < H,
                         w.h.max() / w.at[r.t, "o"] - 1))
            busy = r.t + H * HOUR
    return pd.DataFrame(rows, columns=["sym", "t", "rate8", "px", "held", "corta", "sube"]), skipped


def tday(e: pd.DataFrame, net: pd.Series) -> tuple[float, int]:
    m = net.groupby(e.t.dt.floor("D")).mean()
    return m.mean() / (m.std() / np.sqrt(len(m))), len(m)


def judge(name: str, e: pd.DataFrame, side: pd.Series) -> bool:
    gross = side * (e.px - e.held)  # el largo paga el funding positivo; el corto lo cobra
    n1, n2 = gross - COST, gross - 2 * COST
    t, days = tday(e, n1)
    half = e.t <= e.t.median()
    h1, h2, y1 = n1[half].mean(), n1[~half].mean(), n1[e.t >= LAST12].mean()
    g = n1.groupby(e.sym).sum()
    top = g.max() / g[g > 0].sum()
    wo10 = n1.sort_values().iloc[:-10].mean()
    checks = {"×1 y ×2 > 0": n1.mean() > 0 and n2.mean() > 0, "t ≥ 2,4": t >= 2.4, "casos": len(e) >= 100 and days >= 30,
              "mitades": h1 > 0 and h2 > 0, "últimos 12 meses": y1 > 0, "moneda ≤ 30 %": top <= 0.3, "sin 10 mejores": wo10 > 0}
    print(f"\n== {name}: n {len(e)} en {days} días, {e.sym.nunique()} monedas")
    print(f"  neta ×1 {n1.mean():+.2%} · ×2 {n2.mean():+.2%} · mediana {n1.median():+.2%} · t diario {t:+.2f} · "
          f"precio {(side * e.px).mean():+.2%} · funding {(-side * e.held).mean():+.2%} · peor {n1.min():+.1%}")
    print(f"  mitades {h1:+.2%} / {h2:+.2%} (corte {e.t.median():%Y-%m-%d}) · desde 2025-09-15 {y1:+.2%} "
          f"(n {(e.t >= LAST12).sum()}) · sin 10 mejores {wo10:+.2%} · mayor moneda {top:.0%}")
    y = pd.DataFrame({"n": n1, "a": e.t.dt.year}).groupby("a").n.agg(["size", "mean", "median"])
    print("  por año: " + " · ".join(f"{a} {r['mean']:+.1%} (med {r['median']:+.1%}, n {int(r['size'])})" for a, r in y.iterrows()))
    ok = all(checks.values())
    print("  " + ("PASA" if ok else "NO PASA: falla " + ", ".join(k for k, v in checks.items() if not v)))
    return ok


def main() -> None:
    syms = [s for s in binance_symbols() if s.endswith("USDT")]
    with ThreadPoolExecutor(THREADS) as ex:
        lists = dict(zip(syms, ex.map(months_of, syms)))
        jobs = [(s, m) for s in syms for m in lists[s] if "2020-01" <= m <= "2026-09"]
        fund = pd.concat([x for x in ex.map(funding_month, jobs) if x is not None], ignore_index=True)
        fund = fund.drop_duplicates(["sym", "t"]).sort_values(["sym", "t"])
        fund["rate8"] = fund.rate * 8 / fund.hours
        ext = fund[(fund.rate8.abs() >= X) & (fund.t >= T0) & (fund.t <= T1)]
        need = sorted({(s, (t + d).strftime("%Y-%m")) for s, t in zip(ext.sym, ext.t)
                       for d in (pd.Timedelta(days=-1), pd.Timedelta(0), pd.Timedelta(days=3))})
        print(f"{len(syms)} perpetuos · {len(jobs)} meses de funding · {len(ext)} liquidaciones extremas · {len(need)} meses de velas",
              flush=True)
        ks = pd.concat([x for x in ex.map(klines_month, need) if x is not None], ignore_index=True)
    kl = {s: g.drop_duplicates("t").set_index("t").sort_index() for s, g in ks.groupby("sym")}
    e, skipped = events(fund, kl)
    e.to_csv(CACHE / "funding_binance_sucesos.csv", index=False)
    print(f"Sucesos: {len(e)} · saltadas: {skipped} · retiradas o sin 72 h: {int(e.corta.sum())}")
    sgn = np.sign(e.rate8)
    pos, neg = e[e.rate8 > 0], e[e.rate8 < 0]
    judge("A · en contra, los dos lados", e, -sgn)
    judge("B · corto tras funding ≥ +0,2 %", pos, pd.Series(-1.0, index=pos.index))
    judge("C · corto tras funding ≤ −0,2 %, pagando", neg, pd.Series(-1.0, index=neg.index))


if __name__ == "__main__":
    main()
