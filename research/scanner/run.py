"""Escáner universal: cada familia de estrategias en cada mercado, con validación honesta.

Protocolo (fijado antes de ver resultados):
1. Cada mercado se parte en DISEÑO (primer 60 % de su historia) y VALIDACIÓN (último 40 %).
2. Para cada par (mercado, familia) se elige UNA variante de parámetros: la de mayor Sharpe neto en diseño.
3. Solo esa variante se mide en validación. Prueba: t de las rentabilidades mensuales netas (unilateral).
4. Corrección por pruebas múltiples: Benjamini-Hochberg al 10 % sobre TODOS los pares probados. Así, al
   probar cientos de combinaciones, se controla la proporción de "ganadoras" que lo son por suerte.
5. Se aprueba un par si: diseño > 0, validación significativa tras la corrección y Sharpe de validación
   mayor que el de simplemente mantener el activo (si no, la "ventaja" es solo estar comprado).
Costes por lado (comisión + deslizamiento, conservador): índices/sectores/bonos 0,02 %, materias primas
0,03 %, divisas 0,01 %, cripto 0,10 %, Hyperliquid 0,09 %. Sin coste de financiación (limitación).
Limitación: los futuros continuos de Yahoo (=F) no están ajustados por el cambio de contrato.

Prueba confirmatoria: solo los mercados con >= 3 años de validación (los demás, p. ej. Hyperliquid con
~1 año, no tienen potencia estadística y solo restarían; se muestran aparte como exploratorios).

Uso: python -m research.scanner.run   → research/work/scanner/resultados.csv y tabla en pantalla
"""

from __future__ import annotations

import json
import math
import os
import warnings

import numpy as np
import pandas as pd

from . import strategies as S
from .strategies import FAMILIES, OPEN_BASED, ROUND2, ROUND3, SESSION_ONLY, US_ONLY

warnings.filterwarnings("ignore")
D = os.path.join(os.path.dirname(__file__), "..", "work", "scanner")
# coste por lado según el instrumento con el que se operaría (comisión + medio spread):
# índices con micro futuros CME/Eurex 0,003 %; ETFs (sectores, bonos, países) 0,01 %; materias primas con
# micro futuros 0,015 %; divisas con micro futuros 0,01 %; cripto en OKX 0,10 %; Hyperliquid 0,09 %.
COST = {"indice": 0.00003, "sector": 0.0001, "bonos": 0.0001, "materia": 0.00015, "materia_fin": 0.00003, "divisa": 0.0001,
        "cripto": 0.0010, "hyperliquid": 0.0009,
        # ronda 3: acciones en el perpetuo de Hyperliquid con modo crecimiento (0,009 %) + medio diferencial
        # de impacto medido el 14-12-2026 (1-9 pb) -> 0,04 % por lado; MSTR sin modo crecimiento -> 0,10 %
        "accion": 0.0004,
        # ronda 5 (idea divisas-hl): perpetuos de divisas de Hyperliquid, 0,009 % + medio diferencial de impacto
        # medido el 17-12-2026; el coste por par está en FX_COST
        "divisa_hl": 0.00025}
FX_COST = {"DK_EURUSD": 0.00022, "DK_USDJPY": 0.000225, "DK_GBPUSD": 0.00038}
# ronda 6 (idea escaner-ronda6-xperps): X-Perps de OKX Europe, comisión taker 0,05 % + medio diferencial de la foto
# del 18-12-2026 (research/scanner/xperp_costs.json)
_XP = os.path.join(os.path.dirname(__file__), "xperp_costs.json")
XP_COST = {"XP_" + c: x["cost"] for c, x in json.load(open(_XP))["xperps"].items()} if os.path.exists(_XP) else {}
ROUND4_MARKETS = {"MRNA", "PANW", "BE", "WDC", "BABA", "BB", "LITE", "LLY", "AAOI", "NFLX", "CRWD", "GME", "IBM",
                  "COST", "IREN", "RKLB", "HIMS", "ARM", "SOXL", "SOXS", "TQQQ", "KORU", "000660.KS", "005930.KS",
                  "005380.KS", "9984.T"}
US_MARKETS = {"SPY", "QQQ", "IWM", "DIA", "XLE", "XLF", "XLK", "XLV", "XLU", "VNQ", "XLI", "XLP", "XLY", "XLB",
              "SMH", "IBB", "KRE", "GDX"}
ETF_INDEX = {"EEM", "EWZ", "FXI", "EWY"}  # índices de países que solo se operan con ETF
# ronda 1: mercados y familias del primer escáner; lo demás es ronda 2. Índices nuevos de la ronda 2 con coste
# de 0,01 % por lado (futuros menos líquidos que los de la ronda 1)
ROUND1_MARKETS = {"SPY", "QQQ", "IWM", "DIA", "XLE", "XLF", "XLK", "XLV", "XLU", "VNQ", "^GDAXI", "^STOXX50E",
                  "^IBEX", "^FTSE", "^N225", "^HSI", "EEM", "EWZ", "FXI", "EWY", "TLT", "IEF", "HYG", "GC=F", "SI=F",
                  "CL=F", "NG=F", "HG=F", "ZC=F", "ZW=F", "ZS=F", "EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X",
                  "USDCHF=X"}


def open_ok(df: pd.DataFrame) -> bool:
    """La apertura de Yahoo es fiable si casi nunca es igual al cierre previo (el FTSE, por ejemplo, no lo es)."""
    same = (df.open == df.close.shift(1)).mean()
    return bool(same < 0.05)
def close_ok(df: pd.DataFrame, cls: str) -> bool:
    """En un mercado de 24 h la apertura siguiente debe ser casi igual al cierre. En las divisas de Yahoo el
    hueco mediano es de 10-30 pb: el "cierre" es una foto desfasada y crea una reversión a la media falsa
    (descubierto en la ronda 2: IBS en divisas con Sharpe 5-7, todo dentro de ese hueco)."""
    if cls not in ("divisa", "divisa_hl"):
        return True
    return bool((df.open / df.close.shift(1) - 1).abs().median() < 0.0005)


# familias que usan máximo y mínimo del día: en futuros de materias primas el cierre de Yahoo es la
# liquidación (horas antes del fin de sesión), así que el máximo/mínimo no corresponden al mismo periodo
HIGH_LOW_BASED = {"IBS (cierre en mínimos)", "cierre bajo mínimos de n días"}
OVERNIGHT_CLASSES = {"indice", "sector", "bonos", "accion"}  # sesión con apertura y cierre reales (no 24 h)
DESIGN_FRAC = 0.6
FDR_Q = 0.10


def periods_per_year(idx: pd.DatetimeIndex) -> float:
    return len(idx) / max(1e-9, (idx[-1] - idx[0]).days / 365.25)


def sharpe(r: pd.Series, ppy: float) -> float:
    r = r.dropna()
    return float(r.mean() / r.std() * math.sqrt(ppy)) if len(r) > 20 and r.std() > 0 else float("nan")


def ann(r: pd.Series, ppy: float) -> float:
    r = r.dropna()
    return float((1 + r).prod() ** (ppy / max(1, len(r))) - 1) if len(r) else float("nan")


def maxdd(r: pd.Series) -> float:
    eq = (1 + r.fillna(0)).cumprod()
    return float((eq / eq.cummax() - 1).min())


def monthly_t(r: pd.Series) -> tuple[float, float]:
    m = r.dropna().resample("ME").sum()
    m = m[m != 0] if (m != 0).sum() >= 12 else m
    if len(m) < 12 or m.std() == 0:
        return float("nan"), 1.0
    t = m.mean() / m.std() * math.sqrt(len(m))
    p = 0.5 * math.erfc(t / math.sqrt(2))  # unilateral, normal (n grande)
    return float(t), float(p)


def strategy_returns(df: pd.DataFrame, fn, params: dict, kind: str, cost: float) -> pd.Series:
    if kind == "ret":
        r = fn(df, **params)
        return r - 2 * cost
    pos = fn(df, **params).fillna(0)
    ret = df.close.pct_change().fillna(0)
    held = pos.shift(1).fillna(0)
    turnover = pos.diff().abs().fillna(pos.abs())
    return held * ret - turnover.shift(1).fillna(0) * cost


def benjamini_hochberg(p: np.ndarray, q: float) -> np.ndarray:
    n = len(p)
    order = np.argsort(p)
    thresh = q * (np.arange(1, n + 1) / n)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    ok = np.zeros(n, bool)
    ok[order[:k]] = True
    return ok


def main() -> None:
    meta = json.load(open(os.path.join(D, "meta.json")))
    if "^VIX" in meta:
        S.VIX = pd.read_csv(os.path.join(D, meta["^VIX"]["file"]), index_col=0, parse_dates=True).close
    rows, excluded = [], []
    for sym, m in meta.items():
        if m["class"] == "señal":
            continue
        df = pd.read_csv(os.path.join(D, m["file"]), index_col=0, parse_dates=True).sort_index()
        df = df[~df.index.duplicated()]
        if len(df) < 250:
            continue
        ppy = periods_per_year(df.index)
        split = df.index[int(len(df) * DESIGN_FRAC)]
        cost = COST["sector"] if sym in ETF_INDEX else COST[m["class"]]
        if sym == "MSTR":
            cost = 0.0010
        cost = FX_COST.get(sym, cost)
        cost = XP_COST.get(sym, cost)
        if m["class"] == "indice" and m["source"] == "yahoo" and sym not in ROUND1_MARKETS:
            cost = 0.0001
        if not close_ok(df, m["class"]):
            excluded.append(sym)
            continue
        good_open = open_ok(df)
        bh = df.close.pct_change()
        for fam, (fn, grid, kind) in FAMILIES.items():
            if fam in OPEN_BASED and (m["class"] not in OVERNIGHT_CLASSES or not good_open):
                continue
            if fam in HIGH_LOW_BASED and m["class"] in ("materia", "materia_fin"):
                continue
            if fam in US_ONLY and not (sym in US_MARKETS or m["class"] == "accion"):
                continue
            if fam in SESSION_ONLY and m["class"] not in OVERNIGHT_CLASSES:
                continue
            best, best_sh = None, -np.inf
            for params in grid:
                r = strategy_returns(df, fn, params, kind, cost)
                sh = sharpe(r[:split], ppy)
                if sh > best_sh:
                    best, best_sh, best_r = params, sh, r
            if best is None:
                continue
            val = best_r[split:]
            t, p = monthly_t(val)
            rows.append({
                "mercado": sym, "nombre": m["name"], "clase": m["class"], "operable": m["trade"], "familia": fam,
                "parametros": json.dumps(best, ensure_ascii=False), "desde": df.index[0].date(),
                "corte": split.date(), "sharpe_diseño": round(best_sh, 2),
                "sharpe_valid": round(sharpe(val, ppy), 2), "anual_valid": round(ann(val, ppy), 4),
                "caida_valid": round(maxdd(val), 3), "sharpe_mantener_valid": round(sharpe(bh[split:], ppy), 2),
                "anual_mantener_valid": round(ann(bh[split:], ppy), 4), "t_valid": round(t, 2), "p_valid": p,
                "exposicion": round(float((best_r[split:] != 0).mean()), 2),
                "valid_años": round((df.index[-1] - split).days / 365.25, 1),
                "ronda": 6 if sym.startswith("XP_") else 5 if m["class"] == "divisa_hl" else 4 if sym in ROUND4_MARKETS else 3 if (fam in ROUND3 or m["class"] == "accion") else
                         1 if (sym in ROUND1_MARKETS or m["source"] != "yahoo") and fam not in ROUND2 else 2,
            })
    res = pd.DataFrame(rows)
    print("Excluidos por datos no fiables (cierre desfasado):", ", ".join(excluded) or "ninguno")
    res["confirmatorio"] = res.valid_años >= 3
    res["fdr_ok"] = False
    conf = res.confirmatorio
    res.loc[conf, "fdr_ok"] = benjamini_hochberg(res.loc[conf, "p_valid"].fillna(1).to_numpy(), FDR_Q)
    res["aprobado"] = res.fdr_ok & (res.sharpe_diseño > 0) & (res.sharpe_valid > res.sharpe_mantener_valid.clip(lower=0))
    res = res.sort_values(["aprobado", "fdr_ok", "t_valid"], ascending=False)
    res.to_csv(os.path.join(D, "resultados.csv"), index=False)
    for rnd in (1, 2, 3, 4, 5, 6):
        sub = res[res.ronda == rnd]
        print(f"Ronda {rnd}: {len(sub)} pares, {int(sub.fdr_ok.sum())} significativos y {int(sub.aprobado.sum())} aprobados "
              "con la corrección sobre TODO (rondas 1-6)")
    print("10 menores p de validación:", ", ".join(f"{r.mercado}/{r.familia} p={r.p_valid:.4f}"
                                               for r in res[res.confirmatorio].nsmallest(10, "p_valid").itertuples()))

    print(f"Exploratorios (< 3 años de validación, sin prueba formal): {int((~conf).sum())} pares; "
          f"con p < 0,05: {int((res[~conf].p_valid < 0.05).sum())}")
    res_all, res = res, res[conf]
    n = len(res)
    naive = int((res.p_valid < 0.05).sum())
    print(f"Pares confirmatorios: {n} ({res.mercado.nunique()} mercados × {res.familia.nunique()} familias)")
    print(f"Con p < 0,05 sin corregir: {naive} (por puro azar se esperarían ~{n * 0.05:.0f})")
    print(f"Significativos tras Benjamini-Hochberg al {FDR_Q:.0%}: {int(res.fdr_ok.sum())}")
    print(f"Aprobados (además diseño > 0 y mejor que mantener): {int(res.aprobado.sum())}\n")
    cols = ["mercado", "nombre", "familia", "parametros", "sharpe_diseño", "sharpe_valid", "anual_valid",
            "caida_valid", "sharpe_mantener_valid", "t_valid", "exposicion", "fdr_ok", "aprobado"]
    with pd.option_context("display.width", 250, "display.max_colwidth", 40):
        print(res[cols].head(30).to_string(index=False))
        print("\nPor familia (validación): Sharpe medio, % de mercados con Sharpe > 0 y > mantener")
        g = res.groupby("familia").agg(sharpe_medio=("sharpe_valid", "mean"),
                                       positivos=("sharpe_valid", lambda s: (s > 0).mean()),
                                       mejor_que_mantener=("sharpe_valid", lambda s: np.nan),
                                       n=("sharpe_valid", "size"))
        g["mejor_que_mantener"] = res.assign(b=res.sharpe_valid > res.sharpe_mantener_valid).groupby("familia").b.mean()
        print(g.round(2).sort_values("sharpe_medio", ascending=False).to_string())
        print("\nPor clase de activo (validación):")
        print(res.groupby("clase").agg(sharpe_medio=("sharpe_valid", "mean"), positivos=("sharpe_valid", lambda s: (s > 0).mean()),
                                       n=("sharpe_valid", "size")).round(2).to_string())


if __name__ == "__main__":
    main()
