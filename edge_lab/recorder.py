"""Grabadora 24/7: guarda datos que no se pueden descargar después.

Un archivo SQLite por día UTC en data/market/AAAA-MM-DD.sqlite:
  bbo_1s        mejor compra/venta muestreada cada segundo
  trades_1s     operaciones agregadas por segundo (volumen comprador/vendedor, vwap, máx, mín)
  liquidations  liquidaciones forzosas
  funding       tasa de financiación
  oi_5m         interés abierto de todos los perpetuos de OKX cada 5 min (29-12, para el seguro de la v23 y §161)
"""

from __future__ import annotations

from typing import Callable

import logging
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .market import Funding, Liquidation, MarketState, Trade

log = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS bbo_1s (ts INTEGER, inst TEXT, bid REAL, ask REAL, bid_sz REAL, ask_sz REAL);
CREATE TABLE IF NOT EXISTS trades_1s (ts INTEGER, inst TEXT, buy_vol REAL, sell_vol REAL, n INTEGER,
                                      vwap REAL, hi REAL, lo REAL);
CREATE TABLE IF NOT EXISTS liquidations (ts REAL, inst TEXT, side TEXT, pos_side TEXT, px REAL, sz REAL);
CREATE TABLE IF NOT EXISTS book5_1s (ts INTEGER, inst TEXT, bid5_sz REAL, ask5_sz REAL);
CREATE TABLE IF NOT EXISTS funding (ts REAL, inst TEXT, rate REAL, next_ts REAL);
CREATE TABLE IF NOT EXISTS oi_5m (ts INTEGER, inst TEXT, oi REAL, oi_ccy REAL, oi_usd REAL);
CREATE TABLE IF NOT EXISTS scanner_1m (ts INTEGER, inst TEXT, bid REAL, ask REAL, vol_usd REAL, inner_bp REAL,
                                       selected INTEGER);
CREATE TABLE IF NOT EXISTS hl_ctx_1m (ts INTEGER, coin TEXT, mark REAL, mid REAL, oracle REAL, funding REAL,
                                      oi REAL, day_vlm REAL, impact_bid REAL, impact_ask REAL);
CREATE TABLE IF NOT EXISTS hl_spread (ts INTEGER, coin TEXT, bid REAL, ask REAL, bid_sz REAL, ask_sz REAL,
                                      day_vlm REAL);
CREATE TABLE IF NOT EXISTS xperp_spread (ts INTEGER, inst TEXT, venue TEXT, bid REAL, ask REAL, bid_sz REAL,
                                         ask_sz REAL, ct_val REAL, day_vlm REAL);
"""


def day_of(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


class _Bucket:
    __slots__ = ("buy", "sell", "n", "notional", "hi", "lo")

    def __init__(self) -> None:
        self.buy = self.sell = self.notional = 0.0
        self.n = 0
        self.hi = float("-inf")
        self.lo = float("inf")

    def add(self, t: Trade) -> None:
        if t.side == "buy":
            self.buy += t.sz
        else:
            self.sell += t.sz
        self.n += 1
        self.notional += t.px * t.sz
        self.hi = max(self.hi, t.px)
        self.lo = min(self.lo, t.px)


class MarketRecorder:
    def __init__(self, state: MarketState, market_dir: Path, instruments: tuple[str, ...], retention_days: int = 120,
                 extra: Callable[[], set[str]] | None = None):
        self.state = state
        # instrumentos que se añaden sobre la marcha (p. ej. las monedas que elige el escáner de la v2)
        self.extra = extra or (lambda: set())
        self.dir = market_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.instruments = instruments
        self.retention_days = retention_days
        self._day: str | None = None
        self._conn: sqlite3.Connection | None = None
        self._buckets: dict[tuple[int, str], _Bucket] = defaultdict(_Bucket)
        self._pending: dict[str, list[tuple]] = defaultdict(list)
        self.rows_written = 0
        self.rows_last_minute: list[tuple[float, int]] = []
        # quien quiera las filas en cuanto se forman (el cerebro): listener(tabla, filas)
        self.listeners: list[Callable[[str, list[tuple]], None]] = []
        # otros mercados con su propio estado (30-12: las X-Perps de OKX Europe): (estado, qué instrumentos); se graba su mejor
        # precio y su libro de 5 niveles, como los de OKX (§186: hace falta la profundidad de las X-Perps antes de subir el lote)
        self.extra_states: list[tuple[MarketState, Callable[[], set[str]]]] = []
        state.subscribe_trades(self.on_trade)
        state.subscribe_liquidations(self.on_liquidation)
        state.subscribe_funding(self.on_funding)

    def add_extra(self, st: MarketState, want: Callable[[], set[str]]) -> None:
        """Otro mercado (las X-Perps): su mejor precio, su libro de 5 niveles y, desde el 02-01-2027, sus operaciones (antes no se
        grababan: §233 quedó sin las variables de flujo de features.py)."""
        self.extra_states.append((st, want))

        def on_extra_trade(t: Trade, want=want) -> None:
            if t.inst in want():
                self._buckets[(int(t.ts), t.inst)].add(t)
        st.subscribe_trades(on_extra_trade)

    # --- eventos -----------------------------------------------------------
    def on_trade(self, t: Trade) -> None:
        if t.inst in self.instruments or t.inst in self.extra():
            self._buckets[(int(t.ts), t.inst)].add(t)

    def _emit(self, table: str, rows: list[tuple]) -> None:
        for fn in self.listeners:
            try:
                fn(table, rows)
            except Exception:  # noqa: BLE001 — un oyente no debe parar la grabadora
                log.exception("grabadora: fallo en un oyente")

    def on_liquidation(self, liq: Liquidation) -> None:
        row = (liq.ts, liq.inst, liq.side, liq.pos_side, liq.px, liq.sz)
        self._pending["liquidations"].append(row)
        self._emit("liquidations", [row])

    def on_funding(self, f: Funding) -> None:
        self._pending["funding"].append((f.ts, f.inst, f.rate, f.next_ts))

    def sample_quotes(self, now: float | None = None) -> None:
        """Llamar una vez por segundo: guarda la foto del mejor precio de cada instrumento."""
        now = now or time.time()
        rows: list[tuple] = []
        seen: set[str] = set()
        for inst in (*self.instruments, *sorted(set(self.extra()) - set(self.instruments))):
            q = self.state.quote(inst, max_age=5, now=now)
            if q:
                rows.append((int(now), inst, q.bid, q.ask, q.bid_sz, q.ask_sz))
                seen.add(inst)
        for st, want in self.extra_states:
            for inst in sorted(set(want()) - seen):
                q = st.quote(inst, max_age=5, now=now)
                if q:
                    rows.append((int(now), inst, q.bid, q.ask, q.bid_sz, q.ask_sz))
        self._pending["bbo_1s"].extend(rows)
        self._emit("bbo_1s", rows)
        d5 = []
        for inst in sorted(set(self.extra()) | set(self.instruments)):
            v = self.state.depth5.get(inst)
            if v and now - v[2] <= 5:
                d5.append((int(now), inst, v[0], v[1]))
        got = {r[1] for r in d5}
        for st, want in self.extra_states:
            for inst in sorted(set(want()) - got):
                v = st.depth5.get(inst)
                if v and now - v[2] <= 5:
                    d5.append((int(now), inst, v[0], v[1]))
        if d5:
            self._pending["book5_1s"].extend(d5)
            self._emit("book5_1s", d5)

    def close_seconds(self, now: float | None = None) -> None:
        """Cierra los segundos ya terminados de operaciones (llamar cada segundo; flush también lo hace)."""
        now = now or time.time()
        done = sorted(k for k in self._buckets if k[0] < int(now))
        rows = []
        for key in done:
            b = self._buckets.pop(key)
            vol = b.buy + b.sell
            vwap = b.notional / vol if vol else 0.0
            rows.append((key[0], key[1], b.buy, b.sell, b.n, vwap, b.hi, b.lo))
        if rows:
            self._pending["trades_1s"].extend(rows)
            self._emit("trades_1s", rows)

    def add_rows(self, table: str, rows: list[tuple]) -> None:
        """Filas ya formadas (la primera columna es el ts) que se escriben en el próximo flush."""
        self._pending[table].extend(rows)

    # --- escritura ---------------------------------------------------------
    def _connection(self, day: str) -> sqlite3.Connection:
        if day != self._day or self._conn is None:
            if self._conn is not None:
                self._conn.close()
            self._conn = sqlite3.connect(self.dir / f"{day}.sqlite")
            self._conn.executescript(SCHEMA)
            self._day = day
        return self._conn

    def flush(self, now: float | None = None) -> int:
        now = now or time.time()
        self.close_seconds(now)
        total = 0
        by_day: dict[str, dict[str, list[tuple]]] = defaultdict(lambda: defaultdict(list))
        for table, rows in self._pending.items():
            for row in rows:
                by_day[day_of(row[0])][table].append(row)
        self._pending.clear()
        for day, tables in sorted(by_day.items()):
            conn = self._connection(day)
            with conn:
                for table, rows in tables.items():
                    marks = ",".join("?" * len(rows[0]))
                    conn.executemany(f"INSERT INTO {table} VALUES ({marks})", rows)
                    total += len(rows)
        self.rows_written += total
        self.rows_last_minute.append((now, total))
        self.rows_last_minute = [(t, n) for t, n in self.rows_last_minute if now - t <= 60]
        return total

    def purge_old(self, now: float | None = None) -> list[str]:
        now = now or time.time()
        limit = (datetime.fromtimestamp(now, timezone.utc) - timedelta(days=self.retention_days)).strftime("%Y-%m-%d")
        removed = []
        for f in self.dir.glob("*.sqlite"):
            if f.stem < limit:
                f.unlink()
                removed.append(f.name)
        return removed

    def free_gb(self) -> float:
        import shutil
        return shutil.disk_usage(self.dir).free / 1e9

    def purge_for_space(self, min_free_gb: float, keep_days: int = 30) -> list[str]:
        """Si queda poco disco, borra los días grabados más antiguos (nunca los últimos `keep_days`)."""
        removed = []
        files = sorted(self.dir.glob("*.sqlite"))
        while self.free_gb() < min_free_gb and len(files) > keep_days:
            f = files.pop(0)
            f.unlink()
            removed.append(f.name)
        return removed

    def stats(self) -> dict:
        files = sorted(self.dir.glob("*.sqlite"))
        return {
            "disk_free_gb": round(self.free_gb(), 1),
            "rows_total": self.rows_written,
            "rows_per_min": sum(n for _, n in self.rows_last_minute),
            "days_stored": len(files),
            "disk_mb": round(sum(f.stat().st_size for f in files) / 1e6, 1),
        }

    def close(self) -> None:
        self.flush()
        if self._conn is not None:
            self._conn.close()
            self._conn = None
