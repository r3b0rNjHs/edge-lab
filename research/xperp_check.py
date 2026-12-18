"""Ronda 6 (idea escaner-ronda6-xperps): réplica y funding de las X-Perps de los pares robustos.

Uso: python -m research.xperp_check   (después de research.scanner.run y research.scanner.robust)
Para cada par robusto de la ronda 6:
- réplica: velas de 1 h de la X-Perp en OKX (desde su lanzamiento) tomadas al cierre de la bolsa del subyacente
  frente al cierre diario de Yahoo; pasa con correlación diaria ≥ 0,95 y ≥ 60 días;
- funding: media de los últimos 100 periodos de 8 h de la X-Perp, anualizada; pasa si
  anual_valid − exposición × funding anual > 0 (las familias van compradas: el funding positivo lo pagan los largos).
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from zoneinfo import ZoneInfo

import pandas as pd

from .scanner import run as R

BASE = "https://eea.okx.com/api/v5"
MIN_CORR, MIN_DAYS = 0.95, 60
CLOSE = {".KS": ("Asia/Seoul", 15), ".T": ("Asia/Tokyo", 15), ".HK": ("Asia/Hong_Kong", 16)}


def get(path: str) -> list:
    req = urllib.request.Request(f"{BASE}/{path}", headers={"User-Agent": "Mozilla/5.0"})
    for i in range(4):
        try:
            d = json.load(urllib.request.urlopen(req, timeout=30))
            if d.get("code") == "0":
                return d["data"]
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2 ** i)
    raise RuntimeError(path)


def hourly(inst: str) -> pd.Series:
    """Cierres de 1 h (índice = hora de cierre en UTC), paginando hacia atrás hasta el lanzamiento."""
    rows, after = [], ""
    while True:
        page = get(f"market/history-candles?instId={inst}&bar=1H&limit=100" + (f"&after={after}" if after else ""))
        if not page:
            break
        rows += page
        after = page[-1][0]
        time.sleep(0.15)
    s = pd.Series({pd.Timestamp(int(r[0]) + 3600_000, unit="ms", tz="UTC"): float(r[4]) for r in rows})
    return s.sort_index()


def at_close(h: pd.Series, yahoo_sym: str) -> pd.Series:
    tz, hour = next(((z, hh) for suf, (z, hh) in CLOSE.items() if yahoo_sym.endswith(suf)), ("America/New_York", 16))
    loc = h.tz_convert(ZoneInfo(tz))
    loc = loc[(loc.index.hour == hour) & (loc.index.minute == 0)]
    return pd.Series(loc.values, index=pd.to_datetime(loc.index.date))


def funding_annual(inst: str) -> float:
    rows = get(f"public/funding-rate-history?instId={inst}&limit=100")
    r = [float(x["realizedRate"] or x["fundingRate"] or 0) for x in rows]
    return sum(r) / len(r) * 3 * 365 if r else 0.0


def main() -> None:
    meta = json.load(open(os.path.join(R.D, "meta.json")))
    rob = pd.read_csv(os.path.join(R.D, "robustos.csv"))
    rob = rob[(rob.ronda == 6) & rob.robusto]
    if rob.empty:
        print("Ningún robusto de la ronda 6: nada que comprobar.")
        return
    cache = {}
    for a in rob.itertuples():
        m = meta[a.mercado]
        inst = m["trade"].split()[-1]
        if inst not in cache:
            y = pd.read_csv(os.path.join(R.D, m["file"]), index_col=0, parse_dates=True).close
            x = at_close(hourly(inst), m["underlying"])
            both = pd.concat([x.rename("xp"), y.rename("y")], axis=1, join="inner").dropna()
            rets = both.pct_change().dropna()
            corr = float(rets.xp.corr(rets.y)) if len(rets) > 5 else float("nan")
            cache[inst] = (len(rets), corr, funding_annual(inst))
        n, corr, fa = cache[inst]
        net = a.anual_valid - a.exposicion * fa
        ok = n >= MIN_DAYS and corr >= MIN_CORR and net > 0
        print(f"{a.mercado:<14}{a.familia:<26}{a.parametros:<28} días {n:>4} · corr {corr:.3f} · funding {fa:+.1%}/año · "
              f"anual valid {a.anual_valid:+.1%} → neto {net:+.1%} · {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
