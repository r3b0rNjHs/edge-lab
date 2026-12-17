"""¿Cae una moneda frente a BTC alrededor de un desbloqueo grande de tokens? (idea `desbloqueos`, territorio «sucesos»)

Uso:  python research/token_unlocks.py [--cache carpeta]

Regla fijada en research/ideas.json ANTES de mirar precios (commit dccca2d):
- Sucesos: cliffs de los calendarios públicos de DefiLlama, sumados por moneda y día UTC; tamaño = tokens / maxSupply
  ≥ 1 % (se informa ≥ 0,5 % y ≥ 2 % sin decidir). Fuera el primer cliff de cada moneda.
- Moneda con perpetuo USDT en OKX y vela diaria 8 días antes. Corto en la moneda + largo en BTC del mismo importe, de la
  apertura del día D−k al cierre del día D+m; k ∈ {7, 3, 1}, m ∈ {−1, 0, 2}. Costes ×1 30 pb, ×2 60 pb; sin funding.
- Mejor configuración en una mitad, probada en la otra, en los dos sentidos. Pasa si en los dos: media > 0 con ×1 y ×2,
  t ≥ 2 sobre medias por día de entrada, ≥ 40 sucesos, mediana > 0, ningún suceso > 25 % de la ganancia.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

DL = "https://defillama-datasets.llama.fi"
CG = "https://api.coingecko.com/api/v3/coins/list?include_platform=true"
OKX = "https://www.okx.com/api/v5"
KS = (7, 3, 1)
MS = (-1, 0, 2)
COST = 0.0030
DAY = 86400


def get(url: str, **params):
    q = urllib.parse.urlencode(params)
    for attempt in range(6):
        try:
            req = urllib.request.Request(f"{url}?{q}" if q else url, headers={"User-Agent": "Mozilla/5.0 (research)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(2 + attempt * 3)
    return None


def cached(cache: Path, name: str, fn):
    p = cache / name
    if p.exists():
        return json.loads(p.read_text())
    v = fn()
    if v is not None:
        p.write_text(json.dumps(v))
    return v


def cliff_events(cache: Path) -> pd.DataFrame:
    protos = cached(cache, "protocols.json", lambda: get(f"{DL}/emissionsProtocolsList")) or []
    cg = cached(cache, "coingecko.json", lambda: get(CG)) or []
    by_id = {c["id"]: c["symbol"].upper() for c in cg}
    by_addr = {}
    for c in cg:
        for a in (c.get("platforms") or {}).values():
            if a:
                by_addr.setdefault(a.lower(), c["symbol"].upper())
    (cache / "emissions").mkdir(exist_ok=True)
    rows = []
    for i, pr in enumerate(protos):
        d = cached(cache, f"emissions/{pr}.json", lambda pr=pr: get(f"{DL}/emissions/{pr}"))
        if not d:
            continue
        md = d.get("metadata") or {}
        sym = by_id.get(d.get("gecko_id") or "")
        tok = md.get("token") or ""
        if not sym and tok.startswith("coingecko:"):
            sym = by_id.get(tok.split(":", 1)[1])
        if not sym and ":" in tok:
            sym = by_addr.get(tok.split(":", 1)[1].lower())
        supply = (d.get("supplyMetrics") or {}).get("maxSupply") or 0
        if not sym or not supply:
            continue
        cl = [e for e in md.get("events", []) if e.get("unlockType") == "cliff" and e.get("timestamp")]
        if not cl:
            continue
        df = pd.DataFrame({"day": [int(e["timestamp"]) // DAY * DAY for e in cl],
                           "tok": [sum(e.get("noOfTokens") or [0]) for e in cl]}).groupby("day").tok.sum()
        df = df.iloc[1:]  # fuera el primer cliff (lanzamiento)
        for day, tok_n in df.items():
            rows.append({"proto": pr, "sym": sym, "day": int(day), "size": tok_n / supply})
        if i % 50 == 0:
            print(f"  calendarios {i + 1}/{len(protos)}", flush=True)
    ev = pd.DataFrame(rows)
    return ev.sort_values("size", ascending=False).drop_duplicates(["sym", "day"]).sort_values("day")


def daily(cache: Path, inst: str) -> pd.DataFrame:
    def fetch():
        rows, after = {}, ""
        for _ in range(40):
            p = {"instId": inst, "bar": "1Dutc", "limit": 100}
            if after:
                p["after"] = after
            d = (get(f"{OKX}/market/history-candles", **p) or {}).get("data") or []
            if not d:
                break
            for c in d:
                rows[int(c[0]) // 1000] = [float(c[1]), float(c[4])]
            after = d[-1][0]
            time.sleep(0.12)
        return rows
    (cache / "okx").mkdir(exist_ok=True)
    r = cached(cache, f"okx/{inst}.json", fetch) or {}
    return pd.DataFrame.from_dict({int(k): v for k, v in r.items()}, orient="index", columns=["o", "c"]).sort_index()


def daily_t(day: np.ndarray, net: np.ndarray) -> float:
    s = pd.Series(net).groupby(day).mean()
    return float(s.mean() / (s.std(ddof=1) / np.sqrt(len(s)))) if len(s) > 1 and s.std() > 0 else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/unlocks"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    ev = cliff_events(cache)
    perps = {x["instId"] for x in (get(f"{OKX}/public/instruments", instType="SWAP") or {}).get("data", [])}
    ev = ev[(ev.sym + "-USDT-SWAP").isin(perps) & (ev.day < time.time() // DAY * DAY - 3 * DAY)]
    print(f"Cliffs ≥ 0,5 % con perpetuo en OKX: {int((ev['size'] >= 0.005).sum())} · ≥ 1 %: {int((ev['size'] >= 0.01).sum())} "
          f"· monedas {ev.sym.nunique()}", flush=True)
    btc = daily(cache, "BTC-USDT-SWAP")
    rows = []
    for r in ev[ev["size"] >= 0.005].itertuples():
        px = daily(cache, f"{r.sym}-USDT-SWAP")
        if (r.day - 8 * DAY) not in px.index:
            continue
        row = {"sym": r.sym, "day": r.day, "size": r.size}
        for k in KS:
            for m in MS:
                a, b = r.day - k * DAY, r.day + m * DAY
                if a in px.index and b in px.index and a in btc.index and b in btc.index:
                    ra = px.at[b, "c"] / px.at[a, "o"] - 1
                    rb = btc.at[b, "c"] / btc.at[a, "o"] - 1
                    row[f"{k}/{m}"] = -ra + rb
                    row[f"{k}/{m} sin"] = -ra
        rows.append(row)
    d = pd.DataFrame(rows)
    d.to_csv(cache / "unlock_moves.csv", index=False)
    cfg = [f"{k}/{m}" for k in KS for m in MS]
    main_ = d[d["size"] >= 0.01].copy()
    cut = main_.day.median()
    print(f"Sucesos ≥ 1 % medidos: {len(main_)} · {pd.Timestamp(main_.day.min(), unit='s'):%d/%m/%Y} → "
          f"{pd.Timestamp(main_.day.max(), unit='s'):%d/%m/%Y} · corte {pd.Timestamp(cut, unit='s'):%d/%m/%Y}")

    def stats(s: pd.DataFrame, c: str, cost: float = COST) -> dict:
        s = s[s[c].notna()]
        net = s[c].values - cost
        return {"n": len(s), "media_%": net.mean() * 100 if len(s) else np.nan,
                "mediana_%": np.median(net) * 100 if len(s) else np.nan,
                "t": daily_t((s.day - DAY * int(c.split('/')[0])).values, net) if len(s) else np.nan}

    tab = []
    for c in cfg:
        for k, msk in ((1, main_.day <= cut), (2, main_.day > cut)):
            tab.append({"config (D−k / D+m)": c, "mitad": k, **stats(main_[msk], c)})
    tab = pd.DataFrame(tab)
    print("\n== Corto moneda + largo BTC, cliffs ≥ 1 %, costes ×1")
    print(tab.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))

    verdict = []
    for tr, te in ((1, 2), (2, 1)):
        best = tab[tab.mitad == tr].sort_values("media_%", ascending=False).iloc[0]["config (D−k / D+m)"]
        s = main_[((main_.day <= cut) if te == 1 else (main_.day > cut)) & main_[best].notna()]
        n1, n2 = s[best].values - COST, s[best].values - 2 * COST
        t = daily_t((s.day - DAY * int(best.split('/')[0])).values, n1)
        g = n1[n1 > 0]
        top = float(g.max() / g.sum()) if len(g) else 1.0
        ok = n1.mean() > 0 and n2.mean() > 0 and t >= 2 and len(s) >= 40 and np.median(n1) > 0 and top <= 0.25
        verdict.append(ok)
        print(f"\n{tr}→{te}: elegida {best} → en {te}: n={len(s)} · ×1 {n1.mean() * 100:+.3f} % · ×2 {n2.mean() * 100:+.3f} % "
              f"· mediana {np.median(n1) * 100:+.3f} % · t {t:+.2f} · mayor suceso {top:.0%} → {'cumple' if ok else 'no cumple'}")

    print("\n-- Informativo (no decide)")
    for lo, name in ((0.005, "≥ 0,5 %"), (0.02, "≥ 2 %")):
        s = d[d["size"] >= lo]
        print(f"  {name}: n={len(s)} · " + " · ".join(f"{c} {stats(s, c)['media_%']:+.2f}" for c in cfg))
    s = main_[main_.day >= main_.day.max() - 365 * DAY]
    print(f"  último año (≥ 1 %): n={len(s)} · " + " · ".join(f"{c} {stats(s, c)['media_%']:+.2f}" for c in cfg))
    print("  sin cubrir con BTC (≥ 1 %, costes 20 pb): " + " · ".join(
        f"{c} {stats(main_, c + ' sin', 0.002)['media_%']:+.2f}" for c in cfg))
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("  Límites: calendarios de DefiLlama (pueden haberse documentado a posteriori); solo monedas con perpetuo en OKX hoy;"
          " sin funding de los cortos; la hora exacta del desbloqueo dentro del día no se usa.")


if __name__ == "__main__":
    sys.exit(main())
