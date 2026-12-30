import gzip
import json
import math
import sqlite3

import numpy as np

from edge_lab.backup import export_brain
from edge_lab.brain import features as F
from edge_lab.brain.data import load_micro
from edge_lab.brain.engine import BrainEngine
from edge_lab.brain.label import simulate_bars, simulate_micro
from edge_lab.brain.labeler import label_entries, label_samples
from edge_lab.brain.memory import Memory
from edge_lab.ledger import Ledger
from edge_lab.recorder import SCHEMA

T0 = 1_797_000_000 // 86400 * 86400 + 3600  # 01:00 UTC
INST = "FOO-USDT-SWAP"


def synth(secs=3 * 3600, seed=0, crash_at=None):
    rng = np.random.default_rng(seed)
    px = 1.0 * np.exp(np.cumsum(rng.normal(0, 0.0004, secs)))
    if crash_at:
        px[crash_at:] *= 0.85
    bbo, tr, lq = [], [], []
    for i in range(secs):
        ts = T0 + i
        sp = px[i] * 0.0015
        for inst, mid in ((INST, px[i]), ("BTC-USDT-SWAP", 40000 * px[i] ** 0.3)):
            bbo.append((ts, inst, mid - sp / 2, mid + sp / 2, float(rng.integers(1, 50)), float(rng.integers(1, 50))))
        if i % 3 == 0:
            b, s = float(rng.integers(0, 20)), float(rng.integers(0, 20))
            tr.append((ts, INST, b, s, int(b + s > 0) + 1, px[i], px[i] * 1.0004, px[i] * 0.9996))
        if i % 500 == 0:
            lq.append((ts + 0.5, INST, "sell", "long" if i % 1000 == 0 else "short", px[i], 5.0))
    return bbo, tr, lq


def write_day(market, bbo, tr, lq):
    market.mkdir(parents=True, exist_ok=True)
    from datetime import datetime, timezone
    p = market / f"{datetime.fromtimestamp(T0, timezone.utc):%Y-%m-%d}.sqlite"
    c = sqlite3.connect(p)
    c.executescript(SCHEMA)
    c.executemany("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)", bbo)
    c.executemany("INSERT INTO trades_1s VALUES (?,?,?,?,?,?,?,?)", tr)
    c.executemany("INSERT INTO liquidations VALUES (?,?,?,?,?,?)", lq)
    c.commit()
    c.close()


class Sel:
    selected = [INST]


def same(a, b):
    assert a.keys() == b.keys()
    for k in a:
        x, y = a[k], b[k]
        if isinstance(x, float) and math.isnan(x):
            assert isinstance(y, float) and math.isnan(y), k
        else:
            assert x == y or abs(x - y) < 1e-12, (k, x, y)


def test_live_equals_recorder(tmp_path):
    bbo, tr, lq = synth()
    write_day(tmp_path / "market", bbo, tr, lq)
    eng = BrainEngine(Memory(":memory:"), None, None, strategy=Sel())
    eng._watch = {INST, "BTC-USDT-SWAP"}
    t1 = T0 + 2 * 3600 + 17
    # en vivo llegan las filas una a una, solo las anteriores a t1
    for r in bbo:
        if r[0] < t1:
            eng.on_rows("bbo_1s", [r])
    for r in tr:
        if r[0] < t1:
            eng.on_rows("trades_1s", [r])
    eng.on_rows("liquidations", [r for r in lq if r[0] < t1])
    live = eng.snapshot(INST, 1, t1)
    m = load_micro(tmp_path / "market", INST)
    btc = load_micro(tmp_path / "market", "BTC-USDT-SWAP")
    rec = F.snapshot(t1, INST, 1, F.bars_from_micro(m, t1), F.bars_from_micro(btc, t1), m, None)
    same(live, rec)
    assert set(F.ALL) <= set(live)
    assert not math.isnan(live["b_ret_60"]) and not math.isnan(live["liq_against_300"]) or live["liq_against_300"] == 0
    short = eng.snapshot(INST, -1, t1)
    assert short["ret_300"] == -live["ret_300"] and short["liq_against_300"] == live["liq_with_300"]


def test_no_future_leak():
    bbo, tr, lq = synth()
    m_all = F.Micro(*[np.array(x, dtype=float) for x in zip(*[(r[0], r[2], r[3], r[4], r[5]) for r in bbo if r[1] == INST])],
                    *[np.array(x, dtype=float) for x in zip(*[(r[0], r[2], r[3], r[4], r[6], r[7], r[5]) for r in tr])],
                    np.zeros(0), np.zeros(0), np.zeros(0))
    t1 = T0 + 3600 + 5
    a = F.snapshot(t1, INST, 1, F.bars_from_micro(m_all, t1), None, m_all, None)
    cut = F.Micro(*(x[x_ts < t1] if len(x) else x for x, x_ts in zip(
        (m_all.b_ts, m_all.bid, m_all.ask, m_all.bid_sz, m_all.ask_sz, m_all.t_ts, m_all.buy, m_all.sell, m_all.n,
         m_all.hi, m_all.lo, m_all.vwap, m_all.l_ts, m_all.l_long, m_all.l_val),
        (m_all.b_ts,) * 5 + (m_all.t_ts,) * 7 + (m_all.l_ts,) * 3)))
    b = F.snapshot(t1, INST, 1, F.bars_from_micro(cut, t1), None, cut, None)
    same(a, b)  # cambiar lo de después de t1 no cambia nada


def test_labels_micro_and_bars(tmp_path):
    bbo, tr, lq = synth(secs=6 * 3600, crash_at=3600 + 5)
    write_day(tmp_path / "market", bbo, tr, lq)
    m = load_micro(tmp_path / "market", INST)
    t1 = T0 + 3600
    f = F.micro_features(m, t1)
    longr = simulate_micro(m, t1, 1, f["_bid"], f["_ask"])
    assert longr["filled"] == 1 and longr["how"] == "stop" and longr["big"] == 1
    bars = F.bars_from_micro(m, T0 + 6 * 3600, minutes=6 * 60)
    i = int(np.searchsorted(bars.ts, t1 - 60))
    assert simulate_bars(bars, i, 1, 0.0015)["how"] == "stop"
    assert simulate_bars(bars, i, -1, 0.0015)["how"] in ("objetivo", "empate")


def test_memory_labeler_and_backup(tmp_path):
    bbo, tr, lq = synth(secs=6 * 3600)
    write_day(tmp_path / "market", bbo, tr, lq)
    mem = Memory(tmp_path / "brain" / "memory.sqlite")
    eng = BrainEngine(mem, None, None, strategy=Sel(), every=60)
    eng._watch = {INST, "BTC-USDT-SWAP"}
    t1 = T0 + 3600
    eng.on_rows("bbo_1s", [r for r in bbo if r[0] < t1])
    eng.on_rows("trades_1s", [r for r in tr if r[0] < t1])
    eng.watch = lambda: {INST}
    eng.tick(t1)
    eng.on_entry(INST, 1, t1 + 0.4)
    assert eng.counts["vivo_muestra"] == 2 and eng.counts["vivo_v4"] == 1
    # las muestras se etiquetan con la grabadora; la entrada real, con el registro
    assert label_samples(mem, tmp_path / "market", T0 + 6 * 3600) == 2
    led = Ledger(tmp_path / "ledger.sqlite")
    led.record_round_trip(strategy="market_maker_v4", inst=INST, day="d", status="closed", entry_ts=t1 + 0.4,
                          exit_ts=t1 + 100, net_ret=-0.1021, note="long taker-stop")
    led.close()
    assert label_entries(mem, tmp_path / "ledger.sqlite") == 1
    c = {r["src"]: r for r in mem.counts()}
    assert c["vivo_v4"]["big"] == 1 and c["vivo_muestra"]["labeled"] == 2
    row = mem.conn.execute("SELECT features FROM opportunities WHERE src='vivo_v4'").fetchone()
    assert "range_5_sp" in json.loads(row[0])
    mem.close()
    out = tmp_path / "bk"
    assert export_brain(tmp_path / "brain" / "memory.sqlite", out, T0 + 86400) == 1
    text = gzip.decompress(next(out.glob("*.csv.gz")).read_bytes()).decode()
    assert text.count("\n") == 4 and "vivo_v4" in text
    assert export_brain(tmp_path / "brain" / "memory.sqlite", out, T0 + 86400) == 0  # sin cambios, no reescribe


def test_build_from_recorder(tmp_path):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
    import brain_build as BB

    bbo, tr, lq = synth(secs=6 * 3600, seed=3)
    write_day(tmp_path / "market", bbo, tr, lq)
    mem = Memory(tmp_path / "brain" / "memory.sqlite")
    BB.from_recorder(tmp_path, 300, mem)
    c = {r["src"]: r for r in mem.counts()}
    assert c["grabadora"]["n"] > 10 and c["grabadora"]["labeled"] == c["grabadora"]["n"]
    BB.from_recorder(tmp_path, 300, mem)  # repetir no duplica
    assert {r["src"]: r for r in mem.counts()}["grabadora"]["n"] == c["grabadora"]["n"]
    # lo construido desde la grabadora es igual a lo que habría visto el motor en vivo en ese segundo
    row = mem.conn.execute("SELECT ts, side, features FROM opportunities WHERE src='grabadora' ORDER BY ts DESC").fetchone()
    eng = BrainEngine(Memory(":memory:"), None, None, strategy=Sel())
    eng._watch = {INST, "BTC-USDT-SWAP"}
    eng.on_rows("bbo_1s", [r for r in bbo if r[0] < row[0]])
    eng.on_rows("trades_1s", [r for r in tr if r[0] < row[0]])
    eng.on_rows("liquidations", [r for r in lq if r[0] < row[0]])
    eng._prune(row[0])
    live = eng.snapshot(INST, row[1], row[0])
    stored = json.loads(row[2])
    for k, v in stored.items():
        x = live[k]
        if v is None:
            assert x is None or x != x, k
        else:
            assert abs(x - v) <= 1e-5 * max(1.0, abs(v)), (k, x, v)
    mem.close()


def test_v2_features_live_equals_recorder_and_no_leak(tmp_path):
    """Versión 2 (26-12-2026): vol_300, imb_l5, imb_l5_60, bday_month y bday_left, iguales en vivo y en la grabadora."""
    bbo, tr, lq = synth()
    write_day(tmp_path / "market", bbo, tr, lq)
    rng = np.random.default_rng(3)
    b5 = [(T0 + i, INST, float(rng.integers(50, 500)), float(rng.integers(50, 500))) for i in range(3 * 3600)]
    from datetime import datetime, timezone
    p = tmp_path / "market" / f"{datetime.fromtimestamp(T0, timezone.utc):%Y-%m-%d}.sqlite"
    c = sqlite3.connect(p)
    c.executemany("INSERT INTO book5_1s VALUES (?,?,?,?)", b5)
    c.commit()
    c.close()
    eng = BrainEngine(Memory(":memory:"), None, None, strategy=Sel())
    eng._watch = {INST, "BTC-USDT-SWAP"}
    t1 = T0 + 2 * 3600 + 17
    for tbl, rows in (("bbo_1s", bbo), ("trades_1s", tr), ("book5_1s", b5)):
        eng.on_rows(tbl, [r for r in rows if r[0] < t1])
    live = eng.snapshot(INST, 1, t1)
    m = load_micro(tmp_path / "market", INST)
    rec = F.snapshot(t1, INST, 1, F.bars_from_micro(m, t1), None, m, None)
    for k in ("vol_300", "imb_l5", "imb_l5_60", "bday_month", "bday_left"):
        assert live[k] == rec[k] or abs(live[k] - rec[k]) < 1e-12, k
        assert not math.isnan(live[k]), k
    last = [r for r in b5 if r[0] < t1][-1]
    assert abs(live["imb_l5"] - (last[2] - last[3]) / (last[2] + last[3])) < 1e-12
    assert eng.snapshot(INST, -1, t1)["imb_l5"] == -live["imb_l5"]  # con lado: + = a favor
    # lo de después de t1 no cambia nada
    later = F.Micro(m.b_ts, m.bid, m.ask, m.bid_sz, m.ask_sz, m.t_ts, m.buy, m.sell, m.n, m.hi, m.lo, m.vwap,
                    m.l_ts, m.l_long, m.l_val, m.k_ts, m.bid5 * np.where(m.k_ts >= t1, 9.0, 1.0), m.ask5)
    assert F.snapshot(t1, INST, 1, F.bars_from_micro(later, t1), None, later, None)["imb_l5"] == rec["imb_l5"]
    # sin libro de 5 niveles: vacías, no inventadas
    m0 = F.Micro(*(getattr(m, f) for f in ("b_ts", "bid", "ask", "bid_sz", "ask_sz", "t_ts", "buy", "sell", "n", "hi",
                                           "lo", "vwap", "l_ts", "l_long", "l_val")))
    assert math.isnan(F.snapshot(t1, INST, 1, F.bars_from_micro(m0, t1), None, m0, None)["imb_l5"])


def test_business_day_of_month():
    from datetime import date
    assert F.business_day(date(2027, 1, 4)) == (1, 18)    # 1 ene festivo (viernes): el primer día hábil es el lunes 4
    assert F.business_day(date(2027, 1, 2)) == (1, 18)    # sábado: cuenta como el siguiente día hábil
    assert F.business_day(date(2026, 12, 31)) == (22, 0)  # 25-12 cerrado: 23 días laborables y 22 hábiles
    assert F.business_day(date(2026, 9, 8)) == (5, 16)    # el 7-09 (Labor Day) no cuenta


def test_v16_entries_go_to_their_own_source(tmp_path):
    """30-12: las entradas de la v16 se apuntan aparte (vivo_v16) y se etiquetan con su registro, (el tiempo dentro sale del registro)."""
    bbo, tr, lq = synth(secs=2 * 3600)
    mem = Memory(tmp_path / "brain" / "memory.sqlite")
    eng = BrainEngine(mem, None, None, strategy=Sel(), every=60)
    eng._watch = {INST, "BTC-USDT-SWAP"}
    t1 = T0 + 3600
    eng.on_rows("bbo_1s", [r for r in bbo if r[0] < t1])
    eng.on_rows("trades_1s", [r for r in tr if r[0] < t1])
    eng.on_entry(INST, -1, t1 + 0.2, src="vivo_v16", strategy="market_maker_v16")
    assert eng.counts["vivo_v16"] == 1 and eng.counts["vivo_v4"] == 0
    led = Ledger(tmp_path / "ledger.sqlite")
    led.record_round_trip(strategy="market_maker_v16", inst=INST, day="d", status="closed", entry_ts=t1 + 0.2,
                          exit_ts=t1 + 7200, net_ret=-0.40, note="short taker-stop")
    led.close()
    assert label_entries(mem, tmp_path / "ledger.sqlite") == 0  # la de la v4 no la toca
    assert label_entries(mem, tmp_path / "ledger.sqlite", strategy="market_maker_v16", src="vivo_v16") == 1
    r = mem.conn.execute("SELECT strategy, bad, big, how FROM opportunities WHERE src='vivo_v16'").fetchone()
    assert tuple(r) == ("market_maker_v16", 1, 1, "taker-stop")
