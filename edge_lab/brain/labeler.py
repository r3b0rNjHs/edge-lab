"""Pone el resultado a las oportunidades apuntadas en vivo cuando ya ha pasado el tiempo suficiente."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

from .data import load_micro
from .label import BIG, MAX_HOLD, simulate_micro
from .memory import Memory


def label_samples(memory: Memory, market_dir: Path, now: float, src: str = "vivo_muestra") -> int:
    rows = memory.unlabeled(src, now - MAX_HOLD - 300)
    by_inst = defaultdict(list)
    for r in rows:
        by_inst[r["inst"]].append(r)
    done = 0
    for inst, rs in by_inst.items():
        t0, t1 = min(r["ts"] for r in rs), max(r["ts"] for r in rs)
        m = load_micro(market_dir, inst, t0 - 60, t1 + MAX_HOLD + 600)
        for r in rs:
            f = json.loads(r["features"])
            if f.get("_bid") is None:
                continue
            out = simulate_micro(m, r["ts"], r["side"], f["_bid"], f["_ask"])
            if out is None:
                if now - r["ts"] > 2 * 86400:  # la grabadora no tiene lo que pasó después: se da por perdida
                    out = {"filled": -1, "how": "sin datos"}
                else:
                    continue
            memory.set_outcome(src, inst, r["side"], r["ts"], out)
            done += 1
    return done


def label_entries(memory: Memory, ledger_db: Path, strategy: str = "market_maker_v4", src: str = "vivo_v4") -> int:
    rows = memory.unlabeled(src, 1e18)
    if not rows or not ledger_db.exists():
        return 0
    c = sqlite3.connect(f"file:{ledger_db}?mode=ro", uri=True)
    done = 0
    for r in rows:
        f = json.loads(r["features"])
        ets = f.get("entry_ts", r["ts"])
        t = c.execute("SELECT net_ret, note, exit_ts FROM round_trips WHERE strategy=? AND inst=? AND status='closed' "
                      "AND abs(entry_ts-?)<2 ORDER BY abs(entry_ts-?) LIMIT 1",
                      (strategy, r["inst"], ets, ets)).fetchone()
        if not t:
            continue
        net, note, _ = t
        how = (note or "").split(" ", 1)[-1]
        memory.set_outcome(src, r["inst"], r["side"], r["ts"],
                           {"filled": 1, "net": net, "how": how, "fill_ts": ets,
                            "bad": int(how not in ("maker", "maker-empate")), "big": int(net < BIG)})
        done += 1
    c.close()
    return done
