"""Informativo de §170 (29-12-2026): ¿cuántas de las monedas que Binance retiró tenían perpetuo en OKX ese día, y qué hizo allí su precio?

Uso:  python research/news_h4_okx.py news_h4_historia.csv CARPETA_CACHE

Lee los casos de news_h4_historia.py. Velas de 1 min del historial público de OKX: corto desde la apertura del primer minuto que empieza
≥ 2 min después del aviso hasta el cierre 60 min después, 0,10 % de costes. No decide nada (la regla de §170 era con Bybit).
"""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

URL = "https://static.okx.com/cdn/okex/traderecords/candlesticks/daily/{d}/{i}-candlesticks-{D}.zip"


def day(inst: str, D: pd.Timestamp, cache: Path) -> pd.DataFrame | None:
    f = cache / f"okx_{inst}_{D:%Y-%m-%d}.csv"
    if not f.exists():
        try:
            data = urllib.request.urlopen(URL.format(d=f"{D:%Y%m%d}", i=inst, D=f"{D:%Y-%m-%d}"), timeout=30).read()
            txt = zipfile.ZipFile(io.BytesIO(data)).read(zipfile.ZipFile(io.BytesIO(data)).namelist()[0]).decode()
        except Exception:  # noqa: BLE001 — 404: no había perpetuo en OKX ese día
            txt = ""
        f.write_text(txt)
    txt = f.read_text()
    if not txt:
        return None
    k = pd.read_csv(io.StringIO(txt))
    k.index = pd.to_datetime(k.open_time, unit="ms", utc=True)
    return k


def main() -> None:
    d = pd.read_csv(sys.argv[1], parse_dates=["t"])
    cache = Path(sys.argv[2])
    cache.mkdir(parents=True, exist_ok=True)
    rows = []
    for _, e in d.iterrows():
        inst = f"{e.coin}-USDT-SWAP"
        t0 = (e.t + pd.Timedelta(minutes=2)).ceil("min")
        parts = [x for x in (day(inst, t0.normalize(), cache), day(inst, (t0 + pd.Timedelta(hours=1)).normalize(), cache)) if x is not None]
        if not parts:
            continue
        k = pd.concat(parts)
        k = k[~k.index.duplicated()]
        if t0 not in k.index or t0 + pd.Timedelta(minutes=59) not in k.index:
            continue
        r = -(k.close[t0 + pd.Timedelta(minutes=59)] / k.open[t0] - 1) - 0.001
        rows.append({"t": e.t, "coin": e.coin, "tipo": e.tipo, "okx": r, "bybit": e.e2})
    o = pd.DataFrame(rows)
    t = lambda x: x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 else float("nan")
    print(f"Con perpetuo en OKX ese día: {len(o)} de {len(d)} monedas ({o.t.nunique()} avisos)")
    for tipo, x in [("todas", o)] + list(o.groupby("tipo")):
        print(f"  {tipo:9s} n={len(x):3d} OKX media {x.okx.mean():+.2%} (t {t(x.okx):+.2f}, mediana {x.okx.median():+.2%}) · "
              f"las mismas en Bybit {x.bybit.mean():+.2%}")
    print(o.sort_values("t").to_string(index=False, float_format=lambda v: f"{v:+.3f}"))


if __name__ == "__main__":
    main()
