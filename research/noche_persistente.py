"""¿Las acciones que suben de noche siguen subiendo de noche? (idea noche-persistente; Lou, Polk y Skouras 2019, «A tug of war»)

Uso:  python research/noche_persistente.py          (100 grandes; baja velas diarias de Yahoo la primera vez, ~20 s)
      python research/noche_persistente.py volatiles    (la misma prueba en acciones volátiles no miradas)

Cada cierre de Nueva York: 1 $ repartido entre el quinto de acciones con mejor media de cierre → apertura en las 21 noches anteriores, 1 $ en
contra del quinto peor, y todo fuera en la apertura siguiente. En Hyperliquid las acciones cotizan de noche y cuestan unos 2,7 pb ida y vuelta (§154).
Regla en research/ideas.json, fijada el 29-12-2026.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from flujos_obligados import tstat

CACHE = Path("data/research_cache/noche")
COST = 0.00027                                       # ida y vuelta por pata
N = 21
# Grandes de EE. UU. (S&P 100, de memoria; las de hoy: hay sesgo de supervivencia)
BIG = """AAPL ABBV ABT ACN ADBE AIG AMD AMGN AMT AMZN AVGO AXP BA BAC BK BKNG BLK BMY C CAT CHTR CL CMCSA COF COP COST CRM CSCO CVS CVX DE DHR DIS DOW DUK
EMR EXC F FDX GD GE GILD GM GOOGL GS HD HON IBM INTC INTU ISRG JNJ JPM KHC KO LIN LLY LMT LOW MA MCD MDLZ MDT MET META MMM MO MRK MS MSFT NEE NFLX NKE
NOW NVDA ORCL PEP PFE PG PLTR PM PYPL QCOM RTX SBUX SCHW SO SPG T TGT TMO TMUS TSLA TXN UNH UNP UPS USB V VZ WFC WMT XOM""".split()
# Acciones de EE. UU. con perpetuo en Hyperliquid que no están arriba (las que se podrían operar)
HL = """MU SNDK IREN CRCL USAR NBIS CRWV COIN MRNA MSTR NET BE HIMS HOOD MRVL WDC AAOI RKLB BB DELL LITE CRWD PANW TWST GME BMNR GEV TTWO RBLX AMAT RIVN
LRCX DKNG BX RDDT GLW COHR SMCI ZM EBAY APP SNOW WULF ICE STX MELI NU U SNAP ARM""".split()
# Volátiles de EE. UU. que no están ni en BIG ni en HL (idea noche-persistente-volatiles; lista de memoria, cerrada antes de bajar sus precios)
VOL = """ROKU SHOP XYZ DOCU ETSY PINS TDOC PTON UPST AFRM SOFI LCID FSLR ENPH SEDG PLUG FCEL RUN BLNK CHPT TTD OKTA ZS DDOG MDB TEAM ESTC PATH AI BILL HUBS
BYND CVNA W CHWY RH LULU DECK CROX ULTA BBY M KSS ANF AEO URBN GAP CZR MGM WYNN LVS PENN NCLH CCL RCL UAL AAL DAL LUV ALK JBLU CLF FCX AA NUE STLD MOS CF
HAL SLB OXY DVN APA FANG EQT AR RRC SM MUR ILMN BIIB REGN VRTX NVAX SRPT ON SWKS QRVO MCHP MPWR TER ENTG SLAB LSCC CRUS SYNA MARA RIOT CLSK AMC IONQ RGTI
QBTS QUBT SMR OKLO UPWK FVRR YELP TRIP EXPE LYFT UBER DASH ABNB BIDU JD PDD NIO XPEV LI BILI""".split()
HL_ALL = set(HL) | set("AAPL ACN AMD AMZN AVGO COST CVX GOOGL IBM INTC LLY META MSFT NFLX NOW NVDA ORCL PLTR QCOM TSLA".split())


def one(s: str) -> pd.DataFrame | None:
    f = CACHE / f"{s}.csv"
    if not f.exists():
        u = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?period1=1230768000&period2=1798588800&interval=1d"
        r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
        if "timestamp" not in r:
            return None
        q = r["indicators"]["quote"][0]
        i = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d")
        pd.DataFrame({"d": i, "o": q["open"], "c": q["close"]}).dropna().drop_duplicates("d").to_csv(f, index=False)
    return pd.read_csv(f, parse_dates=["d"]).set_index("d")


def spread(sig: pd.DataFrame, ret: pd.DataFrame) -> pd.Series:
    """Quinto de arriba menos quinto de abajo, cada sesión."""
    ok = sig.notna() & ret.notna()
    rk = sig.where(ok).rank(axis=1, method="first")
    n = ok.sum(axis=1)
    k = (n / 5).round().clip(lower=1)
    x = ret.where(rk.gt(n - k, axis=0)).mean(axis=1) - ret.where(rk.le(k, axis=0)).mean(axis=1)
    return x[n >= 25]


def show(name: str, x: pd.Series) -> None:
    m = len(x) // 2
    print(f"  {name:34} {len(x):5} noches · {x.mean() * 1e4:+6.1f} pb · t {tstat(x):+5.2f} · mediana {x.median() * 1e4:+5.1f} · en positivo {(x > 0).mean():.0%} · "
          f"mitades {x[:m].mean() * 1e4:+.1f} / {x[m:].mean() * 1e4:+.1f} · peor {x.min():+.1%}")


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    volatile = sys.argv[1:] == ["volatiles"]
    base = VOL if volatile else BIG
    names = sorted(set(base) | HL_ALL | set(HL))
    with ThreadPoolExecutor(6) as p:
        d = dict(zip(names, p.map(one, names)))
    print("sin datos en Yahoo:", [s for s, x in d.items() if x is None] or "ninguna")
    d = {s: x for s, x in d.items() if x is not None}
    o, c = pd.DataFrame({s: x.o for s, x in d.items()}).sort_index(), pd.DataFrame({s: x.c for s, x in d.items()}).sort_index()
    full = c.notna().sum(axis=1) > 50
    o, c = o[full], c[full]
    night = o / c.shift(1) - 1                       # noche que acaba en la apertura de esa fila
    night = night.where(night.abs() < .5)            # un salto mayor es un cambio de escala
    day = c / o - 1
    sig = night.rolling(N, min_periods=N).mean()     # noches hasta la apertura de hoy: se conoce al cierre de hoy
    nxt = night.shift(-1)
    big = sorted(set(base) & set(d))
    hl = sorted(HL_ALL & set(d))
    g = spread(sig[big], nxt[big])["2010":"2026-12-27"]
    n1, n2 = g - 2 * COST, g - 4 * COST
    last, h = n1["2024":], spread(sig[hl], nxt[hl])["2024":"2026-12-27"] - 2 * COST
    m = len(g) // 2
    trim = n1.sort_values().iloc[:-int(np.ceil(len(n1) * .02))]
    print("Por noche y 1 $ por lado:")
    show(f"bruto, {len(big)} acciones", g)
    show("NETO ×1", n1)
    show("NETO ×2", n2)
    show("neto ×1, desde 2024", last)
    show("neto ×1, las de Hyperliquid 2024-26", h)
    print(f"  sin el 2 % mejor: {trim.mean() * 1e4:+.1f} pb")
    checks = {"t ≥ 2": tstat(n1) >= 2, "mitades ×1": min(n1[:m].mean(), n1[m:].mean()) > 0, "mitades ×2": min(n2[:m].mean(), n2[m:].mean()) > 0,
              "sin el 2 % mejor": trim.mean() > 0, "desde 2024, t ≥ 1": tstat(last) >= 1}
    if not volatile:
        checks["Hyperliquid desde 2024 > 0"] = h.mean() > 0
    print(f"falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'} → {'PASA' if all(checks.values()) else 'NO PASA'}")
    print("Informativo:")
    show("la misma cesta, de día (bruto)", spread(sig[big], day.shift(-1)[big])["2010":"2026-12-27"])
    show("Hyperliquid, bruto 2010-23", spread(sig[hl], nxt[hl])["2010":"2023"])
    print("  bruto por año (pb):", {int(y): round(v * 1e4, 1) for y, v in g.groupby(g.index.year).mean().items()})


if __name__ == "__main__":
    main()
