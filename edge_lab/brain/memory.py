"""Memoria del cerebro: todas las oportunidades, tomadas o no, con lo que se veía y cómo acabaron.

data/brain/memory.sqlite, tabla `opportunities`:
  ts       segundo de la decisión (t1)          inst, side (+1 compra, −1 venta)
  src      vivo_muestra · vivo_v4 · grabadora · historial
  strategy estrategia que generó la oportunidad (market_maker_v4…)
  fver     versión de las fórmulas (features.VERSION)
  features JSON con las variables (features.ALL) y el precio de la oportunidad (_bid, _ask)
  filled, net, how, bad, big, fill_ts   resultado (NULL hasta que se etiqueta)

Una fila por (src, inst, side, ts): repetir una construcción no duplica.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

import numpy as np

from .features import ContextArrays, coin_of

SCHEMA = """
CREATE TABLE IF NOT EXISTS opportunities (
  ts INTEGER, inst TEXT, side INTEGER, src TEXT, strategy TEXT, fver INTEGER, features TEXT,
  filled INTEGER, net REAL, how TEXT, bad INTEGER, big INTEGER, fill_ts REAL,
  PRIMARY KEY (src, inst, side, ts));
CREATE INDEX IF NOT EXISTS opp_unlabeled ON opportunities (src, filled);
"""
OUTCOME = ("filled", "net", "how", "bad", "big", "fill_ts")


def _clean(f: dict) -> dict:
    out = {}
    for k, v in f.items():
        if isinstance(v, (float, np.floating)):
            v = float(v)
            # 6 cifras bastan para las variables; los precios y las horas se guardan enteros
            out[k] = None if not math.isfinite(v) else (v if k.startswith("_") or k.endswith("_ts")
                                                        or abs(v) >= 1e5 else float(f"{v:.6g}"))
        elif isinstance(v, (np.integer,)):
            out[k] = int(v)
        else:
            out[k] = v
    return out


class Memory:
    def __init__(self, path: Path | str):
        if isinstance(path, Path):
            path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def add(self, ts: int, inst: str, side: int, src: str, strategy: str, fver: int, features: dict,
            outcome: dict | None = None) -> None:
        o = outcome or {}
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO opportunities VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (int(ts), inst, int(side), src, strategy, fver, json.dumps(_clean(features), separators=(",", ":")),
                 *(o.get(k) for k in OUTCOME)))

    def add_many(self, rows: list[tuple]) -> None:
        """rows: (ts, inst, side, src, strategy, fver, features, outcome)."""
        with self.conn:
            self.conn.executemany(
                "INSERT OR REPLACE INTO opportunities VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [(int(r[0]), r[1], int(r[2]), r[3], r[4], r[5], json.dumps(_clean(r[6]), separators=(",", ":")),
                  *((r[7] or {}).get(k) for k in OUTCOME)) for r in rows])

    def unlabeled(self, src: str, before: float) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT * FROM opportunities WHERE src=? AND filled IS NULL AND ts<? ORDER BY ts",
                                 (src, before)).fetchall()

    def set_outcome(self, src: str, inst: str, side: int, ts: int, outcome: dict) -> None:
        with self.conn:
            self.conn.execute(
                f"UPDATE opportunities SET {', '.join(f'{k}=?' for k in OUTCOME)} "
                "WHERE src=? AND inst=? AND side=? AND ts=?",
                (*(outcome.get(k) for k in OUTCOME), src, inst, int(side), int(ts)))

    def counts(self) -> list[dict]:
        q = ("SELECT src, COUNT(*) n, SUM(filled IS NOT NULL) labeled, SUM(filled=1) filled, SUM(bad) bad, "
             "SUM(big) big, MIN(ts) t0, MAX(ts) t1 FROM opportunities GROUP BY src ORDER BY src")
        return [dict(r) for r in self.conn.execute(q)]

    def close(self) -> None:
        self.conn.close()


# --- contexto desde las bases del laboratorio (igual en vivo y en investigación) ---------------------------------
TICKER_ANN = r"\(([A-Z0-9]{2,12})\)"


def load_context(news_db: Path | None, ledger_db: Path | None, since: float = 0.0) -> ContextArrays:
    import re

    macro: list[float] = []
    news: dict[str, list[float]] = {}
    ann: dict[str, list[float]] = {}
    loss: dict[str, list[float]] = {}
    start = float("inf")
    if news_db and Path(news_db).exists():
        c = sqlite3.connect(f"file:{news_db}?mode=ro", uri=True)
        first = c.execute("SELECT MIN(seen_ts) FROM news").fetchone()[0]
        start = float(first) if first is not None else start
        macro = [r[0] for r in c.execute("SELECT DISTINCT event_ts FROM calendar WHERE impact='High' AND "
                                         "country='USD' AND event_ts>=? ORDER BY event_ts", (since - 86400,))]
        for seen, kind, src, title, assets in c.execute(
                "SELECT seen_ts, kind, source, title, assets FROM news WHERE seen_ts>=?", (since - 86400,)):
            if kind in ("listing", "delisting") and src in ("okx", "binance"):
                for tk in set(re.findall(TICKER_ANN, title or "")):
                    ann.setdefault(tk, []).append(seen)
            for a in filter(None, (assets or "").split(",")):
                news.setdefault(a, []).append(seen)
        c.close()
    if ledger_db and Path(ledger_db).exists():
        c = sqlite3.connect(f"file:{ledger_db}?mode=ro", uri=True)
        for inst, ts in c.execute("SELECT inst, exit_ts FROM round_trips WHERE strategy LIKE 'market_maker%' AND "
                                  "status='closed' AND net_ret < -0.02 AND exit_ts>=?", (since - 86400,)):
            loss.setdefault(inst, []).append(ts)
        c.close()

    def arr(d):
        return {k: np.array(sorted(v), dtype=float) for k, v in d.items()}
    return ContextArrays(np.array(sorted(macro), dtype=float), arr(news), arr(ann), arr(loss), start)


def coin_key(inst: str) -> str:
    return coin_of(inst)
