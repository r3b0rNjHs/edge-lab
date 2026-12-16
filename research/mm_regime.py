"""¿Cuándo atacar y cuándo parar en Microtransacciones? Estudio con el historial de precios de OKX.

Uso (en el VPS o en cualquier sitio con acceso a OKX, desde ~/edge-lab):
    .venv/bin/python research/mm_regime.py [--dias 30] [--monedas TRUTH,JELLYJELLY,...]

Idea del usuario (16-12-2026): la v4 gana muchas operaciones, llega una complicada que se lo come todo y vuelve a
ganar muchas. En vez de pausas a ciegas, que el bot mire cómo se está moviendo la moneda y decida cuándo operar y,
sobre todo, cuándo parar. Con las operaciones reales solo hay 6 pérdidas grandes: demasiado pocas para aprender.

Método (fijado antes de ver los resultados):
- Velas de 1 minuto de OKX de las monedas que ha elegido el escáner, los últimos N días (descarga de unos minutos;
  se guarda en data/regime_cache para no repetirla).
- Entradas simuladas cada 5 minutos, en largo y en corto, solo cuando la moneda mueve ≥ 5 M$ en 24 h (como el
  escáner). Se supone que la orden se ejecuta: el resultado absoluto es OPTIMISTA (no hay selección adversa). Sirve
  para lo que se pregunta: en qué situaciones llegan las pérdidas grandes, que dependen del camino del precio.
- Reglas de salida de la v4: objetivo al otro lado de un spread de 0,14 % (el típico de estas monedas), a los 30 min
  el objetivo baja al empate, como mucho 4 h, stop de catástrofe 10 %. Comisiones de OKX; si en un minuto se tocan
  el stop y el objetivo, cuenta el stop.
- Variables solo con velas YA CERRADAS antes de entrar: volatilidad de la última hora frente a la normal de esa
  moneda en 24 h, movimiento de 1 h y 4 h (a favor o en contra de la posición), dónde está el precio en su rango de
  24 h, volumen de la última hora frente al normal, y si está rompiendo máximos o mínimos del día.
- Validación hacia delante por bloques de días: la regla de "parar" se elige con los días anteriores y se prueba con
  el bloque siguiente, que no se usó para elegirla. Cuenta si mejora a no parar en la MAYORÍA de los bloques y en el
  total. Luego se prueba en papel con datos nuevos.
"""

from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

MAKER, TAKER = 0.0002, 0.0005
SPREAD = 0.0014
STEP_MIN = 5
HOLD_MIN, EVEN_MIN, STOP = 30, 240, 0.10
SLIP = 0.0013
MIN_VOL_USD = 5e6
BIG = -0.02
DEFAULT_COINS = ("TRUTH", "JELLYJELLY", "O", "ACT", "CAP", "RAVE", "STRN", "PI", "WLD")
FEATURES = ("vol_ratio", "favor_1h", "favor_4h", "abs_4h", "range_pos", "vol_surge", "breakout")
pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 20)


# --- datos ------------------------------------------------------------------------------------------------------
def fetch(inst: str, days: int, cache: Path) -> pd.DataFrame:
    """Velas de 1 min (o, h, l, c y volumen en USDT) de los últimos `days` días, con caché en disco."""
    cache.mkdir(parents=True, exist_ok=True)
    f = cache / f"{inst}.csv"
    t_end = time.time()
    t0 = t_end - days * 86400 - 86400  # un día más para las variables de 24 h
    old = pd.read_csv(f, index_col=0) if f.exists() else pd.DataFrame()
    rows: dict[int, tuple] = {}
    after = str(int(t_end * 1000))
    have_from = old.index.max() if len(old) else None
    while True:
        q = urllib.parse.urlencode({"instId": inst, "bar": "1m", "limit": "100", "after": after})
        for attempt in range(5):
            try:
                req = urllib.request.Request(f"https://www.okx.com/api/v5/market/history-candles?{q}",
                                             headers={"User-Agent": "Mozilla/5.0 (edge-lab)"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = json.load(r).get("data", [])
                break
            except Exception:  # noqa: BLE001 — límites de OKX o cortes: reintento con espera
                time.sleep(1 + attempt * 2)
        else:
            raise SystemExit(f"OKX no responde para {inst}")
        if not data:
            break
        for c in data:
            if c[8] == "1":  # solo velas cerradas
                rows[int(c[0]) // 1000] = (float(c[1]), float(c[2]), float(c[3]), float(c[4]), float(c[7]))
        after = data[-1][0]
        last = int(after) / 1000
        if last < t0 or (have_from is not None and last <= have_from):
            break
        time.sleep(0.12)
    new = pd.DataFrame.from_dict(rows, orient="index", columns=["o", "h", "l", "c", "usd"])
    df = pd.concat([old, new])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.to_csv(f)
    return df[df.index >= t0]


# --- variables (solo pasado) --------------------------------------------------------------------------------------
def features(c: pd.DataFrame) -> pd.DataFrame:
    """Variables por minuto calculadas con velas cerradas HASTA ese minuto incluido. La entrada se hace en el minuto
    siguiente, así que no miran al futuro."""
    r = np.log(c.c).diff()
    vol60 = r.rolling(60).std()
    f = pd.DataFrame(index=c.index)
    f["vol_ratio"] = vol60 / vol60.rolling(1440, min_periods=720).median()
    f["ret_1h"] = c.c / c.c.shift(60) - 1
    f["ret_4h"] = c.c / c.c.shift(240) - 1
    hi, lo = c.h.rolling(1440, min_periods=720).max(), c.l.rolling(1440, min_periods=720).min()
    f["range_pos"] = ((c.c - lo) / (hi - lo)).clip(0, 1)  # 0 = mínimo del día, 1 = máximo
    usd60 = c.usd.rolling(60).sum()
    f["vol_surge"] = usd60 / (c.usd.rolling(1440, min_periods=720).sum() / 24)
    f["usd_24h"] = c.usd.rolling(1440, min_periods=720).sum()
    f["new_high"] = (c.h >= hi).astype(float)
    f["new_low"] = (c.l <= lo).astype(float)
    return f


# --- simulación rápida ----------------------------------------------------------------------------------------------
def simulate(c: pd.DataFrame, i: int, side: int, stop: float = STOP, max_min: int = EVEN_MIN,
             hold_min: int = HOLD_MIN) -> tuple[float, str, int]:
    """Entrada en el cierre de la vela i (orden al mejor precio, medio spread por dentro del medio) con las reglas
    de la v4, recorriendo las velas siguientes. Devuelve (neto, cómo, minutos)."""
    mid = c.c.iat[i]
    e = mid * (1 - side * SPREAD / 2)
    tgt, even = e * (1 + side * SPREAD), e * (1 + side * 2.5 * MAKER)
    stp = e * (1 - side * stop)
    h = c.h.to_numpy()[i + 1: i + 1 + max_min]
    lo = c.l.to_numpy()[i + 1: i + 1 + max_min]
    if len(h) < max_min or i + max_min >= len(c):
        return np.nan, "sin datos", 0
    goal = np.where(np.arange(len(h)) < hold_min, tgt, even)
    hit_stop = lo <= stp if side > 0 else h >= stp
    hit_goal = h > goal if side > 0 else lo < goal
    k_stop = np.argmax(hit_stop) if hit_stop.any() else max_min
    k_goal = np.argmax(hit_goal) if hit_goal.any() else max_min
    if k_stop <= k_goal and k_stop < max_min:  # mismo minuto: gana el stop (conservador)
        return -stop - SLIP - MAKER - TAKER, "stop", k_stop + 1
    if k_goal < max_min:
        g = goal[k_goal]
        return side * (g / e - 1) - 2 * MAKER, "objetivo" if k_goal < hold_min else "empate", k_goal + 1
    return side * (c.c.iat[i + max_min] / e - 1) - MAKER - TAKER, "tiempo", max_min


def build(inst: str, c: pd.DataFrame) -> pd.DataFrame:
    f = features(c)
    out = []
    idx = np.arange(1440, len(c) - EVEN_MIN - 1, STEP_MIN)
    for i in idx:
        row = f.iloc[i]
        if not (row.usd_24h >= MIN_VOL_USD) or np.isnan(row.vol_ratio):
            continue
        for side in (1, -1):
            net, how, mins = simulate(c, i, side)
            out.append(dict(inst=inst, i=int(i), ts=int(c.index[i]), side=side, net=net, how=how, mins=mins,
                            vol_ratio=row.vol_ratio, favor_1h=side * row.ret_1h, favor_4h=side * row.ret_4h,
                            abs_4h=abs(row.ret_4h), range_pos=row.range_pos if side > 0 else 1 - row.range_pos,
                            vol_surge=row.vol_surge,
                            breakout=row.new_low if side > 0 else row.new_high))  # rompiendo EN CONTRA
    return pd.DataFrame(out)


# --- reglas de "parar" ----------------------------------------------------------------------------------------------
def candidate_rules(train: pd.DataFrame) -> list[tuple[str, str, float]]:
    """Reglas de una variable: no entrar si variable > umbral (o < umbral), con umbrales en cuantiles del
    entrenamiento."""
    rules = []
    for feat in FEATURES:
        x = train[feat].dropna()
        if x.nunique() <= 2:
            rules.append((feat, ">", 0.5))
            continue
        for q in (0.80, 0.90, 0.95, 0.98):
            rules.append((feat, ">", float(x.quantile(q))))
        for q in (0.02, 0.05, 0.10, 0.20):
            rules.append((feat, "<", float(x.quantile(q))))
    return rules


def blocked(d: pd.DataFrame, rule: tuple[str, str, float]) -> np.ndarray:
    feat, op, thr = rule
    x = d[feat].to_numpy()
    return np.nan_to_num(x > thr if op == ">" else x < thr, nan=False).astype(bool)


def rule_name(rule) -> str:
    feat, op, thr = rule
    return f"no entrar si {feat} {op} {thr:.4g}"


def walk_forward(d: pd.DataFrame, block_days: float) -> pd.DataFrame:
    """La mejor regla de los días anteriores, aplicada al bloque siguiente."""
    d = d.sort_values("ts")
    t0, t1 = d.ts.min(), d.ts.max()
    edges = np.arange(t0, t1 + 1, block_days * 86400)
    rows = []
    for k in range(1, len(edges) - 1):
        train = d[d.ts < edges[k]]
        test = d[(d.ts >= edges[k]) & (d.ts < edges[k + 1])]
        if len(train) < 500 or len(test) < 100:
            continue
        best, best_gain = None, 0.0
        for rule in candidate_rules(train):
            gain = -train.net[blocked(train, rule)].sum()  # lo que se ahorra al no entrar
            if gain > best_gain:
                best, best_gain = rule, gain
        blk = blocked(test, best) if best else np.zeros(len(test), bool)
        rows.append(dict(bloque=pd.to_datetime(edges[k], unit="s").strftime("%d-%m"), regla=rule_name(best) if best
                         else "ninguna", prueba_n=len(test), sin_parar=test.net.sum(), con_regla=test.net[~blk].sum(),
                         quita=int(blk.sum()), grandes=int((test.net < BIG).sum()),
                         grandes_evitadas=int((test.net[blk] < BIG).sum())))
    return pd.DataFrame(rows)


STOPS = (0.01, 0.02, 0.03, 0.05, 0.10)
MAX_MINS = (30, 60, 120, 240)


def exit_grid(d: pd.DataFrame, candles: dict) -> pd.DataFrame:
    """Resultado de cada entrada con cada combinación de stop y tiempo máximo (empate a los 30 min si hay tiempo)."""
    out = {}
    for stop in STOPS:
        for mx in MAX_MINS:
            out[f"stop {stop:.0%} · máx {mx} min"] = [simulate(candles[r.inst], r.i, r.side, stop, mx, min(HOLD_MIN, mx))[0]
                                                       for r in d.itertuples()]
    return pd.DataFrame(out, index=d.index)


def exit_walk_forward(d: pd.DataFrame, g: pd.DataFrame, block_days: float) -> pd.DataFrame:
    edges = np.arange(d.ts.min(), d.ts.max() + 1, block_days * 86400)
    rows = []
    for k in range(1, len(edges) - 1):
        tr = (d.ts < edges[k]).to_numpy()
        te = ((d.ts >= edges[k]) & (d.ts < edges[k + 1])).to_numpy()
        if tr.sum() < 500 or te.sum() < 100:
            continue
        best = g[tr].sum().idxmax()
        rows.append(dict(bloque=pd.to_datetime(edges[k], unit="s").strftime("%d-%m"), elegida=best,
                         v4=g.loc[te, "stop 10% · máx 240 min"].sum(), elegida_resultado=g.loc[te, best].sum(),
                         mejor_a_posteriori=g[te].sum().idxmax()))
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=30)
    ap.add_argument("--monedas", default=",".join(DEFAULT_COINS))
    ap.add_argument("--bloque", type=float, default=None, help="días por bloque de validación")
    ap.add_argument("--datos", default="data")
    a = ap.parse_args()
    cache = Path(a.datos) / "regime_cache"
    parts, candles = [], {}  # las mismas velas que usa build (los índices i apuntan a ellas)
    for coin in a.monedas.split(","):
        inst = f"{coin.strip()}-USDT-SWAP"
        try:
            c = fetch(inst, a.dias, cache)
        except SystemExit as e:
            print(f"  {inst}: {e}")
            continue
        if len(c) < 3000:
            print(f"  {inst}: pocas velas ({len(c)}), se salta")
            continue
        b = build(inst, c)
        candles[inst] = c
        print(f"  {inst}: {len(c)} velas · {len(b)} entradas simuladas")
        parts.append(b)
    d = pd.concat(parts).dropna(subset=["net"]).reset_index(drop=True)
    d.to_csv(Path(a.datos) / "mm_regime.csv", index=False)
    days = (d.ts.max() - d.ts.min()) / 86400

    print(f"\n{len(d)} entradas simuladas en {days:.1f} días · suma {d.net.sum():+.2f} · media {d.net.mean():+.4%} · "
          f"ganan {(d.net > 0).mean():.1%} · pérdidas grandes (< −2 %): {int((d.net < BIG).sum())} "
          f"({(d.net < BIG).mean():.2%})")
    print("(optimista en absoluto: se supone que todas las órdenes se ejecutan; lo útil es comparar situaciones)")
    print("\n== 0. Cómo acaban\n", d.groupby("how").net.agg(["size", "mean", "sum"]).round(4).to_string())
    print("\n-- por moneda\n", d.groupby("inst").agg(n=("net", "size"), media=("net", "mean"), suma=("net", "sum"),
                                                     grandes=("net", lambda x: int((x < BIG).sum()))).round(4).to_string())

    print("\n== 1. Cada variable por quintiles: resultado medio y % de pérdidas grandes")
    print("   vol_ratio: volatilidad de la última hora / la normal · favor_Xh: movimiento previo A FAVOR de la posición"
          "\n   range_pos: 1 = precio en el extremo a favor del rango de 24 h · vol_surge: volumen de 1 h / el normal"
          "\n   breakout: 1 = está rompiendo el máximo (cortos) o el mínimo (largos) de 24 h, en contra")
    for feat in FEATURES:
        x = d[feat]
        if x.nunique() <= 2:
            g = d.groupby(x).agg(n=("net", "size"), media=("net", "mean"), grandes=("net", lambda s: (s < BIG).mean()))
        else:
            q = pd.qcut(x.rank(method="first"), 5, labels=["q1 (bajo)", "q2", "q3", "q4", "q5 (alto)"])
            g = d.groupby(q, observed=True).agg(desde=(feat, "min"), hasta=(feat, "max"), n=("net", "size"),
                                               media=("net", "mean"), grandes=("net", lambda s: (s < BIG).mean()))
        print(f"-- {feat}\n{g.round(4).to_string()}")

    block = a.bloque or max(1.0, round(days / 6, 1))
    print(f"\n== 2. Validación hacia delante (bloques de {block:g} días): la regla elegida con el pasado, en el futuro")
    wf = walk_forward(d, block)
    if wf.empty:
        print("  pocos datos para validar; prueba con más días")
    else:
        print(wf.round(3).to_string(index=False))
        better = int((wf.con_regla > wf.sin_parar).sum())
        print(f"\n  Mejora en {better} de {len(wf)} bloques · total sin parar {wf.sin_parar.sum():+.3f} · con regla "
              f"{wf.con_regla.sum():+.3f} · pérdidas grandes evitadas {wf.grandes_evitadas.sum()} de "
              f"{wf.grandes.sum()}")
    print("  Regla fijada: cuenta si mejora en la mayoría de bloques y en el total. Si se repite la misma regla en"
          " casi todos los bloques, es buena señal (estable).")

    print("\n== 3. Cuándo salir de una operación que va mal: stop y tiempo máximo (mismas entradas)")
    g = exit_grid(d, candles)
    ok = g.notna().all(axis=1)
    d, g = d[ok], g[ok]
    half = d.ts.median()
    tab = pd.DataFrame({"suma": g.sum(), "mitad_1": g[(d.ts <= half).to_numpy()].sum(),
                        "mitad_2": g[(d.ts > half).to_numpy()].sum(), "grandes": (g < BIG).sum(),
                        "peor": g.min()}).sort_values("suma", ascending=False)
    print(tab.round(3).to_string())
    print(f"\n-- validación hacia delante (bloques de {block:g} días): la combinación elegida con el pasado")
    ew = exit_walk_forward(d, g, block)
    print(ew.round(3).to_string(index=False))
    if len(ew):
        print(f"  Mejora a la v4 (stop 10 %, 4 h) en {int((ew.elegida_resultado > ew.v4).sum())} de {len(ew)} bloques"
              f" · total v4 {ew.v4.sum():+.3f} · elegida {ew.elegida_resultado.sum():+.3f}")


if __name__ == "__main__":
    main()
