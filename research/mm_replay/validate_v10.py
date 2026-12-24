"""Plan de validación del simulador: compara la v10 simulada con las operaciones reales de market_maker_v10.

  python validate_v10.py --ledger bk2.sqlite --specs specs.json --hist DIR [--modes tick,agg,agg_pes] [--json out.json]

1. Por día UTC y por moneda: nº de operaciones, ganancia media, stops, empates, $ (real frente a simulado), solo en las
   monedas que hay en los datos (en vivo el escáner compite con todos los perpetuos: el resto aparece aparte).
2. Emparejado uno a uno: una operación real casa con una simulada si es la misma moneda y lado y la entrada está a
   ≤ 5 s. Se informa del % que casa y, en las que casan, la diferencia de precio de entrada y de rentabilidad.
3. Criterio para fiarse (fijado antes de verlo): en las monedas con datos, nº de operaciones dentro de ±25 %, ganancia
   media por operación a menos de 0,05 puntos y los mismos stops (±1) por día; ≥ 60 % de las reales emparejadas.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_replay as mr  # noqa: E402

SPLIT = datetime(2026, 12, 19, 0, 0, tzinfo=timezone.utc).timestamp()  # mitades: 15-18 y 19-22
V10_START = datetime(2026, 12, 16, 12, 1, 56, tzinfo=timezone.utc).timestamp()


def _ts(x):
    return datetime.strptime(x, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


H = 3600.0
# pausas por moneda que el vigilante puso a la v10 (eventos del ledger; el reinicio del 19-12 00:26 borró a024/a032)
V10_PAUSES = [
    (_ts("2026-12-18 10:13:34"), "PROS-USDT-SWAP", _ts("2026-12-18 10:13:34") + 6 * H),
    (_ts("2026-12-18 16:53:48"), "AXIS-USDT-SWAP", _ts("2026-12-18 16:53:48") + 6 * H),
    (_ts("2026-12-19 00:09:55"), "AXIS-USDT-SWAP", _ts("2026-12-19 00:26:00")),
    (_ts("2026-12-19 00:09:55"), "O-USDT-SWAP", _ts("2026-12-19 00:26:00")),
    (_ts("2026-12-19 01:12:44"), "AXIS-USDT-SWAP", _ts("2026-12-19 01:12:44") + 24 * H),
    (_ts("2026-12-19 01:12:44"), "O-USDT-SWAP", _ts("2026-12-19 01:12:44") + 24 * H),
    (_ts("2026-12-19 02:54:14"), "AXIS-USDT-SWAP", None),  # deshecha a040
    (_ts("2026-12-19 16:56:18"), "WOO-USDT-SWAP", _ts("2026-12-19 16:56:18") + 24 * H),
    (_ts("2026-12-20 10:27:51"), "BTW-USDT-SWAP", _ts("2026-12-20 10:27:51") + 24 * H),
    (_ts("2026-12-21 07:21:30"), "XDP-USDT-SWAP", _ts("2026-12-21 07:21:30") + 24 * H),
    (_ts("2026-12-22 08:28:53"), "INIT-USDT-SWAP", _ts("2026-12-22 08:28:53") + 24 * H),
    (_ts("2026-12-23 00:39:30"), "JELLYJELLY-USDT-SWAP", _ts("2026-12-23 00:39:30") + 24 * H),
]
V10_DOWN = [(_ts("2026-12-18 20:55:00"), _ts("2026-12-18 21:55:00"))]  # registry.py: laboratorio caído ~1 h


def day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")


def restarts(ledger: Path) -> list[float]:
    c = sqlite3.connect(ledger)
    return [r[0] for r in c.execute("SELECT ts FROM events WHERE message LIKE '%iniciado%' ORDER BY ts")]


def real_trips(ledger: Path, t0: float, t1: float, strategy="market_maker_v10", skip_restarts=True) -> list[dict]:
    """Operaciones reales; sin las que atraviesan un arranque del laboratorio (RESULTS §96) si skip_restarts."""
    rs = restarts(ledger) if skip_restarts else []
    c = sqlite3.connect(ledger)
    c.row_factory = sqlite3.Row
    rows = c.execute("SELECT * FROM round_trips WHERE strategy=? AND entry_ts>=? AND entry_ts<? ORDER BY entry_ts",
                     (strategy, t0, t1)).fetchall()
    out = []
    for r in rows:
        if any(r["entry_ts"] < x < (r["exit_ts"] or 1e12) for x in rs):
            continue
        side, how = (r["note"] or " ").split(" ", 1)
        out.append({"inst": r["inst"], "side": side, "entry_ts": r["entry_ts"], "exit_ts": r["exit_ts"],
                    "entry_px": r["entry_px"], "net_ret": r["net_ret"], "pnl_usd": r["net_ret"] * r["qty"] * r["entry_px"],
                    "notional": r["qty"] * r["entry_px"], "how": how})
    return out


def table(trips: list[dict]) -> dict:
    g = defaultdict(lambda: {"n": 0, "sum": 0.0, "usd": 0.0, "stops": 0, "emp": 0, "tmo": 0, "scare": 0,
                             "n_norm": 0, "sum_norm": 0.0})
    for t in trips:
        for k in (day(t["entry_ts"]), "HALF1" if t["entry_ts"] < SPLIT else "HALF2", "TOTAL"):
            b = g[k]
            b["n"] += 1
            if t["net_ret"] < -0.02:  # «susto»: pérdida > 2 %
                b["scare"] += 1
            else:
                b["n_norm"] += 1
                b["sum_norm"] += t["net_ret"]
            b["sum"] += t["net_ret"]
            b["usd"] += t["pnl_usd"]
            b["stops"] += t["how"] == "taker-stop"
            b["emp"] += t["how"] == "maker-empate"
            b["tmo"] += t["how"] == "taker-timeout"
    return dict(g)


def match(real: list[dict], sim: list[dict], tol=5.0) -> dict:
    by = defaultdict(list)
    for s in sim:
        by[(s["inst"], s["side"])].append(s)
    used = set()
    pairs = []
    for r in real:
        best = None
        for s in by.get((r["inst"], r["side"]), []):
            if id(s) in used:
                continue
            dt = abs(s["entry_ts"] - r["entry_ts"])
            if dt <= tol and (best is None or dt < best[0]):
                best = (dt, s)
        if best:
            used.add(id(best[1]))
            pairs.append((r, best[1]))
    n = len(real)
    if not pairs:
        return {"real": n, "matched": 0}
    dpx = [abs(s["entry_px"] / r["entry_px"] - 1) * 1e4 for r, s in pairs]
    dret = [(s["net_ret"] - r["net_ret"]) * 100 for r, s in pairs]
    same_how = sum(r["how"] == s["how"] for r, s in pairs)
    return {"real": n, "sim": len(sim), "matched": len(pairs), "share": len(pairs) / n if n else None,
            "entry_px_diff_bp_mean": sum(dpx) / len(dpx), "net_diff_pts_mean": sum(dret) / len(dret),
            "same_exit_kind": same_how / len(pairs)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--specs", required=True)
    ap.add_argument("--hist", required=True)
    ap.add_argument("--modes", default="tick,agg,agg_pes")
    ap.add_argument("--end", default=None, help="fin (AAAA-MM-DD, exclusivo); por defecto, el último día de datos")
    ap.add_argument("--json", default=None)
    ap.add_argument("--min-volume", type=float, default=5e6, help="0 con la grabadora (solo graba monedas ≥ 5 M$)")
    ap.add_argument("--glob", default="*.sqlite")
    ap.add_argument("--scan-secs", type=int, default=60, help="1 con la grabadora: la moneda aparece al elegirla")
    ap.add_argument("--phase", type=int, default=0)
    ap.add_argument("--kill", type=float, default=1.0, help="freno general (la v10 real no lo tocó)")
    a = ap.parse_args(argv)
    if a.hist.endswith(".pkl"):
        import pickle
        ds = pickle.load(open(a.hist, "rb"))
        ds.insts = {k: v for k, v in ds.insts.items() if k.endswith("-USDT-SWAP")}
    else:
        files = sorted(Path(a.hist).glob(a.glob))
        specs = {k: v for k, v in mr.load_specs(Path(a.specs)).items() if k.endswith("-USDT-SWAP")}
        ds = mr.load(files, specs, want_ticks="tick" in a.modes)
    t_end = ds.t0 + ds.T
    insts = set(ds.insts)
    real = real_trips(Path(a.ledger), V10_START, t_end)
    real_in = [r for r in real if r["inst"] in insts]
    out = {"insts": sorted(insts), "real_all": table(real), "real": table(real_in),
           "real_outside": sorted({r["inst"] for r in real} - insts), "modes": {}}
    for mode in a.modes.split(","):
        for lag in ((0, 1) if mode.startswith("agg") else (0,)):
            pol = replace(mr.V10, fill_mode=mode, agg_lag=lag, min_volume_usd=a.min_volume, scan_secs=a.scan_secs, scan_phase=a.phase, kill_drawdown=a.kill, name=f"v10-{mode}{'-lag' if lag else ''}")
            res = mr.run(ds, pol, V10_START, pauses=V10_PAUSES, down=V10_DOWN)
            rs = restarts(Path(a.ledger))  # mismo filtro que a las reales (RESULTS §96)
            res.trips = [t for t in res.trips if not any(t["entry_ts"] < x < t["exit_ts"] for x in rs)]
            out["modes"][pol.name] = {"table": table(res.trips), "match": match(real_in, res.trips),
                                      "summary": res.summary(), "by_inst": table_inst(res.trips)}
            print(pol.name, json.dumps(out["modes"][pol.name]["summary"]), file=sys.stderr, flush=True)
    out["real_by_inst"] = table_inst(real_in)
    print(render(out))
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, default=float))


def table_inst(trips):
    g = defaultdict(lambda: {"n": 0, "sum": 0.0, "usd": 0.0, "stops": 0})
    for t in trips:
        b = g[t["inst"]]
        b["n"] += 1
        b["sum"] += t["net_ret"]
        b["usd"] += t["pnl_usd"]
        b["stops"] += t["how"] == "taker-stop"
    return dict(g)


def render(out) -> str:
    lines = [f"Monedas con datos: {', '.join(i.split('-')[0] for i in out['insts'])}",
             f"Reales fuera de los datos: {', '.join(i.split('-')[0] for i in out['real_outside'])}", ""]
    days = sorted(k for k in out["real"] if k[0] == "2") + ["HALF1", "HALF2", "TOTAL"]
    for name, m in [("REAL", {"table": out["real"]})] + list(out["modes"].items()):
        lines.append(f"== {name}")
        for d in days:
            b = m["table"].get(d)
            if not b:
                lines.append(f"  {d}  —")
                continue
            lines.append(f"  {d}  n {b['n']:4d} · media {100 * b['sum'] / b['n']:+.3f} % · {b['usd']:+7.2f} $ · "
                         f"stops {b['stops']} · empates {b['emp']} · 4 h {b['tmo']} · sustos(<−2 %) {b['scare']} "
                         f"({100 * b['scare'] / b['n']:.1f} %) · media sin sustos "
                         f"{100 * b['sum_norm'] / max(b['n_norm'], 1):+.3f} %")
        if "match" in m:
            lines.append(f"  emparejado: {json.dumps(m['match'], default=lambda x: round(x, 3))}")
    lines.append("")
    lines.append("Por moneda (n · media % · $ · stops): real | " + " | ".join(out["modes"]))
    for inst in out["insts"]:
        cells = []
        for src in [out["real_by_inst"]] + [m["by_inst"] for m in out["modes"].values()]:
            b = src.get(inst)
            cells.append(f"{b['n']} · {100 * b['sum'] / b['n']:+.3f} · {b['usd']:+.2f} · {b['stops']}" if b else "—")
        lines.append(f"  {inst.split('-')[0]:11s} " + " | ".join(cells))
    return "\n".join(lines)


if __name__ == "__main__":
    main()
