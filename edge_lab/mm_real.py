"""Las microtransacciones con órdenes de verdad en las X-Perps de OKX Europe (30-12-2026, decisión del usuario).

**El módulo real se ajusta al papel, no al revés** (29-12). La gemela `market_maker_v16_xp_real` es la MISMA clase que la v16_xp
de papel, con el mismo escáner y los mismos datos, y decide con el mismo código (`tick`, `_quote_flat`, `_manage_inventory`,
frenos, tamaños). Solo cambian dos cosas:

1. Las órdenes que la estrategia quiere tener (`strategy.orders`) se ponen de verdad en OKX. `OkxMMBridge.sync` compara lo que
   quiere con lo que hay puesto y manda por el WebSocket privado: poner (post_only, solo maker), mover (amend con cxlOnFail) o
   quitar. Las de cierre van con reduceOnly.
2. Los llenados llegan de OKX (canal `orders`), no de la simulación. Entran por `real_fill`, que hace la misma contabilidad del
   papel, con el precio y la comisión reales. Los cierres a mercado (stop, timeout, freno) se mandan como orden de mercado
   reduceOnly y se apuntan cuando OKX confirma el llenado.

Modos (EDGE_MM_REAL_MODE): `off` (por defecto, no existe), `demo` (el modo de prueba de OKX Europe: misma dirección REST con la
cabecera x-simulated-trading: 1, WebSocket wseeapap y una clave de prueba EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE) y `real`
(la clave EDGE_OKX_API_*, y solo si el director tiene aprobada la v16_xp).

Frenos, además de los de la estrategia (freno del −20 %, pausas del vigilante, stop):
- parada de emergencia común (`data/PARAR`, /parar): quita todas las órdenes y no pone ninguna;
- «cancelar todo si me caigo» de OKX (cancel-all-after a 30 s, renovado cada 10 s, por etiqueta): si el bot se cuelga, OKX quita sus
  órdenes (solo las que llevan su etiqueta);
- tope por orden (EDGE_MM_REAL_MAX_USD) y capital propio (EDGE_MM_REAL_CAPITAL);
- apalancamiento 1x con margen aislado en cada moneda antes de su primera orden (la liquidación, lejos del stop del 40 %);
- cuadre con OKX cada 30 s: si la posición de OKX y la de la estrategia no coinciden dos veces seguidas, se para y avisa;
- al arrancar, quita todas las órdenes que hubiera; si OKX tiene una posición que la estrategia no conoce, no opera y avisa.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import math
import socket
import time
from pathlib import Path
from typing import Callable

import httpx

from .execution_okx import okx_sign, iso_ts, floor_to, round_to
from .strategies.market_maker_v2 import MMOrder, MarketMakerV16XPerp

log = logging.getLogger(__name__)

HOST = "https://eea.okx.com"
WS = {"real": "wss://wseea.okx.com/ws/v5/private", "demo": "wss://wseeapap.okx.com/ws/v5/private"}
CAA_TIMEOUT = 30       # segundos: OKX quita todas las órdenes si no le renovamos el aviso
CAA_EVERY = 10.0
RECONCILE_EVERY = 30.0
SYNC_EVERY = 0.25
CLOSE_RETRY = 15
LEVER_RETRY = 15.0     # s: tras un fallo al poner 1x, no se reintenta esa moneda antes
# Stop de respaldo en OKX (usuario, 1-1-2027): una orden condicional de OKX que cierra la posición entera (closeFraction=1, a
# mercado) si el precio de marca pasa el stop del bot más 5 puntos. Vive en OKX: si el VPS se cae, las órdenes puestas las quita
# cancel-all-after, pero las posiciones se quedaban sin freno. Con el bot vivo no actúa (el bot cierra antes, al 40 %). No aparta
# saldo («will not freeze your free margin», documentación de OKX) y cancel-all-after no la toca (solo quita órdenes del libro).
BACKUP_EXTRA_BP = 500.0
BACKUP_MOVE = 0.01      # se mueve (amend) si el precio de entrada cambió más de un 1 % del precio del stop
BACKUP_RETRY = 300.0    # tras un rechazo de OKX, no se vuelve a pedir en esa moneda antes de 5 min
BLOCK_CODES = {"51155"}  # «restringido por la normativa local»: no se vuelve a pedir en ese contrato
_RESTRICTED: dict[str, dict[str, str]] = {}  # ruta del archivo → {moneda: motivo}: un solo dict por cuenta, compartido por los dos bots


def start_mode(ledger, name: str, mode: str, capital: float) -> None:
    """Al cambiar de modo (prueba → real o al revés), el registro del modo anterior se aparta (queda con el nombre
    «<estrategia>__<modo anterior>», no se borra) y la estrategia empieza de cero con su capital y sin posiciones (1-1-2027: que las
    posiciones y resultados de juguete no se mezclen con el dinero real). Llamar ANTES de crear la estrategia."""
    key = f"modo_real.{name}"
    old = ledger.kv_get(key)
    if old == mode:
        return
    if old is None and mode != "real":
        ledger.kv_set(key, mode)  # primera vez en prueba: se deja lo que hubiera
        return
    tag = f"{name}__{old or 'prueba'}"
    with ledger.conn:
        for t in ("fills", "round_trips", "equity", "events"):
            ledger.conn.execute(f"UPDATE {t} SET strategy=? WHERE strategy=?", (tag, name))
        ledger.conn.execute("DELETE FROM kv WHERE key LIKE ?", (f"{name}.%",))
        ledger.conn.execute("DELETE FROM accounts WHERE strategy=?", (name,))
    ledger.kv_set(key, mode)
    ledger.event("warning", name, f"empieza en modo {mode} con {capital:g} $: el registro del modo {old or 'prueba'} queda aparte como {tag}",
                 time.time())


def coin_of(inst_id: str) -> str:
    return inst_id.split("-")[0]


def restricted_coins(data_dir: Path, mode: str) -> dict[str, str]:
    """Monedas de X-Perps que OKX no deja operar a esta cuenta (51155, «normativa local»), guardadas en disco (1-1-2027).

    Antes se olvidaban en cada reinicio: tras cada despliegue se volvía a chocar con ellas, y el escáner de la v16 seguía eligiéndolas
    (el 31-12 dos de sus tres monedas, TRIA y XPL, estaban restringidas). Un archivo por modo: la cuenta de prueba y la real pueden
    tener restricciones distintas. Es por moneda, no por contrato, para que valga también tras un cambio de contrato."""
    f = Path(data_dir) / f"okx_restringidas_{mode}.json"
    key = str(f)
    if key not in _RESTRICTED:
        try:
            _RESTRICTED[key] = {str(k): str(v) for k, v in json.loads(f.read_text()).items()}
        except (OSError, ValueError, AttributeError):
            _RESTRICTED[key] = {}
    return _RESTRICTED[key]


def save_restricted(data_dir: Path, mode: str) -> None:
    f = Path(data_dir) / f"okx_restringidas_{mode}.json"
    try:
        f.write_text(json.dumps(restricted_coins(data_dir, mode), ensure_ascii=False, indent=1))
    except OSError as e:
        log.warning("no se pudo guardar %s: %s", f, e)
BALANCE_EVERY = 60     # saldo en USDC (el margen de las X-Perps), cada minuto
NO_BALANCE_CODES = {"51008", "51004", "51119", "51131"}  # OKX: saldo o margen insuficiente
NO_BALANCE_RETRY = 5   # tras un «sin saldo», se vuelve a leer el saldo a los 5 s y hasta entonces no se pide nada
MAINT_EVERY = 300      # avisos de mantenimiento de OKX (system/status), cada 5 min
MAINT_BEFORE = 600     # se quitan las órdenes 10 min antes de un mantenimiento y no se ponen hasta 1 min después
MAINT_AFTER = 60
MAINT_TYPES = {"0", "5", "8", "9"}  # WebSocket y servicio de órdenes (todo o por tandas de cuentas o productos).0     # un cierre a mercado sin llenado en 15 s se vuelve a mandar


class MarketMakerV16XPerpReal(MarketMakerV16XPerp):
    """La v16_xp que opera de verdad: misma regla; los llenados vienen de OKX (ver el docstring del módulo)."""

    name = "market_maker_v16_xp_real"
    TITLE = "🔁 Microtransacciones v16 en X-Perps (prueba)"
    SUBTITLE = "La v16 en las X-Perps de OKX Europe mandando las órdenes a OKX (cuenta de prueba, dinero de juguete): mismas decisiones que la de papel; los llenados y comisiones, los de OKX"
    ORDER_LATENCY = 0.0  # la latencia es la de verdad

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        cap = a[3] if len(a) > 3 else kw.get("capital")
        acc = self.account
        if (cap and abs(acc.start_capital - cap) > 1e-9 and not any(acc.positions.values())
                and not self.ledger.round_trips(self.name)):
            # sin ninguna operación todavía: empieza con el capital nuevo (30-12: de 10 $ al mismo que el papel)
            acc.cash = acc.start_capital = float(cap)
            with self.ledger.conn:
                self.ledger.conn.execute("UPDATE accounts SET cash=?, start_capital=? WHERE strategy=?", (acc.cash, acc.cash, self.name))
        self._cleanup(cap)
        self.bridge: OkxMMBridge | None = None
        self.closing: dict[str, tuple[float, str]] = {}  # moneda → (cuándo se mandó el cierre a mercado, motivo)

    CLEANUPS = {"2026-12-30-ensayos": "los llenados de los ensayos de la cuenta de prueba se apuntaron a esta estrategia"}

    def _cleanup(self, cap: float | None) -> None:
        """Limpiezas de una sola vez del registro de esta estrategia (lo que se apuntó por un fallo ya arreglado): borra sus
        llenados, viajes y curva, y vuelve a empezar con el capital, sin posiciones."""
        done = set(self.ledger.kv_get(f"{self.name}.limpiezas", []) or [])
        todo = [k for k in self.CLEANUPS if k not in done]
        if not todo:
            return
        cap = float(cap or self.account.start_capital)
        with self.ledger.conn:
            for t in ("fills", "round_trips", "equity"):
                self.ledger.conn.execute(f"DELETE FROM {t} WHERE strategy=?", (self.name,))
            self.ledger.conn.execute("DELETE FROM kv WHERE key LIKE ? AND key != ?", (f"{self.name}.%", f"{self.name}.limpiezas"))
            self.ledger.conn.execute("UPDATE accounts SET cash=?, start_capital=?, positions='{}' WHERE strategy=?", (cap, cap, self.name))
        self.ledger.kv_set(f"{self.name}.limpiezas", sorted(done | set(todo)))
        self.account.cash = self.account.start_capital = cap
        self.account.positions = {}
        self.inv, self.counters, self.halted, self.paused = {}, {}, False, False
        for k in todo:
            self.ledger.event("info", self.name, f"registro limpiado ({k}): {self.CLEANUPS[k]}", time.time())

    def summary(self, now: float) -> dict:
        out = super().summary(now)
        out["okx"] = self.bridge.summary() if self.bridge else None  # conexión, órdenes puestas, rechazos (para el panel)
        return out

    # --- lo que en papel simula el mercado ------------------------------------------------------------------------
    def on_trade(self, t) -> None:  # los llenados los da OKX: aquí no se simula nada
        return

    def _taker_close(self, inst: str, q, now: float, reason: str) -> None:
        self.orders.get(inst, {}).clear()
        sent = self.closing.get(inst)
        if sent and now - sent[0] < CLOSE_RETRY:
            return
        self.closing[inst] = (now, reason)
        if self.bridge:
            self.bridge.market_close(inst, self.account.positions.get(inst, 0.0), reason)
        self._count(f"taker.{reason}")

    def _manage_inventory(self, inst: str, q, pos: float, orders: dict, now: float) -> None:
        if inst in self.closing:  # ya hay un cierre a mercado en camino: nada más que hacer hasta que llegue
            orders.clear()
            t, reason = self.closing[inst]
            if now - t >= CLOSE_RETRY:
                self._taker_close(inst, q, now, reason)
            return
        super()._manage_inventory(inst, q, pos, orders, now)

    # --- llenados de verdad ---------------------------------------------------------------------------------------
    def real_fill(self, inst: str, side: str, px: float, qty: float, fee_usd: float, taker: bool, ts: float) -> None:
        """Un llenado confirmado por OKX (qty en unidades de la moneda, fee_usd ≥ 0 pagado). Misma contabilidad del papel."""
        pos = self.account.positions.get(inst, 0.0)
        sign = 1 if side == "buy" else -1
        rate = fee_usd / (qty * px) if qty > 0 and px > 0 else self.maker_fee
        self._count("real_fees_usd", fee_usd)
        # 1) añade a la posición (una entrada que se sigue llenando mientras llega su cancelación): se suma al inventario
        if pos != 0 and (pos > 0) == (sign > 0):
            inv = self.inv.get(inst)
            fee = self.account.apply_fill(side, inst, qty, px, rate)
            self.ledger.record_fill(self.name, inst, side, qty, px, fee, "taker" if taker else "maker", ts, note="suma")
            if inv:
                tot = inv["qty"] + qty
                inv["entry_px"] = (inv["entry_px"] * inv["qty"] + px * qty) / tot
                inv["qty"], inv["fee"] = tot, inv["fee"] + fee
            self._count("real_adds")
            self._dirty = True
            return
        # 2) cierre a mercado (stop, timeout, freno)
        if taker and inst in self.closing and pos != 0:
            reason = self.closing[inst][1]
            fee = self.account.apply_fill(side, inst, qty, px, rate)
            self.ledger.record_fill(self.name, inst, side, qty, px, fee, "taker", ts, note=reason)
            if self.account.positions.get(inst, 0.0) == 0:
                self.closing.pop(inst, None)
                self._close_trip(inst, px, ts, fee, f"taker-{reason}")
            elif inst in self.inv:
                inv = self.inv[inst]
                inv["x_qty"] = inv.get("x_qty", 0.0) + qty
                inv["x_val"] = inv.get("x_val", 0.0) + qty * px
                inv["x_fee"] = inv.get("x_fee", 0.0) + fee
            self._dirty = True
            return
        # 3) maker: entrada o cierre, igual que en papel (on_trade → _fill), con el precio de verdad
        orders = self.orders.setdefault(inst, {})
        o = orders.get(side)
        if o is not None:
            flat = pos == 0
            if qty >= o.qty * (1 - 1e-9) or flat:
                orders.pop(side)
            else:
                o.qty -= qty
        self._fill(inst, MMOrder(side, px, qty, ts, queue=0.0), ts, qty)


def ws_sign(secret: str, ts: str) -> str:
    return base64.b64encode(hmac.new(secret.encode(), f"{ts}GET/users/self/verify".encode(), hashlib.sha256).digest()).decode()


class OkxMMBridge:
    """Pone en OKX las órdenes que quiere la estrategia y le pasa los llenados de verdad (ver el docstring del módulo)."""

    LABEL = "Microtransacciones de verdad"   # en los avisos
    APPROVAL = "market_maker_v16_xp"          # en real, solo con esta estrategia aprobada por el director

    def __init__(self, strategy: MarketMakerV16XPerpReal, mode: str, key: str, secret: str, passphrase: str,
                 data_dir: Path, max_usd: float = 50.0, notify: Callable[[str], None] | None = None,
                 approved: Callable[[str], bool] | None = None, http: httpx.AsyncClient | None = None,
                 share: float = 1.0, max_loss_usd: float | None = None):
        self.s = strategy
        strategy.bridge = self
        self.mode = mode
        self.key, self.secret, self.passphrase = key, secret, passphrase
        self.data_dir = Path(data_dir)
        self.max_usd = max_usd
        self.notify = notify or (lambda m: None)
        self.approved = approved or (lambda name: False)
        self.http = http
        self.inst: dict[str, dict | None] = {}   # moneda de la estrategia → id de OKX, ct, lot, min, tick, code
        self.back: dict[str, str] = {}            # id de OKX → moneda de la estrategia
        self.live: dict[str, dict[str, dict]] = {}  # instId → lado → {clOrdId, ordId, px, sz, reduce, state}
        self.by_cl: dict[str, tuple[str, str]] = {}  # clOrdId → (instId, lado)
        self.ws = None
        self.ready = False
        self.stopped: str | None = None
        self.mismatch: dict[str, int] = {}
        self.counts: dict[str, int] = {}
        self._seq = 0
        self.lever_ok: set[str] = set()  # monedas ya puestas a 1x
        self.prefix = "mm"  # clOrdId de nuestras órdenes: al arrancar o reconectar solo se quitan las nuestras
        self._outbox: list[tuple[str, dict]] = []
        self.last_error: tuple[float, str] | None = None
        self.mkt_cl: dict[str, str] = {}
        self.usdc: dict | None = None          # {"eq": saldo, "avail": libre} en USDC, de account/balance
        self.balance_due = float("inf")        # lectura del saldo adelantada tras un «sin saldo»
        self.maint: str | None = None          # mantenimiento de OKX en curso o a punto: no se ponen órdenes  # clOrdId de los cierres a mercado → motivo (para ver sus rechazos)
        self.connected_ts: float | None = None
        # contratos de X-Perps que usa otro bot de la misma cuenta (cazar mechas de verdad, 31-12): ni se cuadran ni se opera en ellos.
        # El 31-12 a las 19:49 la v16 de prueba se paró al ver la posición del ensayo de cazar mechas en DOGE («no cuadra»).
        self.others: Callable[[], set[str]] = lambda: set()
        self.blocked: dict[str, str] = {}      # instId → motivo: contratos que OKX no deja operar (51155, normativa local); no se piden más
        self.restricted = restricted_coins(self.data_dir, mode)  # moneda → motivo, guardado en disco y compartido con el otro bot
        self.lever_wait: dict[str, float] = {}  # moneda → hasta cuándo no se reintenta el 1x (31-12: «Too Many Requests» con 10 a la vez)
        self.rejects: dict[str, str] = {}      # instId → último rechazo (para el panel)
        # prueba con dinero real de las dos a la vez (decisión del usuario 1-1-2027): cada bot usa como mucho su parte del saldo de la
        # cuenta («share» del USDC total, contando posiciones y entradas puestas), y con «max_loss_usd» perdidos deja de abrir
        # (solo cierra lo que tenga) y, ya sin nada, se para. Todo lo que pasa se apunta en data/real_diario/<estrategia>/<día>.jsonl.
        self.share = float(share)
        self.max_loss_usd = max_loss_usd
        self.winding: str | None = None
        self.manual: str | None = None  # parado o apagado por el mando (edge_lab/real_control.py): sin órdenes, los cierres a mercado siguen
        self.pos_usd: dict[str, float] = {}    # moneda de la estrategia → valor de su posición en OKX (notionalUsd)
        self.marks: dict[str, float] = {}      # moneda de la estrategia → precio de marca de OKX (para la pérdida)
        self.journal_dir = self.data_dir / "real_diario" / strategy.name
        self.backup: dict[str, dict] = {}       # moneda de la estrategia → {algoId, algoClOrdId, side, px}: el stop de respaldo en OKX
        self.backup_wait: dict[str, float] = {}  # moneda → hasta cuándo no se vuelve a pedir tras un rechazo
        self.backup_on = True                   # cazar mechas (sin stop) lo apaga

    # --- utilidades ---
    @property
    def halted(self) -> bool:
        return self.stopped is not None or self.manual is not None or (self.data_dir / "PARAR").exists()

    def _count(self, k: str) -> None:
        self.counts[k] = self.counts.get(k, 0) + 1

    def _j(self, kind: str, **data) -> None:
        """Diario para analizar la prueba: una línea JSON por suceso (órdenes mandadas, respuestas, llenados, saldo, cuadres)."""
        try:
            now = time.time()
            self.journal_dir.mkdir(parents=True, exist_ok=True)
            f = self.journal_dir / f"{time.strftime('%Y-%m-%d', time.gmtime(now))}.jsonl"
            with f.open("a") as fh:
                fh.write(json.dumps({"ts": round(now, 3), "modo": self.mode, "k": kind, **data}, ensure_ascii=False, default=str) + "\n")
        except OSError as e:
            log.warning("diario de %s: %s", self.s.name, e)

    def _note_pos(self, inst: str, p: dict) -> None:
        try:
            self.pos_usd[inst] = abs(float(p.get("notionalUsd") or 0))
            if p.get("markPx"):
                self.marks[inst] = float(p["markPx"])
        except (TypeError, ValueError):
            pass

    def used_usd(self) -> float:
        """Lo que usa este bot del saldo: posiciones (valor en OKX) y entradas puestas (a 1x el margen es su valor entero)."""
        orders = sum(o["px"] * o["sz"] * ((self.inst.get(i) or {}).get("ct") or 1.0)
                     for i, sides in self.live.items() for o in sides.values() if not o.get("reduce"))
        # una posición cuenta desde su llenado (con el precio del llenado), sin esperar al cuadre de 30 s que trae el valor de OKX
        pos = {i: abs(q) * self.marks.get(i, 0.0) for i, q in self.s.account.positions.items() if q}
        for i, v in self.pos_usd.items():
            pos[i] = max(pos.get(i, 0.0), v)
        return sum(pos.values()) + orders

    def fits(self, extra_usd: float) -> str | None:
        """¿Cabe una entrada de extra_usd más? None si cabe; si no, el motivo (se cuenta)."""
        if self.usdc is None:
            return None
        if extra_usd > self.usdc["avail"] * 0.98:
            return "sin_saldo"  # el margen de una entrada a 1x es su valor entero: sin USDC libre, no se pide
        if self.share < 1.0 and self.used_usd() + extra_usd > self.share * self.usdc["eq"]:
            return "sin_cupo"  # ya usa su parte del saldo de la cuenta: lo demás es del otro bot
        return None

    def loss_usd(self) -> float:
        """Pérdida de la estrategia desde su capital inicial, con las posiciones al precio de marca de OKX."""
        acc = self.s.account
        prices = {i: self.marks.get(i, 0.0) for i in acc.positions}
        if any(q and not prices.get(i) for i, q in acc.positions.items()):
            return 0.0  # sin precio de alguna posición: no se decide nada
        return acc.start_capital - acc.equity(prices)

    def check_loss(self) -> None:
        if self.max_loss_usd is None:
            return
        if self.winding is None:
            lost = self.loss_usd()
            if lost >= self.max_loss_usd:
                self.winding = f"pérdida de {lost:.2f} $ (tope {self.max_loss_usd:g} $)"
                self.s.ledger.kv_set(f"{self.s.name}.tope", {"motivo": self.winding, "ts": time.time()})  # sigue tras reiniciar
                msg = f"{self.LABEL} ({self.mode}): {self.winding}: deja de abrir y solo cierra lo que tiene"
                log.warning(msg)
                self.s.ledger.event("warning", self.s.name, msg, time.time())
                self.notify(msg)
                self._j("tope_perdida", perdida=round(lost, 4), tope=self.max_loss_usd)
        if self.winding and not any(self.s.account.positions.values()):
            self._stop(f"{self.winding}; ya sin posiciones")

    def _stop(self, why: str) -> None:
        if self.stopped is None:
            self.stopped = why
            msg = f"{self.LABEL} ({self.mode}) PARADAS: {why}"
            self._j("parada", motivo=why)
            log.warning(msg)
            self.s.ledger.event("warning", self.s.name, msg, time.time())
            self.notify(msg)

    def _cl(self) -> str:
        self._seq += 1
        return f"{self.prefix}{int(time.time())}{self._seq:04d}"[:32]

    def _headers(self, method: str, path: str, body: str = "") -> dict:
        ts = iso_ts()
        h = {"OK-ACCESS-KEY": self.key, "OK-ACCESS-SIGN": okx_sign(self.secret, ts, method, path, body),
             "OK-ACCESS-TIMESTAMP": ts, "OK-ACCESS-PASSPHRASE": self.passphrase, "Content-Type": "application/json"}
        if self.mode == "demo":
            h["x-simulated-trading"] = "1"
        return h

    async def rest(self, method: str, path: str, params: dict | None = None, body: dict | None = None) -> list[dict]:
        full = f"/api/v5/{path}" + ("?" + "&".join(f"{k}={v}" for k, v in params.items()) if params else "")
        raw = json.dumps(body, separators=(",", ":")) if body is not None else ""
        h = self._headers(method, full, raw)
        if method == "GET":
            r = await self.http.get(HOST + full, headers=h, timeout=20)
        else:
            r = await self.http.post(HOST + full, content=raw, headers=h, timeout=20)
        d = r.json()
        if d.get("code") != "0":
            det = (d.get("data") or [{}])[0]
            raise RuntimeError(f"OKX {path}: {d.get('msg')} {det.get('sMsg', '')}".strip())
        return d["data"]

    async def spec(self, inst: str) -> dict | None:
        """Contrato de una moneda de la estrategia. En el modo de prueba, OKX tiene otra X-Perp de la misma moneda (otro
        vencimiento y otro código, 30-12: 55 de las 275 monedas): se traduce por la familia (p. ej. NOT-USD). None si no hay."""
        if inst not in self.inst:
            fam = inst.split("_UM")[0]
            params = {"instType": "FUTURES"} if self.mode == "demo" else {"instType": "FUTURES", "instId": inst}
            r = await self.http.get(f"{HOST}/api/v5/public/instruments", params=params,
                                    headers={"x-simulated-trading": "1"} if self.mode == "demo" else None, timeout=20)
            rows = [i for i in r.json().get("data") or [] if i["instId"].split("_UM")[0] == fam and "_UM_XPERP" in i["instId"]
                    and i.get("state", "live") == "live"]  # solo X-Perps: la familia también tiene futuros con vencimiento
            if not rows:
                self.inst[inst] = None
                self._count("sin_contrato")
            else:
                i = sorted(rows, key=lambda x: x["instId"])[0]
                self.inst[inst] = {"id": i["instId"], "ct": float(i["ctVal"]), "lot": float(i["lotSz"]),
                                   "min": float(i.get("minSz") or i["lotSz"]), "tick": float(i["tickSz"]),
                                   "code": int(i["instIdCode"]) if i.get("instIdCode") else None,
                                   "max_mkt": float(i.get("maxMktSz") or 0) or None}
                self.back[i["instId"]] = inst
        return self.inst[inst]

    # --- arranque y cuadre ---
    async def start_checks(self) -> None:
        """Quita las órdenes que hubiera y comprueba que OKX no tenga posiciones que la estrategia no conoce."""
        if self.mode == "real" and not self.approved(self.APPROVAL):
            self._stop(f"modo real sin la aprobación del director para {self.APPROVAL}")
            return
        tope = self.s.ledger.kv_get(f"{self.s.name}.tope")
        if tope and self.max_loss_usd is not None:  # llegó al tope antes de reiniciar: sigue sin abrir (lo rearma el usuario)
            self.winding = f"{tope.get('motivo')} (desde antes de reiniciar)"
        await self.cancel_own("al arrancar")
        if self.backup_on:
            await self.backup_recover()
        await self.reconcile(first=True)
        if self.backup_on and self.stopped is None:
            await self.backup_sync()

    async def cancel_own(self, when: str) -> int:
        """Quita por REST todas las órdenes puestas de este bot (las de su etiqueta). Al arrancar y al apagarse (un despliegue):
        así no se llena nada mientras el bot no escucha, que al volver pararía el bot por no cuadrar."""
        n = 0
        for o in await self.rest("GET", "trade/orders-pending", {"instType": "FUTURES"}):
            if not (o.get("clOrdId") or "").startswith(self.prefix):
                continue
            try:
                await self.rest("POST", "trade/cancel-order", body={"instId": o["instId"], "ordId": o["ordId"]})
                n += 1
            except Exception as e:  # noqa: BLE001
                log.warning("cancelar %s: %s", when, e)
        self._j("quitar_ordenes", cuando=when, n=n)
        return n

    async def okx_positions(self) -> dict[str, float]:
        """Posición de OKX por instrumento, en unidades de la moneda (contratos × valor del contrato)."""
        out = {}
        others = self.others()
        for p in await self.rest("GET", "account/positions", {"instType": "FUTURES"}):
            n = float(p.get("pos") or 0)
            if n and p["instId"] not in others:
                inst = self.back.get(p["instId"], p["instId"])
                sp = self.inst.get(inst) or await self.spec(inst) or {"ct": 1.0}
                out[inst] = n * sp["ct"]
                self._note_pos(inst, p)
        for i in [i for i in self.pos_usd if i not in out]:
            self.pos_usd.pop(i, None)
        return out

    async def reconcile(self, first: bool = False) -> None:
        okx = await self.okx_positions()
        mine = {i: q for i, q in self.s.account.positions.items() if q}
        self._j("cuadre", okx=okx, estrategia=mine, valor=self.pos_usd, usado=round(self.used_usd(), 4))
        self.check_loss()
        for inst in set(okx) | set(mine):
            if not first and inst not in mine and inst not in self.inst:
                continue  # una moneda que no es nuestra (p. ej. el ensayo de la mecánica): solo cuenta al arrancar
            a, b = okx.get(inst, 0.0), mine.get(inst, 0.0)
            ct = (self.inst.get(inst) or {}).get("ct", 1.0)
            if abs(a - b) <= ct * 0.5:
                self.mismatch.pop(inst, None)
                continue
            if inst in self.s.closing:  # un cierre en camino: se mira en la siguiente
                continue
            self.mismatch[inst] = self.mismatch.get(inst, 0) + (2 if first else 1)
            if self.mismatch[inst] >= 2:
                self._stop(f"la posición de {inst} no cuadra: OKX {a:+.6g}, estrategia {b:+.6g}")

    async def ensure_lever_1(self, inst: str, sp: dict) -> bool:
        """Apalancamiento 1x antes de la primera orden de cada moneda (30-12: la cuenta venía a 3x; con margen aislado a 3x OKX
        liquida con un −33 %, antes que el stop del 40 %). Si no se puede poner, no se pone la orden."""
        if inst in self.lever_ok:
            return True
        if time.time() < self.lever_wait.get(inst, 0.0):
            return False
        try:
            await self.rest("POST", "account/set-leverage", body={"instId": sp["id"], "lever": "1", "mgnMode": "isolated"})
            self.lever_ok.add(inst)
            return True
        except Exception as e:  # noqa: BLE001
            self._count("sin_apalancamiento_1x")
            self.lever_wait[inst] = time.time() + LEVER_RETRY
            self.last_error = (time.time(), f"apalancamiento 1x en {sp['id']}: {e}"[:200])
            return False

    async def balance(self) -> None:
        """Saldo en USDC: es el margen de las X-Perps (los euros u otras monedas de la cuenta no cuentan)."""
        d = await self.rest("GET", "account/balance", {"ccy": "USDC"})
        det = [x for x in (d[0].get("details") or []) if x.get("ccy") == "USDC"] if d else []
        x = det[0] if det else {}
        self.usdc = {"eq": float(x.get("eq") or 0), "avail": float(x.get("availBal") or x.get("availEq") or 0)}
        self._j("saldo", **self.usdc)

    async def maintenance(self, now: float) -> None:
        """Avisos de mantenimiento de OKX (público): con uno del servicio de órdenes o del WebSocket en curso o a menos de 10 min,
        se quitan las órdenes y no se ponen otras hasta 1 min después de acabar. Los cierres a mercado no se bloquean."""
        env = "1" if self.mode == "real" else "2"
        found = None
        for state in ("ongoing", "scheduled"):
            r = await self.http.get(f"{HOST}/api/v5/system/status", params={"state": state}, timeout=20)
            for m in r.json().get("data") or []:
                if m.get("serviceType") not in MAINT_TYPES or m.get("env", env) != env:
                    continue
                begin, end = float(m.get("begin") or 0) / 1000, float(m.get("end") or 0) / 1000
                if begin - MAINT_BEFORE <= now <= (end or begin + 3600) + MAINT_AFTER:
                    found = f"{m.get('title', 'mantenimiento')} ({time.strftime('%d-%m %H:%M', time.gmtime(begin))}-" \
                            f"{time.strftime('%H:%M', time.gmtime(end)) if end else '?'} UTC)"
        if found and not self.maint:
            log.warning("microtransacciones de verdad: mantenimiento de OKX, sin órdenes: %s", found)
            self._count("mantenimientos")
        self.maint = found

    async def heartbeat(self) -> None:
        # por etiqueta (documentación de OKX): solo quita las órdenes con nuestra etiqueta, no las de un ensayo ni las puestas a mano
        await self.rest("POST", "trade/cancel-all-after", body={"timeOut": str(CAA_TIMEOUT), "tag": self.prefix})

    # --- órdenes ---
    def _queue(self, op: str, args: dict) -> None:
        self._outbox.append((op, args))

    def market_close(self, inst: str, pos: float, reason: str) -> None:
        """Cierre a mercado reduceOnly. Se permite aunque esté parado: solo reduce el riesgo."""
        sp = self.inst.get(inst)
        if not sp or not pos:
            return
        sz = floor_to(abs(pos) / sp["ct"], sp["lot"])
        if sz < sp["min"]:
            return
        cap = sp.get("max_mkt") or sz  # OKX rechaza una orden a mercado de más de maxMktSz contratos: se parte en trozos
        while sz >= sp["min"]:
            part = min(sz, cap)
            cl = self._cl()
            self.mkt_cl[cl] = reason
            self._queue("order", {"instId": sp["id"], "instIdCode": sp["code"], "tdMode": "isolated",
                                  "side": "sell" if pos > 0 else "buy", "ordType": "market", "sz": f"{part:.10g}",
                                  "reduceOnly": True, "clOrdId": cl, "tag": self.prefix})
            sz = floor_to(sz - part, sp["lot"])
        self._count("cierres_mercado")

    def cap_usd(self, inst: str) -> float:
        """Tope por orden: solo contra un fallo (p. ej. unidades mal), nunca contra lo que haría el papel (decisión del usuario 29-12:
        el real se ajusta al papel). El lote del papel crece con lo ganado (1/3 de 0,9 × capital), así que el tope crece con él."""
        try:
            lot = float(self.s._lot_usd(inst))
        except Exception:  # noqa: BLE001
            lot = 0.0
        return max(self.max_usd, 1.2 * lot)

    def desired(self) -> dict[str, dict[str, MMOrder]]:
        if self.halted or self.maint:  # parado o con mantenimiento de OKX: se quita todo (los cierres a mercado siguen)
            return {}
        others = self.others()
        out = {}
        for i, o in self.s.orders.items():
            if not o:
                continue
            if self.winding:  # tope de pérdida: solo las órdenes que cierran lo que hay
                pos = self.s.account.positions.get(i, 0.0)
                o = {k: v for k, v in o.items() if pos and (k == "sell") == (pos > 0)}
                if not o:
                    continue
            cid = (self.inst.get(i) or {}).get("id") or i
            if (cid in self.blocked or coin_of(cid) in self.restricted) and not self.s.account.positions.get(i):
                continue
            if others and (self.inst.get(i) or {}).get("id", i) in others and not self.s.account.positions.get(i):
                self._count("ocupada")  # otro bot de la cuenta tiene ahí posición u órdenes: OKX solo lleva una posición por contrato
                continue
            out[i] = dict(o)
        return out

    async def sync(self) -> None:
        """Lo que quiere la estrategia frente a lo que hay puesto en OKX: poner, mover o quitar."""
        want = self.desired()
        for inst in set(want) | set(self.live):
            if inst in want:
                await self.spec(inst)
            sp = self.inst.get(inst)
            for side in ("buy", "sell"):
                o = want.get(inst, {}).get(side)
                cur = self.live.get(inst, {}).get(side)
                if cur and cur.get("pending"):
                    continue  # una operación en camino: se espera a su respuesta
                if o is None or sp is None:
                    if cur:
                        self._queue("cancel-order", {"instId": cur["id"], "instIdCode": cur["code"], "clOrdId": cur["clOrdId"]})
                        cur["pending"] = "cancel"
                    continue
                pos = self.s.account.positions.get(inst, 0.0)
                reduce = pos != 0
                px = round_to(o.px, sp["tick"])
                sz = floor_to(o.qty / sp["ct"], sp["lot"])
                cap = self.cap_usd(inst)
                if sz * sp["ct"] * px > cap:
                    sz = floor_to(cap / px / sp["ct"], sp["lot"])
                if sz < sp["min"]:
                    self._count("bajo_minimo")
                    if cur:
                        self._queue("cancel-order", {"instId": cur["id"], "instIdCode": cur["code"], "clOrdId": cur["clOrdId"]})
                        cur["pending"] = "cancel"
                    continue
                if cur is None:
                    why = None if reduce else self.fits(sz * sp["ct"] * px)
                    if why:
                        self._count(why)
                        continue
                    if not await self.ensure_lever_1(inst, sp):
                        continue
                    cl = self._cl()
                    self.live.setdefault(inst, {})[side] = {"clOrdId": cl, "px": px, "sz": sz, "reduce": reduce,
                                                           "code": sp["code"], "id": sp["id"], "pending": "place"}
                    self.by_cl[cl] = (inst, side)
                    self._queue("order", {"instId": sp["id"], "instIdCode": sp["code"], "tdMode": "isolated", "side": side,
                                          "ordType": "post_only", "px": f"{px:.10g}", "sz": f"{sz:.10g}",
                                          "reduceOnly": reduce, "clOrdId": cl, "tag": self.prefix})
                elif abs(cur["px"] - px) > sp["tick"] * 0.5 or abs(cur["sz"] - sz) > sp["lot"] * 0.5:
                    if cur["reduce"] != reduce:  # de entrada a cierre: otra orden
                        self._queue("cancel-order", {"instId": cur["id"], "instIdCode": cur["code"], "clOrdId": cur["clOrdId"]})
                        cur["pending"] = "cancel"
                        continue
                    extra = (px * sz - cur["px"] * cur["sz"]) * sp["ct"]
                    why = None if reduce or extra <= 0 else self.fits(extra)
                    if why:  # una entrada que crece y ya no cabe en el saldo o en el cupo: fuera (se vuelve a pedir si cabe)
                        self._count(why)
                        self._queue("cancel-order", {"instId": cur["id"], "instIdCode": cur["code"], "clOrdId": cur["clOrdId"]})
                        cur["pending"] = "cancel"
                        continue
                    self._queue("amend-order", {"instId": cur["id"], "instIdCode": cur["code"], "clOrdId": cur["clOrdId"],
                                                "newPx": f"{px:.10g}", "newSz": f"{sz + cur.get('filled', 0.0):.10g}",
                                                "cxlOnFail": True})  # OKX: newSz es el tamaño total, con lo ya llenado
                    cur.update(pending="amend", want_px=px, want_sz=sz)
        await self.flush()

    async def flush(self) -> None:
        if not self._outbox or self.ws is None:
            return
        box, self._outbox = self._outbox, []
        for op, args in box:
            self._j("manda", op=op, **{k: v for k, v in args.items() if k not in ("instIdCode", "tag")})
            self._seq += 1
            await self.ws.send(json.dumps({"id": f"{op[:2]}{self._seq}", "op": op, "args": [args]}))
            self._count(op)

    # --- mensajes de OKX ---
    def on_message(self, m: dict) -> None:
        if m.get("op") in ("order", "amend-order", "cancel-order"):
            for row in m.get("data") or []:
                self._j("respuesta", op=m["op"], clOrdId=row.get("clOrdId"), ordId=row.get("ordId"),
                        sCode=row.get("sCode"), sMsg=row.get("sMsg"))
                why = self.mkt_cl.pop(row.get("clOrdId", ""), None)
                if why is not None and row.get("sCode") != "0":  # un cierre a mercado rechazado: que se vea (se reintenta)
                    self._count(f"rechazo_cierre.{row.get('sCode')}")
                    self.last_error = (time.time(), f"cierre a mercado ({why}) rechazado: {row.get('sCode')} {row.get('sMsg', '')}"[:200])
                key = self.by_cl.get(row.get("clOrdId", ""))
                if not key:
                    continue
                cur = self.live.get(key[0], {}).get(key[1])
                if cur is None:
                    continue
                ok = row.get("sCode") == "0"
                if m["op"] == "order":
                    if ok:
                        cur["ordId"], cur["pending"] = row.get("ordId"), None
                    else:  # rechazada (p. ej. post_only que cruzaría): fuera; la estrategia la volverá a pedir
                        code = row.get("sCode")
                        self._count(f"rechazo.{code}")
                        if code in NO_BALANCE_CODES and self.usdc is not None:
                            # 1-1-2027, real: el saldo leído hace hasta 60 s no sabía lo que el otro bot había apartado, y la micro
                            # pidió 937 órdenes en un minuto. Sin saldo hasta volver a leerlo (en NO_BALANCE_RETRY s, no en 60).
                            self.usdc["avail"] = 0.0
                            self.balance_due = min(self.balance_due, time.time() + NO_BALANCE_RETRY)
                        self.rejects[cur["id"]] = f"{code} {row.get('sMsg', '')}"[:120]
                        if code in BLOCK_CODES and cur["id"] not in self.blocked:
                            # 31-12: en la cuenta de prueba la v16 pidió 916 veces en 3 min una orden en un contrato restringido
                            self.blocked[cur["id"]] = f"{code} {row.get('sMsg', '')}"[:120]
                            self.restricted[coin_of(cur["id"])] = self.blocked[cur["id"]]
                            save_restricted(self.data_dir, self.mode)
                            msg = f"{self.LABEL} ({self.mode}): OKX no deja operar {cur['id']} ({self.blocked[cur['id']]}); no se pide más"
                            log.warning(msg)
                            self.s.ledger.event("warning", self.s.name, msg, time.time())
                        self._drop(key)
                elif m["op"] == "amend-order":
                    if ok:
                        cur["px"], cur["sz"], cur["pending"] = cur.pop("want_px", cur["px"]), cur.pop("want_sz", cur["sz"]), None
                    else:  # con cxlOnFail, OKX la quita: el «cancelada» llega por el canal de órdenes
                        self._count(f"rechazo_mover.{row.get('sCode')}")
                        cur["pending"] = "cancel"
                elif not ok:  # ya no existe (llenada o quitada): fuera de la lista
                    self._count(f"rechazo_quitar.{row.get('sCode')}")
                    self._drop(key)
            return
        arg = m.get("arg") or {}
        if arg.get("channel") == "orders":
            for d in m.get("data") or []:
                self.on_order(d)

    def _drop(self, key: tuple[str, str]) -> None:
        cur = self.live.get(key[0], {}).pop(key[1], None)
        if cur:
            self.by_cl.pop(cur["clOrdId"], None)
        if key[0] in self.live and not self.live[key[0]]:
            del self.live[key[0]]

    def on_order(self, d: dict) -> None:
        inst, side = self.back.get(d["instId"], d["instId"]), d["side"]
        fsz = float(d.get("fillSz") or 0)
        algo = d.get("algoClOrdId") or ""
        if algo.startswith(self.prefix + "sl"):
            # la orden a mercado que lanza nuestro stop de respaldo: es nuestra (un cierre a mercado más), con su motivo
            if not (d.get("clOrdId") or "").startswith(self.prefix):
                d = {**d, "clOrdId": self.prefix + "-" + algo}
            if fsz > 0:
                self._backup_fired(inst, d)
        if (d.get("clOrdId") or "").startswith(self.prefix):
            if fsz and d.get("fillPx"):
                self.marks[inst] = float(d["fillPx"])  # hasta el siguiente cuadre, el precio del llenado (para el cupo)
                self._count("llenados")
            self._j("orden", **{k: d.get(k) for k in ("instId", "clOrdId", "ordId", "side", "ordType", "state", "px", "sz", "fillPx",
                                                       "fillSz", "accFillSz", "fillFee", "execType", "fillTime", "uTime", "cTime",
                                                       "cancelSource", "reduceOnly", "fillMarkPx", "fillIdxPx")})
        if not (d.get("clOrdId") or "").startswith(self.prefix):
            # una orden que no es nuestra (un ensayo, una puesta a mano): no se apunta a la estrategia. El 30-12 la de prueba se
            # apuntó los 759 llenados de los ensayos y se paró por no cuadrar con OKX.
            if fsz > 0:
                self._count("llenados_ajenos")
            return
        if fsz > 0:
            sp = self.inst.get(inst) or {"ct": 1.0}
            px = float(d.get("fillPx") or d.get("px") or 0)
            fee = -float(d.get("fillFee") or 0)  # OKX: negativo = pagado
            ts = float(d.get("fillTime") or d.get("uTime") or time.time() * 1000) / 1000
            self.s.real_fill(inst, side, px, fsz * sp["ct"], fee, d.get("execType") == "T", ts)
            self._count("llenados")
        key = self.by_cl.get(d.get("clOrdId", ""))
        if key is None:
            return
        cur = self.live.get(key[0], {}).get(key[1])
        if cur is not None and d.get("state") in ("filled", "canceled", "mmp_canceled"):
            self._drop(key)
        elif cur is not None and fsz > 0:
            cur["sz"] = max(0.0, cur["sz"] - fsz)
            cur["filled"] = cur.get("filled", 0.0) + fsz

    # --- stop de respaldo en OKX ---
    def backup_px(self, inst: str) -> tuple[str, float] | None:
        """Lado y precio de disparo del stop de respaldo de la posición de inst (None si no hay posición o regla de stop)."""
        pos = self.s.account.positions.get(inst, 0.0)
        inv = self.s.inv.get(inst)
        sp = self.inst.get(inst)
        if not pos or not inv or not sp or not inv.get("entry_px"):
            return None
        stop_bp = getattr(self.s._exit_cfg(inst), "stop_bp", None)
        if not stop_bp:
            return None
        f = (stop_bp + BACKUP_EXTRA_BP) / 1e4
        if pos > 0:
            return "sell", floor_to(inv["entry_px"] * (1 - f), sp["tick"])
        return "buy", round_to(math.ceil(inv["entry_px"] * (1 + f) / sp["tick"]) * sp["tick"], sp["tick"])

    async def backup_sync(self) -> None:
        """Pone, mueve o quita el stop de respaldo de cada posición para que siga a la estrategia. Cada 30 s, tras el cuadre."""
        now = time.time()
        for inst in set(self.backup) | {i for i, q in self.s.account.positions.items() if q}:
            want = self.backup_px(inst)
            have = self.backup.get(inst)
            sp = self.inst.get(inst)
            if have and (want is None or want[0] != have["side"]):
                await self._backup_cancel(inst, have, "sin posición" if want is None else "cambió de lado")
                have = None
            if want is None or not sp:
                continue
            side, px = want
            if have:
                if abs(px - have["px"]) > BACKUP_MOVE * have["px"]:
                    try:
                        await self.rest("POST", "trade/amend-algos", body={"instId": sp["id"], "algoId": have["algoId"],
                                                                            "newSlTriggerPx": f"{px:.10g}", "newSlOrdPx": "-1"})
                        self._j("stop_respaldo", que="mover", inst=inst, de=have["px"], a=px)
                        have["px"] = px
                    except Exception as e:  # noqa: BLE001
                        self._count("stop_respaldo.rechazo_mover")
                        self.last_error = (now, f"stop de respaldo de {sp['id']}, mover: {e}"[:200])
                        await self._backup_cancel(inst, have, "no se pudo mover")
                continue
            if now < self.backup_wait.get(inst, 0.0):
                continue
            self._seq += 1
            cl = f"{self.prefix}sl{int(now * 1000) % 10**10}{self._seq % 1000:03d}"
            body = {"instId": sp["id"], "tdMode": "isolated", "side": side, "ordType": "conditional", "closeFraction": "1",
                    "reduceOnly": True, "cxlOnClosePos": True, "slTriggerPx": f"{px:.10g}", "slOrdPx": "-1",
                    "slTriggerPxType": "mark", "algoClOrdId": cl, "tag": self.prefix}
            try:
                r = await self.rest("POST", "trade/order-algo", body=body)
                self.backup[inst] = {"algoId": (r or [{}])[0].get("algoId"), "algoClOrdId": cl, "side": side, "px": px}
                self._count("stop_respaldo.puestos")
                self._j("stop_respaldo", que="poner", inst=inst, lado=side, px=px, algoClOrdId=cl)
            except Exception as e:  # noqa: BLE001
                self._count("stop_respaldo.rechazo")
                self.backup_wait[inst] = now + BACKUP_RETRY
                self.last_error = (now, f"stop de respaldo de {sp['id']}: {e}"[:200])
                self._j("stop_respaldo", que="rechazo", inst=inst, error=str(e)[:200])

    async def _backup_cancel(self, inst: str, have: dict, why: str) -> None:
        sp = self.inst.get(inst)
        self.backup.pop(inst, None)
        if not sp or not have.get("algoId"):
            return
        try:
            await self.rest("POST", "trade/cancel-algos", body=[{"instId": sp["id"], "algoId": have["algoId"]}])
        except Exception as e:  # noqa: BLE001  (con cxlOnClosePos, OKX ya lo quita al cerrarse la posición)
            log.info("quitar stop de respaldo de %s: %s", sp["id"], e)
        self._j("stop_respaldo", que="quitar", inst=inst, motivo=why)

    def _backup_fired(self, inst: str, d: dict) -> None:
        """Ha saltado el stop de respaldo (el bot no cerró a tiempo): el llenado se apunta como un cierre a mercado más."""
        if inst not in self.s.closing:
            self.s.closing[inst] = (time.time(), "stop_respaldo")
        self.backup.pop(inst, None)
        done = list(self.s.ledger.kv_get(f"{self.s.name}.stop_respaldo_hechos", []) or [])
        if d["algoClOrdId"] in done:  # otro trozo del mismo cierre: ya avisado
            return
        self.s.ledger.kv_set(f"{self.s.name}.stop_respaldo_hechos", (done + [d["algoClOrdId"]])[-50:])
        self._count("stop_respaldo.saltados")
        msg = (f"{self.LABEL} ({self.mode}): ha saltado el stop de respaldo de OKX en {d.get('instId')} "
               f"({d.get('fillSz')} a {d.get('fillPx')}): el bot no cerró antes")
        log.warning(msg)
        self.s.ledger.event("warning", self.s.name, msg, time.time())
        self.notify(msg)
        self._j("stop_respaldo", que="saltado", inst=inst, px=d.get("fillPx"), sz=d.get("fillSz"))

    async def backup_recover(self) -> None:
        """Al arrancar: (1) recoge los stops de respaldo que ya hay en OKX (no se duplican); (2) si alguno saltó con el bot apagado,
        apunta sus llenados a la estrategia antes del cuadre (si no, el cuadre pararía el bot por no cuadrar)."""
        for a in await self.rest("GET", "trade/orders-algo-pending", {"ordType": "conditional", "instType": "FUTURES"}):
            if not (a.get("algoClOrdId") or "").startswith(self.prefix + "sl"):
                continue
            inst = self.back.get(a["instId"], a["instId"])
            self.backup[inst] = {"algoId": a.get("algoId"), "algoClOrdId": a["algoClOrdId"], "side": a.get("side"),
                                 "px": float(a.get("slTriggerPx") or 0)}
        done = set(self.s.ledger.kv_get(f"{self.s.name}.stop_respaldo_hechos", []) or [])
        hist = await self.rest("GET", "trade/orders-algo-history", {"ordType": "conditional", "state": "effective",
                                                                    "instType": "FUTURES"})
        for a in sorted(hist, key=lambda x: float(x.get("uTime") or 0)):
            t = float(a.get("triggerTime") or a.get("uTime") or 0) / 1000
            cl = a.get("algoClOrdId") or ""
            if not cl.startswith(self.prefix + "sl") or cl in done:
                continue
            inst = self.back.get(a["instId"], a["instId"])
            inv = self.s.inv.get(inst) or {}
            if not self.s.account.positions.get(inst) or t < float(inv.get("entry_ts") or 0):
                continue  # de una posición anterior, ya cerrada
            for oid in a.get("ordIdList") or ([a["ordId"]] if a.get("ordId") else []):
                for f in await self.rest("GET", "trade/fills", {"instType": "FUTURES", "ordId": oid}):
                    self.on_order({"instId": f["instId"], "side": f["side"], "fillSz": f.get("fillSz"), "fillPx": f.get("fillPx"),
                                   "fillFee": f.get("fee"), "execType": f.get("execType") or "T",
                                   "fillTime": f.get("ts"), "algoClOrdId": cl, "state": "filled"})

    # --- bucle ---
    async def run(self) -> None:
        import websockets

        if self.http is None:
            self.http = httpx.AsyncClient(transport=httpx.AsyncHTTPTransport(local_address="0.0.0.0"))
        try:
            await self.start_checks()
        except Exception as e:  # noqa: BLE001
            self._stop(f"no se pudo arrancar: {e}")
        back = 1.0
        while True:
            try:
                async with websockets.connect(WS[self.mode], ping_interval=20, open_timeout=20,
                                              family=socket.AF_INET) as ws:
                    ts = str(int(time.time()))
                    await ws.send(json.dumps({"op": "login", "args": [{"apiKey": self.key, "passphrase": self.passphrase,
                                                                       "timestamp": ts, "sign": ws_sign(self.secret, ts)}]}))
                    r = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
                    if r.get("event") != "login" or r.get("code") != "0":
                        raise RuntimeError(f"login del WebSocket privado: {r.get('msg')}")
                    await ws.send(json.dumps({"op": "subscribe", "args": [{"channel": "orders", "instType": "FUTURES"}]}))
                    self.ws, self.ready, back = ws, True, 1.0
                    self.connected_ts = time.time()
                    await self._loop(ws)
            except Exception as e:  # noqa: BLE001
                log.warning("microtransacciones de verdad: WebSocket privado: %s", e)
                self.last_error = (time.time(), f"WebSocket privado: {e}"[:200])
                self._count("reconexiones")
            self.ws, self.ready = None, False
            self.live.clear()  # lo puesto lo quita OKX (cancel-all-after) o se quita al volver
            self.by_cl.clear()
            await asyncio.sleep(back)
            back = min(back * 2, 60.0)
            try:
                for o in await self.rest("GET", "trade/orders-pending", {"instType": "FUTURES"}):
                    if not (o.get("clOrdId") or "").startswith(self.prefix):
                        continue
                    await self.rest("POST", "trade/cancel-order", body={"instId": o["instId"], "ordId": o["ordId"]})
            except Exception as e:  # noqa: BLE001
                log.warning("cancelar al reconectar: %s", e)

    async def _loop(self, ws) -> None:
        last_hb = last_rec = last_bal = last_mnt = 0.0
        while True:
            now = time.time()
            if now - last_mnt >= MAINT_EVERY:
                try:
                    await self.maintenance(now)
                except Exception as e:  # noqa: BLE001
                    log.warning("avisos de mantenimiento: %s", e)
                last_mnt = now
            if now - last_bal >= BALANCE_EVERY or now >= self.balance_due:
                self.balance_due = float("inf")
                try:
                    await self.balance()
                except Exception as e:  # noqa: BLE001
                    log.warning("saldo en USDC: %s", e)
                    self.last_error = (time.time(), f"saldo en USDC: {e}"[:200])
                last_bal = now
            if now - last_hb >= CAA_EVERY:
                try:
                    await self.heartbeat()
                except Exception as e:  # noqa: BLE001
                    log.warning("cancel-all-after: %s", e)
                    self.last_error = (time.time(), f"cancel-all-after: {e}"[:200])
                last_hb = now
            if now - last_rec >= RECONCILE_EVERY:
                try:
                    await self.reconcile()
                except Exception as e:  # noqa: BLE001
                    log.warning("cuadre con OKX: %s", e)
                    self.last_error = (time.time(), f"cuadre con OKX: {e}"[:200])
                if self.backup_on and self.stopped is None:
                    try:
                        await self.backup_sync()
                    except Exception as e:  # noqa: BLE001
                        log.warning("stop de respaldo: %s", e)
                        self.last_error = (time.time(), f"stop de respaldo: {e}"[:200])
                last_rec = now
            await self.sync()
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=SYNC_EVERY)
            except asyncio.TimeoutError:
                continue
            if raw == "pong":
                continue
            self.on_message(json.loads(raw))
            while True:  # todo lo que haya llegado, antes de volver a comparar
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=0.001)
                except asyncio.TimeoutError:
                    break
                if raw != "pong":
                    self.on_message(json.loads(raw))

    def summary(self) -> dict:
        return {"modo": self.mode, "conectado": self.ready, "conectado_desde": self.connected_ts, "parado": self.stopped,
                "puestas": sum(len(v) for v in self.live.values()), "ultimo_error": self.last_error,
                "usdc": self.usdc, "mantenimiento": self.maint, "contadores": dict(self.counts),
                "bloqueadas": dict(self.blocked), "monedas_restringidas": sorted(self.restricted), "rechazos": dict(self.rejects),
                "cupo": self.share, "usado_usd": round(self.used_usd(), 2), "tope_perdida_usd": self.max_loss_usd,
                "perdida_usd": round(self.loss_usd(), 2), "cerrando": self.winding, "mando": self.manual,
                "stops_respaldo": {i: {"lado": v["side"], "px": v["px"]} for i, v in self.backup.items()}}


def rearmar(name: str) -> str:
    """El usuario vuelve a dejar abrir a un bot que llegó a su tope de pérdida:
    .venv/bin/python -m edge_lab.mm_real rearmar <estrategia>  (y reiniciar el bot)."""
    from .config import Settings
    from .ledger import Ledger
    ledger = Ledger(Settings.from_env().data_dir / "ledger.sqlite")
    old = ledger.kv_get(f"{name}.tope")
    with ledger.conn:
        ledger.conn.execute("DELETE FROM kv WHERE key=?", (f"{name}.tope",))
    ledger.event("warning", name, f"tope de pérdida rearmado a mano por el usuario (era: {old})", time.time())
    return f"{name}: {'rearmado (era ' + str(old.get('motivo')) + ')' if old else 'no tenía el tope activado'}. Reinicia el bot para que vuelva a abrir."


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == "rearmar":
        print(rearmar(sys.argv[2]))
    else:
        print("uso: python -m edge_lab.mm_real rearmar <estrategia>")
