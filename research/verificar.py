"""Verificador fijo: intenta romper una comparación del simulador ANTES de contarla (CLAUDE.md, «Antes de contar un resultado»).

  python research/verificar.py BASE:pkl1,pkl2,... VARIANTE:pkl1,pkl2,...

Los pickles son salidas de `research/mm_dinamica/fase_b.py sim` (nombre, {fase: operaciones}, _, {fase: capital final}), un archivo por
tramo y en el MISMO orden para la base y la variante. Siempre hace las mismas pruebas, con los mismos umbrales, sea cual sea el resultado:

1. Diferencia de capital final por tramo y por fase. ¿En cuántos de los tramos gana la variante?
2. Ruido: ¿se repite la diferencia tramo a tramo? (t de las diferencias por tramo; los tramos son periodos distintos, las fases no).
   Con |t| < 2 es un EMPATE, no un «no pasa».
3. Dependencia de una moneda: se quita la moneda que más aporta a la diferencia. Si el signo cambia, la diferencia es de esa moneda.
4. Dependencia de un día: lo mismo con el día que más aporta.
5. Cuántas operaciones cambian (y cuántas cierran con pérdida): con menos de ~30 no se distingue nada del azar.
6. Fiabilidad por días: t, peor día y caída máxima de las dos.
7. Diferencia día a día (unos 200 días): GANA/PIERDE si |t| ≥ 2 por tramos, o |t| ≥ 3 día a día con el mismo sentido en casi todos los tramos.

Termina con un veredicto (GANA / EMPATA / PIERDE) y las frases del escéptico, para copiarlas tal cual en RESULTS.
"""
from __future__ import annotations

import collections
import math
import pickle
import sys

import numpy as np

MIN_EVENTS = 30
REL_T, REL_DD = 0.2, 0.2  # diferencias de t o de caída menores que esto no cuentan como «a favor» ni «en contra»


def load(spec: str):
    name, files = spec.split(":", 1)
    tramos = []
    for f in files.split(","):
        _, out, _, eq = pickle.load(open(f, "rb"))
        tramos.append({"out": out, "eq": eq if isinstance(eq, dict) else {}})
    return name, tramos


def daily(tramos) -> dict[int, float]:
    day = collections.defaultdict(float)
    for tr in tramos:
        nph = len(tr["out"])
        for trips in tr["out"].values():
            for t in trips:
                day[int(t[0] // 86400)] += t[5] / nph
    return day


def stats(day: dict[int, float]) -> dict:
    d0, d1 = min(day), max(day)
    x = np.array([day.get(k, 0.0) for k in range(d0, d1 + 1)])
    sd = x.std(ddof=1)
    eq = np.cumsum(x)
    dd = float((eq - np.maximum.accumulate(np.concatenate([[0], eq]))[1:]).min())
    return {"t": x.mean() / (sd / math.sqrt(len(x))) if sd > 0 else float("nan"), "worst": float(x.min()), "dd": dd}


def finals(tr) -> dict:
    return {ph: v - 100.0 for ph, v in tr["eq"].items()}


def by_key(tramos, key) -> dict:
    out = collections.defaultdict(float)
    for tr in tramos:
        nph = len(tr["out"])
        for trips in tr["out"].values():
            for t in trips:
                out[key(t)] += t[5] / nph
    return out


def trip_set(tramos) -> set:
    return {(round(float(t[0]), 1), t[4], t[3]) for tr in tramos for trips in tr["out"].values() for t in trips}


def main(a: str, b: str) -> None:
    na, A = load(a)
    nb, B = load(b)
    assert len(A) == len(B), "la base y la variante deben tener los mismos tramos"
    lines, skeptic = [], []

    # 1. por tramo y por fase
    diffs, phase_diffs, base_phase = [], [], []
    for i, (ta, tb) in enumerate(zip(A, B)):
        fa, fb = finals(ta), finals(tb)
        common = sorted(set(fa) & set(fb))
        if not common:
            continue
        da = np.mean([fa[p] for p in common])
        db = np.mean([fb[p] for p in common])
        diffs.append(db - da)
        phase_diffs += [fb[p] - fa[p] for p in common]
        base_phase.append(np.std([fa[p] for p in common], ddof=1) if len(common) > 1 else 0.0)
        lines.append(f"  tramo {i + 1}: {na} {da:+.2f} · {nb} {db:+.2f} · diferencia {db - da:+.2f} "
                     f"(fases: {' '.join(f'{fb[p] - fa[p]:+.1f}' for p in common)})")
    total = float(sum(diffs))
    wins = sum(d > 0 for d in diffs)
    lines.insert(0, f"1. Capital final: diferencia total {total:+.2f} $; la variante gana en {wins} de {len(diffs)} tramos, "
                    f"y en {sum(d > 0 for d in phase_diffs)} de {len(phase_diffs)} fases")

    # 2. ruido: los tramos son periodos distintos (muestras independientes); las fases, los mismos días con otro arranque
    if len(diffs) > 1 and np.std(diffs, ddof=1) > 0:
        t_tr = float(np.mean(diffs) / (np.std(diffs, ddof=1) / math.sqrt(len(diffs))))
    else:
        t_tr = float("nan")
    noise = float(np.std(diffs, ddof=1) * math.sqrt(len(diffs))) if len(diffs) > 1 else 0.0
    lines.append(f"2. Ruido: la diferencia cambia de un tramo a otro ±{np.std(diffs, ddof=1) if len(diffs) > 1 else 0:.2f} $; "
                 f"t de la diferencia por tramos {t_tr:+.2f} (con {len(diffs)} tramos, hace falta ≥ 2 para no ser empate)")
    # 3 y 4. una moneda, un día
    for label, key in (("moneda", lambda t: t[4]), ("día", lambda t: int(t[0] // 86400))):
        art = "la" if label == "moneda" else "el"
        ka, kb = by_key(A, key), by_key(B, key)
        dk = {k: kb.get(k, 0.0) - ka.get(k, 0.0) for k in set(ka) | set(kb)}
        top = max(dk, key=lambda k: dk[k] * (1 if total >= 0 else -1))
        rest = sum(dk.values()) - dk[top]
        name = top if label == "moneda" else f"{np.datetime64(int(top), 'D')}"
        flips = (rest > 0) != (sum(dk.values()) > 0)
        lines.append(f"{3 if label == 'moneda' else 4}. Sin {art} {label} que más aporta ({name}, {dk[top]:+.2f} $): queda {rest:+.2f} $ "
                     f"en operaciones cerradas" + (" → CAMBIA DE SIGNO" if flips else " → mismo signo"))
        if flips:
            skeptic.append(f"la diferencia depende de {'una sola moneda' if label == 'moneda' else 'un solo día'} ({name})")

    # 5. operaciones distintas
    sa, sb = trip_set(A), trip_set(B)
    only_a, only_b = len(sa - sb), len(sb - sa)
    lost = lambda T, S: sum(1 for tr in T for trips in tr["out"].values() for t in trips  # noqa: E731
                            if (round(float(t[0]), 1), t[4], t[3]) in S and t[5] < 0)
    la, lb = lost(A, sa - sb), lost(B, sb - sa)
    lines.append(f"5. Operaciones distintas: {only_a} solo en {na} ({la} con pérdida) y {only_b} solo en {nb} ({lb} con pérdida)")
    if only_a + only_b < MIN_EVENTS:
        skeptic.append(f"solo cambian {only_a + only_b} operaciones: con menos de {MIN_EVENTS} no se distingue del azar")
    if 0 < la + lb < MIN_EVENTS:
        skeptic.append(f"la diferencia viene de {la + lb} operaciones con pérdida (los golpes): muy pocas para fiarse")

    # 6. fiabilidad
    s_a, s_b = stats(daily(A)), stats(daily(B))
    lines.append(f"6. Por días: t {s_a['t']:.2f} → {s_b['t']:.2f} · peor día {s_a['worst']:+.2f} → {s_b['worst']:+.2f} · "
                 f"caída {s_a['dd']:+.2f} → {s_b['dd']:+.2f}")

    # diferencia día a día (unos 200 días): segunda vista del ruido, más fina que 4 tramos
    da_, db_ = daily(A), daily(B)
    ks = range(min(set(da_) | set(db_)), max(set(da_) | set(db_)) + 1)
    dd_ = np.array([db_.get(k, 0.0) - da_.get(k, 0.0) for k in ks])
    t_day = float(dd_.mean() / (dd_.std(ddof=1) / math.sqrt(len(dd_)))) if dd_.std() > 0 else 0.0
    lines.append(f"7. Diferencia día a día: {len(dd_)} días, t {t_day:+.2f} (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)")

    dt, ddd = s_b["t"] - s_a["t"], s_b["dd"] - s_a["dd"]  # ddd > 0 = la caída de la variante es menor
    better_rel = dt > REL_T and ddd > -REL_DD
    worse_rel = dt < -REL_T and ddd < REL_DD
    same_way = max(wins, len(diffs) - wins) >= len(diffs) - 1
    clear = abs(t_tr) >= 2 or (abs(t_day) >= 3 and same_way and (t_day > 0) == (total > 0))
    if only_a + only_b < MIN_EVENTS and abs(total) < 0.5:
        verdict = "SIN EFECTO (casi no cambia ninguna operación)"
    elif not clear:
        verdict = "EMPATA" + (" (a favor de la fiabilidad)" if better_rel else " (en contra de la fiabilidad)" if worse_rel else "")
        skeptic.append(f"la diferencia no se repite con claridad (t por tramos {t_tr:+.2f}, día a día {t_day:+.2f})")
    else:
        verdict = "GANA" if total > 0 else "PIERDE"
        if (total > 0 and worse_rel) or (total < 0 and better_rel):
            verdict += " en $, pero al revés en fiabilidad"
    print(f"Verificador: {nb} frente a {na}\n" + "\n".join(lines))
    print(f"\nVEREDICTO: {verdict}")
    print("Escéptico: " + ("; ".join(skeptic) if skeptic else "ninguna objeción de las pruebas fijas") + ".")
    if verdict.startswith("SIN EFECTO"):
        print("A papel: no (no hace nada distinto: en papel no daría ningún dato).")
    elif verdict.startswith("EMPATA"):
        print("A papel: sí (los empates van a papel, decisión del usuario, 27-12)." if not worse_rel else
              "A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
