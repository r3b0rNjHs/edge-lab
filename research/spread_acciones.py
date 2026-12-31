"""Spread de las acciones con la bolsa de EE. UU. abierta y cerrada (§179, tarea del investigador; 30-12-2026, pedido por el usuario).

En §179 el spread de las acciones de Kraken y de las X-Perps se midió una sola vez, a las 05:50 UTC con la bolsa cerrada. Aquí, cada 10 min,
el mejor precio de compra y de venta de cada acción (y de los ETF que usan las estrategias de acciones) en:
- OKX Europe (X-Perps), Kraken (perpetuos PF_…XUSD) y Hyperliquid (xyz:…), con el volumen de 24 h.

Uso:  python research/spread_acciones.py grabar <carpeta> [horas=8]
      python research/spread_acciones.py resumen <carpeta>
El resumen separa bolsa abierta (14:30-21:00 UTC, de lunes a viernes) y cerrada, y da el spread completo mediano en pb por acción y sitio.
"""
from __future__ import annotations

import gzip
import json
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from funding_acciones_cesta import STOCKS  # noqa: E402

ETFS = ["QQQ", "SOXL", "SPY", "SMH", "EWY", "XYZ100", "IWM", "TQQQ"]
OKX_NAME = {"SMSN": "SAMSUNG", "SKHX": "SKHYNIX"}
EVERY = 600
IBS = ["XYZ100", "EWY", "INTC", "TSLA", "SMH", "SOXL", "BABA", "LITE"]  # las de las estrategias de acciones en Hyperliquid
HL_MAX = 40


def get(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "edge-lab"})
    return json.load(urllib.request.urlopen(req, timeout=30))


def hl_post(body: dict):
    req = urllib.request.Request("https://api.hyperliquid.xyz/info", json.dumps(body).encode(), {"Content-Type": "application/json"})
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(req, timeout=20))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(1.5 * 2 ** i)
    return None


def okx(names: set[str]) -> dict:
    out = {}
    for t in get("https://eea.okx.com/api/v5/market/tickers?instType=FUTURES")["data"]:
        if "XPERP" not in t["instId"]:
            continue
        fam = t["instId"].split("-")[0]
        name = {v: k for k, v in OKX_NAME.items()}.get(fam, fam)
        if name in names and t.get("bidPx") and t.get("askPx"):
            out[name] = {"bid": float(t["bidPx"]), "ask": float(t["askPx"]),
                         "vol": float(t.get("volCcy24h") or 0) * float(t.get("last") or 0)}
    return out


def kraken(names: set[str]) -> dict:
    out = {}
    for t in get("https://futures.kraken.com/derivatives/api/v3/tickers")["tickers"]:
        sym = t.get("symbol", "")
        if not sym.startswith("PF_") or not sym.endswith("XUSD"):
            continue
        name = sym[3:-4]
        if name in names and t.get("bid") and t.get("ask"):
            out[name] = {"bid": float(t["bid"]), "ask": float(t["ask"]), "vol": float(t.get("volumeQuote") or 0)}
    return out


def hyperliquid(names: list[str]) -> dict:
    out = {}
    try:  # volumen de 24 h en $ de todas las de xyz en una sola petición (31-12: antes salía 0)
        meta, ctx = hl_post({"type": "metaAndAssetCtxs", "dex": "xyz"})
        vols = {u["name"].split(":")[-1]: float(c.get("dayNtlVlm") or 0) for u, c in zip(meta["universe"], ctx)}
    except Exception:  # noqa: BLE001
        vols = {}
    for s in names:
        try:
            d = hl_post({"type": "l2Book", "coin": f"xyz:{s}"})
        except Exception:  # noqa: BLE001 — una acción que no está en Hyperliquid no tumba la foto
            d = None
        lv = (d or {}).get("levels") if isinstance(d, dict) else None
        if lv and lv[0] and lv[1]:
            out[s] = {"bid": float(lv[0][0]["px"]), "ask": float(lv[1][0]["px"]), "vol": vols.get(s, 0.0)}
        time.sleep(0.4)
    return out


def grabar(folder: Path, hours: float) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    names = set(STOCKS) | set(ETFS)
    end = time.time() + hours * 3600
    hl_names: list[str] | None = None
    while time.time() < end:
        t0 = time.time()
        rec = {"t": int(t0)}
        for k, f in (("okx", lambda: okx(names)), ("kraken", lambda: kraken(names))):
            try:
                rec[k] = f()
            except Exception as e:  # noqa: BLE001
                rec[k] = {}
                print(k, e, flush=True)
        if hl_names is None:  # las que están en otro sitio y las de las estrategias de acciones
            rest = sorted((set(rec["okx"]) | set(rec["kraken"])) - set(IBS))
            hl_names = (IBS + rest)[:HL_MAX]
        try:
            rec["hl"] = hyperliquid(hl_names)
        except Exception as e:  # noqa: BLE001
            rec["hl"] = {}
            print("hl", e, flush=True)
        with gzip.open(folder / "spread_acciones.jsonl.gz", "at") as f:
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
        print(time.strftime("%H:%M"), {k: len(v) for k, v in rec.items() if k != "t"}, flush=True)
        time.sleep(max(5.0, EVERY - (time.time() - t0)))


def open_us(ts: int) -> bool:
    g = time.gmtime(ts)
    m = g.tm_hour * 60 + g.tm_min
    return g.tm_wday < 5 and 14 * 60 + 30 <= m < 21 * 60


def resumen(folder: Path) -> None:
    sp: dict = defaultdict(lambda: defaultdict(list))
    vol: dict = defaultdict(dict)
    rows = []
    try:
        with gzip.open(folder / "spread_acciones.jsonl.gz", "rt") as f:
            rows = [json.loads(x) for x in f]
    except (EOFError, OSError):
        pass
    for r in rows:
        tag = "abierta" if open_us(r["t"]) else "cerrada"
        for venue in ("okx", "kraken", "hl"):
            for s, q in (r.get(venue) or {}).items():
                if q["ask"] > q["bid"] > 0:
                    sp[(venue, s)][tag].append((q["ask"] / q["bid"] - 1) * 1e4)
                    if "vol" in q:
                        vol[venue][s] = q["vol"]
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    n_open = sum(open_us(r["t"]) for r in rows)
    print(f"{len(rows)} fotos ({n_open} con la bolsa abierta, {len(rows) - n_open} cerrada)\n")
    for venue, title in (("okx", "OKX Europe (X-Perps)"), ("kraken", "Kraken"), ("hl", "Hyperliquid (xyz)")):
        keys = sorted({s for v, s in sp if v == venue}, key=lambda s: -(vol[venue].get(s) or 0))
        if not keys:
            continue
        print(f"{title}: spread completo mediano en pb")
        print(f"  {'acción':10} {'abierta':>8} {'cerrada':>8} {'vol 24 h $':>12}")
        for s in keys:
            a, c = med(sp[(venue, s)]["abierta"]), med(sp[(venue, s)]["cerrada"])
            f = lambda v: "-" if v is None else f"{v:.1f}"
            print(f"  {s:10} {f(a):>8} {f(c):>8} {vol[venue].get(s, 0):12,.0f}")
        al = [med(sp[(venue, s)]["abierta"]) for s in keys if sp[(venue, s)]["abierta"]]
        cl = [med(sp[(venue, s)]["cerrada"]) for s in keys if sp[(venue, s)]["cerrada"]]
        print(f"  mediana de las medianas: abierta {med(al) if al else '-'} · cerrada {med(cl) if cl else '-'} ({len(keys)} acciones)\n")


if __name__ == "__main__":
    if sys.argv[1] == "grabar":
        grabar(Path(sys.argv[2]), float(sys.argv[3]) if len(sys.argv) > 3 else 8)
    else:
        resumen(Path(sys.argv[2]))
