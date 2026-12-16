"""Fase 3 del cerebro: a la sombra. Opina en vivo en cada oportunidad, sin decidir nada.

- `Shadow` carga el último modelo de cada tipo de `data/brain/models/` (el más reciente por nombre) y, para cada
  oportunidad que apunta el motor en vivo, añade a sus variables la probabilidad de pérdida grande, el umbral y el
  archivo del modelo (`_p_<tipo>`, `_thr_<tipo>`, `_m_<tipo>`). Lo usa aunque el modelo no sea «válido»: la sombra es
  justo la prueba, y la predicción se hace antes de saber el resultado, así que es una prueba limpia hacia delante.
- `report()` mide, con lo ya etiquetado, si habría acertado: semana a semana, con la regla fijada el 16-12-2026
  (docs/cerebro.md §12, fase 3), antes de tener ningún dato de sombra.
"""

from __future__ import annotations

import json
import logging
import math
import time
from pathlib import Path

import numpy as np

from .model import auc, lightgbm_available, load, matrix

log = logging.getLogger(__name__)

RELOAD_SECS = 600
WEEK = 7 * 86400
# regla fijada (16-12-2026): la misma de la §7 de docs/cerebro.md, por semanas de sombra
MIN_WEEKS, MIN_AVOIDED, MAX_WINNERS_LOST = 4, 0.50, 0.40
SOURCES = ("vivo_v4", "vivo_muestra")


class Shadow:
    def __init__(self, models_dir: Path):
        self.dir = Path(models_dir)
        self.models: dict[str, tuple[str, object, float]] = {}  # tipo → (archivo, modelo, umbral)
        self.checked = 0.0
        self.sig: tuple = ()

    def _latest(self) -> dict[str, Path]:
        out: dict[str, Path] = {}
        for f in sorted(self.dir.glob("*_*.json")):
            kind = f.stem.rsplit("_", 1)[0]
            if kind == "lightgbm" and not lightgbm_available():
                continue
            out[kind] = f  # ordenados por nombre: gana la fecha más reciente
        return out

    def refresh(self, now: float | None = None) -> None:
        now = time.time() if now is None else now
        if now - self.checked < RELOAD_SECS and self.models:
            return
        self.checked = now
        latest = self._latest()
        sig = tuple((k, f.name, f.stat().st_mtime) for k, f in sorted(latest.items()))
        if sig == self.sig:
            return
        models = {}
        for kind, f in latest.items():
            try:
                meta = json.loads(f.read_text())
                models[kind] = (f.name, load(f), float(meta.get("threshold") or 0.0))
            except Exception:  # noqa: BLE001 — un modelo roto no para al resto
                log.exception("cerebro: no se pudo cargar %s", f)
        self.models, self.sig = models, sig
        if models:
            log.info("cerebro a la sombra: %s", ", ".join(f"{k} ({v[0]})" for k, v in models.items()))

    def predict(self, f: dict, now: float | None = None) -> dict:
        self.refresh(now)
        out = {}
        for kind, (name, m, thr) in self.models.items():
            try:
                p = float(m.predict(matrix([f], m.cols))[0])
            except Exception:  # noqa: BLE001
                log.exception("cerebro: fallo al predecir con %s", name)
                continue
            out[f"_p_{kind}"], out[f"_thr_{kind}"], out[f"_m_{kind}"] = round(p, 6), round(thr, 6), name
        return out


# --- medir la sombra ------------------------------------------------------------------------------------------------
def load_rows(memory, since: float = 0.0) -> list[dict]:
    q = (f"SELECT ts, inst, side, src, features, net, big FROM opportunities WHERE src IN "
         f"({','.join('?' * len(SOURCES))}) AND filled=1 AND net IS NOT NULL AND ts>=? ORDER BY ts")
    out = []
    for r in memory.conn.execute(q, (*SOURCES, since)):
        f = json.loads(r["features"])
        if any(k.startswith("_p_") for k in f):
            out.append({"ts": r["ts"], "inst": r["inst"], "src": r["src"], "net": float(r["net"]),
                        "big": int(r["big"] or 0), **{k: v for k, v in f.items() if k[:3] in ("_p_", "_th", "_m_")}})
    return out


def evaluate(rows: list[dict], kind: str) -> dict | None:
    rows = [r for r in rows if f"_p_{kind}" in r and f"_thr_{kind}" in r]
    if not rows:
        return None
    ts = np.array([r["ts"] for r in rows], dtype=float)
    net = np.array([r["net"] for r in rows])
    big = np.array([r["big"] for r in rows])
    p = np.array([r[f"_p_{kind}"] for r in rows])
    take = p < np.array([r[f"_thr_{kind}"] for r in rows])
    wins = net > 0
    week = ((ts - ts.min()) // WEEK).astype(int)
    weeks = []
    for w in range(week.max() + 1):
        k = week == w
        if k.any():
            weeks.append({"semana": w + 1, "n": int(k.sum()), "grandes": int(big[k].sum()),
                          "entra": float(take[k].mean()), "v4_sola": float(net[k].sum()),
                          "con_cerebro": float(net[k & take].sum())})
    full = int(((ts.max() - ts.min()) // WEEK))  # semanas completas
    res = {
        "n": len(rows), "grandes": int(big.sum()), "entra": float(take.mean()),
        "v4_sola": float(net.sum()), "con_cerebro": float(net[take].sum()),
        "evita": float((~take & (big == 1)).sum() / big.sum()) if big.sum() else math.nan,
        "quita": float((~take & wins).sum() / wins.sum()) if wins.sum() else math.nan,
        "auc": auc(p, big), "weeks": weeks, "full_weeks": full,
        "models": sorted({r[f"_m_{kind}"] for r in rows}),
        "by_src": {s: int(sum(1 for r in rows if r["src"] == s)) for s in SOURCES},
    }
    # calibración: lo que dice frente a lo que pasa, en 5 grupos de igual tamaño
    order = np.argsort(p)
    res["calib"] = [(float(p[g].mean()), float(big[g].mean()), len(g)) for g in np.array_split(order, 5) if len(g)]
    better = sum(1 for w in weeks if w["con_cerebro"] > w["v4_sola"])
    if full < MIN_WEEKS:
        res["verdict"] = f"⏳ {full} semanas completas de sombra (hacen falta {MIN_WEEKS})"
        res["ok"] = False
    else:
        ok = (better >= len(weeks) - 1 and res["con_cerebro"] > res["v4_sola"]
              and res["evita"] >= MIN_AVOIDED and res["quita"] <= MAX_WINNERS_LOST)
        res["ok"] = bool(ok)
        res["verdict"] = ("✅ PASA" if ok else "❌ no pasa") + f": gana en {better}/{len(weeks)} semanas"
    return res


def kinds(rows: list[dict]) -> list[str]:
    return sorted({k[3:] for r in rows for k in r if k.startswith("_p_")})


def report(memory, now: float) -> list[str]:
    rows = load_rows(memory)
    if not rows:
        return ["Cerebro a la sombra: todavía no hay oportunidades valoradas con resultado.",
                "(Se valoran desde que hay un modelo en data/brain/models/; el resultado se pone cada noche.)"]
    out = [f"Cerebro a la sombra · regla fijada el 16-12-2026: ≥ {MIN_WEEKS} semanas; gana a la v4 sola en todas "
           f"las semanas o en todas menos una, y en el total; evita ≥ {MIN_AVOIDED:.0%} de las pérdidas grandes; "
           f"quita ≤ {MAX_WINNERS_LOST:.0%} de las ganadoras."]
    for kind in kinds(rows):
        e = evaluate(rows, kind)
        if not e:
            continue
        out += ["", f"== {kind} ({', '.join(e['models'])})",
                f"  {e['n']} oportunidades con resultado ({e['by_src']['vivo_v4']} entradas reales de la v4, "
                f"{e['by_src']['vivo_muestra']} muestras) · {e['grandes']} pérdidas grandes · entraría en "
                f"{e['entra']:.0%}",
                f"  v4 sola {e['v4_sola']:+.3f} · con cerebro {e['con_cerebro']:+.3f} · evita {_p(e['evita'])} de las "
                f"grandes · quita {_p(e['quita'])} de las ganadoras · AUC {_f(e['auc'])}",
                "  semana      n  grandes  entra   v4 sola  con cerebro"]
        for w in e["weeks"]:
            out.append(f"  {w['semana']:>6} {w['n']:>6} {w['grandes']:>8} {w['entra']:>6.0%} {w['v4_sola']:>+9.3f} "
                       f"{w['con_cerebro']:>+12.3f}")
        out.append("  calibración (dice → pasa): " + " · ".join(f"{a:.1%}→{b:.1%}" for a, b, _ in e["calib"]))
        out.append(f"  → {e['verdict']}")
    out += ["", "Las sumas son de rendimientos por operación (0,01 = 1 %). Las muestras suponen la regla de la v4 con "
                "la grabadora; las entradas reales son lo que pasó de verdad."]
    return out


def summary_line(memory, now: float, since: float) -> str | None:
    """Una línea para el resumen diario: lo valorado en el periodo que ya tiene resultado."""
    rows = load_rows(memory, since)
    ks = kinds(rows)
    if not ks:
        return None
    kind = "lightgbm" if "lightgbm" in ks else ks[0]
    e = evaluate(rows, kind)
    if not e:
        return None
    nb = e["grandes"]
    avoided = round(e["evita"] * nb) if nb else 0
    return (f"🧠 Cerebro a la sombra ({kind}, últimos 7 días): {e['n']} oportunidades con resultado · habría evitado {avoided} de "
            f"{nb} pérdidas grandes y {_p(e['quita'])} de las ganadoras · v4 sola {e['v4_sola']:+.3f}, con cerebro "
            f"{e['con_cerebro']:+.3f}")


def _p(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.0%}"


def _f(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.2f}"
