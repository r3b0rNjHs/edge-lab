"""Altas de contado de Upbit y Binance operadas en el contado de OKX Europe (idea listado-contado-okx-eea).

Regla fijada antes en research/ideas.json. Uso (desde la raíz del repositorio):
    python research/listing_spot_eea.py --copia ../edge-lab-backup [--cache /tmp/listing_spot]
Sucesos: los de research/listing_spot.py (§39), solo Upbit y Binance. Precio: velas de 1 min del par <MONEDA>-USDT del
contado de OKX (mismo libro que OKX Europe), que ya cotizaba 10 min antes del aviso y existe hoy en OKX Europe.
Largo 1 h, coste 0,70 % (taker los dos lados).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from research.funding_extreme import daily_t  # noqa: E402
from research.listing_binance import okx_candles  # noqa: E402
from research.listing_spot import LAG, events  # noqa: E402

H = 3600
COST = 0.0070  # 0,35 % taker × 2 (comisiones de la cuenta del usuario, Lv1)
COST_MAKER_IN = 0.0055  # 0,20 % maker al entrar + 0,35 % taker al salir (informativo)


def eea_spot_pairs() -> set[str]:
    d = httpx.get("https://eea.okx.com/api/v5/public/instruments", params={"instType": "SPOT"}, timeout=30).json()
    return {x["instId"] for x in d["data"] if x.get("state") == "live" and x.get("quoteCcy") == "USDT"}


def measure(ev: pd.DataFrame, pairs: set[str], cache: Path) -> pd.DataFrame:
    p = cache / "listing_spot_eea_moves.csv"
    if p.exists():
        return pd.read_csv(p)
    out = []
    for k, r in enumerate(ev.itertuples()):
        inst, t = f"{r.sym}-USDT", float(r.ts)
        row = {"ts": t, "sym": r.sym, "src": r.src, "krw": r.krw, "en_eea": inst in pairs, "medido": False}
        if inst in pairs:
            try:
                m = okx_candles(inst, "1m", t - 15 * 60, t + LAG + H + 300)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                print(f"  {inst}: {type(e).__name__}")
                m = None
            before = int(t // 60 * 60) - 600
            e_min = int((t + LAG) // 60 * 60) + (60 if (t + LAG) % 60 else 0)
            x = e_min + H - 60
            if m is not None and not m.empty and before in m.index and e_min in m.index:
                sub = m.loc[(m.index <= x) & (m.index >= x - 600)]
                if len(sub):
                    row.update(medido=True, entry=m.at[e_min, "o"], ret=sub.c.iloc[-1] / m.at[e_min, "o"] - 1)
        out.append(row)
        if k % 50 == 0:
            print(f"  {k + 1}/{len(ev)} {pd.Timestamp(t, unit='s'):%d/%m/%Y} {r.src} {r.sym}: "
                  f"medidos {sum(o['medido'] for o in out)}", flush=True)
    d = pd.DataFrame(out)
    d.to_csv(p, index=False)
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--copia", type=Path, default=Path("../edge-lab-backup"))
    ap.add_argument("--cache", type=Path, default=Path("/tmp/listing_spot"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    ev = events(a.copia, a.cache)
    ev = ev[ev.src.isin(["upbit", "binance"])].reset_index(drop=True)
    pairs = eea_spot_pairs()
    print(f"Sucesos Upbit y Binance: {len(ev)} (upbit {int((ev.src == 'upbit').sum())}, binance "
          f"{int((ev.src == 'binance').sum())}) · pares en USDT en el contado de OKX Europe hoy: {len(pairs)}")
    all_ = measure(ev, pairs, a.cache)
    d = all_[all_.medido.astype(bool)].copy()
    print("\n== Cobertura")
    for s in ("upbit", "binance"):
        x = all_[all_.src == s]
        print(f"  {s}: {len(x)} sucesos · par en OKX Europe hoy {int(x.en_eea.sum())} · ya cotizaba 10 min antes "
              f"(medidos) {int(x.medido.astype(bool).sum())}")
    if d.empty:
        print("Sin sucesos medidos.")
        return
    cut = d.ts.median()
    print(f"Medidos {len(d)} · {pd.Timestamp(d.ts.min(), unit='s'):%d/%m/%Y} → "
          f"{pd.Timestamp(d.ts.max(), unit='s'):%d/%m/%Y} · corte {pd.Timestamp(cut, unit='s'):%d/%m/%Y}")

    print("\n== Largo 1 h, coste 0,70 % (regla)")
    halves = []
    for k, msk in ((1, d.ts <= cut), (2, d.ts > cut)):
        s = d[msk]
        net = s.ret - COST
        tt, _ = daily_t(pd.DataFrame({"t": s.ts, "px": s.ret, "fund": 0.0}), COST)
        halves.append(net.mean())
        print(f"  mitad {k}: n={len(s)} · media neta {net.mean() * 100:+.2f} % · mediana {net.median() * 100:+.2f} % "
              f"· t diario {tt:+.2f}")
    net = d.ret - COST
    t_all, _ = daily_t(pd.DataFrame({"t": d.ts, "px": d.ret, "fund": 0.0}), COST)
    gains = net[net > 0]
    print(f"  total: n={len(d)} · media neta {net.mean() * 100:+.2f} % · mediana {net.median() * 100:+.2f} % · "
          f"t diario {t_all:+.2f} · mayor suceso {gains.max() / gains.sum() if len(gains) else 1:.0%} de las ganancias")

    print("\n== Informativo (no decide)")
    for label, msk in (("upbit", d.src == "upbit"), ("binance", d.src == "binance"),
                       ("upbit con KRW", (d.src == "upbit") & (d.krw.astype(str) == "True")),
                       ("upbit sin KRW", (d.src == "upbit") & (d.krw.astype(str) == "False"))):
        s = d[msk]
        if len(s):
            print(f"  {label}: n={len(s)} · neta {(s.ret - COST).mean() * 100:+.2f} % · mediana "
                  f"{(s.ret - COST).median() * 100:+.2f} %")
    d["year"] = pd.to_datetime(d.ts, unit="s").dt.year
    for y, s in d.groupby("year"):
        print(f"  año {y}: n={len(s)} · neta {(s.ret - COST).mean() * 100:+.2f} %")
    print(f"  Con maker al entrar (0,55 %): media neta {(d.ret - COST_MAKER_IN).mean() * 100:+.2f} %")

    ok = all(h > 0 for h in halves) and net.median() > 0 and t_all >= 2
    print(f"\n== Veredicto: {'PASA' if ok else 'no pasa'} (medias de las dos mitades > 0, mediana > 0, t ≥ 2)")
    print("  Límites: pares que existen hoy en OKX Europe (los retirados no cuentan); velas de 1 min, sin libro;"
          " entrada a los 2 min del aviso; precios del contado global de OKX, que comparte libro con OKX Europe.")


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
