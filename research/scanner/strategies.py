"""Biblioteca de estrategias diarias del escáner universal.

Cada estrategia recibe un DataFrame diario (open, high, low, close) y devuelve la posición decidida al
CIERRE de cada día (−1, 0 o 1; fracciones permitidas), usando solo datos hasta ese cierre. El motor la aplica
al día siguiente. La deriva nocturna es la excepción: devuelve directamente su rentabilidad por día.
Las rejillas de parámetros son pequeñas y fijas: se eligen en el periodo de diseño, nunca en la validación.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _mode(sig: pd.Series, mode: str) -> pd.Series:
    return sig.clip(lower=0) if mode == "largo" else sig


def sma(df, n, mode):
    c = df.close
    return _mode(np.sign(c - c.rolling(n).mean()), mode)


def tsmom(df, lookback, mode):
    return _mode(np.sign(df.close.pct_change(lookback)), mode)


def donchian(df, n, mode):
    """Entra al romper el máximo de n días; sale al perder el mínimo de n/2 (y simétrico en corto)."""
    hi = df.high.rolling(n).max().shift(1)
    lo_exit = df.low.rolling(n // 2).min().shift(1)
    lo = df.low.rolling(n).min().shift(1)
    hi_exit = df.high.rolling(n // 2).max().shift(1)
    pos = np.zeros(len(df))
    p = 0.0
    c = df.close.to_numpy()
    for i in range(len(df)):
        if p == 0:
            if c[i] > hi.iloc[i]:
                p = 1.0
            elif mode == "largo/corto" and c[i] < lo.iloc[i]:
                p = -1.0
        elif p > 0 and c[i] < lo_exit.iloc[i]:
            p = 0.0
        elif p < 0 and c[i] > hi_exit.iloc[i]:
            p = 0.0
        pos[i] = p
    return pd.Series(pos, index=df.index)


def rsi(c: pd.Series, n: int = 2) -> pd.Series:
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def rsi2(df, entry, filtro):
    """Compra tras caídas fuertes de corto plazo (RSI de 2 días bajo `entry`); vende cuando RSI > 70."""
    r = rsi(df.close)
    ok = df.close > df.close.rolling(200).mean() if filtro else pd.Series(True, index=df.index)
    pos = np.zeros(len(df))
    p = 0.0
    for i in range(len(df)):
        if p == 0 and r.iloc[i] < entry and ok.iloc[i]:
            p = 1.0
        elif p > 0 and r.iloc[i] > 70:
            p = 0.0
        pos[i] = p
    return pd.Series(pos, index=df.index)


def reversal(df, k, mode):
    """Tras un día de caída (subida) mayor que k desviaciones, ponerse en contra durante 1 día."""
    r = df.close.pct_change()
    s = r.rolling(20).std()
    sig = pd.Series(0.0, index=df.index)
    sig[r < -k * s] = 1.0
    if mode == "largo/corto":
        sig[r > k * s] = -1.0
    return sig


def turn_of_month(df, before, after):
    """Largo los últimos `before` días hábiles del mes y los primeros `after` del siguiente."""
    idx = df.index
    month = idx.to_period("M")
    pos_in_month = pd.Series(1, index=idx).groupby(month).cumsum()
    n_in_month = pd.Series(1, index=idx).groupby(month).transform("sum")
    from_end = n_in_month - pos_in_month  # 0 = último día del mes
    # la posición decidida al cierre del día t se aplica al día t+1
    nxt_from_end = from_end.shift(-1)
    nxt_pos = pos_in_month.shift(-1)
    sig = ((nxt_from_end < before) | (nxt_pos <= after)).astype(float)
    sig.iloc[-1] = 0.0
    return sig


def overnight(df):
    """Rentabilidad de comprar al cierre y vender en la apertura siguiente (la devuelve directamente)."""
    return df.open / df.close.shift(1) - 1


def ibs(df, thr, filtro):
    """Cierre cerca del mínimo del día (IBS = (c−l)/(h−l) < thr) -> comprado al día siguiente."""
    rng = (df.high - df.low).replace(0, np.nan)
    x = (df.close - df.low) / rng
    ok = df.close > df.close.rolling(200).mean() if filtro else True
    return ((x < thr) & ok).astype(float)


def bollinger(df, n, z):
    """Compra cuando el cierre cae z desviaciones bajo su media de n días; vende al volver a la media."""
    m, sd = df.close.rolling(n).mean(), df.close.rolling(n).std()
    zz = (df.close - m) / sd
    pos = np.zeros(len(df))
    p = 0.0
    for i in range(len(df)):
        if p == 0 and zz.iloc[i] < -z:
            p = 1.0
        elif p > 0 and zz.iloc[i] > 0:
            p = 0.0
        pos[i] = p
    return pd.Series(pos, index=df.index)


def vol_target(df, window, target):
    """Comprado con tamaño = volatilidad objetivo / volatilidad reciente (máximo 1: sin apalancamiento)."""
    vol = df.close.pct_change().rolling(window).std() * np.sqrt(252)
    return (target / vol).clip(upper=1.0)


def day_session(df, mode):
    """Rentabilidad de la sesión de día (apertura -> cierre), comprado o vendido (la devuelve directamente)."""
    r = df.close / df.open - 1
    return r if mode == "largo" else -r


def gap_fade(df, k):
    """Si la apertura salta más de k desviaciones respecto al cierre previo, ir en contra hasta el cierre."""
    gap = df.open / df.close.shift(1) - 1
    sd = gap.rolling(60).std().shift(1)
    side = -np.sign(gap).where(gap.abs() > k * sd, 0.0)
    return side * (df.close / df.open - 1)


def weekday(df, dow):
    """Comprado solo el día de la semana `dow` (0 = lunes), de cierre a cierre."""
    nxt = pd.Series(df.index, index=df.index).shift(-1)
    return (nxt.dt.dayofweek == dow).astype(float)


# ---- ronda 3 (14-12-2026), fijada antes de ver resultados ----

def down_streak(df, n, filtro):
    """Compra tras n cierres seguidos a la baja; vende en el primer cierre al alza (Connors)."""
    down = (df.close.diff() < 0).astype(int)
    streak = down.groupby((down == 0).cumsum()).cumsum()
    ok = df.close > df.close.rolling(200).mean() if filtro else True
    return ((streak >= n) & ok).astype(float)


def low_breach(df, n):
    """Compra si el cierre queda bajo el mínimo de los n días anteriores; vende al cerrar sobre el máximo de ayer."""
    lo = df.low.rolling(n).min().shift(1)
    pos, p = np.zeros(len(df)), 0.0
    c, h1, l = df.close.to_numpy(), df.high.shift(1).to_numpy(), lo.to_numpy()
    for i in range(len(df)):
        if p == 0 and c[i] < l[i]:
            p = 1.0
        elif p > 0 and c[i] > h1[i]:
            p = 0.0
        pos[i] = p
    return pd.Series(pos, index=df.index)


def pre_holiday(df, days):
    """Comprado los `days` días hábiles antes de un festivo de entre semana (calendario conocido de antemano)."""
    idx = pd.Series(df.index, index=df.index)
    gap = (idx.shift(-1) - idx).dt.days
    wd = idx.dt.dayofweek
    hol = ((gap > 1) & ~((wd == 4) & (gap == 3))).astype(int)   # hueco que no es un fin de semana normal
    sig = hol.copy()
    for k in range(1, days):
        sig = sig | hol.shift(-k).fillna(0).astype(int)
    # la posición decidida al cierre de t se aplica en t+1: se adelanta un día
    return sig.shift(-1).fillna(0).astype(float)


def near_high(df, x):
    """Comprado mientras el cierre esté a menos de x del máximo de 52 semanas (George y Hwang, 2004)."""
    return (df.close >= (1 - x) * df.close.rolling(252).max()).astype(float)


VIX: pd.Series | None = None   # lo carga run.py


def vix_spike(df, k):
    """Comprado mientras el VIX cierre más de k por encima de su media de 10 días (miedo que suele revertir)."""
    if VIX is None:
        return pd.Series(0.0, index=df.index)
    v = VIX.reindex(df.index).ffill()
    return (v > (1 + k) * v.rolling(10).mean()).astype(float)


# familia -> (función, lista de parámetros, tipo)
FAMILIES = {
    "media móvil": (sma, [dict(n=n, mode=m) for n in (20, 50, 100, 200) for m in ("largo", "largo/corto")], "pos"),
    "momentum temporal": (tsmom, [dict(lookback=l, mode=m) for l in (20, 60, 120, 250) for m in ("largo", "largo/corto")], "pos"),
    "ruptura Donchian": (donchian, [dict(n=n, mode=m) for n in (20, 55, 100) for m in ("largo", "largo/corto")], "pos"),
    "RSI(2) reversión": (rsi2, [dict(entry=e, filtro=f) for e in (5, 10, 20) for f in (True, False)], "pos"),
    "reversión 1 día": (reversal, [dict(k=k, mode=m) for k in (1.0, 1.5, 2.0) for m in ("largo", "largo/corto")], "pos"),
    "cambio de mes": (turn_of_month, [dict(before=b, after=a) for b, a in ((1, 3), (2, 4), (1, 1))], "pos"),
    "deriva nocturna": (overnight, [dict()], "ret"),
    # ronda 2 (14-12-2026)
    "IBS (cierre en mínimos)": (ibs, [dict(thr=t, filtro=f) for t in (0.1, 0.2, 0.3) for f in (True, False)], "pos"),
    "Bollinger reversión": (bollinger, [dict(n=n, z=z) for n in (10, 20) for z in (1.5, 2.0)], "pos"),
    "volatilidad objetivo": (vol_target, [dict(window=w, target=t) for w in (20, 60) for t in (0.10, 0.15)], "pos"),
    "sesión de día": (day_session, [dict(mode=m) for m in ("largo", "corto")], "ret"),
    "hueco de apertura en contra": (gap_fade, [dict(k=k) for k in (0.5, 1.0, 2.0)], "ret"),
    "día de la semana": (weekday, [dict(dow=d) for d in range(5)], "pos"),
    # ronda 3 (14-12-2026)
    "días bajistas seguidos": (down_streak, [dict(n=n, filtro=f) for n in (2, 3, 4) for f in (True, False)], "pos"),
    "cierre bajo mínimos de n días": (low_breach, [dict(n=n) for n in (5, 10)], "pos"),
    "víspera de festivo": (pre_holiday, [dict(days=d) for d in (1, 2)], "pos"),
    "cerca de máximos anuales": (near_high, [dict(x=x) for x in (0.02, 0.05, 0.10)], "pos"),
    "VIX alto": (vix_spike, [dict(k=k) for k in (0.05, 0.10, 0.20)], "pos"),
}
OPEN_BASED = {"deriva nocturna", "sesión de día", "hueco de apertura en contra"}  # necesitan apertura fiable
ROUND3 = {"días bajistas seguidos", "cierre bajo mínimos de n días", "víspera de festivo", "cerca de máximos anuales",
          "VIX alto"}
US_ONLY = {"VIX alto"}             # el VIX mide la bolsa de EE. UU.
SESSION_ONLY = {"víspera de festivo"}  # solo mercados con calendario de sesiones (no 24 h)
ROUND2 = {"IBS (cierre en mínimos)", "Bollinger reversión", "volatilidad objetivo", "sesión de día",
          "hueco de apertura en contra", "día de la semana"}
