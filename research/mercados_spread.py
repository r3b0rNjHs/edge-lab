"""¿Dónde hay spreads anchos? (30-12-2026, petición del usuario: «Busca más mercados»; RESULTS §183)

Cada minuto, los perpetuos de cada exchange con su mejor compra y venta y su volumen de 24 h. Se guardan los que tienen
volumen ≥ 1 M$ y spread ≥ 8 pb, y cuántos pasan el filtro de la v16 (≥ 12 pb y ≥ 5 M$) en cada pasada.

Operables desde España (MiCA + MiFID para perpetuos): OKX Europe (X-Perps), Kraken, Bitstamp, Hyperliquid (descentralizado).
Solo como referencia (no se puede operar desde España): OKX global, Binance y Bybit (desde el VPS).

  python research/mercados_spread.py <OUT> <horas>
  python research/mercados_spread.py resumen <OUT>/mercados_*.jsonl.gz
"""

from __future__ import annotations

import gzip
import json
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0", "Content-Type": "application/json"}


def _get(url: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=UA), timeout=30) as r:
        return json.load(r)


def _f(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _row(sym, bid, ask, vol):
    if bid <= 0 or ask <= bid:
        return None
    return sym, (ask - bid) / ((ask + bid) / 2) * 1e4, vol


def okx(base: str, inst_type: str, keep) -> list:
    out = []
    for t in _get(f"{base}/api/v5/market/tickers?instType={inst_type}")["data"]:
        if keep(t["instId"]):
            out.append(_row(t["instId"], _f(t["bidPx"]), _f(t["askPx"]), _f(t["volCcy24h"]) * _f(t["last"])))
    return out


def kraken() -> list:
    return [_row(t["symbol"], _f(t.get("bid")), _f(t.get("ask")), _f(t.get("volumeQuote")))
            for t in _get("https://futures.kraken.com/derivatives/api/v3/tickers")["tickers"] if t.get("tag") == "perpetual"]


def bitstamp() -> list:
    return [_row(t["pair"], _f(t.get("bid")), _f(t.get("ask")), _f(t.get("volume")) * _f(t.get("last")))
            for t in _get("https://www.bitstamp.net/api/v2/ticker/") if "PERP" in t.get("pair", "")]


def binance() -> list:
    vol = {t["symbol"]: _f(t["quoteVolume"]) for t in _get("https://fapi.binance.com/fapi/v1/ticker/24hr")}
    return [_row(t["symbol"], _f(t["bidPrice"]), _f(t["askPrice"]), vol.get(t["symbol"], 0.0))
            for t in _get("https://fapi.binance.com/fapi/v1/ticker/bookTicker")]


def bybit() -> list:
    return [_row(t["symbol"], _f(t.get("bid1Price")), _f(t.get("ask1Price")), _f(t.get("turnover24h")))
            for t in _get("https://api.bybit.com/v5/market/tickers?category=linear")["result"]["list"]]


_HL = {"t": 0.0, "coins": []}


def hyperliquid() -> list:
    """El libro de cada moneda con volumen ≥ 1 M$ (la lista se rehace cada hora: el resumen general no trae compra y venta)."""
    if time.time() - _HL["t"] > 3600:
        meta, ctx = _get("https://api.hyperliquid.xyz/info", {"type": "metaAndAssetCtxs"})
        _HL["coins"] = [(u["name"], _f(c["dayNtlVlm"])) for u, c in zip(meta["universe"], ctx) if _f(c["dayNtlVlm"]) >= 1e6]
        _HL["t"] = time.time()
    out = []
    for name, vol in _HL["coins"]:
        try:
            lv = _get("https://api.hyperliquid.xyz/info", {"type": "l2Book", "coin": name})["levels"]
            out.append(_row(name, _f(lv[0][0]["px"]), _f(lv[1][0]["px"]), vol))
        except Exception:  # noqa: BLE001
            continue
    return out


VENUES = {
    "okx_eu": lambda: okx("https://eea.okx.com", "FUTURES", lambda i: "XPERP" in i),
    "kraken": kraken,
    "bitstamp": bitstamp,
    "hyperliquid": hyperliquid,
    "okx_global": lambda: okx("https://www.okx.com", "SWAP", lambda i: i.endswith("USDT-SWAP")),
    "binance": binance,
    "bybit": bybit,
}


def grabar(out: str, hours: float) -> None:
    Path(out).mkdir(parents=True, exist_ok=True)
    end = time.time() + hours * 3600
    path = Path(out) / f"mercados_{time.strftime('%Y%m%d_%H%M', time.gmtime())}.jsonl.gz"
    while time.time() < end:
        t0 = time.time()
        rec = {"ts": int(t0), "v": {}}
        for name, fn in VENUES.items():
            try:
                rows = [r for r in fn() if r]
            except Exception as e:  # noqa: BLE001 — un exchange caído o bloqueado no para a los demás
                rec["v"][name] = {"error": str(e)[:120]}
                continue
            keep = [(s, round(sp, 1), round(v)) for s, sp, v in rows if v >= 1e6 and sp >= 8]
            rec["v"][name] = {"n": len(rows), "v5": sum(v >= 5e6 for _, _, v in rows),
                              "pasan": sum(v >= 5e6 and sp >= 12 for _, sp, v in rows), "filas": keep}
        with gzip.open(path, "at") as fh:
            fh.write(json.dumps(rec) + "\n")
        time.sleep(max(1.0, 60 - (time.time() - t0)))


def resumen(paths: list[str]) -> None:
    passes = defaultdict(list)
    coins = defaultdict(lambda: defaultdict(int))
    n = 0
    for p in paths:
        for line in gzip.open(p, "rt"):
            r = json.loads(line)
            n += 1
            for name, v in r["v"].items():
                if "error" in v:
                    continue
                passes[name].append(v["pasan"])
                for s, sp, vol in v["filas"]:
                    if sp >= 12 and vol >= 5e6:
                        coins[name][s] += 1
    print(f"{n} pasadas (minutos)")
    for name, pl in passes.items():
        top = sorted(coins[name].items(), key=lambda z: -z[1])[:6]
        print(f"{name}: monedas que pasan el filtro de la v16 por minuto, media {sum(pl) / len(pl):.2f} · minutos con alguna "
              f"{100 * sum(x > 0 for x in pl) / len(pl):.0f} % · más frecuentes {[(s, round(100 * c / len(pl))) for s, c in top]}")


if __name__ == "__main__":
    if sys.argv[1] == "resumen":
        resumen(sys.argv[2:])
    else:
        grabar(sys.argv[1], float(sys.argv[2]))
