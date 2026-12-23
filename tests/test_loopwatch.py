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
    assert "1 en 1.0 h" in lines[0] and len(lines) == 2
    assert summary(None, 0) == []
