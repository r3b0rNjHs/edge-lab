"""Backtest de reglas ICT / Smart Money Concepts escritas de forma objetiva (sin dibujar a ojo).

Datos: velas de 5 min de perpetuos de Binance (data.binance.vision), 2021-01 a 2026-11, y oro (XAUUSDT) desde
2025-12. Uso:  python research/ict.py <carpeta con los CSV de 5m>

Reglas (cada una con variantes, para ver si el resultado depende de un ajuste concreto):

- **FVG**: hueco de 3 velas (mínimo de la vela 3 por encima del máximo de la vela 1, o al revés). Orden límite en el
  borde del hueco (o en su mitad, "CE"), stop al otro lado de la vela 1, objetivo a R veces el riesgo.
- **OTE**: tras una ruptura de estructura (cierre por encima del último máximo de swing), compra límite en el
  retroceso del 70,5 % del impulso, stop bajo el inicio del impulso, objetivo en el máximo del impulso.
- **Barrida + FVG** ("silver bullet"): el precio supera el máximo (mínimo) del día anterior y en las 2 h
  siguientes deja un FVG en contra: se entra en ese FVG, stop en el extremo de la barrida, objetivo a R.
- **SMT BTC/ETH**: uno hace un máximo (mínimo) de 4 h nuevo y el otro no: se opera el giro con stop en el extremo.

Filtros opcionales del método: sesgo de la temporalidad mayor (precio sobre/bajo su media de ~2 días) y
"killzones" (Londres 07-10 UTC, Nueva York 12-15 UTC).

Simulación conservadora: la orden límite solo se ejecuta si el precio la atraviesa; si en la misma vela se toca
el stop, cuenta el stop; si en una vela se tocan stop y objetivo, cuenta el stop. Comisiones de OKX: 0,02 % con
orden límite (entrada y objetivo) y 0,05 % + 0,02 % de deslizamiento en el stop. Una posición a la vez.
"""

from __future__ import annotations

import glob
import os
import sys

import numpy as np
import pandas as pd
from numba import njit

MAKER, TAKER, SLIP = 0.0002, 0.0005, 0.0002
SPLIT = pd.Timestamp("2024-01-01", tz="UTC").value // 10**6  # diseño 2021-2023 / validación 2024-2026


def load(folder: str, sym: str) -> pd.DataFrame:
    parts = []
    for f in sorted(glob.glob(os.path.join(folder, f"{sym}-5m-*.csv"))):
        d = pd.read_csv(f, header=None, usecols=range(6))
        if not str(d.iloc[0, 0]).isdigit():
            d = d.iloc[1:]
        parts.append(d.astype(float))
    d = pd.concat(parts, ignore_index=True)
    d.columns = ["t", "o", "h", "l", "c", "v"]
    return d.drop_duplicates("t").sort_values("t").reset_index(drop=True)


# --- simulador -------------------------------------------------------------------
@njit(cache=True)
def simulate(o, h, l, c, sdir, sent, sstop, stgt, sexp, max_hold):
    n = len(c)
    out = np.zeros((n, 6))  # filas usadas: [i_entrada, dir, ret_neto, R, stop_pct, i_salida]
    k = 0
    pend = 0
    pent = pstop = ptgt = 0.0
    pexp = 0
    pos = 0
    ent = stp = tgt = 0.0
    ient = 0
    for i in range(n):
        if pos != 0:
            hit_stop = (l[i] <= stp) if pos == 1 else (h[i] >= stp)
            hit_tgt = (h[i] > tgt) if pos == 1 else (l[i] < tgt)
            ex = 0.0
            done = False
            if hit_stop:
                px = min(stp, o[i]) if pos == 1 else max(stp, o[i])
                ex = pos * (px / ent - 1) - MAKER - TAKER - SLIP
                done = True
            elif hit_tgt:
                ex = pos * (tgt / ent - 1) - 2 * MAKER
                done = True
            elif i - ient >= max_hold:
                ex = pos * (c[i] / ent - 1) - MAKER - TAKER
                done = True
            if done:
                risk = max(abs(ent - stp) / ent, 1e-6)
                out[k, 0] = ient
                out[k, 1] = pos
                out[k, 2] = ex
                out[k, 3] = ex / risk
                out[k, 4] = risk
                out[k, 5] = i
                k += 1
                pos = 0
            continue
        # sin posición: ¿se ejecuta la orden pendiente?
        if pend != 0:
            if i > pexp:
                pend = 0
            else:
                filled = (l[i] < pent) if pend == 1 else (h[i] > pent)
                if filled:
                    ent = min(pent, o[i]) if pend == 1 else max(pent, o[i])
                    stp = pstop
                    tgt = ptgt
                    pos = pend
                    ient = i
                    pend = 0
                    # misma vela: si también toca el stop, cuenta el stop (conservador)
                    if (pos == 1 and l[i] <= stp) or (pos == -1 and h[i] >= stp):
                        risk = max(abs(pent - stp) / pent, 1e-6)
                        px = min(stp, ent) if pos == 1 else max(stp, ent)
                        ex = pos * (px / ent - 1) - MAKER - TAKER - SLIP
                        out[k, 0] = i
                        out[k, 1] = pos
                        out[k, 2] = ex
                        out[k, 3] = ex / risk
                        out[k, 4] = risk
                        out[k, 5] = i
                        k += 1
                        pos = 0
                    continue
        # nueva señal al cierre de esta vela (se puede ejecutar desde la siguiente)
        if sdir[i] != 0:
            e = sent[i]
            s = sstop[i]
            if (sdir[i] == 1 and s < e < c[i] + 1e9) or (sdir[i] == -1 and s > e):
                pend = sdir[i]
                pent = e
                pstop = s
                ptgt = stgt[i]
                pexp = i + sexp[i]
    return out[:k]


# --- utilidades -----------------------------------------------------------------
def hours(t):
    return ((t // 1000) // 3600 % 24).astype(int)


def killzone(t):
    hr = hours(t)
    return ((hr >= 7) & (hr < 10)) | ((hr >= 12) & (hr < 15))


def ema(x, n):
    return pd.Series(x).ewm(span=n, adjust=False).mean().to_numpy()


def empty(n):
    return np.zeros(n, np.int64), np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n, np.int64)


def apply_filters(sig, d, trend, kz):
    sdir = sig[0].copy()
    if trend:
        bias = np.sign(d["c"].to_numpy() - ema(d["c"].to_numpy(), 576))  # ~2 días de velas de 5 min
        sdir[sdir != bias] = 0
    if kz:
        sdir[~killzone(d["t"].to_numpy())] = 0
    return (sdir,) + sig[1:]


# --- reglas ---------------------------------------------------------------------
def fvg_signals(d, min_gap, ce, R, expiry=36, start=0, end=None):
    h, l, c = d["h"].to_numpy(), d["l"].to_numpy(), d["c"].to_numpy()
    n = len(c)
    sdir, sent, sstop, stgt, sexp = empty(n)
    h2, l2 = np.roll(h, 2), np.roll(l, 2)
    bull = (l > h2) & ((l - h2) / c >= min_gap)
    bear = (h < l2) & ((l2 - h) / c >= min_gap)
    bull[:2] = bear[:2] = False
    idx = np.arange(n)
    if end is not None:
        win = (idx >= start) & (idx < end)
        bull &= win
        bear &= win
    for mask, dr in ((bull, 1), (bear, -1)):
        i = idx[mask]
        if dr == 1:
            top, bot = l[i], h2[i]
            e = (top + bot) / 2 if ce else top
            s = l2[i]
        else:
            bot, top = h[i], l2[i]
            e = (top + bot) / 2 if ce else bot
            s = h2[i]
        sdir[i], sent[i], sstop[i] = dr, e, s
        stgt[i] = e + dr * R * np.abs(e - s)
        sexp[i] = expiry
    return sdir, sent, sstop, stgt, sexp


def swings(h, l, k=3):
    """Máximos/mínimos de swing confirmados k velas después (sin mirar al futuro)."""
    n = len(h)
    hs = pd.Series(h).rolling(2 * k + 1, center=True).max().to_numpy() == h
    ls = pd.Series(l).rolling(2 * k + 1, center=True).min().to_numpy() == l
    last_hi = np.full(n, np.nan)
    last_lo = np.full(n, np.nan)
    cur_h = cur_l = np.nan
    for i in range(n):
        j = i - k  # el swing en j se conoce en i
        if j >= 0 and hs[j]:
            cur_h = h[j]
        if j >= 0 and ls[j]:
            cur_l = l[j]
        last_hi[i], last_lo[i] = cur_h, cur_l
    return last_hi, last_lo


def ote_signals(d, fib=0.705, ext=0.0, expiry=48):
    h, l, c = d["h"].to_numpy(), d["l"].to_numpy(), d["c"].to_numpy()
    n = len(c)
    sdir, sent, sstop, stgt, sexp = empty(n)
    hi, lo = swings(h, l)
    prev_c = np.roll(c, 1)
    prev_hi, prev_lo = np.roll(hi, 1), np.roll(lo, 1)
    up = (c > prev_hi) & (prev_c <= prev_hi)  # ruptura alcista de estructura
    dn = (c < prev_lo) & (prev_c >= prev_lo)
    up[0] = dn[0] = False
    for i in np.nonzero(up)[0]:
        leg_lo, leg_hi = lo[i], max(h[i], prev_hi[i])
        if not np.isfinite(leg_lo) or leg_hi <= leg_lo:
            continue
        rng = leg_hi - leg_lo
        sdir[i], sent[i], sstop[i] = 1, leg_hi - fib * rng, leg_lo
        stgt[i], sexp[i] = leg_hi + ext * rng, expiry
    for i in np.nonzero(dn)[0]:
        leg_hi, leg_lo = hi[i], min(l[i], prev_lo[i])
        if not np.isfinite(leg_hi) or leg_hi <= leg_lo:
            continue
        rng = leg_hi - leg_lo
        sdir[i], sent[i], sstop[i] = -1, leg_lo + fib * rng, leg_hi
        stgt[i], sexp[i] = leg_lo - ext * rng, expiry
    return sdir, sent, sstop, stgt, sexp


def sweep_signals(d, R, window=24, expiry=24):
    """Barrida del máximo/mínimo del día anterior y FVG en contra en las 2 h siguientes."""
    t, h, l, c = d["t"].to_numpy(), d["h"].to_numpy(), d["l"].to_numpy(), d["c"].to_numpy()
    n = len(c)
    sdir, sent, sstop, stgt, sexp = empty(n)
    day = t // 86_400_000
    g = pd.DataFrame({"day": day, "h": h, "l": l}).groupby("day").agg(h=("h", "max"), l=("l", "min"))
    pdh = pd.Series(day).map(g["h"].shift(1)).to_numpy()
    pdl = pd.Series(day).map(g["l"].shift(1)).to_numpy()
    h2, l2 = np.roll(h, 2), np.roll(l, 2)
    last_up = last_dn = -10**9
    ext_up = ext_dn = 0.0
    for i in range(2, n):
        if np.isfinite(pdh[i]) and h[i] > pdh[i] and h[i - 1] <= pdh[i]:
            last_up, ext_up = i, h[i]
        if np.isfinite(pdl[i]) and l[i] < pdl[i] and l[i - 1] >= pdl[i]:
            last_dn, ext_dn = i, l[i]
        if i - last_up <= window:
            ext_up = max(ext_up, h[i])
            if h[i] < l2[i]:  # FVG bajista tras barrer el máximo
                e = h[i]
                sdir[i], sent[i], sstop[i] = -1, e, ext_up
                stgt[i], sexp[i] = e - R * (ext_up - e), expiry
        if i - last_dn <= window:
            ext_dn = min(ext_dn, l[i])
            if l[i] > h2[i]:
                e = l[i]
                sdir[i], sent[i], sstop[i] = 1, e, ext_dn
                stgt[i], sexp[i] = e + R * (e - ext_dn), expiry
    return sdir, sent, sstop, stgt, sexp


def smt_signals(a, b, R, look=48, expiry=6):
    """a hace un máximo (mínimo) de `look` velas nuevo y b no: giro en a, stop en el extremo, objetivo a R."""
    m = a[["t", "o", "h", "l", "c"]].merge(b[["t", "h", "l"]], on="t", suffixes=("", "_b"))
    h, l, c = m["h"].to_numpy(), m["l"].to_numpy(), m["c"].to_numpy()
    hb, lb = m["h_b"].to_numpy(), m["l_b"].to_numpy()
    n = len(c)
    sdir, sent, sstop, stgt, sexp = empty(n)
    ph = pd.Series(h).rolling(look).max().shift(1).to_numpy()
    pl = pd.Series(l).rolling(look).min().shift(1).to_numpy()
    phb = pd.Series(hb).rolling(look).max().shift(1).to_numpy()
    plb = pd.Series(lb).rolling(look).min().shift(1).to_numpy()
    short = (h > ph) & (hb <= phb) & (c < ph)  # barre su máximo, el otro no confirma, y cierra por debajo
    long_ = (l < pl) & (lb >= plb) & (c > pl)
    for mask, dr in ((short, -1), (long_, 1)):
        i = np.nonzero(mask)[0]
        e = c[i]
        s = h[i] if dr == -1 else l[i]
        # entrada límite al precio de cierre (la siguiente vela debe atravesarlo)
        sdir[i], sent[i], sstop[i] = dr, e, s
        stgt[i], sexp[i] = e + dr * R * np.abs(e - s), expiry
    return m, (sdir, sent, sstop, stgt, sexp)


# --- métricas ---------------------------------------------------------------------
def metrics(tr, t, risk=0.01, max_lev=2.0):
    if len(tr) == 0:
        return dict(n=0)
    ret, R, stop = tr[:, 2], tr[:, 3], tr[:, 4]
    years = (t[-1] - t[0]) / 1000 / 86400 / 365.25
    # tamaño: arriesgar `risk` del capital por operación, con apalancamiento máximo `max_lev`
    lev = np.minimum(risk / stop, max_lev)
    eq = np.cumprod(1 + lev * ret)
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    fee_R = np.mean((MAKER * 2) / stop)  # comisiones mínimas medidas en R
    return dict(n=len(tr), por_año=round(len(tr) / years), aciertos=round((ret > 0).mean(), 3),
                R_medio=round(R.mean(), 3), stop_medio=round(stop.mean() * 100, 3),
                coste_R=round(fee_R, 3), anual=round(eq[-1] ** (1 / years) - 1, 3), peor_caida=round(dd, 3))


def run(d, sig, max_hold=288):
    o, h, l, c = (d[k].to_numpy() for k in "ohlc")
    return simulate(o, h, l, c, *sig, max_hold)


def split(d, tr):
    t = d["t"].to_numpy()
    if len(tr) == 0:
        return {}, {}
    ti = t[tr[:, 0].astype(int)]
    a, b = tr[ti < SPLIT], tr[ti >= SPLIT]
    ta, tb = t[t < SPLIT], t[t >= SPLIT]
    return (metrics(a, ta) if len(ta) else {}), (metrics(b, tb) if len(tb) else {})


def main(folder):
    pd.set_option("display.width", 220)
    pd.set_option("display.max_rows", 400)
    data = {s: load(folder, s) for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XAUUSDT")}
    rows = []

    def add(rule, var, sym, d, sig, max_hold=288):
        a, b = split(d, run(d, sig, max_hold))
        rows.append(dict(regla=rule, variante=var, par=sym.replace("USDT", ""),
                         **{f"d_{k}": v for k, v in a.items() if k in ("n", "R_medio", "anual")},
                         **{f"v_{k}": v for k, v in b.items()}))

    for sym, d in data.items():
        for gap in (0.0005, 0.001, 0.002):
            for ce in (False, True):
                for R in (1.5, 2.0, 3.0):
                    base = fvg_signals(d, gap, ce, R)
                    for trend in (False, True):
                        for kz in (False, True):
                            var = f"hueco≥{gap:.2%} {'mitad' if ce else 'borde'} R={R}" + \
                                  (" +sesgo" if trend else "") + (" +killzone" if kz else "")
                            add("FVG", var, sym, d, apply_filters(base, d, trend, kz))
        for fib in (0.618, 0.705, 0.786):
            for ext in (0.0, 0.27):
                base = ote_signals(d, fib, ext)
                for trend in (False, True):
                    for kz in (False, True):
                        var = f"fib={fib} obj={'máximo' if ext == 0 else '-0.27'}" + \
                              (" +sesgo" if trend else "") + (" +killzone" if kz else "")
                        add("OTE", var, sym, d, apply_filters(base, d, trend, kz))
        for R in (1.5, 2.0, 3.0):
            base = sweep_signals(d, R)
            for kz in (False, True):
                add("Barrida+FVG", f"R={R}" + (" +killzone" if kz else ""), sym, d, apply_filters(base, d, False, kz))
    for a, b in (("BTCUSDT", "ETHUSDT"), ("ETHUSDT", "BTCUSDT"), ("SOLUSDT", "ETHUSDT")):
        for R in (1.5, 2.0, 3.0):
            for look in (48, 288):
                m, sig = smt_signals(data[a], data[b], R, look)
                for kz in (False, True):
                    add("SMT", f"vs {b[:3]} R={R} ventana={look // 12}h" + (" +killzone" if kz else ""), a, m,
                        apply_filters(sig, m, False, kz))
    res = pd.DataFrame(rows)
    os.makedirs(os.path.join(os.path.dirname(__file__), "work"), exist_ok=True)
    res.to_csv(os.path.join(os.path.dirname(__file__), "work", "ict_results.csv"), index=False)

    print("Columnas: d_ = diseño 2021-2023 · v_ = validación 2024-2026 (oro: solo 2025-12 a 2026-11)")
    print("R_medio = resultado medio por operación en unidades de riesgo, ya con comisiones; anual = arriesgando 1 %"
          " por operación con apalancamiento máximo 2x\n")
    for rule, g in res.groupby("regla", sort=False):
        crypto = g[g["par"] != "XAU"]
        both = crypto[(crypto["d_R_medio"] > 0) & (crypto["v_R_medio"] > 0)]
        print(f"== {rule}: {len(g)} variantes · cripto: {(crypto['d_R_medio'] > 0).mean():.0%} ganan en diseño, "
              f"{(crypto['v_R_medio'] > 0).mean():.0%} en validación, {len(both)} en ambos periodos")
        print("   R medio en validación (cripto): mediana %.3f · mejor %.3f · peor %.3f" % (
            crypto["v_R_medio"].median(), crypto["v_R_medio"].max(), crypto["v_R_medio"].min()))
        xau = g[g["par"] == "XAU"]
        if len(xau):
            print("   oro: %d de %d variantes ganan · R medio mediana %.3f" % (
                (xau["v_R_medio"] > 0).sum(), len(xau), xau["v_R_medio"].median()))
        top = g.sort_values("d_R_medio", ascending=False).head(6)
        print(top[["par", "variante", "d_n", "d_R_medio", "d_anual", "v_n", "v_por_año", "v_aciertos", "v_R_medio",
                   "v_stop_medio", "v_coste_R", "v_anual", "v_peor_caida"]].to_string(index=False))
        print()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/f5")
