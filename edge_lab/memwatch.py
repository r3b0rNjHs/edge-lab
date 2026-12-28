"""Medidor de memoria (28-12-2026): ¿qué crece dentro del proceso?

El 28-12 el bot pasó de 230 a 400 MB en unas horas y PM2 lo reinició dos veces. Casi todo era memoria propia de Python
(«Anonymous» en /proc/…/smaps_rollup), no librerías ni la base de datos. Para encontrar qué crece, cada 30 min:
- la memoria del proceso (VmRSS);
- el tamaño (len) de las listas, diccionarios, conjuntos, colas y arrays que cuelgan de la aplicación (dos niveles: `app.x` y
  `app.x.y`, y dentro de un dict, `app.x.y[clave]`) y de las cachés de módulo conocidas;
- cada 2 h, cuántos objetos hay de cada tipo (gc.get_objects: ~0,5 s de bucle parado, por eso no más a menudo).
Se guarda en kv `loop.mem` (lo enseña `lectura.json`): la primera foto y la última, para ver qué ha crecido.
"""

from __future__ import annotations

import asyncio
import gc
import sys
import time
from array import array
from collections import Counter, deque

KEY = "loop.mem"
EVERY = 900
TYPES_EVERY = 7200
MIN_LEN = 200
TOP = 25
CONTAINERS = (dict, list, set, deque, array, tuple)


def rss_mb() -> float:
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


class _MallInfo2(__import__("ctypes").Structure):
    _fields_ = [(n, __import__("ctypes").c_size_t) for n in
                ("arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks", "fsmblks", "uordblks", "fordblks", "keepcost")]


def alloc() -> dict:
    """De qué está hecha la memoria (28-12, tras MALLOC_ARENA_MAX=2 seguía creciendo igual):
    usada = lo que el programa tiene pedido a malloc; libre = huecos que malloc guarda sin devolver (fragmentación);
    mmap = bloques grandes aparte; py = bloques vivos de Python; hilos = hilos del proceso."""
    out: dict = {"py_blocks": sys.getallocatedblocks()}
    try:
        import ctypes
        libc = ctypes.CDLL("libc.so.6")
        libc.mallinfo2.restype = _MallInfo2
        m = libc.mallinfo2()
        out.update(used_mb=round(m.uordblks / 2**20, 1), free_mb=round(m.fordblks / 2**20, 1),
                   mmap_mb=round(m.hblkhd / 2**20, 1), arena_mb=round(m.arena / 2**20, 1))
    except Exception:  # noqa: BLE001 — sin glibc no hay desglose
        pass
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("Threads:"):
                    out["threads"] = int(line.split()[1])
    except OSError:
        pass
    return out


def _attrs(o) -> dict:
    d = getattr(o, "__dict__", None)
    return d if isinstance(d, dict) else {}


def sizes(root, name: str = "app", extra: dict | None = None) -> dict[str, int]:
    """{ruta: len} de los contenedores con ≥ MIN_LEN elementos, hasta dos niveles de objetos y uno de claves."""
    out: dict[str, int] = {}
    seen: set[int] = set()

    def visit(o, path: str, depth: int) -> None:
        if id(o) in seen:
            return
        seen.add(id(o))
        if isinstance(o, CONTAINERS):
            n = len(o)
            if n >= MIN_LEN:
                out[path] = n
            if isinstance(o, dict) and depth > 0:
                for k, v in list(o.items())[:2000]:
                    if isinstance(v, CONTAINERS) and len(v) >= MIN_LEN:
                        out[f"{path}[{str(k)[:30]}]"] = len(v)
                    elif isinstance(v, dict):
                        tot = sum(len(x) for x in v.values() if isinstance(x, CONTAINERS))
                        if tot >= MIN_LEN:
                            out[f"{path}[{str(k)[:30]}]*"] = tot
            return
        if depth <= 0:
            return
        for k, v in list(_attrs(o).items()):
            if isinstance(v, (str, bytes, int, float, bool)) or v is None:
                continue
            visit(v, f"{path}.{k}", depth - 1)

    visit(root, name, 3)
    for k, v in (extra or {}).items():
        visit(v, k, 1)
    return out


def type_counts(top: int = 15) -> dict[str, int]:
    c = Counter(type(o).__name__ for o in gc.get_objects())
    return dict(c.most_common(top))


def module_caches() -> dict:
    out = {}
    for mod, attr in (("edge_lab.lab_view", "_SHADOW"),):
        m = sys.modules.get(mod)
        if m is not None and hasattr(m, attr):
            out[f"{mod.split('.')[-1]}.{attr}"] = getattr(m, attr)
    return out


def snapshot(root, now: float, with_types: bool) -> dict:
    s = sizes(root, extra=module_caches())
    top = dict(sorted(s.items(), key=lambda x: -x[1])[:TOP])
    snap = {"ts": now, "rss": round(rss_mb(), 1), "alloc": alloc(), "sizes": top}
    if with_types:
        snap["types"] = type_counts()
    return snap


def merge(prev: dict | None, snap: dict) -> dict:
    """Guarda la primera foto y la última, y la serie de memoria (48 puntos = 1 día)."""
    if not prev or not prev.get("first"):
        prev = {"first": snap, "series": []}
    prev["last"] = snap
    if "types" in snap:
        prev.setdefault("types_first", snap["types"])
        prev["types_last"] = snap["types"]
    a = snap.get("alloc", {})
    point = [round(snap["ts"]), snap["rss"], a.get("used_mb"), a.get("free_mb"), a.get("mmap_mb"), a.get("py_blocks"), a.get("threads")]
    prev["series"] = (prev.get("series", []) + [point])[-48:]
    grew = {k: v - prev["first"]["sizes"].get(k, 0) for k, v in snap["sizes"].items()}
    prev["grew"] = dict(sorted(((k, d) for k, d in grew.items() if d > 0), key=lambda x: -x[1])[:15])
    return prev


TRIM_EVERY = 300


def trim() -> float:
    """Devuelve al sistema los huecos libres que malloc se guarda (28-12: crecían de 28 a 78 MB en 30 min con la memoria
    usada quieta en ~59 MB). Devuelve los MB que bajó la memoria del proceso."""
    try:
        import ctypes
        before = rss_mb()
        ctypes.CDLL("libc.so.6").malloc_trim(0)
        return round(before - rss_mb(), 1)
    except Exception:  # noqa: BLE001
        return 0.0


class MemWatch:
    def __init__(self, ledger, root):
        self.ledger, self.root = ledger, root
        self.state: dict | None = None  # se empieza de cero en cada arranque: lo que importa es lo que crece desde ahí
        self._types_ts = 0.0

    async def trim_loop(self) -> None:
        self.trimmed = [0, 0.0]  # veces y MB devueltos
        while True:
            await asyncio.sleep(TRIM_EVERY)
            self.trimmed[0] += 1
            self.trimmed[1] = round(self.trimmed[1] + trim(), 1)

    async def run(self) -> None:
        asyncio.ensure_future(self.trim_loop())
        await asyncio.sleep(600)  # tras el arranque
        while True:
            now = time.time()
            try:
                with_types = now - self._types_ts >= TYPES_EVERY
                if with_types:
                    self._types_ts = now
                self.state = merge(self.state, snapshot(self.root, now, with_types))
                self.state["trim"] = list(getattr(self, "trimmed", [0, 0.0]))
                self.ledger.kv_set(KEY, self.state)
            except Exception:  # noqa: BLE001 — medir nunca debe tumbar el laboratorio
                pass
            await asyncio.sleep(EVERY)
