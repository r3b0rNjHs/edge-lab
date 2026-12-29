"""¿Paga aguantar cuando el miedo está caro? (ideas prima-miedo-btc y prima-miedo-bolsa, RESULTS §166)

Uso (desde research/):  python prima_miedo.py

Reglas en research/ideas.json, fijadas el 29-12-2026 antes de cruzar señal y precios. Señal = volatilidad que cobran las opciones
(DVOL de Deribit o VIX) menos la volatilidad real reciente. Largo la semana siguiente si supera su mediana de las 52 semanas anteriores;
si no, fuera. BTC: lunes 00:00 UTC, perpetuo de Binance, 13 pb por lado y funding real. Bolsa: S&P 500 de cierre a cierre semanal, 3 pb ida y vuelta.
"""
from __future__ import annotations

import time

import httpx
import numpy as np
import pandas as pd
from dinero_nuevo import prefetch, weekly
from externos import CACHE, binance_klines

WARM = 52


def dvol(cur: str) -> pd.Series:
    """Cierre diario del DVOL; índice = apertura del día UTC."""
    rows, end = [], int(time.time() * 1000)
    while end:
        r = httpx.get("https://www.deribit.com/api/v2/public/get_volatility_index_data", timeout=60,
                      params=dict(currency=cur, start_timestamp=1577836800000, end_timestamp=end, resolution="1D"))
        r.raise_for_status()
        q = r.json()["result"]
        rows += q["data"]
        end = q.get("continuation")
    d = pd.DataFrame(rows).drop_duplicates(0).sort_values(0)
    return pd.Series(d[4].to_numpy(float), index=pd.to_datetime(d[0], unit="ms", utc=True))


def yahoo(sym: str) -> pd.Series:
    r = httpx.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}", timeout=60, headers={"User-Agent": "Mozilla/5.0"},
                  params=dict(period1=0, period2=int(time.time()), interval="1d"))
    r.raise_for_status()
    q = r.json()["chart"]["result"][0]
    t = pd.to_datetime(q["timestamp"], unit="s", utc=True).tz_convert("America/New_York").tz_localize(None).normalize()
    s = pd.Series(q["indicators"]["quote"][0]["close"], index=t, dtype=float).dropna()
    return s[~s.index.duplicated(keep="last")]


def study(name: str, sig: pd.Series, r: pd.Series, cost: float, half: pd.Timestamp | None, per_year: float = 52.0) -> None:
    """sig y r indexados por el momento de decidir; r = rendimiento de la semana siguiente (ya con funding)."""
    med = sig.shift(1).rolling(WARM).median()
    d = pd.DataFrame({"s": sig, "m": med, "r": r}).dropna()
    p, x = (d.s > d.m).to_numpy(float), d.r.to_numpy()
    h = d.index < (half if half is not None else d.index[len(d) // 2])

    def pnl(q: np.ndarray, k: float = 1) -> np.ndarray:
        return q * x - cost * k * np.abs(np.diff(q, prepend=0.0))

    def sh(y: np.ndarray) -> float:
        return y.mean() / y.std(ddof=1) * per_year ** 0.5

    def diff(m: np.ndarray) -> tuple[float, float]:
        a, b = x[m & (p > 0)], x[m & (p == 0)]
        return a.mean() - b.mean(), (a.mean() - b.mean()) / (a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b)) ** 0.5
    al = np.ones(len(d), bool)
    n1, one = pnl(p), pnl(np.ones(len(d)))
    print(f"\n== {name}: {len(d)} semanas ({d.index[0]:%F} a {d.index[-1]:%F}), dentro {p.mean():.0%}, cambios {int(np.abs(np.diff(p)).sum())}")
    for lab, m in (("todo", al), ("mitad 1", h), ("mitad 2", ~h)):
        g, t = diff(m)
        print(f"  {lab:8s} alta {x[m & (p > 0)].mean():+.3%} ({int(p[m].sum())}) · baja {x[m & (p == 0)].mean():+.3%} ({int((1 - p[m]).sum())}) · dif {g:+.3%} t {t:+.2f}"
              f" · neta ×1 {n1[m].mean():+.3%} ×2 {pnl(p, 2)[m].mean():+.3%} · Sharpe {sh(n1[m]):.2f} frente a {sh(one[m]):.2f} siempre largo")
    g = diff(al)[0]
    ks = np.arange(4, len(d) - 4)
    base = [x[q > 0].mean() - x[q == 0].mean() for q in (np.roll(p, k) for k in ks)]
    print(f"  mejor que el {np.mean(g > np.array(base)):.1%} de las señales desplazadas · dif sin las 5 mejores semanas dentro: "
          f"{np.sort(x[p > 0])[:-5].mean() - x[p == 0].mean():+.3%}")


def main() -> None:
    end = (pd.Timestamp.now("UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    prefetch(("BTCUSDT", "ETHUSDT"), "2021-01-01", end, CACHE)
    for cur in ("BTC", "ETH"):
        sym = cur + "USDT"
        iv, c = dvol(cur), binance_klines(sym, "1d", "2021-01-01", end).close
        s = (iv - np.log(c).diff().rolling(30).std() * 365 ** 0.5 * 100).dropna()
        s.index = s.index + pd.Timedelta(days=1)  # conocido al cerrar el día
        w = weekly(sym, "2021-01-01", end, CACHE)
        s = s[s.index.day_of_week == 0]
        print(f"DVOL {cur}: {len(iv)} días desde {iv.index[0]:%F}; prima media {s.mean():+.1f} puntos")
        for lag in (0, 1):
            study(f"{cur}, retraso {lag} semanas", s.shift(lag), w.r - w.f, 0.0013, None)
    v, g = yahoo("^VIX"), yahoo("^GSPC")
    g = g[g.index >= "1989-10-01"]
    s = (v - np.log(g).diff().rolling(21).std() * 252 ** 0.5 * 100).dropna()
    last = pd.Series(s.index, index=s.index).groupby(s.index.to_period("W-FRI")).last()  # último día de bolsa de cada semana
    s, px = s[last.to_numpy()], g[last.to_numpy()]
    s, px = s.iloc[:-1], px.iloc[:-1]  # la semana en curso no ha cerrado
    print(f"\nVIX: {len(s)} semanas desde {s.index[0]:%F}; prima media {s.mean():+.1f} puntos")
    for lag in (0, 1):
        study(f"S&P 500, retraso {lag} semanas", s.shift(lag), px.shift(-1) / px - 1, 0.00015, pd.Timestamp("2009-01-01"))


if __name__ == "__main__":
    main()
