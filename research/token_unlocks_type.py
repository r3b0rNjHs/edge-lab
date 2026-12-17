"""Desbloqueos por tipo: ¿pesan más los de inversores y equipo, y el tamaño frente a lo ya desbloqueado? (idea `desbloqueos-tipo`)

Uso:  python research/token_unlocks_type.py [--cache carpeta de token_unlocks.py]

Regla fijada en research/ideas.json antes de mirar (commit a1c8f93). Mismos datos que §34: aunque pase, es un indicio.
Configuración fija D−7 → D+2, corto moneda + largo BTC; mismo corte de mitades que §34.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.token_unlocks import CG, COST, DAY, DL, OKX, cached, daily, daily_t, get  # noqa: E402

K, M = 7, 2
INSIDER = {"insiders", "privateSale"}
LABEL_RE = re.compile(r"from (.+?) on \{timestamp\}")


def event_type(e: dict, cats: dict) -> str | None:
    c = e.get("category")
    if c and c != "Uncategorized":
        return c
    m = LABEL_RE.search(e.get("description") or "")
    if m:
        for cat, labels in cats.items():
            if m.group(1) in labels:
                return cat
    return None


def unlocked_before(d: dict, day: int, noncirc: set[str]) -> float:
    tot = 0.0
    for serie in (d.get("documentedData") or {}).get("data", []):
        if serie.get("label") in noncirc:
            continue
        last = 0.0
        for p in serie.get("data", []):
            if p["timestamp"] > day:
                break
            last = p.get("unlocked") or 0.0
        tot += last
    return tot


def typed_events(cache: Path) -> pd.DataFrame:
    protos = cached(cache, "protocols.json", lambda: get(f"{DL}/emissionsProtocolsList")) or []
    cg = cached(cache, "coingecko.json", lambda: get(CG)) or []
    by_id = {c["id"]: c["symbol"].upper() for c in cg}
    by_addr = {}
    for c in cg:
        for a in (c.get("platforms") or {}).values():
            if a:
                by_addr.setdefault(a.lower(), c["symbol"].upper())
    rows = []
    for pr in protos:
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
        cats = d.get("categories") or {}
        noncirc = set(cats.get("noncirculating", []))
        cl = [e for e in md.get("events", []) if e.get("unlockType") == "cliff" and e.get("timestamp")]
        if not sym or not supply or not cl:
            continue
        first = min(int(e["timestamp"]) // DAY * DAY for e in cl)
        agg: dict = {}
        for e in cl:
            day = int(e["timestamp"]) // DAY * DAY
            if day == first:
                continue
            t = event_type(e, cats)
            g = "insiders" if t in INSIDER else ("otros" if t else "sin tipo")
            agg[(day, g)] = agg.get((day, g), 0.0) + sum(e.get("noOfTokens") or [0])
        for (day, g), n in agg.items():
            ub = unlocked_before(d, day - 8 * DAY, noncirc) if g == "insiders" else np.nan
            rows.append({"sym": sym, "day": day, "group": g, "size": n / supply,
                         "rel": n / ub if ub and ub > 0 else np.nan})
    return pd.DataFrame(rows)


def trade(cache: Path, ev: pd.DataFrame) -> pd.DataFrame:
    btc = daily(cache, "BTC-USDT-SWAP")
    perps = {x["instId"] for x in (get(f"{OKX}/public/instruments", instType="SWAP") or {}).get("data", [])}
    ev = ev[(ev.sym + "-USDT-SWAP").isin(perps) & (ev.day < time.time() // DAY * DAY - 3 * DAY)]
    out = []
    for r in ev.itertuples():
        px = daily(cache, f"{r.sym}-USDT-SWAP")
        a, b = r.day - K * DAY, r.day + M * DAY
        if (r.day - 8 * DAY) not in px.index or a not in px.index or b not in px.index or a not in btc.index or b not in btc.index:
            continue
        ret = -(px.at[b, "c"] / px.at[a, "o"] - 1) + (btc.at[b, "c"] / btc.at[a, "o"] - 1)
        out.append({**r._asdict(), "ret": ret})
    return pd.DataFrame(out).drop(columns=["Index"])


def describe(s: pd.DataFrame) -> dict:
    n1 = s.ret.values - COST
    g = n1[n1 > 0]
    return {"n": len(s), "media_%": n1.mean() * 100 if len(s) else np.nan,
            "x2_%": (n1.mean() - COST) * 100 if len(s) else np.nan,
            "mediana_%": np.median(n1) * 100 if len(s) else np.nan,
            "t": daily_t((s.day - K * DAY).values, n1) if len(s) > 1 else np.nan,
            "mayor": float(g.max() / g.sum()) if len(g) else 1.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/unlocks"))
    cache = ap.parse_args().cache
    moves = pd.read_csv(cache / "unlock_moves.csv")
    cut = moves[moves["size"] >= 0.01].day.median()  # mismo corte que §34
    print(f"Corte de mitades (el de §34): {pd.Timestamp(cut, unit='s'):%d/%m/%Y}")
    d = trade(cache, typed_events(cache))
    print("Sucesos por grupo (cualquier tamaño, con precios):", d.group.value_counts().to_dict())
    groups = {
        "A: insiders ≥ 1 % del máximo": d[(d.group == "insiders") & (d["size"] >= 0.01)],
        "B: insiders ≥ 5 % de lo desbloqueado": d[(d.group == "insiders") & (d.rel >= 0.05)],
        "otros ≥ 1 % del máximo": d[(d.group == "otros") & (d["size"] >= 0.01)],
        "sin tipo ≥ 1 % del máximo": d[(d.group == "sin tipo") & (d["size"] >= 0.01)],
    }
    rows = []
    for name, s in groups.items():
        for k, msk in ((1, s.day <= cut), (2, s.day > cut)):
            rows.append({"grupo": name, "mitad": k, **describe(s[msk])})
    tab = pd.DataFrame(rows)
    print("\n== D−7 → D+2, corto moneda + largo BTC, costes ×1 (x2_% = con costes ×2)")
    print(tab.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))
    oth = tab[tab.grupo == "otros ≥ 1 % del máximo"].set_index("mitad")["media_%"]
    for name in list(groups)[:2]:
        t = tab[tab.grupo == name].set_index("mitad")
        oks = []
        for k in (1, 2):
            r = t.loc[k]
            oks.append(r["media_%"] > 0 and r["x2_%"] > 0 and r["t"] >= 2 and r["n"] >= 40 and r["mediana_%"] > 0
                       and r["mayor"] <= 0.25 and r["media_%"] > oth.loc[k])
        print(f"\n{name}: mitad 1 {'cumple' if oks[0] else 'no cumple'} · mitad 2 {'cumple' if oks[1] else 'no cumple'}"
              f" → {'PASA (indicio: mismos datos que §34)' if all(oks) else 'no pasa'}")
    s = groups["A: insiders ≥ 1 % del máximo"]
    s = s[s.day >= s.day.max() - 365 * DAY]
    print(f"\n-- Informativo: último año, insiders ≥ 1 %: {describe(s)}")
    print("Límites: mismos datos que §34 (no es una prueba nueva); el tipo depende de cómo etiqueta DefiLlama cada"
          " calendario; lo ya desbloqueado es una aproximación a lo que circula.")


if __name__ == "__main__":
    main()
