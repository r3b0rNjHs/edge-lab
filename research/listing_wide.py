"""Listados ampliados: Binance + Bybit con precios de Binance/Bybit (idea listados-ampliado, regla fijada antes).

Uso (desde la raíz del repositorio):
    python research/listing_wide.py --copia ../edge-lab-backup [--cache /tmp/listing_wide]
Necesita el historial de anuncios de Bybit que recoge el VPS (edge-lab-backup/externos/bybit_anuncios.jsonl).
Precios: perpetuo de Binance (velas de 1 min de data.binance.vision); si no hay, perpetuo de Bybit (operaciones de
public.bybit.com agregadas a 1 min). Ver la regla completa en research/ideas.json (listados-ampliado).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import binance_klines, binance_symbols, bybit_announcements, bybit_trades  # noqa: E402
from research.funding_extreme import daily_t  # noqa: E402
from research.listing_binance import announcements as binance_announcements  # noqa: E402

HS = {"15 min": 15 * 60, "1 h": 3600, "4 h": 4 * 3600, "24 h": 24 * 3600}
LAG = 120
COST = 0.0020


def events(copia: Path, cache: Path) -> pd.DataFrame:
    b = binance_announcements(cache)
    b = b.assign(src="binance")[["ts", "sym", "kind", "src", "title"]]
    y = bybit_announcements(copia)
    y = y[y.tipo.notna()].explode("monedas")
    y = pd.DataFrame({"ts": y.t.map(lambda x: x.timestamp()), "sym": y.monedas, "kind": y.tipo, "src": "bybit",
                      "title": y.title})
    ev = pd.concat([b, y], ignore_index=True).sort_values("ts")
    return ev.drop_duplicates(["sym", "src"]).reset_index(drop=True)  # primer anuncio de cada moneda en cada exchange


def _day(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")


def minute_prices(sym: str, t: float, binance: set[str], cache: Path) -> tuple[str, pd.Series] | None:
    """Cierres por minuto (índice: inicio del minuto, en s) desde 75 min antes hasta 26 h después del anuncio."""
    d0 = _day(t - 75 * 60)
    d1 = _day(t + 26 * 3600)
    for cand in (f"{sym}USDT", f"1000{sym}USDT"):
        if cand in binance:
            k = binance_klines(cand, "1m", d0, d1, cache)
            if not k.empty:
                s = pd.DataFrame({"o": k.open.values, "c": k.close.values},
                                 index=((k.index - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(seconds=1)).astype(int))
                return "binance", s
    parts = []
    day = datetime.fromisoformat(d0)
    while day.strftime("%Y-%m-%d") <= d1:
        tr = bybit_trades(f"{sym}USDT", day.strftime("%Y-%m-%d"), cache)
        if not tr.empty:
            parts.append(tr[["timestamp", "price"]])
        day += timedelta(days=1)
    if not parts:
        return None
    tr = pd.concat(parts)
    tr["m"] = (tr.timestamp.astype(float) // 60 * 60).astype(int)
    g = tr.sort_values("timestamp").groupby("m").price
    return "bybit", pd.DataFrame({"o": g.first(), "c": g.last()})


def measure(ev: pd.DataFrame, cache: Path) -> pd.DataFrame:
    p = cache / "listing_wide_moves.csv"
    if p.exists():
        return pd.read_csv(p)
    binance = set(binance_symbols(cache))
    out = []
    for k, r in enumerate(ev.itertuples()):
        t = float(r.ts)
        try:
            got = minute_prices(r.sym, t, binance, cache)
        except Exception as e:  # noqa: BLE001
            print(f"  {r.sym}: {type(e).__name__}")
            got = None
        if got is not None:
            venue, m = got
            before = int(t // 60 * 60) - 600
            e_min = int((t + LAG) // 60 * 60) + (60 if (t + LAG) % 60 else 0)
            if before in m.index and e_min in m.index:
                entry = m.at[e_min, "o"]
                row = {"ts": t, "sym": r.sym, "kind": r.kind, "src": r.src, "venue": venue, "entry": entry}
                pre, last = int(t // 60 * 60) - 3600, int(t // 60 * 60) - 60
                row["pre_60m"] = m.at[last, "c"] / m.at[pre, "o"] - 1 if pre in m.index and last in m.index else np.nan
                for name, h in HS.items():
                    x = e_min + h - 60  # minuto que cierra a entrada + h (o el último anterior con operaciones)
                    sub = m.loc[(m.index <= x) & (m.index >= x - 600)]
                    row[name] = sub.c.iloc[-1] / entry - 1 if len(sub) else np.nan
                out.append(row)
        if k % 50 == 0:
            print(f"  {k + 1}/{len(ev)} {pd.Timestamp(t, unit='s'):%d/%m/%Y} {r.sym}: medidos {len(out)}", flush=True)
    d = pd.DataFrame(out)
    d.to_csv(p, index=False)
    return d


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--copia", type=Path, default=Path("../edge-lab-backup"))
    ap.add_argument("--cache", type=Path, default=Path("/tmp/listing_wide"))
    a = ap.parse_args()
    a.cache.mkdir(parents=True, exist_ok=True)
    ev = events(a.copia, a.cache)
    print(f"Sucesos (primer anuncio por moneda y exchange): {len(ev)} · Binance {int((ev.src == 'binance').sum())} · "
          f"Bybit {int((ev.src == 'bybit').sum())}")
    d = measure(ev, a.cache)
    print(f"Medidos (perpetuo que ya cotizaba 10 min antes): {len(d)} · precios de Binance "
          f"{int((d.venue == 'binance').sum())}, de Bybit {int((d.venue == 'bybit').sum())} · desde "
          f"{pd.Timestamp(d.ts.min(), unit='s'):%d/%m/%Y}")
    cut = d.ts.median()
    print(f"Corte entre mitades: {pd.Timestamp(cut, unit='s'):%d/%m/%Y}")
    configs = [(side, h) for side in (1, -1) for h in HS]
    name = lambda c: f"{'largo' if c[0] > 0 else 'corto'} {c[1]}"  # noqa: E731
    rows = []
    for c in configs:
        for k, msk in ((1, d.ts <= cut), (2, d.ts > cut)):
            s = d[msk & d[c[1]].notna()]
            r = c[0] * s[c[1]]
            tt, _ = daily_t(pd.DataFrame({"t": s.ts, "px": r, "fund": 0.0}), COST)
            rows.append({"config": name(c), "mitad": k, "n": len(s), "media_neta_%": (r - COST).mean() * 100,
                         "mediana_%": (r - COST).median() * 100, "t_diario": tt})
    g = pd.DataFrame(rows)
    print("\n== Por configuración y mitad (costes ×1)")
    print(g.to_string(index=False, float_format=lambda v: f"{v:+.3f}"))

    print("\n== Informativo (largo, costes ×1, no decide)")
    d["year"] = pd.to_datetime(d.ts, unit="s").dt.year
    for col, vals in (("year", sorted(d.year.unique())), ("src", ["binance", "bybit"]), ("kind", ["contado", "perpetuo"])):
        for v in vals:
            s = d[d[col] == v]
            print(f"  {col}={v}: n={len(s)} · " + " · ".join(f"{h} {(s[h] - COST).mean() * 100:+.2f} %" for h in HS))
    print(f"  Deriva de los 60 min ANTES del anuncio: media {d.pre_60m.mean() * 100:+.2f} %, "
          f"mediana {d.pre_60m.median() * 100:+.2f} %")

    verdict = []
    for tr, te in ((1, 2), (2, 1)):
        best = g[g.mitad == tr].sort_values("media_neta_%", ascending=False).iloc[0].config
        c = next(c for c in configs if name(c) == best)
        s = d[((d.ts <= cut) if te == 1 else (d.ts > cut)) & d[c[1]].notna()]
        r = c[0] * s[c[1]]
        net1, net2 = r - COST, r - 2 * COST
        tt, _ = daily_t(pd.DataFrame({"t": s.ts, "px": r, "fund": 0.0}), COST)
        gains = net1[net1 > 0]
        top = float(gains.max() / gains.sum()) if len(gains) else 1.0
        ok = net1.mean() > 0 and net2.mean() > 0 and tt >= 2 and len(s) >= 40 and net1.median() > 0 and top <= 0.25
        verdict.append(ok)
        print(f"\n{tr}→{te}: elegida «{best}» → en {te}: n={len(s)} · ×1 {net1.mean() * 100:+.3f} % · "
              f"×2 {net2.mean() * 100:+.3f} % · mediana {net1.median() * 100:+.3f} % · t diario {tt:+.2f} · "
              f"mayor suceso {top:.0%} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("  Límites: precios de Binance/Bybit (no de Hyperliquid); entrada a los 2 min del anuncio; 5 pb de"
          " deslizamiento por lado supuestos, probablemente más en monedas pequeñas tras un anuncio.")


if __name__ == "__main__":
    main()
