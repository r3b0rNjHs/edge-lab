"""Contratos retirados (tarea `instrumento-retirado`, 31-12-2026).

El 30-12 OKX retiró el perpetuo de INIT con una posición dentro de diez versiones de microtransacciones. El precio solo estaba en
memoria y se perdió en el reinicio siguiente: desde entonces esas versiones no apuntaban su capital y el freno de la cuenta (−20 %)
no miraba nada. Aquí:

1. `RetiredWatch.remember()` guarda en disco (kv `retired.last_px`) el último precio de cada posición abierta.
2. `RetiredWatch.check()`, cada 10 min con la lista de contratos vivos de cada sitio:
   - si un contrato con posición ya no está, la estrategia la cierra al último precio conocido, con el motivo «retirado»;
   - si el sitio anuncia la hora de retirada (`expTime` de OKX), no se abre nada en las 24 h anteriores y se cierra 1 h antes.
3. `RetiredWatch.stale()` avisa si una estrategia pasa 1 h con posiciones y sin poder calcular su capital.

Sitios: perpetuos de OKX (`-SWAP`), X-Perps de OKX Europe (`_UM_XPERP`) y Hyperliquid (`HL:`, `isDelisted`). Kraken y el contado de
OKX Europe quedan pendientes (ROADMAP). Una estrategia sabe cerrar si tiene `close_retired(inst, px, now, reason)`.
"""
from __future__ import annotations

import logging
from typing import Callable

log = logging.getLogger(__name__)

BLOCK_BEFORE = 24 * 3600  # sin abrir en las 24 h anteriores a la retirada
CLOSE_BEFORE = 3600  # y cerrar 1 h antes
STALE_SECS = 3600
KV = "retired.last_px"


def venue_of(inst: str) -> str | None:
    if inst.startswith("HL:"):
        return "hl"
    if "_UM_XPERP" in inst:
        return "xperp"
    if inst.endswith("-SWAP"):
        return "okx_swap"
    return None


def okx_rows(rows: list[dict]) -> tuple[set[str], dict[str, float]]:
    """Contratos vivos y hora de retirada (s) de los que la anuncian, de una respuesta de public/instruments."""
    live, exp = set(), {}
    for r in rows:
        if r.get("state") not in ("live", "suspend", "preopen"):
            continue
        live.add(r["instId"])
        e = r.get("expTime")
        if e not in (None, ""):
            exp[r["instId"]] = float(e) / 1000
    return live, exp


def hl_rows(meta_by_dex: dict[str, list[dict]]) -> set[str]:
    """Mercados vivos de Hyperliquid como «HL:<nombre>» (los de xyz ya traen «xyz:» en el nombre)."""
    return {"HL:" + u["name"] for uni in meta_by_dex.values() for u in uni if not u.get("isDelisted")}


class RetiredWatch:
    def __init__(self, ledger, notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.notify = notify or (lambda m: None)
        self.last_px: dict[str, list] = ledger.kv_get(KV, {}) or {}  # inst -> [precio, ts]
        self.eq_ok: dict[str, float] = {}
        self.stale_warned: set[str] = set()
        self.closed: list[dict] = []

    # --- 1. precios en disco ---
    def remember(self, strategies: dict, now: float) -> None:
        changed = False
        held = set()
        for strat in strategies.values():
            try:
                prices = strat.prices()
            except Exception:  # noqa: BLE001
                continue
            for inst in getattr(strat.account, "positions", {}):
                held.add(inst)
                if inst in prices and prices[inst]:
                    self.last_px[inst] = [float(prices[inst]), now]
                    changed = True
        for inst in [i for i in self.last_px if i not in held]:
            del self.last_px[inst]
            changed = True
        if changed:
            self.ledger.kv_set(KV, self.last_px)

    def price(self, inst: str, strat=None) -> float | None:
        """Último precio conocido: el de la estrategia, el guardado en disco o el de la última ejecución apuntada."""
        if strat is not None:
            try:
                p = strat.prices().get(inst)
                if p:
                    return float(p)
            except Exception:  # noqa: BLE001
                pass
        if inst in self.last_px:
            return float(self.last_px[inst][0])
        row = self.ledger.conn.execute("SELECT px FROM fills WHERE inst=? ORDER BY ts DESC LIMIT 1", (inst,)).fetchone()
        return float(row["px"]) if row else None

    # --- 2. retirados ---
    def check(self, strategies: dict, live: dict[str, set[str]], exp: dict[str, float], now: float,
              quote: Callable[[str], float | None] | None = None) -> list[dict]:
        """`live`: contratos vivos por sitio (solo los sitios que respondieron bien); `exp`: hora de retirada anunciada."""
        done = []
        for name, strat in strategies.items():
            positions = dict(getattr(strat.account, "positions", {}))
            for inst, qty in positions.items():
                if not qty:
                    continue
                v = venue_of(inst)
                why = None
                if v in live and inst not in live[v]:
                    why = "retirado"
                elif inst in exp and exp[inst] - now <= CLOSE_BEFORE:
                    why = "retirada próxima"
                if not why:
                    continue
                if not hasattr(strat, "close_retired"):
                    if (name, inst) not in self.stale_warned:
                        self.stale_warned.add((name, inst))
                        self._warn(f"{name}: {inst} {why} y la estrategia no sabe cerrarlo solo; hay que mirarlo")
                    continue
                px = (quote(inst) if (quote and why == "retirada próxima") else None) or self.price(inst, strat)
                if not px:
                    self._warn(f"{name}: {inst} {why} sin ningún precio conocido; no se puede cerrar")
                    continue
                if strat.close_retired(inst, px, now, why):
                    d = {"strategy": name, "inst": inst, "px": px, "why": why, "ts": now}
                    done.append(d)
                    self.closed.append(d)
                    self._warn(f"{name}: {inst} cerrada a {px:g} ({why})", level="warning")
        for inst, t in exp.items():
            if t - now <= BLOCK_BEFORE:
                for strat in strategies.values():
                    if hasattr(strat, "block_open"):
                        strat.block_open(inst, t + 3600)
        return done

    # --- 3. capital sin calcular ---
    def stale(self, strategies: dict, now: float) -> list[str]:
        out = []
        for name, strat in strategies.items():
            pos = [i for i, q in getattr(strat.account, "positions", {}).items() if q]
            if not pos:
                self.eq_ok[name] = now
                continue
            try:
                prices = strat.prices()
            except Exception:  # noqa: BLE001
                prices = {}
            missing = [i for i in pos if i not in prices]
            if not missing:
                self.eq_ok[name] = now
                self.stale_warned.discard(name)
                continue
            since = self.eq_ok.setdefault(name, now)
            if now - since >= STALE_SECS and name not in self.stale_warned:
                self.stale_warned.add(name)
                self._warn(f"{name}: lleva {int((now - since) // 60)} min sin poder calcular su capital (falta el precio de "
                           f"{', '.join(missing[:4])})")
                out.append(name)
        return out

    def _warn(self, msg: str, level: str = "warning") -> None:
        log.warning("[retirados] %s", msg)
        self.ledger.event(level, "retirados", msg)
        self.notify(f"⚠️ {msg}")
