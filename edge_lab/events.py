"""Familia «sucesos» como datos (docs/autonomia.md §4): una sola plantilla revisada y probada, y variantes descritas
con parámetros que el investigador añade al genoma sin código.

Piezas:
- `EventHub`: lee las fuentes una vez para todas las variantes: funding de los perpetuos de OKX (cada liquidación),
  anuncios de listado de Binance (cada 60 s) y desbloqueos de tokens de DefiLlama (una vez al día, en un proceso
  aparte para no subir la memoria). Produce sucesos `{"key", "kind", "sym", "t", ...}`.
- `EventVariant`: una variante en papel. Decide con sus parámetros qué sucesos le interesan, entra a la hora que dice
  su regla, cobra o paga el funding, aplica el stop de catástrofe y cierra al plazo. Cuenta propia de 100 $.
- `PARAMS` y `validate_params`: lo que se puede cambiar y en qué rango. Nada más.

Las tres estrategias de sucesos que ya están en marcha (funding_extreme, listing_binance, token_unlocks) no usan esto.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Callable

import numpy as np

from .ledger import Ledger
from .metrics import trade_stats
from .strategies.common import utc_day

log = logging.getLogger(__name__)

OKX = "https://www.okx.com/api/v5"
BINANCE = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
DL = "https://defillama-datasets.llama.fi"
CG = "https://api.coingecko.com/api/v3/coins/list"
BTC = "BTC-USDT-SWAP"
HL = "HL:"             # prefijo de los perpetuos de Hyperliquid (igual que en hyperliquid.py)
EEA = "EEA:"           # prefijo de los pares en USDC del contado de OKX Europe (MiCA, la cuenta del usuario)
EEA_SPOT = "https://eea.okx.com/api/v5/market/tickers"
EEA_TAKER, EEA_MAKER = 0.0020, 0.0010  # contado de OKX Europe en USDC/USDT, grupo 12 de la cuenta (okx-comprobar, 21-12-2026)
HL_TAKER, HL_MAKER = 0.00045, 0.00015  # nivel base de los perpetuos de cripto de Hyperliquid (17-12-2026)
DAY = 86400
MIN_VOL = 5e6
SLIP = 0.0005          # por lado en la moneda (BTC: solo comisión)
HALT_DD = -0.20        # freno del torneo
# plaza -> (clave de korea.py, subidón mínimo, prima máxima del día anterior, prefijo de «una vez», etiqueta de la clave)
PRIMA_PLAZAS = {"bithumb": ("korea.prima", 0.10, 0.05, "", "prima"),        # §73 (s012)
                "coinbase": ("coinbase.prima", 0.05, 0.02, "cb:", "prima-cb")}  # §75
ENTRY_WINDOW = {"funding": 3600, "listado": 300, "desbloqueo": 12 * 3600, "coinbase": 300, "bybit": 300, "upbit": 300, "bithumb": 300, "prima": 300}
COINBASE = "https://api.exchange.coinbase.com/products"
BITHUMB_MARKETS = "https://api.bithumb.com/v1/market/all"   # bithumb: mercado KRW nuevo que Upbit no tiene (§64)
UPBIT_MARKETS = "https://api.upbit.com/v1/market/all"
BYBIT = "https://api.bybit.com/v5/announcements/index"
UPBIT = "https://api-manager.upbit.com/api/v1/announcements"
UPBIT_EVERY, UPBIT_BACKOFF = 120, 600   # Upbit limita el ritmo: una lectura cada 2 min; si pide parar, 10 min
UPBIT_STABLES = {"PYUSD", "JPYC", "OUSD", "FDUSD", "USDS", "USD0", "TUSD", "USDP", "GUSD", "BUSD", "USDD", "PAXG", "XAUT"}
INSIDER = {"insiders", "privateSale"}
MIN_UNLOCK = 0.002     # desbloqueos menores no se guardan (el umbral mínimo de una variante es este)

# parámetro -> (tipo, mínimo, máximo) o (str, valores permitidos)
PARAMS: dict[str, tuple] = {
    "fuente": (str, ("funding", "listado", "desbloqueo", "coinbase", "bybit", "upbit", "bithumb", "prima")),  # prima: §73  # bithumb: §64  # coinbase: moneda nueva en Coinbase;
                                                       # bybit: anuncio de listado de Bybit;
                                                       # upbit: aviso de Upbit (§39 altas; §53 riesgo)
    "lado": (str, ("largo", "corto", "contra")),       # contra: solo funding, en contra del lado que paga
    "umbral": (float, 0.0005, 0.2),                    # funding: |tasa por 8 h|; desbloqueo: tamaño / maxSupply (≥ 0,002);
                                                       # prima: prima mínima del subidón (§73: 0,10)
    "grupo": (str, ("todos", "insiders", "otros")),    # desbloqueo
    "tipo_listado": (str, ("contado", "perpetuo", "ambos")),  # listado y bybit
    "plaza": (str, ("bithumb", "coinbase")),          # prima: de qué plaza minorista (por defecto bithumb)
    "tipo_upbit": (str, ("alta", "riesgo")),           # upbit: alta (por defecto) o «moneda de riesgo» (유의 종목 지정)
    "entrada_h": (float, -336.0, 24.0),                # horas respecto al suceso; negativo solo en desbloqueo
    "plazo_h": (float, 0.25, 720.0),                   # horas desde la entrada
    "cubrir_btc": (bool,),
    "stop": (float, 0.03, 0.5),                        # stop de catástrofe sobre la pata de la moneda (nulo = sin)
    "max_abiertas": (int, 1, 10),                      # 10 $ por suceso
    "orden": (str, ("mercado", "limite")),             # límite: comisión maker, solo si el precio la atraviesa
    "tamano": (str, ("fijo", "volatilidad")),          # volatilidad: 10 $ × (4 % / volatilidad diaria), entre 2,5 y 10 $
    "perdida_dia_max": (float, 0.01, 0.2),             # si la cuenta pierde esto en el día (UTC), no abre más ese día
    "exchange": (str, ("okx", "hyperliquid", "okx_eea_contado")),  # dónde se simula: precios, comisiones y funding
                                                       # okx_eea_contado: par en USDC del contado de OKX Europe; compra al
                                                       # ask y vende al bid del momento (paga el spread real)
    # filtro de flujo (docs/flujo_corto_plazo.md, paso 1): no entra si en las últimas `flujo_h` horas la moneda se ha
    # movido en contra del lado más que `flujo_contra_max` (velas de 1 h cerradas de OKX; sin dato, entra)
    "flujo_h": (float, 1.0, 72.0),
    "flujo_contra_max": (float, 0.01, 0.5),
    # filtro de posición (RESULTS §94, 23-12): solo entra si el ratio de cuentas largas/cortas de OKX (rubik) del último
    # día UTC cerrado, dividido por su mediana de los 30 días anteriores, es ≥ este valor (1 = por encima de lo normal).
    # Sin dato no entra (se cuenta aparte como «sin dato de posición»).
    "minoristas": (float, 0.5, 2.0),
    "espera_limite_h": (float, 0.05, 24.0),            # cuánto espera una orden límite (entrada: si no, no cuenta;
                                                       # salida: si no, cierra a mercado)
}
TARGET_VOL = 0.04     # volatilidad diaria objetivo con tamano = volatilidad
CROSS = 0.0005         # una orden límite se da por ejecutada solo si el precio la atraviesa en 5 pb o más
REQUIRED = ("fuente", "lado", "entrada_h", "plazo_h")
NULLABLE = {"stop"}


def validate_params(p: dict) -> list[str]:
    errs = []
    for k in REQUIRED:
        if k not in p:
            errs.append(f"falta {k}")
    for k, x in p.items():
        spec = PARAMS.get(k)
        if spec is None:
            errs.append(f"parámetro no permitido {k!r}")
        elif x is None and k in NULLABLE:
            continue
        elif spec[0] is str:
            if x not in spec[1]:
                errs.append(f"{k}={x!r} no es uno de {list(spec[1])}")
        elif spec[0] is bool:
            if not isinstance(x, bool):
                errs.append(f"{k} tiene que ser true/false")
        elif isinstance(x, bool) or not isinstance(x, (int, float)) or not spec[1] <= x <= spec[2]:
            errs.append(f"{k}={x!r} fuera de rango [{spec[1]}, {spec[2]}]")
        elif spec[0] is int and int(x) != x:
            errs.append(f"{k} tiene que ser entero")
    if errs:
        return errs
    src = p["fuente"]
    if p["lado"] == "contra" and src != "funding":
        errs.append("lado «contra» solo vale con fuente funding")
    if p["entrada_h"] < 0 and src != "desbloqueo":
        errs.append("entrar antes del suceso solo es posible en desbloqueos (están anunciados de antemano)")
    if src in ("funding", "desbloqueo") and "umbral" not in p:
        errs.append(f"falta umbral para la fuente {src}")
    if src == "funding" and p.get("umbral", 0) > 0.02:
        errs.append("umbral de funding como mucho 0,02 (2 % por 8 h)")
    if ("flujo_h" in p) != ("flujo_contra_max" in p):
        errs.append("el filtro de flujo necesita flujo_h y flujo_contra_max juntos")
    if p.get("exchange") == "okx_eea_contado":
        if p["lado"] != "largo":
            errs.append("en el contado de OKX Europe solo se puede ir largo")
        if p.get("cubrir_btc"):
            errs.append("en el contado de OKX Europe no hay cobertura con BTC")
        if p.get("orden") == "limite":
            errs.append("en el contado de OKX Europe solo órdenes a mercado (de momento)")
    if src == "prima":
        low = PRIMA_PLAZAS.get(p.get("plaza", "bithumb"), PRIMA_PLAZAS["bithumb"])[1]
        if p.get("umbral", low) < low:
            errs.append(f"umbral de prima como mínimo {low:g} en {p.get('plaza', 'bithumb')} (el centro no avisa de menos)")
    if src == "desbloqueo" and p.get("umbral", 1) < MIN_UNLOCK:
        errs.append(f"umbral de desbloqueo como mínimo {MIN_UNLOCK}")
    return errs


def parse_listing(title: str) -> tuple[str | None, list[str]]:
    if title.startswith("Binance Will List"):
        return "contado", list(dict.fromkeys(re.findall(r"\(([A-Z0-9]{2,15})\)", title)))
    if title.startswith("Binance Futures Will Launch"):
        return "perpetuo", list(dict.fromkeys(re.findall(r"\b([A-Z0-9]{2,20})USDT\b", title)))
    return None, []


STABLES = {"USDT", "USDC", "USD", "USDG", "USDE", "FDUSD", "PYUSD", "DAI", "USD1", "RLUSD", "EURC", "BTC", "ETH"}


def parse_bybit(title: str) -> tuple[str | None, list[str]]:
    """Anuncio de Bybit de la sección «New Listings»: tipo y monedas. Solo cuenta un listado de cripto dicho claro:
    fuera los perpetuos TradFi (acciones, materias primas), pre-mercado, conversiones, margen, IDO, tokens apalancados
    y monedas estables. Reconoce los formatos de 2022 a 2026 (títulos reales recogidos por el VPS el 17-12-2026)."""
    t = title.strip()
    if re.search(r"tradfi|pre-market|convert|margin|loan|delist|launchpool|stock|postpone|web3|\bido\b|savings|"
                 r"leveraged|trading zone|usdc perpetual", t, re.I):
        return None, []
    if not re.search(r"\b(new (?:spot )?listings?|to list|will list|now available|now live|coming soon|"
                     r"upcoming listing|new arrivals?|just landed|listing of|will launch|has listed|"
                     r"new\b.*\bcontracts?)\b", t, re.I):
        return None, []
    syms = list(dict.fromkeys(re.findall(r"\b([A-Z0-9]{1,15})/?USDT\b", t)))
    if not syms:
        syms = list(dict.fromkeys(re.findall(r"\(([A-Z0-9]{1,15})\)", t)))
    if not syms:
        syms = re.findall(r"(?i:to list|now live:|has listed)\s+\$?([A-Z0-9]{2,15})\s+on\b", t)
    syms = [x for x in syms if x not in STABLES and not x.isdigit() and not re.search(r"\d[LS]$", x)]
    if not syms:
        return None, []
    return ("perpetuo" if re.search(r"perpetual|futures|contract", t, re.I) else "contado"), syms


def parse_upbit(title: str) -> list[str]:
    """Aviso de Upbit: monedas dadas de alta («신규 거래지원 안내» o «디지털 자산 추가»), sin monedas estables.
    Mismo criterio que research/listing_spot.py (§39)."""
    if "신규 거래지원 안내" not in title and "디지털 자산 추가" not in title:
        return []
    head = title.split("안내")[0] if "신규 거래지원 안내" in title else title
    syms = list(dict.fromkeys(re.findall(r"\(([A-Z0-9]{1,15})\)", head)))
    return [s for s in syms if s not in STABLES and s not in UPBIT_STABLES]


def parse_upbit_risk(title: str) -> list[str]:
    """Aviso de Upbit que pone una moneda «en vigilancia» (거래 유의 종목 지정): sus monedas. No cuentan la prórroga
    (기간 연장) ni la retirada de la etiqueta (해제). Idea upbit-riesgo-papel (§53)."""
    if "유의 종목 지정" not in title or "해제" in title or "연장" in title:
        return []
    syms = list(dict.fromkeys(re.findall(r"\(([A-Z0-9]{1,15})\)", title.split("유의 종목")[0])))
    return [s for s in syms if s not in STABLES and s not in UPBIT_STABLES]


# --- el concentrador de fuentes -----------------------------------------------------------------------------------
class EventHub:
    def __init__(self, ledger: Ledger, http):
        self.ledger = ledger
        self.http = http
        self.st: dict = ledger.kv_get("events.hub", {}) or {}
        for k, v in (("fund_seen", {}), ("next_check", {}), ("list_seen", []), ("unlocks", []), ("cb_seen", []),
                     ("unlock_refresh", 0), ("started", False), ("bybit_seen", []), ("upbit_seen", []),
                     ("upbit_next", 0), ("bt_seen", []), ("up_mk", []), ("up_warn", []), ("up_once", {}),
                     ("up_mk_next", 0), ("recent", []), ("prima_once", {})):
            self.st.setdefault(k, v)
        self.prices: dict[str, float] = {}
        self.funding: dict[str, tuple[int, float, float]] = {}   # inst -> (hora, tasa, horas entre liquidaciones)
        self.vols: dict[str, tuple[int, float | None]] = {}       # inst -> (día, volatilidad diaria)
        self.moves: dict[tuple[str, int], float | None] = {}      # (inst, horas) -> rendimiento (filtro de flujo)
        self.moves_t: dict[tuple[str, int], int] = {}
        self.retail: dict[str, tuple[int, float | None]] = {}     # inst -> (día, cociente del ratio de cuentas)

    def _upbit_once(self, tipo: str, sym: str, now: float) -> bool:
        """El mismo suceso de Upbit (tipo y moneda) cuenta una sola vez en 72 h, venga del aviso o de la lista de
        mercados (22-12: la API de avisos responde 429 a un tercio de las lecturas)."""
        once = {k: v for k, v in self.st["up_once"].items() if now - v < 72 * 3600}
        self.st["up_once"] = once
        if f"{tipo}|{sym}" in once:
            return False
        once[f"{tipo}|{sym}"] = now
        return True

    async def _get(self, url: str, **params):
        r = await self.http.get(url, params=params or None, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        return r.json()

    async def step(self, now: float, needs: set[str], watch: set[str], hl: bool = False,
                   eea: bool = False) -> list[dict]:
        """Lee las fuentes que necesitan las variantes vivas (`needs`) y el funding de las monedas con posición
        (`watch`). Devuelve los sucesos nuevos."""
        tick = (await self._get(f"{OKX}/market/tickers", instType="SWAP"))["data"]
        vols = {}
        for x in tick:
            if x["instId"].endswith("-USDT-SWAP") and x.get("last"):
                self.prices[x["instId"]] = float(x["last"])
                vols[x["instId"]] = float(x.get("volCcy24h") or 0) * float(x["last"])
        if hl:  # una foto de todos los perpetuos de Hyperliquid: precio y funding de esta hora
            try:
                from .hyperliquid import contexts
                hour = int(now) // 3600 * 3600
                for r in await contexts(self.http):
                    px = r["mid"] or r["mark"]
                    if px:
                        self.prices[HL + r["coin"]] = px
                    if r["funding"] is not None:
                        self.funding[HL + r["coin"]] = (hour, r["funding"], 1.0)  # se paga cada hora
                    c = r["coin"]
                    if c[:1] == "k" and c[1:].isupper() and px:  # kPEPE = 1000 PEPE: alias por unidad
                        self.prices[HL + c[1:]] = px / 1000
                        if r["funding"] is not None:
                            self.funding[HL + c[1:]] = (hour, r["funding"], 1.0)
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: Hyperliquid no disponible (%s)", type(e).__name__)
        if eea:  # contado de OKX Europe: precio medio para valorar, ask y bid para comprar y vender
            try:
                for x in (await self._get(EEA_SPOT, instType="SPOT"))["data"]:
                    if not x["instId"].endswith("-USDC"):
                        continue
                    try:
                        b, a = float(x["bidPx"]), float(x["askPx"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if 0 < b < a:
                        i = EEA + x["instId"]
                        self.prices[i], self.prices[i + "@bid"], self.prices[i + "@ask"] = (a + b) / 2, b, a
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: contado de OKX Europe no disponible (%s)", type(e).__name__)
        events: list[dict] = []
        insts = {i for i in watch if not i.startswith((HL, EEA))}
        if "funding" in needs:
            insts |= {i for i, v in vols.items() if v >= MIN_VOL}
        for inst in sorted(insts):
            if self.st["next_check"].get(inst, 0) > now:
                continue
            try:
                d = (await self._get(f"{OKX}/public/funding-rate-history", instId=inst, limit=2))["data"]
            except Exception as e:  # noqa: BLE001
                log.debug("funding %s: %s", inst, e)
                continue
            if d:
                t = int(d[0]["fundingTime"]) // 1000
                gap = max(1.0, (t - int(d[1]["fundingTime"]) // 1000) / 3600) if len(d) > 1 else 8.0
                rate = float(d[0]["realizedRate"] or d[0]["fundingRate"])
                self.funding[inst] = (t, rate, gap)
                self.st["next_check"][inst] = t + gap * 3600 + 60
                if self.st["fund_seen"].get(inst, 0) < t:
                    self.st["fund_seen"][inst] = t
                    if self.st["started"] and vols.get(inst, 0) >= MIN_VOL:
                        events.append({"key": f"funding|{inst}|{t}", "kind": "funding", "sym": inst[:-10], "t": t,
                                       "rate8": rate * 8 / gap})
            await asyncio.sleep(0.12)
        if "listado" in needs:
            try:
                cats = ((await self._get(BINANCE, type=1, catalogId=48, pageNo=1, pageSize=20)).get("data")
                        or {}).get("catalogs") or []
                seen = set(self.st["list_seen"])
                for a in (cats[0]["articles"] if cats else []):
                    key = f"{a['releaseDate']}|{a['title']}"
                    if key in seen:
                        continue
                    self.st["list_seen"].append(key)
                    kind, syms = parse_listing(a["title"])
                    if self.st["started"] and kind:
                        for s in syms:
                            events.append({"key": f"listado|{s}|{a['releaseDate']}", "kind": "listado", "sym": s,
                                           "t": a["releaseDate"] / 1000, "tipo": kind, "title": a["title"][:100]})
                self.st["list_seen"] = self.st["list_seen"][-300:]
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: anuncios de Binance no disponibles (%s)", type(e).__name__)
        if "coinbase" in needs:
            try:
                prods = await self._get(COINBASE)
                seen = set(self.st["cb_seen"])
                first = not seen
                for x in prods:
                    base = (x.get("base_currency") or "").upper()
                    if base and base not in seen:
                        seen.add(base)
                        self.st["cb_seen"].append(base)
                        if not first:  # la primera lectura solo apunta lo que ya hay
                            events.append({"key": f"coinbase|{base}|{int(now)}", "kind": "coinbase", "sym": base,
                                           "t": now, "producto": x.get("id")})
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: productos de Coinbase no disponibles (%s)", type(e).__name__)
        if "bithumb" in needs:
            try:
                mk = await self._get(BITHUMB_MARKETS)
                syms = [m["market"][4:] for m in mk if m.get("market", "").startswith("KRW-")]
                seen = set(self.st["bt_seen"])
                first = not seen
                new = [s for s in syms if s not in seen]
                if new and syms:
                    self.st["bt_seen"] = sorted(seen | set(syms))
                    if not first:  # la primera lectura solo apunta lo que ya hay
                        upbit = {m["market"].split("-")[-1] for m in await self._get(UPBIT_MARKETS)}
                        for s in new:
                            if s in upbit or s in STABLES or s in UPBIT_STABLES:
                                continue  # como en §64: solo las que Upbit no tenía
                            events.append({"key": f"bithumb|{s}|{int(now)}", "kind": "bithumb", "sym": s, "t": now})
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: mercados de Bithumb no disponibles (%s)", type(e).__name__)
        if "bybit" in needs:
            try:
                d = await self._get(BYBIT, locale="en-US", type="new_crypto", limit=20)
                seen = set(self.st["bybit_seen"])
                first = not seen
                for a in ((d.get("result") or {}).get("list") or []):
                    t_ms = int(a.get("publishTime") or a.get("dateTimestamp") or 0)
                    key = f"{t_ms}|{a.get('title', '')}"
                    if key in seen:
                        continue
                    seen.add(key)
                    self.st["bybit_seen"].append(key)
                    kind, syms = parse_bybit(a.get("title", ""))
                    if not first and kind and t_ms:  # la primera lectura solo apunta lo que ya hay
                        for sym in syms:
                            events.append({"key": f"bybit|{sym}|{t_ms}", "kind": "bybit", "sym": sym,
                                           "t": t_ms / 1000, "tipo": kind, "title": a["title"][:100]})
                self.st["bybit_seen"] = self.st["bybit_seen"][-300:]
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: anuncios de Bybit no disponibles (%s)", type(e).__name__)
        if "upbit" in needs and now >= self.st["upbit_next"]:
            self.st["upbit_next"] = now + UPBIT_EVERY
            try:
                r = await self.http.get(UPBIT, params={"os": "web", "page": 1, "per_page": 20, "category": "trade"},
                                        headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
                                        timeout=30)
                from . import upbit_watch  # aquí y no arriba: upbit_watch importa de events
                upbit_watch.count_read(self.ledger, r.status_code, UPBIT_EVERY)
                if r.status_code == 429:
                    self.st["upbit_next"] = now + UPBIT_BACKOFF
                    log.info("sucesos: Upbit pide esperar; vuelve a mirar en %d min", UPBIT_BACKOFF // 60)
                else:
                    items = (r.json().get("data") or {}).get("notices") or []
                    seen = set(self.st["upbit_seen"])
                    first = not seen
                    for a in items:
                        nid = str(a.get("id"))
                        if nid in seen:
                            continue
                        seen.add(nid)
                        self.st["upbit_seen"].append(nid)
                        syms, tipo = parse_upbit(a.get("title", "")), "alta"
                        if not syms:
                            syms, tipo = parse_upbit_risk(a.get("title", "")), "riesgo"
                        when = a.get("first_listed_at") or a.get("listed_at")
                        if first or not syms or not when:  # la primera lectura solo apunta lo que ya hay
                            continue
                        upbit_watch.observe(self.ledger, a, now)  # latencia real (idea upbit-avisos-segundos)
                        t = datetime.fromisoformat(when).timestamp()
                        for sym in [s for s in syms if self._upbit_once(tipo, s, now)]:
                            events.append({"key": f"upbit|{sym}|{nid}", "kind": "upbit", "sym": sym, "t": t,
                                           "tipo": tipo, "krw": "KRW" in a.get("title", ""), "title": a["title"][:100]})
                    self.st["upbit_seen"] = self.st["upbit_seen"][-300:]
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: avisos de Upbit no disponibles (%s)", type(e).__name__)
        if "upbit" in needs and now >= self.st["up_mk_next"]:
            # Segunda vía (22-12): la lista oficial de mercados (api.upbit.com, sin Cloudflare). Mercado nuevo = alta;
            # moneda que pasa a «en vigilancia» (market_event.warning) = riesgo. La hora del suceso es la de detección.
            self.st["up_mk_next"] = now + 60
            try:
                mk = await self._get(UPBIT_MARKETS, is_details="true")
                syms = sorted({m["market"].split("-")[-1] for m in mk})
                warn = sorted({m["market"].split("-")[-1] for m in mk if (m.get("market_event") or {}).get("warning")})
                if syms:
                    first = not self.st["up_mk"]
                    new = set(syms) - set(self.st["up_mk"])
                    flagged = set(warn) - set(self.st["up_warn"])
                    self.st["up_mk"], self.st["up_warn"] = syms, warn
                    if not first:  # la primera lectura solo apunta lo que ya hay
                        for tipo, group in (("alta", new), ("riesgo", flagged)):
                            for s in sorted(group):
                                if s in STABLES or s in UPBIT_STABLES or not self._upbit_once(tipo, s, now):
                                    continue
                                events.append({"key": f"upbit|{s}|mk-{tipo}-{int(now)}", "kind": "upbit", "sym": s,
                                               "t": now, "tipo": tipo, "krw": True, "title": f"lista de mercados: {tipo}"})
            except Exception as e:  # noqa: BLE001
                log.info("sucesos: lista de mercados de Upbit no disponible (%s)", type(e).__name__)
        if "prima" in needs:  # fotos diarias de korea.py: Bithumb (§73, 15:00 UTC) y Coinbase (§75, 00:00 UTC)
            once = {k: v for k, v in self.st["prima_once"].items() if now - v < 7 * DAY}
            for plaza, (kv, up, calm, pre, tag) in PRIMA_PLAZAS.items():
                ps = self.ledger.kv_get(kv) or {}
                if not (ps.get("prem") and ps.get("prev") and now - ps.get("day_ts", 0) < 3600):
                    continue
                for c, r in ps["prem"].items():
                    prev = ps["prev"].get(c)
                    if r >= up and prev is not None and prev < calm and pre + c not in once \
                            and f"{c}-USDT-SWAP" in self.prices:
                        once[pre + c] = now
                        events.append({"key": f"{tag}|{c}|{ps['day']}", "kind": "prima", "sym": c, "t": ps["day_ts"],
                                       "prem": r, "prev": prev, "plaza": plaza})
            self.st["prima_once"] = once
        if "desbloqueo" in needs and now - self.st["unlock_refresh"] > DAY:
            try:
                self.st["unlocks"] = await self._read_unlocks(now)
                self.st["unlock_refresh"] = now
            except Exception:  # noqa: BLE001
                log.exception("sucesos: no se pudo leer el calendario de desbloqueos; se reintenta en 1 h")
                self.st["unlock_refresh"] = now - DAY + 3600
        # 22-12: cada suceso salía una sola vez y las variantes que entran más tarde (entrada_h > 0: s010, s011) no
        # llegaban a verlo a su hora. Se guardan 26 h y se reentregan en cada vuelta; cada variante ya lleva sus atendidos.
        recent = [e for e in self.st["recent"] if now - e["t"] < 26 * 3600]
        keys = {e["key"] for e in recent}
        new_keys = {e["key"] for e in events}
        recent += [e for e in events if e["key"] not in keys]
        self.st["recent"] = recent[-500:]
        events += [dict(e) for e in recent if e["key"] not in new_keys]
        if "desbloqueo" in needs:
            events += [dict(u) for u in self.st["unlocks"]]  # programados: cada variante decide si toca
        self.st["started"] = True
        self.ledger.kv_set("events.hub", self.st)
        return events

    async def daily_vol(self, inst: str, now: float) -> float | None:
        """Volatilidad diaria (desviación de los rendimientos de 20 días cerrados), una vez al día por moneda."""
        day = int(now) // DAY
        c = self.vols.get(inst)
        if c and c[0] == day:
            return c[1]
        try:
            d = (await self._get(f"{OKX}/market/history-candles", instId=inst, bar="1Dutc", limit=22))["data"]
            closes = np.array([float(x[4]) for x in reversed(d[1:])])  # sin la vela de hoy, sin cerrar
            vol = float(np.std(np.diff(np.log(closes)), ddof=1)) if len(closes) >= 10 else None
        except Exception as e:  # noqa: BLE001
            log.debug("volatilidad %s: %s", inst, e)
            vol = None
        self.vols[inst] = (day, vol)
        return vol

    async def past_move(self, inst: str, now: float, hours: float) -> float | None:
        """Rendimiento de las últimas `hours` horas con velas de 1 h cerradas de OKX (una vez por hora y moneda)."""
        h = max(1, int(round(hours)))
        key = (inst, h)
        c = self.moves_t.get(key)
        if c == int(now) // 3600:
            return self.moves.get(key)
        try:
            d = (await self._get(f"{OKX}/market/history-candles", instId=inst, bar="1H", limit=h + 2))["data"]
            closes = [float(x[4]) for x in d[1:]]  # sin la vela en curso; de la más nueva a la más vieja
            mv = closes[0] / closes[h] - 1 if len(closes) > h else None
        except Exception as e:  # noqa: BLE001
            log.debug("flujo %s: %s", inst, e)
            mv = None
        self.moves[key], self.moves_t[key] = mv, int(now) // 3600
        return mv

    async def retail_ratio(self, inst: str, now: float) -> float | None:
        """Ratio de cuentas largas/cortas de OKX del último día UTC cerrado entre su mediana de los 30 anteriores
        (filtro `minoristas`, §94). Una lectura por día y moneda."""
        day = int(now) // DAY
        c = self.retail.get(inst)
        if c and c[0] == day:
            return c[1]
        q = None
        try:
            d = (await self._get(f"{OKX}/rubik/stat/contracts/long-short-account-ratio-contract", instId=inst,
                                 period="1D", limit=40))["data"]
            rows = sorted(((int(x[0]) // 1000, float(x[1])) for x in d if float(x[1]) > 0), reverse=True)
            rows = [v for t, v in rows if t < day * DAY]   # solo días cerrados, del más nuevo al más viejo
            if len(rows) >= 16:
                q = rows[0] / float(np.median(rows[1:31]))
        except Exception as e:  # noqa: BLE001
            log.debug("posición %s: %s", inst, e)
        self.retail[inst] = (day, q)
        return q

    async def _read_unlocks(self, now: float) -> list[dict]:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "edge_lab.events", str(int(now)),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        out, err = await asyncio.wait_for(proc.communicate(), timeout=1800)
        if proc.returncode != 0:
            raise RuntimeError(err.decode()[-300:])
        return json.loads(out)


def okx_inst(sym: str) -> str:
    return f"{sym}-USDT-SWAP"


# --- una variante -----------------------------------------------------------------------------------------------
class EventVariant:
    def __init__(self, name: str, title: str, subtitle: str, params: dict, ledger: Ledger, capital: float,
                 taker_fee: float, notify: Callable[[str], None] | None = None, maker_fee: float = 0.0002):
        self.name = name
        self.title = title
        self.subtitle = subtitle
        self.p = params
        self.ledger = ledger
        self.fee = taker_fee
        self.maker_fee = maker_fee
        self.notify = notify or (lambda msg: None)
        self.account = ledger.account(name, capital)
        self.account.allow_short = True
        self.hl = params.get("exchange") == "hyperliquid"
        if self.hl:  # precios, comisiones y funding de Hyperliquid (donde se podría operar desde España)
            self.fee, self.maker_fee = HL_TAKER, HL_MAKER
        self.eea = params.get("exchange") == "okx_eea_contado"
        if self.eea:  # contado de OKX Europe: solo largos, comisiones de contado de la cuenta
            self.fee, self.maker_fee = EEA_TAKER, EEA_MAKER
            self.account.allow_short = False
        self.btc = self._i("BTC")
        self.st: dict = ledger.kv_get(f"{name}.state", {}) or {}
        for k, v in (("open", {}), ("done", []), ("missed", 0), ("last_px", {}), ("born", time.time()),
                     ("pending", {})):
            self.st.setdefault(k, v)
        self.halted = bool(ledger.kv_get(f"{name}.halted", False))

    def _i(self, sym: str) -> str:
        if self.eea:
            return f"{EEA}{sym}-USDC"
        return HL + sym if self.hl else okx_inst(sym)

    @property
    def source(self) -> str:
        return self.p["fuente"]

    def wants(self, ev: dict) -> int | None:
        """Sentido (+1 largo, −1 corto) si el suceso le interesa; None si no."""
        p = self.p
        if ev["kind"] != p["fuente"]:
            return None
        if ev["kind"] == "funding":
            if abs(ev["rate8"]) < p["umbral"]:
                return None
            if p["lado"] == "contra":
                return -1 if ev["rate8"] > 0 else 1
        elif ev["kind"] in ("listado", "bybit"):
            if p.get("tipo_listado", "ambos") not in ("ambos", ev["tipo"]):
                return None
        elif ev["kind"] == "upbit":
            if p.get("tipo_upbit", "alta") != ev.get("tipo", "alta"):
                return None
        elif ev["kind"] == "prima":
            plaza = p.get("plaza", "bithumb")
            if ev.get("plaza", "bithumb") != plaza or ev["prem"] < p.get("umbral", PRIMA_PLAZAS[plaza][1]):
                return None
        elif ev["kind"] == "desbloqueo":
            size = ev["size"].get(p.get("grupo", "todos"), 0.0)
            if size < p["umbral"]:
                return None
        return 1 if p["lado"] == "largo" else -1

    def due(self, events: list[dict], now: float) -> set[str]:
        """Monedas en las que puede entrar ahora (para pedir su volatilidad antes de `process`)."""
        if (self.p.get("tamano") != "volatilidad" and "flujo_h" not in self.p and "minoristas" not in self.p) \
                or self.halted:
            return set()
        done = set(self.st["done"])
        return {okx_inst(e['sym']) for e in events if e["key"] not in done and self.wants(e) is not None
                and 0 <= now - (e["t"] + self.p["entrada_h"] * 3600) <= ENTRY_WINDOW[e["kind"]]}

    def notional(self, inst: str, vols: dict) -> float | None:
        if self.p.get("tamano") != "volatilidad":
            return 10.0
        v = (vols.get(inst) or (None, None))[1]
        if not v:
            return None  # sin volatilidad no se puede dimensionar: no entra
        return float(min(10.0, max(2.5, 10.0 * TARGET_VOL / v)))

    def day_loss(self, now: float, px: dict | None = None) -> float:
        """Pérdida del día UTC: equity ahora (con los precios de esta vuelta) frente a la del principio del día."""
        start = self.st.get("day_start")
        today = int(now) // DAY
        eq = self.account.equity({**self.prices(), **{i: p for i, p in (px or {}).items() if i in self.account.positions}})
        if not start or start[0] != today:
            self.st["day_start"] = start = [today, eq]
        return eq / start[1] - 1

    def watch(self) -> set[str]:
        out = {self._i(x['sym']) for x in self.st["open"].values()}
        out |= {self._i(x['ev']['sym']) for x in self.st["pending"].values()}
        if any(x.get("btc_qty") for x in self.st["open"].values()):
            out.add(self.btc)
        return out

    def flow_blocks(self, sym: str, side: int, moves: dict) -> bool:
        """Filtro de flujo: True si la moneda se ha movido en contra del lado más de lo permitido (sin dato: False)."""
        if "flujo_h" not in self.p:
            return False
        mv = moves.get((okx_inst(sym), max(1, int(round(self.p["flujo_h"])))))
        return mv is not None and side * mv <= -self.p["flujo_contra_max"]

    def retail_blocks(self, sym: str, retail: dict) -> str | None:
        """Filtro de posición (§94): motivo para no entrar, o None si entra."""
        if "minoristas" not in self.p:
            return None
        q = (retail.get(okx_inst(sym)) or (None, None))[1]
        if q is None:
            return "sin dato de posición"
        return None if q >= self.p["minoristas"] else f"las cuentas no están muy largas (cociente {q:.2f})"

    def process(self, events: list[dict], px: dict[str, float], funding: dict, now: float,
                vols: dict | None = None, moves: dict | None = None, retail: dict | None = None) -> None:
        self._funding(px, funding)
        vols = vols or {}
        moves = moves or {}
        retail = retail or {}
        stop_day = self.p.get("perdida_dia_max") and self.day_loss(now, px) <= -self.p["perdida_dia_max"]
        done = set(self.st["done"])
        cap = int(self.p.get("max_abiertas", 5))
        limit = self.p.get("orden") == "limite"
        wait = self.p.get("espera_limite_h", 1.0) * 3600
        for key, pe in list(self.st["pending"].items()):  # entradas límite esperando
            inst = self._i(pe['ev']['sym'])
            if self.halted or now > pe["until"]:
                self.st["pending"].pop(key)
                self.st["missed"] += 0 if self.halted else 1
            elif inst in px and pe["side"] * (pe["limit"] - px[inst]) >= pe["limit"] * CROSS \
                    and (not self.p.get("cubrir_btc") or self.btc in px):
                self.st["pending"].pop(key)
                self._open(pe["ev"], pe["side"], px, now, fill=pe["limit"], size=pe.get("size", 10.0))
        for ev in sorted(events, key=lambda e: e["t"]):
            if ev["key"] in done or ev["key"] in self.st["open"] or ev["key"] in self.st["pending"]:
                continue
            side = self.wants(ev)
            if side is None:
                continue
            entry_t = ev["t"] + self.p["entrada_h"] * 3600
            if now < entry_t:
                continue  # todavía no toca (desbloqueos programados)
            inst = self._i(ev['sym'])
            # 22-12: una posición por moneda, como funding_extreme. Cada liquidación de funding (cada hora en algunas
            # monedas) es un suceso nuevo y s005 llegó a tener 4 posiciones en O (40 $ de 100).
            if any(x["sym"] == ev["sym"] for x in self.st["open"].values()) or \
                    any(x["ev"]["sym"] == ev["sym"] for x in self.st["pending"].values()):
                self.st["done"].append(ev["key"])
                done.add(ev["key"])
                self.st["dup"] = self.st.get("dup", 0) + 1   # ya dentro de esa moneda: no cuenta como perdido
                continue
            late = now - entry_t > ENTRY_WINDOW[ev["kind"]]
            hedge = bool(self.p.get("cubrir_btc"))
            busy = len(self.st["open"]) + len(self.st["pending"])
            size = self.notional(okx_inst(ev['sym']), vols)
            if not late and not self.halted and self.flow_blocks(ev["sym"], side, moves):
                self.st["done"].append(ev["key"])
                done.add(ev["key"])
                self.st["filtered"] = self.st.get("filtered", 0) + 1  # apartado por el filtro de flujo
                self.ledger.event("info", self.name, f"no entra en {ev['sym']}: el flujo de las últimas "
                                  f"{self.p['flujo_h']:g} h va en contra", now)  # sin aviso por Telegram
                continue
            why = None if late or self.halted else self.retail_blocks(ev["sym"], retail)
            if why:
                self.st["done"].append(ev["key"])
                done.add(ev["key"])
                k = "no_data" if why.startswith("sin dato") else "filtered"
                self.st[k] = self.st.get(k, 0) + 1
                self.ledger.event("info", self.name, f"no entra en {ev['sym']}: {why}", now)
                continue
            if (self.halted or late or inst not in px or (hedge and self.btc not in px) or busy >= cap or stop_day
                    or size is None):
                self.st["done"].append(ev["key"])
                done.add(ev["key"])
                if not self.halted and entry_t >= self.st["born"]:  # lo anterior a la variante no cuenta
                    self.st["missed"] += 1
                continue
            if limit:  # orden límite al último precio; se ejecuta si el precio la atraviesa
                self.st["pending"][ev["key"]] = {"ev": ev, "side": side, "limit": px[inst], "until": now + wait,
                                                 "size": size}
                self.st["done"].append(ev["key"])
            else:
                self._open(ev, side, px, now, size=size)
            done.add(ev["key"])
        for key, pos in list(self.st["open"].items()):
            inst = self._i(pos['sym'])
            if inst not in px or (pos["btc_qty"] and self.btc not in px):
                continue
            move = pos["side"] * (px[inst] / pos["px"] - 1)
            why = ("halt" if self.halted else
                   "stop" if self.p.get("stop") and move <= -self.p["stop"] else
                   "plazo" if now >= pos["t"] + self.p["plazo_h"] * 3600 else None)
            if why in ("halt", "stop") or (why and not limit):
                self._close(key, px, now, why)  # el stop y el freno, siempre a mercado
            elif why:
                if "exit_limit" not in pos:
                    pos["exit_limit"], pos["exit_until"] = px[inst], now + wait
                elif -pos["side"] * (pos["exit_limit"] - px[inst]) >= pos["exit_limit"] * CROSS:
                    self._close(key, px, now, "plazo (límite)", fill=pos["exit_limit"])
                elif now > pos["exit_until"]:
                    self._close(key, px, now, "plazo (límite sin ejecutar: a mercado)")
        for x in self.st["open"].values():
            for inst in (self._i(x['sym']), self.btc):
                if inst in px:
                    self.st["last_px"][inst] = px[inst]
        if not self.halted and self.account.equity(self.prices()) <= self.account.start_capital * (1 + HALT_DD):
            self.halted = True
            self.ledger.kv_set(f"{self.name}.halted", True)
            self._event(f"freno: la cuenta ha caído un {-HALT_DD:.0%}; no abre más", now)
        self.st["done"] = self.st["done"][-1000:]
        self.ledger.kv_set(f"{self.name}.state", self.st)
        self.ledger.save_account(self.account)

    def _funding(self, px: dict, funding: dict) -> None:
        for pos in self.st["open"].values():
            legs = [(self._i(pos['sym']), pos["side"] * pos["qty"])]
            if pos["btc_qty"]:
                legs.append((self.btc, -pos["side"] * pos["btc_qty"]))
            for inst, qty in legs:
                f = funding.get(inst)
                if f and f[0] > pos["fund_t"].get(inst, pos["t"]):
                    amount = qty * px.get(inst, 0.0) * f[1]  # los largos pagan si la tasa es positiva
                    self.account.charge(amount)
                    pos["funding"] -= amount
                    pos["fund_t"][inst] = f[0]

    def _open(self, ev: dict, side: int, px: dict, now: float, fill: float | None = None, size: float = 10.0) -> None:
        inst = self._i(ev['sym'])
        notional = size
        price = fill or (px.get(inst + "@ask", px[inst]) if self.eea else px[inst])
        rate = self.maker_fee if fill else self.fee + SLIP
        qty = notional / price
        f1 = self.account.apply_fill("buy" if side > 0 else "sell", inst, qty, price, rate)
        self.ledger.record_fill(self.name, inst, "buy" if side > 0 else "sell", qty, price, f1,
                                "maker" if fill else "taker", now, note=ev["key"][:80])
        bqty = 0.0
        if self.p.get("cubrir_btc"):
            bqty = notional / px[self.btc]
            f2 = self.account.apply_fill("sell" if side > 0 else "buy", self.btc, bqty, px[self.btc], self.fee)
            self.ledger.record_fill(self.name, self.btc, "sell" if side > 0 else "buy", bqty, px[self.btc], f2, "taker", now,
                                    note=f"cobertura {ev['sym']}")
        self.st["open"][ev["key"]] = {"sym": ev["sym"], "side": side, "t": now, "px": price, "qty": qty,
                                      "in_cost": rate, "notional": notional,
                                      "btc_px": px.get(self.btc) if bqty else None, "btc_qty": bqty, "funding": 0.0,
                                      "fund_t": {}, "ev_t": ev["t"]}
        self.st["done"].append(ev["key"])
        self._event(f"{'largo' if side > 0 else 'corto'} {inst}{' + BTC' if bqty else ''} por {ev['kind']} "
                    f"({ev['key'].split('|')[-1] if ev['kind'] != 'desbloqueo' else utc_day(ev['t'])})", now)

    def _close(self, key: str, px: dict, now: float, why: str, fill: float | None = None) -> None:
        pos = self.st["open"].pop(key)
        inst = self._i(pos['sym'])
        side = pos["side"]
        price = fill or (px.get(inst + "@bid", px[inst]) if self.eea else px[inst])
        rate = self.maker_fee if fill else self.fee + SLIP
        f1 = self.account.apply_fill("sell" if side > 0 else "buy", inst, pos["qty"], price, rate)
        self.ledger.record_fill(self.name, inst, "sell" if side > 0 else "buy", pos["qty"], price, f1,
                                "maker" if fill else "taker", now, note=why)
        gross = side * (price / pos["px"] - 1)
        cost = pos.get("in_cost", self.fee + SLIP) + rate
        if pos["btc_qty"]:
            f2 = self.account.apply_fill("buy" if side > 0 else "sell", self.btc, pos["btc_qty"], px[self.btc], self.fee)
            self.ledger.record_fill(self.name, self.btc, "buy" if side > 0 else "sell", pos["btc_qty"], px[self.btc], f2,
                                    "taker", now, note=why)
            gross -= side * (px[self.btc] / pos["btc_px"] - 1)
            cost += 2 * self.fee
        notional = pos.get("notional", 10.0)
        net = gross - cost + pos["funding"] / notional
        self.ledger.record_round_trip(
            strategy=self.name, inst=inst, day=utc_day(pos["t"]), status="closed", entry_ts=pos["t"], exit_ts=now,
            entry_px=pos["px"], exit_px=price, qty=pos["qty"], gross_ret=gross, net_ret=net, fees=cost * notional,
            ideal_ret=gross, note=f"{why} · {key[:60]}")
        for i in (inst, self.btc):
            if i not in self.account.positions:
                self.st["last_px"].pop(i, None)
        self._event(f"cierre {inst} ({why}): {net:+.2%}", now)

    def close_retired(self, inst: str, px: float, now: float, reason: str = "retirado") -> bool:
        """Contrato retirado: cierra a mercado al último precio conocido (31-12-2026, `edge_lab/retired.py`)."""
        for key, pos in list(self.st["open"].items()):
            if self._i(pos["sym"]) != inst:
                continue
            pxd = {inst: px, inst + "@bid": px}
            if pos.get("btc_qty"):
                b = self.st["last_px"].get(self.btc)
                if b is None:
                    return False
                pxd[self.btc] = b
            self._close(key, pxd, now, reason)
            self.ledger.kv_set(f"{self.name}.state", self.st)
            self.ledger.save_account(self.account)
            return True
        return False

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", self.name, msg)
        self.ledger.event("info", self.name, msg, ts)
        self.notify(f"🧬 {self.title}: {msg}")

    def prices(self) -> dict[str, float]:
        return {i: self.st["last_px"][i] for i in self.account.positions if i in self.st["last_px"]}

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(self.name)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        med = float(np.median([t["net_ret"] for t in trips])) if trips else None
        return {
            "title": self.title, "subtitle": self.subtitle, "trades": stats, "halted": self.halted,
            "positions": [{"inst": self._i(x['sym']), "side": "largo" if x["side"] > 0 else "corto",
                           "px": x["px"], "cubierta": bool(x["btc_qty"])} for x in self.st["open"].values()],
            "missed": self.st["missed"], "filtered": self.st.get("filtered", 0), "no_data": self.st.get("no_data", 0), "params": self.p, "round_trips": trips[:15],
            "criteria": [
                {"label": "≥ 40 sucesos cerrados", "ok": stats["n"] >= 40, "value": stats["n"], "fmt": "num"},
                {"label": "Media neta por suceso > 0", "ok": stats["expectancy"] is not None
                 and stats["expectancy"] > 0, "value": stats["expectancy"]},
                {"label": "Mediana > 0", "ok": med is not None and med > 0, "value": med},
            ],
        }


# --- proceso hijo: calendario de desbloqueos con su tipo (python -m edge_lab.events <ahora>) --------------------
LABEL_RE = re.compile(r"from (.+?) on \{timestamp\}")


def _get(url: str, **params):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{url}?{q}" if q else url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def unlock_events(d: dict, by_id: dict, by_addr: dict, perps: set[str], now: float) -> list[dict]:
    """Cliffs de un calendario de DefiLlama en los próximos 30 días (y los 14 anteriores), con el tamaño por grupo
    respecto al maxSupply. Mismo filtro que research/token_unlocks.py: fuera el primer cliff de la moneda."""
    md = d.get("metadata") or {}
    sym = by_id.get(d.get("gecko_id") or "")
    tok = md.get("token") or ""
    if not sym and tok.startswith("coingecko:"):
        sym = by_id.get(tok.split(":", 1)[1])
    if not sym and ":" in tok:
        sym = by_addr.get(tok.split(":", 1)[1].lower())
    supply = (d.get("supplyMetrics") or {}).get("maxSupply") or 0
    cl = [e for e in md.get("events", []) if e.get("unlockType") == "cliff" and e.get("timestamp")]
    if not sym or not supply or not cl or f"{sym}-USDT-SWAP" not in perps:
        return []
    cats = d.get("categories") or {}
    first = min(int(e["timestamp"]) // DAY * DAY for e in cl)
    days: dict[int, dict[str, float]] = {}
    for e in cl:
        day = int(e["timestamp"]) // DAY * DAY
        if day == first or not now - 14 * DAY < day < now + 30 * DAY:
            continue
        c = e.get("category")
        if not c or c == "Uncategorized":
            m = LABEL_RE.search(e.get("description") or "")
            c = next((k for k, labels in cats.items() if m and m.group(1) in labels), None)
        n = sum(e.get("noOfTokens") or [0]) / supply
        g = days.setdefault(day, {"todos": 0.0, "insiders": 0.0, "otros": 0.0})
        g["todos"] += n
        if c in INSIDER:
            g["insiders"] += n
        elif c:
            g["otros"] += n
    return [{"key": f"desbloqueo|{sym}|{day}", "kind": "desbloqueo", "sym": sym, "t": day, "size": g}
            for day, g in days.items() if g["todos"] >= MIN_UNLOCK]


def read_unlocks(now: float) -> list[dict]:
    protos = _get(f"{DL}/emissionsProtocolsList")
    cg = _get(CG, include_platform="true")
    by_id = {c["id"]: c["symbol"].upper() for c in cg}
    by_addr: dict[str, str] = {}
    for c in cg:
        for a in (c.get("platforms") or {}).values():
            if a:
                by_addr.setdefault(a.lower(), c["symbol"].upper())
    del cg
    perps = {x["instId"] for x in _get(f"{OKX}/public/instruments", instType="SWAP")["data"]}
    out: dict[str, dict] = {}
    for pr in protos:
        try:
            d = _get(f"{DL}/emissions/{pr}")
        except Exception:  # noqa: BLE001
            continue
        for ev in unlock_events(d, by_id, by_addr, perps, now):
            if ev["key"] not in out or ev["size"]["todos"] > out[ev["key"]]["size"]["todos"]:
                out[ev["key"]] = ev
        del d
        time.sleep(0.3)
    return list(out.values())


if __name__ == "__main__":
    print(json.dumps(read_unlocks(float(sys.argv[1]) if len(sys.argv) > 1 else time.time())))
