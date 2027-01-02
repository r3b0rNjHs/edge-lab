"""Listados de Binance en papel: ¿devuelve el precio en OKX lo que sube con el anuncio? (idea `listado-binance-devolucion`).

Base: research/listing_binance.py (RESULTS §33). Comprar en OKX tras un listado de Binance ganaba hasta 2025 y en 2026
perdía (4 h: −2,8 % el largo). La idea contraria —vender— salió de mirar esos datos, así que solo vale probarla hacia
delante, con anuncios posteriores al arranque. Esto es esa prueba, con la regla fijada antes en research/ideas.json.

Regla: cada 60 s se lee la primera página del catálogo 48 de Binance. Cuentan los títulos que empiezan por «Binance Will
List» o «Binance Futures Will Launch»; monedas del título con perpetuo USDT en OKX. Si se ve más de 5 min después de la
publicación, no se entra. Apuesta principal (la única que mueve el capital): CORTO 4 h, 10 $ por moneda, como mucho 10 a
la vez, al precio last de OKX al verlo. A la sombra, sin capital, se apuntan largo y corto a 15 min, 1 h y 4 h.
Costes: comisión taker + 5 pb de deslizamiento por lado.
"""

from __future__ import annotations

import logging
import re
from typing import Callable

import numpy as np

from ..ledger import Ledger
from ..metrics import trade_stats
from .common import utc_day

log = logging.getLogger(__name__)

NAME = "listing_binance"
OKX = "https://www.okx.com/api/v5"
BINANCE = "https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
HOLD = 4 * 3600
SHADOW_H = {"15 min": 15 * 60, "1 h": 3600, "4 h": 4 * 3600}
MAX_LAG = 300
MAX_POS = 10
SLIP = 0.0005
MIN_TRADES = 40
MAX_DD = -0.25


def parse_title(title: str) -> list[str]:
    if title.startswith("Binance Will List"):
        syms = re.findall(r"\(([A-Z0-9]{2,15})\)", title)
    elif title.startswith("Binance Futures Will Launch"):
        syms = re.findall(r"\b([A-Z0-9]{2,20})USDT\b", title)
    else:
        return []
    return list(dict.fromkeys(syms))


class ListingBinanceStrategy:
    def __init__(self, ledger: Ledger, http, capital: float, taker_fee: float,
                 notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.http = http
        self.notify = notify or (lambda msg: None)
        self.cost_side = taker_fee + SLIP
        self.account = ledger.account(NAME, capital)
        self.account.allow_short = True
        self.st: dict = ledger.kv_get(f"{NAME}.state", {}) or {}
        self.st.setdefault("seen", [])      # títulos+hora ya vistos
        self.st.setdefault("open", {})      # inst -> {t, px, qty, title}
        self.st.setdefault("shadow", [])    # pendientes: {inst, t, px, h, exit}
        self.st.setdefault("shadow_done", [])  # {inst, t, h, ret} (largo, bruto)
        self.st.setdefault("last_px", {})
        self.st.setdefault("skipped", 0)

    # --- red ------------------------------------------------------------------------------------------------------
    async def articles(self) -> list[tuple[str, float]]:
        r = await self.http.get(BINANCE, params={"type": 1, "catalogId": 48, "pageNo": 1, "pageSize": 20},
                                headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        cats = (r.json().get("data") or {}).get("catalogs") or []
        return [(a["title"], a["releaseDate"] / 1000) for a in (cats[0]["articles"] if cats else [])]

    async def okx_prices(self) -> dict[str, float]:
        r = await self.http.get(f"{OKX}/market/tickers", params={"instType": "SWAP"}, timeout=15)
        return {x["instId"]: float(x["last"]) for x in r.json().get("data", [])
                if x["instId"].endswith("-USDT-SWAP") and x.get("last")}

    async def step(self, now: float) -> None:
        try:
            arts = await self.articles()
        except Exception as e:  # noqa: BLE001 — se cuenta para verlo en el panel (revisión del 02-01-2027: ¿sigue llegando Binance?)
            self.st["read_err"] = self.st.get("read_err", 0) + 1
            self.st["last_err"] = f"{type(e).__name__}: {str(e)[:100]}"
            raise
        # 02-01-2027: una lista vacía no es lo mismo que «no hay anuncios nuevos» (el catálogo siempre trae los últimos 20):
        # si Binance deja de responder desde España sin dar error, se ve aquí
        if arts:
            self.st["read_ok"] = self.st.get("read_ok", 0) + 1
            self.st["last_ok"] = now
            self.st["newest_art"] = max(t for _, t in arts)
        else:
            self.st["read_empty"] = self.st.get("read_empty", 0) + 1
        px = await self.okx_prices()
        self.process(arts, px, now)

    # --- lógica (sin red, para los tests) --------------------------------------------------------------------------
    def process(self, arts: list[tuple[str, float]], px: dict[str, float], now: float) -> None:
        first_run = not self.st["seen"]
        seen = set(self.st["seen"])
        for title, t in arts:
            key = f"{int(t)}|{title}"
            if key in seen:
                continue
            self.st["seen"].append(key)
            syms = parse_title(title)
            if first_run or not syms:
                continue
            if now - t > MAX_LAG:
                self.st["skipped"] += 1
                log.info("[%s] anuncio visto tarde (%.0f s), no se entra: %s", NAME, now - t, title)
                continue
            for s in syms:
                inst = f"{s}-USDT-SWAP"
                if inst not in px:
                    continue
                for name, h in SHADOW_H.items():
                    self.st["shadow"].append({"inst": inst, "t": now, "px": px[inst], "h": name, "exit": now + h})
                if inst not in self.st["open"] and len(self.st["open"]) < MAX_POS:
                    self._open(inst, px[inst], title, now)
        self.st["seen"] = self.st["seen"][-300:]
        for inst in self.st["open"]:
            if inst in px:
                self.st["last_px"][inst] = px[inst]
        keep = []
        for sh in self.st["shadow"]:
            if now >= sh["exit"] and sh["inst"] in px:
                self.st["shadow_done"].append({"inst": sh["inst"], "t": sh["t"], "h": sh["h"],
                                               "ret": px[sh["inst"]] / sh["px"] - 1})
            else:
                keep.append(sh)
        self.st["shadow"] = keep
        for inst, pos in list(self.st["open"].items()):
            if now >= pos["t"] + HOLD and inst in px:
                self._close(inst, px[inst], now)
        self._save()

    def _open(self, inst: str, px: float, title: str, now: float) -> None:
        qty = self.account.start_capital / MAX_POS / px
        fee = self.account.apply_fill("sell", inst, qty, px, self.cost_side)
        self.ledger.record_fill(NAME, inst, "sell", qty, px, fee, "taker", now, note=title[:80])
        self.st["open"][inst] = {"t": now, "px": px, "qty": qty, "title": title}
        self.st["last_px"][inst] = px
        self._event(f"corto {inst} a {px:g} tras «{title[:70]}»; cierre en 4 h", now)

    def _close(self, inst: str, px: float, now: float) -> None:
        pos = self.st["open"].pop(inst)
        fee = self.account.apply_fill("buy", inst, pos["qty"], px, self.cost_side)
        self.ledger.record_fill(NAME, inst, "buy", pos["qty"], px, fee, "taker", now, note="4 h")
        gross = -(px / pos["px"] - 1)
        net = gross - 2 * self.cost_side
        self.ledger.record_round_trip(
            strategy=NAME, inst=inst, day=utc_day(pos["t"]), status="closed", entry_ts=pos["t"], exit_ts=now,
            entry_px=pos["px"], exit_px=px, qty=pos["qty"], gross_ret=gross, net_ret=net,
            fees=2 * self.cost_side * pos["qty"] * pos["px"], ideal_ret=gross, note=f"short 4 h · {pos['title'][:60]}")
        self.st["last_px"].pop(inst, None)
        self._event(f"cierre {inst} a {px:g}: {net:+.2%}", now)

    def _save(self) -> None:
        self.ledger.kv_set(f"{NAME}.state", self.st)
        self.ledger.save_account(self.account)

    def _event(self, msg: str, ts: float) -> None:
        log.info("[%s] %s", NAME, msg)
        self.ledger.event("info", NAME, msg, ts)
        self.notify(f"📣 {msg}")

    def prices(self) -> dict[str, float]:
        return {i: self.st["last_px"][i] for i in self.account.positions if i in self.st["last_px"]}

    def shadow_table(self) -> list[dict]:
        out = []
        for h in SHADOW_H:
            r = np.array([x["ret"] for x in self.st["shadow_done"] if x["h"] == h])
            for side, sgn in (("largo", 1), ("corto", -1)):
                net = sgn * r - 2 * self.cost_side
                out.append({"h": h, "lado": side, "n": len(r),
                            "media": float(net.mean()) if len(r) else None,
                            "mediana": float(np.median(net)) if len(r) else None})
        return out

    def summary(self, now: float) -> dict:
        trips = self.ledger.round_trips(NAME)
        stats = trade_stats([t["net_ret"] for t in reversed(trips)])
        eq = self.ledger.equity_series(NAME)
        peak, dd = 0.0, 0.0
        for _, v in eq:
            peak = max(peak, v)
            dd = min(dd, v / peak - 1) if peak else dd
        days: dict = {}
        for t in trips:
            days.setdefault(t["day"], []).append(t["net_ret"])
        dm = np.array([np.mean(v) for v in days.values()])
        tday = float(dm.mean() / (dm.std(ddof=1) / np.sqrt(len(dm)))) if len(dm) > 1 and dm.std() > 0 else None
        med = float(np.median([t["net_ret"] for t in trips])) if trips else None
        return {
            "title": "📣 Listados de Binance",
            "subtitle": "Tras un anuncio de listado en Binance, corto 4 h en el perpetuo de OKX (a la sombra: largo y corto a 15 min, 1 h y 4 h)",
            "trades": stats,
            "positions": [{"inst": i, "side": "corto", "px": p["px"], "hasta": p["t"] + HOLD}
                          for i, p in self.st["open"].items()],
            "shadow": self.shadow_table(),
            "skipped_late": self.st["skipped"],
            "lectura": {"bien": self.st.get("read_ok", 0), "vacias": self.st.get("read_empty", 0),
                        "errores": self.st.get("read_err", 0), "ultimo_error": self.st.get("last_err"),
                        "ultima_bien": self.st.get("last_ok"), "anuncio_mas_nuevo": self.st.get("newest_art"),
                        "vistos": len(self.st["seen"])},
            "round_trips": trips[:15],
            "criteria": [
                {"label": f"≥ {MIN_TRADES} sucesos cerrados (~1 año)", "ok": stats["n"] >= MIN_TRADES,
                 "value": stats["n"], "fmt": "num"},
                {"label": "Gana después de costes (media por suceso > 0)",
                 "ok": stats["expectancy"] is not None and stats["expectancy"] > 0, "value": stats["expectancy"]},
                {"label": "Mediana > 0", "ok": med is not None and med > 0, "value": med},
                {"label": "t ≥ 2 con las medias de cada día", "ok": tday is not None and tday >= 2,
                 "value": tday, "fmt": "num"},
                {"label": "Peor caída mejor que −25 %", "ok": dd > MAX_DD, "value": dd},
            ],
        }
