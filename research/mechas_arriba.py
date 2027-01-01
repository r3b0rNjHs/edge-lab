"""Cazar mechas al revés: vender el pico de un minuto (+3 %) y recomprar a los 60 min (idea mechas-arriba, 01-01-2027).

  python research/mechas_arriba.py bajar <carpeta>     lista de cada mes y velas de 1 minuto (Binance, archivo público)
  python research/mechas_arriba.py medir <carpeta>

Usa la lista mensual y la contabilidad de `mechas_lista.py` (§209). Las descargas comparten conexión y se reintentan.
"""
from __future__ import annotations

import collections, json, re, sys, time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import mechas_lista as ml  # noqa: E402
from cazar_mechas import COST, show  # noqa: E402
from externos import BV_LIST, _csv_from_zip, binance_symbols  # noqa: E402

K, M = 0.03, 60
HTTP = httpx.Client(timeout=60, limits=httpx.Limits(max_connections=24, max_keepalive_connections=24))


def get(url, params=None):
    for i in range(6):
        try:
            r = HTTP.get(url, params=params)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except httpx.HTTPError:
            if i == 5:
                raise
            time.sleep(1 + 2 * i)


def cached(url, folder: Path):
    p = folder / url.rsplit("/", 1)[1]
    if p.exists():
        return p.read_bytes() or None
    b = get(url); p.write_bytes(b or b"")
    return b


def months(sym):
    t = get(BV_LIST, {"prefix": f"data/futures/um/monthly/klines/{sym}/1d/"}).decode()
    return sorted(set(re.findall(r"-1d-(\d{4}-\d{2})\.zip</Key>", t)) & set(ml.MONTHS))


def volume(a):
    s, m, d = a; b = cached(ml.url(s, "1d", m), d)
    if not b:
        return None
    df = _csv_from_zip(b)
    return s, m, len(df), float(pd.to_numeric(df.iloc[:, 7]).sum())


def need(folder):
    lst = json.loads((folder / "lista.json").read_text())
    return sorted((s, m) for m, v in lst.items() for s in v), lst


def fetch(folder: Path):
    (folder / "dia").mkdir(exist_ok=True); (folder / "min").mkdir(exist_ok=True)
    if not (folder / "volumen.json").exists():
        syms = [s for s in binance_symbols(folder / "dia") if re.fullmatch(r"[A-Z0-9]+USDT", s)]
        with ThreadPoolExecutor(24) as ex:
            have = dict(zip(syms, ex.map(months, syms)))
            rows = [x for x in ex.map(volume, [(s, m, folder / "dia") for s in syms for m in have[s]]) if x]
        (folder / "volumen.json").write_text(json.dumps(rows))
    ml.choose(folder); n, _ = need(folder)
    with ThreadPoolExecutor(12) as ex:
        ok = sum(b for b in ex.map(lambda a: cached(ml.url(a[0], "1m", a[1]), folder / "min") is not None, n))
    print(f"{len(n)} monedas-mes · {ok} con velas")


def one(a):
    """Por mes y moneda: [(t, {plazo: neto del corto}, moneda, cortada, mes, neto del que compra en el pico)]."""
    folder, sym, m = a
    p = folder / "min" / f"{sym}-1m-{m}.zip"
    if not p.exists() or not p.stat().st_size:
        return []
    df = _csv_from_zip(p.read_bytes()); t = pd.to_numeric(df.iloc[:, 0]).to_numpy(float)
    t = np.where(t > 1e14, t // 1e6, t // 1e3).astype(np.int64)
    hi, cl = (pd.to_numeric(df.iloc[:, c]).to_numpy(float) for c in (2, 4))
    _, u = np.unique(t, return_index=True); t, hi, cl = t[u], hi[u], cl[u]
    end = int((pd.Period(m) + 1).start_time.timestamp())
    hit = np.flatnonzero((hi[1:] > cl[:-1] * (1 + K)) & (np.diff(t) == 60)) + 1
    out, free = [], -1
    for i in hit:
        if t[i] <= free or t[i] + 60 * M >= end:
            continue
        px = cl[i - 1] * (1 + K); r = {}
        for mm in (5, 15, 60):
            j = np.searchsorted(t, t[i] + 60 * mm, side="right") - 1
            # el pico del propio minuto cuenta: la orden se llena al subir, así que el máximo viene después
            r[mm] = -1.0 if hi[i:j + 1].max() >= px * 1.9 else 1 - cl[j] / px - COST
        out.append((int(t[i]), r, sym, bool(t[j] != t[i] + 60 * M), m, cl[j] / px - 1 - COST)); free = t[i] + 60 * M
    return out


def pick(tr, mm=60, extra=0.0):
    return [(x[0], x[1][mm] - extra, x[2], x[3], x[4]) for x in tr]


def measure(folder: Path):
    n, _ = need(folder)
    with ProcessPoolExecutor(4) as ex:
        tr = [x for r in ex.map(one, [(folder, s, m) for s, m in n], chunksize=8) for x in r]
    late = [x for x in tr if x[4] >= "2023"]; early = [x for x in tr if "2020-02" <= x[4] < "2023"]
    for tag, g in (("2023-01 → 2026-11", late), ("2020-02 → 2022-12", early)):
        ml.block(f"CORTO EN EL PICO · {tag}", pick(g)); show("costes ×2", [y[:3] for y in pick(g, 60, COST)])
        for mm in (5, 15):
            show(f"informativo: {mm} min", [y[:3] for y in pick(g, mm)])
        show("informativo: quien compra", [(x[0], x[5], x[2]) for x in g])
        print("   liquidadas:", sum(x[1][60] <= -1 for x in g), "· peor", f"{min(x[1][60] for x in g):+.0%}")
    show("2025-2026", [y[:3] for y in pick([x for x in late if x[4] >= "2025"])])
    full = collections.defaultdict(set)
    for s, m, k, _ in json.loads((folder / "volumen.json").read_text()):
        if k >= pd.Period(m).days_in_month:
            full[s].add(m)
    old = lambda x: sum(q < x[4] for q in full[x[2]]) >= 12  # noqa: E731
    ml.block("informativo: ≥ 12 meses cotizando, 2023-26", pick([x for x in late if old(x)]))
    ml.block("informativo: < 12 meses, 2023-26", pick([x for x in late if not old(x)]))


if __name__ == "__main__":
    F = Path(sys.argv[2]); F.mkdir(parents=True, exist_ok=True)
    {"bajar": fetch, "medir": measure}[sys.argv[1]](F)
