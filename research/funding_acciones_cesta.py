"""¿Paga ponerse del lado que cobra el funding en acciones normales de Hyperliquid? (ideas funding-acciones-cesta y dividendo-perpetuo)

Uso:  python research/funding_acciones_cesta.py velas        (velas diarias de xyz: a la caché; ~5 min por el límite de la API)
      python research/funding_acciones_cesta.py contar       (solo volumen y fechas: semanas, acciones por semana y dividendos; sin precios)
      python research/funding_acciones_cesta.py funding      (funding horario de las acciones que entran alguna semana; se puede cortar y seguir)
      python research/funding_acciones_cesta.py spreads      (medio spread, con la bolsa abierta)
      python research/funding_acciones_cesta.py              (la prueba; regla en research/ideas.json, fijada el 29-12-2026)

Cada lunes al cierre de la vela diaria (martes 00:00 UTC, tras el cierre de Nueva York) y hasta el lunes siguiente: 1 $ repartido entre el quinto
de acciones con el funding más bajo de los 7 días anteriores (compradas) y 1 $ entre el quinto con el más alto (vendidas).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from flujos_obligados import tstat
from hl_acciones_spread import post

CACHE = Path("data/research_cache/funding_acciones")
END = pd.Timestamp("2026-12-29")                       # última salida: cierre del lunes 28-12
MIN_USD, MIN_DAYS, MIN_N, JUMP = 5e6, 60, 10, 0.4
# Empresas que cotizan en una bolsa (sin ETF, índices, materias primas, divisas ni empresas sin salir a bolsa). Lista cerrada antes de mirar precios.
STOCKS = """SKHX SKHY SMSN MU NVDA GOOGL SNDK IREN AAPL CRCL INTC USAR NBIS TSLA META MINIMAX CRWV COIN AMD PURRDAT KIOXIA ZHIPU MRNA AMZN PLTR
MSTR NET MSFT TSM BE HIMS HOOD MRVL WDC AAOI RKLB GIGADEV AVGO ASML ORCL BB DELL HYUNDAI LITE CRWD PANW TWST BABA ARM GME NFLX SHAZ LLY BMNR GEV
TTWO RBLX AMAT IBM SOFTBANK QCOM COST U RIVN LRCX BIRD DKNG BX NOK NOW UMC RDDT GLW COHR SMCI CVX ZM EBAY APP SNOW ADVANTEST RELIANCE WULF TENCENT
ICE IBIDEN STX MELI ACN AMEC CAMBRICON NU SNAP CATL INNOLIGHT SPCX ANT CBRS QNT""".split()
LISTED = {"SPCX": "2026-06-12", "ANT": "2026-11-19", "CBRS": "2026-05-14", "QNT": "2026-06-04", "SKHY": "2026-07-10"}   # salida a bolsa (Yahoo)


def velas() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    out = {}
    meta = post({"type": "meta", "dex": "xyz"})
    for u in meta["universe"]:
        k = post({"type": "candleSnapshot", "req": {"coin": u["name"], "interval": "1d", "startTime": 1754000000000, "endTime": int(time.time() * 1000)}})
        out[u["name"][4:]] = [(x["t"], float(x["c"]), float(x["v"])) for x in k]
        time.sleep(1.2)
    (CACHE / "meta.json").write_text(json.dumps(meta))
    (CACHE / "velas.json").write_text(json.dumps(out))


def panel() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Precio de cierre y dólares negociados por día (índice: el día UTC de la vela)."""
    raw = json.loads((CACHE / "velas.json").read_text())
    px, usd = {}, {}
    for s, k in raw.items():
        if k:
            i = pd.to_datetime([x[0] for x in k], unit="ms")
            px[s] = pd.Series([x[1] for x in k], index=i)
            usd[s] = pd.Series([x[1] * x[2] for x in k], index=i)
    return pd.DataFrame(px).sort_index(), pd.DataFrame(usd).sort_index()


def weeks(px: pd.DataFrame, usd: pd.DataFrame) -> list[tuple[pd.Timestamp, list[str]]]:
    """Cada lunes, las acciones que entran: ≥ 60 días de velas, ≥ 5 M$ de media al día en los 30 anteriores y ya en bolsa."""
    out = []
    for d in px.index[px.index.day_of_week == 0]:
        if d + pd.Timedelta(days=7) >= END:
            continue
        past = usd.loc[:d]
        names = [s for s in STOCKS if s in px and past[s].notna().sum() >= MIN_DAYS and pd.notna(px.at[d, s])
                 and past[s].tail(30).mean() >= MIN_USD and d >= pd.Timestamp(LISTED.get(s, "2000-01-01"))]
        if len(names) >= MIN_N:
            out.append((d, names))
    return out


def contar() -> None:
    w = weeks(*panel())
    print(f"{len(w)} semanas ({w[0][0]:%Y-%m-%d} → {w[-1][0]:%Y-%m-%d}) · acciones por semana: {min(len(n) for _, n in w)}-{max(len(n) for _, n in w)}, "
          f"mediana {np.median([len(n) for _, n in w]):.0f}")
    print("acciones que entran alguna vez:", len({s for _, n in w for s in n}))


def funding() -> None:
    w = weeks(*panel())
    first = {}
    for d, n in w:
        for s in n:
            first.setdefault(s, d)
    for i, (s, d) in enumerate(first.items()):
        f = CACHE / f"f_{s}.json"
        if f.exists():
            continue
        t, rows = int((d - pd.Timedelta(days=8)).timestamp() * 1000), []
        while True:
            h = post({"type": "fundingHistory", "coin": f"xyz:{s}", "startTime": t})
            rows += [(x["time"], float(x["fundingRate"])) for x in h]
            if len(h) < 500:
                break
            t = h[-1]["time"] + 1
            time.sleep(2.2)
        f.write_text(json.dumps(rows))
        print(i + 1, len(first), s, len(rows), flush=True)


def spreads() -> None:
    names = sorted({s for _, n in weeks(*panel()) for s in n})
    half = {s: [] for s in names}
    for _ in range(3):
        for s in names:
            lv = post({"type": "l2Book", "coin": f"xyz:{s}"})["levels"]
            if lv[0] and lv[1]:
                half[s].append((float(lv[1][0]["px"]) / float(lv[0][0]["px"]) - 1) / 2)
    (CACHE / "medio_spread.json").write_text(json.dumps({s: float(np.median(v)) for s, v in half.items() if v}))


def summary(name: str, n: pd.Series) -> None:
    m = len(n) // 2
    print(f"  {name:32} media {n.mean():+.3%} · t {tstat(n):+.2f} · mediana {n.median():+.3%} · semanas en positivo {(n > 0).mean():.0%} · mitades "
          f"{n[:m].mean():+.3%} / {n[m:].mean():+.3%} · peor {n.min():+.1%}")


def main() -> None:
    px, usd = panel()
    half = json.loads((CACHE / "medio_spread.json").read_text())
    growth = {u["name"][4:]: u.get("growthMode") == "enabled" for u in json.loads((CACHE / "meta.json").read_text())["universe"]}
    cost = {s: h + (0.00009 if growth[s] else 0.0009) for s, h in half.items()}
    fund = {}
    for f in CACHE.glob("f_*.json"):
        r = json.loads(f.read_text())
        fund[f.stem[2:]] = pd.Series([x[1] for x in r], index=pd.to_datetime([x[0] for x in r], unit="ms").floor("h")).groupby(level=0).last()
    fund = pd.DataFrame(fund).sort_index()
    rows, prev, picks, skipped = [], {}, [], []
    for d, names in weeks(px, usd):
        a, b = d + pd.Timedelta(days=1), d + pd.Timedelta(days=8)                   # 00:00 UTC del martes, y una semana después
        path = px.loc[d:d + pd.Timedelta(days=7)]
        ok = []
        for s in names:
            p, f7 = path[s], fund[s][(fund.index > a - pd.Timedelta(days=7)) & (fund.index <= a)].dropna()
            if p.isna().any() or len(p) < 8 or len(f7) < 160:
                continue
            if (p.pct_change().abs() > JUMP).any():
                skipped.append((f"{d:%m-%d}", s))
                continue
            ok.append((f7.sum(), s))
        if len(ok) < MIN_N:
            continue
        ok.sort()
        k = max(2, round(len(ok) / 5))
        pos = {**{s: 1 / k for _, s in ok[:k]}, **{s: -1 / k for _, s in ok[-k:]}}
        ret, fnd, end = 0.0, 0.0, {}
        for s, q in pos.items():
            rel = path[s] / path[s].iloc[0]
            h = fund[s][(fund.index > a) & (fund.index <= b)].dropna()
            fnd -= q * float((h * rel.reindex((h.index - pd.Timedelta(hours=1)).normalize() - pd.Timedelta(days=1)).to_numpy()).sum())
            ret += q * (rel.iloc[-1] - 1)
            end[s] = q * rel.iloc[-1]
        c = sum(abs(pos.get(s, 0) - prev.get(s, 0)) * cost[s] for s in set(pos) | set(prev))
        prev = end
        rows.append((d, ret, fnd, c, np.mean([path[s].iloc[-1] / path[s].iloc[0] - 1 for _, s in ok]), len(ok), sum(f for f, _ in ok[-k:]) / k, sum(f for f, _ in ok[:k]) / k))
        picks += [(d, s, "largo" if q > 0 else "corto", q * (path[s].iloc[-1] / path[s].iloc[0] - 1)) for s, q in pos.items()]
    r = pd.DataFrame(rows, columns=["d", "precio", "fund", "coste", "mercado", "n", "f_alto", "f_bajo"]).set_index("d")
    n1, n2 = r.precio + r.fund - r.coste, r.precio + r.fund - 2 * r.coste
    beta = np.cov(n1, r.mercado)[0, 1] / r.mercado.var()
    alpha = n1 - beta * r.mercado
    m = len(r) // 2
    trim = n1.sort_values().iloc[:-max(1, int(np.ceil(len(n1) * .02)))]
    print(f"{len(r)} semanas ({r.index[0]:%Y-%m-%d} → {r.index[-1]:%Y-%m-%d}) · {r.n.min()}-{r.n.max()} acciones · saltos quitados: {skipped or 'ninguno'}")
    print(f"funding de 7 días de los vendidos {r.f_alto.mean():+.3%} · de los comprados {r.f_bajo.mean():+.3%}\nPor semana y 1 $ por lado:")
    for name, x in (("precio", r.precio), ("funding cobrado", r.fund), ("coste (en negativo)", -r.coste), ("NETO ×1", n1), ("NETO ×2", n2), (f"neto sin mercado (beta {beta:+.2f})", alpha)):
        summary(name, x)
    print(f"  sin la mejor semana de cada 50: {trim.mean():+.3%}")
    checks = {"≥ 40 semanas": len(r) >= 40, "t ≥ 2": tstat(n1) >= 2, "mitades ×1": min(n1[:m].mean(), n1[m:].mean()) > 0, "mitades ×2": min(n2[:m].mean(), n2[m:].mean()) > 0,
              "sin el 2 % mejor": trim.mean() > 0, "sin mercado, mitades": min(alpha[:m].mean(), alpha[m:].mean()) > 0}
    print(f"falla: {', '.join(k for k, v in checks.items() if not v) or 'nada'} → {'PASA' if all(checks.values()) else 'NO PASA'}")
    p = pd.DataFrame(picks, columns=["d", "s", "lado", "aporta"])
    g = p.groupby(["s", "lado"]).aporta.agg(["sum", "count"]).sort_values("sum")
    print("lo que más resta y más suma (precio):", [f"{i[0]} {i[1]} {v['sum']:+.1%} ({v['count']:.0f} sem.)" for i, v in pd.concat([g.head(5), g.tail(5)]).iterrows()])


if __name__ == "__main__":
    {"velas": velas, "contar": contar, "funding": funding, "spreads": spreads}.get((sys.argv[1:] or [""])[0], main)()
