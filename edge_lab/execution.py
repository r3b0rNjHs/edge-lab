"""Módulo de dinero real para Hyperliquid, con tres modos (EDGE_EXEC_MODE):

- papel: no hace nada (solo existe la simulación de cada estrategia).
- ensayo (por defecto): por cada decisión de una estrategia conectada prepara y FIRMA la orden real (activo,
  lado, tamaño redondeado a lo que admite el mercado, precio límite IOC) y pasa todos los frenos, pero NO la
  envía. Si no hay clave configurada, firma con una clave desechable propia del ensayo.
- real: además la envía, comprueba lo ejecutado y la posición resultante, y avisa de cualquier diferencia.

Frenos (se comprueban antes de cada orden; si uno falla, la orden no sale y se avisa):
1. Parada de emergencia: archivo `data/PARAR` (`python -m edge_lab parar`) o /parar por Telegram.
2. Solo mercados autorizados (EDGE_EXEC_ALLOWED) y, en real, solo estrategias que el director tiene aprobadas.
3. Tope por orden (EDGE_EXEC_MAX_USD) y sin apalancamiento: nunca más que el saldo disponible de la cuenta.
4. Pérdida diaria máxima de la cuenta real (EDGE_EXEC_MAX_DAILY_LOSS): si se supera, para.
5. Precio razonable: si el precio del libro se aleja más de un 1 % del oráculo del índice, no opera.
6. Mínimo de Hyperliquid: 10 $ por orden.

Reparto del capital (RESULTS §25: «compartido con tope del 50 %»): las decisiones que llegan juntas (todas las
estrategias deciden a las 15:58:30 de Nueva York) se agrupan unos segundos. Primero se cierran las salidas; luego
el capital de la cuenta se reparte a partes iguales entre las estrategias que quedan dentro, con un máximo del
50 % para cada una (4 dentro: 25 % cada una; 1 o 2: 50 %). Las posiciones que siguen abiertas se ajustan a su nuevo
tamaño si se desvían más de un 25 % (y el ajuste es de al menos 10 $). Capital: en real, el valor de la cuenta de
Hyperliquid; en ensayo, EDGE_REAL_CAPITAL.

La clave es de una "cartera de API" de Hyperliquid: puede operar, pero Hyperliquid no le permite retirar fondos.
"""

from __future__ import annotations

import asyncio
import logging
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import httpx
from eth_account import Account

from . import hl_sign
from .ledger import Ledger

log = logging.getLogger(__name__)

INFO = "https://api.hyperliquid.xyz/info"
EXCHANGE = "https://api.hyperliquid.xyz/exchange"
SLIPPAGE = 0.001  # el precio límite IOC admite un 0,1 % peor que el mejor precio
MAX_ORACLE_DEV = 0.01
MIN_ORDER_USD = 10.0
MAX_WEIGHT = 0.5  # ninguna estrategia pasa del 50 % de la cuenta
REBALANCE_BAND = 0.25  # una posición abierta se ajusta si se desvía más de un 25 % de su objetivo
BATCH_WAIT = 20.0  # segundos que se esperan para juntar las decisiones de las 15:58


def round_px(px: float, sz_decimals: int) -> float:
    """Precio válido en un perpetuo: como mucho 5 cifras significativas y 6 − szDecimals decimales."""
    if px <= 0:
        raise ValueError("precio no positivo")
    sig = float(f"{px:.5g}")
    return round(sig, max(0, 6 - sz_decimals))


def round_sz(sz: float, sz_decimals: int) -> float:
    f = 10 ** sz_decimals
    return math.floor(sz * f + 1e-9) / f


class HlExecutor:
    VENUE = "Hyperliquid"

    def __init__(self, ledger: Ledger, http: httpx.AsyncClient, data_dir: Path, mode: str = "ensayo",
                 key: str | None = None, account: str | None = None, max_usd: float = 100.0,
                 max_daily_loss: float = 0.05, allowed: tuple[str, ...] = ("xyz:XYZ100",),
                 notify: Callable[[str], None] | None = None, telegram: tuple[str | None, str | None] = (None, None),
                 capital: float = 100.0, batch_wait: float = BATCH_WAIT):
        self.ledger = ledger
        self.http = http
        self.data_dir = Path(data_dir)
        self.notify = notify or (lambda msg: None)
        self.max_usd = max_usd
        self.max_daily_loss = max_daily_loss
        self.allowed = tuple(allowed)
        self.tg_token, self.tg_chat = telegram
        self.on_command: Callable[[str], bool] | None = None  # otros comandos de Telegram (vigilante)
        self.others: list = []  # otros módulos de dinero real que también responde /estado (OKX Europe)
        self.capital = capital
        self.batch_wait = batch_wait
        self._pending: list[dict] = []
        self._flush_task: asyncio.Task | None = None
        self.mode = mode if mode in ("papel", "ensayo", "real") else "ensayo"
        if self.mode == "real" and not (key and account):
            log.warning("modo real sin EDGE_HL_API_KEY o EDGE_HL_ACCOUNT: se queda en ensayo")
            self.mode = "ensayo"
        self.key = key or self._rehearsal_key()
        self.signer = Account.from_key(self.key).address
        self.account = account
        self._assets: dict[str, tuple[int, int]] = {}
        self.st: dict = ledger.kv_get("exec.state", {}) or {}
        self.st.setdefault("orders", [])  # últimas órdenes (más reciente primero)
        self.st.setdefault("sim_pos", {})  # posición simulada del ensayo: moneda -> tamaño
        self.st.setdefault("day", None)
        self.st.setdefault("day_start_value", None)
        self.st.setdefault("blocked", 0)
        self.st.setdefault("holding", {})  # estrategia -> {"coin", "mode"}
        if not self.st["holding"]:  # estado anterior al reparto: se reconstruye con las órdenes registradas
            for coin, pos in self.st["sim_pos"].items():
                who = next((o["strategy"] for o in self.st["orders"] if o.get("coin") == coin and o.get("sz")), None)
                if pos and who:
                    self.st["holding"][who] = {"coin": coin, "mode": "ensayo"}

    # --- utilidades ---
    def _rehearsal_key(self) -> str:
        """Clave desechable para firmar en ensayo (no tiene ni tendrá fondos)."""
        p = self.data_dir / "ensayo_clave_desechable"
        if p.exists():
            return p.read_text().strip()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        k = Account.create().key.hex()
        p.write_text(k)
        os.chmod(p, 0o600)
        return k

    def _save(self) -> None:
        self.ledger.kv_set("exec.state", self.st)

    @property
    def stop_file(self) -> Path:
        return self.data_dir / "PARAR"

    @property
    def halted(self) -> bool:
        return self.stop_file.exists()

    def halt(self, why: str) -> None:
        self.stop_file.write_text(f"{datetime.now(timezone.utc).isoformat()} {why}\n")
        self._event(f"⛔ PARADA de emergencia: {why}. Para reanudar: python -m edge_lab reanudar (o /reanudar)")

    def resume(self) -> None:
        if self.stop_file.exists():
            self.stop_file.unlink()
        self._event("▶️ órdenes reanudadas")

    def _event(self, msg: str, telegram: bool = True) -> None:
        log.info("[ejecución] %s", msg)
        self.ledger.event("info", "ejecucion", msg, time.time())
        if telegram:
            self.notify(f"💶 {msg}")

    async def _info(self, body: dict):
        r = await self.http.post(INFO, json=body, timeout=20)
        r.raise_for_status()
        return r.json()

    async def asset(self, coin: str) -> tuple[int, int]:
        """(id de activo, decimales del tamaño). En los mercados HIP-3: 100000 + índice del dex·10000 + índice."""
        if coin not in self._assets:
            dex = coin.split(":")[0] if ":" in coin else ""
            meta = await self._info({"type": "meta", "dex": dex} if dex else {"type": "meta"})
            idx = next(i for i, a in enumerate(meta["universe"]) if a["name"] == coin)
            base = 0
            if dex:
                dexes = await self._info({"type": "perpDexs"})
                d_i = next(i for i, d in enumerate(dexes) if d and d.get("name") == dex)
                base = 100000 + d_i * 10000
            self._assets[coin] = (base + idx, int(meta["universe"][idx]["szDecimals"]))
        return self._assets[coin]

    async def oracle(self, coin: str) -> float | None:
        dex = coin.split(":")[0] if ":" in coin else ""
        meta, ctxs = await self._info({"type": "metaAndAssetCtxs", "dex": dex} if dex else {"type": "metaAndAssetCtxs"})
        for a, c in zip(meta["universe"], ctxs):
            if a["name"] == coin:
                return float(c["oraclePx"])
        return None

    async def user_state(self) -> dict:
        return await self._info({"type": "clearinghouseState", "user": self.account, "dex": "xyz"})

    async def real_position(self, coin: str) -> float:
        st = await self.user_state()
        for p in st.get("assetPositions", []):
            if p["position"]["coin"] == coin:
                return float(p["position"]["szi"])
        return 0.0

    # --- frenos ---
    async def _daily_loss_ok(self) -> bool:
        if self.mode != "real":
            return True
        st = await self.user_state()
        value = float(st["marginSummary"]["accountValue"])
        day = datetime.now(timezone.utc).date().isoformat()
        if self.st["day"] != day:
            self.st["day"], self.st["day_start_value"] = day, value
        start = self.st["day_start_value"] or value
        if start > 0 and value / start - 1 < -self.max_daily_loss:
            self.halt(f"la cuenta real ha perdido {value / start - 1:.1%} hoy (límite −{self.max_daily_loss:.0%})")
            return False
        return True

    def _block(self, strategy: str, coin: str, why: str) -> None:
        self.st["blocked"] += 1
        self._record({"ts": time.time(), "mode": self.mode, "strategy": strategy, "coin": coin, "status": "bloqueada",
                      "why": why})
        # en ensayo no va a Telegram (usuario, 1-1-2027: no lo quiere); con dinero real, sí
        self._event(f"orden de {strategy} en {coin} BLOQUEADA: {why}", telegram=self.mode == "real")

    def _record(self, row: dict) -> None:
        self.st["orders"] = ([row] + self.st["orders"])[:30]
        self._save()

    # --- orden ---
    def _mode_for(self, strategy: str) -> str:
        """En real, una estrategia que el director no tiene aprobada nunca envía órdenes: va en ensayo."""
        if self.mode == "real" and (self.ledger.kv_get("director.status", {}) or {}).get(strategy) != "aprobada":
            return "ensayo"
        return self.mode

    async def order(self, strategy: str, coin: str, is_buy: bool, bid: float, ask: float, paper_px: float,
                    notional: float | None = None, close: bool = False) -> dict | None:
        """Decisión de papel -> orden real. Se agrupa con las que lleguen en los próximos segundos y se reparte el
        capital entre todas (ver docstring del módulo). Devuelve el registro de su orden."""
        if self.mode == "papel":
            return None
        fut = asyncio.get_running_loop().create_future()
        self._pending.append({"strategy": strategy, "coin": coin, "is_buy": is_buy, "bid": bid, "ask": ask,
                              "paper_px": paper_px, "notional": notional, "close": close, "fut": fut})
        if self._flush_task is None or self._flush_task.done():
            self._flush_task = asyncio.create_task(self._flush_later())
        return await fut

    async def _flush_later(self) -> None:
        await asyncio.sleep(self.batch_wait)
        batch, self._pending = self._pending, []
        results: dict[int, dict | None] = {}
        try:
            await self._flush(batch, results)
        except Exception:  # noqa: BLE001
            log.exception("[ejecución] error al repartir el lote")
        for i, req in enumerate(batch):
            if not req["fut"].done():
                req["fut"].set_result(results.get(i))

    async def equity(self, mode: str) -> float:
        if mode == "real":
            st = await self.user_state()
            return float(st["marginSummary"]["accountValue"])
        return self.capital

    def target_weight(self, n_in: int) -> float:
        return min(MAX_WEIGHT, 1.0 / n_in) if n_in > 0 else 0.0

    async def _flush(self, batch: list[dict], results: dict) -> None:
        # 1. salidas
        for i, r in enumerate(batch):
            if r["close"]:
                results[i] = await self._execute(r["strategy"], r["coin"], r["is_buy"], r["bid"], r["ask"],
                                                 r["paper_px"], close=True)
                if results[i] is not None:
                    self.st["holding"].pop(r["strategy"], None)
        entries = [(i, r) for i, r in enumerate(batch) if not r["close"]]
        # 2. reparto por modo (las órdenes de ensayo y las reales no comparten capital)
        for mode in ("real", "ensayo"):
            new = [(i, r) for i, r in entries if self._mode_for(r["strategy"]) == mode
                   and r["strategy"] not in self.st["holding"]]
            kept = [k for k, h in self.st["holding"].items() if h.get("mode") == mode]
            n_in = len(kept) + len(new)
            if n_in == 0:
                continue
            target = (await self.equity(mode)) * self.target_weight(n_in)
            for i, r in new:
                usd = min(target, r["notional"]) if r["notional"] else target
                results[i] = await self._execute(r["strategy"], r["coin"], True, r["bid"], r["ask"], r["paper_px"],
                                                 notional=usd)
                if results[i] is not None:
                    self.st["holding"][r["strategy"]] = {"coin": r["coin"], "mode": mode}
            # 3. ajuste de las que siguen dentro
            for strategy in kept:
                await self._rebalance(strategy, self.st["holding"][strategy]["coin"], mode, target)
        self._save()

    async def _rebalance(self, strategy: str, coin: str, mode: str, target: float) -> None:
        try:
            bk = await self._info({"type": "l2Book", "coin": coin})
            bid, ask = float(bk["levels"][0][0]["px"]), float(bk["levels"][1][0]["px"])
            pos = await self.real_position(coin) if mode == "real" else self.st["sim_pos"].get(coin, 0.0)
        except Exception as e:  # noqa: BLE001
            log.warning("[ejecución] ajuste de %s: %s", coin, e)
            return
        cur = abs(pos) * (bid + ask) / 2
        if target <= 0 or abs(cur / target - 1) <= REBALANCE_BAND or abs(cur - target) < MIN_ORDER_USD:
            return
        if cur < target:
            await self._execute(strategy, coin, True, bid, ask, ask, notional=target - cur, note="ajuste del reparto")
        else:
            _, szd = await self.asset(coin)
            await self._execute(strategy, coin, False, bid, ask, bid, sz=round_sz((cur - target) / bid, szd),
                                note="ajuste del reparto")

    async def _execute(self, strategy: str, coin: str, is_buy: bool, bid: float, ask: float, paper_px: float,
                       notional: float | None = None, close: bool = False, sz: float | None = None,
                       note: str = "") -> dict | None:
        """Prepara (y en real envía) una orden concreta. `sz` fija el tamaño de una venta parcial (reduce-only)."""
        mode = self.mode
        if self.halted:
            self._block(strategy, coin, "parada de emergencia activa")
            return None
        if coin not in self.allowed:
            self._block(strategy, coin, "mercado no autorizado (EDGE_EXEC_ALLOWED)")
            return None
        mode = self._mode_for(strategy)
        reduce_only = close or sz is not None
        try:
            asset, szd = await self.asset(coin)
            orc = await self.oracle(coin)
            mid = (bid + ask) / 2
            if orc and abs(mid / orc - 1) > MAX_ORACLE_DEV:
                self._block(strategy, coin, f"precio del libro {mid:,.1f} lejos del oráculo {orc:,.1f}")
                return None
            if mode == "real" and not await self._daily_loss_ok():
                return None
            if sz is not None:
                pass
            elif close:
                pos = await self.real_position(coin) if mode == "real" else self.st["sim_pos"].get(coin, 0.0)
                sz = abs(pos)
                if sz == 0:
                    self._block(strategy, coin, "no hay posición que cerrar")
                    return None
            else:
                usd = min(self.max_usd, notional or self.max_usd)
                if mode == "real":
                    st = await self.user_state()
                    usd = min(usd, float(st.get("withdrawable", 0.0)))  # sin apalancamiento
                sz = round_sz(usd / ask, szd)
            px = round_px(ask * (1 + SLIPPAGE) if is_buy else bid * (1 - SLIPPAGE), szd)
            if sz * px < MIN_ORDER_USD and not reduce_only:
                self._block(strategy, coin, f"orden de {sz * px:.2f} $: Hyperliquid exige al menos 10 $")
                return None
            action = hl_sign.order_action(asset, is_buy, hl_sign.float_to_wire(px), hl_sign.float_to_wire(sz),
                                          reduce_only=reduce_only)
            nonce = int(time.time() * 1000)
            sig = hl_sign.sign_action(self.key, action, nonce, mainnet=True)
            row = {"ts": time.time(), "mode": mode, "strategy": strategy, "coin": coin,
                   "side": "compra" if is_buy else "venta", "sz": sz, "limit": px, "bid": bid, "ask": ask,
                   "paper_px": paper_px, "asset": asset, "signer": self.signer, "status": "firmada (no enviada)",
                   "usd": round(sz * paper_px, 2), "note": note}
            if mode == "ensayo":
                pos = self.st["sim_pos"].get(coin, 0.0) + (sz if is_buy else -sz)
                self.st["sim_pos"][coin] = round(pos, szd) if abs(pos) > 1e-12 else 0.0
                self._record(row)
                self._event(f"ensayo: {row['side']} {sz} {coin} (~{row['usd']:,.0f} $) límite {px:,.2f} "
                            f"(papel {paper_px:,.2f}){' · ' + note if note else ''}; orden firmada, NO enviada", telegram=False)  # usuario, 1-1-2027
                return row
            # --- real ---
            r = await self.http.post(EXCHANGE, json={"action": action, "nonce": nonce, "signature": sig,
                                                      "vaultAddress": None}, timeout=20)
            resp = r.json()
            status = (resp.get("response") or {}).get("data", {}).get("statuses", [{}])[0] \
                if resp.get("status") == "ok" else {"error": resp.get("response")}
            if "filled" in status:
                f = status["filled"]
                row.update(status="ejecutada", filled=float(f["totalSz"]), avg_px=float(f["avgPx"]),
                           slip=float(f["avgPx"]) / paper_px - 1)
            else:
                row.update(status="error", why=str(status.get("error") or status))
            pos = await self.real_position(coin)
            row["position_after"] = pos
            self._record(row)
            if row["status"] != "ejecutada":
                self._event(f"REAL: orden {row['side']} {coin} NO ejecutada: {row.get('why')}")
            else:
                self._event(f"REAL: {row['side']} {row['filled']} {coin} a {row['avg_px']:,.2f} "
                            f"(papel {paper_px:,.2f}, diferencia {row['slip']:+.3%}); posición {pos}")
                if row["filled"] + 1e-12 < sz:
                    self._event(f"REAL: ejecución PARCIAL ({row['filled']} de {sz}); revisar")
            return row
        except Exception as e:  # noqa: BLE001 — una orden fallida se avisa y no tumba al laboratorio
            log.exception("[ejecución] error")
            self._block(strategy, coin, f"error: {e}")
            return None

    # --- parada por archivo o Telegram, y cuadre diario ---
    async def run(self) -> None:
        await asyncio.gather(self._watch_stop(), self._telegram_commands(), self._reconcile_loop())

    async def _watch_stop(self) -> None:
        was = self.halted
        while True:
            now = self.halted
            if now and not was and self.mode == "real":
                await self.close_all("parada de emergencia")
            was = now
            await asyncio.sleep(15)

    async def close_all(self, why: str) -> None:
        for coin in self.allowed:
            try:
                pos = await self.real_position(coin)
                if pos == 0:
                    continue
                asset, szd = await self.asset(coin)
                bk = await self._info({"type": "l2Book", "coin": coin})
                bid, ask = float(bk["levels"][0][0]["px"]), float(bk["levels"][1][0]["px"])
                is_buy = pos < 0
                px = round_px(ask * 1.01 if is_buy else bid * 0.99, szd)
                action = hl_sign.order_action(asset, is_buy, hl_sign.float_to_wire(px),
                                              hl_sign.float_to_wire(abs(pos)), reduce_only=True)
                nonce = int(time.time() * 1000)
                await self.http.post(EXCHANGE, json={"action": action, "nonce": nonce, "vaultAddress": None,
                                                      "signature": hl_sign.sign_action(self.key, action, nonce)})
                self._event(f"REAL: posición de {coin} cerrada ({why}); ahora {await self.real_position(coin)}")
            except Exception as e:  # noqa: BLE001
                self._event(f"REAL: no se pudo cerrar {coin}: {e}. ¡Ciérrala a mano en la web de Hyperliquid!")

    async def _telegram_commands(self) -> None:
        """/parar, /reanudar, /estado (y /ayuda, /deshacer vía on_command) desde tu chat de Telegram (solo se atiende ese chat)."""
        if not (self.tg_token and self.tg_chat):
            return
        base = f"https://api.telegram.org/bot{self.tg_token}"
        offset = None
        while True:
            try:
                r = await self.http.get(f"{base}/getUpdates", params={"timeout": 50, "offset": offset}, timeout=60)
                for u in r.json().get("result", []):
                    offset = u["update_id"] + 1
                    m = u.get("message") or {}
                    if str(m.get("chat", {}).get("id")) != str(self.tg_chat):
                        continue
                    text = (m.get("text") or "").strip().lower()
                    first = text.split()[0] if text else ""
                    if first.endswith("_real") and self.on_command is not None and self.on_command(text):
                        pass  # el mando del dinero real (/parar_real, /pausar_real…): antes que /parar, que empieza igual
                    elif text.startswith("/parar"):
                        self.halt("pedida por Telegram")
                    elif text.startswith("/reanudar"):
                        self.resume()
                    elif text.startswith("/") and self.on_command is not None and self.on_command(text):
                        pass  # comandos de otras piezas (p. ej. /deshacer del vigilante)
                    elif text.startswith("/estado"):
                        self.notify("\n".join(ex.status_line() for ex in (self, *self.others)))
            except Exception as e:  # noqa: BLE001
                log.debug("Telegram getUpdates: %s", e)
                await asyncio.sleep(30)

    async def _reconcile_loop(self) -> None:
        """En real, una vez al día: la posición del exchange debe ser la que dicen las órdenes registradas."""
        while True:
            await asyncio.sleep(3600)
            if self.mode != "real":
                continue
            day = datetime.now(timezone.utc).date().isoformat()
            if self.ledger.kv_get("exec.reconciled_day") == day:
                continue
            for coin in self.allowed:
                expected = next((o.get("position_after") for o in self.st["orders"]
                                 if o["coin"] == coin and "position_after" in o), 0.0)
                actual = await self.real_position(coin)
                if abs(actual - (expected or 0.0)) > 1e-9:
                    self._event(f"CUADRE: {coin} en {self.VENUE} {actual}, según el registro {expected}. Revisar.")
            self.ledger.kv_set("exec.reconciled_day", day)

    def status_line(self) -> str:
        holding = ", ".join(f"{k} ({v['coin']})" for k, v in self.st["holding"].items()) or "ninguna"
        return (f"💶 {self.VENUE}: modo {self.mode} · {'PARADO' if self.halted else 'activo'} · dentro: {holding} · "
                f"órdenes registradas {len(self.st['orders'])} · bloqueadas {self.st['blocked']}")

    def summary(self) -> dict:
        real = [o for o in self.st["orders"] if o.get("status") == "ejecutada"]
        return {"mode": self.mode, "halted": self.halted, "signer": self.signer, "account": self.account,
                "allowed": list(self.allowed), "max_usd": self.max_usd, "max_daily_loss": self.max_daily_loss,
                "orders": self.st["orders"][:15], "blocked": self.st["blocked"], "sim_pos": self.st["sim_pos"],
                "capital": self.capital, "max_weight": MAX_WEIGHT,
                "holding": {k: v["coin"] for k, v in self.st["holding"].items()},
                "avg_slip": (sum(o["slip"] for o in real) / len(real)) if real else None}
