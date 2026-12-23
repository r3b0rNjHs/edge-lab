"""Retraso del EUR de OKX en los saltos bruscos (idea okx-eur-retraso, regla fijada el 23-12-2026).

Uso:  python research/okx_eur_retraso.py [--cache carpeta] [--desde 2026-09-01] [--hasta 2026-12-21]

Solo OKX: cuando el par en USDT salta ≥ 0,4 % en ≤ 10 s y el par en EUR se queda ≥ 0,4 % por detrás, se opera el EUR
en ese sentido (entrada con la primera operación del lado agresor entre t+1 y t+15 s; salida con la primera del lado
contrario a partir de t+5 min; 0,40 % de comisiones). Archivos públicos de operaciones de OKX (traderecords).
Aviso: sin libro no se sabe si el precio seguía disponible; pasar solo justifica un gemelo en papel con el libro real.
"""
from __future__ import annotations

import argparse
import io
import sys
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

URL = "https://www.okx.com/cdn/okex/traderecords/trades/daily/{d:%Y%m%d}/{inst}-trades-{d:%Y-%m-%d}.zip"
COINS = ("BTC", "ETH", "SOL")
JUMP, LAG, KEEP, WIN_MS, COOL_MS = 0.004, 0.004, 0.002, 10_000, 600_000
ENTRY_FROM, ENTRY_TO, HOLD = 1_000, 15_000, 300_000
COST = 0.004


def day_trades(cache: Path, inst: str, d: date) -> pd.DataFrame:
    """Operaciones de un día (hora en ms, lado, precio). Se guarda solo lo necesario, en parquet... o csv comprimido."""
    f = cache / f"{inst}_{d:%Y%m%d}.csv.gz"
    if f.exists():
        return pd.read_csv(f)
    for i in range(4):
        try:
            r = httpx.get(URL.format(d=d, inst=inst), timeout=120)
            break
        except httpx.HTTPError:
            time.sleep(3 * (i + 1))
    else:
        return pd.DataFrame(columns=["t", "side", "p"])
    if r.status_code != 200:
        pd.DataFrame(columns=["t", "side", "p"]).to_csv(f, index=False)
        return pd.DataFrame(columns=["t", "side", "p"])
    z = zipfile.ZipFile(io.BytesIO(r.content))
    df = pd.read_csv(z.open(z.namelist()[0]), usecols=["side", "price", "created_time"])
    df = df.rename(columns={"created_time": "t", "price": "p"})[["t", "side", "p"]].sort_values("t", kind="stable")
    if "USDT" in inst:  # el USDT tiene millones de filas: basta un precio cada 250 ms para ver saltos de 10 s
        df = df.groupby(df.t // 250).last().reset_index(drop=True)
    df.to_csv(f, index=False)
    return df


def trades_for(coin: str, eur: pd.DataFrame, usd: pd.DataFrame) -> list[dict]:
    if eur.empty or usd.empty:
        return []
    ut, up = usd.t.to_numpy(), usd.p.to_numpy()
    et, ep, es = eur.t.to_numpy(), eur.p.to_numpy(), eur.side.to_numpy()
    # razón EUR/USDT en cada operación en EUR (con el último USDT), para la mediana de los 30 min anteriores
    iu = np.searchsorted(ut, et, side="right") - 1
    ok = iu >= 0
    ratio = pd.Series(np.where(ok, ep / up[np.clip(iu, 0, None)], np.nan), index=pd.to_datetime(et, unit="ms"))
    med = ratio.rolling("30min").median().shift(1).to_numpy()
    out, last_sig = [], -10**18
    j0 = 0
    for k in range(len(ut)):
        t = ut[k]
        while ut[j0] < t - WIN_MS:
            j0 += 1
        r = up[k] / up[j0:k + 1].min() - 1 if up[k] >= up[j0] else up[k] / up[j0:k + 1].max() - 1
        if abs(r) < JUMP or t - last_sig < COOL_MS:
            continue
        d = 1 if r > 0 else -1
        ie = np.searchsorted(et, t, side="right") - 1
        if ie < 0 or np.isnan(med[ie]) or t - et[ie] > 3_600_000:
            continue
        exp = up[k] * med[ie]
        if d * (exp / ep[ie] - 1) < LAG:
            continue
        last_sig = t
        # entrada: primera operación agresora en ese sentido entre t+1 s y t+15 s, aún ≥ 0,2 % por detrás
        a, b = np.searchsorted(et, t + ENTRY_FROM), np.searchsorted(et, t + ENTRY_TO, side="right")
        side_in = "buy" if d > 0 else "sell"
        cand = [i for i in range(a, b) if es[i] == side_in]
        if not cand:
            out.append({"coin": coin, "t": t, "d": d, "gap": d * (exp / ep[ie] - 1), "entered": False})
            continue
        i = cand[0]
        if d * (exp / ep[i] - 1) < KEEP:
            out.append({"coin": coin, "t": t, "d": d, "gap": d * (exp / ep[ie] - 1), "entered": False})
            continue
        c = np.searchsorted(et, t + HOLD)
        side_out = "sell" if d > 0 else "buy"
        ex = next((x for x in range(c, len(et)) if es[x] == side_out), None)
        if ex is None:
            continue
        out.append({"coin": coin, "t": t, "d": d, "gap": d * (exp / ep[ie] - 1), "entered": True,
                    "wait_ms": et[i] - t, "gross": d * (ep[ex] / ep[i] - 1), "exit_ms": et[ex] - t})
    return out


def tstat(x: np.ndarray) -> float:
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/okx_eur"))
    ap.add_argument("--desde", default="2026-09-01")
    ap.add_argument("--hasta", default="2026-12-21")
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    d0, d1 = date.fromisoformat(a.desde), date.fromisoformat(a.hasta)
    days = [d0 + timedelta(i) for i in range((d1 - d0).days + 1)]
    rows = []
    for n, d in enumerate(days):
        for coin in COINS:
            eur = day_trades(a.cache, f"{coin}-EUR", d)
            usd = day_trades(a.cache, f"{coin}-USDT", d)
            for r in trades_for(coin, eur, usd):
                r["day"] = n
                rows.append(r)
        if n % 10 == 0:
            print(f"  {d}: {len(rows)} señales hasta ahora", flush=True)
    df = pd.DataFrame(rows)
    if df.empty:
        print("Sin señales. Veredicto: no pasa")
        return
    df.to_csv(a.cache / "senales.csv", index=False)
    e = df[df.entered].copy()
    e["net"] = e.gross - COST
    print(f"\nSeñales: {len(df)} · con entrada: {len(e)} · sin entrada (nadie operó o ya no iba por detrás): {len(df) - len(e)}")
    print(f"  espera mediana hasta la entrada {e.wait_ms.median() / 1000:.1f} s · hueco mediano en la señal {df.gap.median():.2%}")
    half = len(days) // 2
    res = {}
    for lab, part in (("1.ª mitad", e[e.day < half]), ("2.ª mitad", e[e.day >= half])):
        x = part.net.to_numpy()
        res[lab] = x
        if len(x):
            print(f"  {lab}: n {len(x)} · bruto {part.gross.mean():+.3%} · neto {x.mean():+.3%} · mediana {np.median(x):+.3%} · "
                  f"t {tstat(x):+.2f} · ganadoras {(x > 0).mean():.0%}")
    for coin, g in e.groupby("coin"):
        print(f"  {coin}: n {len(g)} · neto medio {g.net.mean():+.3%}")
    for lo, hi in ((0.004, 0.006), (0.006, 0.01), (0.01, 1)):
        g = e[(e.gap >= lo) & (e.gap < hi)]
        if len(g):
            print(f"  hueco {lo:.1%}-{hi:.1%}: n {len(g)} · neto medio {g.net.mean():+.3%}")
    x1, x2 = res["1.ª mitad"], res["2.ª mitad"]
    ok = (len(x1) and len(x2) and x1.mean() > 0 and x2.mean() > 0 and len(e) >= 30 and tstat(x2) >= 2 and np.median(x2) > 0)
    print(f"\nVeredicto: {'PASA (siguiente paso: gemelo en papel con el libro real)' if ok else 'no pasa'}")


if __name__ == "__main__":
    sys.exit(main())
