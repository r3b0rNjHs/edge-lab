"""¿Se desangran frente a BTC las monedas que acaban de estrenar perpetuo? (idea `monedas-nuevas-desangre`; la regla está
en research/ideas.json, fijada antes de bajar ningún precio).

Corto en la moneda y largo en BTC por el mismo importe, desde la apertura del día 8 tras el estreno del perpetuo en
Binance, 30 días (A) o 90 (B), con funding real y costes, sin stop. Control: lo mismo, el mismo día, en las monedas con
un año o más de perpetuo.

Uso: python research/monedas_nuevas.py bajar   (unos minutos, con caché)
     python research/monedas_nuevas.py         (el estudio)
"""
from __future__ import annotations

import re
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, BV_LIST, KCOLS, _csv_from_zip, binance_symbols  # noqa: E402

C = Path("/tmp/externos/nuevas")
M_FIRST, M_LAST, M_END = "2020-02", "2026-04", "2026-11"
OUT = set("""USDC PAXG XAUT XAU XAG XPD XPT COPPER NATGAS BZ CL USDEX USDBRL BTCDOM DEFI FOOTBALL BLUEBIRD FRAX TUSD BUSD
TSLA AMZN COIN CRCL HOOD INTC MSTR PLTR EWJ EWY GOOGL META NVDA PAYP AAPL AVGO BABA MSFT MU QQQ SNDK SPY TSM
LUNA2 POL S RENDER A SKY""".split())
HALF, LAST12 = pd.Timestamp("2024-01-01", tz="UTC"), pd.Timestamp("2025-05-01", tz="UTC")
WAIT, HOLDS = 7, {"A": 30, "B": 90}
D = pd.Timedelta(days=1)


def get(http: httpx.Client, url: str) -> bytes | None:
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


def fetch(http: httpx.Client, sym: str) -> tuple[pd.DataFrame | None, pd.DataFrame | None]:
    """Velas diarias de toda la vida del perpetuo y funding de sus primeros meses (BTC: todo)."""
    r = get(http, f"{BV_LIST}?prefix=data/futures/um/monthly/klines/{sym}/1d/&max-keys=1000").decode()
    ms = [m for m in sorted(set(re.findall(r"-(\d{4}-\d{2})\.zip</Key>", r))) if m <= M_END]
    if not ms or ms[0] > M_LAST:
        return None, None
    parts = [_csv_from_zip(b).set_axis(KCOLS, axis=1) for m in ms
             if (b := get(http, f"{BV}/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip"))]
    k = pd.concat(parts)
    t = pd.to_numeric(k.open_time)
    k.index = pd.to_datetime(t.where(t < 1e14, t // 1000), unit="ms", utc=True)
    k = k[["open", "high", "close", "quote_volume"]].astype(float)
    k = k[~k.index.duplicated()].sort_index().assign(sym=sym)
    fs = []
    for m in ms if sym == "BTCUSDT" else ms[:5]:
        if b := get(http, f"{BV}/monthly/fundingRate/{sym}/{sym}-fundingRate-{m}.zip"):
            d = _csv_from_zip(b)
            ts = pd.to_datetime(pd.to_numeric(d.calc_time), unit="ms", utc=True).dt.round("min")
            fs.append(pd.DataFrame({"sym": sym, "t": ts, "rate": pd.to_numeric(d.last_funding_rate)}))
    return k, pd.concat(fs) if fs else None


def fetch_many(syms: list[str]) -> list:
    # sin límites explícitos por el proxy, cada petición abriría una conexión nueva
    with httpx.Client(timeout=60, limits=httpx.Limits(max_connections=16, max_keepalive_connections=16)) as http, \
            ThreadPoolExecutor(16) as ex:
        return list(ex.map(lambda s: fetch(http, s), syms))


def download() -> None:
    C.mkdir(parents=True, exist_ok=True)
    syms = [s for s in binance_symbols() if s.endswith("USDT") and s.isascii() and s[:-4] not in OUT]
    with ProcessPoolExecutor(4) as ex:  # leer los zip gasta CPU
        got = [x for p in ex.map(fetch_many, [syms[i::4] for i in range(4)]) for x in p]
    k = pd.concat([a for a, _ in got if a is not None])
    k.to_pickle(C / "k.pkl")
    pd.concat([b for _, b in got if b is not None]).to_pickle(C / "f.pkl")
    print("velas:", k.sym.nunique(), "monedas,", len(k), "días")


def nw_t(x: pd.Series, lags: int) -> float:
    """t de la media con error de Newey-West."""
    e, n = (x - x.mean()).to_numpy(), len(x)
    if n < 6:
        return np.nan
    v = e @ e / n + 2 * sum((1 - j / (lags + 1)) * (e[j:] @ e[:-j]) / n for j in range(1, lags + 1))
    return x.mean() / np.sqrt(v / n)


def events() -> pd.DataFrame:
    k = pd.read_pickle(C / "k.pkl")
    k = k[k.quote_volume > 0]  # retirada: Binance puede seguir publicando velas congeladas
    f = pd.read_pickle(C / "f.pkl")
    f = {s: g.drop_duplicates("t").set_index("t").rate.sort_index() for s, g in f.groupby("sym")}
    empty = pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))
    by = {}
    for s, g in k.groupby("sym"):  # un hueco largo es otra moneda con el mismo nombre (o un cambio de contrato)
        gap = g.index.to_series().diff() > 5 * D
        by[s] = g[~gap.cummax()]
    op, hi = (pd.DataFrame({s: g[c] for s, g in by.items()}) for c in ("open", "high"))
    last = pd.DataFrame({s: g.close for s, g in by.items()}).ffill()
    first = pd.Series({s: g.index[0] for s, g in by.items()})
    rows = []
    for s, t0 in first.items():
        if s == "BTCUSDT" or not M_FIRST <= f"{t0:%Y-%m}" <= M_LAST:
            continue
        d = t0 + WAIT * D
        if d not in op.index or pd.isna(op.at[d, s]):
            continue
        for h, n in HOLDS.items():
            x = min(d + n * D, op.index[-1])
            if x < d + n * D:
                continue

            def out(c):  # apertura del día de salida o, si ya no cotiza, su último cierre
                return op.loc[x, c].fillna(last.loc[x - D, c])
            old = first.index[(first <= d - 365 * D) & op.loc[d].notna()].drop("BTCUSDT", errors="ignore")
            btc = op.at[x, "BTCUSDT"] / op.at[d, "BTCUSDT"] - 1
            r = out([s]).iloc[0] / op.at[d, s] - 1
            fund = lambda c: f[c][(f[c].index > d) & (f[c].index <= x)] if c in f else empty  # noqa: E731
            # el importe del funding sigue al precio: se escala con el último cierre conocido
            fs = fund(s)
            px = last[s].reindex(fs.index.normalize() - D).to_numpy() / op.at[d, s]
            fb = fund("BTCUSDT")
            pb = last["BTCUSDT"].reindex(fb.index.normalize() - D).to_numpy() / op.at[d, "BTCUSDT"]
            ctrl = (btc - (out(old) / op.loc[d, old] - 1)).mean() if len(old) >= 5 else np.nan
            # diagnóstico con margen aislado 1×: si la subida más el funding pagado se comen el 95 %, se pierde el 100 %
            days = pd.date_range(d, x - D)
            paid = pd.Series(fs * px, index=fs.index).groupby(fs.index.normalize()).sum().reindex(days, fill_value=0).cumsum()
            hit = days[(hi.loc[days, s] / op.at[d, s] - 1 - paid >= 0.95).to_numpy()]
            liq = np.nan
            if len(hit):
                liq = -1 + last.at[hit[0], "BTCUSDT"] / op.at[d, "BTCUSDT"] - 1 - 0.0030
            rows.append((h, s, d, liq, r, btc, np.nansum(fs * px), np.nansum(fb * pb), len(fs), ctrl, by[s].index[-1] < x,
                         last.loc[d:x - D, s].max() / op.at[d, s] - 1))
    e = pd.DataFrame(rows, columns=["h", "sym", "d", "liq", "ret", "btc", "fs", "fb", "nf", "ctrl", "retirada", "peor"])
    e["bruto"] = e.btc - e.ret
    e["x1"] = e.bruto + e.fs - e.fb - 0.0030
    e["x2"] = e.x1 - 0.0030
    e["dif"] = e.bruto - e.ctrl
    e["aislado"] = e.liq.fillna(e.x1)
    return e


def study() -> None:
    e = events()
    for h, g in e.groupby("h"):
        lags = {"A": 1, "B": 3}[h]
        mt = lambda q, c: nw_t(q.dropna(subset=[c]).groupby(q.d.dt.strftime("%Y-%m"))[c].mean(), lags)  # noqa: E731
        print(f"\n=== {h}: {HOLDS[h]} días · {len(g)} sucesos · retiradas {g.retirada.sum()} · sin funding {(g.nf == 0).sum()}")
        cuts = {"total": g, "mitad 1": g[g.d < HALF], "mitad 2": g[g.d >= HALF], "últ. 12 m": g[g.d >= LAST12]}
        for name, q in {**cuts, **{str(y): v for y, v in g.groupby(g.d.dt.year)}}.items():
            c = q.dropna(subset=["dif"])
            print(f"{name:>9} n {len(q):3d} · ×1 {q.x1.mean():+.2%} (t {mt(q, 'x1'):+.2f}) ×2 {q.x2.mean():+.2%} · mediana "
                  f"{q.x1.median():+.2%} · gana {(q.x1 > 0).mean():.0%} · moneda {q.ret.mean():+.1%} BTC {q.btc.mean():+.1%} "
                  f"funding {(q.fs - q.fb).mean():+.2%} · control {c.ctrl.mean():+.2%} dif {c.dif.mean():+.2%} (t {mt(c, 'dif'):+.2f}, n {len(c)})")
        s = g.x1.sort_values()
        print(f"sin los 10 mejores {s[:-10].mean():+.2%} · sin los 10 peores {s[10:].mean():+.2%} · peor {s.iloc[0]:+.0%} · "
              f"p5 {s.quantile(.05):+.0%} · subió ≥ 100 % en algún cierre: {(g.peor >= 1).mean():.0%}")
        for name, q in cuts.items():
            print(f"  [diagnóstico posterior, no es la regla] margen aislado 1×, {name}: {q.aislado.mean():+.2%} "
                  f"(t {mt(q, 'aislado'):+.2f}) · liquidadas {q.liq.notna().mean():.0%}")
        print("peores:", ", ".join(f"{r.sym[:-4]} {r.d:%Y-%m} {r.x1:+.0%}" for r in g.sort_values("x1").head(8).itertuples()))


if __name__ == "__main__":
    download() if sys.argv[1:] == ["bajar"] else study()
