"""Deriva nocturna del Nikkei y del KOSPI en los perpetuos xyz:JP225 y xyz:KR200 (idea deriva-nocturna-asia-hl).

Regla fijada antes (commit 2a1f2c7). Perpetuo: compra al cierre de la vela horaria de las 06:00 UTC (el mercado
cierra a las 06:30 UTC) y venta a la apertura de la vela de las 00:00 UTC (apertura de Tokio y Seúl), con el
funding real de esas horas y el coste de ida y vuelta medido el 17-12-2026.

Uso: python -m research.hl_overnight_asia <carpeta con xyz_JP225.json y xyz_KR200.json> [carpeta del escáner]
"""

from __future__ import annotations

import json
import math
import sys

import pandas as pd

FEE = 0.00009
HALF_SPREAD = {"xyz_JP225": 6.75e-4 / 2, "xyz_KR200": 0.12e-4 / 2}
CASES = [("Nikkei 225", "xyz_JP225", "_N225"), ("KOSPI", "xyz_KR200", "_KS11")]


def nights(path: str) -> pd.DataFrame:
    d = json.load(open(path))
    c = pd.DataFrame(d["candles"], columns=["t", "o", "c", "v"])
    c["t"] = pd.to_datetime(c.t, unit="ms", utc=True)
    c = c.set_index("t")
    f = pd.Series({pd.Timestamp(t, unit="ms", tz="UTC"): r for t, r in d["funding"]}).sort_index()
    rows = []
    for t, r in c[c.index.hour == 6].iterrows():
        nxt = t.normalize() + pd.Timedelta(days=1)
        while nxt.weekday() >= 5:
            nxt += pd.Timedelta(days=1)
        if nxt not in c.index or t.weekday() >= 5:
            continue
        buy, sell = r.c, c.loc[nxt, "o"]
        fund = f[(f.index > t + pd.Timedelta(hours=1)) & (f.index <= nxt)].sum()
        rows.append({"dia": t.date(), "perp": sell / buy - 1, "fund": fund})
    return pd.DataFrame(rows).set_index("dia")


def tstat(x: pd.Series) -> float:
    return x.mean() / (x.std() / math.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else float("nan")


def main() -> None:
    hl = sys.argv[1]
    yf = sys.argv[2] if len(sys.argv) > 2 else "research/work/scanner"
    for name, perp, idx in CASES:
        n = nights(f"{hl}/{perp}.json")
        df = pd.read_csv(f"{yf}/{idx}.csv", index_col=0, parse_dates=True).sort_index()
        on = (df.open / df.close.shift(1) - 1)
        on.index = [d.date() for d in df.index]
        # la deriva del índice de la noche que empieza el día d es la apertura del siguiente día de bolsa
        nxt = pd.Series(on.values[1:], index=on.index[:-1])
        j = n.join(nxt.rename("idx"), how="inner").dropna()
        cost = 2 * (FEE + HALF_SPREAD[perp])
        j["net"] = j.perp - j.fund - cost
        half = j.index[len(j) // 2]
        a, b = j[j.index < half], j[j.index >= half]
        share = j.net.mean() / j.idx.mean() if j.idx.mean() > 0 else float("nan")
        ok = (len(j) >= 100 and a.net.mean() > 0 and b.net.mean() > 0 and tstat(j.net) > 2 and share >= 0.5)
        print(f"\n=== {name}: {perp.replace('_', ':')} · {len(j)} noches ({j.index[0]} a {j.index[-1]}) · coste {cost * 1e4:.1f} pb")
        print(f"índice {j.idx.mean() * 1e4:+.1f} pb/noche · perpetuo bruto {j.perp.mean() * 1e4:+.1f} · funding {j.fund.mean() * 1e4:+.2f} · "
              f"neto {j.net.mean() * 1e4:+.1f} (t {tstat(j.net):.2f}) · correlación {j.perp.corr(j.idx):.2f}")
        print(f"mitades: neto {a.net.mean() * 1e4:+.1f} / {b.net.mean() * 1e4:+.1f} pb · neto/índice {share:.0%} → {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
