"""¿Aguantan las IBS la comisión del contado de OKX Europe? (idea `ibs-contado-okx`, RESULTS §59)

Uso:  python research/contado_ibs.py

Regla fijada en research/ideas.json ANTES de ejecutar (commit 6bb495f): las 6 reglas en marcha, velas diarias de Yahoo
2016-2026, comprado de cierre a cierre sin funding. Coste por lado 0,01 / 0,05 / 0,10 / 0,20 %. PASA cada estrategia si con
0,20 % conserva ≥ 2/3 del rendimiento anual con 0,01 % y Sharpe ≥ 0,7, en el total y en 2016-2020 y 2021-2026 por separado.
"""

from __future__ import annotations

import json
import urllib.request

import numpy as np
import pandas as pd

FEES = (0.0001, 0.0005, 0.0010, 0.0020)


def daily(sym: str) -> pd.DataFrame:
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}"
           f"?period1=1451606400&period2=1798000000&interval=1d")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
        d = json.load(r)["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    df = pd.DataFrame({"h": q["high"], "l": q["low"], "c": q["close"]},
                      index=pd.to_datetime(d["timestamp"], unit="s").normalize()).dropna()
    return df[~df.index.duplicated(keep="last")]


def ibs(df: pd.DataFrame, thr: float) -> pd.Series:
    x = (df.c - df.l) / (df.h - df.l)
    return (x < thr) & (df.h > df.l)


def rev(df: pd.DataFrame, thr: float) -> pd.Series:
    r = df.c.pct_change()
    sd = r.rolling(20).std()  # 20 rentabilidades, hoy incluida (como reversal_z)
    return (r / sd) < thr


def vix(v: pd.DataFrame, thr: float) -> pd.Series:
    return v.c / v.c.rolling(10).mean() > thr


def stats(held: pd.Series, ret: pd.Series, fee: float) -> tuple[float, float, int]:
    """held[t] = comprado al cierre de t (cobra ret[t+1])."""
    h = held.astype(float)
    pnl = h.shift(1).fillna(0) * ret - h.diff().abs().fillna(h.iloc[0]) * fee
    years = len(pnl) / 252
    ann = (1 + pnl).prod() ** (1 / years) - 1
    sh = pnl.mean() / pnl.std() * np.sqrt(252) if pnl.std() > 0 else 0.0
    trades = int((h.diff() > 0).sum())
    return float(ann), float(sh), round(trades / years)


def main() -> None:
    data = {s: daily(s) for s in ("QQQ", "EWY", "INTC", "SOXL", "TSLA", "^VIX")}
    strats = {
        "IBS QQQ < 0,3": ("QQQ", ibs(data["QQQ"], 0.3)),
        "IBS EWY < 0,3": ("EWY", ibs(data["EWY"], 0.3)),
        "IBS INTC < 0,1": ("INTC", ibs(data["INTC"], 0.1)),
        "IBS SOXL < 0,1": ("SOXL", ibs(data["SOXL"], 0.1)),
        "Reversión TSLA z < −1,5": ("TSLA", rev(data["TSLA"], -1.5)),
        "VIX alto → SOXL": ("SOXL", vix(data["^VIX"], 1.1)),
    }
    rows, verdict = [], {}
    for name, (sym, sig) in strats.items():
        px = data[sym].c
        sig = sig.reindex(px.index).fillna(False)
        ret = px.pct_change().fillna(0)
        ok_all = True
        for per, m in (("2016-2026", px.index >= "2016-01-01"), ("2016-2020", px.index < "2021-01-01"),
                       ("2021-2026", px.index >= "2021-01-01")):
            res = {f: stats(sig[m], ret[m], f) for f in FEES}
            base, spot = res[0.0001], res[0.0020]
            ok = base[0] > 0 and spot[0] >= base[0] * 2 / 3 and spot[1] >= 0.7
            ok_all &= ok
            rows.append({"estrategia": name, "periodo": per, "op/año": base[2],
                         **{f"{f * 100:.2f}%": f"{res[f][0]:+.1%} (S {res[f][1]:.2f})" for f in FEES},
                         "cumple": "sí" if ok else "no"})
        verdict[name] = ok_all
        # comisión por lado con la que conservaría 2/3 (total)
        b = stats(sig, ret, 0.0001)[0]
        lo = next((f / 10000 for f in range(1, 61) if stats(sig, ret, f / 10000)[0] < b * 2 / 3), None)
        rows[-3]["umbral 2/3"] = f"{lo * 100:.2f}%" if lo else "> 0,60 %"
    print(pd.DataFrame(rows).fillna("").to_string(index=False))
    print("\n== Veredicto por estrategia:", {k: "PASA" if v else "no pasa" for k, v in verdict.items()})


if __name__ == "__main__":
    main()
