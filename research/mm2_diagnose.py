"""Diagnóstico de Microtransacciones v2 con los datos reales del VPS (registro + velas de 1 minuto de OKX).

Uso en el VPS (desde ~/edge-lab):  .venv/bin/python research/mm2_diagnose.py [carpeta] [--estrategia market_maker_v3]

Lo que vimos en la revisión del 15-12-2026 (330 operaciones, −8,6 %): gana el 85 % de las veces +0,11 % y pierde
el 15 % −1,19 % (los stops). Para empatar haría falta acertar el 92 %. Hipótesis a comprobar aquí:

1. Los stops llegan cuando entramos CONTRA un movimiento que ya estaba en marcha (comprar mientras cae).
2. Los stops vienen en rachas: tras un stop, el siguiente en la misma moneda es más probable.
3. El stop a −1 % y la salida a los 10 min no son los mejores: otro nivel perdería menos en total.

Método (fijado antes de ver los resultados):
- El precio de cada minuto sale de las velas públicas de 1 minuto de OKX (no hace falta haberlo grabado).
- Simulación conservadora: si en el mismo minuto se tocan el objetivo y el stop, cuenta el stop; el stop se ejecuta
  con el mismo deslizamiento medio que tuvieron los stops reales; comisiones de OKX (0,02 % maker, 0,05 % taker).
- Primero se simula la configuración actual y se compara con lo que pasó de verdad (calibración): lo que importa
  son las DIFERENCIAS entre variantes, no su valor absoluto.
- Una variante solo cuenta como mejora si mejora en LAS DOS mitades de la muestra (anti-sobreajuste). Aun así
  es un diseño: la v3 se valida después en papel con datos nuevos.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

_args = [a for a in sys.argv[1:]]
STRATEGY = "market_maker_v2"
if "--estrategia" in _args:
    i = _args.index("--estrategia")
    STRATEGY = _args[i + 1]
    del _args[i:i + 2]
ROOT = Path(_args[0]) if _args else Path("data")
EXTRA = [60, 240]  # minutos que se deja la orden al precio de empate tras el tiempo máximo (sección 9)
MAKER, TAKER = 0.0002, 0.0005
STOPS = [0.005, 0.0075, 0.01, 0.015, 0.02, 0.03]
HOLDS = [5, 10, 30, 60]  # minutos
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


def fetch_1m(inst: str, t0: float, t1: float) -> pd.DataFrame:
    """Velas de 1 minuto de OKX entre t0 y t1 (segundos), paginando hacia atrás."""
    rows, after = {}, str(int(t1 * 1000) + 60_000)
    while True:
        q = urllib.parse.urlencode({"instId": inst, "bar": "1m", "limit": "100", "after": after})
        for attempt in range(5):
            try:
                req = urllib.request.Request(f"https://www.okx.com/api/v5/market/history-candles?{q}",
                                             headers={"User-Agent": "Mozilla/5.0 (edge-lab)"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = json.load(r).get("data", [])
                break
            except Exception:  # noqa: BLE001 — reintento con espera ante límites o cortes
                time.sleep(1 + attempt * 2)
        else:
            raise SystemExit(f"OKX no responde para {inst}")
        if not data:
            break
        for c in data:
            rows[int(c[0]) // 1000] = (float(c[1]), float(c[2]), float(c[3]), float(c[4]))
        after = data[-1][0]
        if int(after) / 1000 < t0:
            break
        time.sleep(0.15)
    df = pd.DataFrame.from_dict(rows, orient="index", columns=["o", "h", "l", "c"]).sort_index()
    return df[(df.index >= t0 - 1800) & (df.index <= t1 + 3600 * 26)]


def load_trips() -> pd.DataFrame:
    led = sqlite3.connect(f"file:{ROOT / 'ledger.sqlite'}?mode=ro", uri=True)
    t = pd.read_sql_query("SELECT * FROM round_trips WHERE strategy=? AND status='closed' ORDER BY entry_ts",
                          led, params=(STRATEGY,))
    if t.empty:
        raise SystemExit(f"No hay operaciones cerradas de {STRATEGY}")
    t["side"] = np.where(t["note"].str.startswith("long"), 1, -1)
    t["exit"] = t["note"].str.split().str[1].str.replace("taker-", "", regex=False)
    t["usd_size"] = t["qty"] * t["entry_px"]
    t["usd"] = t["net_ret"] * t["usd_size"]
    return t.reset_index(drop=True)


def path_after(c: pd.DataFrame, ts: float, minutes: int) -> pd.DataFrame:
    """Velas desde el minuto SIGUIENTE a la entrada (dentro del minuto de entrada no se sabe el orden)."""
    m = int(ts // 60 * 60)
    return c.loc[m + 60: m + 60 * minutes]


def simulate(row, c: pd.DataFrame, target: float, stop: float, hold: int, slip: float,
             same_minute: bool = True, extra: int = 0) -> tuple[float, str]:
    """Resultado neto de una entrada con objetivo (maker) y stop/tiempo (taker).

    same_minute=False (objetivos distintos del real): no se usa lo que pasó dentro del minuto de entrada, porque no
    sabemos si el objetivo nuevo se habría tocado; empieza en el minuto siguiente (conservador)."""
    e, s = row.entry_px, row.side
    if same_minute and row.exit == "maker" and (row.exit_ts - row.entry_ts) < 60 - row.entry_ts % 60:
        return row.gross_ret - 2 * MAKER, "maker"  # cerró dentro del mismo minuto: eso sí lo sabemos
    p = path_after(c, row.entry_ts, hold + extra)
    tgt = e * (1 + s * target)
    even = e * (1 + s * 2 * MAKER)  # precio de empate: cubre las dos comisiones maker
    t_lim = int(row.entry_ts // 60 * 60) + 60 * hold
    stp = e * (1 - s * stop)
    for ts_k, k in p.iterrows():
        late = extra and ts_k > t_lim  # pasado el tiempo máximo: la orden límite baja al precio de empate
        goal = even if late else tgt
        hit_stop = k.l <= stp if s > 0 else k.h >= stp
        hit_tgt = k.h > goal if s > 0 else k.l < goal  # una orden límite solo se llena si el precio la atraviesa
        if hit_stop:  # conservador: si coinciden en el minuto, gana el stop
            return -stop - slip - MAKER - TAKER, "stop"
        if hit_tgt:
            return (0.0, "empate") if late else (target - 2 * MAKER, "maker")
    if p.empty:
        return np.nan, "sin datos"
    return s * (p.c.iloc[-1] / e - 1) - MAKER - TAKER - slip / 2, "tiempo"


def main() -> None:
    t = load_trips()
    span = (t.exit_ts.max() - t.entry_ts.min()) / 3600
    print(f"Periodo: {span:.1f} h · {len(t)} operaciones · resultado {t.usd.sum():+.2f} $ · "
          f"ganadoras {(t.net_ret > 0).mean():.0%}")
    maker_g = t[t.exit == "maker"].gross_ret
    target = float(maker_g.median()) if len(maker_g) else 0.0015
    stops_real = t[t.exit == "stop"].gross_ret
    slip = float(max(0.0, -stops_real.mean() - 0.01)) if len(stops_real) else 0.0
    print(f"Objetivo medio (cierres maker): {target:+.3%} · deslizamiento medio de los stops: {slip:.3%}")
    win, loss = t[t.net_ret > 0].net_ret.mean(), t[t.net_ret <= 0].net_ret.mean()
    if loss < 0:
        print(f"Para empatar hace falta acertar el {-loss / (win - loss):.1%} (ahora {(t.net_ret > 0).mean():.1%})")

    candles = {}
    for inst in t.inst.unique():
        sub = t[t.inst == inst]
        candles[inst] = fetch_1m(inst, sub.entry_ts.min() - 1800, min(time.time(), sub.exit_ts.max() + 25 * 3600))
        print(f"  velas {inst}: {len(candles[inst])}")

    # --- 1. ¿Entramos contra un movimiento ya en marcha? ----------------------------------------------------------
    for w in (1, 5, 15):
        vals = []
        for r in t.itertuples():
            c = candles[r.inst]
            m = int(r.entry_ts // 60 * 60)
            before = c.loc[m - 60 * w: m - 60]
            vals.append(-r.side * (before.c.iloc[-1] / before.o.iloc[0] - 1) if len(before) else np.nan)
        t[f"contra{w}"] = vals  # > 0: el precio venía moviéndose CONTRA nuestra posición (comprar mientras cae)
    print("\n== 1. Movimiento de los minutos ANTES de entrar, en contra de nuestra posición (> 0 = íbamos contra)")
    for w in (1, 5, 15):
        col = f"contra{w}"
        d = t.dropna(subset=[col]).copy()
        if len(d) < 30:
            continue
        d["tercil"] = pd.qcut(d[col].rank(method="first"), 3, labels=["a favor", "neutro", "en contra"])
        g = d.groupby("tercil", observed=True).agg(n=("usd", "size"), mov_min=(col, "min"), mov_max=(col, "max"),
                                                   stops=("exit", lambda x: (x == "stop").mean()),
                                                   neto=("net_ret", "mean"), usd=("usd", "sum"))
        print(f"-- ventana {w} min\n{g.round(4)}")

    # --- 2. Markout: el precio después de entrar ----------------------------------------------------------------
    print("\n== 2. Movimiento a nuestro favor tras entrar (cierre de vela), por tipo de cierre")
    for w in (1, 5, 15):
        vals = []
        for r in t.itertuples():
            p = path_after(candles[r.inst], r.entry_ts, w)
            vals.append(r.side * (p.c.iloc[-1] / r.entry_px - 1) if len(p) else np.nan)
        t[f"mk{w}"] = vals
    print(t.groupby("exit")[["mk1", "mk5", "mk15"]].mean().round(4))

    # --- 3. Rachas ------------------------------------------------------------------------------------------------
    print("\n== 3. ¿Vienen los stops en rachas? (misma moneda, la operación anterior acabó hace ≤ 15 min)")
    t = t.sort_values("entry_ts").reset_index(drop=True)
    prev_stop, prev_same_side = [], []
    for i, r in t.iterrows():
        prev = t[(t.inst == r.inst) & (t.exit_ts <= r.entry_ts) & (t.exit_ts >= r.entry_ts - 900)].tail(1)
        prev_stop.append(None if prev.empty else bool(prev.exit.iloc[0] == "stop"))
        prev_same_side.append(None if prev.empty else bool(prev.side.iloc[0] == r.side))
    t["prev_stop"], t["prev_same"] = prev_stop, prev_same_side
    base = (t.exit == "stop").mean()
    after = t[t.prev_stop == True]  # noqa: E712
    print(f"  probabilidad de stop en general: {base:.1%} (n={len(t)})")
    print(f"  justo después de otro stop:      {(after.exit == 'stop').mean():.1%} (n={len(after)})")
    same = after[after.prev_same == True]  # noqa: E712
    print(f"    … y en el mismo lado:          {(same.exit == 'stop').mean():.1%} (n={len(same)})")

    # --- 4. Variantes de stop y tiempo máximo ---------------------------------------------------------------------
    print("\n== 4. Stop y tiempo máximo: resultado neto total simulado (en % sumado de todas las operaciones)")
    half = t.entry_ts.median()
    res, rows = {}, []
    for stop in STOPS:
        for hold in HOLDS:
            out = [simulate(r, candles[r.inst], target, stop, hold, slip) for r in t.itertuples()]
            net = np.array([o[0] for o in out])
            kinds = pd.Series([o[1] for o in out])
            res[(stop, hold)] = net
            rows.append({"stop": f"{stop:.2%}", "max_min": hold, "neto_total": np.nansum(net),
                         "mitad_1": np.nansum(net[t.entry_ts < half]), "mitad_2": np.nansum(net[t.entry_ts >= half]),
                         "aciertos": (kinds == "maker").mean(), "stops": (kinds == "stop").mean()})
    tab = pd.DataFrame(rows)
    print(tab.round(4).to_string(index=False))
    cur = res[(0.01, 10)]
    real = t.net_ret.sum()
    print(f"  calibración: configuración actual simulada {np.nansum(cur):+.3f} frente a la real {real:+.3f}")
    cur1, cur2 = np.nansum(cur[t.entry_ts < half]), np.nansum(cur[t.entry_ts >= half])
    better = tab[(tab.mitad_1 > cur1) & (tab.mitad_2 > cur2)]
    print("  mejoran en LAS DOS mitades frente a la actual (1 %, 10 min):",
          "ninguna" if better.empty else ", ".join(f"{a} / {b} min" for a, b in zip(better.stop, better.max_min)))

    # --- 5. Filtro de tendencia -----------------------------------------------------------------------------------
    print("\n== 5. Filtro de tendencia: no entrar si el precio de los últimos 5 min iba en contra más de X")
    d = t.dropna(subset=["contra5"])
    rows = []
    for q in (None, 0.9, 0.8, 0.67, 0.5):
        thr = np.inf if q is None else float(d.contra5.quantile(q))
        keep = d[d.contra5 <= thr]
        rows.append({"umbral": "sin filtro" if q is None else f"{thr:+.3%}", "se_quedan": len(keep),
                     "neto_total": keep.net_ret.sum(), "mitad_1": keep[keep.entry_ts < half].net_ret.sum(),
                     "mitad_2": keep[keep.entry_ts >= half].net_ret.sum(),
                     "stops": (keep.exit == "stop").mean(), "neto_medio": keep.net_ret.mean()})
    print(pd.DataFrame(rows).round(4).to_string(index=False))
    print("  (quitar entradas supone que las demás no cambian; es una aproximación)")

    # --- 6. Spread al entrar ----------------------------------------------------------------------------------------
    print("\n== 6. Spread en el momento de entrar (terciles): ¿un spread mayor compensa los saltos?")
    d = t.dropna(subset=["ideal_ret"]).copy()
    if len(d) >= 30:
        d["tercil"] = pd.qcut(d.ideal_ret.rank(method="first"), 3, labels=["bajo", "medio", "alto"])
        g = d.groupby("tercil", observed=True).agg(n=("usd", "size"), spread_min=("ideal_ret", "min"),
                                                   spread_max=("ideal_ret", "max"),
                                                   stops=("exit", lambda x: (x == "stop").mean()),
                                                   neto=("net_ret", "mean"), usd=("usd", "sum"))
        print(g.round(4))

    # --- 7. Hora del día -------------------------------------------------------------------------------------------
    print("\n== 7. Por franja horaria (UTC = hora de Canarias en invierno)")
    t["franja"] = pd.cut(pd.to_datetime(t.entry_ts, unit="s").dt.hour, [-1, 5, 11, 17, 23],
                         labels=["00-06", "06-12", "12-18", "18-24"])
    print(t.groupby("franja", observed=True).agg(n=("usd", "size"), stops=("exit", lambda x: (x == "stop").mean()),
                                                 neto=("net_ret", "mean"), usd=("usd", "sum")).round(4))

    # --- 8. Objetivo mayor ----------------------------------------------------------------------------------------
    print("\n== 8. Objetivo de cierre mayor que el spread (con los stops que mejor salieron)")
    rows = []
    for mult in (1.0, 1.5, 2.0, 3.0):
        for stop, hold in ((0.01, 10), (0.02, 30), (0.03, 30)):
            out = [simulate(r, candles[r.inst], target * mult, stop, hold, slip, same_minute=mult == 1.0)
                   for r in t.itertuples()]
            net = np.array([o[0] for o in out])
            kinds = pd.Series([o[1] for o in out])
            rows.append({"objetivo": f"{target * mult:.3%}", "stop": f"{stop:.0%}", "max_min": hold,
                         "neto_total": np.nansum(net), "mitad_1": np.nansum(net[t.entry_ts < half]),
                         "mitad_2": np.nansum(net[t.entry_ts >= half]), "aciertos": (kinds == "maker").mean(),
                         "neto_medio": np.nanmean(net)})
    print(pd.DataFrame(rows).round(4).to_string(index=False))
    print("  (con objetivo ×1 se usa lo que pasó de verdad dentro del minuto; con objetivos mayores no, por eso la")
    print("   comparación justa es entre objetivos mayores, o entre ×1 y los demás con cautela)")

    # --- 9. Al acabarse el tiempo: ¿cerrar a mercado o dejar la orden al precio de empate? ------------------------
    print("\n== 9. Al acabarse el tiempo: cerrar a mercado (actual) o bajar el objetivo al precio de empate y esperar")
    print("   (el stop sigue puesto; si tampoco se llega al empate en el tiempo extra, se cierra a mercado)")
    rows = []
    for stop, hold in ((0.01, 5), (0.01, 10), (0.03, 10), (0.03, 30)):
        base = None
        for extra in [0] + EXTRA:
            out = [simulate(r, candles[r.inst], target, stop, hold, slip, extra=extra) for r in t.itertuples()]
            net = np.array([o[0] for o in out])
            kinds = pd.Series([o[1] for o in out])
            m1, m2 = np.nansum(net[t.entry_ts < half]), np.nansum(net[t.entry_ts >= half])
            if extra == 0:
                base = (m1, m2)
            rows.append({"stop": f"{stop:.0%}", "max_min": hold,
                         "al_acabar": "mercado" if extra == 0 else f"empate +{extra} min",
                         "neto_total": np.nansum(net), "mitad_1": m1, "mitad_2": m2,
                         "maker": (kinds == "maker").mean(), "empate": (kinds == "empate").mean(),
                         "a_mercado": (kinds == "tiempo").mean(), "stops": (kinds == "stop").mean(),
                         "mejora_2_mitades": "" if extra == 0 else ("sí" if m1 > base[0] and m2 > base[1] else "no")})
    print(pd.DataFrame(rows).round(4).to_string(index=False))
    print("  (a_mercado = cierres a ciegas por tiempo; si casi no hay, la regla apenas importa)")

    # --- 10. ¿Y sin stop? ¿Qué habría pasado con las operaciones que acabaron en stop si se hubieran aguantado? -----
    print("\n== 10. Sin stop: aguantar la posición hasta el objetivo, o hasta el empate pasados 30 min, como mucho N horas")
    print("   (al final del plazo se cierra a mercado; solo se usan operaciones con N horas de velas después)")
    last = {i: c.index.max() for i, c in candles.items()}
    rows = []
    for hours in (1, 4, 24):
        mins = hours * 60
        ok = np.array([last[r.inst] >= r.entry_ts + 60 * (mins + 1) for r in t.itertuples()])
        base = [simulate(r, candles[r.inst], target, 0.03, 30, slip) for r in t[ok].itertuples()]
        for label, stop, hold, extra in (("v3 actual: stop 3 %, 30 min", 0.03, 30, 0),
                                         ("sin stop, objetivo", 9.0, mins, 0),
                                         ("sin stop, empate tras 30 min", 9.0, 30, mins - 30)):
            out = base if stop == 0.03 else [simulate(r, candles[r.inst], target, stop, hold, slip, extra=extra)
                                              for r in t[ok].itertuples()]
            net = np.array([o[0] for o in out])
            kinds = pd.Series([o[1] for o in out])
            h1 = t[ok].entry_ts.values < half
            rows.append({"plazo": f"{hours} h", "variante": label, "n": int(ok.sum()), "neto_total": np.nansum(net),
                         "mitad_1": np.nansum(net[h1]), "mitad_2": np.nansum(net[~h1]),
                         "ganan": (net > 0).mean(), "peor": np.nanmin(net) if len(net) else np.nan,
                         "cierre_por_plazo": (kinds == "tiempo").mean(),
                         "media_de_esos": np.nanmean(net[(kinds == "tiempo").values]) if (kinds == "tiempo").any() else np.nan})
    print(pd.DataFrame(rows).round(4).to_string(index=False))
    print("  (peor = la peor operación sola; media_de_esos = cómo acaban las que no llegan ni al objetivo ni al empate)")


if __name__ == "__main__":
    main()
