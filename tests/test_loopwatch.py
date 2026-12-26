import sys
import threading

from edge_lab.ledger import Ledger
from edge_lab.loopwatch import BLOCK_S, LoopWatch, culprit, summary


def test_culprit_skips_tests_and_libraries():
    # desde un test no hay funciones del laboratorio en la pila (los tests no cuentan)
    assert culprit(sys._getframe()) == "fuera del laboratorio (librerías o E/S)"
    # desde dentro del laboratorio sí: summary() llama a sorted(); simulamos con una función del módulo
    from edge_lab import loopwatch
    assert loopwatch.culprit.__module__ == "edge_lab.loopwatch"


def test_block_counted_once_with_duration_and_culprit(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    w = LoopWatch(led, main_thread_id=threading.get_ident())
    w.last_beat = 100.0
    w.check(100.2)                      # aún no es atasco
    assert w.stats["n"] == 0 and w._cur is None
    w.check(100.0 + BLOCK_S + 0.3)      # atasco: se guarda quién estaba en marcha
    w.check(100.0 + BLOCK_S + 0.6)      # sigue: no se cuenta dos veces
    assert w._cur is not None
    w.last_beat = 101.5                 # el bucle vuelve a apuntar
    w.check(101.55)
    assert w.stats["n"] == 1 and abs(w.stats["max"] - 1.5) < 1e-9 and len(w.stats["culprits"]) == 1
    w.save()
    st = led.kv_get("loop.blocks")
    lines = summary(st, st["since"] + 3600)
    assert "1 en 1.0 h" in lines[0] and len(lines) == 3
    assert "arranque" in lines[1] and st["warmup"]["n"] == 1   # nada más arrancar: cuenta también como arranque
    assert summary(None, 0) == []


def test_ledger_has_indexes_for_strategy_queries(tmp_path):
    """23-12: sin índice por estrategia, el panel recorría fills y round_trips enteras ~60 veces cada 15 s."""
    led = Ledger(tmp_path / "l.sqlite")
    names = {r[0] for r in led.conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"fills_idx", "trips_idx", "trips_inst_idx"} <= names
    plan = " ".join(str(tuple(r)) for r in led.conn.execute(
        "EXPLAIN QUERY PLAN SELECT side, qty, px FROM fills WHERE strategy=? AND inst=? ORDER BY id", ("a", "b")))
    assert "fills_idx" in plan


def test_shadow_rows_reads_only_recent_after_first_time(monkeypatch):
    from edge_lab import lab_view
    from edge_lab.brain import shadow
    calls = []

    def fake(mem, since=0.0):
        calls.append(since)
        return [{"ts": t} for t in (10.0, 200_000.0) if t >= since]

    monkeypatch.setattr(shadow, "load_rows", fake)
    lab_view._SHADOW.clear()
    now = 200_100.0
    first = lab_view.shadow_rows(None, "db", now)
    again = lab_view.shadow_rows(None, "db", now + 300)
    assert [r["ts"] for r in first] == [r["ts"] for r in again] == [10.0, 200_000.0]
    assert calls == [0.0, now - 86400, now - 86400]  # tras la primera vez, solo lo reciente


def test_equity_series_cache_reads_only_new_rows(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    for t in (1.0, 2.0, 3.0):
        led.record_equity("a", t, 100 + t, 0, 0)
    assert led.equity_series("a") == [(1.0, 101.0), (2.0, 102.0), (3.0, 103.0)]
    led.record_equity("a", 4.0, 104.0, 0, 0)
    led.conn.execute("INSERT INTO equity VALUES (5.0, 'a', 105.0, 0, 0)")  # también lo que se escribe por fuera
    assert [t for t, _ in led.equity_series("a")] == [1.0, 2.0, 3.0, 4.0, 5.0]
    assert led.equity_series("a", since=3.0) == [(3.0, 103.0), (4.0, 104.0), (5.0, 105.0)]
    assert led.equity_series("b") == [] and led.equity_series("b", since=9) == []
    led.conn.execute("DELETE FROM equity WHERE strategy='a' AND equity < 103")
    led.forget_equity("a")
    assert [t for t, _ in led.equity_series("a")] == [3.0, 4.0, 5.0]


def test_round_trips_cache_reads_only_new_rows(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    def rt(k):
        led.record_round_trip(strategy="a", inst="X", day="d", status="closed", entry_ts=k, exit_ts=k + 1, entry_px=1.0,
                              exit_px=1.0, qty=1.0, gross_ret=0.0, net_ret=k / 100, fees=0.0, ideal_ret=0.0, note="")
    rt(1); rt(2)
    assert [t["entry_ts"] for t in led.round_trips("a")] == [2, 1]
    rt(3)
    got = led.round_trips("a")
    assert [t["entry_ts"] for t in got] == [3, 2, 1]
    assert [t["entry_ts"] for t in led.round_trips("a", 2)] == [3, 2]
    got[0]["net_ret"] = 99  # una copia: no toca la caché
    assert led.round_trips("a")[0]["net_ret"] == 0.03
    assert led.round_trips("b") == []


def test_fee_total_and_open_cost_follow_new_fills(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    assert led.fee_total("a") == 0.0 and led.open_cost("a", "X") == (0.0, 0.0)
    led.record_fill("a", "X", "buy", 1.0, 10.0, 0.1, "maker", 1.0)
    assert led.fee_total("a") == 0.1 and led.open_cost("a", "X") == (1.0, 10.0)
    led.record_fill("a", "X", "buy", 1.0, 20.0, 0.2, "maker", 2.0)
    led.record_fill("b", "X", "buy", 5.0, 1.0, 9.0, "maker", 2.0)
    assert abs(led.fee_total("a") - 0.3) < 1e-12 and led.open_cost("a", "X") == (2.0, 15.0)
    led.record_fill("a", "X", "sell", 2.0, 30.0, 0.0, "maker", 3.0)
    assert led.open_cost("a", "X") == (0.0, 0.0) and led.fee_total("b") == 9.0


def test_gc_callback_counts_full_collections():
    w = LoopWatch()
    w._gc_cb("start", {"generation": 1})
    w._gc_cb("stop", {"generation": 1})
    assert w.stats["gc"]["n"] == 0
    w._gc_cb("start", {"generation": 2})
    w._gc_cb("stop", {"generation": 2})
    assert w.stats["gc"]["n"] == 1 and w.stats["gc"]["slow"] == 0
    st = dict(w.stats, n=1, secs=1.0, max=1.0, culprits={"x": [1, 1.0]})
    assert any("recolector" in line for line in summary(st, st["since"] + 3600))
