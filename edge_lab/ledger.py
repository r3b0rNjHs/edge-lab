"""Contabilidad en papel: cuentas, ejecuciones, operaciones cerradas, equity y eventos (SQLite)."""

from __future__ import annotations

import bisect
import json
import sqlite3
import time
from array import array
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS accounts (strategy TEXT PRIMARY KEY, cash REAL, positions TEXT, start_capital REAL,
                                     created_ts REAL);
CREATE TABLE IF NOT EXISTS fills (id INTEGER PRIMARY KEY, ts REAL, strategy TEXT, inst TEXT, side TEXT, qty REAL,
                                  px REAL, notional REAL, fee REAL, liquidity TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS round_trips (id INTEGER PRIMARY KEY, strategy TEXT, inst TEXT, day TEXT, status TEXT,
                                        entry_ts REAL, exit_ts REAL, entry_px REAL, exit_px REAL, qty REAL,
                                        gross_ret REAL, net_ret REAL, fees REAL, ideal_ret REAL, note TEXT);
CREATE TABLE IF NOT EXISTS equity (ts REAL, strategy TEXT, equity REAL, cash REAL, exposure REAL);
CREATE TABLE IF NOT EXISTS events (ts REAL, level TEXT, strategy TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX IF NOT EXISTS equity_idx ON equity (strategy, ts);
CREATE INDEX IF NOT EXISTS fills_idx ON fills (strategy, inst, id);
CREATE INDEX IF NOT EXISTS trips_idx ON round_trips (strategy, id);
CREATE INDEX IF NOT EXISTS trips_inst_idx ON round_trips (strategy, inst, exit_ts);
"""


@dataclass
class PaperAccount:
    strategy: str
    cash: float
    start_capital: float
    positions: dict[str, float] = field(default_factory=dict)
    allow_short: bool = False  # True en perpetuos (market making): la posición puede ser negativa

    def apply_fill(self, side: str, inst: str, qty: float, px: float, fee_rate: float) -> float:
        """Aplica una ejecución. Devuelve la comisión pagada (en USDT)."""
        if qty <= 0 or px <= 0:
            raise ValueError("qty y px deben ser positivos")
        notional = qty * px
        fee = notional * fee_rate
        if side == "buy":
            self.cash -= notional + fee
            self._set(inst, self.positions.get(inst, 0.0) + qty, qty)
        elif side == "sell":
            held = self.positions.get(inst, 0.0)
            if not self.allow_short and qty > held * (1 + 1e-9):
                raise ValueError(f"venta de {qty} {inst} con solo {held} en cartera (solo largos)")
            self.cash += notional - fee
            self._set(inst, held - qty, qty)
        else:
            raise ValueError(side)
        return fee

    def _set(self, inst: str, value: float, traded: float) -> None:
        if abs(value) <= 1e-9 * traded:  # restos de coma flotante: posición cerrada
            self.positions.pop(inst, None)
        else:
            self.positions[inst] = value

    def equity(self, prices: dict[str, float]) -> float:
        return self.cash + sum(q * prices.get(i, 0.0) for i, q in self.positions.items())

    def exposure(self, prices: dict[str, float]) -> float:
        eq = self.equity(prices)
        return sum(abs(q) * prices.get(i, 0.0) for i, q in self.positions.items()) / eq if eq > 0 else 0.0

    def charge(self, amount: float) -> None:
        """Cargo (o abono si es negativo) en efectivo: p. ej. pagos de funding."""
        self.cash -= amount


class Ledger:
    def __init__(self, path: Path | str):
        if isinstance(path, Path):
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # --- cuentas ---------------------------------------------------------
    def account(self, strategy: str, capital: float) -> PaperAccount:
        row = self.conn.execute("SELECT * FROM accounts WHERE strategy=?", (strategy,)).fetchone()
        if row:
            return PaperAccount(strategy, row["cash"], row["start_capital"], json.loads(row["positions"]))
        acc = PaperAccount(strategy, capital, capital)
        with self.conn:
            self.conn.execute(
                "INSERT INTO accounts VALUES (?,?,?,?,?)", (strategy, capital, "{}", capital, time.time())
            )
        return acc

    def save_account(self, acc: PaperAccount) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE accounts SET cash=?, positions=? WHERE strategy=?",
                (acc.cash, json.dumps(acc.positions), acc.strategy),
            )

    # --- registros ---------------------------------------------------------
    def record_fill(self, strategy: str, inst: str, side: str, qty: float, px: float, fee: float,
                    liquidity: str, ts: float, note: str = "") -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO fills (ts,strategy,inst,side,qty,px,notional,fee,liquidity,note) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (ts, strategy, inst, side, qty, px, qty * px, fee, liquidity, note),
            )

    def record_round_trip(self, **kw) -> None:
        cols = ("strategy", "inst", "day", "status", "entry_ts", "exit_ts", "entry_px", "exit_px", "qty",
                "gross_ret", "net_ret", "fees", "ideal_ret", "note")
        with self.conn:
            self.conn.execute(
                f"INSERT INTO round_trips ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                tuple(kw.get(c) for c in cols),
            )

    def record_equity(self, strategy: str, ts: float, equity: float, cash: float, exposure: float) -> None:
        with self.conn:
            self.conn.execute("INSERT INTO equity VALUES (?,?,?,?,?)", (ts, strategy, equity, cash, exposure))

    def event(self, level: str, strategy: str, message: str, ts: float | None = None) -> None:
        with self.conn:
            self.conn.execute("INSERT INTO events VALUES (?,?,?,?)", (ts or time.time(), level, strategy, message))

    def kv_get(self, key: str, default=None):
        row = self.conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def kv_set(self, key: str, value) -> None:
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (key, json.dumps(value)))

    def kv_set_if_changed(self, key: str, value) -> None:
        """26-12-2026: el director escribía lo mismo cada 15 s y cada escritura en el VPS tardaba ~0,6 s (atascos del
        bucle). Compara con lo que hay guardado y solo escribe si cambia."""
        text = json.dumps(value)
        r = self.conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        if r is None or r[0] != text:
            with self.conn:
                self.conn.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (key, text))

    # --- consultas para el panel --------------------------------------------
    def equity_series(self, strategy: str, since: float = 0.0) -> list[tuple[float, float]]:
        """Curva de capital. 23-12-2026: el panel la pedía entera para ~60 estrategias cada 15 s (atascos del bucle);
        ahora se guarda lo leído y solo se piden las filas nuevas. La tabla solo crece por el final (los borrados
        llaman a forget_equity)."""
        cache = self.__dict__.setdefault("_eq_cache", {})
        c = cache.get(strategy)
        if c is None:  # arrays compactos (16 bytes por fila): la tabla no se poda y crece cada día
            c = cache[strategy] = (array("d"), array("d"))
            last = float("-inf")
        else:
            last = c[0][-1] if c[0] else float("-inf")
        for r in self.conn.execute("SELECT ts, equity FROM equity WHERE strategy=? AND ts>? ORDER BY ts",
                                   (strategy, last)):
            c[0].append(r["ts"])
            c[1].append(r["equity"])
        k = bisect.bisect_left(c[0], since) if since > 0 else 0
        return list(zip(c[0][k:], c[1][k:]))

    def equity_first_ts(self, strategy: str) -> float | None:
        """Primera hora de la curva de capital, sin copiar la curva entera (compare._start la copiaba para leer un dato)."""
        c = self.__dict__.get("_eq_cache", {}).get(strategy)
        if c is not None and c[0]:
            return c[0][0]
        # 26-12-2026 (lectura): llenar la caché entera solo para leer este dato atascaba el bucle hasta 1 s; con el
        # índice (strategy, ts) basta una fila
        r = self.conn.execute("SELECT ts FROM equity WHERE strategy=? ORDER BY ts LIMIT 1", (strategy,)).fetchone()
        return r["ts"] if r else None

    def forget_equity(self, strategy: str) -> None:
        self.__dict__.get("_eq_cache", {}).pop(strategy, None)

    def round_trips(self, strategy: str, limit: int | None = None) -> list[dict]:
        """Operaciones cerradas, de la más reciente a la más antigua. 23-12-2026 (a106): el panel y los resúmenes las
        pedían enteras cada 15 s (atascos del bucle); ahora se guardan y solo se leen las nuevas. La tabla solo recibe
        INSERT (ids crecientes). Devuelve copias: quien las use puede modificarlas sin tocar la caché."""
        cache = self.__dict__.setdefault("_rt_cache", {})
        rows = cache.setdefault(strategy, [])
        last = rows[-1]["id"] if rows else -1
        rows.extend(dict(r) for r in self.conn.execute(
            "SELECT * FROM round_trips WHERE strategy=? AND id>? ORDER BY id", (strategy, last)))
        sel = rows[-int(limit):] if limit else rows
        return [dict(r) for r in reversed(sel)]

    def closed_returns(self, strategy: str, inst: str, since: float = 0.0) -> list[tuple[float, float]]:
        """(cierre, rentabilidad neta) de las operaciones cerradas de una estrategia en un mercado, de la más antigua
        a la más reciente."""
        rows = self.conn.execute(
            "SELECT exit_ts, net_ret FROM round_trips WHERE strategy=? AND inst=? AND status='closed' AND exit_ts>=? "
            "AND net_ret IS NOT NULL ORDER BY exit_ts", (strategy, inst, since)).fetchall()
        return [(float(a), float(b)) for a, b in rows]

    def fills(self, strategy: str, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM fills WHERE strategy=? ORDER BY id DESC LIMIT ?", (strategy, limit)
        ).fetchall()
        return [dict(r) for r in rows]

    def open_cost(self, strategy: str, inst: str) -> tuple[float, float]:
        """(posición, precio medio de entrada) reconstruidos con todas las ejecuciones, de la más antigua a la última.
        23-12 (a106): se guarda el resultado y el último id, y solo se siguen las ejecuciones nuevas (la tabla solo crece)."""
        cache = self.__dict__.setdefault("_oc_cache", {})
        last, pos, avg = cache.get((strategy, inst), (-1, 0.0, 0.0))
        for fid, side, qty, px in self.conn.execute(
                "SELECT id, side, qty, px FROM fills WHERE strategy=? AND inst=? AND id>? ORDER BY id",
                (strategy, inst, last)):
            last = fid
            q = qty if side == "buy" else -qty
            if pos == 0 or (pos > 0) == (q > 0):  # abre o amplía: nuevo precio medio
                avg = (avg * abs(pos) + px * abs(q)) / (abs(pos) + abs(q))
                pos += q
            else:  # reduce, cierra o da la vuelta
                new = pos + q
                if abs(new) < 1e-12 * max(abs(pos), abs(q)):
                    pos, avg = 0.0, 0.0
                elif (new > 0) != (pos > 0):
                    pos, avg = new, px
                else:
                    pos = new
        cache[(strategy, inst)] = (last, pos, avg)
        return pos, avg

    def events(self, limit: int = 50) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM events ORDER BY ts DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def alerts_since(self, ts: float) -> list[dict]:
        """Avisos y errores (todo lo que no es info) desde ts, aunque haya muchos eventos info después."""
        rows = self.conn.execute("SELECT * FROM events WHERE level != 'info' AND ts >= ? ORDER BY ts DESC LIMIT 50",
                                 (ts,)).fetchall()
        return [dict(r) for r in rows]

    def fee_total(self, strategy: str) -> float:
        cache = self.__dict__.setdefault("_fee_cache", {})
        last, tot = cache.get(strategy, (-1, 0.0))
        row = self.conn.execute("SELECT MAX(id) AS m, COALESCE(SUM(fee),0) AS f FROM fills WHERE strategy=? AND id>?",
                                (strategy, last)).fetchone()
        if row["m"] is not None:
            last, tot = row["m"], tot + float(row["f"])
            cache[strategy] = (last, tot)
        return tot
