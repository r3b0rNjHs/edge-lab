"""Ponerse del lado de la cola (ideas `cola-a-favor` y `cola-a-favor-cubierta`, reglas en research/ideas.json, fijadas
antes de bajar datos). Los cortos de §83, §100 y §102 los arruinan unas pocas monedas que se multiplican: aquí se compra
cada ruptura del máximo de 20 días, con stop a 2 ATR y salida en el mínimo de 10 días, en todos los perpetuos con volumen.

Control: las mismas entradas en monedas al azar que no rompen, con las mismas salidas.

Uso: python research/cola_a_favor.py bajar   (velas diarias y funding de Binance, con caché; unos minutos)
     python research/cola_a_favor.py         (el estudio)
"""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, KCOLS, _csv_from_zip, binance_symbols  # noqa: E402
from posicion_minorista import LISTED_BEFORE, OUT, fetch_funding, get, months_of, pmap, tstat  # noqa: E402

C = Path("/tmp/externos/cola")
M0, M1 = "2020-07", "2026-11"
START, END = pd.Timestamp("2020-10-05", tz="UTC"), pd.Timestamp("2026-11-30", tz="UTC")
HALF = pd.Timestamp("2024-01-01", tz="UTC")
MIN_VOL, HIGH_N, LOW_N, ATR_N, ATR_K = 10e6, 20, 10, 20, 2.0
RISK, MAX_POS, MAX_GROSS, FEE, SLIP, DRAWS = 0.005, 0.10, 1.0, 0.001, 0.005, 20
COLS = ["open", "high", "low", "close", "quote_volume"]


def fetch_klines(sym: str) -> pd.DataFrame | None:
    ms = months_of("klines", sym)
    if not ms or pd.Timestamp(ms[0] + "-01", tz="UTC") >= LISTED_BEFORE:
        return None
    parts = [_csv_from_zip(b).set_axis(KCOLS, axis=1) for m in ms if M0 <= m <= M1
             if (b := get(f"{BV}/monthly/klines/{sym}/1d/{sym}-1d-{m}.zip"))]
    if not parts:
        return None
    d = pd.concat(parts)
    t = pd.to_numeric(d.open_time)
    d.index = pd.to_datetime(t.where(t < 1e14, t // 1000), unit="ms", utc=True)
    d = d[COLS].astype(float)
    return d[~d.index.duplicated()].sort_index().assign(sym=sym)


def _part(job: tuple) -> pd.DataFrame | None:
    """Baja un trozo y lo guarda: si se corta, al repetir solo faltan los demás."""
    kind, i, xs = job
    f = C / f"{kind}_{i}_{len(xs)}.pkl"
    if not f.exists():
        got = [x for x in pmap(fetch_klines if kind == "k" else fetch_funding, xs, 24) if x is not None]
        pd.to_pickle(pd.concat(got) if got else None, f)
    return pd.read_pickle(f)


def split(kind: str, xs: list) -> pd.DataFrame:
    with ProcessPoolExecutor(4) as ex:
        return pd.concat([p for p in ex.map(_part, [(kind, i, xs[i::24]) for i in range(24)]) if p is not None])


def download() -> None:
    C.mkdir(parents=True, exist_ok=True)
    if not (C / "k.pkl").exists():
        k = split("k", [s for s in binance_symbols() if s.endswith("USDT") and s not in OUT and s.isascii()])
        k.to_pickle(C / "k.pkl")
        print("velas:", k.sym.nunique(), "monedas", len(k), flush=True)
    k = pd.read_pickle(C / "k.pkl")
    # solo los meses en que la moneda ha llegado al volumen mínimo hace poco (margen para posiciones largas)
    m = k.assign(m=k.index.strftime("%Y-%m")).groupby(["sym", "m"]).quote_volume.mean().unstack("m")
    ok = (m.ge(MIN_VOL * 0.5).T.rolling(6, min_periods=1).max().T > 0) & m.notna()
    split("f", sorted(ok.stack()[lambda x: x].index)).to_pickle(C / "f.pkl")
    print("funding:", int(ok.sum().sum()), "archivos", flush=True)


class Data:
    """Matrices día × moneda. Todo lo que decide el día i usa solo velas cerradas hasta i − 1."""

    def __init__(self) -> None:
        k = pd.read_pickle(C / "k.pkl")
        k = k[k.quote_volume > 0]  # fuera las velas congeladas de las retiradas
        w = {c: k.pivot(columns="sym", values=c) for c in COLS}
        days = pd.date_range(w["open"].index[0], w["open"].index[-1], freq="D")
        w = {c: x.reindex(days) for c, x in w.items()}
        self.days, self.syms = days, list(w["open"].columns)
        prev = w["close"].shift(1)
        tr = np.maximum(w["high"], prev.fillna(w["open"])) - np.minimum(w["low"], prev.fillna(w["open"]))
        f = pd.read_pickle(C / "f.pkl").drop_duplicates(["sym", "t"])
        # cobro de las 00:00 del día i: lo paga quien ya tenía la posición, así que va al día i − 1
        f["d"] = (f.t - pd.Timedelta(minutes=1)).dt.floor("D")
        fund = f.pivot_table(index="d", columns="sym", values="rate", aggfunc="sum").reindex(index=days, columns=self.syms)
        adv = w["quote_volume"].rolling(30, min_periods=30).mean()
        elig = (adv >= MIN_VOL) & w["close"].notna()
        brk = elig & (w["close"] > w["high"].rolling(HIGH_N, min_periods=HIGH_N).max().shift(1))
        self.o, self.lo, self.c = (w[x].to_numpy() for x in ("open", "low", "close"))
        self.atr = tr.rolling(ATR_N, min_periods=ATR_N).mean().shift(1).to_numpy()
        self.trail = w["low"].rolling(LOW_N, min_periods=1).min().shift(1).to_numpy()
        self.adv, self.elig, self.brk = (x.shift(1, fill_value=y).to_numpy() for x, y in ((adv, np.nan), (elig, False), (brk, False)))
        self.nofund = np.isnan(fund.to_numpy())
        self.fund = fund.fillna(0).to_numpy()
        self.btc = self.syms.index("BTCUSDT")


def run(D: Data, hedge: bool, mult: int = 1, rng: np.random.Generator | None = None) -> tuple:
    """Cartera diaria. Devuelve (rendimiento de la cuenta por día, operaciones, exposición por día)."""
    fee, slip, b = FEE * mult, SLIP * mult, D.btc
    i0, i1 = D.days.get_loc(START), min(D.days.get_loc(END), len(D.days) - 1)
    eq, pos, trades, rets, gross = 1.0, {}, [], [], []

    def close(j: int, i: int, px: float) -> float:
        p = pos.pop(j)
        out = p["q"] * (px - p["mark"]) - p["q"] * px * fee
        if hedge:
            out -= p["qb"] * D.c[i, b] * fee
        p["pnl"] += out
        trades.append((D.days[p["i"]], D.days[i], D.syms[j], p["pnl"] / p["eq"], p["pnl"] / p["n"], px / p["px"] - 1))
        return out

    for i in range(i0, i1 + 1):
        pnl = 0.0
        # entradas en la apertura; las posiciones de ayer se valoran a su último precio
        cand = [j for j in np.flatnonzero(D.brk[i]) if not (hedge and j == b)]
        if rng is not None:
            free = [j for j in np.flatnonzero(D.elig[i] & ~D.brk[i]) if not (hedge and j == b)]
            cand = list(rng.choice(free, min(len(cand), len(free)), replace=False)) if cand and free else []
        cand.sort(key=lambda j: -D.adv[i, j])
        used = sum(p["q"] * p["mark"] for p in pos.values())
        for j in cand:
            px, a = D.o[i, j], D.atr[i, j]
            if j in pos or not (px > 0 and a > 0):
                continue
            n = eq * min(RISK / (ATR_K * a / px), MAX_POS)
            if used + n > eq * MAX_GROSS:
                continue
            used += n
            qb = n / D.o[i, b]
            cost = n * fee * (2 if hedge else 1)
            pos[j] = {"q": n / px, "mark": px, "px": px, "n": n, "eq": eq, "i": i, "stop": px - ATR_K * a, "qb": qb,
                      "mb": D.o[i, b], "pnl": -cost}
            pnl -= cost
        gross.append(used / eq)
        for j in list(pos):
            p = pos[j]
            day = 0.0
            if hedge:  # la cobertura se valora al cierre del día, también si salta el stop
                day = -p["qb"] * (D.c[i, b] - p["mb"]) + p["qb"] * D.c[i, b] * D.fund[i, b]
                p["mb"] = D.c[i, b]
            p["pnl"] += day
            pnl += day
            if np.isnan(D.o[i, j]):  # la han retirado: sale al último precio conocido
                pnl += close(j, i, p["mark"] * (1 - slip))
                continue
            if p["i"] < i and D.trail[i, j] > p["stop"]:
                p["stop"] = D.trail[i, j]
            f = p["q"] * p["mark"] * D.fund[i, j]
            p["pnl"] -= f
            pnl -= f
            if D.lo[i, j] <= p["stop"]:
                pnl += close(j, i, min(D.o[i, j], p["stop"]) * (1 - slip))
                continue
            up = p["q"] * (D.c[i, j] - p["mark"])
            p["mark"] = D.c[i, j]
            p["pnl"] += up
            pnl += up
        rets.append(pnl / eq)
        eq += pnl
    idx = D.days[i0:i1 + 1]
    t = pd.DataFrame(trades, columns=["in", "out", "sym", "acct", "ret", "px"])
    return pd.Series(rets, idx), t, pd.Series(gross, idx)


def weekly(r: pd.Series) -> pd.Series:
    return (1 + r).resample("W-SUN").prod() - 1


def _control(args: tuple) -> list:
    hedge, seed = args
    return [weekly(run(Data(), hedge, 1, np.random.default_rng(s))[0]) for s in seed]


def halves(w: pd.Series) -> str:
    return f"{w[w.index < HALF].mean():+.3%} / {w[w.index >= HALF].mean():+.3%}"


def study() -> None:
    D = Data()
    print(f"{len(D.syms)} monedas; {D.elig.sum(axis=1)[D.days >= START].mean():.0f} en el universo de media; "
          f"sin dato de funding {(D.nofund & D.elig).sum() / D.elig.sum():.1%} de los días-moneda")
    with ProcessPoolExecutor(4) as ex:
        ctl = list(ex.map(_control, [(h, range(s, DRAWS, 2)) for h in (False, True) for s in (0, 1)]))
    for hedge, name in ((False, "cola-a-favor"), (True, "cola-a-favor-cubierta")):
        r, t, g = run(D, hedge)
        w, w2 = weekly(r), weekly(run(D, hedge, 2)[0])
        cum = (1 + r).cumprod()
        best = t.nlargest(10, "acct")
        no10 = w.copy()  # se les quita la semana de salida; así no las sustituye otra entrada en la misma moneda
        for x in best.itertuples():
            no10.iloc[no10.index.searchsorted(x.out)] -= x.acct
        cw = pd.concat(sum(ctl[2 * hedge:2 * hedge + 2], []), axis=1)
        print(f"\n== {name}: {len(t)} operaciones, {len(w)} semanas, exposición media {g.mean():.0%}")
        print(f"  semanal ×1 {w.mean():+.3%} (t {tstat(w):+.2f}), mitades {halves(w)} · ×2 {w2.mean():+.3%}, {halves(w2)}")
        print(f"  últimas 52: {w[-52:].mean():+.3%} · sin las 10 mejores operaciones {no10.mean():+.3%} ({halves(no10)})")
        cm = cw.mean(axis=1)
        print(f"  control: {cm.mean():+.3%}, {halves(cm)}; sorteos de {cw.mean().min():+.3%} a {cw.mean().max():+.3%}; diferencia t {tstat(w - cm):+.2f}")
        print(f"  gana {(t.ret > 0).mean():.0%}, media {t.ret.mean():+.2%}, mediana {t.ret.median():+.2%}, peor {t.ret.min():+.0%}, mejor {t.ret.max():+.0%}; "
              f"≥ +50 %: {(t.ret >= .5).sum()}; peor efecto en la cuenta {t.acct.min():+.2%}")
        s = t.acct.sort_values(ascending=False).cumsum().reset_index(drop=True)
        print(f"  suma {t.acct.sum():+.2f} cuentas; las 30 mejores suman {s.iloc[29]:+.2f} · total {cum.iloc[-1] - 1:+.0%}, peor caída {(cum / cum.cummax().clip(lower=1) - 1).min():.0%}")
        z, fund = weekly(run(D, hedge, 0)[0]), D.fund
        D.fund = np.zeros_like(fund)
        nf, D.fund = weekly(run(D, hedge, 0)[0]), fund
        print(f"  diagnóstico: sin costes {z.mean():+.3%} ({halves(z)}); sin costes ni funding {nf.mean():+.3%} ({halves(nf)})")
        for lab, x in (("hasta 2023", t[t.out < HALF]), ("desde 2024", t[t.out >= HALF])):
            print(f"  {lab}: {len(x)} op., gana {(x.ret > 0).mean():.0%}, media {x.ret.mean():+.2%}, ≥ +50 % {(x.ret >= .5).mean():.1%}")
        print("  por años", {int(y): f"{v:+.0%}" for y, v in ((1 + r).groupby(r.index.year).prod() - 1).items()})
        print(best[["in", "out", "sym", "ret", "acct"]].to_string(index=False, formatters={"ret": "{:+.0%}".format, "acct": "{:+.2%}".format}))


if __name__ == "__main__":
    download() if sys.argv[1:2] == ["bajar"] else study()
