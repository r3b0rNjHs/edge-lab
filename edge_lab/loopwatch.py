"""Vigilante de atascos del bucle (23-12-2026).

El laboratorio es un solo proceso asyncio: si una función tarda (cálculo pesado, escritura grande, lectura sin await),
todo lo demás espera y los datos de todos los exchanges llegan tarde a la vez. El 23-12 se vio que en calma los cuatro
exchanges tenían un p95 de retraso de 0,7-1,5 s aunque la red de Kraken y Bitvavo responde en 24-39 ms: apunta a atascos.

Cómo mide, sin coste apreciable:
- una tarea asyncio apunta la hora cada 0,1 s (`beat`);
- un hilo aparte mira cada 0,1 s: si el bucle lleva > BLOCK_S sin apuntar, copia la pila del hilo principal y se queda
  con las funciones del propio laboratorio (edge_lab/ y research/) que están en ella: esa es la culpable;
- cada atasco cuenta una vez, con su duración. Los totales se guardan en kv `loop.blocks` cada minuto:
  {"since", "n", "secs", "max", "culprits": {función: [veces, segundos]}}.
"""

from __future__ import annotations

import asyncio
import gc
import os
import sys
import threading
import time
import traceback
from collections import defaultdict

BLOCK_S = 0.5
WARMUP_S = 600  # los primeros 10 min tras arrancar: se cuentan también aparte
TICK = 0.1
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWN = (os.path.join(ROOT, "edge_lab") + os.sep, os.path.join(ROOT, "research") + os.sep)


def culprit(frame) -> str:
    """Las funciones del laboratorio en la pila (de la más interna a la externa), p. ej. «dashboard._state ← app.dashboard_loop»."""
    names = []
    for fs in reversed(traceback.extract_stack(frame)):
        if fs.filename.startswith("<"):  # «<frozen runpy>» y parecidos: no son archivos
            continue
        path = os.path.abspath(fs.filename)
        if path.startswith(OWN):
            mod = os.path.splitext(os.path.relpath(path, ROOT))[0].replace(os.sep, ".").removeprefix("edge_lab.")
            names.append(f"{mod}.{fs.name}")
        if len(names) == 2:
            break
    return " ← ".join(names) if names else "fuera del laboratorio (librerías o E/S)"


class LoopWatch:
    def __init__(self, ledger=None, main_thread_id: int | None = None):
        self.ledger = ledger
        self.main_id = main_thread_id or threading.main_thread().ident
        self.last_beat = time.monotonic()
        self.stats = {"since": time.time(), "n": 0, "secs": 0.0, "max": 0.0, "culprits": {}}
        self._cur: dict | None = None  # atasco en curso: {"start", "who"}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._gc_t0 = 0.0
        self.stats["gc"] = {"n": 0, "secs": 0.0, "max": 0.0, "slow": 0}  # recogidas completas (generación 2) del recolector

    def _gc_cb(self, phase: str, info: dict) -> None:
        """Mide las recogidas de la generación 2: con muchos objetos en memoria pueden parar el bucle más de 0,5 s."""
        if info.get("generation") != 2:
            return
        if phase == "start":
            self._gc_t0 = time.perf_counter()
            return
        dur = time.perf_counter() - self._gc_t0
        g = self.stats["gc"]
        g["n"] += 1
        g["secs"] = round(g["secs"] + dur, 3)
        g["max"] = round(max(g["max"], dur), 3)
        g["slow"] += dur > BLOCK_S

    # --- hilo vigilante ---
    def check(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        stuck = now - self.last_beat
        with self._lock:
            if stuck > BLOCK_S and self._cur is None:
                frame = sys._current_frames().get(self.main_id)
                self._cur = {"start": self.last_beat, "who": culprit(frame) if frame is not None else "?"}
            elif stuck <= BLOCK_S and self._cur is not None:
                self._close(self.last_beat)

    def _close(self, end: float) -> None:
        dur = max(0.0, end - self._cur["start"])
        st = self.stats
        st["n"] += 1
        st["secs"] = round(st["secs"] + dur, 2)
        st["max"] = round(max(st["max"], dur), 2)
        if time.time() - st["since"] < WARMUP_S:  # 26-12: el arranque (cachés y disco en frío) aparte
            w = st.setdefault("warmup", {"n": 0, "secs": 0.0})
            w["n"] += 1
            w["secs"] = round(w["secs"] + dur, 2)
        c = st["culprits"].setdefault(self._cur["who"], [0, 0.0])
        c[0] += 1
        c[1] = round(c[1] + dur, 2)
        self._cur = None

    def _thread(self) -> None:
        while not self._stop.wait(TICK):
            try:
                self.check()
            except Exception:  # noqa: BLE001 — el vigilante nunca debe tumbar nada
                pass

    # --- bucle asyncio ---
    async def run(self) -> None:
        threading.Thread(target=self._thread, name="loopwatch", daemon=True).start()
        if self._gc_cb not in gc.callbacks:
            gc.callbacks.append(self._gc_cb)
        n = 0
        try:
            while True:
                self.last_beat = time.monotonic()
                await asyncio.sleep(TICK)
                n += 1
                if n % 600 == 0 and self.ledger is not None:  # cada minuto
                    self.save()
        finally:
            self._stop.set()

    def save(self) -> None:
        with self._lock:
            st = dict(self.stats)
            st["gc"] = dict(self.stats["gc"])
            if "warmup" in self.stats:
                st["warmup"] = dict(self.stats["warmup"])
            # solo las 15 culpables con más segundos, para que la clave no crezca sin fin
            st["culprits"] = dict(sorted(self.stats["culprits"].items(), key=lambda kv: -kv[1][1])[:15])
            self.stats["culprits"] = dict(st["culprits"])
        self.ledger.kv_set("loop.blocks", st)


def summary(st: dict | None, now: float) -> list[str]:
    """Para el vigilante y la consola: cuántos atascos y quién los provoca."""
    if not st or not st.get("n"):
        return []
    hours = max((now - st["since"]) / 3600, 1e-9)
    top = sorted(st["culprits"].items(), key=lambda kv: -kv[1][1])[:5]
    out = [f"Atascos del bucle (> {BLOCK_S:.1f} s): {st['n']} en {hours:.1f} h · {st['secs']:.0f} s en total · "
           f"el peor {st['max']:.1f} s"]
    w = st.get("warmup")
    if w and w.get("n"):
        rest_h = max(hours - WARMUP_S / 3600, 1e-9)
        out.append(f"  de ellos en el arranque (primeros {WARMUP_S // 60} min): {w['n']} atascos, {w['secs']:.0f} s · "
                   f"después: {(st['secs'] - w['secs']) / rest_h:.0f} s por hora")
    out += [f"  {who}: {n} veces, {secs:.0f} s" for who, (n, secs) in top]
    g = st.get("gc")
    if g and g.get("n"):
        out.append(f"  recolector de memoria (generación 2): {g['n']} veces, {g['secs']:.0f} s, la peor {g['max']:.2f} s, "
                   f"{g['slow']} de más de {BLOCK_S:.1f} s")
    return out
