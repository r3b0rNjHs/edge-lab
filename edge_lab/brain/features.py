"""Variables del cerebro: UN solo código para vivo, grabadora e historial (docs/cerebro.md §6).

Todo se calcula con datos ANTERIORES al segundo t1 (ts < t1). Las funciones son puras: reciben arrays y devuelven un
diccionario, así el motor en vivo (`engine.py`) y los constructores de investigación (`research/brain_build.py`)
llaman exactamente a lo mismo y no puede haber diferencias entre lo que aprende y lo que ve al decidir.

Tres familias:
- **Barras** (velas de 1 min): disponibles en el historial de OKX, en la grabadora y en vivo. Las velas del
  historial son de precio de operación; las que se construyen desde la grabadora usan el precio medio y los máximos y
  mínimos de las operaciones. Diferencia pequeña, anotada en el campo `src` de cada fila.
- **Micro** (libro y operaciones de cada segundo): grabadora y vivo.
- **Contexto** (calendario macro, noticias, anuncios, nuestras pérdidas recientes, hora): todas las fuentes, si hay
  datos de esa época.

Las variables se calculan sin lado; `signed()` les pone el signo de la posición (+ = a favor) donde tiene sentido.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

MICRO_LOOKBACK = 900   # segundos de libro y operaciones que se miran
BAR_LOOKBACK = 60      # velas de 1 min que se miran
VERSION = 2            # subir al cambiar cualquier fórmula (se guarda con cada fila). 2 (26-12-2026): vol_300, imb_l5,
                       # imb_l5_60, bday_month y bday_left; las de la versión 1 no cambian

BAR_FEATURES = ["b_ret_1", "b_ret_5", "b_ret_15", "b_ret_60", "b_range_5", "b_range_15", "b_range_60",
                "b_maxbar_15", "b_vsurge_5", "b_pos_60", "btc_ret_5", "btc_ret_60"]
MICRO_FEATURES = ["spread_bp", "imb_l1", "ofi_10", "ofi_60", "flow_10", "flow_60", "ret_60", "ret_300", "vol_60",
                  "jump_300", "rush_10", "vsurge_60", "liq_long_300", "liq_short_300",
                  # versión 2 (26-12-2026): σ de 300 s (§110, §111: la que más pesa en el detector de golpes) y el
                  # desequilibrio de los 5 primeros niveles del libro (§104: la única variable con efecto en los golpes)
                  "vol_300", "imb_l5", "imb_l5_60"]
CONTEXT_FEATURES = ["hour", "dow", "side", "macro_to", "macro_since", "news_coin_30m", "ann_coin_24h",
                    "loss_coin_24h", "bday_month", "bday_left"]  # versión 2: día hábil de la bolsa de EE. UU. (§79)
DERIVED = ["range_5_sp", "maxbar_15_sp", "vol_60_sp"]
# nombres finales (tras poner el lado): las liquidaciones pasan a «en contra» y «a favor» de la posición
ALL = (BAR_FEATURES + [k for k in MICRO_FEATURES if not k.startswith("liq_")] + ["liq_against_300", "liq_with_300"]
       + CONTEXT_FEATURES + DERIVED)

# Las de la versión 2: las pruebas fijadas antes del 26-12 (cerebro 06-01 y sombra 14-01) se hacen SIN ellas, para no
# cambiar una prueba ya fijada; research/brain_train.py solo las usa con --v2.
V2_FEATURES = ["vol_300", "imb_l5", "imb_l5_60", "bday_month", "bday_left"]

# con lado: positivo = a favor de la posición
SIGNED = {"b_ret_1", "b_ret_5", "b_ret_15", "b_ret_60", "b_pos_60", "btc_ret_5", "btc_ret_60", "imb_l1", "ofi_10",
          "ofi_60", "flow_10", "flow_60", "ret_60", "ret_300", "imb_l5", "imb_l5_60"}
MACRO_CAP = 240.0  # minutos


@dataclass
class Bars:
    """Velas de 1 min CERRADAS: ts = inicio del minuto (s)."""
    ts: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray


@dataclass
class Micro:
    """Filas de la grabadora de una moneda (bbo_1s y trades_1s), ordenadas por ts."""
    b_ts: np.ndarray
    bid: np.ndarray
    ask: np.ndarray
    bid_sz: np.ndarray
    ask_sz: np.ndarray
    t_ts: np.ndarray
    buy: np.ndarray
    sell: np.ndarray
    n: np.ndarray
    hi: np.ndarray
    lo: np.ndarray
    vwap: np.ndarray
    # liquidaciones de la moneda: ts, 1 si son de largos (fuerzan ventas), nocional en contratos×precio
    l_ts: np.ndarray
    l_long: np.ndarray
    l_val: np.ndarray
    # libro en 5 niveles (book5_1s, grabado desde el 25-12-2026): suma de tamaños de los 5 primeros niveles por lado
    k_ts: np.ndarray = field(default_factory=lambda: np.zeros(0))
    bid5: np.ndarray = field(default_factory=lambda: np.zeros(0))
    ask5: np.ndarray = field(default_factory=lambda: np.zeros(0))


def empty_micro() -> Micro:
    z = np.zeros(0)
    return Micro(*(z,) * 15)


# --- barras -------------------------------------------------------------------------------------------------------
def bars_from_micro(m: Micro, t1: int, minutes: int = BAR_LOOKBACK + 1) -> Bars:
    """Velas de 1 min cerradas antes de t1, construidas desde la grabadora (precio medio y máx/mín de operaciones)."""
    end = t1 // 60 * 60                      # inicio del minuto en curso (no cerrado)
    start = end - minutes * 60
    ts = np.arange(start, end, 60, dtype=float)
    o, h, l_, c, v = (np.full(len(ts), np.nan) for _ in range(5))
    if len(m.b_ts):
        mid = (m.bid + m.ask) / 2
        k = np.searchsorted(m.b_ts, ts)
        k2 = np.searchsorted(m.b_ts, ts + 60)
        for i in range(len(ts)):
            if k2[i] > k[i]:
                seg = mid[k[i]:k2[i]]
                o[i], c[i], h[i], l_[i] = seg[0], seg[-1], seg.max(), seg.min()
    if len(m.t_ts):
        j = np.searchsorted(m.t_ts, ts)
        j2 = np.searchsorted(m.t_ts, ts + 60)
        for i in range(len(ts)):
            if j2[i] > j[i]:
                v[i] = float((m.buy[j[i]:j2[i]] + m.sell[j[i]:j2[i]]).sum())
                hh, ll = m.hi[j[i]:j2[i]], m.lo[j[i]:j2[i]]
                hh, ll = hh[np.isfinite(hh)], ll[np.isfinite(ll)]
                if len(hh):
                    h[i] = np.nanmax([h[i], hh.max()])
                    l_[i] = np.nanmin([l_[i], ll.min()])
            elif not np.isnan(c[i]):
                v[i] = 0.0
    ok = ~np.isnan(c)
    return Bars(ts[ok], o[ok], h[ok], l_[ok], c[ok], np.nan_to_num(v[ok]))


def slice_bars(b: Bars, t1: int, minutes: int = BAR_LOOKBACK + 1) -> Bars:
    """Las últimas `minutes` velas CERRADAS antes de t1 (inicio + 60 ≤ t1)."""
    i1 = np.searchsorted(b.ts, t1 - 60, side="right")
    i0 = max(0, i1 - minutes)
    return Bars(*(x[i0:i1] for x in (b.ts, b.o, b.h, b.l, b.c, b.v)))


def bar_features(b: Bars, t1: int, btc: Bars | None = None) -> dict:
    out = {k: np.nan for k in BAR_FEATURES}
    b = slice_bars(b, t1)
    if len(b.ts) < 16 or b.ts[-1] < t1 // 60 * 60 - 120:  # pocas velas o la última es vieja
        return out
    c = b.c

    def ret(n):
        return c[-1] / c[-1 - n] - 1 if len(c) > n else np.nan

    def rng(n):
        return (b.h[-n:].max() - b.l[-n:].min()) / c[-1] if len(c) >= n else np.nan

    out.update(b_ret_1=ret(1), b_ret_5=ret(5), b_ret_15=ret(15), b_ret_60=ret(60) if len(c) > 60 else np.nan,
               b_range_5=rng(5), b_range_15=rng(15), b_range_60=rng(60) if len(c) >= 60 else np.nan,
               b_maxbar_15=float(((b.h[-15:] - b.l[-15:]) / b.c[-15:]).max()))
    if len(b.v) >= 30:
        per5 = b.v[:-5].sum() / max(1, len(b.v) - 5) * 5
        out["b_vsurge_5"] = b.v[-5:].sum() / per5 if per5 > 0 else np.nan
    lo, hi = b.l.min(), b.h.max()
    out["b_pos_60"] = (c[-1] - lo) / (hi - lo) * 2 - 1 if hi > lo else 0.0  # −1 mínimo, +1 máximo
    if btc is not None:
        bb = slice_bars(btc, t1)
        if len(bb.c) > 5 and bb.ts[-1] >= t1 // 60 * 60 - 120:
            out["btc_ret_5"] = bb.c[-1] / bb.c[-6] - 1
            out["btc_ret_60"] = bb.c[-1] / bb.c[-61] - 1 if len(bb.c) > 60 else np.nan
    return out


# --- micro --------------------------------------------------------------------------------------------------------
def ofi(bid, ask, bs, az) -> np.ndarray:
    """Desequilibrio del flujo de órdenes en el mejor nivel, por segundo (Cont, Kukanov y Stoikov 2014)."""
    e = np.zeros(len(bid))
    if len(bid) < 2:
        return e
    e[1:] = ((bid[1:] >= bid[:-1]) * bs[1:] - (bid[1:] <= bid[:-1]) * bs[:-1]
             - (ask[1:] <= ask[:-1]) * az[1:] + (ask[1:] >= ask[:-1]) * az[:-1])
    return e


def micro_features(m: Micro, t1: int) -> dict | None:
    """None si no hay libro reciente (sin datos no se decide)."""
    i0, i1 = np.searchsorted(m.b_ts, t1 - MICRO_LOOKBACK), np.searchsorted(m.b_ts, t1)
    if i1 - i0 < 60 or m.b_ts[i1 - 1] < t1 - 5:
        return None
    bts = m.b_ts[i0:i1]
    bid, ask, bs, az = m.bid[i0:i1], m.ask[i0:i1], m.bid_sz[i0:i1], m.ask_sz[i0:i1]
    mid = (bid + ask) / 2
    j0, j1 = np.searchsorted(m.t_ts, t1 - MICRO_LOOKBACK), np.searchsorted(m.t_ts, t1)
    tts, buy, sell, n, vw = m.t_ts[j0:j1], m.buy[j0:j1], m.sell[j0:j1], m.n[j0:j1], m.vwap[j0:j1]
    e = ofi(bid, ask, bs, az)
    depth = float((bs[-60:] + az[-60:]).mean()) / 2 or 1.0
    r1 = np.diff(np.log(mid))
    secs = max(1.0, float(bts[-1] - bts[0] + 1))

    def ret(sec):
        old = mid[bts <= t1 - sec]
        return mid[-1] / old[-1] - 1 if len(old) else np.nan

    def flow(sec):
        k = tts >= t1 - sec
        tot = float(buy[k].sum() + sell[k].sum())
        return float(buy[k].sum() - sell[k].sum()) / tot if tot > 0 else 0.0

    def surge(x, sec):
        rate = x.sum() / secs * sec
        return float(x[tts >= t1 - sec].sum()) / rate if rate > 0 else np.nan

    notional = float(((buy + sell) * vw).sum())
    k0, k1 = np.searchsorted(m.l_ts, t1 - 300), np.searchsorted(m.l_ts, t1)
    lv, ll = m.l_val[k0:k1], m.l_long[k0:k1]
    scale = notional / secs * 300 if notional > 0 else np.nan
    spread = (ask[-1] - bid[-1]) / mid[-1]
    imb5 = imb5_60 = np.nan
    q0, q1 = np.searchsorted(m.k_ts, t1 - 60), np.searchsorted(m.k_ts, t1)
    if q1 > q0 and m.k_ts[q1 - 1] >= t1 - 5:  # sin libro de 5 niveles reciente, vacías (nunca inventadas)
        b5, a5 = m.bid5[q0:q1], m.ask5[q0:q1]
        tot = b5 + a5
        imb5 = float((b5[-1] - a5[-1]) / tot[-1]) if tot[-1] > 0 else 0.0
        ok = tot > 0
        imb5_60 = float(((b5[ok] - a5[ok]) / tot[ok]).mean()) if ok.any() else 0.0
    return {
        "spread_bp": spread * 1e4,
        "imb_l1": (bs[-1] - az[-1]) / (bs[-1] + az[-1]) if bs[-1] + az[-1] > 0 else 0.0,
        "ofi_10": e[bts >= t1 - 10].sum() / depth, "ofi_60": e[bts >= t1 - 60].sum() / depth,
        "flow_10": flow(10), "flow_60": flow(60), "ret_60": ret(60), "ret_300": ret(300),
        "vol_60": float(np.std(r1[-60:])) if len(r1) >= 10 else np.nan,
        "vol_300": float(np.std(r1[bts[1:] >= t1 - 300])) if (bts[1:] >= t1 - 300).sum() >= 60 else np.nan,
        "imb_l5": imb5, "imb_l5_60": imb5_60,
        "jump_300": float(np.abs(r1[bts[1:] >= t1 - 300]).max()) if len(r1) else np.nan,
        "rush_10": surge(n.astype(float), 10) if len(n) else np.nan,
        "vsurge_60": surge(buy + sell, 60) if len(buy) else np.nan,
        "liq_long_300": float(lv[ll == 1].sum()) / scale if scale == scale else np.nan,
        "liq_short_300": float(lv[ll == 0].sum()) / scale if scale == scale else np.nan,
        "_bid": float(bid[-1]), "_ask": float(ask[-1]),
    }


# --- contexto -----------------------------------------------------------------------------------------------------
@dataclass
class ContextArrays:
    """Momentos (ts) ordenados: datos macro de impacto alto de EE. UU.; titulares que nombran la moneda; anuncios de
    listado o retirada de la moneda; nuestras pérdidas grandes (< −2 %) en la moneda, de cualquier versión."""
    macro: np.ndarray
    news: dict[str, np.ndarray]
    ann: dict[str, np.ndarray]
    loss: dict[str, np.ndarray]
    start: float = 0.0  # desde cuándo se graban noticias y calendario: antes, las variables quedan vacías


def _count(arr: np.ndarray | None, a: float, b: float) -> int:
    if arr is None or not len(arr):
        return 0
    return int(np.searchsorted(arr, b) - np.searchsorted(arr, a))


def _nyse_open(d) -> bool:
    from ..korea import NYSE_CLOSED
    return d.weekday() < 5 and d.strftime("%Y-%m-%d") not in NYSE_CLOSED


def business_day(d) -> tuple[int, int]:
    """(n.º de día hábil de la bolsa de EE. UU. en el mes, días hábiles que quedan después). En un día sin bolsa, los del
    siguiente día hábil. Solo depende del calendario publicado (korea.NYSE_CLOSED), no del futuro de los precios."""
    from datetime import timedelta
    while not _nyse_open(d):
        d = d + timedelta(days=1)
    first = d.replace(day=1)
    n = sum(_nyse_open(first + timedelta(days=i)) for i in range(d.day))
    nxt = (first + timedelta(days=32)).replace(day=1)
    left = sum(_nyse_open(d + timedelta(days=i)) for i in range(1, (nxt - d).days))
    return n, left


def context_features(t1: int, coin: str, side: int, inst: str, ctx: ContextArrays | None) -> dict:
    d = datetime.fromtimestamp(t1, timezone.utc)
    bd, bl = business_day(d.date())
    out = {"hour": d.hour, "dow": d.weekday(), "side": side, "macro_to": np.nan, "macro_since": np.nan,
           "news_coin_30m": np.nan, "ann_coin_24h": np.nan, "loss_coin_24h": np.nan, "bday_month": bd,
           "bday_left": bl}
    if ctx is None or t1 < ctx.start:
        return out
    k = np.searchsorted(ctx.macro, t1)
    out["macro_to"] = min(MACRO_CAP, (ctx.macro[k] - t1) / 60) if k < len(ctx.macro) else MACRO_CAP
    out["macro_since"] = min(MACRO_CAP, (t1 - ctx.macro[k - 1]) / 60) if k > 0 else MACRO_CAP
    out["news_coin_30m"] = _count(ctx.news.get(coin), t1 - 1800, t1)
    out["ann_coin_24h"] = _count(ctx.ann.get(coin), t1 - 86400, t1)
    out["loss_coin_24h"] = _count(ctx.loss.get(inst), t1 - 86400, t1)
    return out


# --- todo junto ---------------------------------------------------------------------------------------------------
def coin_of(inst: str) -> str:
    return inst.split("-")[0].split(":")[-1]


def signed(f: dict, side: int) -> dict:
    out = {k: (side * v if k in SIGNED and v == v else v) for k, v in f.items() if not k.startswith("liq_")}
    # liquidaciones de largos fuerzan ventas: van en contra de un largo y a favor de un corto
    against, with_ = ("liq_long_300", "liq_short_300") if side > 0 else ("liq_short_300", "liq_long_300")
    out["liq_against_300"] = f.get(against, np.nan)
    out["liq_with_300"] = f.get(with_, np.nan)
    return out


def derive(f: dict, spread: float) -> dict:
    """Movimiento frente a lo que se puede ganar (el spread): la variable del caso de O."""
    sp = spread if spread and spread > 0 else np.nan
    f["range_5_sp"] = f.get("b_range_5", np.nan) / sp
    f["maxbar_15_sp"] = f.get("b_maxbar_15", np.nan) / sp
    f["vol_60_sp"] = f.get("vol_60", np.nan) * math.sqrt(60) / sp
    return f


def snapshot(t1: int, inst: str, side: int, bars: Bars, btc: Bars | None, micro: Micro | None,
             ctx: ContextArrays | None, spread: float | None = None) -> dict | None:
    """Todas las variables para una oportunidad (lado +1 compra, −1 venta). `spread` (relativo) solo hace falta si no
    hay micro (historial). None si falta el libro cuando se ha pedido micro."""
    f = bar_features(bars, t1, btc)
    if micro is not None:
        mf = micro_features(micro, t1)
        if mf is None:
            return None
        spread = mf["spread_bp"] / 1e4
        f.update(mf)
    else:
        f.update({k: np.nan for k in MICRO_FEATURES})
    f.update(context_features(t1, coin_of(inst), side, inst, ctx))
    f = signed(f, side)
    return derive(f, spread or np.nan)


# ---- Desplomes (mm-desplomes-mercado, RESULTS §149; 28-12-2026) ------------------------------------------------------------------
# Las MISMAS variables para el historial (research/mm_golpes/desplomes.py) y para el bot en vivo (la v18). Un valor por segundo, solo
# con segundos anteriores o iguales a cada t. Entradas ya rellenadas hacia delante (el segundo sin dato repite el último).
CRASH_FEATS = ("r1", "r5", "r10", "r30", "r60", "r300", "dd60", "du60", "spread", "imb", "flow10", "flow60", "cnt10", "cnt60",
               "vol60", "vol300", "hour")
CRASH_HIST = 300  # segundos de historia mínimos para que las variables valgan


def _csum_roll(x: np.ndarray, w: int) -> np.ndarray:
    c = np.concatenate([[0.0], np.cumsum(x)])
    out = np.full(len(x), np.nan)
    if len(x) >= w:
        out[w - 1:] = c[w:] - c[:-w]
    return out


def _past_ext(x: np.ndarray, w: int, fn) -> np.ndarray:
    """Máximo o mínimo de [t−w+1, t]; los primeros w−1 segundos con lo que haya."""
    from numpy.lib.stride_tricks import sliding_window_view
    pad = np.concatenate([np.full(w - 1, x[0]), x])
    return fn(sliding_window_view(pad, w), axis=1)


def crash_features(mid, bid, ask, ok, bsz, asz, flow, vol_usd, cnt, t0: int) -> np.ndarray:
    """Matriz (n, len(CRASH_FEATS)) en float32. mid/bid/ask/bsz/asz rellenados hacia delante; ok = había libro de verdad en ese
    segundo; flow/vol_usd/cnt = flujo firmado en $, volumen en $ y número de operaciones de cada segundo."""
    n = len(mid)
    lm = np.log(mid)
    vol_h = _csum_roll(vol_usd, 3600) / 3600
    cnt_h = _csum_roll(cnt, 3600) / 3600
    vol_h = np.where(np.isfinite(vol_h), vol_h, np.cumsum(vol_usd) / (np.arange(n) + 1))
    cnt_h = np.where(np.isfinite(cnt_h), cnt_h, np.cumsum(cnt) / (np.arange(n) + 1))
    r1s = np.concatenate([[0.0], np.diff(lm)])
    F = {}
    for w in (1, 5, 10, 30, 60, 300):
        a = np.full(n, np.nan)
        if n > w:
            a[w:] = (lm[w:] - lm[:-w]) * 1e4
        F[f"r{w}"] = a
    F["dd60"] = (mid / _past_ext(mid, 60, np.max) - 1) * 1e4
    F["du60"] = (mid / _past_ext(mid, 60, np.min) - 1) * 1e4
    F["spread"] = np.where(ok, (ask - bid) / mid * 1e4, np.nan)
    F["imb"] = bsz / np.maximum(bsz + asz, 1e-12)
    F["flow10"] = _csum_roll(flow, 10) / np.maximum(vol_h * 10, 1e-9)
    F["flow60"] = _csum_roll(flow, 60) / np.maximum(vol_h * 60, 1e-9)
    F["cnt10"] = _csum_roll(cnt, 10) / np.maximum(cnt_h * 10, 1e-9)
    F["cnt60"] = _csum_roll(cnt, 60) / np.maximum(cnt_h * 60, 1e-9)
    F["vol60"] = np.sqrt(np.maximum(_csum_roll(r1s ** 2, 60) / 60, 0)) * 1e4
    F["vol300"] = np.sqrt(np.maximum(_csum_roll(r1s ** 2, 300) / 300, 0)) * 1e4
    F["hour"] = ((t0 + np.arange(n)) % 86400) / 3600.0
    return np.stack([F[k] for k in CRASH_FEATS], 1).astype(np.float32)
