"""¿Perdería menos la v4 con un stop intermedio? (idea `mm-v4-stop-intermedio`, investigador 17-12-2026)

Uso:  python research/mm_stop_v4.py [carpeta con ledger.sqlite]

La auditoría del 17-12 dice que en v4, v7 y v10 entre el 93 % y el 100 % de lo perdido viene de los stops al −10 %
(5 de 109 operaciones en la v4). Aquí se simula, sobre las entradas reales únicas de la v4 y la v7, la salida de la v4
con otros niveles de stop.

Regla (fijada en research/ideas.json ANTES de ejecutar este script):
- Salida de la v4: objetivo maker hasta 30 min; de 30 min a 4 h la orden baja al empate; a las 4 h, cierre taker.
- Stops probados: 50, 100, 200, 300 y 500 pb frente a 1000 (la base). Seis configuraciones en total.
- Método conservador de mm2_diagnose: velas de 1 min de OKX desde el minuto siguiente a la entrada; si en el mismo
  minuto se tocan objetivo y stop, gana el stop; el stop paga el deslizamiento medio de los stops reales; una orden
  límite solo se llena si el precio la atraviesa. El objetivo de cada entrada es el precio límite real (rentabilidad
  bruta de las que cerraron maker; para las demás, la mediana de su moneda o la global).
- Pasa un stop si su suma neta es mejor que la del 1000 en las DOS mitades (corte por fecha de entrada), con
  comisiones ×1 y ×2, y la diferencia emparejada en el total tiene t ≥ 2. Con < 30 entradas por mitad: indicio.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from research.mm2_diagnose import fetch_1m  # noqa: E402  (velas de 1 min de OKX, paginadas)

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data")
MAKER, TAKER = 0.0002, 0.0005
STOPS_BP = [50, 100, 200, 300, 500, 1000]
BASE_BP = 1000
TARGET_MIN, MAX_MIN = 30, 240


def load_entries() -> pd.DataFrame:
    led = sqlite3.connect(f"file:{ROOT / 'ledger.sqlite'}?mode=ro", uri=True)
    t = pd.read_sql_query("SELECT * FROM round_trips WHERE strategy IN ('market_maker_v4','market_maker_v7') "
                          "AND status='closed' ORDER BY entry_ts", led)
    t["side"] = np.where(t["note"].str.startswith("long"), 1, -1)
    t["exit"] = t["note"].str.split().str[1]
    t["key"] = t.inst + "|" + t.side.astype(str) + "|" + (t.entry_ts // 5).astype(int).astype(str)
    t = t.sort_values("strategy").drop_duplicates("key")  # misma entrada en las dos versiones: una vez
    return t.sort_values("entry_ts").reset_index(drop=True)


def simulate(r, c: pd.DataFrame, target: float, stop: float, slip: float, fee_mult: float) -> tuple[float, str]:
    mk, tk = MAKER * fee_mult, TAKER * fee_mult
    if r.exit == "maker" and (r.exit_ts - r.entry_ts) < 60 - r.entry_ts % 60:
        return target - 2 * mk, "maker"  # cerró dentro del minuto de entrada: eso sí lo sabemos
    e, s = r.entry_px, r.side
    m0 = int(r.entry_ts // 60 * 60)
    p = c.loc[m0 + 60: m0 + 60 * MAX_MIN]
    tgt, even, stp = e * (1 + s * target), e * (1 + s * 2 * MAKER), e * (1 - s * stop)
    for ts_k, k in p.iterrows():
        late = ts_k > m0 + 60 * TARGET_MIN
        goal = even if late else tgt
        if (k.l <= stp) if s > 0 else (k.h >= stp):
            return -stop - slip - mk - tk, "stop"
        if (k.h > goal) if s > 0 else (k.l < goal):
            return ((2 * MAKER - 2 * mk), "empate") if late else (target - 2 * mk, "maker")
    if p.empty:
        return np.nan, "sin datos"
    return s * (p.c.iloc[-1] / e - 1) - mk - tk - slip / 2, "tiempo"


def main() -> None:
    t = load_entries()
    mk = t[t.exit == "maker"]
    med_inst = mk.groupby("inst").gross_ret.median()
    med_all = float(mk.gross_ret.median())
    t["target"] = [r.gross_ret if r.exit == "maker" else med_inst.get(r.inst, med_all) for r in t.itertuples()]
    stops = t[t.exit == "taker-stop"]
    slip = float(max(0.0, -stops.gross_ret.mean() - BASE_BP / 1e4)) if len(stops) else 0.0
    print(f"Entradas únicas v4+v7: {len(t)} · cierres reales: {t.exit.value_counts().to_dict()}")
    print(f"Objetivo mediano {med_all:+.3%} · deslizamiento medio de los stops reales {slip:.3%}")
    candles = {}
    for inst, g in t.groupby("inst"):
        candles[inst] = fetch_1m(inst, g.entry_ts.min() - 120, g.entry_ts.max() + 60 * (MAX_MIN + 2))
    half = t.entry_ts.median()
    t["mitad"] = np.where(t.entry_ts <= half, 1, 2)
    print(f"Mitades: {int((t.mitad == 1).sum())} y {int((t.mitad == 2).sum())} entradas")
    print(f"Calibración: real (neto) suma {t.net_ret.sum():+.3f}")
    out = {}
    for fm in (1, 2):
        rows = []
        for sbp in STOPS_BP:
            res = [simulate(r, candles[r.inst], r.target, sbp / 1e4, slip, fm) for r in t.itertuples()]
            net = np.array([x[0] for x in res])
            kinds = pd.Series([x[1] for x in res])
            out[(fm, sbp)] = net
            rows.append({"stop_pb": sbp, "suma": np.nansum(net), "mitad1": np.nansum(net[t.mitad == 1]),
                         "mitad2": np.nansum(net[t.mitad == 2]), "media": np.nanmean(net),
                         **{k: int((kinds == k).sum()) for k in ("maker", "empate", "stop", "tiempo", "sin datos")}})
        print(f"\n== Comisiones ×{fm}")
        print(pd.DataFrame(rows).to_string(index=False, float_format=lambda x: f"{x:+.4f}"))
    print("\n== Regla: mejor que 1000 pb en las dos mitades con ×1 y ×2, y t ≥ 2 en la diferencia emparejada (×1)")
    for sbp in STOPS_BP:
        if sbp == BASE_BP:
            continue
        ok = True
        for fm in (1, 2):
            d = out[(fm, sbp)] - out[(fm, BASE_BP)]
            for h in (1, 2):
                ok &= bool(np.nansum(d[t.mitad == h]) > 0)
        d = out[(1, sbp)] - out[(1, BASE_BP)]
        d = d[~np.isnan(d)]
        tstat = d.mean() / (d.std(ddof=1) / np.sqrt(len(d))) if len(d) > 1 and d.std() > 0 else 0.0
        print(f"  {sbp:>4} pb: dos mitades y ×2 {'sí' if ok else 'no'} · diferencia {d.sum():+.4f} "
              f"(t {tstat:+.2f}, n={len(d)}) → {'PASA' if ok and tstat >= 2 else 'no pasa'}")


if __name__ == "__main__":
    main()
