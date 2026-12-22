"""¿Los tokens de bolsa del fin de semana se adelantan a BTC? (idea tokens-finde-cripto, regla fijada el 22-12-2026).

Uso:  python research/tokens_cripto.py [--cache carpeta]

Fines de semana (del viernes 16:00 al lunes 09:30 de Nueva York). Señal de la hora h: media del rendimiento de apertura a
apertura de XQQQ y XSPY (contado de OKX Europe). Suceso si |señal| ≥ 0,5 %. Operación: BTC en la hora h+1, con un coste de
0,12 %. Sentido elegido en la primera mitad de los sucesos y probado sin tocar en la segunda. Pasa si la segunda tiene
≥ 30 sucesos, media neta > 0 y t ≥ 2.
"""
from __future__ import annotations

import argparse
import importlib.util
import statistics as S
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

_spec = importlib.util.spec_from_file_location("tf", Path(__file__).parent / "tokens_finde.py")
TF = importlib.util.module_from_spec(_spec)
_argv, sys.argv = sys.argv, sys.argv[:1]
_spec.loader.exec_module(TF)
sys.argv = _argv

START = datetime(2026, 7, 16, tzinfo=TF.NY)
THR, COST = 0.005, 0.0012


def weekend(ts: int) -> bool:
    t = datetime.fromtimestamp(ts, TF.NY)
    wd, hm = t.weekday(), t.hour + t.minute / 60
    return (wd == 4 and hm >= 16) or wd in (5, 6) or (wd == 0 and hm < 9.5)


def ret(c: dict[int, float], ts: int) -> float | None:
    a, b = c.get(ts), c.get(ts + 3600)
    return b / a - 1 if a and b else None


def tstat(x: list[float]) -> float:
    return S.mean(x) / (S.stdev(x) / len(x) ** 0.5) if len(x) > 2 and S.stdev(x) > 0 else float("nan")


def show(name: str, x: list[float]) -> str:
    if not x:
        return f"{name}: n 0"
    return f"{name}: n {len(x)} · neta {S.mean(x):+.3%} · mediana {S.median(x):+.3%} · t {tstat(x):+.2f}"


def corr(a: list[float], b: list[float]) -> float:
    ma, mb = S.mean(a), S.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den if den else float("nan")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, default=Path("data/research_cache/tokens_finde"))
    cache = ap.parse_args().cache
    cache.mkdir(parents=True, exist_ok=True)
    q, s = TF.candles(cache, "XQQQ-USDT"), TF.candles(cache, "XSPY-USDT")
    btc, eth = TF.candles(cache, "BTC-USDT"), TF.candles(cache, "ETH-USDT")
    hours = sorted(h for h in q if h >= START.timestamp() and weekend(h) and weekend(h + 3600))
    rows = []
    for h in hours:
        rq, rs = ret(q, h), ret(s, h)
        nb, ne, bb = ret(btc, h + 3600), ret(eth, h + 3600), ret(btc, h)
        if None in (rq, rs, nb, bb):
            continue
        tok_next = [r for r in (ret(q, h + 3600), ret(s, h + 3600)) if r is not None]
        rows.append({"h": h, "sig": (rq + rs) / 2, "btc_next": nb, "eth_next": ne, "btc_now": bb,
                     "tok_next": S.mean(tok_next) if len(tok_next) == 2 else None})
    if not rows:
        raise SystemExit("Sin datos")
    weeks = len({(datetime.fromtimestamp(r["h"], TF.NY) - timedelta(days=4)).isocalendar()[:2] for r in rows})
    print(f"Horas de fin de semana con datos: {len(rows)} · fines de semana: {weeks} · "
          f"{datetime.fromtimestamp(rows[0]['h'], TF.NY):%d-%m-%Y} → {datetime.fromtimestamp(rows[-1]['h'], TF.NY):%d-%m-%Y}")
    print(f"Informativo · correlación en la misma hora (tokens h, BTC h): {corr([r['sig'] for r in rows], [r['btc_now'] for r in rows]):+.2f}")
    print(f"Informativo · tokens h → BTC h+1: {corr([r['sig'] for r in rows], [r['btc_next'] for r in rows]):+.2f}")
    rb = [r for r in rows if r["tok_next"] is not None]
    print(f"Informativo · BTC h → tokens h+1: {corr([r['btc_now'] for r in rb], [r['tok_next'] for r in rb]):+.2f}")

    ev = [r for r in rows if abs(r["sig"]) >= THR]
    half = len(ev) // 2
    d1, d2 = ev[:half], ev[half:]
    print(f"\nSucesos (|señal| ≥ {THR:.1%}): {len(ev)} · primera mitad {len(d1)} · segunda {len(d2)}")
    if len(d1) < 3:
        print("Veredicto: no pasa (sin sucesos suficientes)")
        return
    sign = lambda r: 1 if r["sig"] > 0 else -1  # noqa: E731
    seguir1 = [sign(r) * r["btc_next"] - COST for r in d1]
    contra1 = [-sign(r) * r["btc_next"] - COST for r in d1]
    side = 1 if S.mean(seguir1) >= S.mean(contra1) else -1
    print(show("  diseño, seguir", seguir1))
    print(show("  diseño, en contra", contra1))
    print(f"  elegido: {'seguir' if side == 1 else 'en contra'}")
    val = [side * sign(r) * r["btc_next"] - COST for r in d2]
    print(show("  VALIDACIÓN (BTC h+1)", val))
    ve = [side * sign(r) * r["eth_next"] - COST for r in d2 if r["eth_next"] is not None]
    print(show("  informativo, ETH h+1 en validación", ve))
    ok = len(val) >= 30 and S.mean(val) > 0 and tstat(val) >= 2
    print(f"\nVeredicto: {'PASA' if ok else 'no pasa'}")


if __name__ == "__main__":
    main()
