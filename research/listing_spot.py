"""Altas de contado en exchanges grandes (idea listado-contado-grande, regla fijada antes en research/ideas.json).

Uso (desde la raíz del repositorio):
    python research/listing_spot.py --copia ../edge-lab-backup [--cache /tmp/listing_spot]
Sucesos: el primer aviso de alta de contado de cada moneda en Binance, Bybit, OKX y Upbit. Precio: perpetuo que ya
cotizaba 10 min antes (Binance, luego Bybit, luego OKX). Solo largo, 4 horizontes.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from edge_lab.events import STABLES  # noqa: E402
from externos import binance_symbols, bybit_announcements  # noqa: E402
from research.funding_extreme import daily_t  # noqa: E402
from research.listing_binance import announcements as binance_announcements  # noqa: E402
from research.listing_binance import okx_candles  # noqa: E402
from research.listing_wide import minute_prices  # noqa: E402

HS = {"15 min": 15 * 60, "1 h": 3600, "4 h": 4 * 3600, "24 h": 24 * 3600}
LAG = 120
COST = 0.0020
MORE_STABLES = {"PYUSD", "JPYC", "OUSD", "FDUSD", "USDS", "USD0", "TUSD", "USDP", "GUSD", "BUSD", "USDD", "KRW", "PAXG", "XAUT"}
OKX_ANN = "https://www.okx.com/api/v5/support/announcements"


def okx_spot(cache: Path) -> pd.DataFrame:
    p = cache / "okx_listings.json"
    if p.exists():
        arts = json.loads(p.read_text())
    else:
        arts, page = [], 1
        with httpx.Client(timeout=30) as c:
            while True:
                data = c.get(OKX_ANN, params={"annType": "announcements-new-listings", "page": page}).json()["data"]
                det = data[0]["details"] if data else []
                if not det:
                    break
                arts += det
                if page >= int(data[0].get("totalPage") or 0):
                    break
                page += 1
                time.sleep(0.3)
        p.write_text(json.dumps(arts))
    rows = []
    for a in arts:
        t = a["title"]
        if not re.search(r"\b(to list|will launch)\b", t, re.I) or "spot" not in t.lower() \
                or re.search(r"brazil|migration|/USDC|/BTC", t, re.I):
            continue
        body = re.sub(r"^OKX (to list|will launch)\s+", "", t, flags=re.I)
        body = re.split(r"\s+for spot", body, flags=re.I)[0]
        syms = (re.findall(r"\b([A-Z0-9]{1,15})/USDT?\b", body) or re.findall(r"\(([A-Z0-9]{1,15})\)", body)
                or re.findall(r"\b([A-Z0-9]{2,15})\s*\(", body) or re.findall(r"\b([A-Z0-9]{2,15})\b", body))
        rows += [{"ts": int(a["pTime"]) / 1000, "sym": s, "src": "okx", "krw": None, "title": t}
                 for s in dict.fromkeys(syms)]
    return pd.DataFrame(rows)


def upbit_spot(copia: Path) -> pd.DataFrame:
    f = copia / "externos" / "upbit_avisos.jsonl"
    rows = []
    for line in f.read_text(encoding="utf-8").splitlines():
        a = json.loads(line)
        t = a.get("title", "")
        if "신규 거래지원 안내" not in t and "디지털 자산 추가" not in t:
            continue
        head = t.split("안내")[0] if "신규 거래지원 안내" in t else t
        syms = re.findall(r"\(([A-Z0-9]{1,15})\)", head)
        ts = datetime.fromisoformat(a.get("first_listed_at") or a["listed_at"]).timestamp()
        rows += [{"ts": ts, "sym": s, "src": "upbit", "krw": "KRW" in t, "title": t} for s in dict.fromkeys(syms)]
    return pd.DataFrame(rows)


def events(copia: Path, cache: Path) -> pd.DataFrame:
    b = binance_announcements(cache)
    b = b[b.kind == "contado"].assign(src="binance", krw=None)[["ts", "sym", "src", "krw", "title"]]
    y = bybit_announcements(copia)
    y = y[y.tipo == "contado"].explode("monedas")
    y = pd.DataFrame({"ts": y.t.map(lambda x: x.timestamp()), "sym": y.monedas, "src": "bybit", "krw": None,
                      "title": y.title})
    ev = pd.concat([b, y, okx_spot(cache), upbit_spot(copia)], ignore_index=True)
    ev = ev[~ev.sym.isin(STABLES | MORE_STABLES)].sort_values("ts")
    return ev.drop_duplicates(["sym", "src"]).reset_index(drop=True)


def prices(sym: str, t: float, binance: set[str], cache: Path) -> tuple[str, pd.DataFrame] | None:
    got = minute_prices(sym, t, binance, cache)
    before = int(t // 60 * 60) - 600
    if got is not None and before in got[1].index:
        return got
    try:
        m = okx_candles(f"{sym}-USDT-SWAP", "1m", t - 75 * 60, t + LAG + 24 * 3600 + 120)
    except SystemExit:
        return got
    if m is None or m.empty:
        return got
    return "okx", m[["o", "c"]]


def measure(ev: pd.DataFrame, cache: Path) -> pd.DataFrame:
    p = cache / "listing_spot_moves.csv"
    if p.exists():
        return pd.read_csv(p)
    binance = set(binance_symbols(cache))
    out = []
    for k, r in enumerate(ev.itertuples()):
        t = float(r.ts)
        try:
            got = prices(r.sym, t, binance, cache)
        except Exception as e:  # noqa: BLE001
            print(f"  {r.sym}: {type(e).__name__}")
            got = None
        if got is not None:
            venue, m = got
            before = int(t // 60 * 60) - 600
            e_min = int((t + LAG) // 60 * 60) + (60 if (t + LAG) % 60 else 0)
            if before in m.index and e_min in m.index:
                entry = m.at[e_min, "o"]
                row = {"ts": t, "sym": r.sym, "src": r.src, "krw": r.krw, "venue": venue, "entry": entry}
                pre, last = int(t // 60 * 60) - 3600, int(t // 60 * 60) - 60
                row["pre_60m"] = m.at[last, "c"] / m.at[pre, "o"] - 1 if pre in m.index and last in m.index else np.nan
                for name, h in HS.items():
                    x = e_min + h - 60
                    sub = m.loc[(m.index <= x) & (m.index >= x - 600)]
                    row[name] = sub.c.iloc[-1] / entry - 1 if len(sub) else np.nan
                out.append(row)
        if k % 50 == 0:
            print(f"  {k + 1}/{len(ev)} {pd.Timestamp(t, unit='s'):%d/%m/%Y} {r.src} {r.sym}: medidos {len(out)}",
                  flush=True)
    d = pd.DataFrame(out)
    d.to_csv(p, index=False)
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--copia", type=Path, default=Path("../edge-lab-backup"))
    ap.add_argument("--cache", type=Path, default=Path("/tmp/listing_spot"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    ev = events(a.copia, a.cache)
    print("Sucesos (primer aviso de contado por moneda y exchange): " + str(len(ev)) + " · " +
          " · ".join(f"{s} {int((ev.src == s).sum())}" for s in ("binance", "bybit", "okx", "upbit")))
    d = measure(ev, a.cache)
    print(f"Medidos (perpetuo que ya cotizaba 10 min antes): {len(d)} · " +
          " · ".join(f"{s} {int((d.src == s).sum())}" for s in ("binance", "bybit", "okx", "upbit")) +
          f" · precios: " + ", ".join(f"{v} {n}" for v, n in d.venue.value_counts().items()) +
          f" · desde {pd.Timestamp(d.ts.min(), unit='s'):%d/%m/%Y}")
    cut = d.ts.median()
    print(f"Corte entre mitades: {pd.Timestamp(cut, unit='s'):%d/%m/%Y}")
    rows = []
    for h in HS:
        for k, msk in ((1, d.ts <= cut), (2, d.ts > cut)):
            s = d[msk & d[h].notna()]
            tt, _ = daily_t(pd.DataFrame({"t": s.ts, "px": s[h], "fund": 0.0}), COST)
            rows.append({"H": h, "mitad": k, "n": len(s), "media_neta_%": (s[h] - COST).mean() * 100,
                         "mediana_%": (s[h] - COST).median() * 100, "t_diario": tt})
    g = pd.DataFrame(rows)
    print("\n== Largo, por horizonte y mitad (costes ×1)")
    print(g.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))

    print("\n== Informativo (no decide; largo, costes ×1)")
    d["year"] = pd.to_datetime(d.ts, unit="s").dt.year
    groups = [(f"src={s}", d.src == s) for s in ("binance", "bybit", "okx", "upbit")]
    groups += [("upbit con KRW", (d.src == "upbit") & (d.krw.astype(str) == "True")),
               ("upbit sin KRW", (d.src == "upbit") & (d.krw.astype(str) == "False"))]
    groups += [(f"año {y}", d.year == y) for y in sorted(d.year.unique())]
    for label, msk in groups:
        s = d[msk]
        if len(s):
            print(f"  {label}: n={len(s)} · " + " · ".join(f"{h} {(s[h] - COST).mean() * 100:+.2f} %" for h in HS))
    print("  Corto (todo): " + " · ".join(f"{h} {(-d[h] - COST).mean() * 100:+.2f} %" for h in HS))
    print(f"  Deriva de los 60 min ANTES del aviso: media {d.pre_60m.mean() * 100:+.2f} %, "
          f"mediana {d.pre_60m.median() * 100:+.2f} %")

    verdict = []
    for tr, te in ((1, 2), (2, 1)):
        best = g[g.mitad == tr].sort_values("media_neta_%", ascending=False).iloc[0].H
        s = d[((d.ts <= cut) if te == 1 else (d.ts > cut)) & d[best].notna()]
        net1, net2 = s[best] - COST, s[best] - 2 * COST
        tt, _ = daily_t(pd.DataFrame({"t": s.ts, "px": s[best], "fund": 0.0}), COST)
        gains = net1[net1 > 0]
        top = float(gains.max() / gains.sum()) if len(gains) else 1.0
        ok = net1.mean() > 0 and net2.mean() > 0 and tt >= 2 and len(s) >= 40 and net1.median() > 0 and top <= 0.25
        verdict.append(ok)
        print(f"\n{tr}→{te}: elegida {best} → en {te}: n={len(s)} · ×1 {net1.mean() * 100:+.3f} % · "
              f"×2 {net2.mean() * 100:+.3f} % · mediana {net1.median() * 100:+.3f} % · t diario {tt:+.2f} · "
              f"mayor suceso {top:.0%} → {'cumple' if ok else 'no cumple'}")
    allbest = g.groupby("H")["media_neta_%"].mean().idxmax()
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print(f"  H para la confirmación con el resto de Upbit (elegida con todos los datos de hoy): {allbest}")
    print("  Límites: precios de perpetuos (no del contado ni de Hyperliquid); entrada a los 2 min del aviso; 5 pb de"
          " deslizamiento por lado supuestos; Upbit solo con lo recogido hasta hoy.")


if __name__ == "__main__":
    main()
