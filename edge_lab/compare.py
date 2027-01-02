"""Comparador de las versiones de microtransacciones para la revisión del 14-01-2027.

Las expectativas se fijaron ANTES de ver los datos de la revisión (15/16-12-2026, ROADMAP) y aquí solo se comprueban;
no se cambian a la vista de los resultados. Cada comparación usa solo el periodo en que todas las versiones
comparadas estaban en marcha (mismas horas y mismo mercado) y se repite en las dos mitades de ese periodo: una
diferencia solo cuenta si aparece en las dos.

Uso: python -m edge_lab comparar [--corte AAAA-MM-DDTHH:MM]  (corte = despliegue de la ejecución parcial)
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from .ledger import Ledger

VERSIONS = ["market_maker_v2", "market_maker_v3", "market_maker_v4", "market_maker_v5", "market_maker_v6",
            "market_maker_v7", "market_maker_v8", "market_maker_v9", "market_maker_v10", "market_maker_v11", "market_maker_v12", "market_maker_v13", "market_maker_v14", "market_maker_v15", "market_maker_v16", "market_maker_v17", "market_maker_v18", "market_maker_v19", "market_maker_v20", "market_maker_v21", "market_maker_v22", "market_maker_v23", "market_maker_v24", "market_maker_v13_hl", "market_maker_v16_xp", "market_maker_v16_xp6", "market_maker_v16_xp_lado", "market_maker_v16_xp_btc", "market_maker_v16_xp_propio", "market_maker_v16_xp_corte", "market_maker_v16_xp_libro", "market_maker_v23_xp", "market_maker_v16_hl", "market_maker_v16_spot", "market_maker_v16_kr", "market_maker_v16_lt", "market_maker_adapt"]
SHORT = {v: v.replace("market_maker_", "") for v in VERSIONS}
# despliegue de la ejecución parcial (commit e6e8a20 del 16-12; el usuario desplegó poco después)
PARTIAL_CUTOFF = datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc).timestamp()

# Umbrales fijados el 16-12-2026, antes de la revisión:
PAIR_MAX_DIFF = 0.01          # «pares con y sin pausa parecidos»: rentabilidad de la cuenta a menos de 1 punto
V10_PER_TRADE_MAX_DIFF = 0.0005  # v10 «mismo % por operación que la v4»: a menos de 0,05 puntos de media
V10_RATIO = (1.5, 4.0)        # «2-3× rentabilidad y caídas»: se acepta de 1,5× a 4× (aproximado)


def _trips(ledger: Ledger, name: str) -> list[dict]:
    return [t for t in ledger.round_trips(name) if t["status"] == "closed" and t["net_ret"] is not None
            and t["exit_ts"] is not None]


def _start(ledger: Ledger, name: str) -> float | None:
    return ledger.equity_first_ts(name)


def window(ledger: Ledger, names: list[str], end: float) -> tuple[float, float] | None:
    starts = [_start(ledger, n) for n in names]
    if any(s is None for s in starts):
        return None
    a = max(starts)
    return (a, end) if end > a else None


def account(ledger: Ledger, name: str, a: float, b: float) -> dict:
    """Rentabilidad de la cuenta y peor caída entre a y b (con la curva de capital grabada)."""
    pts = [(t, e) for t, e in ledger.equity_series(name, a) if t <= b]
    if len(pts) < 2:
        return {"ret": None, "dd": None}
    peak, dd = pts[0][1], 0.0
    for _, e in pts:
        peak = max(peak, e)
        dd = min(dd, e / peak - 1)
    return {"ret": pts[-1][1] / pts[0][1] - 1, "dd": dd}


def trades(ledger: Ledger, name: str, a: float, b: float) -> dict:
    r = [t["net_ret"] for t in _trips(ledger, name) if a <= t["exit_ts"] < b]
    n = len(r)
    return {"n": n, "mean": sum(r) / n if n else None, "win": sum(x > 0 for x in r) / n if n else None,
            "worst": min(r) if r else None, "big": sum(x < -0.02 for x in r), "huge": sum(x < -0.06 for x in r)}


def _p(x, d=2) -> str:
    return "—" if x is None else f"{x:+.{d}%}"


def _w(x) -> str:
    return "—" if x is None else f"{x:.0%}"


def _halves(a: float, b: float) -> list[tuple[str, float, float]]:
    m = (a + b) / 2
    return [("todo", a, b), ("mitad 1", a, m), ("mitad 2", m, b)]


def _verdict(oks: list[bool | None]) -> str:
    if any(o is None for o in oks):
        return "⏳ sin datos suficientes"
    return "✅ se cumple (en las dos mitades)" if all(oks) else "❌ no se cumple en todo el periodo y las dos mitades"


def report(db: Path, now: float, cutoff: float = PARTIAL_CUTOFF) -> list[str]:
    ledger = Ledger(db)
    present = [v for v in VERSIONS if _start(ledger, v) is not None]
    out = ["===== Comparador de microtransacciones",
           "Expectativas fijadas el 15/16-12-2026, antes de ver estos datos. Cada comparación usa solo las horas en "
           "que todas sus versiones estaban en marcha y se repite en las dos mitades.", ""]

    # 1. tabla general (cada versión con toda su historia)
    out.append("-- 1. Cada versión desde que arrancó")
    out.append(f"{'versión':>8} {'desde':>11} {'cuenta':>8} {'caída':>8} {'oper.':>6} {'media':>8} {'gana':>6} "
               f"{'peor':>8} {'<−2%':>5} {'<−6%':>5}")
    for v in present:
        a = _start(ledger, v)
        acc, tr = account(ledger, v, a, now), trades(ledger, v, a, now)
        out.append(f"{SHORT[v]:>8} {datetime.fromtimestamp(a, timezone.utc):%d/%m %H:%M} {_p(acc['ret']):>8} "
                   f"{_p(acc['dd']):>8} {tr['n']:>6} {_p(tr['mean'], 3):>8} "
                   f"{_w(tr['win']):>6} {_p(tr['worst']):>8} "
                   f"{tr['big']:>5} {tr['huge']:>5}")
    out.append("  (no son comparables entre sí: arrancaron en momentos distintos; para eso, las secciones siguientes)")
    out.append("")

    # 2. v4 > v6 > v5
    out.append("-- 2. Expectativa: v4 > v6 > v5 (rentabilidad de la cuenta en las mismas horas)")
    w = window(ledger, ["market_maker_v4", "market_maker_v5", "market_maker_v6"], now)
    oks: list[bool | None] = []
    if w:
        for lab, a, b in _halves(*w):
            r = {k: account(ledger, f"market_maker_{k}", a, b)["ret"] for k in ("v4", "v6", "v5")}
            ok = None if None in r.values() else r["v4"] > r["v6"] > r["v5"]
            oks.append(ok)
            out.append(f"  {lab:>8}: v4 {_p(r['v4'])} · v6 {_p(r['v6'])} · v5 {_p(r['v5'])}  "
                       f"{'✅' if ok else ('⏳' if ok is None else '❌')}")
    else:
        oks.append(None)
    out += [f"  → {_verdict(oks)}", ""]

    # 3. pares con y sin pausa
    out.append(f"-- 3. Expectativa: con y sin pausa tras pérdidas, parecidas (diferencia < {PAIR_MAX_DIFF:.0%} de la cuenta)")
    for x, y in (("v4", "v7"), ("v5", "v8"), ("v6", "v9")):
        w = window(ledger, [f"market_maker_{x}", f"market_maker_{y}"], now)
        oks = []
        rows = []
        if w:
            for lab, a, b in _halves(*w):
                rx = account(ledger, f"market_maker_{x}", a, b)["ret"]
                ry = account(ledger, f"market_maker_{y}", a, b)["ret"]
                ok = None if rx is None or ry is None else abs(rx - ry) < PAIR_MAX_DIFF
                oks.append(ok)
                rows.append(f"{lab} {_p(rx)} / {_p(ry)}")
        else:
            oks.append(None)
        out.append(f"  {x} (pausa) / {y} (sin): " + " · ".join(rows) + f"  → {_verdict(oks)}")
    out.append("")

    # 4. v10
    out.append("-- 4. Expectativa: v10 = mismo % por operación que la v4, con 2-3× rentabilidad y caídas")
    w = window(ledger, ["market_maker_v4", "market_maker_v10"], now)
    if w:
        a, b = w
        t4, t10 = trades(ledger, "market_maker_v4", a, b), trades(ledger, "market_maker_v10", a, b)
        a4, a10 = account(ledger, "market_maker_v4", a, b), account(ledger, "market_maker_v10", a, b)
        out.append(f"  media por operación: v4 {_p(t4['mean'], 3)} ({t4['n']}) · v10 {_p(t10['mean'], 3)} ({t10['n']})")
        same = None if t4["mean"] is None or t10["mean"] is None else abs(t4["mean"] - t10["mean"]) < V10_PER_TRADE_MAX_DIFF

        def ratio(p, q):
            return None if p is None or q is None or q == 0 else p / q
        rr, rd = ratio(a10["ret"], a4["ret"]), ratio(a10["dd"], a4["dd"])
        out.append(f"  cuenta: v4 {_p(a4['ret'])} · v10 {_p(a10['ret'])} (×{'—' if rr is None else f'{rr:.1f}'}) · "
                   f"caída: v4 {_p(a4['dd'])} · v10 {_p(a10['dd'])} (×{'—' if rd is None else f'{rd:.1f}'})")
        lo, hi = V10_RATIO
        checks = [("mismo % por operación", same),
                  ("rentabilidad ×1,5-4", None if rr is None else lo <= rr <= hi),
                  ("caída ×1,5-4", None if rd is None else lo <= rd <= hi)]
        out.append("  " + " · ".join(f"{n}: {'⏳' if ok is None else ('✅' if ok else '❌')}" for n, ok in checks))
        out.append("  (si la v4 pierde, «×» compara pérdidas: v10 debería perder 2-3 veces más)")
    else:
        out.append("  ⏳ sin datos de las dos")
    out.append("")

    # 5. antes / después de la ejecución parcial
    out.append(f"-- 5. Antes y después de la ejecución parcial ({datetime.fromtimestamp(cutoff, timezone.utc):%d/%m %H:%M} UTC)")
    out.append("  (no es una expectativa: se mira si el simulador era optimista; se espera poco efecto con ~30 $)")
    for v in present:
        a = _start(ledger, v)
        if a >= cutoff:
            continue
        b0, b1 = trades(ledger, v, a, cutoff), trades(ledger, v, cutoff, now)
        out.append(f"  {SHORT[v]:>6}: antes {b0['n']:>4} oper., media {_p(b0['mean'], 3)}, gana "
                   f"{_w(b0['win'])} · después {b1['n']:>4} oper., "
                   f"media {_p(b1['mean'], 3)}, gana {_w(b1['win'])}")
    out.append("")

    # 6. adaptativa frente a la mejor versión fija
    out.append("-- 6. Adaptativa frente a cada versión fija (mismas horas)")
    fixed = [v for v in present if v != "market_maker_adapt"]
    if "market_maker_adapt" in present:
        for v in fixed:
            w = window(ledger, ["market_maker_adapt", v], now)
            if not w:
                continue
            cells = []
            for lab, a, b in _halves(*w):
                ra = account(ledger, "market_maker_adapt", a, b)["ret"]
                rv = account(ledger, v, a, b)["ret"]
                cells.append(f"{lab} {_p(ra)}/{_p(rv)}")
            out.append(f"  adapt/{SHORT[v]}: " + " · ".join(cells))
        out.append("  (sin regla fijada: orienta sobre si elegir por moneda ayuda frente a quedarse con una versión)")
    ledger.close()
    return out
