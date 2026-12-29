"""Corto de 72 h tras un sacudón de ±5 % en un minuto (idea sacudon-corto-72h, RESULTS §165).

Uso (desde research/):  python sacudon_corto.py bajar | medir      (carpeta de datos: EDGE_SACUDON_DIR o /tmp/externos/sacudon)

Regla en research/ideas.json, fijada el 29-12-2026 antes de bajar datos: 150 perpetuos USDT de Binance al azar (retirados incluidos),
2025-06-01 a 2026-05-31. Suceso: una vela de 1 min cierra a ≥ 5 % del cierre anterior con ≥ 1 M$ en 24 h. Entrada 5 min después del
cierre del sacudón, salida a las 72 h, corto en la moneda y largo en BTC. A) tras bajada; B) tras subida. Control: la misma moneda en
momentos al azar sin sacudón. Costes 13 pb por lado y pata, funding real, liquidación si el precio sube un 95 %.
"""
from __future__ import annotations

import os
import random
import re
import sys
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
from externos import BV, BV_LIST, CACHE, _get, binance_funding, binance_symbols

OUT = Path(os.environ.get("EDGE_SACUDON_DIR", "/tmp/externos/sacudon"))
# primer y último mes de datos, y sucesos desde, hasta y corte de mitades. EDGE_SACUDON_2026=1: el periodo de §158 (diagnóstico, no la regla)
PER = ("2026-05-01", "2026-11-01", "2026-06-10", "2026-11-28", "2026-09-04") if os.environ.get("EDGE_SACUDON_2026") else \
    ("2025-05-01", "2026-06-01", "2025-06-01", "2026-06-01", "2025-12-01")
F0, F1 = PER[0], f"{pd.Timestamp(PER[1]) + pd.offsets.MonthEnd(1):%Y-%m-%d}"
MONTHS = [f"{m:%Y-%m}" for m in pd.date_range(PER[0], PER[1], freq="MS")]
T0 = int(pd.Timestamp(PER[0], tz="UTC").timestamp()) // 60
N = int((pd.Timestamp(PER[1], tz="UTC") + pd.offsets.MonthBegin(1)).timestamp()) // 60 - T0
A0, A1, MID = (int(pd.Timestamp(x, tz="UTC").timestamp()) // 60 - T0 for x in PER[2:])
MOVE, WAIT, HOLD, VOL, COST, LIQ, DAY = 0.05, 6, 72 * 60, 1e6, 0.0013, 1.95, 1440
OUTSIDE = {"BTCUSDT", "ETHUSDT", "BTCDOMUSDT", "DEFIUSDT", "BLUEBIRDUSDT", "FOOTBALLUSDT", "ALLUSDT", "USDCUSDT", "BTCSTUSDT"}


def alive(sym: str) -> bool:
    """¿Tiene velas de 1 min en algún mes de 2025-06 a 2026-05?"""
    b = _get(f"{BV_LIST}?prefix=data/futures/um/monthly/klines/{sym}/1m/", tries=6)
    return bool(set(re.findall(r"-1m-(\d{4}-\d{2})\.zip<", b.decode())) & set(MONTHS[1:-1]))


def client() -> httpx.Client:
    """Un cliente por proceso con conexiones reutilizadas: abrir una por archivo tarda 20 veces más."""
    global _C
    _C = globals().get("_C") or httpx.Client(timeout=60)
    return _C


def month(url: str) -> bytes | None:
    for i in range(6):
        try:
            r = client().get(url)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except httpx.HTTPError:
            time.sleep(1 + i)
    raise RuntimeError(url)


def fetch(sym: str) -> str:
    """Baja las velas de 1 min y deja apertura, máximo, cierre y volumen en una rejilla de minutos (NaN = sin vela)."""
    f = OUT / f"{sym}.npy"
    if f.exists():
        return sym
    a = np.full((4, N), np.nan, np.float32)
    client()
    with ThreadPoolExecutor(5) as ex:
        zips = list(ex.map(month, [f"{BV}/monthly/klines/{sym}/1m/{sym}-1m-{m}.zip" for m in MONTHS]))
    for z in zips:
        if not z:
            continue
        zf = zipfile.ZipFile(BytesIO(z))
        raw = zf.read(zf.namelist()[0])
        d = pd.read_csv(BytesIO(raw), header=0 if raw[:1].isalpha() else None, usecols=[0, 1, 2, 4, 7]).to_numpy(float)
        t = d[:, 0]
        i = (np.where(t > 1e14, t / 1000, t) // 60000).astype(int) - T0
        a[:, i] = d[:, 1:].T
    np.save(OUT / f"tmp_{sym}.npy", a)
    os.replace(OUT / f"tmp_{sym}.npy", f)
    return sym


def funding(sym: str) -> tuple[np.ndarray, np.ndarray]:
    f = binance_funding(sym, F0, F1)
    if f.empty:
        return np.zeros(0, int), np.zeros(0)
    return np.asarray(f.index.tz_convert(None).to_numpy().astype("datetime64[s]").astype(int) // 60 - T0), f.rate.to_numpy(float)


def coin(args: tuple[str, int]) -> list[dict]:
    sym, seed = args
    o, h, c, v = np.load(OUT / f"{sym}.npy")
    b = np.load(OUT / "BTCUSDT.npy")[0]
    ft, fr = funding(sym)
    bt, bf = funding("BTCUSDT")
    r = np.full(N, np.nan)
    r[1:] = c[1:] / c[:-1] - 1
    v24 = np.concatenate([np.zeros(DAY), (cs := np.cumsum(np.nan_to_num(v).astype(float)))[DAY - 1:-1]])
    v24[DAY + 1:] -= cs[:-DAY - 1]
    shock = np.flatnonzero((np.abs(r) >= MOVE) & (r > -0.5) & (r < 1))  # fuera los cambios de contrato
    if not np.isfinite(c).any():
        return []
    last = np.flatnonzero(np.isfinite(c))[-1]

    def trade(e: int) -> dict | None:
        if not (0 <= e < N) or not np.isfinite(o[e]) or v24[e] < VOL:
            return None
        x = min(e + HOLD, last)  # si la retiran antes, se cierra en su última vela
        px = o[x] if np.isfinite(o[x]) else c[np.flatnonzero(np.isfinite(c[:x]))[-1]]
        liq = np.nanmax(h[e:x + 1]) >= LIQ * o[e]
        mv = float(px / o[e] - 1)
        fc = float(fr[(ft > e) & (ft <= x)].sum())
        rb = float(b[x] / b[e] - 1)
        g = (-1.0 if liq else -mv + fc) + rb - float(bf[(bt > e) & (bt <= x)].sum())
        return dict(mv=mv, btc=rb, fund=fc, liq=liq, gross=g, net=g - 4 * COST, net2=g - 8 * COST, cut=x < e + HOLD)

    rng, rows, busy = np.random.default_rng(seed), [], -1
    for t in shock:
        e = t + WAIT
        if not A0 <= t < A1 or e < busy or v24[t] < VOL:
            continue
        if (k := trade(e)) is None:
            continue
        busy = e + HOLD
        ctl = []
        for _ in range(300):
            q = e + int(rng.integers(7 * DAY, 30 * DAY)) * int(rng.choice([-1, 1]))
            if np.any((shock >= q - HOLD) & (shock <= q + HOLD)):
                continue
            if (kc := trade(q)) is not None:
                ctl.append(kc)
            if len(ctl) == 5:
                break
        rows.append(dict(sym=sym, t=int(t), side="A bajada" if r[t] < 0 else "B subida", size=float(r[t]), **k, nctl=len(ctl),
                         ctl=float(np.mean([z["net"] for z in ctl])) if ctl else np.nan))
    return rows


def raw(sym: str) -> list[tuple[int, bool, float]]:
    """Como en §158: todos los sacudones separados ≥ 30 min, aunque se pisen, y cuánto se mueve la moneda en 72 h (sin costes)."""
    o, _, c, _ = np.load(OUT / f"{sym}.npy")
    r = np.full(N, np.nan)
    r[1:] = c[1:] / c[:-1] - 1
    out, prev = [], -10 ** 9
    for t in np.flatnonzero((np.abs(r) >= MOVE) & (r > -0.5) & (r < 1)):
        gap, prev = t - prev, t
        e = t + WAIT
        if gap >= 30 and A0 <= t < A1 and e + HOLD < N and np.isfinite(o[e]) and np.isfinite(o[e + HOLD]):
            out.append((int(t), bool(r[t] < 0), float(o[e + HOLD] / o[e] - 1)))
    return out


def ct(x: np.ndarray, g: np.ndarray) -> float:
    """t con el error agrupado por semana."""
    s = pd.Series(x - x.mean()).groupby(g).sum().to_numpy()
    k = len(s)
    return float(x.mean() / (np.sqrt((s ** 2).sum() * k / (k - 1)) / len(x)))


def report(d: pd.DataFrame, name: str) -> None:
    wk = ((d.t + T0) // (7 * DAY)).to_numpy()
    x, h1 = d.net.to_numpy(), (d.t < MID).to_numpy()
    print(f"\n== {name}: {len(d)} sucesos, {d.sym.nunique()} monedas, {len(set(wk))} semanas · liquidadas {int(d.liq.sum())} · cortadas por retirada {int(d.cut.sum())}")
    print(f"  moneda a 72 h: media {d.mv.mean():+.2%}, mediana {d.mv.median():+.2%} · BTC {d.btc.mean():+.2%} · funding que cobra el corto {d.fund.mean():+.2%}")
    print(f"  neta ×1 {x.mean():+.2%} (t {ct(x, wk):+.2f}) · mediana {np.median(x):+.2%} · acierto {(x > 0).mean():.0%} · mitades {x[h1].mean():+.2%} ({h1.sum()}) / {x[~h1].mean():+.2%} ({(~h1).sum()}) · neta ×2 {d.net2.mean():+.2%}")
    k = d[d.nctl > 0]
    df, kw, kh = (k.net - k.ctl).to_numpy(), ((k.t + T0) // (7 * DAY)).to_numpy(), (k.t < MID).to_numpy()
    print(f"  control ({len(k)} con control) {k.ctl.mean():+.2%} · diferencia {df.mean():+.2%} (t {ct(df, kw):+.2f}) · mitades {df[kh].mean():+.2%} / {df[~kh].mean():+.2%}")
    s = pd.Series(x).groupby(wk).sum()
    print(f"  sin la semana que más aporta {x[wk != s.idxmax()].mean():+.2%} · sin la moneda que más aporta {d[d.sym != d.groupby('sym').net.sum().idxmax()].net.mean():+.2%} · peores {np.round(np.sort(x)[:5], 2)} · mejores {np.round(np.sort(x)[-5:], 2)}")


def main(what: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    lst = OUT / "muestra.txt"
    if what == "bajar":
        if not lst.exists():
            syms = [s for s in binance_symbols() if s.endswith("USDT") and s not in OUTSIDE]
            with ThreadPoolExecutor(12) as ex:
                ok = [s for s, y in zip(syms, ex.map(alive, syms)) if y]
            print(f"{len(syms)} símbolos, {len(ok)} con velas en el periodo")
            lst.write_text("\n".join(sorted(random.Random(29).sample(sorted(ok), 150))))
        with ProcessPoolExecutor(6) as ex:
            for i, _ in enumerate(ex.map(fetch, ["BTCUSDT", *lst.read_text().split()]), 1):
                if i % 25 == 0:
                    print(i, "monedas", flush=True)

        def fund(u: str) -> None:
            f = CACHE / re.sub(r"[^A-Za-z0-9._-]", "_", u.split("://", 1)[1])  # el mismo nombre que usa externos._cached
            if not f.exists():
                f.write_bytes(month(u) or b"")
        with ThreadPoolExecutor(16) as ex:
            list(ex.map(fund, [f"{BV}/monthly/fundingRate/{s}/{s}-fundingRate-{m}.zip" for s in ["BTCUSDT", *lst.read_text().split()] for m in MONTHS]))
        return
    syms = lst.read_text().split()
    with ProcessPoolExecutor(4) as ex:
        a = pd.DataFrame([r for rs in ex.map(raw, syms) for r in rs], columns=["t", "baja", "mv"])
        d = pd.DataFrame([r for rs in ex.map(coin, [(s, i) for i, s in enumerate(syms)]) for r in rs])
    d.to_csv(OUT / "sucesos.csv", index=False)
    print("Todos los sacudones, como en §158 (movimiento de la moneda en 72 h, sin costes):")
    a["mes"] = pd.to_datetime((a.t + T0) * 60, unit="s").dt.strftime("%Y-%m")
    for b, g in a.groupby("baja"):
        print(f"  tras {'bajada' if b else 'subida'}: {len(g)} · media {g.mv.mean():+.1%} (t {ct(g.mv.to_numpy(), (g.t // (7 * DAY)).to_numpy()):+.1f}) · mediana {g.mv.median():+.1%} · "
              + " · ".join(f"{m} {x.mv.mean():+.1%} ({len(x)})" for m, x in g.groupby("mes")))
    for s, g in d.groupby("side"):
        report(g, s)
    report(d, "los dos juntos (informativo)")
    dia = pd.to_datetime((d.t + T0) * 60, unit="s").dt.strftime("%F")
    for s, g in d[~dia.isin(["2025-10-10", "2025-10-11"])].groupby("side"):
        report(g, s + ", sin el 10 y el 11-10-2025 (visto después)")


if __name__ == "__main__":
    main(sys.argv[1])
