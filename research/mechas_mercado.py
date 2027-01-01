"""Cazar mechas comprando a mercado tras la mecha, y según el descuento del perpetuo frente a su índice
(ideas mechas-a-mercado y mechas-descuento-indice, 01-01-2027, tarde).

  python research/mechas_lista.py lista <carpeta>      volumen de cada mes (una vez)
  python research/mechas_mercado.py bajar <carpeta>    velas de 1 min, señales y prima de los meses con señal
  python research/mechas_mercado.py medir <carpeta>

Señal: el mínimo de un minuto queda por debajo del cierre anterior − 3 %. Salida al cierre de 60 min después (o al último si la serie se
corta). Entrada «puesta» = el límite a −3 % (coste 0,09 %); «mercado» = el cierre del minuto de la mecha (coste 0,14 %).
Las reglas están en research/ideas.json. Las velas se borran según se leen: solo se guardan las señales (señales.json).
"""
from __future__ import annotations

import collections, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from externos import BV, _csv_from_zip, _get  # noqa: E402
from mechas_lista import MONTHS, NOT_CRYPTO, url  # noqa: E402

K, M, TOP = 0.03, 60, 60
C_PUESTA, C_MERCADO = 0.0009, 0.0014
BOT = {c + "USDT" for c in "BTC ETH SOL XRP DOGE SUI LINK AVAX DOT NEAR ARB".split()}


def wanted(folder: Path):
    """{(moneda, mes): está entre las 60 maduras}; las 11 del bot entran siempre."""
    full, by = collections.defaultdict(set), collections.defaultdict(list)
    for s, m, n, v in json.loads((folder / "volumen.json").read_text()):
        if n >= pd.Period(m).days_in_month and s not in NOT_CRYPTO:
            full[s].add(m); by[m].append((v, s))
    out = {}
    for m in MONTHS[:-1]:
        nxt = str(pd.Period(m) + 1)
        if nxt >= "2023":
            top = {s for _, s in sorted(by[m], reverse=True)[:TOP]}
            out |= {(s, nxt): s in top and sum(x < nxt for x in full[s]) >= 12 for s in top | BOT}
    return {k: v for k, v in out.items() if v or k[0] in BOT}


def times(df):
    t = pd.to_numeric(df.iloc[:, 0]).to_numpy(float); return np.where(t > 1e14, t // 1e6, t // 1e3).astype(np.int64)


def one(a):
    sym, m, top = a
    d = _get(url(sym, "1m", m))
    if not d:
        return None
    df = _csv_from_zip(d); t = times(df); _, u = np.unique(t, return_index=True); t = t[u]
    lo, cl = (pd.to_numeric(df.iloc[:, c]).to_numpy(float)[u] for c in (3, 4))
    hit = np.flatnonzero((lo[1:] < cl[:-1] * (1 - K)) & (np.diff(t) == 60)) + 1
    out, free = [], -1
    for i in hit:
        if t[i] <= free:
            continue
        j = np.searchsorted(t, t[i] + 60 * M, side="right") - 1
        if j > i:
            out.append(dict(ts=int(t[i]), s=sym, m=m, top=top, lim=cl[i - 1] * (1 - K), c0=cl[i - 1], c=cl[i], out=cl[j], lo=lo[i], D=None))
        free = t[i] + 60 * M
    if out:
        p = _get(f"{BV}/monthly/premiumIndexKlines/{sym}/1m/{sym}-1m-{m}.zip")
        if p:
            q = _csv_from_zip(p); pr = dict(zip(times(q).tolist(), pd.to_numeric(q.iloc[:, 4]).to_numpy(float)))
            for x in out:
                prev = [pr[y] for y in range(x["ts"] - 1800, x["ts"], 60) if y in pr]
                if x["ts"] in pr and len(prev) >= 20:
                    x["D"] = float(pr[x["ts"]] - np.median(prev))
    return out


def fetch(folder: Path):
    w = [(s, m, t) for (s, m), t in sorted(wanted(folder).items())]
    with ProcessPoolExecutor(12) as ex:
        r = list(ex.map(one, w, chunksize=2))
    tr = [x for y in r if y for x in y]; (folder / "senales.json").write_text(json.dumps(tr))
    print(f"{len(w)} monedas-mes · sin velas {sum(y is None for y in r)} · {len(tr)} señales · sin prima {sum(x['D'] is None for x in tr)}")


def tday(r, ts):
    """t de la media con el error agrupado por días."""
    r = np.asarray(r); e = r - r.mean(); g = collections.Counter()
    for v, d in zip(e, np.asarray(ts) // 86400):
        g[d] += v
    return r.mean() / (np.sqrt(sum(v * v for v in g.values())) / len(r))


def line(tag, r, ts):
    r, ts = np.asarray(r), np.asarray(ts)
    if len(r) < 3:
        print(f"   {tag}: {len(r)} casos"); return
    print(f"   {tag:<34} {len(r):5d} compras · {len(set(ts // 86400)):4d} días · media {r.mean()*100:+.2f} % · mediana {np.median(r)*100:+.2f} % · "
          f"ganan {(r > 0).mean():.0%} · t {tday(r, ts):+.2f} · peor {r.min()*100:+.0f} %")


def market(tr, tag):
    ts = np.array([x["ts"] for x in tr]); a = np.array([x["out"] / x["lim"] - 1 - C_PUESTA for x in tr])
    b = np.array([x["out"] / x["c"] - 1 - C_MERCADO for x in tr]); mid = np.median(ts)
    print(f"\n== {tag}")
    for n, q in (("todo", ts > 0), ("1.ª mitad", ts < mid), ("2.ª mitad", ts >= mid)) + tuple((y, pd.to_datetime(ts, unit="s").year == int(y)) for y in ("2023", "2024", "2025", "2026")):
        line(f"{n} · puesta a −3 %", a[q], ts[q]); line(f"{n} · a mercado al cierre", b[q], ts[q])
    line("a mercado, costes ×2", b - C_MERCADO, ts)
    best = collections.Counter()
    for v, d in zip(b, ts // 86400):
        best[d] += v
    d1 = best.most_common(1)[0][0]; line("a mercado, sin el mejor día", b[ts // 86400 != d1], ts[ts // 86400 != d1])
    above = np.array([x["c"] > x["lim"] for x in tr])
    print(f"   mercado / puesta: {b.mean() / a.mean():.0%} · el cierre queda por encima del límite en el {above.mean():.0%} · compra a mercado {np.mean([x['c'] / x['lim'] - 1 for x in tr])*100:+.2f} % frente al límite")


def discount(tr, tag):
    tr = [x for x in tr if x["D"] is not None]; ts = np.array([x["ts"] for x in tr]); D = np.array([x["D"] for x in tr])
    r = np.array([x["out"] / x["c"] - 1 - C_MERCADO for x in tr]); dep = np.array([x["c"] / x["c0"] - 1 for x in tr])
    cut = pd.Timestamp("2025-01-01").timestamp(); des = ts < cut; th = np.median(D[des]); big = D <= th
    print(f"\n== DESCUENTO · {tag} · corte D ≤ {th*100:+.3f} % (mediana de 2023-2024)")
    for n, q in (("2023-2024", des), ("2025-2026", ~des)):
        line(f"{n} · más descuento", r[q & big], ts[q & big]); line(f"{n} · menos descuento", r[q & ~big], ts[q & ~big])
        line(f"{n} · más desc., costes ×2", r[q & big] - C_MERCADO, ts[q & big])
        A, B = q & big, q & ~big; g = collections.Counter()
        for i in np.flatnonzero(q):
            g[ts[i] // 86400] += (r[i] - r[A].mean()) / A.sum() if big[i] else -(r[i] - r[B].mean()) / B.sum()
        df = r[A].mean() - r[B].mean(); print(f"   {n}: diferencia {df*100:+.2f} % · t {df / np.sqrt(sum(v * v for v in g.values())):+.2f}")
    for n, q in (("todo", ts > 0), ("2023-2024", des), ("2025-2026", ~des)):
        X = np.c_[np.ones(q.sum()), D[q], dep[q]]; iv = np.linalg.inv(X.T @ X); be = iv @ X.T @ r[q]; e = r[q] - X @ be
        S = np.zeros((3, 3)); dd = ts[q] // 86400
        for d in set(dd):
            z = X[dd == d].T @ e[dd == d]; S += np.outer(z, z)
        t = be / np.sqrt(np.diag(iv @ S @ iv))
        print(f"   regresión {n}: D {be[1]:+.2f} (t {t[1]:+.2f}) · caída del minuto {be[2]:+.2f} (t {t[2]:+.2f})   [negativo = más descuento o más caída, más rebote]")
    print(f"   correlación de D con la caída del minuto: {np.corrcoef(D, dep)[0, 1]:+.2f}")


if __name__ == "__main__":
    F = Path(sys.argv[2])
    if sys.argv[1] == "bajar":
        fetch(F)
    else:
        T = json.loads((F / "senales.json").read_text())
        for tag, q in (("60 MADURAS DE CADA MOMENTO", [x for x in T if x["top"]]), ("LAS 11 DEL BOT", [x for x in T if x["s"] in BOT])):
            market(q, tag); discount(q, tag)
