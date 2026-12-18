"""¿Sigue viva la deriva previa a la Fed? (idea fomc-deriva, regla fijada el 18-12-2026 en ideas.json)

Uso:
  python -m research.fomc fechas <carpeta_html>   → research/fomc_fechas.csv con las reuniones programadas
     (páginas de federalreserve.gov: fomccalendars.htm y fomchistorical20AA.htm guardadas en la carpeta)
  python -m research.fomc                         → el estudio (descarga BTC de Coinbase la primera vez)

Ventanas (todas con la hora de Nueva York):
  SPY / QQQ (diario, Yahoo): cierre del día anterior → cierre del día de la Fed, frente al resto de días.
  BTC (1 h, Coinbase): 14:00 del día anterior → 14:00 del día de la Fed («antes»), y 14:00 → 14:00 del día
  siguiente («después»), frente a cualquier otra ventana de 24 h que empiece a las 14:00.
Pasa una ventana si en las dos mitades (2015-2020 y 2021-2026) la media neta del día de la Fed es > 0 y mayor que la
de los demás días, y t de Welch ≥ 2 en todo el periodo con ≥ 80 reuniones. Costes 13 pb ida y vuelta.
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

HERE = os.path.dirname(__file__)
DATES = os.path.join(HERE, "fomc_fechas.csv")
WORK = os.path.join(HERE, "work")
SCAN = os.path.join(WORK, "scanner")
BTC_CACHE = os.path.join(WORK, "coinbase_btc_1h.csv")
NY = ZoneInfo("America/New_York")
COST = 0.0013
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"], 1)}
ABBR = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
        "nov": 11, "dec": 12}


def _month(txt: str) -> int:
    """Mes del ÚLTIMO día de la reunión («Jan/Feb» → febrero)."""
    last = txt.split("/")[-1].strip().lower()
    return MONTHS.get(last) or ABBR[last[:3]]


def parse_current(html: str) -> list[date]:
    out = []
    parts = re.split(r"(\d{4}) FOMC Meetings", html)
    for k in range(1, len(parts) - 1, 2):
        year, body = int(parts[k]), parts[k + 1]
        months = re.findall(r'fomc-meeting__month[^>]*><strong>([^<]+)</strong>', body)
        days = re.findall(r'fomc-meeting__date[^>]*>([^<]+)<', body)
        for m, dd in zip(months, days):
            if "unscheduled" in dd.lower() or "notation" in dd.lower():
                continue
            last = re.findall(r"\d+", dd)
            if last:
                out.append(date(year, _month(m), int(last[-1])))
    return out


def parse_historical(html: str) -> list[date]:
    out = []
    for m in re.finditer(r"<h5[^>]*>([^<]+?) Meeting - (\d{4})", html):
        head, year = m.group(1).strip(), int(m.group(2))
        if "unscheduled" in head.lower() or "conference" in head.lower():
            continue
        mm = re.match(r"([A-Za-z/]+)\s+([\d\-]+)", head)
        if mm:
            out.append(date(year, _month(mm.group(1)), int(re.findall(r"\d+", mm.group(2))[-1])))
    return out


def build_dates(folder: str) -> None:
    ds = set(parse_current(open(os.path.join(folder, "cal.htm"), encoding="utf-8", errors="ignore").read()))
    for y in range(2015, 2021):
        f = os.path.join(folder, f"h{y}.htm")
        ds |= set(parse_historical(open(f, encoding="utf-8", errors="ignore").read()))
    ds = sorted(d for d in ds if date(2015, 1, 1) <= d <= date(2026, 12, 31))
    pd.Series([d.isoformat() for d in ds], name="dia").to_csv(DATES, index=False)
    print(len(ds), "reuniones programadas;", ", ".join(str(sum(d.year == y for d in ds)) for y in range(2015, 2027)))


def coinbase_btc() -> pd.Series:
    if os.path.exists(BTC_CACHE):
        s = pd.read_csv(BTC_CACHE, index_col=0, parse_dates=True).close
        return s
    rows, t = [], datetime(2015, 1, 1, tzinfo=timezone.utc)
    end = datetime(2026, 12, 18, tzinfo=timezone.utc)
    while t < end:
        t2 = min(t + timedelta(hours=300), end)
        url = ("https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600"
               f"&start={t:%Y-%m-%dT%H:%M:%SZ}&end={t2:%Y-%m-%dT%H:%M:%SZ}")
        for i in range(5):
            try:
                rows += json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "edge-lab"}),
                                                         timeout=30))
                break
            except Exception:  # noqa: BLE001
                time.sleep(2 ** i)
        t = t2
        time.sleep(0.25)
    df = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "vol"]).drop_duplicates("t").sort_values("t")
    s = pd.Series(df.close.values, index=pd.to_datetime(df.t, unit="s", utc=True), name="close")
    s.to_frame().to_csv(BTC_CACHE)
    return s


def welch_t(a: pd.Series, b: pd.Series) -> float:
    se = math.sqrt(a.var() / len(a) + b.var() / len(b))
    return (a.mean() - b.mean()) / se if se > 0 else float("nan")


def judge(name: str, ev: pd.Series, rest: pd.Series) -> bool:
    """ev y rest: rendimientos BRUTOS por ventana, con índice de fecha."""
    net_ev = ev - COST
    halves = [(ev.index.year <= 2020), (ev.index.year >= 2021)]
    halves_r = [(rest.index.year <= 2020), (rest.index.year >= 2021)]
    t = welch_t(ev, rest)
    ok = len(ev) >= 80 and t >= 2
    txt = []
    for (h, hr, lab) in zip(halves, halves_r, ("2015-2020", "2021-2026")):
        m, mr = net_ev[h].mean(), rest[hr].mean()
        ok &= bool(m > 0 and ev[h].mean() > mr)
        txt.append(f"{lab}: n {int(h.sum())} · Fed neta {m:+.3%} (bruta {ev[h].mean():+.3%}) · resto {mr:+.3%}")
    print(f"{name:<22} n {len(ev)} · Fed bruta {ev.mean():+.3%} · resto {rest.mean():+.3%} · t {t:+.2f} → "
          f"{'PASA' if ok else 'no pasa'}\n    " + "\n    ".join(txt))
    return ok


def main() -> None:
    if len(sys.argv) > 2 and sys.argv[1] == "fechas":
        build_dates(sys.argv[2])
        return
    fed = pd.to_datetime(pd.read_csv(DATES).dia).dt.date
    fed_set = set(fed)
    print(f"Reuniones programadas: {len(fed)} ({fed.min()} → {fed.max()})\n")
    results = {}
    for sym in ("SPY", "QQQ"):
        df = pd.read_csv(os.path.join(SCAN, f"{sym}.csv"), index_col=0, parse_dates=True).sort_index()
        r = df.close.pct_change().dropna()
        r = r[(r.index >= "2015-01-01") & (r.index <= "2026-12-31")]
        is_fed = pd.Series([d.date() in fed_set for d in r.index], index=r.index)
        results[sym] = judge(f"{sym} día de la Fed", r[is_fed], r[~is_fed])
    btc = coinbase_btc()
    btc = btc[~btc.index.duplicated()].sort_index()
    loc = btc.tz_convert(NY)
    at14 = loc[(loc.index.hour == 14)]
    at14.index = pd.to_datetime(at14.index.date)
    at14 = at14[~at14.index.duplicated()]
    fwd = at14.shift(-1) / at14 - 1  # de las 14:00 de un día a las 14:00 del siguiente día con dato
    gap = (pd.Series(at14.index, index=at14.index).shift(-1) - at14.index).dt.days
    fwd = fwd[gap == 1].dropna()
    before_idx = [d for d in fwd.index if (d + timedelta(days=1)).date() in fed_set]
    after_idx = [d for d in fwd.index if d.date() in fed_set]
    other = fwd.drop(before_idx + after_idx, errors="ignore")
    print(f"\nBTC (Coinbase, {btc.index[0]:%Y-%m-%d} →): ventanas de 24 h desde las 14:00 de Nueva York")
    results["BTC antes"] = judge("BTC 24 h antes", fwd.loc[before_idx], other)
    results["BTC después"] = judge("BTC 24 h después", fwd.loc[after_idx], other)
    print("\nVeredicto:", ", ".join(f"{k}: {'pasa' if v else 'no'}" for k, v in results.items()))


if __name__ == "__main__":
    main()
