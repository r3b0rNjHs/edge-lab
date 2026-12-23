"""IBS aguantando hasta el primer día hábil del mes (idea ibs-primer-dia, regla fijada el 23-12-2026).

Uso:  python research/ibs_primer_dia.py [--cache carpeta]

Base (edge_lab/strategies/ibs.py): comprar al cierre si IBS < 0,3; mantener mientras siga < 0,3; vender al cierre del
primer día con IBS ≥ 0,3. Variante: si esa venta cae en el último día hábil del mes, se vende al cierre del primer día
hábil del mes siguiente. Diseño 60 % inicial, validación 40 % final (como §21).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scanner.data import yahoo  # noqa: E402

LO = 0.3


def positions(df: pd.DataFrame, hold_month_end: bool) -> pd.Series:
    """1 si se está comprado DURANTE el día siguiente (de cierre a cierre), decidido al cierre de cada día."""
    rng = (df.high - df.low).replace(0, np.nan)
    ibs = ((df.close - df.low) / rng).fillna(0.5).to_numpy()
    ym = df.index.to_period("M")
    last_of_month = np.r_[ym[1:] != ym[:-1], True]
    pos = np.zeros(len(df))
    held = False
    for i in range(len(df)):
        if ibs[i] < LO:
            held = True
        elif held:
            held = bool(hold_month_end and last_of_month[i])  # el último día hábil no se vende: un día más
        pos[i] = 1.0 if held else 0.0
    return pd.Series(pos, index=df.index)


def stats(df: pd.DataFrame, pos: pd.Series, fee: float) -> tuple[float, float]:
    r = df.close.pct_change().shift(-1).fillna(0)      # rentabilidad del día siguiente
    trades = pos.diff().abs().fillna(pos.iloc[0])
    pnl = pos * r - trades * fee
    total = float((1 + pnl).prod() - 1)
    sharpe = float(pnl.mean() / pnl.std() * np.sqrt(252)) if pnl.std() > 0 else float("nan")
    return total, sharpe


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/ibs_primer_dia"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    ok_all = True
    for sym in ("QQQ", "SMH"):
        f = cache / f"{sym}.csv"
        df = pd.read_csv(f, index_col=0, parse_dates=True) if f.exists() else yahoo(sym)
        df.to_csv(f)
        df = df[df.index < "2026-12-01"]
        cut = df.index[int(len(df) * 0.6)]
        base, var = positions(df, False), positions(df, True)
        extra = (var - base).clip(lower=0)
        r = df.close.pct_change().shift(-1)
        print(f"\n== {sym} ({df.index[0]:%Y-%m} → {df.index[-1]:%Y-%m}; validación desde {cut:%Y-%m-%d})")
        ok = True
        for lab, sl in (("diseño", df.index < cut), ("validación", df.index >= cut)):
            d = df[sl]
            e = r[sl][extra[sl] > 0]
            print(f"  {lab}: días añadidos {len(e)} · media {e.mean():+.3%} · ganadores {(e > 0).mean():.0%}")
            for fee in (0.0001, 0.0005):
                tb, sb = stats(d, base[sl], fee)
                tv, sv = stats(d, var[sl], fee)
                print(f"    coste {fee:.2%}/lado: base {tb:+.0%} (Sharpe {sb:.2f}) · variante {tv:+.0%} (Sharpe {sv:.2f})")
                if lab == "validación":
                    ok &= tv > tb and sv >= sb
                else:
                    ok &= tv > tb
        ok_all &= ok
        print(f"  {sym}: {'cumple' if ok else 'NO cumple'}")
    print(f"\nVeredicto: {'PASA' if ok_all else 'no pasa'}")


if __name__ == "__main__":
    main()
