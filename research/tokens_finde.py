"""¿Corrige o sigue la bolsa el lunes lo que el token se movió el fin de semana? (idea `tokens-fin-de-semana`, §62)

Uso:  python research/tokens_finde.py [--cache carpeta]

Regla fijada en research/ideas.json ANTES de mirar los datos (commit b089b34). Tokens del contado de OKX Europe con ≥ 0,5 M$
(17), velas de 1 h. W = token a las 09:00 NY del primer día de bolsa tras el fin de semana / token a las 16:00 NY del último día
anterior − 1. Operación de 09:00 a 11:00 NY si |W| ≥ 1 %, «seguir» o «corregir». Coste 0,40 % ida y vuelta (×1).
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

EEA = "https://eea.okx.com/api/v5"
NY = ZoneInfo("America/New_York")
HOLIDAYS = {date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25)}
MIN_VOL, THR, COST = 5e5, 0.01, 0.0040


def get(path: str, **p) -> list:
    for k in range(6):
        try:
            req = urllib.request.Request(f"{EEA}{path}?{urllib.parse.urlencode(p)}",
                                         headers={"User-Agent": "edge-lab-research"})
            with urllib.request.urlopen(req, timeout=20) as r:
                d = json.load(r)
            if d.get("code") == "0":
                return d["data"]
        except Exception:  # noqa: BLE001
            pass
        time.sleep(1 + 2 * k)
    raise SystemExit(f"OKX no responde: {path}")


def tokens() -> list[str]:
    inst = {x["instId"] for x in get("/public/instruments", instType="SPOT") if x.get("instCategory") == "3"}
    t = get("/market/tickers", instType="SPOT")
    return sorted(x["instId"] for x in t if x["instId"] in inst and x["instId"].endswith("-USDT")
                  and float(x["volCcy24h"] or 0) >= MIN_VOL)


def candles(cache: Path, inst: str) -> dict[int, float]:
    f = cache / f"{inst}.json"
    if f.exists():
        return {int(k): v for k, v in json.loads(f.read_text()).items()}
    rows, after = {}, None
    while True:
        d = get("/market/history-candles", instId=inst, bar="1H", limit=100, **({"after": after} if after else {}))
        if not d:
            break
        for c in d:
            rows[int(c[0]) // 1000] = float(c[1])  # apertura
        after = d[-1][0]
        time.sleep(0.12)
    f.write_text(json.dumps(rows))
    return rows


def at(day: date, hour: int) -> int:
    return int(datetime(day.year, day.month, day.day, hour, tzinfo=NY).timestamp())


def sessions(d0: date, d1: date) -> list[date]:
    out, d = [], d0
    while d <= d1:
        if d.weekday() < 5 and d not in HOLIDAYS:
            out.append(d)
        d += timedelta(1)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/tokens_finde"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    days = sessions(date(2026, 7, 16), date(2026, 12, 21))
    rows = []
    for inst in tokens():
        c = candles(cache, inst)
        for prev, d in zip(days, days[1:]):
            if (d - prev).days < 3:
                continue
            a, b, e = c.get(at(prev, 16)), c.get(at(d, 9)), c.get(at(d, 11))
            if a and b and e:
                rows.append({"inst": inst, "day": d, "W": b / a - 1, "R": e / b - 1})
    df = pd.DataFrame(rows)
    print(f"Tokens: {df.inst.nunique()} · fines de semana: {df.day.nunique()} · casos: {len(df)} · "
          f"con |W| ≥ 1 %: {(df.W.abs() >= THR).sum()}")
    print(f"Correlación W con R (todos): {df.W.corr(df.R):+.3f} · pendiente {np.polyfit(df.W, df.R, 1)[0]:+.3f}")
    e = df[df.W.abs() >= THR].copy()
    e["follow"] = np.sign(e.W) * e.R
    e["fade"] = -e.follow
    cut = sorted(e.day)[len(e) // 2]
    print(f"Corte entre mitades: {cut}")

    def stat(s: pd.DataFrame, col: str) -> tuple[float, float, float]:
        net = s[col] - COST
        wk = net.groupby(s.day).mean()
        t = float(wk.mean() / (wk.std(ddof=1) / np.sqrt(len(wk)))) if len(wk) > 1 and wk.std() > 0 else 0.0
        return float(net.mean()), t, float((s[col] - COST / 2).mean())

    for h, m in (("1", e.day < cut), ("2", e.day >= cut)):
        s = e[m]
        for col in ("follow", "fade"):
            n1, t, mk = stat(s, col)
            print(f"  mitad {h} {col}: n={len(s)} · bruto {s[col].mean():+.3%} · ×1 {n1:+.3%} · maker {mk:+.3%} · t {t:+.2f}")
    verdict = []
    for tr, te in ((e.day < cut, e.day >= cut), (e.day >= cut, e.day < cut)):
        col = max(("follow", "fade"), key=lambda k: e[tr][k].mean())
        s = e[te]
        n1, t, _ = stat(s, col)
        per = (s[col] - COST).groupby(s.inst)
        toks = per.mean()[per.size() >= 3]
        ok = len(s) >= 30 and n1 > 0 and t >= 2 and len(toks) > 0 and (toks > 0).mean() >= 0.5
        verdict.append(ok)
        print(f"elegido «{col}» → n={len(s)} · ×1 {n1:+.3%} · t {t:+.2f} · tokens positivos {int((toks > 0).sum())}/"
              f"{len(toks)} → {'cumple' if ok else 'no cumple'}")
    print(f"\n== Veredicto: {'PASA' if all(verdict) else 'no pasa'}")
    print("\nPor token (|W| ≥ 1 %, «corregir», bruto):")
    print(e.groupby("inst").agg(n=("fade", "size"), W_medio=("W", lambda v: v.abs().mean()),
                                corregir=("fade", "mean")).round(4).to_string())


if __name__ == "__main__":
    main()
