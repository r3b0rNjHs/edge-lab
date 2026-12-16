"""Pruebas de robustez (las mismas de research/scanner/robust.py, RESULTS §24) para todo lo que está en papel.

Son una NOTA INFORMATIVA para cada revisión, no un veredicto: no cambian ninguna regla ya fijada ni paran ninguna
estrategia. Para cada estrategia, con su backtest original:

1. ¿Acierta el momento? La rentabilidad media del activo cuando la estrategia está dentro frente a la de cualquier
   periodo (t de Welch > 2). Descuenta la subida general. No aplica a las de rentabilidad directa (deriva
   nocturna: lo que se mide ya es un tramo concreto del día) ni a las que siempre están dentro.
2. ¿Aguanta el triple de costes? Sharpe con costes ×3 > 0 y > el de mantener el activo (si tiene sentido
   compararlo; si no, solo > 0).
3. ¿Funciona en distintas épocas? Sharpe > 0 en cada tercio de su historia.

Uso: python -m research.robust_paper   (necesita research/work/scanner y research/work/data, ver README)
"""

from __future__ import annotations

import glob
import json
import math
import os

import numpy as np
import pandas as pd

from research.scanner import run as R
from research.scanner.strategies import ibs, overnight, reversal, rsi2

SC = "research/work/scanner/"
DATA = "research/work/data/"


def welch_t(inside: pd.Series, allv: pd.Series) -> float:
    inside, allv = inside.dropna(), allv.dropna()
    if len(inside) < 20:
        return float("nan")
    se = math.sqrt(inside.var() / len(inside) + allv.var() / len(allv))
    return (inside.mean() - allv.mean()) / se if se > 0 else float("nan")


def sh(r: pd.Series, ppy: float) -> float:
    r = r.dropna()
    return float(r.mean() / r.std() * math.sqrt(ppy)) if r.std() > 0 else float("nan")


def thirds(r: pd.Series, ppy: float) -> list[float]:
    r = r.dropna()
    c = [0, len(r) // 3, 2 * len(r) // 3, len(r)]
    return [sh(r.iloc[c[i]:c[i + 1]], ppy) for i in range(3)]


def verdict(t_mom: float | None, s3: float, hold: float | None, th: list[float]) -> tuple[bool, list[str]]:
    why = []
    if t_mom is not None and not (t_mom > 2):
        why.append(f"momento débil (t {t_mom:.1f})")
    if not (s3 > max(0.0, hold if hold is not None else 0.0)):
        why.append("no aguanta costes ×3" + (f" (Sharpe {s3:.2f} frente a mantener {hold:.2f})" if hold is not None
                                             else f" (Sharpe {s3:.2f})"))
    neg = [i + 1 for i, x in enumerate(th) if not (x > 0)]
    if neg:
        why.append("pierde en el tercio " + ", ".join(map(str, neg)))
    return not why, why


def row(name, market, sharpe1, t_mom, s3, hold, th, note=""):
    ok, why = verdict(t_mom, s3, hold, th)
    return {"estrategia": name, "mercado": market, "sharpe": round(sharpe1, 2),
            "t_momento": None if t_mom is None else round(t_mom, 2), "sharpe_costes_x3": round(s3, 2),
            "mantener": None if hold is None else round(hold, 2), "tercios": " / ".join(f"{x:.2f}" for x in th),
            "nota": "sólida" if ok else "dudosa: " + "; ".join(why), "comentario": note}


def scanner_df(sym: str) -> pd.DataFrame:
    meta = json.load(open(SC + "meta.json"))
    df = pd.read_csv(SC + meta[sym]["file"], index_col=0, parse_dates=True).sort_index()
    return df[~df.index.duplicated()]


def daily_rule(name, sym, fn, params, kind, cost, note=""):
    """Reglas diarias del escáner (posición decidida al cierre, aplicada al día siguiente)."""
    df = scanner_df(sym)
    ppy = R.periods_per_year(df.index)
    r1 = R.strategy_returns(df, fn, params, kind, cost)
    r3 = R.strategy_returns(df, fn, params, kind, 3 * cost)
    hold = sh(df.close.pct_change(), ppy)
    t_mom = None
    if kind == "pos":
        pos = fn(df, **params).fillna(0).shift(1).fillna(0)
        ret = df.close.pct_change()
        t_mom = welch_t(ret[pos > 0], ret)
    return row(name, sym, sh(r1, ppy), t_mom, sh(r3, ppy), hold, thirds(r1, ppy), note)


def binance_hourly(sym: str) -> pd.DataFrame:
    fs = sorted(glob.glob(DATA + f"h/{sym}-1h-*.csv"))
    df = pd.concat([pd.read_csv(f, header=None) for f in fs])
    t = df[0].astype("int64")
    t = np.where(t > 1e14, t // 1000, t)
    out = pd.DataFrame({"o": df[1].values, "c": df[4].values}, index=pd.to_datetime(t, unit="ms")).sort_index()
    return out[~out.index.duplicated()]


def night_hour(sym: str, cost_side: float = 0.0002):
    """Hora mágica: comprado de 21:00 a 23:00 UTC (RESULTS §4). Comparada con cualquier tramo de 2 horas."""
    h = binance_hourly(sym)
    ret = h.c / h.o - 1  # rentabilidad de cada hora
    two = (1 + ret).rolling(2).apply(np.prod, raw=True) - 1  # tramo de 2 horas que termina en esa hora
    win = two[two.index.hour == 22]  # 21:00-23:00
    days = win.index.normalize()
    r1 = pd.Series(win.values - 2 * cost_side, index=days)
    r3 = pd.Series(win.values - 6 * cost_side, index=days)
    t_mom = welch_t(win, two.iloc[::2])  # frente a tramos de 2 h sin solapar
    return row("🌙 Hora mágica", sym, sh(r1, 365), t_mom, sh(r3, 365), None, thirds(r1, 365),
               "datos horarios 2023-2026 (fuera de la muestra del estudio original); maker 0,02 % por lado")


def breakout(sym: str, k: float = 0.6):
    """Ruptura de volatilidad (RESULTS §5): entra al superar apertura + k·rango de ayer, sale al cierre."""
    df = scanner_df(sym)
    rng = (df.high - df.low).shift(1)
    trend = (df.close > df.close.rolling(20).mean()).shift(1).fillna(False).astype(bool)
    lvl = df.open + k * rng
    hit = (df.high > lvl) & trend
    gross = (df.close / lvl - 1).where(hit)

    def net(mult):
        return pd.Series(np.where(hit, df.close / (lvl * (1 + mult * 0.0003)) - 1 - mult * 0.001, 0.0), index=df.index)

    t_mom = welch_t(gross, df.close / df.open - 1)  # frente a la deriva de apertura a cierre de cualquier día
    hold = sh(df.close.pct_change(), 365)
    return row("⚡ Ruptura", sym, sh(net(1), 365), t_mom, sh(net(3), 365), hold, thirds(net(1), 365),
               "costes de perpetuo taker: 0,05 % + 0,03 % de deslizamiento al entrar, 0,05 % al salir")


def trend():
    """Tendencia multi-activo (RESULTS §3), con el script original."""
    ns: dict = {}
    src = open("research/multi_asset_trend.py").read().split("if __name__")[0]
    exec(compile(src, "multi_asset_trend.py", "exec"), ns)  # noqa: S102 — script propio del repositorio
    r1, _, H = ns["strat"]()
    r1 = r1["2018-07-01":]
    ns["COST"] = 0.009
    r3, _, _ = ns["strat"]()
    r3 = r3["2018-07-01":]
    Rr = ns["R"]["2018-07-01":]
    held = H.shift(1)["2018-07-01":]
    pooled_in = Rr.where(held > 0.01).stack()
    pooled_all = Rr.where(ns["C"]["2018-07-01":].notna()).stack()
    hold = sh(ns["R"]["BTCUSDT"]["2018-07-01":], 365)
    return row("📈 Tendencia", "17 criptomonedas", sh(r1, 365), welch_t(pooled_in, pooled_all), sh(r3, 365), hold,
               thirds(r1, 365), "coste 0,3 % por operación (×3 = 0,9 %); mantener = BTC")


KEYS = {"🌙 Hora mágica": "night_hour", "⚡ Ruptura": "breakout", "📈 Tendencia": "trend",
        "🌃 Deriva nocturna CME": "overnight", "🌏 Deriva nocturna internacional": "world_overnight",
        "🌏 Deriva nocturna Asia": "asia_overnight", "📉 RSI(2) S&P 500": "rsi2", "📊 IBS EE. UU.": "ibs",
        "📊 IBS Nasdaq-100 en Hyperliquid": "ibs_hl", "📊 IBS Corea en Hyperliquid": "ibs_hl_ewy",
        "📊 IBS Intel en Hyperliquid": "ibs_hl_intc", "↩️ Reversión Tesla en Hyperliquid": "rev_hl_tsla"}
NAMES = {"BTCUSDT": "BTC", "ETHUSDT": "ETH", "^GDAXI": "DAX", "^IBEX": "IBEX 35", "^N225": "Nikkei", "^HSI": "Hang Seng",
         "^KS11": "KOSPI", "^NSEI": "Nifty 50"}
EXPERIMENTS = ["market_maker", "market_maker_v2", "market_maker_v3", "market_maker_v4", "market_maker_v5", "market_maker_v6", "market_maker_v7", "market_maker_v8", "market_maker_v9", "market_maker_v10", "market_maker_adapt", "grid", "arbitrage", "lp_wide", "lp_hedged"]


def write_panel_notes(out: pd.DataFrame, path: str = "web/robustez.json") -> None:
    """Nota por estrategia para el panel (indicio con incertidumbre, no veredicto)."""
    notes: dict = {}
    for r in out.itertuples():
        k = KEYS[r.estrategia]
        n = notes.setdefault(k, {"nota": "sólida", "detalle": []})
        market = NAMES.get(r.mercado, r.mercado)
        if r.nota != "sólida":
            n["nota"] = "dudosa" if n["nota"] == "sólida" and len(out[out.estrategia == r.estrategia]) == 1 else "mixta"
        n["detalle"].append(f"{market}: {r.nota}")
    for k, n in notes.items():
        if all(d.split(": ", 1)[1].startswith("dudosa") for d in n["detalle"]):
            n["nota"] = "dudosa"
    for k in EXPERIMENTS:
        notes[k] = {"nota": "no aplica", "detalle": ["experimento o medición: no se aprobó por un backtest con ventaja"]}
    notes["grid"]["detalle"] = ["experimento: su backtest (RESULTS §13) ya indicaba que su resultado es sobre todo "
                                "exposición a la moneda, no una ventaja propia"]
    meta = {"fecha": pd.Timestamp.now().date().isoformat(), "fuente": "research/robust_paper.py · RESULTS §26",
            "aviso": "Indicio con incertidumbre, no un veredicto: se valora en la revisión de cada estrategia."}
    with open(path, "w") as f:
        json.dump({"meta": meta, "estrategias": notes}, f, ensure_ascii=False, indent=1)


def main() -> None:
    rows = [night_hour("BTCUSDT"), night_hour("ETHUSDT"), breakout("BTC"), breakout("ETH"), trend()]
    # deriva nocturna del CME (micro futuros; referencia ETF; GLD no está en el escáner: se usa el oro sin ella)
    for sym in ("QQQ", "IWM"):
        rows.append(daily_rule("🌃 Deriva nocturna CME", sym, overnight, {}, "ret", 0.0000375))
    for sym in ("^GDAXI", "^IBEX", "^N225", "^HSI"):
        rows.append(daily_rule("🌏 Deriva nocturna internacional", sym, overnight, {}, "ret", 0.00003))
    for sym in ("^KS11", "^NSEI"):
        rows.append(daily_rule("🌏 Deriva nocturna Asia", sym, overnight, {}, "ret", 0.00003))
    rows.append(daily_rule("📉 RSI(2) S&P 500", "SPY", rsi2, {"entry": 10, "filtro": True}, "pos", 0.00003))
    for sym in ("QQQ", "SMH"):
        rows.append(daily_rule("📊 IBS EE. UU.", sym, ibs, {"thr": 0.3, "filtro": False}, "pos", 0.0001))
    rows.append(daily_rule("📊 IBS Nasdaq-100 en Hyperliquid", "QQQ", ibs, {"thr": 0.3, "filtro": False}, "pos",
                           0.00029, "coste del perpetuo: comisión 0,009 % + medio diferencial 0,02 %"))
    rows.append(daily_rule("📊 IBS Corea en Hyperliquid", "EWY", ibs, {"thr": 0.3, "filtro": False}, "pos", 0.00029))
    rows.append(daily_rule("📊 IBS Intel en Hyperliquid", "INTC", ibs, {"thr": 0.1, "filtro": False}, "pos", 0.00029))
    rows.append(daily_rule("↩️ Reversión Tesla en Hyperliquid", "TSLA", reversal, {"k": 1.5, "mode": "largo"}, "pos",
                           0.00029))
    out = pd.DataFrame(rows)
    write_panel_notes(out)
    os.makedirs("research/work", exist_ok=True)
    out.to_csv("research/work/robust_paper.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 80, "display.max_rows", 100):
        print(out.drop(columns=["comentario"]).to_string(index=False))


if __name__ == "__main__":
    main()
