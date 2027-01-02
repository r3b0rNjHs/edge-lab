"""Caídas de BTC en minutos (idea `btc-caida-minutos`, usuario 02-01-2027: «Mirarlo en minutos»; «hazlo de 2024 hacia adelante»).

La regla está fijada en research/ideas.json antes de mirar. Datos: velas de 1 min de los perpetuos USDT de Binance (públicas,
data.binance.vision, vía research/externos.py) y, para la beta, las velas de 1 h de §235 (`btc_caida.py bajar`).

  python -I research/btc_caida_minutos.py sucesos CACHE SALIDA       # BTC por meses → lista de sucesos (json)
  python -I research/btc_caida_minutos.py medir CACHE NPZ_1H SALIDA  # monedas en los días de suceso → tablas A, B y C
"""
from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from externos import binance_klines  # noqa: E402

from edge_lab.strategies.wick_hunter import COINS, XP_COINS  # noqa: E402

START, END = "2024-01-01", "2026-12-31"
HALF = "2025-07-01"
DROP, WIN, COOL = -0.015, 15, 6 * 60       # ≥ 1,5 % en 15 min; 6 h sin sucesos
HS = (15, 60, 240)
COST = 0.0009
EXCESS = -0.01
BETA_H, BETA_MIN = 720, 600
ALTS = [c for c in COINS if c != "BTC"]
XP = [c for c in XP_COINS if c != "BTC"]


def _bn(sym: str) -> str:
    """Nombre en Binance (PEPE cotiza por miles)."""
    return {"PEPE": "1000PEPE"}.get(sym, sym)


def events(close: np.ndarray, ts: np.ndarray) -> list[int]:
    """Índices t: primer minuto con close[t]/close[t-15]-1 ≤ DROP; después COOL minutos sin sucesos."""
    out, last = [], -10**9
    r = np.full(len(close), np.nan)
    r[WIN:] = close[WIN:] / close[:-WIN] - 1
    for t in np.flatnonzero(r <= DROP):
        if ts[t] - ts[WIN if t < WIN else t - WIN] != WIN * 60_000:   # huecos en los datos: no vale
            continue
        if t - last >= COOL:
            out.append(int(t))
            last = t
    return out


def beta(npz: Path, btc: dict, hour_s: int) -> float | None:
    """Beta de 720 h (retornos logarítmicos de 1 h, ts en segundos) hasta la hora anterior a hour_s, con ≥ 600 horas comunes."""
    if not npz.exists():
        return None
    z = np.load(npz)
    ts, c = z["ts"].astype(np.int64), z["close"].astype(float)
    m = (ts < hour_s) & (ts >= hour_s - (BETA_H + 1) * 3600)
    a = dict(zip(ts[m].tolist(), c[m].tolist()))
    keys = sorted(k for k in a if k in btc and (k - 3600) in a and (k - 3600) in btc)
    if len(keys) < BETA_MIN:
        return None
    x = np.array([math.log(btc[k] / btc[k - 3600]) for k in keys])
    y = np.array([math.log(a[k] / a[k - 3600]) for k in keys])
    v = x.var()
    return float(np.cov(x, y, bias=True)[0, 1] / v) if v > 0 else None


def sucesos(cache: str, out: str) -> None:
    df = binance_klines("BTCUSDT", "1m", START, END, cache=Path(cache))
    ts = df.index.as_unit("ms").asi8.astype(np.int64)
    close = df["close"].to_numpy(float)
    ev = events(close, ts)
    rows = []
    for t in ev:
        if t + 1 + max(HS) >= len(close):
            continue
        o = float(df["open"].iloc[t + 1])
        rows.append({"ts": int(ts[t]), "r15": float(close[t] / close[t - WIN] - 1),
                     **{f"f{h}": float(close[t + h] / o - 1) for h in HS}})
    Path(out).write_text(json.dumps(rows))
    print(f"BTC: {len(df)} minutos de {df.index[0]} a {df.index[-1]} · {len(rows)} sucesos")


def _coin(sym: str, ev: list[dict], cache: Path, npz_dir: Path, btc1h: dict) -> list[dict]:
    from datetime import datetime, timezone

    day = [datetime.fromtimestamp(e["ts"] / 1000, timezone.utc).date() for e in ev]
    days = sorted(set(day) | {d + timedelta(days=1) for d in day})
    parts = {}
    for d in days:
        k = binance_klines(f"{_bn(sym)}USDT", "1m", d.isoformat(), d.isoformat(), cache=cache)
        if len(k):
            parts[d] = k
    if not parts:
        return []
    import pandas as pd

    df = pd.concat(parts.values()).sort_index()
    df = df[~df.index.duplicated()]
    ts = df.index.as_unit("ms").asi8.astype(np.int64)
    pos = {int(x): i for i, x in enumerate(ts)}
    close, opn = df["close"].to_numpy(float), df["open"].to_numpy(float)
    out = []
    for e in ev:
        t = pos.get(e["ts"])
        if t is None or t < WIN or t + 1 + max(HS) >= len(close) or ts[t + max(HS)] - ts[t] != max(HS) * 60_000:
            continue
        b = beta(npz_dir / f"{_bn(sym)}USDT.npz", btc1h, e["ts"] // 1000 // 3600 * 3600)
        if b is None:
            continue
        r15 = close[t] / close[t - WIN] - 1
        out.append({"ts": e["ts"], "sym": sym, "xp": sym in XP, "beta": b, "r15": float(r15),
                    "e": float(r15 - b * e["r15"]),
                    **{f"f{h}": float(close[t + h] / opn[t + 1] - 1) for h in HS}})
    return out


def _t(x: list[float]) -> tuple[float, float, int]:
    a = np.array(x, float)
    if len(a) < 2:
        return (float(a.mean()) if len(a) else float("nan"), float("nan"), len(a))
    s = a.std(ddof=1)
    return float(a.mean()), float(a.mean() / (s / math.sqrt(len(a)))) if s > 0 else float("nan"), len(a)


def _fmt(m, t, n):
    return f"{m * 100:+.2f} % (t {t:+.2f}, {n} sucesos)"


def medir(cache: str, npz_dir: str, out: str) -> None:
    root = Path(out)
    ev = json.loads((root / "sucesos.json").read_text())
    z = np.load(Path(npz_dir) / "BTCUSDT.npz")
    btc1h = dict(zip(z["ts"].astype(np.int64).tolist(), z["close"].astype(float).tolist()))
    with ThreadPoolExecutor(8) as ex:
        rows = sum(ex.map(lambda s: _coin(s, ev, Path(cache), Path(npz_dir), btc1h), ALTS), [])
    (root / "filas.json").write_text(json.dumps(rows))
    half = int(np.datetime64(HALF, "ms").astype(np.int64))
    by = {}
    for r in rows:
        by.setdefault(r["ts"], []).append(r)
    lines = [f"Sucesos de BTC (≥ 1,5 % en 15 min, 6 h entre sucesos), 2024-2026: {len(ev)}; con monedas: {len(by)}; "
             f"filas moneda-suceso: {len(rows)}"]

    def per_event(fn, only_xp=False):
        res = {"todo": [], "M1": [], "M2": []}
        for ts_, rs in sorted(by.items()):
            rs = [r for r in rs if r["xp"]] if only_xp else rs
            v = fn(rs)
            if v is None:
                continue
            res["todo"].append(v)
            res["M1" if ts_ < half else "M2"].append(v)
        return {k: _t(v) for k, v in res.items()}

    for tag, xp in (("19 monedas", False), ("10 de X-Perps", True)):
        lines.append(f"\n== {tag} ==")
        for h in HS:
            def a_fn(rs, h=h):
                lo = [r[f"f{h}"] for r in rs if r["e"] <= EXCESS]
                hi = [r[f"f{h}"] for r in rs if r["e"] > EXCESS]
                return (np.mean(lo) - np.mean(hi)) if lo and hi else None

            def b_fn(rs, h=h):
                return (np.mean([r[f"f{h}"] for r in rs]) - COST) if rs else None
            A, B = per_event(a_fn, xp), per_event(b_fn, xp)
            lines.append(f"{h:>3} min · A (caen de más − resto): " + " · ".join(f"{k} {_fmt(*A[k])}" for k in A))
            lines.append(f"{h:>3} min · B (comprar todas, neto):  " + " · ".join(f"{k} {_fmt(*B[k])}" for k in B))
            if h == 60:
                verdict = []
                for name, R, thr in (("A", A, 0.003), ("B", B, 0.003)):
                    m, t, n = R["todo"]
                    ok = n >= 30 and m >= thr and t >= 2 and R["M1"][0] > 0 and R["M2"][0] > 0
                    verdict.append(f"{name}: {'PASA' if ok else ('pocos casos' if n < 30 else 'NO PASA')}")
                lines.append("   veredicto a 60 min: " + " · ".join(verdict))
        sh = [r for r in rows if (r["xp"] or not xp)]
        lo = sum(1 for r in sh if r["e"] <= EXCESS)
        lines.append(f"   filas que caen de más (e ≤ −1 %): {lo} de {len(sh)}")
    res = {"todo": [], "M1": [], "M2": []}
    for e in ev:
        for k in ("todo", "M1" if e["ts"] < half else "M2"):
            res[k].append(e["f60"])
    C = {k: _t(v) for k, v in res.items()}
    m, t, n = C["todo"]
    okc = n >= 30 and m <= -0.003 and t <= -2 and C["M1"][0] < 0 and C["M2"][0] < 0
    lines.append("\n== BTC tras el suceso ==")
    for h in HS:
        R = {"todo": _t([e[f"f{h}"] for e in ev]), "M1": _t([e[f"f{h}"] for e in ev if e["ts"] < half]),
             "M2": _t([e[f"f{h}"] for e in ev if e["ts"] >= half])}
        lines.append(f"{h:>3} min · C (BTC): " + " · ".join(f"{k} {_fmt(*R[k])}" for k in R))
    lines.append(f"   veredicto a 60 min: C: {'PASA' if okc else ('pocos casos' if n < 30 else 'NO PASA')}")
    txt = "\n".join(lines)
    (root / "resumen.txt").write_text(txt)
    print(txt)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "sucesos":
        sucesos(sys.argv[2], sys.argv[3])
    elif cmd == "medir":
        medir(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(__doc__)
