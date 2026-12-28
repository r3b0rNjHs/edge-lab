"""Monedas que Binance retira del contado o de sus perpetuos (ideas retirada-contado-corto y retirada-perpetuo-cierre).

Uso:  python research/retiradas_binance.py [--cache carpeta] [--sucesos]

Regla en research/ideas.json, fijada el 27-12-2026 (tarde) antes de bajar precios. Avisos con su hora: lista pública de
anuncios de Binance. Precio: perpetuo de Bybit (operaciones), porque en Binance tras el aviso solo se puede reducir.
Entrada 60 min después del aviso, cubierto con BTC, 26 pb en total, funding de Binance como sustituto del de Bybit.
A) contado: corto 72 h, con control de caídas parecidas. B) perpetuo: hasta la liquidación; el lado, elegido en la 1.ª mitad.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import httpx
import numpy as np
import pandas as pd
from externos import BYBIT, CACHE, KCOLS, _cached, _csv_from_zip, binance_funding, binance_klines

CMS = "https://www.binance.com/bapi/composite/v1/public/cms/article"
COST, H, MINS = 0.0026, pd.Timedelta(hours=1), (1, 2, 5, 15, 60)
START = pd.Timestamp("2022-01-01", tz="UTC")


def articles(cache: Path) -> list[dict]:
    """Avisos de la sección Delisting de Binance (id, code, title, releaseDate en ms)."""
    f = cache / "binance_delisting.json"
    if f.exists():
        return json.loads(f.read_text())
    out, p = [], 1
    while True:
        r = httpx.get(f"{CMS}/list/query", params=dict(type=1, catalogId=161, pageNo=p, pageSize=50), timeout=30)
        cats = (r.json().get("data") or {}).get("catalogs") or []
        if not cats or not cats[0]["articles"]:
            break
        out += cats[0]["articles"]
        p += 1
        time.sleep(0.5)
    cache.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out))
    return out


def body(code: str, cache: Path) -> str:
    def txt(o) -> str:
        if isinstance(o, dict):
            return (o.get("text", "") if o.get("node") == "text" else "") + " ".join(txt(c) for c in o.get("child") or [])
        return " ".join(map(txt, o)) if isinstance(o, list) else ""

    data = _cached(f"{CMS}/detail/query?articleCode={code}", cache)
    return re.sub(r"\s+", " ", txt(json.loads(json.loads(data)["data"]["body"])).replace("&nbsp;", " "))


def spot_events(arts: list[dict]) -> pd.DataFrame:
    rows = []
    for a in arts:
        m = re.search(r"Will Delist (.+?) on \d{4}-\d\d-\d\d", a["title"])
        if m and a["title"].startswith("Binance") and not re.search("margin|futures|perpetual|contract|loan|option", a["title"], re.I):
            for c in re.split(r",\s*|\s+and\s+", m.group(1)):
                rows.append((pd.Timestamp(a["releaseDate"], unit="ms", tz="UTC"), c.strip()))
    return pd.DataFrame(rows, columns=["t", "coin"]).query("t >= @START").sort_values("t").reset_index(drop=True)


def perp_events(arts: list[dict], cache: Path) -> pd.DataFrame:
    rows = []
    for a in arts:
        if not re.search(r"futures|perpetual", a["title"], re.I) or not re.search("delist|suspend", a["title"], re.I) or "ostponed" in a["title"]:
            continue
        t, b = pd.Timestamp(a["releaseDate"], unit="ms", tz="UTC"), body(a["code"], cache)
        b = re.split(r"The contract\(s\) will be delisted|Please Note|Users are advised|Users are strongly", b)[0]
        # formato nuevo: «fecha (UTC): USDⓈ-M X e Y»; formato antiguo: «… X … at fecha (UTC)»
        dates = [(m.start(), m.end(), m.group(1)) for m in re.finditer(r"(\d{4}-\d\d-\d\d \d\d:\d\d)(?: ?[AP]M)? ?\(UTC\)", b)]
        for m in re.finditer(r"\b(\d*[A-Z][A-Z0-9]*)USDT\b", b):
            after = [d for d in dates if d[0] >= m.end()]
            before = [d for d in dates if d[1] <= m.start()]
            colon = before and re.match(r"\s*:", b[before[-1][1]:])
            d = before[-1] if colon else (after[0] if after else (before[-1] if before else None))
            if d:
                rows.append((t, m.group(1), pd.Timestamp(d[2], tz="UTC")))
        # avisos de 2022: «… USDT-Margined BLZ Perpetual …» o «… AKRO and DODO USDT-Margined …», sin el sufijo USDT
        m = re.search(r"(?:Delist|Trading on) (?:USDT-Margined (\w+)|([\w ]+) USDT-Margined)", a["title"])
        if m and dates:
            names = [x for x in re.split(r" and ", m.group(1) or m.group(2)) if x.isupper() and not x.endswith("BUSD")]
            for i, c in enumerate(names):
                rows.append((t, c, pd.Timestamp(dates[min(i, len(dates) - 1)][2], tz="UTC")))
    ev = pd.DataFrame(rows, columns=["t", "coin", "fin"]).drop_duplicates(["t", "coin"])
    return ev[ev.t >= START].sort_values("t").reset_index(drop=True)


@lru_cache
def bybit_symbols(cache: Path) -> frozenset:
    return frozenset(re.findall(r'href="(\w+USDT)/"', _cached("https://public.bybit.com/trading/", cache).decode()))


def bybit_day(sym: str, day: str, cache: Path) -> pd.Series | None:
    """Último precio de cada segundo con operaciones. Guarda una copia pequeña: algunos días tienen decenas de millones de operaciones."""
    f = cache / f"slim_{sym}{day}.npz"
    if not f.exists():
        data = _cached(f"{BYBIT}/{sym}/{sym}{day}.csv.gz", cache)
        d = pd.read_csv(io.BytesIO(data), compression="gzip", usecols=["timestamp", "price"]) if data else pd.DataFrame({"timestamp": [], "price": []})
        d = d.assign(timestamp=np.floor(d.timestamp.astype(float))).sort_values("timestamp", kind="stable").drop_duplicates("timestamp", keep="last")
        np.savez(f, t=d.timestamp.to_numpy(float), p=d.price.to_numpy(float))
    z = np.load(f)
    return pd.Series(z["p"], index=pd.to_datetime(z["t"], unit="s", utc=True)) if len(z["t"]) else None


def bybit_window(coin: str, t0: pd.Timestamp, t1: pd.Timestamp, cache: Path) -> pd.Series | None:
    """Precio de las operaciones de Bybit entre dos horas (None si no hay perpetuo esos días)."""
    for sym in (x for x in (f"{coin}USDT", f"1000{coin}USDT", f"10000{coin}USDT") if x in bybit_symbols(cache)):
        parts = [bybit_day(sym, f"{d:%Y-%m-%d}", cache) for d in pd.date_range(t0.normalize(), t1.normalize())]
        parts = [p for p in parts if p is not None]
        if parts:
            s = pd.concat(parts).sort_index()
            s = s[(s.index >= t0) & (s.index <= t1)]
            s.attrs["sym"] = sym
            return s
    return None


def spot_price(coin: str, t: pd.Timestamp, cache: Path) -> tuple[pd.Timestamp, float] | None:
    """Último cierre horario del contado de Binance antes de t, con su hora: comprueba que el símbolo de Bybit es la misma moneda."""
    d = f"{t - H:%Y-%m-%d}"
    data = _cached(f"https://data.binance.vision/data/spot/daily/klines/{coin}USDT/1h/{coin}USDT-1h-{d}.zip", cache)
    if not data:
        return None
    k = _csv_from_zip(data).set_axis(KCOLS, axis=1)
    ts = pd.to_numeric(k.open_time)
    k.index = pd.to_datetime(ts.where(ts < 1e14, ts // 1000), unit="ms", utc=True)
    k = k[k.index <= t - H]
    return (k.index[-1] + H, float(k.close.iloc[-1])) if len(k) else None


def one(ev: dict, spot: bool, cache: Path) -> dict | None:
    t, coin = ev["t"], ev["coin"]
    entry = t + H
    exits = {"24h": entry + 24 * H, "fin": entry + 72 * H if spot else ev["fin"]}
    s = bybit_window(coin, t - 2 * H, max(exits.values()), cache)
    if s is None or not len(s[s.index >= entry]) or not len(s[s.index < t]):
        return None
    ref = spot_price(coin, t, cache) if spot else None
    pre = float(s[s.index < t].iloc[-1])
    mult = 1000 if "USDT" in s.attrs.get("sym", "") and s.attrs["sym"].startswith("1000") and not coin.startswith("1000") else 1
    same = s[s.index <= ref[0]] if ref else []
    if len(same) and abs(float(same.iloc[-1]) / (ref[1] * mult) - 1) > 0.05:
        return {**ev, "otra": True}
    e = s[s.index >= entry]
    p0, pm1 = float(e.iloc[0]), s[s.index <= t - H]
    out = {**ev, "otra": False, "caida": p0 / (float(pm1.iloc[-1]) if len(pm1) else pre) - 1, "tarde": e.index[0] - entry,
           "max": float(e.max()) / p0 - 1, "ultimo": s.index[-1], "ref": ref is not None}
    for m in MINS:
        out[f"m{m}"] = float(s[s.index <= t + pd.Timedelta(minutes=m)].iloc[-1]) / pre - 1
    for k, x in exits.items():
        w = s[(s.index >= entry) & (s.index <= x)]
        if len(w):
            out[k] = float(w.iloc[-1]) / p0 - 1
            f = binance_funding(f"{coin}USDT", f"{entry:%Y-%m-%d}", f"{x:%Y-%m-%d}", cache)
            f = f[(f.index > entry) & (f.index <= x)] if len(f) else f
            out["fund_" + k], out["n_fund_" + k] = float(f.rate.sum()), len(f)
            out["sal_" + k] = x
    return out


def tstat(x: pd.Series) -> float:
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 else float("nan")


def show(name: str, d: pd.DataFrame, col: str) -> dict:
    g = d.groupby("t")[col].mean()
    h = len(g) // 2
    m = [g.iloc[:h].mean(), g.iloc[h:].mean()]
    trim = d[col].sort_values().iloc[:-max(1, int(np.ceil(len(d) * 0.05)))]
    print(f"{name}: {len(d)} monedas en {len(g)} avisos · por aviso {g.mean():+.2%} (t {tstat(g):+.2f}) · mitades {m[0]:+.2%} / {m[1]:+.2%}"
          f" · mediana {d[col].median():+.2%} · aciertos {(d[col] > 0).mean():.0%} · sin el 5 % mejor {trim.mean():+.2%} · peor {d[col].min():+.1%}")
    return dict(n=len(g), media=g.mean(), t=tstat(g), m=m, med=d[col].median(), trim=trim.mean())


def btc_ret(btc: pd.Series, a: pd.Timestamp, b: pd.Timestamp) -> float:
    return float(btc.asof(b) / btc.asof(a) - 1)


def control(r: pd.Series, btc: pd.Series, cache: Path, horas: int, despues: bool) -> list[float]:
    """Corto cubierto de `horas` (sin costes ni funding) tras movimientos de 2 h parecidos de la misma moneda, lejos del aviso.
    Con `despues`, también en los 60 días siguientes (en B el perpetuo de Binance ya no existe)."""
    k = binance_klines(f"{r.coin}USDT", "1h", f"{r.t - pd.Timedelta(days=365):%Y-%m-%d}",
                       f"{r.t + pd.Timedelta(days=60 if despues else 0):%Y-%m-%d}", cache)
    if not len(k) or (despues and r.caida >= 0):
        return []
    c = k.close
    x = c / c.shift(2) - 1
    hit = x[(x - r.caida).abs() <= max(0.25 * abs(r.caida), 0 if despues else 0.005)]
    out, last = [], None
    for i in hit.index:
        near = abs(i - r.t) <= pd.Timedelta(days=17) if despues else r.t - i < (horas + 72) * H
        if near or (last is not None and i - last < horas * H) or i + horas * H not in c.index:
            continue
        last = i
        out.append(-(c[i + horas * H] / c[i] - 1) + btc_ret(btc, i + H, i + (horas + 1) * H))
    return out


def extras(d: pd.DataFrame, btc: pd.Series, cache: Path, spot: bool) -> pd.DataFrame:
    """Informativo: control y corto a 1× que se liquida si el precio sube un 90 % (se pierde todo)."""
    hours = [72 if spot else round((r.sal_fin - r.t) / H - 1) for r in d.itertuples()]
    with ThreadPoolExecutor(12) as ex:
        ctl = list(ex.map(lambda x: control(x[0][1], btc, cache, x[1], spot), zip(d.iterrows(), hours)))
    d["ctl"], d["n_ctl"] = [np.mean(c) if c else np.nan for c in ctl], [len(c) for c in ctl]
    d["neto"], d["neto2"], d["bruto"] = d.corto_fin - COST, d.corto_fin - 2 * COST, d.btc_fin - d.fin
    d["neto24"] = d.corto_24h - COST
    d["liquidado"] = np.where(d["max"] >= 0.9, -1.0, d.neto)
    return d


def against(d: pd.DataFrame) -> bool:
    w = d.dropna(subset=["ctl"])
    dif = (w.bruto - w.ctl).groupby(w.t).mean()
    print(f"  control: {len(w)} monedas, {int(w.n_ctl.sum())} movimientos parecidos · suceso {w.bruto.mean():+.2%} frente a control {w.ctl.mean():+.2%}"
          f" · diferencia por aviso {dif.mean():+.2%} (t {tstat(dif):+.2f})")
    return bool(w.bruto.mean() > w.ctl.mean())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=CACHE)
    ap.add_argument("--sucesos", action="store_true", help="solo lista los sucesos, sin precios")
    a = ap.parse_args()
    arts = articles(a.cache)
    S, P = spot_events(arts), perp_events(arts, a.cache)
    if a.sucesos:
        print(S.groupby("t").coin.agg(" ".join).to_string(), "\n")
        print(P.to_string())
        return
    near = P.apply(lambda r: ((S.coin == r.coin) & ((S.t - r.t).abs() <= pd.Timedelta(days=30))).any(), axis=1)
    short = P.fin - P.t < 12 * H
    print(f"Contado: {len(S)} monedas. Perpetuos: {len(P)}; fuera {int(near.sum())} con retirada del contado cerca y {int((short & ~near).sum())} con < 12 h")
    P = P[~near & ~short]
    now = pd.Timestamp.now(tz="UTC").normalize()
    S, P = S[S.t + 73 * H < now], P[P.fin < now]
    btc = binance_klines("BTCUSDT", "5m", "2021-02-01", f"{now:%Y-%m-%d}", a.cache).close
    btc.index = btc.index + pd.Timedelta(minutes=5)  # hora de cierre
    bybit_symbols(a.cache)
    with ThreadPoolExecutor(3) as ex:
        A = list(ex.map(lambda e: one(e, True, a.cache), S.to_dict("records")))
        B = list(ex.map(lambda e: one(e, False, a.cache), P.to_dict("records")))
    res = {}
    for name, rows, src in (("A contado", A, S), ("B perpetuo", B, P)):
        d = pd.DataFrame([r for r in rows if r])
        print(f"\n{name}: {len(src)} sucesos, {len(d)} con perpetuo en Bybit, {int(d.otra.sum())} fuera por ser otra moneda: {' '.join(d[d.otra].coin)}")
        d = d[~d.otra].copy()
        for k in ("24h", "fin"):
            e = d.t + H
            d["btc_" + k] = [btc_ret(btc, x, y) for x, y in zip(e, d["sal_" + k])]
            d["largo_" + k] = d[k] - d["btc_" + k] - d["fund_" + k]
            d["corto_" + k] = -d["largo_" + k]
        d.to_csv(a.cache / f"retiradas_{name[0]}.csv", index=False)
        res[name[0]] = d
        print(f"  caída de 1 h antes a 1 h después: mediana {d.caida.median():+.1%} · sin funding de Binance: {int((d.n_fund_fin == 0).sum())}"
              f" · funding medio {d.fund_fin.mean():+.2%} · entrada con > 5 min de retraso: {int((d.tarde > pd.Timedelta(minutes=5)).sum())}")
    d = res["A"]
    d = extras(d, btc, a.cache, True)
    r1, r2 = show("A corto 72 h ×1", d, "neto"), show("A corto 72 h ×2", d, "neto2")
    show("  (informativo) 24 h", d, "neto24")
    show("  (informativo) sin funding ni costes", d, "bruto")
    show("  (informativo) 1× con liquidación", d, "liquidado")
    print("  (informativo) movimiento mediano desde el aviso: " + " · ".join(f"{m} min {d[f'm{m}'].median():+.1%}" for m in MINS))
    better = against(d)
    ok = {"≥30 avisos": r1["n"] >= 30, "mitades ×1": min(r1["m"]) > 0, "mitades ×2": min(r2["m"]) > 0, "t ≥ 2": r1["t"] >= 2,
          "mediana": r1["med"] > 0, "sin 5 %": r1["trim"] > 0, "control": better}
    print("  peor subida en contra:", ", ".join(f"{x.coin} {x['max']:+.0%}" for _, x in d.sort_values("max").tail(5).iterrows()))
    print("A:", "PASA" if all(ok.values()) else "no pasa: falla " + ", ".join(k for k, v in ok.items() if not v))

    d = extras(res["B"], btc, a.cache, False)
    ts = sorted(d.t.unique())
    d1, d2 = d[d.t.isin(ts[:len(ts) // 2])], d[d.t.isin(ts[len(ts) // 2:])].copy()
    side = "largo" if d1.groupby("t").largo_fin.mean().mean() > 0 else "corto"
    print(f"\nB: lado elegido en la 1.ª mitad: {side}")
    for x in (d1 := d1.copy(), d2):
        x["neto"], x["neto2"] = x[side + "_fin"] - COST, x[side + "_fin"] - 2 * COST
    show("B 1.ª mitad", d1, "neto")
    r1, r2 = show("B 2.ª mitad ×1", d2, "neto"), show("B 2.ª mitad ×2", d2, "neto2")
    show("  (informativo) corto 1× con liquidación, 2.ª mitad", d2, "liquidado")
    show("  (informativo) corto 24 h, todo", d, "neto24")
    against(d1)
    against(d2)
    ok = {"≥30 monedas": len(d2) >= 30, "×1": r1["media"] > 0, "×2": r2["media"] > 0, "t ≥ 2": r1["t"] >= 2, "mediana": r1["med"] > 0}
    print("B:", "PASA" if all(ok.values()) else "no pasa: falla " + ", ".join(k for k, v in ok.items() if not v))


if __name__ == "__main__":
    main()
