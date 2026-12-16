"""¿Algún tipo de noticia anticipa el precio? Estudio de eventos con lo que graba el laboratorio desde el 14-12-2026.

Uso (en el VPS, desde ~/edge-lab, a partir del 15-01-2027):
    .venv/bin/python research/news_study.py [--datos data]

Fijado el 16-12-2026, ANTES de mirar los datos:

Precios: velas de 1 minuto de los perpetuos de OKX (descarga con caché en data/news_cache). Cada evento se opera
al abrir el minuto siguiente a la hora en que lo VIMOS (seen_ts; el sondeo es cada 2 min), nunca antes, y se cierra
15 min, 1 h o 4 h después. Coste: 0,05 % de taker por lado (0,10 % ida y vuelta). Los eventos se parten por fecha
en dos mitades; nada cuenta si no aparece en las dos.

Hipótesis con regla de decisión (solo estas cuatro deciden algo):
  H1 Datos macro de impacto alto de EE. UU. (calendario): en los 15 min tras el dato BTC y ETH se mueven (en valor
     absoluto) al menos 1,5 veces lo normal a esa misma hora en los 5 días anteriores sin dato. Sin dirección.
     Si se cumple en las dos mitades con ≥ 10 datos → proponer que las microtransacciones no abran posiciones de
     5 min antes a 15 min después de esos datos (nueva versión en papel, no se cambian las que están en marcha).
  H2 Titulares de hackeo que nombran una moneda: la moneda cae en la hora siguiente (venta, neta de costes).
  H3 Anuncios de nuevos listados en Binance de una moneda que ya tiene perpetuo en OKX: sube en la hora siguiente.
  H4 Anuncios de retirada (OKX o Binance): la moneda cae en la hora siguiente.
  H2-H4 → estrategia en papel solo con ≥ 20 casos en la segunda mitad, media neta a 1 h > 0 y t ≥ 2, y del mismo
  signo en la primera mitad.

Todo lo demás (cada etiqueta × moneda × plazo) es exploratorio: con decenas de combinaciones, alguna saldrá
«buena» por azar. Solo sirve para formular hipótesis nuevas que se prueben con datos posteriores.

Solo cuentan las noticias frescas: vistas como mucho 60 min después de publicarse; las que no traen hora (Binance)
si no llegaron en la primera lectura de la fuente (que trae titulares atrasados).

También se mide cuánto tarda en llegarnos cada fuente (seen_ts − pub_ts) y si el precio ya se había movido en la
hora ANTERIOR a verla: si el movimiento de antes es mayor que el de después, la noticia llega tarde para operarla.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sqlite3
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

COST = 0.001
HORIZONS = {"15 min": 15, "1 h": 60, "4 h": 240}
DECISION = "1 h"
MIN_CASES, MIN_T = 20, 2.0
MACRO_RATIO, MACRO_MIN, MACRO_WINDOW = 1.5, 10, 15
MAJORS = ("BTC", "ETH")
TICKER = re.compile(r"\(([A-Z0-9]{2,12})\)")


# --- datos ---------------------------------------------------------------------------------------------------------
def load_news(db: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    with sqlite3.connect(db) as c:
        news = pd.read_sql_query("SELECT seen_ts, pub_ts, source, kind, title, assets, tags FROM news", c)
        cal = pd.read_sql_query("SELECT event_ts, country, title, impact FROM calendar", c)
    return news, cal


def _okx(inst: str, after_ms: int) -> list:
    q = urllib.parse.urlencode({"instId": inst, "bar": "1m", "limit": "100", "after": str(after_ms)})
    for attempt in range(5):
        try:
            req = urllib.request.Request(f"https://www.okx.com/api/v5/market/history-candles?{q}",
                                         headers={"User-Agent": "Mozilla/5.0 (edge-lab)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r).get("data", [])
        except Exception:  # noqa: BLE001 — límites de OKX o cortes: reintento con espera
            time.sleep(1 + attempt * 2)
    return []


def candles(inst: str, t0: float, t1: float, cache: Path) -> pd.Series:
    """Cierres de 1 min de `inst` entre t0 y t1 (índice: inicio del minuto en segundos), con caché."""
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / f"{inst}.csv"
    old = pd.read_csv(f, index_col=0)["c"] if f.exists() else pd.Series(dtype=float)
    have = old[(old.index >= t0) & (old.index <= t1)]
    if len(have) >= (t1 - t0) / 60 * 0.9:
        return have
    rows: dict[int, float] = {}
    after = int(t1 * 1000) + 60_000
    while True:
        data = _okx(inst, after)
        if not data:
            break
        for k in data:
            if k[8] == "1":
                rows[int(k[0]) // 1000] = float(k[4])
        after = int(data[-1][0])
        if after / 1000 < t0:
            break
        time.sleep(0.12)
    new = pd.Series(rows, dtype=float)
    s = pd.concat([old, new])
    s = s[~s.index.duplicated(keep="last")].sort_index()
    if len(s):
        s.rename("c").to_frame().to_csv(f)
    return s[(s.index >= t0) & (s.index <= t1)]


def reaction(c: pd.Series, t: float) -> dict | None:
    """Movimiento desde el minuto siguiente a t (entrada) hasta cada plazo, y la hora anterior a t."""
    start = (math.floor(t / 60) + 1) * 60
    if start not in c.index:
        return None
    p0 = c[start]
    out = {}
    for lab, m in HORIZONS.items():
        k = start + m * 60
        out[lab] = c[k] / p0 - 1 if k in c.index else None
    k = start - 3600
    out["antes 1 h"] = p0 / c[k] - 1 if k in c.index else None
    return out


FRESH_MIN = 60


def fresh(news: pd.DataFrame) -> pd.DataFrame:
    """Quita lo atrasado: lo publicado > 60 min antes de verlo y lo de la primera lectura de cada fuente."""
    first = news.groupby("source")["seen_ts"].transform("min")
    late = (news["seen_ts"] - news["pub_ts"]) > FRESH_MIN * 60
    backlog = news["pub_ts"].isna() & (news["seen_ts"] <= first + 600)
    return news[~late & ~backlog]


# --- estadística ---------------------------------------------------------------------------------------------------
def tstat(x: np.ndarray) -> float:
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")


def halves(df: pd.DataFrame, col: str = "t") -> tuple[pd.DataFrame, pd.DataFrame]:
    m = df[col].median()
    return df[df[col] <= m], df[df[col] > m]


def directional(df: pd.DataFrame, sign: int) -> dict:
    """Resultado de operar en la dirección `sign` (+1 compra, −1 venta) neto de costes, por mitades."""
    res = {}
    for name, part in (("todo", df), *zip(("mitad 1", "mitad 2"), halves(df))):
        x = (sign * part[DECISION].dropna().to_numpy()) - COST
        res[name] = {"n": len(x), "mean": float(x.mean()) if len(x) else float("nan"), "t": tstat(x)}
    m1, m2 = res["mitad 1"], res["mitad 2"]
    res["ok"] = bool(m2["n"] >= MIN_CASES and m2["mean"] > 0 and m2["t"] >= MIN_T and m1["mean"] > 0)
    return res


def fmt_dir(lab: str, r: dict) -> str:
    cells = " · ".join(f"{k}: n={v['n']} media {v['mean']:+.3%} t={v['t']:.1f}" for k, v in r.items() if k != "ok")
    return f"  {lab}: {cells}\n    → {'✅ pasa: probar en papel' if r['ok'] else '❌ no pasa la regla fijada'}"


# --- hipótesis -----------------------------------------------------------------------------------------------------
def macro(cal: pd.DataFrame, now: float, cache: Path) -> list[str]:
    ev = cal[(cal["impact"] == "High") & (cal["country"] == "USD") & (cal["event_ts"] < now - 4 * 3600)]
    ev = ev.drop_duplicates("event_ts").sort_values("event_ts")
    out = [f"== H1. Datos macro de impacto alto de EE. UU.: {len(ev)} momentos con dato"]
    if ev.empty:
        return out + ["  sin datos todavía"]
    ev_days = {int(t // 86400) for t in ev["event_ts"]}
    rows = []
    for coin in MAJORS:
        inst = f"{coin}-USDT-SWAP"
        c = candles(inst, ev["event_ts"].min() - 6 * 86400 - 3600, ev["event_ts"].max() + 3600, cache)
        for _, e in ev.iterrows():
            t = float(e["event_ts"])
            a, b = int(t // 60 * 60) - 60, int(t // 60 * 60) + MACRO_WINDOW * 60  # del minuto anterior a +15
            if a not in c.index or b not in c.index:
                continue
            move = abs(c[b] / c[a] - 1)
            base = []
            for d in range(1, 15):
                aa, bb = a - d * 86400, b - d * 86400
                if int(aa // 86400) in ev_days or aa not in c.index or bb not in c.index:
                    continue
                base.append(abs(c[bb] / c[aa] - 1))
                if len(base) == 5:
                    break
            if base:
                rows.append({"t": t, "coin": coin, "title": e["title"], "move": move, "base": float(np.mean(base))})
    d = pd.DataFrame(rows)
    if d.empty:
        return out + ["  sin velas para esas horas"]
    oks = []
    for name, part in (("todo", d), *zip(("mitad 1", "mitad 2"), halves(d))):
        r = part["move"].mean() / part["base"].mean() if part["base"].mean() > 0 else float("nan")
        n = part["t"].nunique()
        out.append(f"  {name}: {n} datos · movimiento medio en 15 min {part['move'].mean():.3%} frente a "
                   f"{part['base'].mean():.3%} normal a esa hora → ×{r:.2f}")
        if name != "todo":
            oks.append(r >= MACRO_RATIO and n >= MACRO_MIN / 2)
    total_n = d["t"].nunique()
    ok = all(oks) and total_n >= MACRO_MIN
    out.append(f"  → {'✅ se cumple: proponer versión de microtransacciones que no abra de −5 a +15 min' if ok else '❌ no se cumple la regla fijada (×1,5 en las dos mitades y ≥ 10 datos)'}")
    top = d.groupby("title")["move"].agg(["count", "mean"]).sort_values("mean", ascending=False).head(8)
    out.append("  por tipo de dato (movimiento medio en 15 min, BTC y ETH juntos):")
    out += [f"    {k[:45]:45} {int(v['count']):>3} · {v['mean']:.3%}" for k, v in top.iterrows()]
    return out


def coin_events(news: pd.DataFrame) -> pd.DataFrame:
    """Un evento por (moneda, tipo, hora vista). Moneda: la del título entre paréntesis (anuncios) o las etiquetadas."""
    rows = []
    for _, n in news.iterrows():
        kind, tags = n["kind"], (n["tags"] or "").split(",")
        if kind in ("listing", "delisting") and n["source"] in ("okx", "binance"):
            for tk in set(TICKER.findall(n["title"] or "")):
                rows.append({"t": n["seen_ts"], "coin": tk, "family": f"{n['source']}-{kind}"})
        else:
            for a in filter(None, (n["assets"] or "").split(",")):
                if a in ("USDT", "USDC", "GOLD", "OIL", "SPX", "NDX"):
                    continue
                for tg in filter(None, tags):
                    rows.append({"t": n["seen_ts"], "coin": a, "family": tg})
    d = pd.DataFrame(rows, columns=["t", "coin", "family"])
    # el mismo hecho repetido por varias fuentes en 30 min cuenta una vez
    d = d.sort_values("t")
    d["slot"] = (d["t"] // 1800).astype(int)
    return d.drop_duplicates(["coin", "family", "slot"]).drop(columns="slot")


def with_prices(ev: pd.DataFrame, now: float, cache: Path) -> pd.DataFrame:
    ev = ev[ev["t"] < now - 4.5 * 3600]
    rows = []
    for coin, g in ev.groupby("coin"):
        inst = f"{coin}-USDT-SWAP"
        for _, e in g.iterrows():
            c = candles(inst, e["t"] - 3700, e["t"] + 4 * 3600 + 180, cache)
            r = reaction(c, e["t"]) if len(c) else None
            if r:
                rows.append({**e.to_dict(), **r})
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default="data")
    a = ap.parse_args()
    datos = Path(a.datos)
    cache = datos / "news_cache"
    news, cal = load_news(datos / "news.sqlite")
    now = time.time()
    print(f"Noticias grabadas: {len(news)} · datos del calendario: {len(cal)} · "
          f"desde {pd.to_datetime(news['seen_ts'].min(), unit='s'):%d-%m-%Y}" if len(news) else "Sin noticias grabadas")

    print("\n== Retraso: cuánto tardamos en ver cada fuente (minutos desde su hora de publicación)")
    first = news.groupby("source")["seen_ts"].transform("min")
    lag = news[news["seen_ts"] > first + 600].dropna(subset=["pub_ts"])  # sin la primera lectura (atrasada)
    lag = lag.assign(m=lambda x: (x["seen_ts"] - x["pub_ts"]) / 60)
    lag = lag[lag["m"].between(-5, 24 * 60)]
    if len(lag):
        print(lag.groupby("source")["m"].describe(percentiles=[0.5, 0.9])[["count", "50%", "90%"]].round(1).to_string())
    print("  (Binance no da hora de publicación: se usa la hora en que lo vimos)")

    print()
    print("\n".join(macro(cal, now, cache)))

    fr = fresh(news)
    print(f"\nNoticias frescas (≤ {FRESH_MIN} min de retraso): {len(fr)} de {len(news)}")
    ev = with_prices(coin_events(fr), now, cache)
    print(f"\nEventos de moneda con precio en OKX: {len(ev)}")
    if ev.empty:
        return
    print("\n== H2-H4 (reglas fijadas: ≥ 20 casos en la mitad 2, media neta a 1 h > 0, t ≥ 2, y > 0 en la mitad 1)")
    for lab, fam, sign in (("H2 hackeo → venta", ["hack"], -1),
                           ("H3 listado en Binance → compra", ["binance-listing"], +1),
                           ("H4 retirada → venta", ["okx-delisting", "binance-delisting"], -1)):
        part = ev[ev["family"].isin(fam)]
        if part.empty:
            print(f"  {lab}: sin casos")
            continue
        print(fmt_dir(lab, directional(part, sign)))

    print("\n== Exploratorio (NO decide nada: con tantas combinaciones alguna sale buena por azar)")
    print("   media sin costes del movimiento tras verla, y en la hora anterior; |antes| > |después| = llega tarde")
    g = ev.groupby("family")
    tab = pd.DataFrame({
        "n": g.size(),
        **{lab: g[lab].mean() for lab in HORIZONS},
        "antes 1 h": g["antes 1 h"].mean(),
        "|después 1 h|": g["1 h"].apply(lambda s: s.abs().mean()),
        "|antes 1 h|": g["antes 1 h"].apply(lambda s: s.abs().mean()),
    }).sort_values("n", ascending=False)
    with pd.option_context("display.float_format", lambda v: f"{v:+.3%}"):
        print(tab.to_string())


if __name__ == "__main__":
    main()
