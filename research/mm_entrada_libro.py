"""¿Se ve venir la mala entrada de la micro ANTES de entrar? (usuario, 02-01-2027; idea mm-entrada-libro, regla fijada antes).

Para cada entrada de las micros de X-Perps (la que abre posición desde cero), las variables del libro y de las operaciones de
antes de entrar (edge_lab/brain/features.py, el único código de variables; con el signo de la posición: + = a favor) y cuánto se
movió el precio medio a los 60 s (m60, pb, con signo). ¿Alguna variable separa las entradas que van en contra? Solo lee el
ledger y la grabadora del VPS.

    python research/mm_entrada_libro.py [--datos ~/edge-lab/data] [--desde 2026-12-29T00:00] [--estrategias a,b] SALIDA
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from edge_lab.brain.data import load_micro  # noqa: E402
from edge_lab.brain.features import micro_features, signed  # noqa: E402
from mm_real_seleccion import entries, moves  # noqa: E402

DEF_STRATS = ("market_maker_v16_xp_real,market_maker_v16_xp_espejo,market_maker_v16_xp,market_maker_v16_xp6,market_maker_v23_xp,"
              "market_maker_v16_xp_lado,market_maker_v16_xp_btc,market_maker_v16_xp_propio,market_maker_v16_xp_corte")
FEATS = ["spread_bp", "imb_l1", "imb_l5", "imb_l5_60", "ofi_10", "ofi_60", "flow_10", "flow_60", "ret_60", "ret_300", "vol_60",
         "vol_300", "jump_300", "rush_10", "vsurge_60", "liq_against_300"]
T_ALL, T_HALF, GAP_BP, MIN_N = 3.0, 1.5, 10.0, 100  # la regla de la idea mm-entrada-libro


def _rank(x: np.ndarray) -> np.ndarray:
    o = np.argsort(x, kind="stable")
    r = np.empty(len(x))
    r[o] = np.arange(len(x))
    # empates: media de los rangos
    xs = x[o]
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[i]:
            j += 1
        if j > i:
            r[o[i:j + 1]] = (i + j) / 2
        i = j + 1
    return r


def spearman(x, y) -> tuple[float, float, int]:
    x, y = np.asarray(x, float), np.asarray(y, float)
    k = np.isfinite(x) & np.isfinite(y)
    n = int(k.sum())
    if n < 10:
        return 0.0, 0.0, n
    rx, ry = _rank(x[k]), _rank(y[k])
    if rx.std() == 0 or ry.std() == 0:
        return 0.0, 0.0, n
    rho = float(np.corrcoef(rx, ry)[0, 1])
    t = rho * np.sqrt((n - 2) / max(1e-12, 1 - rho * rho))
    return rho, float(t), n


def unique(es: list[dict]) -> list[dict]:
    """Varias estrategias entran a la vez en la misma moneda: misma moneda, lado y ventana de 10 s = una entrada (la primera)."""
    seen, out = set(), []
    for e in sorted(es, key=lambda e: e["ts"]):
        k = (e["inst"], e["side"], int(e["ts"] // 10))
        if k in seen or "m60" not in e:
            continue
        seen.add(k)
        out.append(e)
    return out


def add_features(market: Path, es: list[dict]) -> None:
    by: dict[str, list[dict]] = {}
    for e in es:
        by.setdefault(e["inst"], []).append(e)
    for inst, xs in by.items():
        t0, t1 = min(e["ts"] for e in xs) - 960, max(e["ts"] for e in xs) + 5
        try:
            m = load_micro(market, inst, t0, t1)
        except sqlite3.Error:
            continue
        for e in xs:
            f = micro_features(m, int(e["ts"]))  # solo datos con ts < segundo de entrada
            if f is None:
                continue
            s = signed(f, 1 if e["side"] == "buy" else -1)
            e["f"] = {k: (float(s[k]) if s.get(k) is not None and s[k] == s[k] else None) for k in FEATS}


def analyse(es: list[dict]) -> tuple[list[str], list[str]]:
    es = [e for e in es if "f" in e]
    y = np.array([e["m60"] for e in es])
    ts = np.array([e["ts"] for e in es])
    mid = np.median(ts) if len(ts) else 0
    h1, h2 = ts <= mid, ts > mid
    L = [f"Entradas únicas con variables y precio a 60 s: **{len(es)}** (m60 medio {y.mean():+.1f} pb)\n" if len(es) else "Sin entradas.",
         "| Variable | n | ρ con m60 | t | t 1.ª mitad | t 2.ª mitad | m60 del quinto peor | m60 del resto | Diferencia | ¿Pasa? |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    passed = []
    for k in FEATS:
        x = np.array([e["f"][k] if e["f"][k] is not None else np.nan for e in es])
        rho, t, n = spearman(x, y)
        _, ta, _ = spearman(x[h1], y[h1])
        _, tb, _ = spearman(x[h2], y[h2])
        ok = np.isfinite(x)
        worst = rest = gap = float("nan")
        if ok.sum() >= 20 and rho != 0:
            xv, yv = x[ok], y[ok]
            # el quinto «peor» es el del lado en que la variable empeora m60 (según el signo de ρ con todas)
            q = np.quantile(xv, 0.2) if rho > 0 else np.quantile(xv, 0.8)
            w = xv <= q if rho > 0 else xv >= q
            if w.any() and (~w).any():
                worst, rest = float(yv[w].mean()), float(yv[~w].mean())
                gap = rest - worst
        p = (abs(t) >= T_ALL and np.sign(ta) == np.sign(t) == np.sign(tb) and min(abs(ta), abs(tb)) >= T_HALF
             and gap == gap and gap >= GAP_BP and n >= MIN_N)
        if p:
            passed.append(k)
        L.append(f"| {k} | {n} | {rho:+.3f} | {t:+.2f} | {ta:+.2f} | {tb:+.2f} | {worst:+.1f} | {rest:+.1f} | {gap:+.1f} | "
                 f"{'**SÍ**' if p else 'no'} |")
    return L, passed


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("salida")
    ap.add_argument("--datos", default=str(Path.home() / "edge-lab" / "data"))
    ap.add_argument("--desde", default="2026-12-29T00:00")
    ap.add_argument("--estrategias", default=DEF_STRATS)
    a = ap.parse_args()
    d = Path(a.datos).expanduser()
    t0 = datetime.fromisoformat(a.desde).replace(tzinfo=timezone.utc).timestamp()
    strats = [s for s in a.estrategias.split(",") if s]
    es = entries(d / "ledger.sqlite", strats, t0)
    moves(d / "market", es)
    u = unique(es)
    add_features(d / "market", u)
    L = [f"# ¿Se ve venir la mala entrada antes de entrar? (desde {a.desde} UTC; idea mm-entrada-libro)\n",
         f"Entradas de {', '.join(strats)}: {len(es)} en total; {len(u)} únicas con precio a 60 s. Variables con signo (+ = a favor "
         "de la posición), calculadas con features.py con los datos de antes del segundo de entrada. Regla: |t| ≥ 3 con todas, mismo "
         "signo y |t| ≥ 1,5 en cada mitad, quinto peor ≥ 10 pb peor que el resto, ≥ 100 entradas.\n", "## Todas las entradas\n"]
    T, passed = analyse(u)
    L += T
    for side, name in (("buy", "compras"), ("sell", "ventas")):
        T2, p2 = analyse([e for e in u if e["side"] == side])
        L += [f"\n## Solo {name} (orientativo: la regla se juzga con todas)\n"] + T2
    L.append(f"\n**Veredicto de la regla:** {'pasan ' + ', '.join(passed) if passed else 'ninguna variable pasa'}.")
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    (out / "resumen.md").write_text("\n".join(L) + "\n")
    (out / "entradas.json").write_text(json.dumps(u, ensure_ascii=False))
    print("\n".join(L))


if __name__ == "__main__":
    main()
