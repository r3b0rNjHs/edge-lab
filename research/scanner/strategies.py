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


# familia -> (función, lista de parámetros, tipo)
FAMILIES = {
    "media móvil": (sma, [dict(n=n, mode=m) for n in (20, 50, 100, 200) for m in ("largo", "largo/corto")], "pos"),
    "momentum temporal": (tsmom, [dict(lookback=l, mode=m) for l in (20, 60, 120, 250) for m in ("largo", "largo/corto")], "pos"),
    "ruptura Donchian": (donchian, [dict(n=n, mode=m) for n in (20, 55, 100) for m in ("largo", "largo/corto")], "pos"),
    "RSI(2) reversión": (rsi2, [dict(entry=e, filtro=f) for e in (5, 10, 20) for f in (True, False)], "pos"),
    "reversión 1 día": (reversal, [dict(k=k, mode=m) for k in (1.0, 1.5, 2.0) for m in ("largo", "largo/corto")], "pos"),
    "cambio de mes": (turn_of_month, [dict(before=b, after=a) for b, a in ((1, 3), (2, 4), (1, 1))], "pos"),
    "deriva nocturna": (overnight, [dict()], "ret"),
}
