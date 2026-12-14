"""Basis con futuros trimestrales (cash and carry): comprar la moneda al contado y vender a la vez el futuro que
vence en ~3 meses. Al vencimiento el futuro liquida al precio del contado: se cobra la diferencia de la entrada,
sea cual sea el precio. Es el mismo negocio que el arbitraje de funding, pero con el rendimiento fijado al entrar.

Datos: velas diarias de los futuros trimestrales USDT de Binance (2021-2026) y del contado.
Uso:  python research/basis.py <carpeta futuros trimestrales> <carpeta contado 1d>

Costes: compra de contado 0,10 %, venta del futuro 0,05 %, venta del contado al vencimiento 0,10 % y liquidación
del futuro 0,02 % ≈ 0,27 % por trimestre. Capital: el contado más un 10 % de margen para el futuro.
"""

import glob
import os
import sys

import pandas as pd

COSTS = 0.0027
MARGIN = 0.10


def series(folder, pattern):
    parts = []
    for f in glob.glob(os.path.join(folder, pattern)):
        d = pd.read_csv(f, header=None, usecols=[0, 4])
        if not str(d.iloc[0, 0]).isdigit():
            d = d.iloc[1:]
        d = d.astype(float)
        ts = d[0].where(d[0] < 1e14, d[0] / 1000)
        parts.append(pd.Series(d[4].to_numpy(), index=pd.to_datetime(ts, unit="ms").dt.normalize()))
    if not parts:
        return pd.Series(dtype=float)
    s = pd.concat(parts).sort_index()
    return s[~s.index.duplicated()]


def main(qdir, sdir):
    rows = []
    for asset in ("BTCUSDT", "ETHUSDT"):
        spot = series(sdir, f"{asset}-1d-*.csv")
        exps = sorted({os.path.basename(f).split("-1d-")[0].split("_")[1]
                       for f in glob.glob(os.path.join(qdir, f"{asset}_*-1d-*.zip"))})
        for f in glob.glob(os.path.join(qdir, f"{asset}_*.zip")):
            pass
        prev = None
        for e in exps:
            exp = pd.Timestamp("20" + e)
            fut = series(qdir, f"{asset}_{e}-1d-*.csv")
            if prev is not None and len(fut):
                entry = prev + pd.Timedelta(days=1)
                if entry in fut.index and entry in spot.index:
                    f0, s0 = fut[entry], spot[entry]
                    days = (exp - entry).days
                    basis = f0 / s0 - 1
                    net = (basis - COSTS) / (1 + MARGIN)
                    rows.append({"activo": asset[:3], "entrada": entry.date(), "vence": exp.date(), "días": days,
                                 "basis_%": round(basis * 100, 2), "anual_bruto_%": round(basis * 365 / days * 100, 1),
                                 "anual_neto_%": round(net * 365 / days * 100, 1)})
            prev = exp
    df = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    print(df.to_string(index=False))
    for a, g in df.groupby("activo"):
        print(f"{a}: media neta {g['anual_neto_%'].mean():.1f} %/año · mediana {g['anual_neto_%'].median():.1f} · "
              f"trimestres negativos {(g['anual_neto_%'] < 0).sum()} de {len(g)} · desde 2024: "
              f"{g[g['entrada'] >= pd.Timestamp('2024-01-01').date()]['anual_neto_%'].mean():.1f} %/año")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
