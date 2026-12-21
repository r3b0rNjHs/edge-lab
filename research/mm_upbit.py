"""¿Pierden más las microtransacciones en monedas que Upbit tiene en vigilancia? (idea `mm-filtro-upbit`, RESULTS §60)

Uso:  python research/mm_upbit.py <round_trips.sql de la copia> <upbit_avisos.jsonl>

Regla fijada en research/ideas.json ANTES de mirar los datos (commit 2c9d6d7). Moneda «tocada» en t si está en vigilancia de
Upbit (desde «유의 종목 지정» o «기간 연장» hasta «지정 해제» o «거래지원 종료») o si hace < 24 h de cualquier aviso malo
de esa moneda. PASA si ≥ 30 operaciones tocadas en ≥ 2 monedas, su media por operación es peor que la del resto en ≥ 0,05 pp
y quitarlas mejora la suma en € también sin la moneda tocada que más pierde.
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
from datetime import UTC, datetime

DAY = 86400


def base(inst: str) -> str:
    if inst.startswith("PF_"):
        return inst[3:].removesuffix("USD")
    return inst.split("-")[0]


def windows(path: str) -> dict[str, list[tuple[float, float, str]]]:
    """Por moneda: intervalos [desde, hasta) en que está tocada, con su motivo."""
    notes = []
    for line in open(path, encoding="utf-8"):
        x = json.loads(line)
        t = datetime.fromisoformat(x["listed_at"]).timestamp()
        title = x["title"]
        if "유의 종목 지정 해제" in title:
            kind = "release"
        elif "유의 종목 지정" in title:
            kind = "designate"  # incluye «기간 연장»
        elif "유의 촉구" in title:
            kind = "caution"
        elif re.search(r"거래\s?지원 종료", title):  # «거래지원» y «거래 지원» (avisos antiguos)
            kind = "delist"
        else:
            continue
        for sym in re.findall(r"\(([A-Z0-9]+)\)", title):
            notes.append((t, sym, kind))
    notes.sort()
    out: dict[str, list] = {}
    open_since: dict[str, float] = {}
    for t, sym, kind in notes:
        w = out.setdefault(sym, [])
        if kind != "release":
            w.append((t, t + DAY, f"aviso {kind}"))
        if kind == "designate":
            open_since.setdefault(sym, t)
        elif kind in ("release", "delist") and sym in open_since:
            w.append((open_since.pop(sym), t, "vigilancia"))
    for sym, t0 in open_since.items():
        out[sym].append((t0, float("inf"), "vigilancia (sigue)"))
    return out


def touched(w: dict, sym: str, t: float) -> str | None:
    for a, b, why in w.get(sym, []):
        if a <= t < b:
            return why
    return None


def main() -> None:
    sql, avisos = sys.argv[1], sys.argv[2]
    c = sqlite3.connect(":memory:")
    c.executescript(open(sql, encoding="utf-8").read())
    rows = c.execute("select strategy, inst, entry_ts, net_ret, qty * entry_px from round_trips "
                     "where strategy like 'market_maker%' and net_ret is not null").fetchall()
    w = windows(avisos)
    t0, t1 = min(r[2] for r in rows), max(r[2] for r in rows)
    print(f"Operaciones de la familia: {len(rows)} · {datetime.fromtimestamp(t0, UTC):%d-%m %H:%M} → "
          f"{datetime.fromtimestamp(t1, UTC):%d-%m %H:%M} UTC · monedas {len({base(r[1]) for r in rows})}")
    hit, rest = [], []
    for s, inst, ts, ret, notional in rows:
        why = touched(w, base(inst), ts)
        (hit if why else rest).append((s, base(inst), ret, ret * notional, why))
    mean = lambda v: sum(v) / len(v) if v else float("nan")  # noqa: E731
    print(f"Tocadas: {len(hit)} en {len({h[1] for h in hit})} monedas · resto: {len(rest)}")
    by = {}
    for s, sym, ret, eur, why in hit:
        d = by.setdefault(sym, [0, 0.0, 0.0, set(), set()])
        d[0] += 1; d[1] += ret; d[2] += eur; d[3].add(s); d[4].add(why)
    for sym, (n, r, e, ss, ws) in sorted(by.items(), key=lambda kv: kv[1][2]):
        print(f"  {sym}: {n} op · media {r / n:+.3%} · {e:+.2f} € · {sorted(ws)} · {len(ss)} estrategias")
    mh, mr = mean([h[2] for h in hit]), mean([r[2] for r in rest])
    eur = sum(h[3] for h in hit)
    worst = min(by, key=lambda k: by[k][2]) if by else None
    eur_wo = eur - (by[worst][2] if worst else 0)
    print(f"\nMedia por operación: tocadas {mh:+.3%} · resto {mr:+.3%} · suma tocadas {eur:+.2f} € "
          f"(sin {worst}: {eur_wo:+.2f} €)")
    ok = len(hit) >= 30 and len(by) >= 2 and mh <= mr - 0.0005 and eur < 0 and eur_wo < 0
    print(f"\n== Veredicto: {'PASA' if ok else 'no pasa'}")
    print("\nCruce de los avisos con lo que se opera: monedas con aviso de Upbit en la ventana y si alguna versión las tocó:")
    traded = {base(r[1]) for r in rows}
    live = sorted(sym for sym, ws in w.items() if any(a < t1 and b > t0 for a, b, _ in ws))
    print("  ", ", ".join(f"{s}{'*' if s in traded else ''}" for s in live), " (* = operada)")


if __name__ == "__main__":
    main()
