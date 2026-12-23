"""Grandes contra minoristas (idea `posicion-minorista`, regla en research/ideas.json, fijada antes de bajar datos).

Cada lunes ordena los 60 perpetuos de Binance con más volumen por S = ln(posiciones de los grandes, largo/corto) −
ln(cuentas de todos, largo/corto) (hipótesis A, nivel) o por el cambio semanal de S (B). Largo el 20 % más alto, corto
el 20 % más bajo, una semana, con funding real y costes. Control: S limpia de la subida previa de 7 y 30 días.

Uso: python research/posicion_minorista.py bajar [funding|posiciones]   (unos minutos, con caché)
     python research/posicion_minorista.py         (el estudio)
"""
from __future__ import annotations

import io
import re
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, BV_LIST, KCOLS, _csv_from_zip, binance_symbols  # noqa: E402

C = Path("/tmp/externos/posicion")
OUT = {"USDCUSDT", "PAXGUSDT", "XAUTUSDT", "USDEXUSDT", "USDBRLUSDT", "BTCDOMUSDT", "DEFIUSDT", "FOOTBALLUSDT",
       "BLUEBIRDUSDT"}
M0, M1 = "2021-11", "2026-11"
LISTED_BEFORE = pd.Timestamp("2025-09-01", tz="UTC")
MONDAYS = pd.date_range("2022-01-03", "2026-11-23", freq="W-MON", tz="UTC")
HALF = pd.Timestamp("2024-07-01", tz="UTC")
TOP, Q = 60, 0.2
# sin límites explícitos por el proxy, cada petición abriría una conexión nueva (15 veces más lento)
http = httpx.Client(timeout=60, limits=httpx.Limits(max_connections=32, max_keepalive_connections=32))


def get(url: str) -> bytes | None:
    for i in range(4):
        try:
            r = http.get(url)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.content
        except httpx.HTTPError:
            if i == 3:
                raise
    return None


def pmap(fn, xs, n=32):
    with ThreadPoolExecutor(n) as ex:
        return list(ex.map(fn, xs))


def months_of(kind: str, sym: str) -> list[str]:
    """Meses con archivo, según el listado (así no se piden archivos que no existen)."""
    prefix = f"data/futures/um/monthly/{kind}/{sym}/" + ("1d/" if kind == "klines" else "")
    r = get(f"{BV_LIST}?prefix={prefix}&max-keys=1000").decode()
    return sorted({m for m in re.findall(r"-(\d{4}-\d{2})\.zip</Key>", r)})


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


def fetch_metric(job: tuple[str, pd.Timestamp]) -> tuple:
    sym, day = job
    b = get(f"{BV}/daily/metrics/{sym}/{sym}-metrics-{day:%Y-%m-%d}.zip")
    if not b:
        return sym, day, np.nan, np.nan
    d = pd.read_csv(io.BytesIO(zipfile.ZipFile(io.BytesIO(b)).read(zipfile.ZipFile(io.BytesIO(b)).namelist()[0])))
    d["t"] = pd.to_datetime(d.create_time, utc=True)  # los archivos recientes vienen desordenados
    d = d[(d.t <= day + pd.Timedelta(hours=23)) & (d.t >= day)].sort_values("t")
    d = d.dropna(subset=["sum_toptrader_long_short_ratio", "count_long_short_ratio"])
    d = d[(d.sum_toptrader_long_short_ratio > 0) & (d.count_long_short_ratio > 0)]
    if d.empty:
        return sym, day, np.nan, np.nan
    x = d.iloc[-1]
    return sym, day, x.sum_toptrader_long_short_ratio, x.count_long_short_ratio


def _metrics(jobs: list) -> list:
    return pmap(fetch_metric, jobs, 16)


def fetch_funding(job: tuple[str, str]) -> pd.DataFrame | None:
    sym, m = job
    b = get(f"{BV}/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip")
    if not b:
        return None
    d = _csv_from_zip(b)
    t = pd.to_datetime(pd.to_numeric(d.calc_time), unit="ms", utc=True).dt.round("min")
    return pd.DataFrame({"sym": sym, "t": t, "rate": pd.to_numeric(d.last_funding_rate)})


def universe(k: pd.DataFrame) -> dict[pd.Timestamp, list[str]]:
    vol = k.pivot(columns="sym", values="quote_volume")
    ma = vol.rolling(30, min_periods=30).mean().shift(1)  # hasta el domingo, ya cerrado
    op = k.pivot(columns="sym", values="open")
    res = {}
    for d in MONDAYS:
        v = ma.loc[d][op.loc[d].notna()].dropna()
        res[d] = v.nlargest(TOP).index.tolist()
    return res


def download(part: str = "") -> None:
    """Sin `part` lo baja todo; con las velas ya bajadas, `funding` y `posiciones` pueden ir a la vez en dos procesos."""
    C.mkdir(parents=True, exist_ok=True)
    if not (C / "k.pkl").exists():
        syms = [s for s in binance_symbols() if s.endswith("USDT") and s not in OUT and s.isascii()]
        k = pd.concat([x for x in pmap(fetch_klines, syms) if x is not None])
        k.to_pickle(C / "k.pkl")
        print("velas:", k.sym.nunique(), "monedas", len(k), flush=True)
    uni = universe(pd.read_pickle(C / "k.pkl"))
    if part in ("", "funding") and not (C / "f.pkl").exists():
        jobs = {(s, x.strftime("%Y-%m")) for d, ss in uni.items() for s in ss for x in (d, d + pd.Timedelta(days=7))}
        pd.concat([x for x in pmap(fetch_funding, sorted(jobs)) if x is not None]).to_pickle(C / "f.pkl")
        print("funding:", len(jobs), "archivos", flush=True)
    if part in ("", "posiciones") and not (C / "m.pkl").exists():
        jobs = {(s, d - pd.Timedelta(days=n)) for d, ss in uni.items() for s in ss for n in (1, 8)}
        with ProcessPoolExecutor(3) as ex:  # leer los zip gasta CPU: tres procesos, 16 descargas cada uno
            parts = ex.map(_metrics, [sorted(jobs)[i::3] for i in range(3)])
        m = pd.DataFrame([r for x in parts for r in x], columns=["sym", "day", "big", "all"])
        m.to_pickle(C / "m.pkl")
        print("posiciones:", len(m), "archivos, sin dato", m.big.isna().sum(), flush=True)


def tstat(x: pd.Series) -> float:
    return x.mean() / x.std() * np.sqrt(len(x))


def panel() -> pd.DataFrame:
    """Una fila por lunes y moneda: señal, subidas previas, resultado de la semana y funding de un largo."""
    k, m, f = (pd.read_pickle(C / x) for x in ("k.pkl", "m.pkl", "f.pkl"))
    op, cl = k.pivot(columns="sym", values="open"), k.pivot(columns="sym", values="close")
    last, vol = cl.ffill(), k.pivot(columns="sym", values="quote_volume")
    m["s"] = np.log(m.big) - np.log(m["all"])
    s = m.pivot(index="day", columns="sym", values="s")
    fr = f.drop_duplicates(["sym", "t"]).pivot(index="t", columns="sym", values="rate")
    rows, wk = [], pd.Timedelta(days=7)
    for d, ss in universe(k).items():
        fw = fr[(fr.index > d) & (fr.index <= d + wk)].sum()
        for x in ss:
            if not vol[x].get(d - pd.Timedelta(days=1), 0) > 0:  # retirada: Binance sigue publicando velas congeladas
                continue
            o = op.at[d, x]
            out = op.at[d + wk, x] if d + wk in op.index and pd.notna(op.at[d + wk, x]) else last.at[d + pd.Timedelta(days=6), x]
            c = last[x]
            rows.append((d, x, s.at[d - pd.Timedelta(days=1), x], s.at[d - pd.Timedelta(days=8), x],
                         o / c.get(d - pd.Timedelta(days=8), np.nan) - 1, o / c.get(d - pd.Timedelta(days=31), np.nan) - 1,
                         out / o - 1, fw.get(x, 0.0)))
    p = pd.DataFrame(rows, columns=["d", "sym", "s", "s1", "r7", "r30", "ret", "fund"])
    p["A"], p["B"] = p.s, p.s - p.s1
    for h in "AB":
        p[h + "_c"] = np.nan
        for _, g in p.dropna(subset=[h, "r7", "r30"]).groupby("d"):
            r = g[[h, "r7", "r30"]].rank(pct=True)
            X = np.c_[np.ones(len(r)), r.r7, r.r30]
            p.loc[g.index, h + "_c"] = r[h] - X @ np.linalg.lstsq(X, r[h], rcond=None)[0]
    return p


def weekly(p: pd.DataFrame, col: str) -> pd.DataFrame:
    """Resultado semanal por unidad de dinero en cada pata: bruto (precio), funding y rotación."""
    prev, rows = pd.Series(dtype=float), []
    for d, g in p.dropna(subset=[col, "ret"]).groupby("d"):
        n = int(len(g) * Q)
        if n < 5:
            continue
        g = g.sort_values(col)
        w = pd.Series(0.0, index=g.sym)
        w.iloc[-n:], w.iloc[:n] = 1 / n, -1 / n
        g = g.set_index("sym")
        w = w[w != 0]
        turn = w.sub(prev, fill_value=0).abs().sum()
        rows.append((d, (w * g.ret.reindex(w.index)).sum(), -(w * g.fund.reindex(w.index)).sum(), turn, n,
                     g.ret.reindex(w.index[w > 0]).mean(), g.ret.reindex(w.index[w < 0]).mean()))
        prev = w
    return pd.DataFrame(rows, columns=["d", "gross", "fund", "turn", "n", "rl", "rs"]).set_index("d")


def study() -> None:
    p = panel()
    print(f"{p.d.nunique()} semanas, {len(p)} filas, {p.sym.nunique()} monedas; con señal A {p.A.notna().mean():.1%}, B {p.B.notna().mean():.1%}")
    print("correlación de rangos media con r7 / r30:",
          {h: [round(p.groupby('d')[[h, r]].apply(lambda g, r=r: g.corr('spearman').iloc[0, 1]).mean(), 2) for r in ("r7", "r30")] for h in "AB"})
    for col in ("A", "B", "A_c", "B_c"):
        w = weekly(p, col)
        x1, x2 = w.gross + w.fund - 0.001 * w.turn, w.gross + w.fund - 0.002 * w.turn
        print(f"\n== {col}: {len(w)} semanas, {w.n.mean():.0f} monedas por pata, rotación {w.turn.mean():.2f}")
        for name, sel in (("total", w.index == w.index), ("mitad 1", w.index < HALF), ("mitad 2", w.index >= HALF),
                          ("últ. 52", w.index >= w.index[-52])):
            a, b = x1[sel], x2[sel]
            print(f"  {name:8s} bruto {w.gross[sel].mean():+.3%} funding {w.fund[sel].mean():+.3%} neto×1 {a.mean():+.3%} (t {tstat(a):+.2f}, "
                  f"mediana {a.median():+.3%}) ×2 {b.mean():+.3%}  n {sel.sum()}  largos {w.rl[sel].mean():+.2%} cortos {w.rs[sel].mean():+.2%}")
        print(f"  sin las 10 mejores {x1.sort_values()[:-10].mean():+.3%} · sin las 10 peores {x1.sort_values()[10:].mean():+.3%}")
        print("  por años", {y: f"{v:+.2%}" for y, v in x1.groupby(x1.index.year).mean().items()})


if __name__ == "__main__":
    download(*sys.argv[2:3]) if sys.argv[1:2] == ["bajar"] else study()
