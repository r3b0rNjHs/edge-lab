"""¿Se pueden operar IBS y RSI(2) con 100 € en los perpetuos de Hyperliquid (xyz:XYZ100, xyz:SP500)?

Las señales salen del índice (velas diarias de Yahoo: QQQ, SPY) y se ejecutan en el perpetuo al cierre de
Nueva York. Se mide con las velas horarias de Hyperliquid (precio a las 16:00 de Nueva York) y el funding
horario: 1) si el perpetuo replica el rendimiento de cierre a cierre del índice; 2) cuánto cuestan comisiones
y funding; 3) qué queda de la ventaja histórica con esos costes.

Uso: python -m research.hl_ibs <carpeta con los JSON de Hyperliquid> [carpeta de velas de Yahoo]
"""

from __future__ import annotations

import json
import os
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from research.scanner import strategies as S
from research.scanner.strategies import ibs, rsi2, vix_spike
from research.scanner import run as R

NY = ZoneInfo("America/New_York")
# Comisiones de xyz: 2x la base (0,045 % taker) por ser HIP-3 = 0,09 %; con el "modo crecimiento" activo
# (API meta dex=xyz: growthMode "enabled" en XYZ100 y SP500, 14-12-2026) un 90 % menos: ≤ 0,009 %.
# Diferencial medido el 14-12-2026: ~0,4 pb (medio diferencial 0,2 pb) -> 0,011 %/lado con todo.
FEES = {"taker 0,09 %/lado (sin modo crecimiento)": 0.0009, "taker 0,045 %/lado": 0.00045,
        "actual: 0,009 % + medio diferencial": 0.00011}


def perp_at_ny_close(path: str) -> tuple[pd.Series, pd.Series]:
    d = json.load(open(path))
    k = pd.DataFrame(d["candles"], columns=["t", "o", "c", "v"])
    k["ts"] = pd.to_datetime(k.t, unit="ms", utc=True).dt.tz_convert(NY)
    at = k[(k.ts.dt.hour == 16) & (k.ts.dt.minute == 0)]  # apertura de la vela de las 16:00 = precio al cierre
    px = pd.Series(at.o.values, index=pd.DatetimeIndex(at.ts.dt.date))
    f = pd.DataFrame(d["funding"], columns=["t", "r"])
    f["ts"] = pd.to_datetime(f.t, unit="ms", utc=True).dt.tz_convert(NY)
    # funding acumulado hasta cada cierre de Nueva York (luego se toma la diferencia entre cierres de bolsa)
    cum = f.set_index("ts").r.cumsum()
    at_close = pd.Series(cum.reindex(at.ts, method="ffill").values, index=px.index)
    fund = at_close
    return px, fund


def main() -> None:
    hl = sys.argv[1]
    yf = sys.argv[2] if len(sys.argv) > 2 else "research/work/scanner"
    only = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
    cases = [("Nasdaq-100 IBS < 0,3", "QQQ", "xyz_XYZ100", lambda df: ibs(df, 0.3, False)),
             ("S&P 500 RSI(2) < 10 con filtro", "SPY", "xyz_SP500", lambda df: rsi2(df, 10, True)),
             # único otro par aprobado en el escáner con perpetuo equivalente en xyz (RESULTS §23)
             ("Corea (EWY) IBS < 0,3", "EWY", "xyz_EWY", lambda df: ibs(df, 0.3, False)),
             # §24: 2.º más robusto del escáner; xyz:SMH existe desde 06-2026 (idea ibs-smh-hl, §40)
             ("Semiconductores (SMH) IBS < 0,3", "SMH", "xyz_SMH", lambda df: ibs(df, 0.3, False)),
             # robustos de la ronda 4 del escáner (idea escaner-ronda4-xyz, §41)
             ("SOXL IBS < 0,1", "SOXL", "xyz_SOXL", lambda df: ibs(df, 0.1, False)),
             ("SOXL VIX alto (k 0,1)", "SOXL", "xyz_SOXL", lambda df: vix_spike(df, 0.1)),
             ("LITE VIX alto (k 0,2)", "LITE", "xyz_LITE", lambda df: vix_spike(df, 0.2)),
             ("BABA IBS < 0,2 con filtro", "BABA", "xyz_BABA", lambda df: ibs(df, 0.2, True))]
    if os.path.exists(f"{yf}/_VIX.csv"):
        S.VIX = pd.read_csv(f"{yf}/_VIX.csv", index_col=0, parse_dates=True).close
    for name, sym, perp, sig in cases:
        if only and sym not in only:
            continue
        df = pd.read_csv(f"{yf}/{sym}.csv", index_col=0, parse_dates=True).sort_index()
        pos = sig(df).fillna(0)
        held = pos.shift(1).fillna(0)
        idx_ret = df.close.pct_change()
        px, fund = perp_at_ny_close(f"{hl}/{perp}.json")
        days = px.index.intersection(df.index)  # el perpetuo cotiza 24/7: solo cierres de días de bolsa
        px, fund = px[days], fund[days].diff()
        perp_ret = px.pct_change()
        j = pd.DataFrame({"idx": idx_ret, "perp": perp_ret, "held": held, "pos": pos}).join(
            fund.rename("fund"), how="left").dropna(subset=["idx", "perp"])
        j["fund"] = j.fund.fillna(0)
        print(f"\n=== {name}: {sym} frente a {perp.replace('_', ':')} — {len(j)} días ({j.index[0].date()} a {j.index[-1].date()})")
        c = j.idx.corr(j.perp)
        te = (j.perp - j.idx).std() * 1e4
        print(f"Réplica diaria: correlación {c:.3f} · error de seguimiento {te:.1f} pb/día · "
              f"diferencia media {(j.perp - j.idx).mean() * 1e4:+.1f} pb/día · funding medio {j.fund.mean() * 1e4:+.2f} pb/día "
              f"({j.fund.mean() * 365:+.1%} anual)")
        h = j[j.held > 0]
        trades = int((j.pos.diff() > 0).sum())
        print(f"En el periodo: {trades} entradas, {len(h)} días comprado · índice {h.idx.sum():+.2%} · "
              f"perpetuo bruto {h.perp.sum():+.2%} · funding pagado {h.fund.sum():+.2%}")
        turnover = j.pos.diff().abs().fillna(0)
        for lbl, fee in FEES.items():
            net = (j.held * (j.perp - j.fund) - turnover.shift(1).fillna(0) * fee)
            print(f"   {lbl}: perpetuo neto {net.sum():+.2%}")
        # toda la historia de validación con el coste del perpetuo: comisión + funding medio + deriva media
        split = df.index[int(len(df) * R.DESIGN_FRAC)]
        drift = (j.perp - j.idx).mean()
        fmean = j.fund.mean()
        turn = pos.diff().abs().fillna(pos.abs())
        print("   Validación histórica del índice con los costes del perpetuo:")
        for lbl, fee in [("índice (coste de ETF 0,01 %)", 0.0001)] + list(FEES.items()):
            extra = 0.0 if lbl.startswith("índice") else (fmean - drift)
            r = held * (idx_ret.fillna(0) - extra) - turn.shift(1).fillna(0) * fee
            v = r[split:]
            t, p = R.monthly_t(v)
            ppy = R.periods_per_year(df.index)
            print(f"     {lbl:34s} anual {R.ann(v, ppy):+.1%} · Sharpe {R.sharpe(v, ppy):.2f} · caída {R.maxdd(v):.0%} · t {t:.2f}")
        tr = turn[split:].sum() / ((df.index[-1] - split).days / 365.25)
        bh = idx_ret.fillna(0)[split:]
        print(f"     {'mantener el índice':34s} anual {R.ann(bh, ppy):+.1%} · Sharpe {R.sharpe(bh, ppy):.2f} · caída {R.maxdd(bh):.0%}")
        print(f"     (cambios de posición al año: {tr:.0f}; días comprado: {held[split:].mean():.0%})")


if __name__ == "__main__":
    main()
