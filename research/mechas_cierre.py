"""Cazar mechas comprando al cierre solo si el minuto cierra hundido, en 2020-2022 (idea mechas-cierre-hondo, 02-01-2027).

  python research/mechas_cierre.py bajar <carpeta>    volumen por mes, velas de 1 min y señales (≈ 2-3 min)
  python research/mechas_cierre.py medir <carpeta>

Mismas señales, salida y costes que mechas_mercado.py: las 60 con más volumen del mes anterior y ≥ 12 meses completos cotizando. El archivo de
Binance empieza en 2020-01, así que las primeras maduras salen en 2021-01. La regla está en research/ideas.json.
"""
from __future__ import annotations

import collections, json, re, sys, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import mechas_mercado as mm  # noqa: E402
from externos import BV_LIST, binance_symbols  # noqa: E402
from mechas_lista import NOT_CRYPTO, account, volume  # noqa: E402

MONTHS = [str(p) for p in pd.period_range("2020-01", "2022-12", freq="M")]
TOP, C, CUT = 60, 0.0014, -0.03
_get = mm._get
mm._get = lambda u, *a: None if "premiumIndex" in u else _get(u, *a)  # aquí no hace falta la prima


def months_of(sym):
    for i in range(5):
        try:
            r = httpx.get(BV_LIST, params={"prefix": f"data/futures/um/monthly/klines/{sym}/1d/"}, timeout=30); r.raise_for_status()
            return sorted(set(re.findall(r"-1d-(\d{4}-\d{2})\.zip</Key>", r.text)) & set(MONTHS))
        except httpx.HTTPError:
            time.sleep(1 + 2 * i)
    raise RuntimeError(f"sin lista de meses: {sym}")


def fetch(folder: Path):
    folder.mkdir(parents=True, exist_ok=True); syms = [s for s in binance_symbols(folder / "dia") if re.fullmatch(r"[A-Z0-9]+USDT", s)]
    with ThreadPoolExecutor(24) as ex:
        have = dict(zip(syms, ex.map(months_of, syms)))
        rows = [x for x in ex.map(lambda a: volume(*a, folder / "dia"), [(s, m) for s in syms for m in have[s]]) if x]
    full, by = collections.defaultdict(set), collections.defaultdict(list)
    for s, m, n, v in rows:
        if n >= pd.Period(m).days_in_month and s not in NOT_CRYPTO:
            full[s].add(m); by[m].append((v, s))
    want = [(s, nx, True) for m in MONTHS[:-1] for nx in [str(pd.Period(m) + 1)] for _, s in sorted(by[m], reverse=True)[:TOP]
            if sum(x < nx for x in full[s]) >= 12]
    with ProcessPoolExecutor(12) as ex:
        r = list(ex.map(mm.one, want, chunksize=2))
    tr = [x for y in r if y for x in y]; (folder / "senales_2020.json").write_text(json.dumps(tr))
    print(f"{len(syms)} perpetuos · {len(rows)} monedas-mes con volumen · {len(want)} maduras ({want[0][1]} → {want[-1][1]}) · sin velas {sum(y is None for y in r)} · {len(tr)} señales")


def measure(folder: Path):
    tr = json.loads((folder / "senales_2020.json").read_text()); ts = np.array([x["ts"] for x in tr])
    r = np.array([x["out"] / x["c"] - 1 - C for x in tr]); a = np.array([x["out"] / x["lim"] - 1 - mm.C_PUESTA for x in tr])
    dep = np.array([x["c"] / x["c0"] - 1 for x in tr]); deep = dep <= CUT; mid = np.median(ts[deep])
    print("== Compra a mercado al cierre · maduras de cada momento")
    mm.line("cierra a −3 % o menos", r[deep], ts[deep])
    mm.line("  1.ª mitad", r[deep & (ts < mid)], ts[deep & (ts < mid)]); mm.line("  2.ª mitad", r[deep & (ts >= mid)], ts[deep & (ts >= mid)])
    mm.line("  costes ×2", r[deep] - C, ts[deep]); mm.line("cierra por encima de −3 %", r[~deep], ts[~deep])
    mm.line("todas, al cierre", r, ts); mm.line("todas, orden puesta a −3 %", a, ts)
    g = collections.Counter(); A, B = deep.sum(), (~deep).sum()
    for v, d, k in zip(r, ts // 86400, deep):
        g[d] += (v - r[deep].mean()) / A if k else -(v - r[~deep].mean()) / B
    df = r[deep].mean() - r[~deep].mean(); print(f"   diferencia {df*100:+.2f} % · t {df / np.sqrt(sum(v * v for v in g.values())):+.2f}")
    print("== Cuenta al 10 % por compra")
    yrs = (ts.max() - ts.min()) / (365 * 86400)
    for n, v, q in (("cierra hundida", r, deep), ("todas, al cierre", r, ts > 0), ("todas, puesta a −3 %", a, ts > 0)):
        eq, dd = account([(int(t), x, z["s"]) for t, x, z, k in zip(ts, v, tr, q) if k]); print(f"   {n:<22} × {eq:.2f} ({eq ** (1 / yrs) - 1:+.0%} al año) · caída {dd:+.0%}")
    print("== Informativo")
    for n, q in (("cierra entre −3 y −5 %", deep & (dep > -0.05)), ("cierra a −5 % o menos", dep <= -0.05)):
        mm.line(n, r[q], ts[q])
    y = pd.to_datetime(ts, unit="s").year
    for k in sorted(set(y)):
        mm.line(f"hundidas, {k}", r[deep & (y == k)], ts[deep & (y == k)])
    day = collections.Counter()
    for v, d in zip(r[deep], ts[deep] // 86400):
        day[d] += v
    for d, v in day.most_common(3) + day.most_common()[-3:]:
        print(f"   {pd.Timestamp(d * 86400, unit='s').date()} {v*100:+.0f} puntos ({(ts[deep] // 86400 == d).sum()} compras)")
    b = [d for d, _ in day.most_common(3)]; q = deep & ~np.isin(ts // 86400, b); mm.line("hundidas, sin sus 3 mejores días", r[q], ts[q])


if __name__ == "__main__":
    {"bajar": fetch, "medir": measure}[sys.argv[1]](Path(sys.argv[2]))
