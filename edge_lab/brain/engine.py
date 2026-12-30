"""El cerebro en vivo, fase 1 (memoria): calcula las variables con las MISMAS filas que escribe la grabadora y apunta
las oportunidades. Todavía no decide nada.

- Recibe de la grabadora cada fila de libro (bbo_1s), de operaciones (trades_1s) y de liquidaciones en cuanto se forma,
  y guarda la última hora de cada moneda.
- Cada `every` segundos, en cada moneda que tiene seleccionada la v4, apunta una oportunidad de compra y otra de venta
  (`vivo_muestra`). El resultado se calcula después con la grabadora (`label_pending`).
- Cada vez que la v4 abre una posición de verdad, apunta las variables de ese instante (`vivo_v4`). El resultado se
  toma del registro cuando la operación se cierra.
"""

from __future__ import annotations

import logging
from collections import deque
from pathlib import Path

import numpy as np

from . import features as F
from .memory import Memory, load_context

log = logging.getLogger(__name__)

KEEP_SECS = (F.BAR_LOOKBACK + 2) * 60
BTC = "BTC-USDT-SWAP"


class BrainEngine:
    def __init__(self, memory: Memory, news_db: Path | None, ledger_db: Path | None, strategy=None,
                 every: int = 60, strategy_name: str = "market_maker_v4", watch=None, shadow=None):
        self.memory = memory
        self.shadow = shadow  # fase 3: opina en cada oportunidad sin decidir (brain/shadow.py)
        self.news_db, self.ledger_db = news_db, ledger_db
        self.strategy = strategy
        self.strategy_name = strategy_name
        self.every = every
        # monedas de las que se guarda la última hora (las del escáner y BTC): así la memoria del VPS no crece
        self.watch = watch or (lambda: set(getattr(strategy, "selected", []) or []))
        self._watch: set[str] = {BTC}
        self.bbo: dict[str, deque] = {}
        self.trades: dict[str, deque] = {}
        self.liqs: dict[str, deque] = {}
        self.book5: dict[str, deque] = {}
        self.ctx: F.ContextArrays | None = None
        self.ctx_ts = 0.0
        self.last_sample = 0.0
        self.counts = {"vivo_muestra": 0, "vivo_v4": 0, "vivo_v16": 0, "sin_libro": 0}

    # --- datos de la grabadora --------------------------------------------------------------------------------
    def on_rows(self, table: str, rows: list[tuple]) -> None:
        rows = [r for r in rows if r[1] in self._watch]
        if table == "bbo_1s":
            for r in rows:  # (ts, inst, bid, ask, bid_sz, ask_sz)
                self.bbo.setdefault(r[1], deque()).append((r[0], r[2], r[3], r[4], r[5]))
        elif table == "trades_1s":
            for r in rows:  # (ts, inst, buy, sell, n, vwap, hi, lo)
                self.trades.setdefault(r[1], deque()).append((r[0], r[2], r[3], r[4], r[5], r[6], r[7]))
        elif table == "book5_1s":
            for r in rows:  # (ts, inst, bid5_sz, ask5_sz)
                self.book5.setdefault(r[1], deque()).append((r[0], r[2], r[3]))
        elif table == "liquidations":
            for r in rows:  # (ts, inst, side, pos_side, px, sz)
                self.liqs.setdefault(r[1], deque()).append((r[0], 1 if r[3] == "long" else 0, r[4] * r[5]))

    def _prune(self, now: float) -> None:
        cut = now - KEEP_SECS
        for d in (*self.bbo.values(), *self.trades.values(), *self.liqs.values(), *self.book5.values()):
            while d and d[0][0] < cut:
                d.popleft()

    def micro(self, inst: str) -> F.Micro:
        b = np.array(self.bbo.get(inst) or [], dtype=float).reshape(-1, 5)
        t = np.array(self.trades.get(inst) or [], dtype=float).reshape(-1, 7)
        lq = np.array(self.liqs.get(inst) or [], dtype=float).reshape(-1, 3)
        k = np.array(self.book5.get(inst) or [], dtype=float).reshape(-1, 3)
        return F.Micro(b[:, 0], b[:, 1], b[:, 2], b[:, 3], b[:, 4],
                       t[:, 0], t[:, 1], t[:, 2], t[:, 3], t[:, 5], t[:, 6], t[:, 4],
                       lq[:, 0], lq[:, 1], lq[:, 2], k[:, 0], k[:, 1], k[:, 2])

    def context(self, now: float) -> F.ContextArrays | None:
        if self.news_db is None and self.ledger_db is None:
            return None
        if now - self.ctx_ts > 300:
            try:
                self.ctx = load_context(self.news_db, self.ledger_db, now - 2 * 86400)
            except Exception:  # noqa: BLE001 — sin contexto se sigue (las variables quedan vacías)
                log.exception("cerebro: no se pudo cargar el contexto")
            self.ctx_ts = now
        return self.ctx

    def snapshot(self, inst: str, side: int, t1: int) -> dict | None:
        m = self.micro(inst)
        btc = F.bars_from_micro(self.micro(BTC), t1) if inst != BTC else None
        f = F.snapshot(t1, inst, side, F.bars_from_micro(m, t1), btc, m, self.context(t1))
        if f is not None and self.shadow is not None:
            try:
                f.update(self.shadow.predict(f, t1))
            except Exception:  # noqa: BLE001 — la sombra nunca debe impedir apuntar la oportunidad
                log.exception("cerebro: fallo de la sombra")
        return f

    # --- oportunidades -----------------------------------------------------------------------------------------
    def tick(self, now: float) -> None:
        if now - self.last_sample < self.every:
            return
        self.last_sample = now
        self._watch = {BTC, *self.watch(), *(getattr(self.strategy, "selected", []) or [])}
        for d in (self.bbo, self.trades, self.liqs):
            for inst in [k for k in d if k not in self._watch]:
                del d[inst]
        self._prune(now)
        t1 = int(now)
        for inst in list(getattr(self.strategy, "selected", []) or []):
            for side in (1, -1):
                f = self.snapshot(inst, side, t1)
                if f is None:
                    self.counts["sin_libro"] += 1
                    continue
                self.memory.add(t1, inst, side, "vivo_muestra", self.strategy_name, F.VERSION, f)
                self.counts["vivo_muestra"] += 1

    def on_entry(self, inst: str, side: int, ts: float, src: str = "vivo_v4", strategy: str | None = None) -> None:
        """Una estrategia acaba de abrir una posición (llamado desde ella): la v4 (`vivo_v4`) y, desde el 30-12, la v16
        (`vivo_v16`, para aprender qué entradas acaban aparcadas; la prueba fijada de la sombra no la usa)."""
        try:
            t1 = int(ts)
            f = self.snapshot(inst, side, t1)
            if f is None:
                self.counts["sin_libro"] += 1
                return
            f["entry_ts"] = ts
            self.memory.add(t1, inst, side, src, strategy or self.strategy_name, F.VERSION, f)
            self.counts[src] = self.counts.get(src, 0) + 1
        except Exception:  # noqa: BLE001 — el cerebro nunca debe romper la estrategia
            log.exception("cerebro: fallo al apuntar la entrada")

    def summary(self) -> dict:
        models = sorted(v[0] for v in self.shadow.models.values()) if self.shadow else []
        return {"counts": dict(self.counts), "memory": self.memory.counts(), "instruments": len(self.bbo),
                "shadow_models": models}

