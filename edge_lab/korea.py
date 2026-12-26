"""Etiquetas de riesgo de Upbit y Bithumb sobre las monedas que operamos (para el vigilante; RESULTS §60).

Upbit y Bithumb marcan monedas «en vigilancia» o «con precaución» (volumen o depósitos disparados, precio distinto del
mundial, concentración en pocas cuentas). §60 vio que hoy casi no coinciden con lo que operan las microtransacciones, pero
es barato vigilarlo: si coinciden, el vigilante lo ve en su resumen y decide. Solo lectura, APIs públicas.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)

UPBIT = "https://api.upbit.com/v1/market/all"
BITHUMB = "https://api.bithumb.com/v1/market/all"
KEY = "korea.tags"
CHANGES = "korea.changes"   # historial de etiquetas puestas y quitadas (hacia delante; Bithumb no da su historial)
MAX_CHANGES = 5000
BITHUMB_NOTICES = "https://feed-api.bithumb.com/v1/notices"   # solo da los 5 últimos: hay que leerlo a menudo
MARKETS = "korea.markets"          # mercados vistos en la última lectura (Upbit y Bithumb)
NEW_MARKETS = "korea.new_markets"  # altas detectadas: [ts, exchange, mercado] (hacia delante; idea upbit-alta-corto-24h)
NOTICES = "korea.bithumb_notices"  # avisos de Bithumb grabados: {published_at, title, categories, url, seen}
MAX_LOG = 5000
STETH = "https://eea.okx.com/api/v5/market/ticker"   # STETH-ETH del contado de OKX Europe (señal de tensión, 22-12)
STETH_KEY = "stress.steth"                          # {"ts", "px"}
STETH_ALERT = 0.995                                  # por debajo: descuento de tensión (en 2022 llegó a 0,94)
BITHUMB_TICKER = "https://api.bithumb.com/v1/ticker"     # precios en won, de 100 en 100 (más da 414)
OKX_SWAPS = "https://www.okx.com/api/v5/market/tickers"
PRIMA_KEY = "korea.prima"   # prima coreana por moneda frente a la de BTC (§73): ahora y la foto diaria de las 15:00 UTC
PRIMA_HOUR = 15             # cierre diario de Bithumb (medianoche de Corea)
COINBASE_PRODUCTS = "https://api.coinbase.com/api/v3/brokerage/market/products"   # todos los precios de una vez
PRIMA_CB_EUPHORIA = 0.05    # el subidón de §75
PRIMA_CB_KEY = "coinbase.prima"   # prima de Coinbase (USD) por moneda frente a la de BTC (§75): foto diaria a las 00:00 UTC
PRIMA_MAX = 0.5             # 23-12: más del 50 % es casi siempre otra moneda con el mismo nombre (QNT de OKX: 63 $
                            # frente a 121 $ en Coinbase; CRV +575 % en el historial de §73): se descarta
PRIMA_EUPHORIA = 0.15       # el vigilante la ve: euforia minorista, mala para entrar largo
PRIMA_STABLES = {"USDT", "USDC", "USDS", "USDE", "DAI", "TUSD", "FDUSD", "USD1", "PYUSD"}
CAUTIONS = {"PRICE_FLUCTUATIONS": "precio muy volátil", "TRADING_VOLUME_SOARING": "volumen disparado",
            "DEPOSIT_AMOUNT_SOARING": "depósitos disparados", "GLOBAL_PRICE_DIFFERENCES": "precio distinto del mundial",
            "CONCENTRATION_OF_SMALL_ACCOUNTS": "concentrado en pocas cuentas"}


def base(inst: str) -> str:
    """AXIS-USDT-SWAP → AXIS; O-USD_UM_XPERP-310620 → O; PF_EGLDUSD → EGLD; OKXEU:XSOXL-USDT → XSOXL."""
    inst = inst.split(":")[-1]
    if inst.startswith("PF_"):
        return inst[3:].removesuffix("USD")
    return inst.split("-")[0]


def parse(upbit: list[dict], bithumb: list[dict]) -> dict[str, list[str]]:
    tags: dict[str, set[str]] = {}
    for m in upbit:
        sym = m["market"].split("-")[-1]
        ev = m.get("market_event") or {}
        if ev.get("warning"):
            tags.setdefault(sym, set()).add("Upbit: en vigilancia")
        for k, on in (ev.get("caution") or {}).items():
            if on:
                tags.setdefault(sym, set()).add(f"Upbit: {CAUTIONS.get(k, k)}")
    for m in bithumb:
        w = m.get("market_warning")
        if w and w != "NONE":
            tags.setdefault(m["market"].split("-")[-1], set()).add(f"Bithumb: {'precaución' if w == 'CAUTION' else w}")
    return {k: sorted(v) for k, v in tags.items()}


def new_markets(ledger, up: list[dict], bt: list[dict], now: float) -> list[list]:
    """Apunta los mercados que no estaban en la lectura anterior (la primera lectura solo guarda la lista)."""
    cur = {"upbit": sorted(m["market"] for m in up), "bithumb": sorted(m["market"] for m in bt)}
    prev = ledger.kv_get(MARKETS)
    added = []
    if prev:
        for ex, ms in cur.items():
            if prev.get(ex):  # si la lectura anterior de ese exchange vino vacía, no se toma todo como alta
                added += [[now, ex, m] for m in sorted(set(ms) - set(prev[ex]))]
        if added:
            ledger.kv_set(NEW_MARKETS, ((ledger.kv_get(NEW_MARKETS) or []) + added)[-MAX_LOG:])
    ledger.kv_set(MARKETS, cur)
    return added


def record_notices(ledger, notices: list[dict], now: float) -> int:
    """Guarda los avisos de Bithumb que no estaban (la API solo da los 5 últimos)."""
    log = ledger.kv_get(NOTICES) or []
    known = {(x["published_at"], x["title"]) for x in log}
    new = [{"published_at": n.get("published_at"), "title": n.get("title", ""), "categories": n.get("categories") or [],
            "url": n.get("pc_url"), "seen": now} for n in notices if (n.get("published_at"), n.get("title", "")) not in known]
    if new:
        ledger.kv_set(NOTICES, (log + new)[-MAX_LOG:])
    return len(new)


async def refresh_steth(http, ledger, now: float) -> float | None:
    """Precio de stETH en ETH. Normalmente 0,998-0,9996; un descuento grande es tensión en cripto (pares-con-ancla)."""
    r = (await http.get(STETH, params={"instId": "STETH-ETH"}, timeout=20)).json()
    px = float(r["data"][0]["last"])
    ledger.kv_set(STETH_KEY, {"ts": now, "px": px})
    return px


def steth_lines(ledger, now: float) -> list[str]:
    st = ledger.kv_get(STETH_KEY)
    if not st or now - st["ts"] > 6 * 3600:
        return []
    alert = st["px"] < STETH_ALERT
    return [f"stETH/ETH (contado de OKX Europe): {st['px']:.4f} · "
            + ("⚠️ DESCUENTO DE TENSIÓN (por debajo de 0,995)" if alert else "normal")]


# --- Tokens de bolsa el fin de semana (22-12, de §62) --------------------------------------------------------------
# El token cotiza 24/7 en el contado de OKX Europe. Con la bolsa cerrada, su movimiento desde el cierre del viernes
# (16:00 Nueva York) dice hacia dónde abrirá el lunes. Solo informa al vigilante; no cambia ninguna regla (§62 no pasó).
CANDLES = "https://eea.okx.com/api/v5/market/candles"
WEEKEND_TOKENS = ("XQQQ", "XSPY", "XSOXL", "XEWY", "XINTC", "XTSLA")
WEEKEND_KEY = "tokens.weekend"
NY = ZoneInfo("America/New_York")


# Bolsa de Nueva York: días cerrados y cierres a las 13:00 (calendario publicado de NYSE). 26-12-2026: el viernes de
# Navidad la referencia salía de la vela de un día sin bolsa; ahora es el último cierre de verdad (jueves 24, 13:00).
NYSE_CLOSED = {"2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25", "2026-06-19", "2026-07-03",
               "2026-09-07", "2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31",
               "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}
NYSE_EARLY = {"2026-11-27": 13, "2026-12-24": 13, "2027-11-26": 13}


def _last_session_close(fri: datetime) -> datetime:
    d = fri
    while d.weekday() >= 5 or d.strftime("%Y-%m-%d") in NYSE_CLOSED:
        d -= timedelta(days=1)
    return d.replace(hour=NYSE_EARLY.get(d.strftime("%Y-%m-%d"), 16), minute=0, second=0, microsecond=0)


def weekend_close(now: float) -> float | None:
    """Con la bolsa cerrada por el fin de semana (viernes 16:00 NY → lunes 9:30, o martes si el lunes es festivo), la hora
    del último cierre de verdad (el viernes, o el día antes si el viernes no hubo bolsa); si no, None."""
    t = datetime.fromtimestamp(now, NY)
    days = (t.weekday() - 4) % 7  # días desde el viernes
    fri = (t - timedelta(days=days)).replace(hour=16, minute=0, second=0, microsecond=0)
    if fri > t:
        fri -= timedelta(days=7)
    reopen = (fri + timedelta(days=3)).replace(hour=9, minute=30)
    while reopen.strftime("%Y-%m-%d") in NYSE_CLOSED:
        reopen += timedelta(days=1)
    return _last_session_close(fri).timestamp() if fri <= t < reopen else None


async def refresh_weekend(http, ledger, now: float) -> dict | None:
    ref_ts = weekend_close(now)
    if ref_ts is None:
        return None
    out = {}
    for tok in WEEKEND_TOKENS:
        try:
            rows = (await http.get(CANDLES, params={"instId": f"{tok}-USDT", "bar": "1H", "limit": "100"},
                                   timeout=20)).json()["data"]
        except Exception:  # noqa: BLE001
            continue
        ref = next((float(r[4]) for r in rows if int(r[0]) == int((ref_ts - 3600) * 1000)), None)  # vela 15-16 h
        if ref and rows:
            out[tok] = {"ref": ref, "last": float(rows[0][4])}
    st = {"ts": now, "ref_ts": ref_ts, "tokens": out}
    ledger.kv_set(WEEKEND_KEY, st)
    return st


def premiums(krw: dict[str, float], usd: dict[str, float]) -> dict[str, float]:
    """Prima de cada moneda en Bithumb frente a la de BTC: (won / dólar) / (won BTC / dólar BTC) − 1 (cancela el won)."""
    if not krw.get("BTC") or not usd.get("BTC"):
        return {}
    ref = krw["BTC"] / usd["BTC"]
    out = {c: round(krw[c] / usd[c] / ref - 1, 5) for c in krw
           if c != "BTC" and c not in PRIMA_STABLES and usd.get(c) and krw[c] > 0}
    return {c: p for c, p in out.items() if abs(p) <= PRIMA_MAX}


async def refresh_prima(http, ledger, now: float, markets: list[str]) -> dict:
    """Prima de ahora y, la primera vez de cada día después de las 15:00 UTC, la foto diaria (`day`, `prem`; la del día
    anterior pasa a `prev`). Precio mundial: último del perpetuo USDT de OKX con volumen en 24 h."""
    # 23-12: una moneda o un lote raro tumbaba las dos primas durante horas sin avisar. Ahora cada parte va por su lado.
    usd = {}
    for x in (await http.get(OKX_SWAPS, params={"instType": "SWAP"}, timeout=20)).json()["data"]:
        try:
            if x["instId"].endswith("-USDT-SWAP") and x.get("last") and float(x.get("volCcy24h") or 0) > 0:
                usd[x["instId"][:-10]] = float(x["last"])
        except (TypeError, ValueError):
            continue
    st = {}
    krw, bad = {}, 0
    for i in range(0, len(markets), 100):
        try:
            rows = (await http.get(BITHUMB_TICKER, params={"markets": ",".join(markets[i:i + 100])}, timeout=20)).json()
            for x in rows if isinstance(rows, list) else []:
                try:
                    krw[x["market"][4:]] = float(x["trade_price"])
                except (TypeError, ValueError, KeyError):
                    bad += 1
            if not isinstance(rows, list):
                bad += 100
        except Exception as e:  # noqa: BLE001
            bad += 100
            logger.warning("prima coreana: lote %d de Bithumb no leído (%s)", i // 100, type(e).__name__)
    if krw.get("BTC"):
        st = _snapshot(ledger, PRIMA_KEY, PRIMA_HOUR, premiums(krw, usd), now)
    else:
        logger.warning("prima coreana: sin precio de BTC en Bithumb (%d mercados raros); no se apunta", bad)
    try:  # §75: la misma prima con Coinbase (una llamada para todas las monedas en USD)
        cb = {}
        for x in (await http.get(COINBASE_PRODUCTS, params={"product_type": "SPOT"}, timeout=20)).json()["products"]:
            try:
                if x.get("quote_currency_id") == "USD" and x.get("status") == "online" and not x.get("trading_disabled") \
                        and x.get("price") and float(x.get("volume_24h") or 0) > 0:
                    cb[x["base_currency_id"]] = float(x["price"])
            except (TypeError, ValueError):
                continue
        _snapshot(ledger, PRIMA_CB_KEY, 0, premiums(cb, usd), now)
    except Exception as e:  # noqa: BLE001
        logger.warning("prima de Coinbase no leída (%s: %s)", type(e).__name__, e)
    return st


def _snapshot(ledger, key: str, hour: int, prem: dict, now: float) -> dict:
    """Prima de ahora y, la primera vez de cada día después de `hour` UTC, la foto diaria (la anterior pasa a `prev`)."""
    st = ledger.kv_get(key) or {}
    st["ts"], st["now"] = now, prem
    day = int(now) // 86400
    if int(now) % 86400 >= hour * 3600 and st.get("day") != day and prem:
        st["prev"] = st.get("prem") if st.get("day") == day - 1 else {}
        st["day"], st["prem"], st["day_ts"] = day, prem, now
    ledger.kv_set(key, st)
    return st


def prima_lines(ledger, now: float) -> list[str]:
    out = []
    for key, thr, text in ((PRIMA_KEY, PRIMA_EUPHORIA, "EUFORIA COREANA (prima en Bithumb frente a la de BTC ≥ +15 %; §73: "
                            "a 72 h el precio mundial suele bajar, no entrar largo): "),
                           (PRIMA_CB_KEY, PRIMA_CB_EUPHORIA, "EUFORIA EN COINBASE (prima frente a la de BTC ≥ +5 %; §75: al "
                            "día siguiente suele bajar, no entrar largo): ")):
        st = ledger.kv_get(key)
        if not st or now - st.get("ts", 0) > 3600:
            continue
        hot = sorted(((p, c) for c, p in st["now"].items() if p >= thr), reverse=True)[:10]
        if hot:
            out.append(text + " · ".join(f"{c} {p:+.0%}" for p, c in hot))
    return out


def weekend_lines(ledger, now: float) -> list[str]:
    st = ledger.kv_get(WEEKEND_KEY)
    if not st or not st.get("tokens") or now - st["ts"] > 3 * 3600 or weekend_close(now) is None:
        return []
    parts = [f"{k[1:]} {v['last'] / v['ref'] - 1:+.1%}" for k, v in st["tokens"].items()]
    return ["TOKENS DE BOLSA DESDE EL CIERRE DEL VIERNES (contado de OKX Europe; anticipa la apertura del lunes, "
            "no cambia las reglas de las IBS): " + " · ".join(parts)]


async def refresh(http, ledger, now: float | None = None) -> int:
    up = (await http.get(UPBIT, params={"is_details": "true"}, timeout=20)).json()
    bt = (await http.get(BITHUMB, params={"isDetails": "true"}, timeout=20)).json()
    tags = parse(up, bt)
    now = now or time.time()
    new_markets(ledger, up, bt, now)
    try:
        await refresh_steth(http, ledger, now)
    except Exception:  # noqa: BLE001
        pass
    try:
        await refresh_prima(http, ledger, now, [m["market"] for m in bt if m.get("market", "").startswith("KRW-")])
    except Exception as e:  # noqa: BLE001
        logger.warning("primas no leídas (%s: %s)", type(e).__name__, e)
    try:
        await refresh_weekend(http, ledger, now)
    except Exception:  # noqa: BLE001
        pass
    try:
        record_notices(ledger, (await http.get(BITHUMB_NOTICES, timeout=20)).json(), now)
    except Exception:  # noqa: BLE001  (los avisos son un extra: que no tumben las etiquetas)
        pass
    prev = ledger.kv_get(KEY)
    if prev:  # la primera lectura solo apunta lo que hay (no son cambios)
        log = ledger.kv_get(CHANGES) or []
        old = prev["tags"]
        for sym in sorted(set(old) | set(tags)):
            a, b = set(old.get(sym, [])), set(tags.get(sym, []))
            log += [[now, sym, "+", t] for t in sorted(b - a)] + [[now, sym, "-", t] for t in sorted(a - b)]
        ledger.kv_set(CHANGES, log[-MAX_CHANGES:])
    ledger.kv_set(KEY, {"ts": now, "tags": tags})
    return len(tags)


def lines(ledger, now: float) -> list[str]:
    """Monedas operadas por las microtransacciones en las últimas 24 h que tienen etiqueta en Corea."""
    st = ledger.kv_get(KEY) or {}
    insts = [r[0] for r in ledger.conn.execute(
        "SELECT DISTINCT inst FROM round_trips WHERE strategy LIKE 'market_maker%' AND exit_ts > ?", (now - 86400,))]
    if not st or not insts:
        return []
    age = (now - st["ts"]) / 3600
    hit = {base(i): st["tags"].get(base(i)) for i in insts}
    hit = {k: v for k, v in hit.items() if v}
    head = f"ETIQUETAS DE COREA en monedas operadas en 24 h (Upbit y Bithumb, hace {age:.1f} h):"
    if not hit:
        return [head, "- ninguna"]
    return [head] + [f"- {k}: {', '.join(v)}" for k, v in sorted(hit.items())]
