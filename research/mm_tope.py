"""¿Un stop más cerca o menos tiempo máximo habrían salvado a la v10? (idea `mm-v10-tope`, RESULTS §54).

Contrafactual sobre las operaciones cerradas reales de las versiones con la salida de la v10 (v4, v7, v10, v11: stop de
catástrofe al 10 %, 4 h como mucho, empate a los 30 min) en los perpetuos de OKX. Para cada operación de 2 min o más se
bajan las velas de 1 min de OKX y se mira, desde el minuto SIGUIENTE al de entrada hasta el anterior al de salida, si el
precio llegó al stop S o si seguía abierta en H. La regla está fijada en `research/ideas.json` antes de ejecutar esto.

Uso (desde la raíz): python research/mm_tope.py ../edge-lab-backup/ledger/round_trips.sql
                  o: python research/mm_tope.py data/ledger.sqlite
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

STRATS = ("market_maker_v4", "market_maker_v7", "market_maker_v10", "market_maker_v11")
MAKER, TAKER, SLIP = 0.0002, 0.0005, 0.0005
STOPS = (0.01, 0.02, 0.03, 0.05, 0.10)
HOLDS = (3600, 7200, 4 * 3600)
CACHE = Path("/tmp/mm_tope_cache")


def load(path: str) -> list[dict]:
    if path.endswith(".sql"):
        con = sqlite3.connect(":memory:")
        con.executescript(Path(path).read_text())
    else:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    q = (f"SELECT * FROM round_trips WHERE status='closed' AND net_ret IS NOT NULL AND inst LIKE '%-USDT-SWAP' "
         f"AND strategy IN ({','.join('?' * len(STRATS))}) ORDER BY entry_ts")
    out = []
    for r in con.execute(q, STRATS):
        d = dict(r)
        d["side"] = 1 if str(d["note"]).startswith("long") else -1
        out.append(d)
    return out


def candles(inst: str, t0: float, t1: float) -> dict[int, tuple]:
    """Velas de 1 min {inicio: (o, h, l, c)} entre t0 y t1, con caché en disco."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"{inst}_{int(t0)}_{int(t1)}.json"
    if f.exists():
        return {int(k): tuple(v) for k, v in json.loads(f.read_text()).items()}
    rows, after = {}, str(int(t1 * 1000) + 60_000)
    while True:
        q = urllib.parse.urlencode({"instId": inst, "bar": "1m", "limit": "100", "after": after})
        for attempt in range(6):
            try:
                req = urllib.request.Request(f"https://www.okx.com/api/v5/market/history-candles?{q}",
                                             headers={"User-Agent": "Mozilla/5.0 (edge-lab)"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = json.load(r).get("data", [])
                break
            except Exception:  # noqa: BLE001 — límites o cortes: reintento con espera
                time.sleep(1 + attempt * 2)
        else:
            raise SystemExit(f"OKX no responde para {inst}")
        if not data:
            break
        for c in data:
            rows[int(c[0]) // 1000] = tuple(float(x) for x in c[1:5])
        after = data[-1][0]
        if int(after) / 1000 < t0:
            break
        time.sleep(0.12)
    rows = {k: v for k, v in rows.items() if t0 - 60 <= k <= t1}
    f.write_text(json.dumps(rows))
    return rows


def counterfactual(t: dict, c: dict[int, tuple], stop: float, hold: float) -> tuple[float, str]:
    """Rentabilidad neta de la operación con stop `stop` y tiempo máximo `hold` (y si cambió)."""
    e, x, px, side = t["entry_ts"], t["exit_ts"], t["entry_px"], t["side"]
    first = (int(e) // 60 + 1) * 60          # minuto siguiente al de entrada
    last = (int(x) // 60 - 1) * 60           # minuto anterior al de salida
    cut = e + hold
    for k in range(first, last + 1, 60):
        if k + 60 > cut:                      # sigue abierta al llegar a H: sale al cierre de la vela anterior
            prev = c.get(k - 60)
            if prev is None or k - 60 < first:
                break
            return side * (prev[3] / px - 1) - SLIP - MAKER - TAKER, "tiempo"
        v = c.get(k)
        if v is None:
            continue
        o, h, lo, cl = v
        if (side > 0 and lo <= px * (1 - stop)) or (side < 0 and h >= px * (1 + stop)):
            return -stop - SLIP - MAKER - TAKER, "stop"
    return t["net_ret"], ""


def main() -> None:
    trips = load(sys.argv[1] if len(sys.argv) > 1 else "data/ledger.sqlite")
    long_ = [t for t in trips if t["exit_ts"] - t["entry_ts"] >= 120]
    print(f"{len(trips)} operaciones ({', '.join(f'{s[13:]}: {sum(t['strategy'] == s for t in trips)}' for s in STRATS)}); "
          f"{len(long_)} de ≥ 2 min necesitan velas")
    for i, t in enumerate(long_):
        t["c"] = candles(t["inst"], t["entry_ts"], t["exit_ts"])
        if i % 50 == 0:
            print(f"  velas {i}/{len(long_)}", flush=True)
    cut = sorted(t["entry_ts"] for t in trips)[len(trips) // 2]
    halves = {1: [t for t in trips if t["entry_ts"] < cut], 2: [t for t in trips if t["entry_ts"] >= cut]}
    print(f"corte: {time.strftime('%d-%m %H:%M', time.gmtime(cut))} UTC · mitades {len(halves[1])} y {len(halves[2])}")

    def run(ts, s, h):
        res = [(counterfactual(t, t["c"], s, h) if "c" in t else (t["net_ret"], "")) for t in ts]
        return [r for r, _ in res], sum(1 for _, k in res if k)

    base = {m: sum(t["net_ret"] for t in halves[m]) for m in (1, 2)}
    grid = {}
    print("\nSuma de rentabilidad por operación (en %), salida actual = stop 10 % y 4 h")
    print(f"{'stop':>5} {'máx':>4} | {'mitad 1':>8} {'cambian':>7} {'peor':>7} | {'mitad 2':>8} {'cambian':>7} {'peor':>7}")
    for s in STOPS:
        for h in HOLDS:
            row = []
            for m in (1, 2):
                r, n = run(halves[m], s, h)
                grid[(s, h, m)] = (sum(r), n, min(r), r)
                row.append(f"{sum(r) * 100:8.2f} {n:7d} {min(r) * 100:7.2f}")
            mark = "  ← actual" if (s, h) == (0.10, 4 * 3600) else ""
            print(f"{s * 100:4.0f}% {h // 3600:3d}h | {row[0]} | {row[1]}{mark}")

    def verdict(design, test):
        best = max(((s, h) for s in STOPS for h in HOLDS), key=lambda k: grid[(k[0], k[1], design)][0])
        s, h = best
        tot, n, worst, r = grid[(s, h, test)]
        orig = [t["net_ret"] for t in halves[test]]
        gains = sorted((a - b for a, b in zip(r, orig)), reverse=True)
        ok = {"mejora la suma": tot > base[test], "peor operación menos mala": worst > min(orig),
              "mejora sin la que más mejora": tot - gains[0] > base[test]}
        print(f"\nElegida en la mitad {design}: stop {s * 100:.0f} % y {h // 3600} h → mitad {test}: "
              f"{tot * 100:+.2f} % frente a {base[test] * 100:+.2f} % actual ({n} operaciones cambian; "
              f"peor {worst * 100:.2f} % frente a {min(orig) * 100:.2f} %)")
        for k, v in ok.items():
            print(f"  {'✅' if v else '❌'} {k}")
        return all(ok.values()), n

    a, n1 = verdict(1, 2)
    b, n2 = verdict(2, 1)
    print(f"\n{'PASA' if a and b else 'NO PASA'} la regla" + (" (indicio: < 30 operaciones afectadas)" if min(n1, n2) < 30 else ""))

    print("\nSolo la v10, en € (con su tamaño real), toda la copia:")
    v10 = [t for t in trips if t["strategy"] == "market_maker_v10"]
    for s in STOPS:
        for h in HOLDS:
            eur = sum((counterfactual(t, t["c"], s, h)[0] if "c" in t else t["net_ret"]) * t["qty"] * t["entry_px"]
                      for t in v10)
            print(f"  stop {s * 100:3.0f} % · {h // 3600} h: {eur:+7.2f} €")


if __name__ == "__main__":
    main()
