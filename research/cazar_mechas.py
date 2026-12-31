"""Cazar mechas: compras «solo maker» a −k % del cierre del minuto anterior, venta a mercado M minutos después (idea cazar-mechas, 31-12-2026).

  python research/cazar_mechas.py binance <carpeta con <SYM>USDT-1m-2026-MM.zip>     regla: diseño jul-sep, prueba oct-dic
  python research/cazar_mechas.py okx <carpeta con <INST>-candlesticks-2026-MM-DD.zip>  control: jun-jul, monedas de OKX

Llenado solo si el mínimo del minuto queda POR DEBAJO del límite (no basta con tocarlo). Costes 0,02 % + 0,05 % + 0,02 %.
"""
from __future__ import annotations

import collections, io, math, sys, zipfile
from pathlib import Path

import numpy as np

COST = 0.0009
KS, MS = (0.02, 0.03, 0.05, 0.08), (5, 15, 60)


def read_binance(folder: Path):
    by = collections.defaultdict(list)
    for f in sorted(folder.glob("*.zip")):
        z = zipfile.ZipFile(f); txt = z.read(z.namelist()[0]).decode()
        rows = [r.split(",") for r in txt.strip().splitlines()]
        if not rows[0][0].isdigit():
            rows = rows[1:]
        by[f.name.split("-1m-")[0]] += [(int(r[0]) // 1000, float(r[3]), float(r[4])) for r in rows]
    return by


def read_okx(folder: Path):
    by = collections.defaultdict(list)
    for f in sorted(folder.glob("*.zip")):
        z = zipfile.ZipFile(f); txt = z.read(z.namelist()[0]).decode(errors="ignore").strip().splitlines()[1:]
        inst = f.name.split("-candlesticks-")[0]
        for r in txt:
            c = r.split(",")
            try:
                by[inst].append((int(c[8]) // 1000, float(c[3]), float(c[4])))
            except (ValueError, IndexError):
                pass
    return by


def trades(rows, k, M):
    rows = sorted(set(rows)); t = np.array([r[0] for r in rows]); lo = np.array([r[1] for r in rows]); cl = np.array([r[2] for r in rows])
    out, i = [], 1
    while i < len(rows) - M:
        lim = cl[i - 1] * (1 - k)
        if lo[i] < lim and t[i] - t[i - 1] == 60 and t[i + M] - t[i] == 60 * M:
            out.append((int(t[i]), cl[i + M] / lim - 1 - COST)); i += M + 1
        else:
            i += 1
    return out


def summarize(tr):
    if not tr:
        return dict(n=0, mean=float("nan"), t=float("nan"))
    x = np.array([r for _, r, _ in tr]); day = collections.defaultdict(float)
    for ts, r, _ in tr:
        day[ts // 86400] += r
    d = np.array(list(day.values()))
    t = d.mean() / (d.std(ddof=1) / math.sqrt(len(d))) if len(d) > 2 and d.std() > 0 else float("nan")
    return dict(n=len(x), mean=x.mean(), med=float(np.median(x)), win=(x > 0).mean(), t=t, dias=len(d), worst=x.min())


def run(by, split):
    res = {}
    for k in KS:
        for M in MS:
            tr = [(ts, r, s) for s, rows in by.items() for ts, r in trades(rows, k, M)]
            res[(k, M)] = tr
    return res


def show(tag, tr):
    s = summarize(tr)
    if s["n"]:
        print(f"   {tag}: {s['n']} llenados en {s['dias']} días · neto medio {s['mean']*100:+.2f} % · mediana {s['med']*100:+.2f} % · "
              f"ganan {s['win']:.0%} · t por días {s['t']:+.2f} · peor {s['worst']*100:+.1f} %")
    else:
        print(f"   {tag}: sin llenados")
    return s


def confirm(folder: Path, k=0.03, M=60):
    """La elegida en §205, sin tocarla, en datos no mirados (2023-01 → 2026-06)."""
    import datetime as dt
    by = read_binance(folder); print(f"{len(by)} monedas · confirmación k {k:.0%}, M {M} min")
    tr = [(ts, r, s) for s, rows in by.items() for ts, r in trades(rows, k, M)]
    show("todo", tr)
    for y in sorted({dt.datetime.utcfromtimestamp(x[0]).year for x in tr}):
        show(str(y), [x for x in tr if dt.datetime.utcfromtimestamp(x[0]).year == y])
    mid = np.median([x[0] for x in tr]); show("1.ª mitad", [x for x in tr if x[0] < mid]); show("2.ª mitad", [x for x in tr if x[0] >= mid])
    c = collections.Counter(); dd = collections.Counter()
    for ts, r, s in tr:
        c[s] += r; dd[ts // 86400] += r
    tot = sum(c.values()); print(f"   total {tot*100:+.0f} puntos · mejor moneda {c.most_common(1)[0]} · mejor día {dd.most_common(1)[0][1]*100:+.0f} puntos · "
          f"sin el mejor día {(tot - dd.most_common(1)[0][1])*100:+.0f} · peor día {min(dd.values())*100:+.0f}")
    print("Otras celdas (informativo):")
    for kk in KS:
        for MM in MS:
            show(f"k {kk:.0%} M {MM}", [(ts, r, s) for s, rows in by.items() for ts, r in trades(rows, kk, MM)])


if __name__ == "__main__":
    if sys.argv[1] == "confirmar":
        confirm(Path(sys.argv[2])); sys.exit()
    mode, folder = sys.argv[1], Path(sys.argv[2])
    by = read_binance(folder) if mode == "binance" else read_okx(folder)
    print(f"{len(by)} monedas")
    split = 1790812800 if mode == "binance" else 1782864000  # 01-10-2026 · 01-07-2026
    res = run(by, split)
    best = None
    for (k, M), tr in res.items():
        d = [x for x in tr if x[0] < split]; p = [x for x in tr if x[0] >= split]
        print(f"k {k:.0%} · M {M} min")
        sd = show("diseño", d); show("prueba", p)
        if sd["n"] >= 30 and (best is None or sd["mean"] > best[1]):
            best = ((k, M), sd["mean"])
    if mode == "binance" and best:
        (k, M), _ = best
        p = [x for x in res[(k, M)] if x[0] >= split]
        print(f"\n== ELEGIDA en diseño: k {k:.0%}, M {M} min ==")
        sp = show("prueba", p)
        mid = np.median([x[0] for x in p]) if p else 0
        show("prueba 1.ª mitad", [x for x in p if x[0] < mid]); show("prueba 2.ª mitad", [x for x in p if x[0] >= mid])
        bycoin = collections.Counter()
        for ts, r, s in p:
            bycoin[s] += r
        tot = sum(bycoin.values())
        if bycoin:
            c, v = bycoin.most_common(1)[0]
            print(f"   moneda que más aporta: {c} {v*100:+.1f} puntos de {tot*100:+.1f}")
