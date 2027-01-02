"""Comprar monedas con ancla cuando alguien las tira por debajo de su valor (idea ancla-despegue, 02-01-2027).

  python research/ancla_despegue.py bajar <carpeta>    velas de 1 min del contado de Binance (2020-01 → 2026-11)
  python research/ancla_despegue.py medir <carpeta>

Compra límite a N × (1 − X), con N = mediana de los cierres de los 7 días anteriores (sin el minuto actual). Venta límite a N × 0,999 o, a
los 7 días, a mercado. La regla completa está en research/ideas.json.
"""
from __future__ import annotations

import collections, sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from externos import _cached, _csv_from_zip  # noqa: E402
from mechas_mercado import line, tday, times  # noqa: E402

SPOT = "https://data.binance.vision/data/spot/monthly/klines"
STABLE = "USDCUSDT FDUSDUSDT TUSDUSDT USDPUSDT PAXUSDT BUSDUSDT USTUSDT USDEUSDT USD1USDT XUSDUSDT BFUSDUSDT".split()
WRAP = "WBTCBTC WBETHETH BETHETH BNSOLSOL".split()
MONTHS = [str(p) for p in pd.period_range("2020-01", "2026-11", freq="M")]
WEEK, FEE, SLIP, BACK = 7 * 86400, 0.001, 0.0005, 0.999


def url(s, m):
    return f"{SPOT}/{s}/1m/{s}-1m-{m}.zip"


def fetch(folder: Path):
    jobs = [(s, m) for s in STABLE + WRAP for m in MONTHS]
    with ThreadPoolExecutor(24) as ex:
        ok = [x for x, d in zip(jobs, ex.map(lambda a: _cached(url(*a), folder / "spot") is not None, jobs)) if d]
    for s in STABLE + WRAP:
        v = [m for t, m in ok if t == s]
        print(f"{s:<9} {len(v):3d} meses {v[0] + ' → ' + v[-1] if v else 'SIN DATOS'}")


def load(folder: Path, s):
    parts = []
    for m in MONTHS:
        d = _cached(url(s, m), folder / "spot")
        if d:
            df = _csv_from_zip(d)
            parts.append(np.c_[times(df), df.iloc[:, [2, 3, 4, 7]].apply(pd.to_numeric).to_numpy(float)])
    if not parts:
        return None
    a = np.concatenate(parts); _, u = np.unique(a[:, 0], return_index=True)
    return a[u]


def trades(a, x, s):
    t, hi, lo, cl, _ = a.T; t = t.astype(np.int64)
    ser = pd.Series(cl, index=pd.to_datetime(t, unit="s"))
    # Mediana de 7 días con los cierres ANTERIORES al minuto; ≥ 3 días de velas
    N = ser.rolling("7D", min_periods=3 * 1440, closed="left").median().to_numpy()
    out, i, n = [], 0, len(t)
    hit = np.flatnonzero(lo < N * (1 - x)); free = -1
    for i in hit:
        if t[i] <= free:
            continue
        buy, tgt = N[i] * (1 - x), N[i] * BACK; end = np.searchsorted(t, t[i] + WEEK, side="right")
        up = np.flatnonzero(hi[i + 1:end] > tgt)
        if len(up):
            j = i + 1 + up[0]; px, kind, slip = tgt, "vuelve", 0.0; free = t[j]
        else:
            j = min(end, n) - 1; kind, slip = "tiempo", SLIP; px = cl[j]
            free = t[j] + (30 * 86400 if px < buy else 0)
        out.append(dict(ts=int(t[i]), s=s, r=px / buy * (1 - slip) * (1 - FEE) ** 2 - 1, r2=px / buy * (1 - 2 * slip) * (1 - 2 * FEE) ** 2 - 1,
                        h=(t[j] - t[i]) / 3600, kind=kind, low=lo[i:j + 1].min() / N[i] - 1, end=int(t[j])))
    return out


def one(a):
    folder, s = a; d = load(folder, s)
    return s, ({x: trades(d, x, s) for x in (0.005, 0.01, 0.02)} if d is not None else {}), (0 if d is None else (d[-1, 0] - d[0, 0]) / 86400)


def account(tr, f=0.20, cap=5):
    """Capital con las compras valoradas al cerrarse; devuelve (múltiplo, caída máxima)."""
    eq = peak = 1.0; dd = 0.0; op = []
    for z in sorted(tr, key=lambda z: (z["ts"], z["s"])) + [None]:
        now = z["ts"] if z else 1 << 60
        for o in sorted([o for o in op if o[0] <= now]):
            eq += o[1]; peak = max(peak, eq); dd = min(dd, eq / peak - 1)
        op = [o for o in op if o[0] > now]
        if z and len(op) < cap:
            op.append((z["end"], f * eq * z["r"]))
    return eq, dd


def report(tag, tr, years):
    print(f"\n== {tag}")
    if len(tr) < 3:
        print(f"   {len(tr)} compras"); return
    ts = np.array([z["ts"] for z in tr]); r = np.array([z["r"] for z in tr]); r2 = np.array([z["r2"] for z in tr]); mid = np.median(ts)
    line("todo", r, ts); line("1.ª mitad", r[ts < mid], ts[ts < mid]); line("2.ª mitad", r[ts >= mid], ts[ts >= mid]); line("costes ×2", r2, ts)
    for n, q in (("costes ×2, 1.ª mitad", ts < mid), ("costes ×2, 2.ª mitad", ts >= mid)):
        line(n, r2[q], ts[q])
    day = collections.Counter()
    for v, d in zip(r, ts // 86400):
        day[d] += v
    b = day.most_common(1)[0]; q = ts // 86400 != b[0]; line(f"sin {pd.Timestamp(b[0] * 86400, unit='s').date()}", r[q], ts[q])
    eq, dd = account(tr)
    print(f"   vuelven {sum(z['kind'] == 'vuelve' for z in tr)} de {len(tr)} · horas hasta vender, mediana {np.median([z['h'] for z in tr]):.1f} · "
          f"cuenta × {eq:.3f} ({eq ** (1 / years) - 1:+.2%} al año) · caída {dd:+.1%}")


def measure(folder: Path):
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(one, [(folder, s) for s in STABLE + WRAP]))
    years = len(MONTHS) / 12; al = {x: [z for _, d, _ in res if d for z in d[x]] for x in (0.005, 0.01, 0.02)}
    report("REGLA: −1 %, todas", al[0.01], years)
    print("\n   por moneda:", " · ".join(f"{s} {len(d[0.01])} ({sum(z['r'] for z in d[0.01])*100:+.1f})" for s, d, _ in res if d))
    print("   por año:", " · ".join(f"{y} {len(v)} ({np.mean(v)*100:+.2f} %)" for y in range(2020, 2027)
                                   if (v := [z["r"] for z in al[0.01] if pd.Timestamp(z["ts"], unit="s").year == y])))
    for z in sorted(al[0.01], key=lambda z: z["r"])[:8]:
        print(f"   peor: {z['s']} {pd.Timestamp(z['ts'], unit='s')} {z['r']*100:+.2f} % · {z['kind']} · mínimo {z['low']*100:+.1f} % · {z['h']:.0f} h")
    days = collections.Counter(str(pd.Timestamp(z["ts"], unit="s").date()) for z in al[0.01]); print("   días con más compras:", days.most_common(8))
    print("\n### Informativo")
    report("−1 %, estables", [z for z in al[0.01] if z["s"] in STABLE], years); report("−1 %, envueltas y de staking", [z for z in al[0.01] if z["s"] in WRAP], years)
    report("−1 %, sin UST", [z for z in al[0.01] if z["s"] != "USTUSDT"], years)
    report("−0,5 %, todas", al[0.005], years); report("−2 %, todas", al[0.02], years)


if __name__ == "__main__":
    {"bajar": fetch, "medir": measure}[sys.argv[1]](Path(sys.argv[2]))
