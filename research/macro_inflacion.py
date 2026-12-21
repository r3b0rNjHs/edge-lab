"""¿Sube BTC antes de los datos de inflación PCE e IPP? (regla `inflacion-previa-cripto`, 21-12-2026; RESULTS §65).

Mismo método que §49 (`research/macro_previa.py`). Fechas: research/recolectar.py fred-fechas (desde el VPS) →
<copia>/externos/bls_fechas.csv, con los tipos cpi, empleo, pce e ipp.
    python -m research.macro_inflacion ~/edge-lab-backup
"""
from __future__ import annotations

import os
import sys

import pandas as pd

from research.macro_previa import after_returns, bh, coinbase, judge, p_two, t_of, welch_t, window_returns


def main() -> None:
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/edge-lab-backup")
    dates = pd.read_csv(os.path.join(root, "externos", "bls_fechas.csv"))
    dates["dia"] = pd.to_datetime(dates.dia)
    dates = dates[dates.dia >= "2016-01-04"]
    kinds = {k: sorted(dates[dates.tipo == k].dia) for k in ("cpi", "empleo", "pce", "ipp")}
    if not kinds["pce"] or not kinds["ipp"]:
        raise SystemExit("Faltan las fechas de PCE o IPP: lanza en el VPS research/recolectar.py fred-fechas <copia>/externos")
    fomc = pd.to_datetime(pd.read_csv(os.path.join(os.path.dirname(__file__), "fomc_fechas.csv")).dia)
    both = sorted(set(kinds["pce"]) | set(kinds["ipp"]))
    busy = set().union(*kinds.values()) | set(fomc) | {d + pd.Timedelta(days=1) for d in fomc}
    base_days = [d for d in pd.bdate_range("2016-01-04", max(busy)) if d not in busy]
    print(f"PCE: {len(kinds['pce'])} · IPP: {len(kinds['ipp'])} · juntos: {len(both)} · "
          f"base: {len(base_days)} días laborables sin ningún dato ni Fed")
    px = {c: coinbase(f"{c}-USD") for c in ("BTC", "ETH", "SOL")}
    base = {c: window_returns(s, base_days) for c, s in px.items()}

    results = []
    for lab, days in (("PCE", kinds["pce"]), ("IPP", kinds["ipp"]), ("PCE + IPP", both)):
        r = judge(f"BTC · 24 h antes del {lab}", window_returns(px["BTC"], days), base["BTC"])
        e = window_returns(px["ETH"], days)
        r["eth_same"] = (e.mean() - base["ETH"].mean()) * (r["mean"] - base["BTC"].mean()) > 0
        print(f"   ETH: n {len(e)} · bruta {e.mean():+.3%} (base {base['ETH'].mean():+.3%}) · "
              f"{'mismo sentido' if r['eth_same'] else 'sentido contrario'}")
        results.append(r)
    prior = [p_two(t) for t in (1.64, 1.11, -1.13, -0.02)]  # §47 Fed; §49 IPC, empleo, juntos
    keep = bh([r["p"] for r in results] + prior)
    print("\n== Veredicto (regla fijada)")
    any_ok = False
    for r, k in zip(results, keep):
        ok = r["ok_net"] and r["ok_vs"] and r["t"] >= 2 and k and r["eth_same"]
        any_ok |= ok
        print(f"  {r['name']}: {'PASA' if ok else 'no pasa'} (neta>0 en las dos mitades {r['ok_net']}, mejor que la base "
              f"{r['ok_vs']}, t {r['t']:+.2f}, BH {k}, ETH {r['eth_same']})")

    print("\n== Informativo")
    sol = window_returns(px["SOL"], both)
    print(f"  SOL 24 h antes de PCE + IPP: n {len(sol)} · bruta {sol.mean():+.3%} (base {base['SOL'].mean():+.3%})")
    aft = after_returns(px["BTC"], both)
    print(f"  BTC 24 h después de PCE + IPP: n {len(aft)} · bruta {aft.mean():+.3%} · t {t_of(aft):+.2f}")
    infl = sorted(set(both) | set(kinds["cpi"]) | set(fomc))
    allm = window_returns(px["BTC"], infl)
    print(f"  BTC 24 h antes de IPC, PCE, IPP o Fed: n {len(allm)} · bruta {allm.mean():+.3%} · t frente a base "
          f"{welch_t(allm, base['BTC']):+.2f}")
    print(f"\nVeredicto: {'pasa' if any_ok else 'no pasa'}")


if __name__ == "__main__":
    main()
