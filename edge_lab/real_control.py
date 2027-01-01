"""El mando del dinero real (petición del usuario, 1-1-2027): encender, pausar, parar, aportar… los bots que operan en OKX.

Una sola lógica con tres puertas, y las mismas reglas en las tres:
- el comando en el VPS: `python -m edge_lab.real <orden> …` (deja la orden en data/mando/entrada y espera la respuesta del bot);
- el panel de la web (pestaña Dinero real): POST /api/mando con la clave del mando (EDGE_MANDO_CLAVE), por un servidor local
  del bot al que Caddy pasa /api/ (deploy/setup_mando.sh);
- Telegram: /estado_real, /pausar_real, /parar_real, /reanudar_real (las que solo bajan el riesgo).

El permiso de dinero real NO lo da el mando: sigue en el .env (EDGE_*_REAL_MODE y EDGE_REAL_PRUEBA), protegido por el freno
.claude/hooks/sin_dinero_real.py. El mando decide todo lo demás y su estado se guarda (kv «mando.<bot>»), así que sigue igual tras
un reinicio o un despliegue. En real, un bot empieza APAGADO: no opera hasta «encender». Cada orden queda en el diario del bot,
en el registro y en Telegram. El espejo en papel de cada bot sigue al real: opera solo cuando el real opera, empieza con el mismo
capital al encender y recibe lo mismo al aportar o retirar; así papel y real se comparan sobre lo mismo.
"""
from __future__ import annotations

import json
import logging
import copy
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

log = logging.getLogger(__name__)

BOTS = {"mechas": ("cazar_mechas_xp_real", "cazar_mechas_xp_espejo", "Cazar mechas"),
        "micro": ("market_maker_v16_xp_real", "market_maker_v16_xp_espejo", "Microtransacciones v16")}
ESTADOS = ("apagado", "operando", "pausado", "parado")
HISTORY = 60
# órdenes que solo bajan el riesgo (las únicas por Telegram)
SAFE = {"estado", "pausar", "parar", "diario"}

AYUDA = """Órdenes del mando (bot: mechas, micro o todo):
  estado                                    cómo está cada bot
  encender <bot> --capital 50 --cupo 50 --tope 12.5
                                            empieza a operar (la primera vez), con su capital ($), su parte de la cuenta (%)
                                            y su tope de pérdida ($)
  pausar <bot|todo>                         no abre nada nuevo; sigue vigilando y cerrando lo abierto
  parar <bot|todo> [--cerrar --si]          quita sus órdenes y no hace nada más; con --cerrar, vende todo a mercado
  reanudar <bot|todo>                       vuelve a operar tras una pausa o una parada
  aportar <bot> <$>  /  retirar <bot> <$>   le suma o le quita capital (no mueve dinero de OKX)
  tope <bot> <$>  /  cupo <bot> <%>         cambia una regla (queda apuntado cuándo y a cuánto)
  rearmar <bot>                             deja volver a abrir a un bot que tocó su tope
  igualar micro                             pone el papel igual que el real ahora (lo que hizo el papel desde que se
                                            encendió queda aparte, no se borra) para compararlos desde aquí
  diario <bot> [n]                          lo último que ha pasado"""


@dataclass
class Bot:
    key: str
    real: object            # la estrategia que opera (WickHunterXPerpReal / MarketMakerV16XPerpReal)
    bridge: object           # su puente con OKX (OkxWickBridge / OkxMMBridge)
    mirror: object | None    # su espejo en papel
    label: str
    market: object | None = None  # precios para cerrar el espejo de la micro a mercado


@dataclass
class Result:
    ok: bool
    msg: str
    data: dict = field(default_factory=dict)


def _num(x, name: str) -> float:
    try:
        v = float(str(x).replace(",", ".").rstrip("%$ "))
    except (TypeError, ValueError):
        raise ValueError(f"{name}: «{x}» no es un número") from None
    if v != v or v in (float("inf"), float("-inf")):
        raise ValueError(f"{name}: «{x}» no es un número")
    return v


def name_of(s) -> str:
    return getattr(s, "name", None) or s.NAME


def equity_of(s) -> float | None:
    """Lo que vale la cuenta de una estrategia ahora (cazar mechas: equity(); micro: con sus precios)."""
    try:
        if hasattr(s, "st") and callable(getattr(s, "equity", None)):
            return float(s.equity())
        prices = s.prices()
        if all(i in prices for i, q in s.account.positions.items() if q):
            return float(s.account.equity(prices))
    except Exception:  # noqa: BLE001
        return None
    return None


def saved_capital(ledger, key: str, mode: str) -> float | None:
    """El capital que el mando dio a un bot (para crear la estrategia con él al arrancar, antes que el del .env)."""
    st = ledger.kv_get(f"mando.{key}") or {}
    return st.get("capital") if st.get("modo") == mode else None


def set_capital(ledger, acc, cash: float, start: float) -> None:
    acc.cash, acc.start_capital = float(cash), float(start)
    with ledger.conn:
        ledger.conn.execute("UPDATE accounts SET cash=?, start_capital=? WHERE strategy=?", (acc.cash, acc.start_capital, acc.strategy))


class Mando:
    def __init__(self, ledger, bots: dict[str, Bot], notify: Callable[[str], None] | None = None, data_dir: Path | None = None):
        self.ledger = ledger
        self.bots = bots
        self.notify = notify or (lambda m: None)
        self.data_dir = Path(data_dir) if data_dir else None
        for b in bots.values():
            self.apply(b)

    # --- estado guardado ---
    def state(self, b: Bot) -> dict:
        st = self.ledger.kv_get(f"mando.{b.key}") or {}
        if st.get("modo") != b.bridge.mode:  # otro modo (prueba → real): empieza de cero; en real, apagado
            st = {"modo": b.bridge.mode, "estado": "apagado" if b.bridge.mode == "real" else "operando", "historial": []}
        return st

    def save(self, b: Bot, st: dict) -> None:
        st["historial"] = (st.get("historial") or [])[-HISTORY:]
        self.ledger.kv_set(f"mando.{b.key}", st)

    def apply(self, b: Bot) -> None:
        """Lleva el estado guardado a la estrategia, al puente y al espejo."""
        st = self.state(b)
        estado = st["estado"]
        b.real.hold = estado != "operando"
        b.bridge.manual = None if estado in ("operando", "pausado") else f"{estado} por el mando"
        if st.get("cupo") is not None:
            b.bridge.share = st["cupo"] / 100
        if st.get("tope") is not None:
            b.bridge.max_loss_usd = st["tope"]
        if b.mirror is not None:
            b.mirror.hold = estado != "operando"

    def follow(self) -> None:
        """Cada segundo: el espejo no opera cuando el real no puede (tope tocado, parado por no cuadrar, parada general,
        mantenimiento de OKX o no arrancó), para que sigan comparándose sobre lo mismo."""
        for b in self.bots.values():
            if b.mirror is None:
                continue
            blocked = bool(getattr(b.bridge, "winding", None)) or bool(b.bridge.halted) or bool(getattr(b.bridge, "maint", False))
            b.mirror.hold = self.state(b)["estado"] != "operando" or blocked

    # --- lo que se enseña ---
    def wins(self, name: str | None, since) -> list[int] | None:
        """[cerradas, ganadas] de una estrategia desde `since` (el encendido): el % de operaciones ganadas (petición del usuario, 1-1-2027)."""
        if not name or not since:
            return None
        row = self.ledger.conn.execute("SELECT COUNT(*), COALESCE(SUM(net_ret > 0), 0) FROM round_trips WHERE strategy=? AND status='closed' "
                                       "AND exit_ts>=?", (name, float(since))).fetchone()
        return [int(row[0]), int(row[1])]

    def status(self) -> dict:
        out = {}
        for k, b in self.bots.items():
            st = self.state(b)
            acc = b.real.account
            out[k] = {"nombre": b.label, "real": name_of(b.real), "espejo": name_of(b.mirror) if b.mirror is not None else None,
                      "modo": b.bridge.mode, "usdc": b.bridge.usdc,
                      "estado": st["estado"], "capital": acc.start_capital, "cupo": round(b.bridge.share * 100, 2),
                      "tope": b.bridge.max_loss_usd, "cerrando": b.bridge.winding, "parado_por": b.bridge.stopped,
                      "parada_general": (Path(b.bridge.data_dir) / "PARAR").exists(),
                      "desde": st.get("desde"), "base_espejo": st.get("base_espejo"), "historial": (st.get("historial") or [])[-12:][::-1],
                      "ganadas": {"real": self.wins(name_of(b.real), st.get("desde")),
                                  "papel": self.wins(name_of(b.mirror) if b.mirror is not None else None, st.get("desde"))}}
        return out

    def line(self, k: str) -> str:
        b, s = self.bots[k], self.status()[k]
        acc, o = b.real.account, b.bridge.summary()
        eq = equity_of(b.real)
        extra = f" · vale {eq:.2f} $" if eq is not None else ""
        why = f" ({s['cerrando'] or s['parado_por']})" if (s["cerrando"] or s["parado_por"]) else ""
        if s["parada_general"]:
            why += " · PARADA GENERAL activa: no pone órdenes hasta /reanudar en Telegram"
        return (f"{s['nombre']} [{s['modo']}]: {s['estado'].upper()}{why} · capital {acc.start_capital:g} ${extra} · cupo {s['cupo']:g} % · "
                f"tope {s['tope'] if s['tope'] is not None else '—'} $ · usa {o.get('usado_usd', 0):.2f} $ · pérdida {o.get('perdida_usd', 0):.2f} $")

    # --- las órdenes ---
    def run(self, cmd: dict, origen: str) -> Result:
        """cmd = {"orden": "...", "bot": "mechas|micro|todo", "capital", "cupo", "tope", "cantidad", "cerrar", "si", "n"}."""
        orden = str(cmd.get("orden") or "").strip().lower()
        try:
            if orden in ("", "ayuda", "help"):
                return Result(True, AYUDA)
            if orden == "estado":
                keys = self._keys(cmd.get("bot") or "todo")
                return Result(True, "\n".join(self.line(k) for k in keys), {"bots": self.status()})
            if origen == "telegram" and orden not in SAFE | {"reanudar"}:
                return Result(False, f"«{orden}» no se puede por Telegram: usa la web o el comando del VPS")
            fn = getattr(self, f"_o_{orden}", None)
            if fn is None:
                return Result(False, f"no conozco la orden «{orden}». Escribe «ayuda».")
            keys = self._keys(cmd.get("bot"), allow_all=orden in ("pausar", "parar", "reanudar"))
            msgs, ok = [], True
            for k in keys:
                r = fn(self.bots[k], cmd)
                ok &= r.ok
                msgs.append(f"{self.bots[k].label}: {r.msg}")
                self._note(self.bots[k], orden, cmd, origen, r)
            return Result(ok, "\n".join(msgs))
        except ValueError as e:
            return Result(False, str(e))

    def _keys(self, bot, allow_all: bool = True) -> list[str]:
        bot = str(bot or "").strip().lower()
        if bot in ("todo", "todos", "all"):
            if not allow_all:
                raise ValueError("esta orden es para un bot (mechas o micro), no para todos")
            return list(self.bots)
        if bot not in self.bots:
            raise ValueError(f"bot «{bot}»: tiene que ser {' o '.join(self.bots)}" + (" (o todo)" if allow_all else ""))
        return [bot]

    def _note(self, b: Bot, orden: str, cmd: dict, origen: str, r: Result) -> None:
        now = time.time()
        args = {k: v for k, v in cmd.items() if k not in ("orden", "bot", "clave") and v not in (None, False, "")}
        st = self.state(b)
        st.setdefault("historial", []).append({"ts": round(now, 1), "orden": orden, "args": args, "origen": origen, "ok": r.ok, "msg": r.msg})
        self.save(b, st)
        b.bridge._j("mando", orden=orden, origen=origen, ok=r.ok, msg=r.msg, **args)
        if r.ok:
            self.ledger.event("warning", b.real.name, f"mando ({origen}): {orden} · {r.msg}", now)
            self.notify(f"🎛️ Mando ({origen}) · {b.label}: {r.msg}")

    def _set(self, b: Bot, estado: str, **extra) -> dict:
        st = self.state(b)
        st["estado"] = estado
        st.update(extra)
        self.save(b, st)
        self.apply(b)
        return st

    def _flat(self, s) -> bool:
        return not any(abs(q) > 1e-12 for q in s.account.positions.values())

    def _o_encender(self, b: Bot, cmd: dict) -> Result:
        st = self.state(b)
        if cmd.get("capital") in (None, "") or cmd.get("cupo") in (None, "") or cmd.get("tope") in (None, ""):
            return Result(False, "para encender hacen falta las tres cosas: capital ($), cupo (% de la cuenta) y tope de pérdida ($)")
        cap = _num(cmd.get("capital"), "capital")
        cupo = _num(cmd.get("cupo"), "cupo")
        tope = _num(cmd.get("tope"), "tope")
        if st["estado"] != "apagado":
            return Result(False, f"ya está encendido ({st['estado']}): usa reanudar, aportar o retirar")
        if not 0 < cap <= 100_000:
            return Result(False, "el capital tiene que ser mayor que 0")
        if not 0 < cupo <= 100:
            return Result(False, "el cupo es un % de la cuenta, entre 0 y 100")
        if tope is None or not 0 < tope < cap:
            return Result(False, "hace falta un tope de pérdida en $, mayor que 0 y menor que el capital")
        u = b.bridge.usdc
        if b.bridge.mode == "real" and u is None:
            return Result(False, "todavía no sé el saldo de la cuenta de OKX (espera un minuto a que conecte)")
        if u is not None and cap > u["eq"] * cupo / 100 + 1e-9:
            return Result(False, f"{cap:g} $ no caben en su parte de la cuenta ({cupo:g} % de {u['eq']:.2f} $ = {u['eq'] * cupo / 100:.2f} $)")
        s = b.real
        if not self._flat(s) or self.ledger.round_trips(s.name):
            return Result(False, "ya tiene operaciones en este modo: usa aportar o retirar para cambiar su capital")
        set_capital(self.ledger, s.account, cap, cap)
        base = None
        if b.mirror is not None:
            self._close_mirror(b, "encender")
            m = b.mirror
            set_capital(self.ledger, m.account, cap, cap)
            base = {"ts": time.time(), "comisiones": self._fees(m), "compras": self._count(m)}
        b.bridge.winding = None
        with self.ledger.conn:
            self.ledger.conn.execute("DELETE FROM kv WHERE key=?", (f"{s.name}.tope",))
        self._set(b, "operando", capital=cap, cupo=cupo, tope=tope, desde=time.time(), base_espejo=base)
        return Result(True, f"encendido con {cap:g} $, cupo {cupo:g} % de la cuenta y tope de pérdida {tope:g} $")

    def _o_pausar(self, b: Bot, cmd: dict) -> Result:
        st = self.state(b)
        if st["estado"] in ("apagado", "parado"):
            return Result(False, f"está {st['estado']}: no hay nada que pausar")
        self._set(b, "pausado")
        return Result(True, "en pausa: no abre nada nuevo y sigue cerrando lo que tiene")

    def _o_parar(self, b: Bot, cmd: dict) -> Result:
        st = self.state(b)
        cerrar = bool(cmd.get("cerrar"))
        if cerrar and not cmd.get("si"):
            return Result(False, "para vender todo a mercado hace falta confirmarlo (--si en el comando)")
        if st["estado"] == "apagado":
            return Result(False, "está apagado: no opera")
        self._set(b, "parado")
        if not cerrar:
            return Result(True, "parado: quita sus órdenes y no hace nada más (las posiciones siguen abiertas)")
        n = self._close_real(b)
        self._close_mirror(b, "parar y cerrar")
        return Result(True, f"parado y vendiendo a mercado {n} posición(es)" if n else "parado; no tenía posiciones")

    def _o_reanudar(self, b: Bot, cmd: dict) -> Result:
        st = self.state(b)
        if st["estado"] == "apagado":
            return Result(False, "está apagado: primero «encender» con su capital, cupo y tope")
        if b.bridge.winding:
            return Result(False, f"tocó su tope ({b.bridge.winding}): primero «rearmar» si quieres que siga")
        was = b.bridge.stopped
        if was and was.startswith("no se pudo arrancar"):
            return Result(False, f"{was}. Sin sus comprobaciones de arranque no se reanuda: arregla la causa (p. ej. la clave) y reinicia "
                                 "el bot (sudo -u deploy pm2 restart edge-lab)")
        b.bridge.stopped = None
        b.bridge.mismatch.clear()
        self._set(b, "operando")
        general = " Ojo: hay una PARADA GENERAL activa (/parar o el vigilante): no pondrá órdenes hasta /reanudar en Telegram." \
            if (Path(b.bridge.data_dir) / "PARAR").exists() else ""
        return Result(True, "operando otra vez" + (f" (estaba parado por: {was}; si sigue sin cuadrar con OKX, se vuelve a parar)" if was else "") + general)

    def _o_aportar(self, b: Bot, cmd: dict, sign: int = 1) -> Result:
        x = _num(cmd.get("cantidad"), "cantidad")
        if x <= 0:
            return Result(False, "la cantidad tiene que ser mayor que 0")
        s = b.real
        if sign > 0:
            u = b.bridge.usdc
            if u is not None and x > u["avail"]:
                return Result(False, f"en la cuenta solo hay {u['avail']:.2f} $ libres")
        else:
            if x > s.account.cash + 1e-9:
                return Result(False, f"solo tiene {s.account.cash:.2f} $ sin usar (lo demás está en posiciones)")
            if s.account.start_capital - x <= 0:
                return Result(False, "no puede quedarse sin capital: para apagarlo, «parar»")
        for t in (s, b.mirror):
            if t is not None:
                set_capital(self.ledger, t.account, t.account.cash + sign * x, t.account.start_capital + sign * x)
        st = self.state(b)
        st["capital"] = s.account.start_capital
        self.save(b, st)
        return Result(True, f"{'aporta' if sign > 0 else 'retira'} {x:g} $: capital ahora {s.account.start_capital:g} $ "
                            "(el tope se cuenta desde aquí)")

    def _o_retirar(self, b: Bot, cmd: dict) -> Result:
        return self._o_aportar(b, cmd, sign=-1)

    def _o_igualar(self, b: Bot, cmd: dict) -> Result:
        """Usuario, 1-1-2027: entre las 12:30 y las 12:48 la micro real no tenía saldo (cazar mechas lo apartaba) y su papel sí operó.
        El papel se pone igual que el real (saldo, posiciones e inventario) y lo que hizo desde que se encendió se aparta con otro
        nombre (no se borra), como si hubiera hecho lo mismo que el real; la comparación sigue contando desde que se encendió."""
        st = self.state(b)
        m, s = b.mirror, b.real
        if st["estado"] == "apagado":
            return Result(False, "está apagado: no hay nada que igualar")
        if m is None or not hasattr(m, "inv") or not hasattr(s, "inv"):
            return Result(False, "solo se puede con la micro")
        now, desde = time.time(), float(st.get("desde") or time.time())
        mn, sn = name_of(m), name_of(s)
        tag = f"{mn}__apartado_{time.strftime('%Y%m%d_%H%M', time.gmtime(now))}"
        c = self.ledger.conn
        with c:
            n = c.execute("UPDATE fills SET strategy=? WHERE strategy=? AND ts>=?", (tag, mn, desde)).rowcount
            c.execute("UPDATE round_trips SET strategy=? WHERE strategy=? AND exit_ts>=?", (tag, mn, desde))
            c.execute("UPDATE equity SET strategy=? WHERE strategy=? AND ts>=?", (tag, mn, desde))
            c.execute("INSERT INTO equity (ts, strategy, equity, cash, exposure) SELECT ts, ?, equity, cash, exposure FROM equity "
                      "WHERE strategy=? AND ts>=?", (mn, sn, desde))  # la curva del papel, la del real hasta ahora
            # y sus llenados y operaciones: el papel «hizo» lo mismo que el real (la web saca de ahí el precio de entrada de lo abierto)
            c.execute("INSERT INTO fills (ts, strategy, inst, side, qty, px, notional, fee, liquidity, note) SELECT ts, ?, inst, side, "
                      "qty, px, notional, fee, liquidity, 'igualado al real' FROM fills WHERE strategy=? AND ts>=?", (mn, sn, desde))
            c.execute("INSERT INTO round_trips (strategy, inst, day, status, entry_ts, exit_ts, entry_px, exit_px, qty, gross_ret, "
                      "net_ret, fees, ideal_ret, note) SELECT ?, inst, day, status, entry_ts, exit_ts, entry_px, exit_px, qty, gross_ret, "
                      "net_ret, fees, ideal_ret, 'igualado al real' FROM round_trips WHERE strategy=? AND exit_ts>=?", (mn, sn, desde))
        set_capital(self.ledger, m.account, s.account.cash, s.account.start_capital)
        m.account.positions = {i: q for i, q in s.account.positions.items() if abs(q) > 1e-12}
        self.ledger.save_account(m.account)
        m.inv = copy.deepcopy(s.inv)
        m.orders = {}
        self.ledger.kv_set(f"{mn}.inv", m.inv)
        st["base_espejo"] = {"ts": desde, "comisiones": self._fees(m) - self._fees(s), "compras": self._count(m) - self._count(s),
                             "igualado": now}
        self.save(b, st)
        pos = ", ".join(f"{i.split('-')[0]} {q:g}" for i, q in m.account.positions.items()) or "sin posiciones"
        return Result(True, f"papel igualado al real ({s.account.cash:.2f} $ en caja, {pos}); {n} llenados del papel apartados como {tag}")

    def _o_tope(self, b: Bot, cmd: dict) -> Result:
        t = _num(cmd.get("cantidad", cmd.get("tope")), "tope")
        if not 0 < t < b.real.account.start_capital:
            return Result(False, "el tope es la pérdida en $: mayor que 0 y menor que el capital")
        old = b.bridge.max_loss_usd
        st = self.state(b)
        st["tope"] = t
        self.save(b, st)
        self.apply(b)
        return Result(True, f"tope de pérdida de {old if old is not None else '—'} $ a {t:g} $")

    def _o_cupo(self, b: Bot, cmd: dict) -> Result:
        c = _num(cmd.get("cantidad", cmd.get("cupo")), "cupo")
        if not 0 < c <= 100:
            return Result(False, "el cupo es un % de la cuenta, entre 0 y 100")
        old = b.bridge.share * 100
        st = self.state(b)
        st["cupo"] = c
        self.save(b, st)
        self.apply(b)
        return Result(True, f"cupo de {old:g} % a {c:g} % de la cuenta")

    def _o_rearmar(self, b: Bot, cmd: dict) -> Result:
        name = b.real.name
        had = self.ledger.kv_get(f"{name}.tope")
        with self.ledger.conn:
            self.ledger.conn.execute("DELETE FROM kv WHERE key=?", (f"{name}.tope",))
        was = b.bridge.winding
        b.bridge.winding = None
        if b.bridge.stopped and "tope" in b.bridge.stopped:
            b.bridge.stopped = None
        if not (had or was):
            return Result(False, "no había tocado su tope")
        return Result(True, "rearmado: puede volver a abrir (si estaba parado, «reanudar»)")

    def _o_diario(self, b: Bot, cmd: dict) -> Result:
        n = int(_num(cmd.get("n", 20), "n"))
        d = b.bridge.journal_dir
        files = sorted(d.glob("*.jsonl")) if d.exists() else []
        lines: list[str] = []
        for f in reversed(files):
            lines = f.read_text().splitlines()[-n:] + lines
            if len(lines) >= n:
                break
        out = []
        for ln in lines[-n:]:
            try:
                j = json.loads(ln)
            except ValueError:
                continue
            t = time.strftime("%d-%m %H:%M:%S", time.gmtime(j.pop("ts", 0)))
            j.pop("modo", None)
            out.append(f"{t} {j.pop('k', '')} " + " ".join(f"{k}={v}" for k, v in j.items() if v not in (None, "")))
        return Result(True, "\n".join(out) or "el diario está vacío todavía")

    # --- cerrar a mercado ---
    def _close_real(self, b: Bot) -> int:
        s, now, n = b.real, time.time(), 0
        for inst, q in list(s.account.positions.items()):
            if abs(q) < 1e-12:
                continue
            n += 1
            if hasattr(s, "_sell"):
                s._sell(inst.split(":", 1)[1], now, "mando")
            else:
                s._taker_close(inst, None, now, "mando")
        return n

    def _close_mirror(self, b: Bot, why: str) -> None:
        m = b.mirror
        if m is None:
            return
        now = time.time()
        if hasattr(m, "close_all"):
            m.close_all(now, why)
            return
        for inst, q in list(m.account.positions.items()):
            quote = b.market.quote(inst) if b.market is not None else None
            if abs(q) > 1e-12 and quote is not None:
                m._taker_close(inst, quote, now, "mando")

    @staticmethod
    def _fees(s) -> float:
        row = s.ledger.conn.execute("SELECT COALESCE(SUM(fee), 0) FROM fills WHERE strategy=?", (name_of(s),)).fetchone()
        return float(row[0] or 0)

    @staticmethod
    def _count(s) -> int:
        if hasattr(s, "st") and "fills" in getattr(s, "st", {}):
            return int(s.st["fills"])
        return len(s.ledger.round_trips(name_of(s)))

    # --- la puerta del comando del VPS: una cola de archivos ---
    def inbox(self) -> Path:
        return self.data_dir / "mando" / "entrada"

    def poll_files(self) -> int:
        if self.data_dir is None:
            return 0
        box, out = self.inbox(), self.data_dir / "mando" / "salida"
        if not box.exists():
            return 0
        n = 0
        for f in sorted(box.glob("*.json")):
            try:
                cmd = json.loads(f.read_text())
            except (OSError, ValueError):
                cmd = {}
            f.unlink(missing_ok=True)
            r = self.run(cmd, "vps")
            out.mkdir(parents=True, exist_ok=True)
            (out / f.name).write_text(json.dumps({"ok": r.ok, "msg": r.msg}, ensure_ascii=False))
            n += 1
        return n

    # --- Telegram ---
    def telegram(self, text: str) -> str | None:
        """«/pausar_real mechas» → la respuesta; None si no es una orden del mando."""
        parts = text.strip().split()
        if not parts or not parts[0].endswith("_real"):
            return None
        orden = parts[0].lstrip("/").removesuffix("_real")
        r = self.run({"orden": orden, "bot": parts[1] if len(parts) > 1 else "todo"}, "telegram")
        return ("✅ " if r.ok else "⚠️ ") + r.msg


def send(data_dir: Path, cmd: dict, wait: float = 20.0) -> dict:
    """Lo usa el comando del VPS: deja la orden al bot y espera su respuesta."""
    box = Path(data_dir) / "mando" / "entrada"
    box.mkdir(parents=True, exist_ok=True)
    name = f"{time.time():.3f}-{uuid.uuid4().hex[:8]}.json"
    tmp = box / (name + ".tmp")
    tmp.write_text(json.dumps(cmd, ensure_ascii=False))
    tmp.rename(box / name)
    res = Path(data_dir) / "mando" / "salida" / name
    end = time.time() + wait
    while time.time() < end:
        if res.exists():
            try:
                out = json.loads(res.read_text())
            except ValueError:
                time.sleep(0.2)
                continue
            res.unlink(missing_ok=True)
            return out
        time.sleep(0.3)
    (box / name).unlink(missing_ok=True)
    return {"ok": False, "msg": "el bot no ha contestado en 20 s: ¿está en marcha? (pm2 status)"}
