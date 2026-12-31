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
        by[f.name.split("-1m-")[0]] += [(int(r[0]) // 1000, float(r[3]), float(r[4]), float(r[7])) for r in rows]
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


def confirm(folder: Path, k=0.03, M=60, okx=False):
    """La elegida en §205, sin tocarla, en datos no mirados (2023-01 → 2026-06; con okx=True, el historial de OKX 2023-2026)."""
    import datetime as dt
    by = read_okx(folder) if okx else {s: [r[:3] for r in v] for s, v in read_binance(folder).items()}; print(f"{len(by)} monedas · confirmación k {k:.0%}, M {M} min")
    tr = [(ts, r, s) for s, rows in by.items() for ts, r in trades(rows, k, M)]
    show("todo", tr)
    for y in sorted({dt.datetime.fromtimestamp(x[0], dt.timezone.utc).year for x in tr}):
        show(str(y), [x for x in tr if dt.datetime.fromtimestamp(x[0], dt.timezone.utc).year == y])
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


def account(folder: Path, k=0.03, M=60):
    """La cuenta: cada llenado usa una fracción f del capital (sin superar 1× de nocional entre todas las abiertas). Volumen del minuto del llenado."""
    by = read_binance(folder)
    tr = []
    for s, rows in by.items():
        rows = sorted(set(rows)); vol = {r[0]: r[3] for r in rows}
        for ts, r in trades([(a, b, c) for a, b, c, _ in rows], k, M):
            tr.append((ts, r, s, vol.get(ts, 0.0)))
    tr.sort()
    v = np.array([x[3] for x in tr]); print(f"volumen del minuto del llenado: mediana {np.median(v)/1e6:.1f} M$ · p10 {np.percentile(v,10)/1e6:.1f} M$")
    conc = collections.Counter(x[0] // 3600 for x in tr); print(f"llenados en la misma hora: máximo {max(conc.values())} · p99 {np.percentile(list(conc.values()),99):.0f}")
    for f in (0.02, 0.05, 0.10, 0.20):
        eq, peak, dd, yr, open_ = 1.0, 1.0, 0.0, collections.defaultdict(lambda: 1.0), []
        for ts, r, s, _ in tr:
            open_ = [o for o in open_ if o > ts]
            w = min(f, max(0.0, 1.0 - f * len(open_)))  # nocional total ≤ 1× el capital
            if w <= 0:
                continue
            open_.append(ts + M * 60)
            g = 1 + w * r; eq *= g; yr[datetime.fromtimestamp(ts, timezone.utc).year] *= g
            peak = max(peak, eq); dd = min(dd, eq / peak - 1)
        years = (tr[-1][0] - tr[0][0]) / (365 * 86400)
        print(f"f {f:.0%} por llenado: × {eq:.2f} en {years:.1f} años ({eq ** (1 / years) - 1:+.0%} al año) · caída máx. {dd:+.0%} · "
              + " · ".join(f"{y} {v - 1:+.0%}" for y, v in sorted(yr.items())))


if __name__ == "__main__":
    if sys.argv[1] == "cuenta":
        from datetime import datetime, timezone
        account(Path(sys.argv[2])); sys.exit()
    if sys.argv[1] in ("confirmar", "confirmar_okx"):
        confirm(Path(sys.argv[2]), okx=sys.argv[1] == "confirmar_okx"); sys.exit()
    mode, folder = sys.argv[1], Path(sys.argv[2])
    by = {s: [r[:3] for r in v] for s, v in read_binance(folder).items()} if mode == "binance" else read_okx(folder)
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
