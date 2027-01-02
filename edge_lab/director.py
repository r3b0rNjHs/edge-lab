"""El director: decide, con reglas fijas, cuánto capital REAL recibiría cada estrategia.

No opera: propone un reparto y avisa cuando cambia algo. Reglas:
1. Estado de cada estrategia: «detenida» (saltó su freno), «revisar» (incumple su límite de caída o, tras
   haber estado aprobada, deja de cumplir alguna regla), «aprobada» (cumple TODAS sus reglas de éxito del
   README) o «en prueba».
2. Solo reciben capital las aprobadas que se pueden operar con el capital disponible (cada una tiene un
   mínimo realista según dónde se opera: con 100 € no se pueden operar futuros del CME).
3. Reparto por paridad de riesgo: peso inversamente proporcional a la volatilidad diaria de su cuenta en
   papel (la que se mueve el doble recibe la mitad), con un máximo del 50 % por estrategia. Las que se mueven
   juntas (correlación diaria ≥ 0,7) se reparten el peso de una sola (docs/autonomia.md §4, 17-12-2026). Si al repartir
   alguna se queda por debajo de su mínimo, sale y se reparte de nuevo.
4. Lo no asignado queda en efectivo. Lo que no está aprobado se sigue vigilando en papel.
"""

from __future__ import annotations

import math
import time
from typing import Callable

# nombre -> (dónde se operaría, capital mínimo realista en €, evidencia previa)
META = {
    "night_hour": ("OKX perpetuos", 50, "Backtest 2020-2026 + estudio publicado"),
    "trend": ("OKX contado", 100, "Backtest 2018-2026, 14 monedas"),
    "breakout": ("OKX perpetuos", 50, "Backtest 2020-2026"),
    "market_maker_v2": ("OKX perpetuos", 100, "Experimento (la v1 perdió)"),
    "market_maker_v4": ("OKX perpetuos", 100, "Experimento (sin stop ajustado, empate a los 30 min, máx. 4 h)"),
    "market_maker_v16_lt": ("Lighter: perpetuos (DEX, sin regulador)", 100, "Experimento (la v16 en Lighter con comisión 0; petición del usuario 31-12, idea mm-lighter-cero, RESULTS §213)"),
    "market_maker_v16_kr": ("Kraken: perpetuos (MiFID II)", 100, "Experimento (la v16 en los perpetuos de Kraken, la segunda vía regulada desde España; decisión del usuario 30-12)"),
    "market_maker_v12": ("OKX perpetuos", 100, "Experimento (v10 con freno de volatilidad, idea mm-v12-freno)"),
    "market_maker_v13": ("OKX perpetuos", 100, "Experimento (v10 con spread según la volatilidad, idea mm-sim-historia)"),
    "market_maker_v14": ("OKX perpetuos", 100, "Experimento (la v13 aguantando hasta 24 h con stop al 20 %, idea mm-esperar-empate)"),
    "market_maker_v15": ("OKX perpetuos", 100, "Experimento (la v14 con tope de 1/3 del capital por moneda, idea mm-tope-tamano)"),
    "market_maker_v20": ("OKX perpetuos", 100, "Experimento (la v16 con las dos puertas, desplomes y VPIN; idea mm-puerta-y-vpin, empate a favor de la fiabilidad, §151)"),
    "market_maker_v24": ("OKX perpetuos", 100, "Experimento (la v16 con umbral de spread por moneda; idea mm-escaner-por-moneda, empate a favor de la fiabilidad en el simulador, §169)"),
    "market_maker_v23": ("OKX perpetuos", 100, "Experimento (la v16 con seguro contra desplomes; idea mm-cortar-largos-sacudon, empate en el simulador, §159-§160)"),
    "market_maker_v22": ("OKX perpetuos", 100, "Experimento (la v16 con spread ≥ 0,10 %; idea mm-v16-spread-10, empate en el simulador, §155)"),
    "market_maker_v21": ("OKX perpetuos", 100, "Experimento (la v18 con la puerta el doble de exigente; idea mm-puerta-umbral-2, gana a la v18 en el simulador, §151)"),
    "market_maker_v19": ("OKX perpetuos", 100, "Experimento (la v16 con el VPIN rápido: no se pone delante cuando el flujo de una moneda va todo hacia un lado; idea mm-vpin, empate en el simulador, §150)"),
    "market_maker_v18": ("OKX perpetuos", 100, "Experimento (la v16 con la puerta de desplomes: no entra si el modelo ve venir un desplome en el próximo minuto; idea mm-v18-puerta-desplomes, empate a favor de la fiabilidad en el simulador)"),
    "market_maker_v17": ("OKX perpetuos", 100, "Experimento (la v16 con lote doble cuando Binance ya se ha ido en contra, idea mm-gap-lote-doble; empate en el simulador, a papel por decisión del usuario)"),
    "market_maker_v16": ("OKX perpetuos", 100, "Experimento (la v15 aparcando el golpe hasta 7 días con stop al 40 %, idea mm-aparcar)"),
    "market_maker_v13_hl": ("Hyperliquid perpetuos", 100, "Experimento (la v13 en Hyperliquid, ideas mm-hyperliquid y mm-v13-papel)"),
    "market_maker_v16_xp": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v16 en las X-Perps de OKX Europe, la vía regulada desde España; idea mm-v16-xperps)"),
    "market_maker_v16_xp6": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v16_xp con hasta 6 monedas a la vez; idea mm-xp-6-monedas, petición del usuario 1-1-2027)"),
    "market_maker_v16_xp_lado": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v16_xp con tope por lado: nunca más de la mitad del capital en compras (o en ventas) a la vez; idea mm-xp-tope-lado, flaquezas del real, petición del usuario 2-1-2027)"),
    "market_maker_v16_xp_btc": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v16_xp con pausa si BTC cae: sin comprar mientras BTC baje ≥ 2 % en la última hora; idea mm-xp-pausa-btc, flaquezas del real, petición del usuario 2-1-2027)"),
    "market_maker_v16_xp_propio": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v16_xp que solo aguanta lo propio: cierra si la caída viene sobre todo de BTC; aguanta si es de la moneda; idea mm-xp-aguantar-propio, flaquezas del real, petición del usuario 2-1-2027)"),
    "market_maker_v16_xp_corte": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v16_xp con corte al minuto: cierra si a los 60 s va 25 pb o más en contra; idea mm-xp-corte-minuto, petición del usuario 2-1-2027)"),
    "market_maker_v16_xp_libro": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v16_xp sin entrar con el primer nivel del libro en contra; idea mm-entrada-libro, RESULTS §233)"),
    "market_maker_v23_xp": ("OKX Europe: X-Perps (MiFID II)", 100, "Experimento (la v23, la v16 con seguro contra desplomes, en las X-Perps donde opera el real; idea mm-v23-xp, petición del usuario 1-1-2027)"),
    "market_maker_v16_hl": ("Hyperliquid perpetuos", 100, "Experimento (la v16 en Hyperliquid, idea mm-v16-hl)"),
    "market_maker_v16_spot": ("OKX Europe: contado (MiCA)", 100, "Experimento (la v16 en el contado de OKX Europe, solo compra para abrir; decisión del usuario 30-12)"),
    "lp_wide": ("Uniswap (Base)", 100, "Experimento"),
    "lp_hedged": ("Uniswap (Base) + OKX", 150, "Experimento"),
    "grid": ("OKX contado", 100, "Backtest 2020-2026 (RESULTS §13)"),
    "overnight": ("Interactive Brokers: micro futuros CME", 5000, "20-25 años (RESULTS §12)"),
    "world_overnight": ("Interactive Brokers: micro futuros Eurex/OSE/HKEX", 10000, "20-50 años (RESULTS §20)"),
    "rsi2": ("Interactive Brokers: micro futuro MES", 3000, "33 años (RESULTS §20)"),
    "asia_overnight": ("Interactive Brokers: futuros mini KOSPI 200 / GIFT Nifty", 10000, "19-30 años (RESULTS §21)"),
    "ibs_hl": ("Hyperliquid: perpetuo xyz:XYZ100", 50, "26 años del índice + réplica del perpetuo (RESULTS §21-22)"),
    "ibs_hl_ewy": ("Hyperliquid: perpetuo xyz:EWY", 50, "26 años del ETF + réplica del perpetuo (RESULTS §21, §23)"),
    "ibs_hl_intc": ("Hyperliquid: perpetuo xyz:INTC", 50, "45 años de la acción, robustez (RESULTS §24)"),
    "ibs_hl_smh": ("Hyperliquid: perpetuo xyz:SMH", 50, "26 años del ETF + réplica del perpetuo (RESULTS §24, §40)"),
    "ibs_hl_soxl": ("Hyperliquid: perpetuo xyz:SOXL", 50, "16 años del ETF ×3 + réplica del perpetuo (RESULTS §41)"),
    "ibs_kr_qqq": ("Kraken: perpetuo QQQ (MiFID II)", 50, "gemelo de su versión de Hyperliquid; vía regulada (palanca 4b, idea ibs-kraken)"),
    "ibs_kr_ewy": ("Kraken: perpetuo EWY (MiFID II)", 50, "gemelo de su versión de Hyperliquid; vía regulada (palanca 4b, idea ibs-kraken)"),
    "ibs_kr_intc": ("Kraken: perpetuo INTC (MiFID II)", 50, "gemelo de su versión de Hyperliquid; vía regulada (palanca 4b, idea ibs-kraken)"),
    "ibs_kr_soxl": ("Kraken: perpetuo SOXL (MiFID II)", 50, "gemelo de su versión de Hyperliquid; vía regulada (palanca 4b, idea ibs-kraken)"),
    "vix_kr_soxl": ("Kraken: perpetuo SOXL (MiFID II)", 50, "gemelo de su versión de Hyperliquid; vía regulada (palanca 4b, idea ibs-kraken)"),
    "ibs_lt_qqq": ("Lighter: perpetuo QQQ (DEX, sin regulador)", 50, "gemelo de su versión de Hyperliquid con comisión 0 (idea ibs-lighter, RESULTS §213)"),
    "ibs_lt_ewy": ("Lighter: perpetuo EWY (DEX, sin regulador)", 50, "gemelo de su versión de Hyperliquid con comisión 0 (idea ibs-lighter, RESULTS §213)"),
    "ibs_lt_intc": ("Lighter: perpetuo INTC (DEX, sin regulador)", 50, "gemelo de su versión de Hyperliquid con comisión 0 (idea ibs-lighter, RESULTS §213)"),
    "ibs_lt_soxl": ("Lighter: perpetuo SOXL (DEX, sin regulador)", 50, "gemelo de su versión de Hyperliquid con comisión 0 (idea ibs-lighter, RESULTS §213)"),
    "ibs_lt_baba": ("Lighter: perpetuo BABA (DEX, sin regulador)", 50, "gemelo de su versión de Hyperliquid con comisión 0 (idea ibs-lighter, RESULTS §213)"),
    "vix_lt_soxl": ("Lighter: perpetuo SOXL (DEX, sin regulador)", 50, "gemelo de su versión de Hyperliquid con comisión 0 (idea ibs-lighter, RESULTS §213)"),
    "rev_lt_tsla": ("Lighter: perpetuo TSLA (DEX, sin regulador)", 50, "gemelo de su versión de Hyperliquid con comisión 0 (idea ibs-lighter, RESULTS §213)"),
    "ibs_sp_soxl": ("OKX Europe: contado XSOXL (MiCA)", 50, "gemelo de su versión de Hyperliquid en el contado tokenizado; vía regulada (idea ibs-contado-okx)"),
    "rev_kr_tsla": ("Kraken: perpetuo TSLA (MiFID II)", 50, "gemelo de su versión de Hyperliquid; vía regulada (palanca 4b, idea ibs-kraken)"),
    "ibs_xp_qqq": ("OKX Europe: X-Perp QQQ (MiFID II)", 50, "26 años del índice (RESULTS §21-22); vía regulada (palanca 1d)"),
    "ibs_xp_soxl": ("OKX Europe: X-Perp SOXL (MiFID II)", 50, "16 años del ETF ×3 (RESULTS §41); vía regulada (palanca 1d)"),
    "vix_xp_soxl": ("OKX Europe: X-Perp SOXL (MiFID II)", 50, "16 años del ETF ×3 (RESULTS §41, §45); vía regulada"),
    "ibs_hl_baba": ("Hyperliquid: perpetuo xyz:BABA", 50, "12 años de la acción + réplica del perpetuo (RESULTS §41)"),
    "vix_hl_soxl": ("Hyperliquid: perpetuo xyz:SOXL", 50, "16 años del ETF ×3 + réplica del perpetuo (RESULTS §41)"),
    "vix_hl_lite": ("Hyperliquid: perpetuo xyz:LITE", 50, "11 años de la acción + réplica del perpetuo (RESULTS §41)"),
    "rev_hl_tsla": ("Hyperliquid: perpetuo xyz:TSLA", 50, "16 años de la acción, robustez (RESULTS §24)"),
    "ibs": ("Interactive Brokers: micro futuro MNQ (+ CFD/UCITS para SMH)", 3000, "26 años (RESULTS §21)"),
}
NOT_ALLOCATABLE = {"arbitrage"}  # mediciones, no estrategias
MAX_WEIGHT = 0.5


def daily_vol(series: list) -> float | None:
    """Volatilidad diaria de la cuenta en papel (a partir de la serie de valor, último valor de cada día)."""
    by_day: dict[int, float] = {}
    for ts, v in series or []:
        by_day[int(ts // 86400)] = v
    vals = [by_day[d] for d in sorted(by_day)]
    rets = [b / a - 1 for a, b in zip(vals, vals[1:]) if a > 0]
    if len(rets) < 10:
        return None
    m = sum(rets) / len(rets)
    return math.sqrt(sum((r - m) ** 2 for r in rets) / (len(rets) - 1)) or None


def real_executor(venue: str) -> str | None:
    """Qué módulo de dinero real la operaría si el director la aprueba (None: todavía no hay ninguno)."""
    if venue.startswith("Hyperliquid"):
        return "Hyperliquid"
    if venue.startswith("OKX Europe") and "contado" not in venue:  # el módulo de OKX Europe solo opera X-Perps
        return "OKX Europe"
    return None


def status_of(block: dict, was_approved: bool) -> tuple[str, str]:
    crit = block.get("criteria") or []
    if block.get("halted"):
        return "detenida", "saltó su freno de pérdidas"
    dd_fail = [c for c in crit if "caída" in c["label"] and not c["ok"]]
    if dd_fail:
        return "revisar", f"incumple: {dd_fail[0]['label']}"
    ok = sum(1 for c in crit if c["ok"])
    if crit and ok == len(crit):
        return "aprobada", "cumple todas sus reglas"
    if was_approved:
        return "revisar", "estaba aprobada y ha dejado de cumplir alguna regla"
    return "en prueba", f"{ok}/{len(crit)} reglas"


def allocate(candidates: dict[str, dict], capital: float) -> dict[str, float]:
    """candidates: nombre -> {"vol", "min"}. Devuelve nombre -> € asignados (paridad de riesgo con mínimos)."""
    pool = dict(candidates)
    while pool:
        inv = {k: 1 / ((v["vol"] or 0.01) * v.get("group", 1)) for k, v in pool.items()}
        tot = sum(inv.values())
        w = {k: x / tot for k, x in inv.items()}
        # tope por estrategia: el exceso se reparte entre las demás
        for _ in range(10):
            over = {k: x - MAX_WEIGHT for k, x in w.items() if x > MAX_WEIGHT + 1e-12}
            if not over or len(w) * MAX_WEIGHT < 1:
                break
            free = [k for k in w if k not in over]
            extra = sum(over.values())
            base = sum(w[k] for k in free) or 1
            for k in over:
                w[k] = MAX_WEIGHT
            for k in free:
                w[k] += extra * w[k] / base
        if len(w) * MAX_WEIGHT < 1:
            w = {k: min(x, MAX_WEIGHT) for k, x in w.items()}  # el resto se queda en efectivo
        amounts = {k: capital * x for k, x in w.items()}
        short = [k for k, a in amounts.items() if a < pool[k]["min"]]
        if not short:
            return amounts
        worst = max(short, key=lambda k: pool[k]["min"] - amounts[k])
        del pool[worst]
    return {}


class Director:
    def __init__(self, ledger, capital: float, notify: Callable[[str], None] | None = None):
        self.ledger = ledger
        self.capital = capital
        self.notify = notify or (lambda msg: None)

    def decide(self, state: dict, now: float | None = None) -> dict:
        now = now or time.time()
        prev: dict = self.ledger.kv_get("director.status", {}) or {}
        ever: dict = self.ledger.kv_get("director.ever_approved", {}) or {}
        rows, candidates = [], {}
        from .genome import name_of
        from .portfolio import clusters, daily_returns

        genome = {name_of(k): v for k, v in (self.ledger.kv_get("genome.variants", {}) or {}).items()}
        for name, block in (state.get("strategies") or {}).items():
            if name in NOT_ALLOCATABLE:
                continue
            if name in genome and genome[name].get("status") != "ganadora":
                continue  # variantes del genoma: solo las que ganan el torneo optan a capital (docs/autonomia.md)
            venue, min_cap, evidence = META.get(name, ("OKX perpetuos", 100, "Variante del genoma que ganó el torneo")
                                                if name in genome else ("—", 100, "—"))
            st, why = status_of(block, bool(ever.get(name)))
            vol = daily_vol(block.get("equity_series") or [])
            rows.append({"name": name, "status": st, "why": why, "venue": venue, "min_capital": min_cap,
                         "executor": real_executor(venue),
                         "evidence": evidence, "return": block.get("return"), "max_drawdown": block.get("max_drawdown"),
                         "vol_daily": vol, "criteria_ok": sum(1 for c in block.get("criteria") or [] if c["ok"]),
                         "criteria_n": len(block.get("criteria") or [])})
            if st == "aprobada":
                ever[name] = True
                candidates[name] = {"vol": vol, "min": min_cap,
                                    "rets": daily_returns(block.get("equity_series") or [])}
        # regla 1 de la cartera de ventajas: las que se mueven juntas (correlación ≥ 0,7) se reparten el peso de una
        grp = clusters({k: v.pop("rets") for k, v in candidates.items()})
        for k, v in candidates.items():
            v["group"] = grp.get(k, 1)
        alloc = allocate(candidates, self.capital)
        for r in rows:
            r["allocation"] = round(alloc.get(r["name"], 0.0), 2)
            if r["status"] == "aprobada" and r["name"] not in alloc:
                r["why"] += f" · sin capital suficiente (mínimo {r['min_capital']} €)"
        order = {"aprobada": 0, "revisar": 1, "en prueba": 2, "detenida": 3}
        rows.sort(key=lambda r: (order[r["status"]], -(r["criteria_ok"] / max(1, r["criteria_n"]))))
        # avisos solo cuando cambia el estado
        changes = []
        for r in rows:
            old = prev.get(r["name"])
            if old is not None and old != r["status"] and r["status"] in ("aprobada", "revisar", "detenida"):
                changes.append(f"{r['name']}: {old} → {r['status']} ({r['why']})")
        for msg in changes:
            self.ledger.event("info", "director", msg, now)
            self.notify(f"🧭 Director: {msg}")
        self.ledger.kv_set_if_changed("director.status", {r["name"]: r["status"] for r in rows})
        self.ledger.kv_set_if_changed("director.ever_approved", ever)
        invested = sum(alloc.values())
        return {"capital": self.capital, "invested": round(invested, 2), "cash": round(self.capital - invested, 2),
                "rows": rows, "ts": now,
                "note": ("Ninguna estrategia cumple todavía sus reglas: todo el capital real se quedaría en efectivo."
                         if not alloc else "Reparto por paridad de riesgo entre las aprobadas (máximo 50 % cada una).")}
