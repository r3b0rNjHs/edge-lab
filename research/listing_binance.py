"""¿Sube en OKX una moneda cuando Binance anuncia que la lista? (idea `listado-binance`, territorio «sucesos»)

Uso:  python research/listing_binance.py [--cache carpeta]

Regla (fijada en research/ideas.json ANTES de descargar precios, commit a462272):
- Anuncios de Binance (catálogo 48) que empiezan por «Binance Will List» o «Binance Futures Will Launch»; monedas del
  título. Solo las que tienen perpetuo USDT en OKX que ya cotizaba 10 min antes del anuncio.
- Largo a la apertura de la vela de 1 min que empieza 2 min después del anuncio; salida a H ∈ {15 min, 1 h, 4 h, 24 h}.
  Para 24 h se usa la apertura de la primera vela de 1 h a partir de la entrada + 24 h. Costes ×1 20 pb, ×2 40 pb.
- Elegir la mejor H en una mitad y probarla sin tocar en la otra, en los dos sentidos. Pasa si en los dos: media > 0
  con ×1 y ×2; t ≥ 2 sobre medias diarias; ≥ 40 sucesos en prueba; mediana > 0; ningún suceso > 25 % de la ganancia.
- Aparte (no decide): deriva de los 60 min anteriores al anuncio.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.funding_extreme import daily_t  # noqa: E402

BINANCE = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
OKX = "https://www.okx.com/api/v5"
HS = {"15 min": 15 * 60, "1 h": 3600, "4 h": 4 * 3600, "24 h": 24 * 3600}
LAG = 120
COST = 0.0020


def fetch(url: str, **params):
    q = urllib.parse.urlencode(params)
    for attempt in range(6):
        try:
            req = urllib.request.Request(f"{url}?{q}", headers={"User-Agent": "Mozilla/5.0 (edge-lab-research)"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001
            time.sleep(1 + attempt * 2)
    raise SystemExit(f"no responde: {url} {params}")


def announcements(cache: Path) -> pd.DataFrame:
    p = cache / "binance_listings.json"
    if p.exists():
        arts = json.loads(p.read_text())
    else:
        arts, page = [], 1
        while True:
            cats = (fetch(BINANCE, type=1, catalogId=48, pageNo=page, pageSize=50).get("data") or {}).get("catalogs") or []
            d = cats[0]["articles"] if cats else []
            if not d:
                break
            arts += [{"title": a["title"], "ts": a["releaseDate"] / 1000} for a in d]
            page += 1
            time.sleep(0.3)
        p.write_text(json.dumps(arts))
    rows = []
    for a in arts:
        t = a["title"]
        if t.startswith("Binance Will List"):
            kind, syms = "contado", re.findall(r"\(([A-Z0-9]{2,15})\)", t)
        elif t.startswith("Binance Futures Will Launch"):
            kind, syms = "perpetuo", re.findall(r"\b([A-Z0-9]{2,20})USDT\b", t)
        else:
            continue
        rows += [{"ts": a["ts"], "sym": s, "kind": kind, "title": t} for s in dict.fromkeys(syms)]
    return pd.DataFrame(rows)


def okx_candles(inst: str, bar: str, t0: float, t1: float) -> pd.DataFrame:
    rows, after = {}, str(int(t1 * 1000) + 60_000)
    while True:
        d = fetch(f"{OKX}/market/history-candles", instId=inst, bar=bar, limit=100, after=after).get("data", [])
        if not d:
            break
        for c in d:
            rows[int(c[0]) // 1000] = (float(c[1]), float(c[4]))
        after = d[-1][0]
        if int(after) / 1000 < t0:
            break
        time.sleep(0.12)
    return pd.DataFrame.from_dict(rows, orient="index", columns=["o", "c"]).sort_index()


def measure(ev: pd.DataFrame, cache: Path) -> pd.DataFrame:
    p = cache / "listing_moves.csv"
    if p.exists():
        return pd.read_csv(p)
    perps = {x["instId"] for x in fetch(f"{OKX}/public/instruments", instType="SWAP")["data"]}
    out = []
    for k, r in enumerate(ev.itertuples()):
        inst = f"{r.sym}-USDT-SWAP"
        if inst not in perps:
            continue
        t = float(r.ts)
        m = okx_candles(inst, "1m", t - 75 * 60, t + LAG + 4 * 3600 + 120)
        before = int(t // 60 * 60) - 600
        e_min = int((t + LAG) // 60 * 60) + (60 if (t + LAG) % 60 else 0)  # vela que empieza ≥ 2 min después
        if m.empty or before not in m.index or e_min not in m.index:
            continue
        entry = m.at[e_min, "o"]
        row = {"ts": t, "sym": r.sym, "kind": r.kind, "title": r.title, "entry": entry}
        pre = int(t // 60 * 60) - 3600
        row["pre_60m"] = m.at[int(t // 60 * 60) - 60, "c"] / m.at[pre, "o"] - 1 if pre in m.index and (int(t // 60 * 60) - 60) in m.index else np.nan
        for name, h in HS.items():
            if h <= 4 * 3600:
                x = e_min + h - 60  # vela que cierra a entrada + h
                row[name] = m.at[x, "c"] / entry - 1 if x in m.index else np.nan
        hcd = okx_candles(inst, "1H", e_min + 24 * 3600 - 3600, e_min + 24 * 3600 + 7200)
        x = int(np.ceil((e_min + 24 * 3600) / 3600) * 3600)
        row["24 h"] = hcd.at[x, "o"] / entry - 1 if x in hcd.index else np.nan
        out.append(row)
        if k % 25 == 0:
            print(f"  {k + 1}/{len(ev)} {pd.Timestamp(t, unit='s'):%d/%m/%Y} {r.sym}: medidos {len(out)}")
    d = pd.DataFrame(out)
    d.to_csv(p, index=False)
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/listings"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    ev = announcements(cache)
    print(f"Anuncios con monedas: {ev.ts.nunique()} · monedas: {len(ev)} "
          f"(contado {int((ev.kind == 'contado').sum())}, perpetuo {int((ev.kind == 'perpetuo').sum())}) · "
          f"desde {pd.Timestamp(ev.ts.min(), unit='s'):%d/%m/%Y}")
    d = measure(ev, cache)
    print(f"Con perpetuo en OKX que ya cotizaba: {len(d)} · desde {pd.Timestamp(d.ts.min(), unit='s'):%d/%m/%Y}")
    d["t"] = d.ts
    cut = d.ts.median()
    print(f"Corte entre mitades: {pd.Timestamp(cut, unit='s'):%d/%m/%Y}")
    rows = []
    for name in HS:
        for k, msk in ((1, d.ts <= cut), (2, d.ts > cut)):
            s = d[msk & d[name].notna()]
            e = pd.DataFrame({"t": s.ts, "px": s[name], "fund": 0.0})
            tt, nd = daily_t(e, COST)
            rows.append({"H": name, "mitad": k, "n": len(s), "media_neta_%": (s[name] - COST).mean() * 100,
                         "mediana_%": (s[name] - COST).median() * 100, "t_diario": tt})
    g = pd.DataFrame(rows)
    print("\n== Por horizonte y mitad (costes ×1)")
    print(g.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))
    for kind in ("contado", "perpetuo"):
        s = d[d.kind == kind]
        print(f"  {kind}: n={len(s)} · " + " · ".join(f"{h} {(s[h] - COST).mean() * 100:+.2f} %" for h in HS))
    print(f"  Deriva de los 60 min ANTES del anuncio (no decide): media {d.pre_60m.mean() * 100:+.2f} %, "
          f"mediana {d.pre_60m.median() * 100:+.2f} %")

    verdict = []
    for tr, te in ((1, 2), (2, 1)):
        best = g[g.mitad == tr].sort_values("media_neta_%", ascending=False).iloc[0].H
        s = d[((d.ts <= cut) if te == 1 else (d.ts > cut)) & d[best].notna()]
        net1, net2 = s[best] - COST, s[best] - 2 * COST
        tt, nd = daily_t(pd.DataFrame({"t": s.ts, "px": s[best], "fund": 0.0}), COST)
        gains = net1[net1 > 0]
        top = float(gains.max() / gains.sum()) if len(gains) else 1.0
        ok = net1.mean() > 0 and net2.mean() > 0 and tt >= 2 and len(s) >= 40 and net1.median() > 0 and top <= 0.25
        verdict.append(ok)
        print(f"\n{tr}→{te}: elegida {best} → en {te}: n={len(s)} · ×1 {net1.mean() * 100:+.3f} % · "
              f"×2 {net2.mean() * 100:+.3f} % · mediana {net1.median() * 100:+.3f} % · t diario {tt:+.2f} · "
              f"mayor suceso {top:.0%} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("  Límites: solo monedas con perpetuo en OKX hoy; la entrada supone ver el anuncio en ≤ 2 min; 10 pb de"
          " deslizamiento supuestos, que en los primeros minutos tras un anuncio pueden ser bastantes más.")


if __name__ == "__main__":
    main()
