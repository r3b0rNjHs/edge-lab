"""Las 7 de acciones por mitades (2011-18 / 2019-26) y con umbrales vecinos (RESULTS §199, 31-12-2026). Uso: python research/acciones_mitades.py"""
import sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
from contra_mantener import PAPER, trades_ibs, trades_ibs_sma, trades_rev, daily, summary
from scanner.data import yahoo
NB = {"ibs": (0.1, 0.2, 0.3, 0.4), "ibs200": (0.1, 0.2, 0.3), "rev": (-1.0, -1.5, -2.0)}
for name, sym, kind, thr in PAPER:
    df = yahoo(sym); df = df[df.index >= "2011-01-01"]
    bh = df["close"].pct_change().fillna(0.0)
    print(f"\n{name} ({sym}) umbral {thr}")
    for t in NB[kind]:
        tr = {"ibs": lambda: trades_ibs(df, t), "ibs200": lambda: trades_ibs_sma(df, t), "rev": lambda: trades_rev(df, z=t)}[kind]()
        r, pos = daily(df, tr, 0.001)
        row = []
        for lo, hi in ((2011, 2018), (2019, 2026)):
            m = (df.index.year >= lo) & (df.index.year <= hi)
            s, b = summary(r[m]), summary(bh[m])
            n = sum(1 for a, _ in tr if lo <= a.year <= hi)
            row.append(f"{lo}-{hi % 100}: {s['anual']:+6.1%} Sh {s['sharpe']:5.2f} (mant {b['sharpe']:4.2f}) n={n:3d}")
        yrs = (1 + r).groupby(r.index.year).prod() - 1
        print(f"  {'*' if t == thr else ' '} {t:+.1f}  " + " | ".join(row) + f" | años >0: {(yrs > 0).sum()}/{len(yrs)}")
