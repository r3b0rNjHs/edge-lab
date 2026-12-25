"""Cestas semanales de perpetuos (ideas `cesta-baja-volatilidad` y `cesta-corta-alts`, reglas en research/ideas.json,
fijadas antes de bajar datos). El corto de una moneda suelta lo arruina la cola (§83): aquí se reparte.

A: largo el 20 % de monedas más tranquilas, corto el 20 % más nervioso, peso ∝ 1/volatilidad, betas con BTC igualadas.
C (`cesta-nerviosas-baratas`): como A, pero corto solo donde el funding de la semana anterior no era negativo.
B: corto de toda la cesta de alternativas contra BTC, solo mientras la cesta/BTC está bajo su media de 8 semanas.

Uso: python research/cestas.py bajar   (velas diarias y funding de Binance, con caché; unos minutos)
     python research/cestas.py         (el estudio)
"""
from __future__ import annotations

import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, KCOLS, _csv_from_zip, binance_symbols  # noqa: E402
from posicion_minorista import LISTED_BEFORE, OUT, fetch_funding, get, months_of, pmap, tstat  # noqa: E402

C = Path("/tmp/externos/cestas")
M0, M1 = "2020-07", "2026-11"
MONDAYS = pd.date_range("2020-10-05", "2026-11-23", freq="W-MON", tz="UTC")
HALF = pd.Timestamp("2024-01-01", tz="UTC")
TOP, MIN_N, Q, FEE, TREND = 60, 25, 0.2, 0.001, 8
WK, DAY = pd.Timedelta(days=7), pd.Timedelta(days=1)


def fetch_klines(sym: str) -> pd.DataFrame | None:
    ms = months_of("klines", sym)
    if not ms or pd.Timestamp(ms[0] + "-01", tz="UTC") >= LISTED_BEFORE:
        return None
    parts = [_csv_from_zip(b).set_axis(KCOLS, axis=1) for m in ms if M0 <= m <= M1
             if (b := get(f"{BV}/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip"))]
    if not parts:
        return None
    d = pd.concat(parts)
    t = pd.to_numeric(d.open_time)
    d.index = pd.to_datetime(t.where(t < 1e14, t // 1000), unit="ms", utc=True)
    d = d[["open", "close", "quote_volume"]].astype(float)
    return d[~d.index.duplicated()].sort_index().assign(sym=sym)


def cached_part(kind: str, xs: list, fn) -> list:
    """Baja un trozo y lo guarda: si se corta, al repetir solo faltan los demás."""
    f = C / f"{kind}_{hashlib.md5(repr(xs).encode()).hexdigest()}.pkl"
    if not f.exists():
        got = [x for x in pmap(fn, xs, 24) if x is not None]
        pd.to_pickle(pd.concat(got) if got else None, f)
    return [pd.read_pickle(f)]


def _klines(syms: list[str]) -> list:
    return cached_part("k", syms, fetch_klines)


def _funding(jobs: list) -> list:
    return cached_part("f", jobs, fetch_funding)


def split(fn, xs: list) -> list:
    """Reparte el trabajo en 4 procesos: leer los zip gasta CPU."""
    with ProcessPoolExecutor(4) as ex:
        return [r for part in ex.map(fn, [xs[i::24] for i in range(24)]) for r in part if r is not None]


def wide(k: pd.DataFrame) -> tuple[pd.DataFrame, ...]:
    """Aperturas, cierres y volumen; las velas congeladas de las retiradas (sin volumen) se borran."""
    k = k[k.quote_volume > 0]
    return tuple(k.pivot(columns="sym", values=c) for c in ("open", "close", "quote_volume"))


def universe(op: pd.DataFrame, vol: pd.DataFrame) -> dict[pd.Timestamp, list[str]]:
    ma = vol.rolling(30, min_periods=30).mean().shift(1)
    return {d: ma.loc[d][op.loc[d].notna()].dropna().nlargest(TOP).index.tolist() for d in MONDAYS}


def download() -> None:
    C.mkdir(parents=True, exist_ok=True)
    if not (C / "k.pkl").exists():
        syms = [s for s in binance_symbols() if s.endswith("USDT") and s not in OUT and s.isascii()]
        k = pd.concat(split(_klines, syms))
        k.to_pickle(C / "k.pkl")
        print("velas:", k.sym.nunique(), "monedas", len(k), flush=True)
    if not (C / "f.pkl").exists():
        op, _, vol = wide(pd.read_pickle(C / "k.pkl"))
        jobs = {(s, x.strftime("%Y-%m")) for d, ss in universe(op, vol).items() for s in {*ss, "BTCUSDT"} for x in (d, d + WK)}
        pd.concat(split(_funding, sorted(jobs))).to_pickle(C / "f.pkl")
        print("funding:", len(jobs), "archivos", flush=True)
    if not (C / "f0.pkl").exists():  # C necesita además el funding de la semana anterior
        op, _, vol = wide(pd.read_pickle(C / "k.pkl"))
        uni = {d: {*ss, "BTCUSDT"} for d, ss in universe(op, vol).items()}
        have = {(s, x.strftime("%Y-%m")) for d, ss in uni.items() for s in ss for x in (d, d + WK)}
        jobs = {(s, (d - WK).strftime("%Y-%m")) for d, ss in uni.items() for s in ss} - have
        pd.concat(split(_funding, sorted(jobs))).to_pickle(C / "f0.pkl")
        print("funding previo:", len(jobs), "archivos", flush=True)


def panel() -> pd.DataFrame:
    """Una fila por lunes y moneda: volatilidad y beta hasta el domingo, y rendimiento y funding de la semana."""
    op, cl, vol = wide(pd.read_pickle(C / "k.pkl"))
    f = pd.concat([pd.read_pickle(C / x) for x in ("f.pkl", "f0.pkl")]).drop_duplicates(["sym", "t"]).pivot(index="t", columns="sym", values="rate")
    r, last, rows = cl.pct_change(fill_method=None), cl.ffill(), []
    for d, ss in universe(op, vol).items():
        if len(ss) < MIN_N:
            continue
        w = r[(r.index >= d - 30 * DAY) & (r.index < d)]
        fw = f[(f.index > d) & (f.index <= d + WK)].sum()
        f0 = f[(f.index > d - WK) & (f.index <= d)].sum(min_count=1)
        b = w.BTCUSDT
        for s in {*ss, "BTCUSDT"}:
            out = op.at[d + WK, s] if pd.notna(op.at[d + WK, s]) else last.at[d + WK - DAY, s]
            rows.append((d, s, w[s].std(), w[s].cov(b) / b.var(), out / op.at[d, s] - 1, fw.get(s, np.nan), f0.get(s, np.nan)))
    p = pd.DataFrame(rows, columns=["d", "sym", "sd", "beta", "ret", "fund", "fund0"])
    print(f"{p.d.nunique()} semanas desde {p.d.min():%Y-%m-%d}, {p.sym.nunique()} monedas, "
          f"{p.fund.isna().mean():.1%} filas sin columna de funding")
    return p.fillna({"fund": 0.0})


def run(p: pd.DataFrame, weights) -> pd.DataFrame:
    """Resultado semanal de los pesos que da weights(fecha, tabla) (None = fuera), con la rotación real."""
    prev, rows = pd.Series(dtype=float), []
    for d, g in p.groupby("d"):
        g = g.set_index("sym")
        w = weights(d, g)
        w = pd.Series(dtype=float) if w is None else w
        x = g.reindex(w.index)
        pnl = w * (x.ret - x.fund)
        rows.append((d, (w * x.ret).sum(), -(w * x.fund).sum(), w.sub(prev, fill_value=0).abs().sum(),
                     (w * x.beta).sum(), w[w < 0].sum(), pnl.min() if len(w) else 0.0))
        prev = w * (1 + x.ret)  # al rotar se parte del tamaño al que ha llegado cada posición
    return pd.DataFrame(rows, columns=["d", "gross", "fund", "turn", "beta", "short", "worst"]).set_index("d")


def low_vol(_, g: pd.DataFrame, cheap: bool = False) -> pd.Series | None:
    g = g[g.sd > 0].sort_values("sd")
    n = int(len(g) * Q)
    top = g.iloc[-n:]
    if cheap:
        top = top[top.fund0 >= 0]
        if len(top) < 3:
            return None
    lo, hi = 1 / g.sd.iloc[:n], 1 / top.sd
    lo, hi = lo / lo.sum(), hi / hi.sum()
    ratio = (lo * g.beta[lo.index]).sum() / (hi * g.beta[hi.index]).sum()
    return pd.concat([lo, -hi * np.clip(ratio, 0.25, 1)])


def short_alts(_, g: pd.DataFrame) -> pd.Series:
    a = g[(g.index != "BTCUSDT") & (g.sd > 0)]
    w = 1 / a.sd
    return pd.concat([-w / w.sum(), pd.Series({"BTCUSDT": 1.0})])


def report(name: str, w: pd.DataFrame) -> pd.Series:
    x1 = w.gross + w.fund - FEE * w.turn
    x2 = x1 - FEE * w.turn
    print(f"\n== {name}: rotación {w.turn.mean():.2f}, beta {w.beta.mean():+.2f}, pata corta {w.short.mean():.2f}")
    for lab, s in (("total", w.index >= MONDAYS[0]), ("mitad 1", w.index < HALF), ("mitad 2", w.index >= HALF),
                   ("últ. 52", w.index >= w.index[-52]), ("2020-21", w.index.year < 2022)):
        print(f"  {lab:8s} n {s.sum():3d} bruto {w.gross[s].mean():+.2%} funding {w.fund[s].mean():+.2%} ×1 {x1[s].mean():+.2%} "
              f"(t {tstat(x1[s]):+.2f}, mediana {x1[s].median():+.2%}) ×2 {x2[s].mean():+.2%}")
    o, cum = x1.sort_values(), (1 + x1).cumprod()
    print(f"  sin las 10 mejores {o[:-10].mean():+.2%} · sin las 10 peores {o[10:].mean():+.2%} · peor semana {o.iloc[0]:+.1%} "
          f"({o.index[0]:%Y-%m-%d}) · peor moneda-semana {w.worst.min():+.1%} · Sharpe {x1.mean() / x1.std() * 52 ** .5:.2f} · "
          f"peor caída {(cum / cum.cummax().clip(lower=1) - 1).min():.0%}")
    print("  por años", {int(y): f"{v:+.2%}" for y, v in x1.groupby(x1.index.year).mean().items()})
    return x1


def study() -> None:
    p = panel()
    report("A baja volatilidad", run(p, low_vol))
    report("C baja volatilidad, corto solo sin funding en contra", run(p, lambda d, g: low_vol(d, g, True)))
    always = run(p, short_alts)
    # índice cesta/BTC con el rendimiento de precio de cada semana; la media de 8 incluye la última cerrada
    btc = p[p.sym == "BTCUSDT"].set_index("d").ret
    idx = ((1 + btc - always.gross) / (1 + btc)).cumprod()
    known = pd.concat([pd.Series({idx.index[0]: 1.0}), idx.set_axis(idx.index + WK)])  # valor conocido cada lunes
    on = known < known.rolling(TREND).mean()
    on = on.reindex(always.index)
    report("B corta de alternativas con tendencia", run(p, lambda d, g: short_alts(d, g) if on[d] else None))
    x = report("control: siempre dentro", always)
    print(f"\ndentro {on.sum()} semanas: {x[on].mean():+.2%} (t {tstat(x[on]):+.2f}) · fuera {(~on).sum()}: {x[~on].mean():+.2%} (t {tstat(x[~on]):+.2f})")


if __name__ == "__main__":
    download() if sys.argv[1:2] == ["bajar"] else study()
