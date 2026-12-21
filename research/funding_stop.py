"""Funding extremo con stop de catástrofe (idea `funding-extremo-stop`, RESULTS §57).

Uso:  python research/funding_stop.py [--cache carpeta]

Regla fijada en research/ideas.json ANTES de mirar los datos (commit 2387481):
- Sucesos como research/funding_extreme.py con X = 0,2 % por 8 h y H = 72 h (una posición a la vez por moneda).
- Stop S ∈ {10, 20, 30} % en contra, mirado con el máximo/mínimo de cada vela de 1 h desde la de entrada. Si salta, sale a
  −S (o a la apertura de la vela si ya abre más allá) − 0,5 % de deslizamiento extra; el funding solo cuenta hasta esa hora.
- Costes 20 pb ida y vuelta (×2: 40 pb). Corte por la mediana de la hora de los sucesos. Mejor S en una mitad; PASA si en la
  otra, en los dos sentidos: (a) mejora la media neta frente a sin stop, (b) el peor suceso es menos malo, (c) sigue mejorando
  sin el suceso que más mejora.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from funding_extreme import COST, funding, get, universe  # noqa: E402

X, H, STOPS, SLIP = 0.002, 72, (0.10, 0.20, 0.30), 0.005


def candles_hl(inst: str, t0: int) -> pd.DataFrame:
    rows, after = {}, None
    while True:
        p = {"instId": inst, "bar": "1H", "limit": 100} | ({"after": after} if after else {})
        d = get("/market/history-candles", **p)
        if not d:
            break
        for c in d:
            if c[8] == "1":
                rows[int(c[0]) // 1000] = tuple(float(v) for v in c[1:5])
        after = d[-1][0]
        if int(after) // 1000 < t0:
            break
        time.sleep(0.12)
    return pd.DataFrame.from_dict(rows, orient="index", columns=["o", "h", "l", "c"]).sort_index()


def load(cache: Path) -> dict:
    cache.mkdir(parents=True, exist_ok=True)
    out, insts = {}, universe()
    print(f"Perpetuos USDT con volumen ≥ 5 M$: {len(insts)}")
    for k, inst in enumerate(insts):
        pf, pc = cache / f"{inst}.funding.csv", cache / f"{inst}.1h_hl.csv"
        if pf.exists() and pc.exists():
            f, c = pd.read_csv(pf), pd.read_csv(pc, index_col=0)
        else:
            f = funding(inst)
            # Solo hacen falta velas alrededor de sucesos: si no hay ninguno, no se descargan.
            if len(f) and (f.rate8.abs() >= X).any():
                c = candles_hl(inst, int(f.t.min()) - 3600)
            else:
                c = pd.DataFrame(columns=["o", "h", "l", "c"])
            f.to_csv(pf, index=False)
            c.to_csv(pc)
        out[inst] = (f, c)
        if k % 25 == 0:
            print(f"  {k + 1}/{len(insts)} {inst}: {len(f)} liquidaciones, {len(c)} velas")
    return out


def events(data) -> pd.DataFrame:
    """Un suceso por fila, con el resultado sin stop y con cada S."""
    rows = []
    for inst, (f, c) in data.items():
        if c.empty or f.empty:
            continue
        busy = -1
        for r in f.itertuples():
            if r.t <= busy or abs(r.rate8) < X:
                continue
            side = -1 if r.rate8 > 0 else 1
            hrs = [r.t + i * 3600 for i in range(H)]
            if any(t not in c.index for t in (hrs[0], hrs[-1])):
                continue
            entry = c.at[r.t, "o"]
            bars = c.loc[[t for t in hrs if t in c.index]]
            fund_at = lambda t_end: -side * f[(f.t > r.t) & (f.t <= t_end)].rate.sum()  # noqa: E731
            base = side * (c.at[hrs[-1], "c"] / entry - 1)
            row = {"inst": inst, "t": r.t, "side": side, "rate8": r.rate8,
                   "net0": base + fund_at(r.t + H * 3600)}
            # peor momento dentro de la posición (para el informe)
            adverse = (bars.h.max() / entry - 1) if side < 0 else (1 - bars.l.min() / entry)
            row["adverse"] = adverse
            for s in STOPS:
                out = None
                for t, b in bars.iterrows():
                    if side < 0:
                        lvl = entry * (1 + s)
                        if b.o >= lvl:
                            out = (t, -(b.o / entry - 1))
                        elif b.h >= lvl:
                            out = (t, -s)
                    else:
                        lvl = entry * (1 - s)
                        if b.o <= lvl:
                            out = (t, b.o / entry - 1)
                        elif b.l <= lvl:
                            out = (t, -s)
                    if out:
                        break
                if out:
                    row[f"net{int(s * 100)}"] = out[1] - SLIP + fund_at(out[0] + 3600)
                    row[f"hit{int(s * 100)}"] = True
                else:
                    row[f"net{int(s * 100)}"] = row["net0"]
                    row[f"hit{int(s * 100)}"] = False
            rows.append(row)
            busy = r.t + H * 3600
    e = pd.DataFrame(rows)
    for k in ["net0"] + [f"net{int(s * 100)}" for s in STOPS]:
        e[k] = e[k] - COST
    return e


def daily_t(v: pd.Series, t: pd.Series) -> tuple[float, int]:
    dm = v.groupby(t // 86400).mean()
    n = len(dm)
    return (float(dm.mean() / (dm.std(ddof=1) / np.sqrt(n))) if n > 1 and dm.std() > 0 else 0.0), n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/funding_hl"))
    e = events(load(ap.parse_args().cache)).sort_values("t").reset_index(drop=True)
    if e.empty:
        raise SystemExit("Sin sucesos")
    cut = float(e.t.median())
    print(f"\nSucesos X=0,2 % H=72 h: {len(e)} · desde {pd.Timestamp(e.t.min(), unit='s'):%d/%m/%Y} · corte "
          f"{pd.Timestamp(cut, unit='s'):%d/%m/%Y %H:%M} UTC")
    days = e.t // 86400
    print(f"Días distintos: {days.nunique()} · sucesos por día con suceso: media {len(e) / days.nunique():.1f}, máx "
          f"{days.value_counts().max()}")
    print(f"Peor movimiento en contra dentro de la posición: mediana {e.adverse.median():.1%}, p90 "
          f"{e.adverse.quantile(.9):.1%}, máx {e.adverse.max():.1%}")

    cols = ["net0"] + [f"net{int(s * 100)}" for s in STOPS]
    print("\n== Por mitad (media neta ×1 · peor · saltos del stop · t diario)")
    for half, m in (("1", e.t <= cut), ("2", e.t > cut), ("todo", e.t > 0)):
        s = e[m]
        parts = []
        for k in cols:
            tt, nd = daily_t(s[k], s.t)
            hits = int(s[f"hit{k[3:]}"].sum()) if k != "net0" else 0
            parts.append(f"{'sin stop' if k == 'net0' else 'S=' + k[3:] + ' %'}: {s[k].mean():+.2%} · peor "
                         f"{s[k].min():+.1%} · saltos {hits} · t {tt:+.2f}")
        print(f"  mitad {half} (n={len(s)}): " + " | ".join(parts))

    verdict = []
    for tr, te in ((1, 2), (2, 1)):
        a = e[e.t <= cut] if tr == 1 else e[e.t > cut]
        b = e[e.t > cut] if te == 2 else e[e.t <= cut]
        best = max(cols[1:], key=lambda k: a[k].mean())
        gain = b[best] - b.net0
        a_ok = b[best].mean() > b.net0.mean()
        b_ok = b[best].min() > b.net0.min()
        c_ok = gain.drop(gain.idxmax()).mean() > 0 if len(gain) > 1 else False
        ok = a_ok and b_ok and c_ok
        verdict.append(ok)
        print(f"\n{tr}→{te}: elegida S={best[3:]} % → en {te}: media {b.net0.mean():+.2%} → {b[best].mean():+.2%} "
              f"({'✓' if a_ok else '✗'}) · peor {b.net0.min():+.1%} → {b[best].min():+.1%} ({'✓' if b_ok else '✗'}) · "
              f"mejora sin el mejor suceso {gain.drop(gain.idxmax()).mean():+.2%} ({'✓' if c_ok else '✗'}) · ×2 "
              f"{(b[best] - COST).mean():+.2%} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("\nLos 8 peores sucesos sin stop y qué hace cada S:")
    print(e.nsmallest(8, "net0")[["inst", "t", "side", "rate8", "adverse"] + cols].assign(
        t=lambda d: pd.to_datetime(d.t, unit="s").dt.strftime("%d-%m %H:%M")).to_string(
        index=False, float_format=lambda v: f"{v:+.3f}"))


if __name__ == "__main__":
    main()
