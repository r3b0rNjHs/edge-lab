"""¿Paga cobrar el funding de una acción cubriéndola con la misma acción en otro exchange? (ideas funding-acciones-misma y -kraken)

Uso:  python research/funding_acciones_misma.py bajar     (precios, funding y medio spread a la caché; se puede cortar y seguir)
      python research/funding_acciones_misma.py           (la prueba; regla en research/ideas.json, fijada el 30-12-2026)
      python research/funding_acciones_misma.py desde 2027-01-05    (solo semanas nuevas, hasta el último martes: idea funding-acciones-kraken-nuevas;
                                                         antes, borrar data/research_cache/funding_misma y volver a bajar)

Cada lunes al cierre de la vela diaria (martes 00:00 UTC): si la diferencia de funding de los 7 días anteriores entre Hyperliquid y el otro
sitio (X-Perps de OKX Europe o perpetuos de Kraken) pasa del coste de entrar y salir, 1 $ vendido donde más se paga y 1 $ comprado donde
menos. Se cierra cuando esa diferencia baja de cero o a las 4 semanas.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from flujos_obligados import tstat
from funding_acciones_cesta import JUMP, LISTED, MIN_DAYS, MIN_USD, STOCKS
from hl_acciones_spread import post

CACHE = Path("data/research_cache/funding_misma")
LAST = pd.Timestamp("2026-12-29")                      # martes 00:00 UTC: cierre del lunes 28-12
START = {"okx": pd.Timestamp("2026-09-29"), "kraken": pd.Timestamp("2026-02-17")}    # primera decisión con 7 días de funding
OKX_NAME = {"SMSN": "SAMSUNG", "SKHX": "SKHYNIX"}
TAKER = 0.0005
EXPECTED = {"okx": 21, "kraken": 168, "hl": 168}       # cobros en 7 días


def get(url: str):
    for i in range(6):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))
        except Exception:  # noqa: BLE001 - límite de peticiones o corte: esperar y repetir
            if i == 5:
                raise
            time.sleep(1.5 * 2 ** i)


def save(name: str, make) -> None:
    f = CACHE / f"{name}.json"
    if not f.exists():
        f.write_text(json.dumps(make()))


def load(name: str):
    return json.loads((CACHE / f"{name}.json").read_text())


def half(bid: float, ask: float) -> float:
    return (ask / bid - 1) / 2


def okx_symbols() -> dict[str, str]:
    ids = {i["instId"].split("-")[0]: i["instId"] for i in get("https://eea.okx.com/api/v5/public/instruments?instType=FUTURES")["data"]
           if "XPERP" in i["instId"]}
    return {s: ids[OKX_NAME.get(s, s)] for s in STOCKS if OKX_NAME.get(s, s) in ids}


def kraken_symbols() -> dict[str, str]:
    live = {i["symbol"] for i in get("https://futures.kraken.com/derivatives/api/v3/instruments")["instruments"] if i.get("tradeable")}
    out = {}
    for s in STOCKS:
        for sym in (f"PF_{s}XUSD", f"PF_{OKX_NAME.get(s, s)}USD"):
            if sym in live:
                out[s] = sym
                break
    return out


def okx_candles(inst: str) -> list:
    rows, after = [], ""
    while True:
        d = get(f"https://eea.okx.com/api/v5/market/history-candles?instId={inst}&bar=1Dutc&limit=100{after}")["data"]
        rows += [(int(x[0]), float(x[4])) for x in d if x[8] == "1"]
        if len(d) < 100:
            return sorted(rows)
        after = f"&after={d[-1][0]}"
        time.sleep(.15)


def okx_funding(inst: str) -> list:
    rows, after = [], ""
    while True:
        d = get(f"https://eea.okx.com/api/v5/public/funding-rate-history?instId={inst}&limit=400{after}")["data"]
        rows += [(int(x["fundingTime"]), float(x["realizedRate"])) for x in d]
        if not d:
            return sorted(rows)
        after = f"&after={d[-1]['fundingTime']}"
        time.sleep(.25)


def okx_half(inst: str) -> float:
    v = []
    for _ in range(3):
        t = get(f"https://eea.okx.com/api/v5/market/ticker?instId={inst}")["data"][0]
        v.append(half(float(t["bidPx"]), float(t["askPx"])))
        time.sleep(2)
    return float(np.median(v))


def kraken_candles(sym: str) -> list:
    d = get(f"https://futures.kraken.com/api/charts/v1/trade/{sym}/1d?from=1769904000")["candles"]
    return [(x["time"], float(x["close"])) for x in d]


def kraken_funding(sym: str) -> list:
    d = get(f"https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol={sym}")["rates"]
    return [(int(pd.Timestamp(x["timestamp"]).timestamp() * 1000), float(x["relativeFundingRate"])) for x in d]


def hl_funding(s: str, start: pd.Timestamp) -> list:
    t, rows = int(start.timestamp() * 1000), []
    while True:
        h = post({"type": "fundingHistory", "coin": f"xyz:{s}", "startTime": t})
        rows += [(x["time"], float(x["fundingRate"])) for x in h]
        if len(h) < 500:
            return rows
        t = h[-1]["time"] + 1
        time.sleep(1.2)


def hl_half(s: str) -> float:
    v = []
    for _ in range(3):
        lv = post({"type": "l2Book", "coin": f"xyz:{s}"})["levels"]
        if lv[0] and lv[1]:
            v.append(half(float(lv[0][0]["px"]), float(lv[1][0]["px"])))
        time.sleep(.3)
    return float(np.median(v)) if v else 1.0


def hl_candles(s: str) -> list:
    k = post({"type": "candleSnapshot", "req": {"coin": f"xyz:{s}", "interval": "1d", "startTime": 1754000000000, "endTime": int(time.time() * 1000)}})
    time.sleep(.6)
    return [(x["t"], float(x["c"]), float(x["v"])) for x in k]


def bajar() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    save("okx_syms", okx_symbols)
    save("kraken_syms", kraken_symbols)
    save("meta", lambda: post({"type": "meta", "dex": "xyz"}))
    okx, kr = load("okx_syms"), load("kraken_syms")
    live = {u["name"][4:] for u in load("meta")["universe"]}

    def side_okx() -> None:
        for s, i in okx.items():
            save(f"okx_c_{s}", lambda: okx_candles(i))
            save(f"okx_f_{s}", lambda: okx_funding(i))
        with ThreadPoolExecutor(8) as p:
            v = list(p.map(okx_half, okx.values()))
        save("okx_half", lambda: dict(zip(okx, v)))

    def side_kraken() -> None:
        for s, i in kr.items():
            save(f"kraken_c_{s}", lambda: kraken_candles(i))
            save(f"kraken_f_{s}", lambda: kraken_funding(i))
        t = [{x["symbol"]: x for x in get("https://futures.kraken.com/derivatives/api/v3/tickers")["tickers"] if "symbol" in x} for _ in range(3) if not time.sleep(3)]
        save("kraken_half", lambda: {s: float(np.median([half(q[i]["bid"], q[i]["ask"]) for q in t])) for s, i in kr.items()})

    def side_hl() -> None:
        names = [s for s in {**okx, **kr} if s in live]
        for s in names:
            save(f"hl_c_{s}", lambda: hl_candles(s))
        ok = [s for s in names if len(load(f"hl_c_{s}")) >= MIN_DAYS and max(pd.Series([c * v for _, c, v in load(f"hl_c_{s}")]).rolling(30, min_periods=1).mean()) >= MIN_USD]
        print("Hyperliquid:", len(names), "acciones,", len(ok), "con volumen alguna vez", flush=True)
        save("hl_half", lambda: {s: hl_half(s) for s in ok})
        for n, s in enumerate(ok):
            first = pd.Timestamp("2026-02-08") if s in kr else pd.Timestamp("2026-09-21")
            if s in kr:
                first = max(first, pd.to_datetime(load(f"kraken_c_{s}")[0][0], unit="ms")) if (CACHE / f"kraken_c_{s}.json").exists() else first
                first = min(first, pd.Timestamp("2026-09-21")) if s in okx else first
            save(f"hl_f_{s}", lambda: hl_funding(s, first))
            print(n + 1, len(ok), s, flush=True)

    with ThreadPoolExecutor(3) as p:
        for f in [p.submit(x) for x in (side_kraken, side_okx, side_hl)]:
            f.result()
    print("bajado")


def series(name: str, day: bool = False) -> pd.Series:
    r = load(name)
    i = pd.to_datetime([x[0] for x in r], unit="ms")
    s = pd.Series([x[1] for x in r], index=i.normalize() + pd.Timedelta(days=1) if day else i.round("h"), dtype=float)   # vela → su cierre (00:00 UTC)
    return s[~s.index.duplicated(keep="last")].sort_index()


def legs(place: str) -> tuple[list[dict], list[str]]:
    """Por acción con pareja: precios y funding de las dos patas, coste de entrar y salir y días en que entra por volumen."""
    growth = {u["name"][4:]: u.get("growthMode") == "enabled" for u in load("meta")["universe"]}
    hh, ho, out, notes = load("hl_half"), load(f"{place}_half"), [], []
    for s in load(f"{place}_syms"):
        if s not in hh:
            continue
        a, b = series(f"hl_c_{s}", True), series(f"{place}_c_{s}", True)
        raw = load(f"hl_c_{s}")
        usd = pd.Series([c * v for _, c, v in raw], index=pd.to_datetime([x[0] for x in raw], unit="ms").normalize() + pd.Timedelta(days=1))
        px = pd.concat([a, b], axis=1, keys=["hl", "o"], sort=True).dropna()
        if len(px) < 8:
            notes.append(f"{s}: sin historia")
            continue
        q = np.log(px.hl / px.o)
        jumps = q.diff().abs() > np.log(1 + JUMP)                     # cambio de escala en una pata: nivel nuevo
        noise = float((q - q.groupby(jumps.cumsum()).transform("median")).std())
        if noise > .02:
            notes.append(f"{s}: cociente inestable ({noise:.1%})")
            continue
        out.append({"s": s, "px": px, "usd": usd, "fh": series(f"hl_f_{s}"), "fo": series(f"{place}_f_{s}"), "noise": noise,
                    "cost": 2 * (hh[s] + (0.00009 if growth[s] else 0.0009) + ho[s] + TAKER)})
    return out, notes


def between(f: pd.Series, a: pd.Timestamp, b: pd.Timestamp) -> pd.Series:
    return f[(f.index > a) & (f.index <= b)]


def simulate(place: str) -> tuple[pd.DataFrame, list[dict], list[str], pd.DataFrame]:
    days = pd.date_range(START[place], LAST, freq="7D")
    L, notes = legs(place)
    rows, ops, seen = [], [], []
    for x in L:
        op = None
        for d in days:
            a = d - pd.Timedelta(days=7)
            h7, o7 = between(x["fh"], a, d), between(x["fo"], a, d)
            full = len(h7) >= .85 * EXPECTED["hl"] and len(o7) >= .85 * EXPECTED[place]
            diff = float(h7.sum() - o7.sum()) if full else np.nan
            if op:                                                  # la semana que acaba en d
                p = x["px"].loc[a:d]
                if a in p.index and d in p.index and not (p.pct_change().abs() > JUMP).any().any():
                    ret = op["side"] * -(p.hl.iloc[-1] / p.hl.iloc[0] - p.o.iloc[-1] / p.o.iloc[0])
                    fnd = op["side"] * diff if full else 0.0
                    r = {"d": d, "s": x["s"], "precio": ret, "fund": fnd, "coste": 0.0, "op": len(ops)}
                    rows.append(r)
                    op["neto"] += ret + fnd
                    op["sem"] += 1
                else:
                    notes.append(f"{x['s']} {d:%d-%m}: salto o precio que falta, semana fuera")
                if not full or op["side"] * diff < 0 or op["sem"] >= 4 or (d - op["d"]).days >= 28 or d == days[-1]:
                    ops.append(op)
                    op = None
            vol = x["usd"].loc[:d]
            ok = full and d in x["px"].index and len(vol) >= MIN_DAYS and vol.tail(30).mean() >= MIN_USD and d >= pd.Timestamp(LISTED.get(x["s"], "2000-01-01"))
            if ok and d < days[-1]:
                seen.append((d, x["s"], diff, x["cost"]))
                if op is None and abs(diff) > x["cost"]:
                    op = {"s": x["s"], "d": d, "side": 1 if diff > 0 else -1, "neto": 0.0, "sem": 0, "coste": x["cost"]}
    r = pd.DataFrame(rows)
    for i, o in enumerate(ops):                                     # medio coste en la primera semana y medio en la última
        idx = r.index[r.op == i] if len(r) else []
        if len(idx):
            r.loc[idx[0], "coste"] += o["coste"] / 2
            r.loc[idx[-1], "coste"] += o["coste"] / 2
    return r, ops, notes, pd.DataFrame(seen, columns=["d", "s", "diff", "cost"])


def line(name: str, v: pd.Series) -> None:
    m = len(v) // 2
    print(f"  {name:18} media {v.mean():+.3%} · t {tstat(v):+.2f} · mitades {v[:m].mean():+.3%} / {v[m:].mean():+.3%} · positivas {(v > 0).mean():.0%} · peor {v.min():+.2%}")


def desde() -> None:
    global LAST
    today = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    LAST = today - pd.Timedelta(days=(today.day_of_week - 1) % 7)
    START.update({k: pd.Timestamp(sys.argv[2]) for k in START})
    main()


def main() -> None:
    for place, tmin in (("okx", 2.0), ("kraken", 2.0)):
        r, ops, notes, seen = simulate(place)
        print(f"\n=== Hyperliquid frente a {place} === {seen.d.nunique()} semanas · {seen.s.nunique()} acciones con volumen · coste de ida y vuelta mediano {seen.drop_duplicates('s').cost.median():.3%}")
        print("fuera:", notes or "nada")
        g = seen.groupby("s").agg(media=("diff", "mean"), semanas=("diff", "size"), pasa=("diff", lambda v: int((v.abs() > seen.loc[v.index, "cost"]).sum())), coste=("cost", "first"))
        print(f"diferencia semanal de funding (Hyperliquid − {place}): media {seen['diff'].mean():+.3%} · |mediana| {seen['diff'].abs().median():.3%} · supera el coste {(seen['diff'].abs() > seen.cost).mean():.0%}")
        print(g.sort_values("media").to_string(float_format=lambda v: f"{v:+.3%}"))
        if not len(r):
            print("ninguna pareja → NO PASA")
            continue
        r["n1"], r["n2"] = r.precio + r.fund - r.coste, r.precio + r.fund - 2 * r.coste
        w = r.groupby("d")[["precio", "fund", "coste", "n1", "n2"]].mean()
        print(f"{len(ops)} parejas-operación en {len({o['s'] for o in ops})} acciones · {len(w)} semanas con parejas · {r.groupby('d').size().mean():.1f} a la vez")
        print("Por semana y 1 $ por pata:")
        for k, c in (("precio", w.precio), ("funding", w.fund), ("coste", -w.coste), ("NETO ×1", w.n1), ("NETO ×2", w.n2)):
            line(k, c)
        net = pd.Series([o["neto"] - o["coste"] for o in ops])
        line("por operación", net)
        by = r.groupby("s").n1.sum().sort_values()
        top = by.index[-1]
        rest = r[r.s != top].groupby("d").n1.mean()
        print("por acción (suma):", ", ".join(f"{s} {v:+.2%}" for s, v in by.items()))
        m = len(w) // 2
        checks = {"≥ 30 operaciones": len(ops) >= 30, "≥ 10 acciones": len({o["s"] for o in ops}) >= 10, "mitades ×1": min(w.n1[:m].mean(), w.n1[m:].mean()) > 0,
                  "mitades ×2": min(w.n2[:m].mean(), w.n2[m:].mean()) > 0, "t ≥ 2": tstat(w.n1) >= tmin, f"sin {top}": rest.mean() > 0}
        print(f"sin {top}: {rest.mean():+.3%}\nfalla: {', '.join(k for k, v in checks.items() if not v) or 'nada'} → {'PASA' if all(checks.values()) else 'NO PASA'}")


if __name__ == "__main__":
    {"bajar": bajar, "desde": desde}.get((sys.argv[1:] or [""])[0], main)()
