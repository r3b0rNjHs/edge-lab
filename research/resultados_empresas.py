"""Resultados trimestrales de grandes empresas de EE. UU.: antes, durante y después del anuncio (§106).

Ideas resultados-previa, resultados-anuncio y resultados-deriva (reglas fijadas el 25-12-2026, antes de bajar datos).

Uso:  python research/resultados_empresas.py bajar <carpeta>     (SEC y Yahoo, ~1 min)
      python research/resultados_empresas.py probar <carpeta> [AAAA-MM-DD: solo anuncios desde esa fecha]

      Con EMPRESAS=nuevas delante, las dos órdenes usan las empresas de Hyperliquid que §106 no miró (§119).

Fechas: formularios 8-K con el punto 2.02 («resultados de operaciones») de la SEC, con su hora de aceptación. Si llega
antes de las 16:00 de Nueva York, el último cierre previo es el del día anterior; si llega después, el de ese mismo día.
Precios: cierres diarios de Yahoo sin dividendos (un perpetuo tampoco los cobra). Siempre acción contra SPY, mismo importe.

  A previa:  largo desde 5 sesiones antes hasta el último cierre previo al anuncio.
  B anuncio: largo del último cierre previo al primer cierre posterior.
  C deriva:  si la reacción (la de B) es ≥ 5 % en valor absoluto, seguirla 20 sesiones desde ese primer cierre posterior.

Coste por operación (dos patas, ida y vuelta): 0,30 % (10 pb por lado la acción y 5 pb por lado el índice).
Universo: ~100 empresas grandes de EE. UU. ya grandes hacia 2012 y que siguen cotizando (sesgo de supervivencia: lo
corrige el control, que compara cada empresa consigo misma en ventanas sin anuncio). Nunca se usa la reacción antes de
conocerla.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scanner.data import yahoo  # noqa: E402

COST = 0.003
SPLIT = pd.Timestamp("2016-01-01")
RECENT = pd.Timestamp("2024-01-01")
PRE, POST, MIN_GAP, JUMP = 5, 20, 45, 0.05
CIK = {
    "AAPL": 320193, "MSFT": 789019, "AMZN": 1018724, "GOOGL": 1652044, "META": 1326801, "NVDA": 1045810, "INTC": 50863,
    "CSCO": 858877, "ORCL": 1341439, "IBM": 51143, "QCOM": 804328, "TXN": 97476, "AMD": 2488, "MU": 723125,
    "ADBE": 796343, "CRM": 1108524, "NFLX": 1065280, "TSLA": 1318605, "EBAY": 1065088, "AMAT": 6951, "AVGO": 1730168,
    "LRCX": 707549, "WDC": 106040, "GLW": 24741, "BKNG": 1075531, "JPM": 19617, "BAC": 70858, "C": 831001, "WFC": 72971,
    "GS": 886982, "MS": 895421, "AXP": 4962, "USB": 36104, "COF": 927628, "MET": 1099219, "AIG": 5272,
    "ALL": 899051, "V": 1403161, "MA": 1141391, "SPG": 1063761, "JNJ": 200406, "PFE": 78003, "MRK": 310158, "ABT": 1800,
    "ABBV": 1551152, "LLY": 59478, "BMY": 14272, "AMGN": 318154, "GILD": 882095, "BIIB": 875045, "MDT": 1613103,
    "UNH": 731766, "CVS": 64803, "PG": 80424, "KO": 21344, "PEP": 77476, "WMT": 104169, "COST": 909832, "TGT": 27419,
    "HD": 354950, "LOW": 60667, "MCD": 63908, "SBUX": 829224, "NKE": 320187, "DIS": 1744489, "CMCSA": 1166691,
    "VZ": 732712, "T": 732717, "XOM": 34088, "CVX": 93410, "COP": 1163165, "SLB": 87347, "OXY": 797468, "HAL": 45012,
    "WMB": 107263, "FCX": 831259, "BA": 12927, "CAT": 18230, "DE": 315189, "GE": 40545, "HON": 773840, "MMM": 66740,
    "UPS": 1090727, "FDX": 1048911, "LMT": 936468, "RTX": 101829, "GD": 40533, "EMR": 32604, "UNP": 100885,
    "NSC": 702165, "F": 37996, "GM": 1467858, "MO": 764180, "PM": 1413329, "CL": 21665, "MDLZ": 1103982, "SO": 92122,
    "EXC": 1109357, "ACN": 1467373,
}
# las de la lista que hoy tienen perpetuo en Hyperliquid (dex xyz, API del 25-12-2026)
HL = {"NVDA", "GOOGL", "META", "MU", "AAPL", "TSLA", "INTC", "AMZN", "AMD", "MSFT", "ORCL", "AVGO", "WDC", "LLY",
      "NFLX", "QCOM", "IBM", "LRCX", "AMAT", "COST", "EBAY", "GLW", "CVX", "ACN"}

# las otras empresas de EE. UU. con perpetuo en Hyperliquid (dex xyz, API del 26-12-2026), para resultados-empresas-nuevas
NEW = {
    "AAOI": 1158114, "APP": 1751008, "BB": 1070235, "BE": 1664703, "BIRD": 1653909, "BMNR": 1829311, "BX": 1393818,
    "COHR": 820318, "COIN": 1679788, "CRCL": 1876042, "CRWD": 1535527, "CRWV": 1769628, "DELL": 1571996, "DKNG": 1883685,
    "GEV": 1996810, "GME": 1326380, "HIMS": 1773751, "HOOD": 1783879, "ICE": 1571949, "IREN": 1878848, "LITE": 1633978,
    "MELI": 1099590, "MRNA": 1682852, "MRVL": 1835632, "MSTR": 1050446, "NET": 1477333, "NOW": 1373715, "PANW": 1327567,
    "PLTR": 1321655, "RAMP": 733269, "RBLX": 1315098, "RDDT": 1713445, "RIVN": 1874178, "RKLB": 1819994, "SMCI": 1375365,
    "SNDK": 2023554, "SNOW": 1640147, "STX": 1137789, "TTWO": 946581, "TWST": 1581280, "U": 1810806, "USAR": 1970622,
    "WULF": 1083301, "ZM": 1585521,
}
if os.environ.get("EMPRESAS") == "nuevas":
    CIK, HL = NEW, set(NEW)


def sec(path: str) -> dict:
    req = urllib.request.Request(f"https://data.sec.gov/submissions/{path}", headers={"User-Agent": "research-client/1.0"})
    for i in range(4):
        try:
            time.sleep(0.4)  # 3 hilos: < 8 peticiones por segundo (la SEC permite 10)
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 ** i)
    raise RuntimeError(f"{path}: {err}")


def filings(sym: str) -> tuple[bool, list[str]]:
    d = sec(f"CIK{CIK[sym]:010d}.json")
    out = []
    for f in [d["filings"]["recent"]] + [sec(x["name"]) for x in d["filings"]["files"] if x["filingTo"] >= "2004-08"]:
        out += [t for t, form, it in zip(f["acceptanceDateTime"], f["form"], f["items"]) if form == "8-K" and "2.02" in it]
    return sym in d["tickers"], sorted(out)


def download(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)

    def ev(s):
        try:
            return s, filings(s)
        except RuntimeError as e:
            return s, (False, [str(e)])

    with ThreadPoolExecutor(3) as sx, ThreadPoolExecutor(4) as yx:
        evs = sx.map(ev, CIK)
        px = yx.map(lambda s: (s, yahoo(s)["close"]), ["SPY", *CIK])
        evs, px = dict(evs), dict(px)
    bad = [s for s, (ok, _) in evs.items() if not ok]
    print("descartadas (el CIK no coincide con el símbolo o falla):", bad)
    (folder / "eventos.json").write_text(json.dumps({s: t for s, (ok, t) in evs.items() if ok}))
    pd.DataFrame(px).to_pickle(folder / "cierres.pkl")


def tcl(x: pd.Series, week: pd.Series) -> float:
    """t de la media con errores agrupados por semana (los resultados salen todos a la vez)."""
    e = (x - x.mean()).groupby(week).sum()
    g = len(e)
    return float(x.mean() / (np.sqrt((e ** 2).sum() * g / (g - 1)) / len(x))) if g > 2 else float("nan")


def cases(folder: Path) -> pd.DataFrame:
    evs = json.loads((folder / "eventos.json").read_text())
    px = pd.read_pickle(folder / "cierres.pkl")
    spy = px["SPY"].dropna()
    rows = []
    for s, times in evs.items():
        c = px[s].reindex(spy.index).dropna()
        m = spy.reindex(c.index)
        cv, mv, idx = c.to_numpy(), m.to_numpy(), c.index
        n = len(cv)

        def rel(i, j):
            return cv[j] / cv[i] - mv[j] / mv[i]

        ks, last = [], None
        for t in times:
            ny = pd.Timestamp(t).tz_convert("America/New_York")
            day = ny.tz_localize(None).normalize()
            if last is not None and (day - last).days < MIN_GAP:
                continue
            last = day
            # k = último cierre anterior al anuncio
            k = idx.searchsorted(day, side="right" if ny.hour >= 16 else "left") - 1
            if k < PRE or k + 1 >= n or (idx[k + 1] - idx[k]).days > 6:
                continue
            ks.append(k)
        near = np.zeros(n, bool)
        for k in ks:
            near[max(0, k - PRE):k + POST + 2] = True
        half = idx >= SPLIT
        ctl = {}
        for name, h in (("A", PRE), ("B", 1), ("C", POST)):
            r = np.full(n, np.nan)
            r[:n - h] = cv[h:] / cv[:-h] - mv[h:] / mv[:-h]
            # control: ventanas de igual duración que empiezan en días sin anuncio cerca (para C basta el inicio)
            free = ~near
            ctl[name] = {b: np.nanmean(r[free & (half == b)]) if (free & (half == b)).sum() > 60 else np.nan for b in (False, True)}
        for k in ks:
            d, b = idx[k], bool(idx[k] >= SPLIT)
            rows.append(("A", s, d, 1, rel(k - PRE, k), ctl["A"][b]))
            react = rel(k, k + 1)
            rows.append(("B", s, d, 1, react, ctl["B"][b]))
            if abs(react) >= JUMP and k + 1 + POST < n:
                sg = int(np.sign(react))
                rows.append(("C", s, d, sg, sg * rel(k + 1, k + 1 + POST), sg * ctl["C"][b]))
    df = pd.DataFrame(rows, columns=["idea", "sym", "d", "lado", "r", "ctl"]).dropna()
    df["w"] = df.d.dt.to_period("W").astype(str)
    return df


def line(name: str, x: pd.DataFrame) -> None:
    n1, n2 = x.r - COST, x.r - 2 * COST
    ex = x.r - x.ctl
    cut = n1.sort_values(ascending=False).iloc[max(1, len(x) // 100):] if len(x) else n1
    print(f"{name:26s} n={len(x):5d} bruto {x.r.mean()*100:+.3f} neto×1 {n1.mean()*100:+.3f} (t {tcl(n1, x.w):+.2f}) "
          f"×2 {n2.mean()*100:+.3f} mediana {n1.median()*100:+.3f} gana {(n1 > 0).mean()*100:.0f}% "
          f"sin 1% mejor {cut.mean()*100:+.3f} | sobre control {ex.mean()*100:+.3f} (t {tcl(ex, x.w):+.2f})")


def test(folder: Path, since: str = "2004-01-01") -> None:
    df = cases(folder)
    df = df[df.d >= since]
    split = df[df.idea == "A"].d.median() if CIK is NEW else SPLIT
    print("empresas", df.sym.nunique(), "· de", df.d.min().date(), "a", df.d.max().date())
    b = df[df.idea == "B"]
    print(f"calibración: movimiento medio del día del anuncio {b.r.abs().mean()*100:.2f} %")
    for i in "ABC":
        x = df[df.idea == i]
        print("---", i)
        line("todo", x)
        line(f"mitad 1 (< {split.date()})", x[x.d < split])
        line(f"mitad 2 (>= {split.date()})", x[x.d >= split])
        line("desde 2024", x[x.d >= RECENT])
        line("con perp. en HL, 2016-", x[(x.d >= SPLIT) & x.sym.isin(HL)])
        if i == "C":
            line("largos", x[x.lado > 0])
            line("cortos", x[x.lado < 0])


if __name__ == "__main__":
    folder = Path(sys.argv[2])
    download(folder) if sys.argv[1] == "bajar" else test(folder, *sys.argv[3:4])
