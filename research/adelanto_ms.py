"""¿Se adelanta Binance a OKX en milisegundos? (idea adelanto-binance-ms, regla fijada el 22-12-2026).

Uso:  python research/adelanto_ms.py [--cache carpeta]

Mismas 11 monedas y días que §58. Operaciones con hora en ms (OKX: created_time; Binance aggTrades: transact_time),
última operación en una rejilla de 50 ms. Golpe: OKX se mueve ≥ 0,5 % en 2 s desde p(t0), uno por moneda cada 60 s.
Adelanto = momento en que OKX cruza el 0,5 % desde su precio en t0 menos el momento en que lo cruza Binance desde el suyo.
Pasa si en las dos mitades: ≥ 100 golpes acompañados, adelanto mediano ≥ 100 ms y ≥ 60 % con Binance ≥ 100 ms antes.
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import sys
import zipfile
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

_spec = importlib.util.spec_from_file_location("ba", Path(__file__).parent / "binance_aviso.py")
BA = importlib.util.module_from_spec(_spec)
_argv, sys.argv = sys.argv, sys.argv[:1]
_spec.loader.exec_module(BA)
sys.argv = _argv

GRID, MOVE, WIN_MS, GAP_S, SEARCH_MS = 50, 0.005, 2000, 60, 5000
MIN_N, MIN_LEAD, MIN_SHARE = 100, 100, 0.60


def raw_ms(cache: Path, name: str, urls: list[str], tcol: str, pcol: str) -> pd.Series:
    """Última operación de cada casilla de 50 ms (índice = ms desde T0 / 50)."""
    f = cache / f"ms_{name}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    parts = []
    for u in urls:
        raw = BA.fetch(u)
        if raw is None:
            print(f"    falta {u.rsplit('/', 1)[-1]}")
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            df = pd.read_csv(z.open(z.namelist()[0]), usecols=[tcol, pcol])
        ms = df[tcol].to_numpy().astype("int64")
        ms = np.where(ms > 1e14, ms // 1000, ms)  # microsegundos en algunos archivos
        cell = (ms - BA.T0 * 1000) // GRID
        parts.append(pd.Series(df[pcol].to_numpy(), index=cell).groupby(level=0).last())
    s = pd.concat(parts).groupby(level=0).last() if parts else pd.Series(dtype=float)
    s = s[(s.index >= 0) & (s.index < (BA.T1 - BA.T0) * 1000 // GRID)]
    s.to_pickle(f)
    return s


def load(cache: Path, coin: str) -> tuple[np.ndarray, np.ndarray]:
    days = [BA.D0 + timedelta(d) for d in range((BA.D1 - BA.D0).days)]
    okx = raw_ms(cache, f"okx_{coin}", [
        f"https://www.okx.com/cdn/okex/traderecords/trades/daily/{d:%Y%m%d}/{coin}-USDT-SWAP-trades-{d:%Y-%m-%d}.zip"
        for d in days + [BA.D1]], "created_time", "price")
    bn = raw_ms(cache, f"bn_{coin}", [
        f"https://data.binance.vision/data/futures/um/daily/aggTrades/{coin}USDT/{coin}USDT-aggTrades-{d:%Y-%m-%d}.zip"
        for d in days], "transact_time", "price")
    n = (BA.T1 - BA.T0) * 1000 // GRID
    fill = lambda s: s.reindex(range(n)).ffill().to_numpy()  # noqa: E731
    return fill(okx), fill(bn)


def first_cross(p: np.ndarray, i0: int, ref: float, sign: int, lo: int, hi: int) -> int | None:
    seg = p[max(lo, 0):min(hi, len(p))]
    if not len(seg) or not np.isfinite(ref):
        return None
    hit = np.nonzero(sign * (seg / ref - 1) >= MOVE)[0]
    return int(hit[0]) + max(lo, 0) if len(hit) else None


def hits(coin: str, okx: np.ndarray, bn: np.ndarray) -> list[dict]:
    w = WIN_MS // GRID
    out, last = [], -10**12
    move = okx[w:] / okx[:-w] - 1
    cand = np.nonzero(np.abs(move) >= MOVE)[0] + w
    for t in cand:
        if t - last < GAP_S * 1000 // GRID:
            continue
        t0 = t - w
        if not (np.isfinite(okx[t0]) and np.isfinite(bn[t0])):
            continue
        sign = 1 if okx[t] > okx[t0] else -1
        c_ok = first_cross(okx, t0, okx[t0], sign, t0, t + 1)
        if c_ok is None:
            continue
        last = t
        s = SEARCH_MS // GRID
        c_bn = first_cross(bn, t0, bn[t0], sign, c_ok - s, c_ok + s + 1)
        out.append({"coin": coin, "ms": (BA.T0 * 1000 + c_ok * GRID), "lead": None if c_bn is None else (c_ok - c_bn) * GRID})
    return out


def lagcorr(okx: np.ndarray, bn: np.ndarray) -> dict[int, float]:
    k = 100 // GRID
    ro = pd.Series(okx[::k]).pct_change().to_numpy()
    rb = pd.Series(bn[::k]).pct_change().to_numpy()
    out = {}
    for lag in range(-10, 11):  # pasos de 100 ms; lag > 0 = Binance antes
        a, b = (rb[:-lag], ro[lag:]) if lag > 0 else (rb[-lag:], ro[:len(ro) + lag]) if lag < 0 else (rb, ro)
        m = np.isfinite(a) & np.isfinite(b) & (a != 0) & (b != 0)
        out[lag * 100] = float(np.corrcoef(a[m], b[m])[0, 1]) if m.sum() > 100 else float("nan")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/adelanto_ms"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    rows, corrs = [], []
    for coin in BA.COINS:
        okx, bn = load(cache, coin)
        h = hits(coin, okx, bn)
        rows += h
        corrs.append(lagcorr(okx, bn))
        led = [x["lead"] for x in h if x["lead"] is not None]
        print(f"  {coin:11s} golpes {len(h):4d} · acompañados {len(led):4d} · adelanto mediano "
              f"{(np.median(led) if led else float('nan')):+6.0f} ms")
    df = pd.DataFrame(rows)
    split = BA.SPLIT * 1000
    print("\nCorrelación media de rendimientos de 100 ms (positivo en ms = Binance antes):")
    cm = pd.DataFrame(corrs).mean()
    print("  " + " · ".join(f"{k:+d}: {v:+.3f}" for k, v in cm.items() if k % 200 == 0 or abs(k) <= 300))
    ok = True
    for name, part in (("14-17", df[df.ms < split]), ("18-20", df[df.ms >= split])):
        led = part.lead.dropna()
        share = (led >= MIN_LEAD).mean() if len(led) else 0.0
        bn_after = (led <= -MIN_LEAD).mean() if len(led) else 0.0
        q = led.quantile([0.25, 0.5, 0.75]).tolist() if len(led) else [float("nan")] * 3
        good = len(led) >= MIN_N and q[1] >= MIN_LEAD and share >= MIN_SHARE
        ok &= good
        print(f"\nDías {name}: golpes {len(part)} · acompañados {len(led)} · adelanto cuartiles "
              f"{q[0]:+.0f} / {q[1]:+.0f} / {q[2]:+.0f} ms · Binance ≥ 100 ms antes {share:.0%} · "
              f"OKX ≥ 100 ms antes {bn_after:.0%} · {'cumple' if good else 'no cumple'}")
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
