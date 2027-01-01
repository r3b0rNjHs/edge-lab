"""Módulo de dinero real para las X-Perps de OKX Europe (MiFID II; CNMV registro 5024), la vía regulada desde España.

Mismos tres modos que el de Hyperliquid (EDGE_OKX_EXEC_MODE: papel | ensayo | real; por defecto ensayo) y los
mismos frenos y reparto del capital (hereda de `HlExecutor`, ver `execution.py`):

- papel: no hace nada.
- ensayo: por cada decisión de una estrategia conectada prepara la orden real (X-Perp vigente, lado, contratos
  redondeados al lote, precio límite IOC redondeado al tick), la FIRMA como la firmaría OKX (HMAC-SHA256) y pasa
  todos los frenos, pero NO la envía. Sin clave configurada firma con un secreto desechable del ensayo.
- real: además la envía, consulta lo ejecutado y la posición resultante, y avisa de cualquier diferencia.

Frenos: parada de emergencia común con Hyperliquid (`data/PARAR`, /parar por Telegram), solo mercados autorizados
(EDGE_OKX_EXEC_ALLOWED) y, en real, solo estrategias aprobadas por el director; tope por orden (EDGE_EXEC_MAX_USD);
sin apalancamiento (apalancamiento 1 en margen aislado, y nunca más que el efectivo libre de la cuenta); pérdida
diaria máxima (EDGE_EXEC_MAX_DAILY_LOSS); precio del libro a menos de un 1 % del índice de OKX.

La clave de API de OKX se crea con permiso de «Operar» (Trade) y SIN permiso de «Retirar» (Withdraw), y se ata a
la IP del VPS. La cuenta debe estar en modo de posición «neto» (net mode), el de por defecto.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import math
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

import httpx

from .execution import MAX_ORACLE_DEV, REBALANCE_BAND, SLIPPAGE, BATCH_WAIT, HlExecutor
from .ledger import Ledger
from .xperps import TAG

log = logging.getLogger(__name__)

HOST = "https://eea.okx.com"
MIN_ORDER_USD = 5.0  # por debajo, la comisión mínima y el redondeo se comen la orden


def okx_sign(secret: str, ts: str, method: str, path: str, body: str = "") -> str:
    """Firma de la API v5 de OKX: base64(HMAC-SHA256(secreto, ts + MÉTODO + ruta + cuerpo))."""
    mac = hmac.new(secret.encode(), (ts + method.upper() + path + body).encode(), hashlib.sha256)
    return base64.b64encode(mac.digest()).decode()


def iso_ts(now: float | None = None) -> str:
    t = datetime.fromtimestamp(now if now is not None else time.time(), timezone.utc)
    return t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03d}Z"


def floor_to(x: float, step: float) -> float:
    n = math.floor(x / step + 1e-9)
    return round(n * step, 10)


def round_to(x: float, step: float) -> float:
    return round(round(x / step) * step, 10)


class OkxEuExecutor(HlExecutor):
    VENUE = "OKX Europe"
    FEE_PAUSE = 0.5  # segundos entre consultas de comisión por par (OKX limita 5 cada 2 s)

    def __init__(self, ledger: Ledger, http: httpx.AsyncClient, data_dir: Path, mode: str = "ensayo",
                 key: str | None = None, secret: str | None = None, passphrase: str | None = None,
                 max_usd: float = 100.0, max_daily_loss: float = 0.05, allowed: tuple[str, ...] = ("QQQ", "SOXL"),
                 notify: Callable[[str], None] | None = None, capital: float = 100.0,
                 batch_wait: float = BATCH_WAIT):
        # no se llama al __init__ de Hyperliquid: otra clave, otro estado; se comparten frenos y reparto
        self.ledger = ledger
        self.http = http
        self.data_dir = Path(data_dir)
        self.notify = notify or (lambda msg: None)
        self.max_usd = max_usd
        self.max_daily_loss = max_daily_loss
        self.allowed = tuple(allowed)
        self.tg_token, self.tg_chat = None, None  # Telegram lo atiende el ejecutor de Hyperliquid
        self.on_command = None
        self.capital = capital
        self.batch_wait = batch_wait
        self._pending: list[dict] = []
        self._flush_task = None
        self.mode = mode if mode in ("papel", "ensayo", "real") else "ensayo"
        if self.mode == "real" and not (key and secret and passphrase):
            log.warning("OKX Europe: modo real sin EDGE_OKX_API_KEY/SECRET/PASSPHRASE: se queda en ensayo")
            self.mode = "ensayo"
        self.key = key or "ensayo"
        self.secret = secret or self._rehearsal_secret()
        self.passphrase = passphrase or "ensayo"
        self.signer = f"clave {self.key[:6]}…" if key else "secreto desechable del ensayo"
        self.account = "OKX Europe" if key else None
        self._inst: dict[str, dict] = {}
        self._lever_set: set[str] = set()
        self.st: dict = ledger.kv_get("exec_okx.state", {}) or {}
        for k, v in (("orders", []), ("sim_pos", {}), ("day", None), ("day_start_value", None), ("blocked", 0),
                     ("holding", {})):
            self.st.setdefault(k, v)

    # --- utilidades ---
    def _rehearsal_secret(self) -> str:
        p = self.data_dir / "ensayo_okx_secreto_desechable"
        if p.exists():
            return p.read_text().strip()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        s = secrets.token_hex(16)
        p.write_text(s)
        os.chmod(p, 0o600)
        return s

    def _save(self) -> None:
        self.ledger.kv_set("exec_okx.state", self.st)

    def _event(self, msg: str, telegram: bool = True) -> None:
        log.info("[ejecución OKX] %s", msg)
        self.ledger.event("info", "ejecucion_okx", msg, time.time())
        if telegram:
            self.notify(f"🇪🇺 {msg}")

    def _headers(self, method: str, path: str, body: str = "") -> dict:
        ts = iso_ts()
        return {"OK-ACCESS-KEY": self.key, "OK-ACCESS-SIGN": okx_sign(self.secret, ts, method, path, body),
                "OK-ACCESS-TIMESTAMP": ts, "OK-ACCESS-PASSPHRASE": self.passphrase, "Content-Type": "application/json"}

    async def _public(self, path: str, **params) -> list[dict]:
        r = await self.http.get(f"{HOST}/api/v5/{path}", params=params, timeout=20)
        r.raise_for_status()
        d = r.json()
        if d.get("code") != "0":
            raise RuntimeError(f"OKX {path}: {d.get('msg')}")
        return d["data"]

    def _priv_http(self):
        """Cliente para las peticiones con clave: siempre por IPv4, para que salgan de la IP que está en la lista
        blanca de la clave (el VPS habla con OKX por IPv6 si puede, y OKX ata la clave a IPv4)."""
        if not isinstance(self.http, httpx.AsyncClient):
            return self.http  # en los tests
        if getattr(self, "_ipv4", None) is None:
            self._ipv4 = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
        return self._ipv4

    async def _private(self, method: str, path: str, params: dict | None = None, body: dict | None = None) -> list[dict]:
        """Petición firmada. Solo se usa en modo real."""
        full = f"/api/v5/{path}"
        if params:
            full += "?" + "&".join(f"{k}={v}" for k, v in params.items())
        raw = json.dumps(body, separators=(",", ":")) if body is not None else ""
        h = self._headers(method, full, raw)
        http = self._priv_http()
        if method == "GET":
            r = await http.get(HOST + full, headers=h, timeout=20)
        else:
            r = await http.post(HOST + full, content=raw, headers=h, timeout=20)
        d = r.json()
        if d.get("code") != "0":
            det = (d.get("data") or [{}])[0]
            raise RuntimeError(f"OKX {path}: {d.get('msg')} {det.get('sMsg', '')}".strip())
        return d["data"]

    async def inst(self, coin: str) -> dict:
        """La X-Perp vigente de una moneda: id, valor del contrato, lote, mínimo y tick."""
        if coin not in self._inst:
            rows = [i for i in await self._public("public/instruments", instType="FUTURES",
                                                  instFamily=f"{coin}-USD{TAG}") if i.get("state") == "live"]
            if not rows:
                raise RuntimeError(f"no hay X-Perp viva de {coin}")
            i = sorted(rows, key=lambda r: r["instId"])[0]
            self._inst[coin] = {"id": i["instId"], "ct_val": float(i["ctVal"]), "lot": float(i["lotSz"]),
                                "min": float(i.get("minSz") or i["lotSz"]), "tick": float(i["tickSz"])}
        return self._inst[coin]

    async def oracle(self, coin: str) -> float | None:
        return float((await self._public("market/index-tickers", instId=f"{coin}-USD"))[0]["idxPx"])

    async def book(self, coin: str) -> tuple[float, float]:
        t = (await self._public("market/ticker", instId=(await self.inst(coin))["id"]))[0]
        return float(t["bidPx"]), float(t["askPx"])

    async def real_position(self, coin: str) -> float:
        """Posición real en contratos (con signo, modo neto)."""
        rows = await self._private("GET", "account/positions", {"instId": (await self.inst(coin))["id"]})
        return sum(float(p.get("pos") or 0) for p in rows)

    async def equity(self, mode: str) -> float:
        if mode == "real":
            return float((await self._private("GET", "account/balance"))[0]["totalEq"])
        return self.capital

    async def free_cash(self) -> float:
        """Efectivo no comprometido: valor de la cuenta menos el nocional de lo abierto (sin apalancamiento)."""
        eq = await self.equity("real")
        used = sum(abs(float(p.get("notionalUsd") or 0)) for p in await self._private("GET", "account/positions"))
        return max(0.0, eq - used)

    async def _daily_loss_ok(self) -> bool:
        if self.mode != "real":
            return True
        value = await self.equity("real")
        day = datetime.now(timezone.utc).date().isoformat()
        if self.st["day"] != day:
            self.st["day"], self.st["day_start_value"] = day, value
        start = self.st["day_start_value"] or value
        if start > 0 and value / start - 1 < -self.max_daily_loss:
            self.halt(f"la cuenta real de OKX Europe ha perdido {value / start - 1:.1%} hoy "
                      f"(límite −{self.max_daily_loss:.0%})")
            return False
        return True

    async def _ensure_lever_1(self, inst_id: str) -> None:
        if inst_id not in self._lever_set:
            await self._private("POST", "account/set-leverage", body={"instId": inst_id, "lever": "1",
                                                                       "mgnMode": "isolated"})
            self._lever_set.add(inst_id)

    # --- orden ---
    async def _rebalance(self, strategy: str, coin: str, mode: str, target: float) -> None:
        try:
            bid, ask = await self.book(coin)
            i = await self.inst(coin)
            pos = await self.real_position(coin) if mode == "real" else self.st["sim_pos"].get(coin, 0.0)
        except Exception as e:  # noqa: BLE001
            log.warning("[ejecución OKX] ajuste de %s: %s", coin, e)
            return
        cur = abs(pos) * i["ct_val"] * (bid + ask) / 2
        if target <= 0 or abs(cur / target - 1) <= REBALANCE_BAND or abs(cur - target) < MIN_ORDER_USD:
            return
        if cur < target:
            await self._execute(strategy, coin, True, bid, ask, ask, notional=target - cur, note="ajuste del reparto")
        else:
            await self._execute(strategy, coin, False, bid, ask, bid,
                                sz=floor_to((cur - target) / bid / i["ct_val"], i["lot"]), note="ajuste del reparto")

    def order_body(self, inst: dict, is_buy: bool, px: float, sz: float, reduce_only: bool) -> dict:
        return {"instId": inst["id"], "tdMode": "isolated", "side": "buy" if is_buy else "sell", "ordType": "ioc",
                "px": f"{px:.10g}", "sz": f"{sz:.10g}", "reduceOnly": reduce_only,
                "clOrdId": f"edge{int(time.time() * 1000)}"}

    async def _execute(self, strategy: str, coin: str, is_buy: bool, bid: float, ask: float, paper_px: float,
                       notional: float | None = None, close: bool = False, sz: float | None = None,
                       note: str = "") -> dict | None:
        """Prepara (y en real envía) una orden. `sz` va en contratos y fija el tamaño de una venta parcial."""
        if self.halted:
            self._block(strategy, coin, "parada de emergencia activa")
            return None
        if coin not in self.allowed:
            self._block(strategy, coin, "mercado no autorizado (EDGE_OKX_EXEC_ALLOWED)")
            return None
        mode = self._mode_for(strategy)
        reduce_only = close or sz is not None
        try:
            i = await self.inst(coin)
            orc = await self.oracle(coin)
            mid = (bid + ask) / 2
            if orc and abs(mid / orc - 1) > MAX_ORACLE_DEV:
                self._block(strategy, coin, f"precio del libro {mid:,.2f} lejos del índice {orc:,.2f}")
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
                    usd = min(usd, await self.free_cash())  # sin apalancamiento
                sz = floor_to(usd / ask / i["ct_val"], i["lot"])
            px = round_to(ask * (1 + SLIPPAGE) if is_buy else bid * (1 - SLIPPAGE), i["tick"])
            usd_px = sz * i["ct_val"] * px
            if not reduce_only and (sz < i["min"] or usd_px < MIN_ORDER_USD):
                self._block(strategy, coin, f"orden de {usd_px:.2f} $ ({sz} contratos): por debajo del mínimo")
                return None
            body = self.order_body(i, is_buy, px, sz, reduce_only)
            raw = json.dumps(body, separators=(",", ":"))
            headers = self._headers("POST", "/api/v5/trade/order", raw)
            row = {"ts": time.time(), "mode": mode, "strategy": strategy, "coin": coin, "inst": i["id"],
                   "side": "compra" if is_buy else "venta", "sz": sz, "limit": px, "bid": bid, "ask": ask,
                   "paper_px": paper_px, "signer": self.signer, "status": "firmada (no enviada)",
                   "usd": round(sz * i["ct_val"] * paper_px, 2), "note": note,
                   "sign": headers["OK-ACCESS-SIGN"][:12] + "…"}
            if mode == "ensayo":
                pos = self.st["sim_pos"].get(coin, 0.0) + (sz if is_buy else -sz)
                self.st["sim_pos"][coin] = round(pos, 10) if abs(pos) > 1e-12 else 0.0
                self._record(row)
                self._event(f"ensayo: {row['side']} {sz} contratos de {i['id']} (~{row['usd']:,.0f} $) límite "
                            f"{px:,.2f} (papel {paper_px:,.2f}){' · ' + note if note else ''}; orden firmada, NO enviada", telegram=False)  # usuario, 1-1-2027
                return row
            # --- real ---
            await self._ensure_lever_1(i["id"])
            res = (await self._private("POST", "trade/order", body=body))[0]
            ord_id = res.get("ordId")
            await_s = 0.0
            det: dict = {}
            while await_s < 5:  # una IOC se resuelve al momento; se espera a que OKX la dé por terminada
                det = (await self._private("GET", "trade/order", {"instId": i["id"], "ordId": ord_id}))[0]
                if det.get("state") in ("filled", "canceled", "partially_filled", "mmp_canceled"):
                    break
                await asyncio.sleep(0.5)
                await_s += 0.5
            filled = float(det.get("accFillSz") or 0)
            if filled > 0:
                avg = float(det.get("avgPx") or px)
                row.update(status="ejecutada", filled=filled, avg_px=avg, slip=avg / paper_px - 1,
                           fee=float(det.get("fee") or 0))
            else:
                row.update(status="error", why=f"sin ejecutar (estado {det.get('state')})")
            pos = await self.real_position(coin)
            row["position_after"] = pos
            self._record(row)
            if row["status"] != "ejecutada":
                self._event(f"REAL: orden {row['side']} {i['id']} NO ejecutada: {row.get('why')}")
            else:
                self._event(f"REAL: {row['side']} {filled} contratos de {i['id']} a {row['avg_px']:,.2f} "
                            f"(papel {paper_px:,.2f}, diferencia {row['slip']:+.3%}); posición {pos}")
                if filled + 1e-12 < sz:
                    self._event(f"REAL: ejecución PARCIAL ({filled} de {sz}); revisar")
            return row
        except Exception as e:  # noqa: BLE001 — una orden fallida se avisa y no tumba al laboratorio
            log.exception("[ejecución OKX] error")
            self._block(strategy, coin, f"error: {e}")
            return None

    # --- comprobación de la clave (solo lee) ---
    async def check(self) -> list[tuple[bool, str]]:
        """Lo que se comprueba de la cuenta y la clave antes de dejarla operar. No envía ninguna orden."""
        out: list[tuple[bool, str]] = []
        cfg = (await self._private("GET", "account/config"))[0]
        perm = set((cfg.get("perm") or "").split(","))
        out.append(("withdraw" not in perm, f"permisos de la clave: {cfg.get('perm')} (no debe incluir withdraw)"))
        out.append(("trade" in perm, "la clave puede operar (trade)"))
        out.append((bool(cfg.get("ip")), f"atada a IP: {cfg.get('ip') or 'NO (caduca a los 14 días y es menos segura)'}"))
        out.append((cfg.get("posMode") == "net_mode", f"modo de posición: {cfg.get('posMode')} (debe ser net_mode)"))
        eq = await self.equity("real")
        out.append((True, f"valor de la cuenta: {eq:,.2f} $"))
        for typ, name in (("SPOT", "contado"), ("FUTURES", "X-Perps")):
            try:  # informativo: no bloquea. OKX da la comisión en negativo (lo que se paga)
                f = (await self._private("GET", "account/trade-fee", params={"instType": typ}))[0]
                mk, tk = abs(float(f.get("maker") or 0)), abs(float(f.get("taker") or 0))
                out.append((True, f"comisiones de {name} (nivel {f.get('level') or '—'}): maker {mk:.4%} · taker {tk:.4%}"))
                for g in f.get("feeGroup") or []:  # desde 2026 OKX cobra por grupos de pares (palanca 2b)
                    out.append((True, f"  grupo {g.get('groupId')}: maker {abs(float(g.get('maker') or 0)):.4%} · "
                                      f"taker {abs(float(g.get('taker') or 0)):.4%}"))
            except Exception as e:  # noqa: BLE001
                out.append((True, f"comisiones de {name}: no se pudieron leer ({str(e)[:80]})"))
        # contado, par a par: los grandes y uno pequeño de los que mira el gemelo de contado
        for inst in ("BTC-USDC", "ETH-USDC", "SOL-USDC", "DOGE-USDC", "PEPE-USDC"):
            await asyncio.sleep(self.FEE_PAUSE)  # OKX limita esta consulta (5 cada 2 s)
            try:
                f = (await self._private("GET", "account/trade-fee", params={"instType": "SPOT", "instId": inst}))[0]
                mk, tk = abs(float(f.get("maker") or 0)), abs(float(f.get("taker") or 0))
                grp = ", ".join(f"grupo {g.get('groupId')} {abs(float(g.get('maker') or 0)):.4%}/"
                                f"{abs(float(g.get('taker') or 0)):.4%}" for g in f.get("feeGroup") or [])
                out.append((True, f"  {inst}: maker {mk:.4%} · taker {tk:.4%}" + (f" ({grp})" if grp else "")))
            except Exception as e:  # noqa: BLE001
                out.append((True, f"  {inst}: no se pudo leer ({str(e)[:60]})"))
        for coin in self.allowed:
            i = await self.inst(coin)
            out.append((True, f"{coin}: X-Perp {i['id']} · posición {await self.real_position(coin)} contratos"))
        return out

    # --- parada y cuadre (Telegram lo atiende el ejecutor de Hyperliquid) ---
    async def run(self) -> None:
        if self.mode == "real":
            try:
                bad = [m for ok, m in await self.check() if not ok]
            except Exception as e:  # noqa: BLE001
                bad = [f"no se pudo comprobar la clave: {e}"]
            if bad:
                self.mode = "ensayo"
                self._event("modo real DESACTIVADO, se queda en ensayo: " + "; ".join(bad))
        await asyncio.gather(self._watch_stop(), self._reconcile_loop())

    async def close_all(self, why: str) -> None:
        for coin in self.allowed:
            try:
                pos = await self.real_position(coin)
                if pos == 0:
                    continue
                i = await self.inst(coin)
                bid, ask = await self.book(coin)
                is_buy = pos < 0
                px = round_to(ask * 1.01 if is_buy else bid * 0.99, i["tick"])
                await self._private("POST", "trade/order", body=self.order_body(i, is_buy, px, abs(pos), True))
                self._event(f"REAL: posición de {i['id']} cerrada ({why}); ahora {await self.real_position(coin)}")
            except Exception as e:  # noqa: BLE001
                self._event(f"REAL: no se pudo cerrar {coin}: {e}. ¡Ciérrala a mano en la web de OKX!")

    def summary(self) -> dict:
        out = super().summary()
        out["venue"] = self.VENUE
        return out
