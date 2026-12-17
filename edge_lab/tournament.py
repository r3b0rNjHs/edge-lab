"""El torneo (docs/autonomia.md §4): decide cada noche, con reglas fijas, qué variantes del genoma se retiran y
cuáles ganan. Nadie lo decide a la vista de los resultados.

Reglas fijadas el 17-12-2026, antes de que exista ninguna variante:
1. Freno: una variante detenida por su freno (la cuenta cae un 20 %) se retira.
2. Periodo mínimo: no se juzga antes de MIN_DAYS días y MIN_TRIPS operaciones cerradas (las del marcador).
3. Retiro: pasado el periodo mínimo, si su cuenta rinde menos que la de su base en todo el periodo o en alguna de
   sus dos mitades, se retira.
4. Victoria: si rinde más que su base en todo el periodo y en las dos mitades Y la diferencia por operación es clara
   teniendo en cuenta cuántas variantes se han probado en la familia: t de Welch ≥ 2 + 0,5·log2(N), con N variantes
   probadas (N = 1 → 2; N = 4 → 3; N = 16 → 4). Así, cuantas más se prueben, más claro tiene que ganar la elegida.
5. Plazo: si a los MAX_DAYS días no ha ganado, se retira («sin ventaja clara»).
Una ganadora sigue en papel y pasa a ser candidata del director, que exige además las reglas de éxito de su familia.
Una retirada deja de abrir operaciones (cierra lo que tenga) y su plaza queda libre.
"""

from __future__ import annotations

import math
from statistics import mean, variance

from .compare import _trips
from .genome import name_of
from .scoreboard import MIN_DAYS, MIN_TRIPS, _verdict

MAX_DAYS = 60


def welch_t(a: list[float], b: list[float]) -> float | None:
    if len(a) < 2 or len(b) < 2:
        return None
    va, vb = variance(a) / len(a), variance(b) / len(b)
    if va + vb <= 0:
        return None
    return (mean(a) - mean(b)) / math.sqrt(va + vb)


def t_needed(n_tested: int) -> float:
    return 2 + 0.5 * math.log2(max(1, n_tested))


def judge(ledger, v: dict, halted: bool, n_tested: int, now: float) -> tuple[str, str, dict]:
    """(estado, motivo, detalle) de una variante viva."""
    name = name_of(v["id"])
    if halted:
        return "retirada", "saltó su freno (la cuenta cayó un 20 %)", {}
    d = _verdict(ledger, name, v["base"], now)
    if d.get("stage") != "papel" or "since" not in d:
        return "viva", d.get("verdict", "sin datos"), d
    a = d["since"]
    mine = [t["net_ret"] for t in _trips(ledger, name) if t["exit_ts"] >= a]
    base = [t["net_ret"] for t in _trips(ledger, v["base"]) if t["exit_ts"] >= a]
    t = welch_t(mine, base)
    need = t_needed(n_tested)
    d.update(t=t, t_needed=need)
    verdict = d["verdict"]
    if verdict.startswith("❌"):
        return "retirada", "va peor que su base en todo el periodo o en alguna mitad", d
    if verdict.startswith("✅"):
        if t is not None and t >= need:
            return "ganadora", f"gana a su base en todo y en las dos mitades (t = {t:.1f} ≥ {need:.1f})", d
        if d["days"] >= MAX_DAYS:
            return "retirada", f"sin ventaja clara en {MAX_DAYS} días (t = {t or 0:.1f} < {need:.1f})", d
        return "viva", f"va mejor, pero aún sin ventaja clara (t = {t or 0:.1f} de {need:.1f})", d
    if d["days"] >= MAX_DAYS:
        return "retirada", f"sin ventaja clara en {MAX_DAYS} días", d
    return "viva", verdict, d


def run(ledger, known: dict, halted: dict, now: float) -> list[str]:
    """Juzga las variantes vivas y actualiza `known` (estado y motivo). Devuelve los cambios, para avisar."""
    changes = []
    for fam in {v["familia"] for v in known.values()}:
        n = sum(1 for v in known.values() if v["familia"] == fam)
        for v in [x for x in known.values() if x["familia"] == fam and x.get("status") == "viva"]:
            st, why, d = judge(ledger, v, halted.get(v["id"], False), n, now)
            v["why"] = why
            v["judged_ts"] = now
            v["detail"] = {k: d[k] for k in ("days", "trips", "parts", "t", "t_needed") if k in d}
            if st != "viva":
                v["status"] = st
                v["status_ts"] = now
                changes.append(f"{v['id']} → {st}: {why}")
    return changes


def MIN_RULE() -> str:  # noqa: N802 — texto para el panel
    return (f"Se juzga tras ≥ {MIN_DAYS} días y ≥ {MIN_TRIPS} operaciones. Se retira si va peor que su base en todo el "
            f"periodo o en alguna mitad, si salta su freno o si a los {MAX_DAYS} días no ha ganado. Gana si va mejor "
            "en todo y en las dos mitades con t ≥ 2 + 0,5·log2(variantes probadas).")
