"""¿Qué monedas y qué horas nos la cuelan en la micro real? (petición del usuario, 02-01-2027, propuesta 4 de las flaquezas).

Para cada entrada de las estrategias pedidas (por defecto, la micro real y su espejo en papel), cuánto se movió el precio medio
10 s, 1 min, 5 min y 30 min después, con signo: > 0 = a nuestro favor, < 0 = en contra (selección adversa). Agrupado por moneda
y por hora UTC, y separando las operaciones que acabaron ganando de las que acabaron perdiendo (¿se ven venir las malas en el
primer minuto?). Solo lee: el ledger y la grabadora del VPS, en modo lectura. No cambia nada del bot.

    python research/mm_real_seleccion.py [--datos ~/edge-lab/data] [--desde 2027-01-01T12:29] [--estrategias a,b] SALIDA
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.brain.data import load_micro  # noqa: E402

HORIZ = (10, 60, 300, 1800)
DEF_STRATS = "market_maker_v16_xp_real,market_maker_v16_xp_espejo,market_maker_v16_xp"


def _t(x) -> float:
    x = np.asarray(x, float)
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else 0.0


def entries(ledger: Path, strats: list[str], t0: float) -> list[dict]:
    """Cada entrada = el llenado que abre posición desde cero (de la tabla de llenados, así entran también las abiertas: el ledger
    apunta la operación en round_trips solo al cerrarla). Lo ganado o perdido, de su operación cerrada; si sigue abierta, «abierta»."""
    c = sqlite3.connect(f"file:{ledger}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    out = []
    for s in strats:
        closed = {(r["inst"], round(r["entry_ts"], 1)): (r["net_ret"] or 0.0) * r["qty"] * r["entry_px"]
                  for r in c.execute("SELECT * FROM round_trips WHERE strategy=? AND entry_ts>=? AND status='closed'", (s, t0))}
        pos: dict[str, float] = defaultdict(float)
        for f in c.execute("SELECT * FROM fills WHERE strategy=? AND ts>=? ORDER BY ts, id", (s, t0)):
            q = f["qty"] if f["side"] == "buy" else -f["qty"]
            if abs(pos[f["inst"]]) * f["px"] < 0.01:  # plana (los llenados parciales del papel dejan restos decimales)
                usd = closed.get((f["inst"], round(f["ts"], 1)))
                out.append({"strategy": s, "inst": f["inst"], "side": f["side"], "ts": f["ts"], "px": f["px"],
                            "status": "closed" if usd is not None else "open", "usd": usd, "note": f["liquidity"] or ""})
            pos[f["inst"]] += q
    return out


def moves(market: Path, es: list[dict]) -> None:
    by = defaultdict(list)
    for e in es:
        by[e["inst"]].append(e)
    for inst, xs in by.items():
        t0, t1 = min(e["ts"] for e in xs) - 5, max(e["ts"] for e in xs) + max(HORIZ) + 10
        try:
            m = load_micro(market, inst, t0, t1)
        except sqlite3.Error:
            continue
        if not len(m.b_ts):
            continue
        mid = (m.bid + m.ask) / 2
        for e in xs:
            sign = 1 if e["side"] == "buy" else -1
            for h in HORIZ:
                k = np.searchsorted(m.b_ts, e["ts"] + h)
                if k < len(m.b_ts) and m.b_ts[k] - (e["ts"] + h) <= 5 and e["px"] > 0:
                    e[f"m{h}"] = sign * (mid[k] / e["px"] - 1) * 1e4


def table(rows: list[dict], key, title: str, min_n: int = 1) -> list[str]:
    g = defaultdict(list)
    for e in rows:
        g[key(e)].append(e)
    out = [f"\n### {title}\n", "| Grupo | Entradas | " + " | ".join(f"a {h} s (pb)" for h in HORIZ)
           + " | En contra a 60 s | Cerradas | Ganado/perdido ($) |", "|---|---|" + "---|" * (len(HORIZ) + 3)]
    for k, xs in sorted(g.items(), key=lambda kv: sum(e["usd"] or 0 for e in kv[1])):
        if len(xs) < min_n:
            continue
        cells = []
        for h in HORIZ:
            v = [e[f"m{h}"] for e in xs if f"m{h}" in e]
            cells.append(f"{np.mean(v):+.1f} (t {_t(v):+.1f})" if v else "—")
        v60 = [e["m60"] for e in xs if "m60" in e]
        closed = [e for e in xs if e["usd"] is not None]
        out.append(f"| {k} | {len(xs)} | " + " | ".join(cells) + f" | {np.mean(np.array(v60) < 0):.0%} | "
                   f"{len(closed)} | {sum(e['usd'] for e in closed):+.2f} |" if v60 else
                   f"| {k} | {len(xs)} | " + " | ".join(cells) + f" | — | {len(closed)} | {sum(e['usd'] for e in closed):+.2f} |")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("salida")
    ap.add_argument("--datos", default=str(Path.home() / "edge-lab" / "data"))
    ap.add_argument("--desde", default="2027-01-01T12:29")
    ap.add_argument("--estrategias", default=DEF_STRATS)
    a = ap.parse_args()
    d = Path(a.datos).expanduser()
    t0 = datetime.fromisoformat(a.desde).replace(tzinfo=timezone.utc).timestamp()
    strats = [s for s in a.estrategias.split(",") if s]
    es = entries(d / "ledger.sqlite", strats, t0)
    moves(d / "market", es)
    L = [f"# Selección adversa de la micro por moneda y hora (desde {a.desde} UTC)\n",
         "Movimiento del precio medio después de cada entrada, con signo: > 0 a favor, < 0 en contra. "
         "«t» mide si la media se distingue de cero (|t| ≥ 2 empieza a contar). Pocas entradas por grupo: orientativo."]
    for s in strats:
        xs = [e for e in es if e["strategy"] == s]
        if not xs:
            L.append(f"\n## {s}: sin entradas")
            continue
        L.append(f"\n## {s}: {len(xs)} entradas ({sum(1 for e in xs if 'm60' in e)} con precio grabado a 60 s)")
        L += table(xs, lambda e: "todas", "En total")
        L += table(xs, lambda e: "abierta" if e["usd"] is None else ("ganó" if e["usd"] > 0 else "perdió"),
                   "¿Se ven venir las malas? (por cómo acabó)")
        L += table(xs, lambda e: e["inst"].split("-")[0], "Por moneda (de peor a mejor en $)")
        L += table(xs, lambda e: f"{datetime.fromtimestamp(e['ts'], timezone.utc):%H}h", "Por hora UTC", min_n=3)
        L += table(xs, lambda e: "compra" if e["side"] == "buy" else "venta", "Por lado")
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    (out / "resumen.md").write_text("\n".join(L) + "\n")
    (out / "entradas.json").write_text(json.dumps(es, ensure_ascii=False))
    print("\n".join(L))


if __name__ == "__main__":
    main()
