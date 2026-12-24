"""Idea mm-golpes-filtro (regla fijada en main): regresión logística que predice los golpes de la v13 (pérdida > 2 %)
con variables del instante de entrada, entrenada con A0 de agosto-septiembre (hist3) y probada una sola vez en
octubre-noviembre (hist2, política (a) de §99) con el filtro dentro del simulador (no cotiza el lado puntuado).

Variables (índice i = segundo de la decisión de cotizar en el simulador; solo usan el libro hasta i —lo mismo que ve
la cotización— y las operaciones anteriores al segundo i):
  sig60, sig300   σ de los rendimientos de 1 s del precio medio (pb) en 60 y 300 s (_roll_std_bp del simulador)
  ret60, ret300, ret3600   mid[i] / mid[i−w] − 1; si i < w o falta el medio, el precio de referencia es el cierre de
                  la última vela de 1 min terminada antes de t − w
  imb5            (Σ tamaños 5 mejores compras − Σ 5 mejores ventas) / suma (cpp/book5, mismo muestreo)
  ofi60           (vol. comprador − vol. vendedor) / (suma) de las operaciones de los 60 s anteriores (contratos);
                  al empezar el día la ventana se queda en lo que hay desde las 00:00
  inner           spread interior en pb (spread − 2 ticks)
  lvol24          log10 del volumen de 24 h del escáner (velas de 1 min)
  lvolchg         log(volumen de la última hora / (volumen de las 24 h anteriores a esa hora / 24)) con velas
Las direccionales (ret*, imb5, ofi60) se orientan al lado de la entrada (× +1 compra, × −1 venta): «a favor» > 0.
Faltantes → la media del entrenamiento (0 tras estandarizar).

  python golpes.py baseline-as | train | gate-as | test-on | report
"""
from __future__ import annotations

import csv
import io
import json
import math
import pickle
import sys
import zipfile
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_replay as mr  # noqa: E402
import sim_ampliar as sa  # noqa: E402
import sim_historia as sh  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "golpes"
VARS = ["sig60", "sig300", "ret60", "ret300", "ret3600", "imb5", "ofi60", "inner", "lvol24", "lvolchg"]
DIRECTIONAL = {"ret60", "ret300", "ret3600", "imb5", "ofi60"}
GOLPE = -0.02
MAX_CUT = 0.30
PHASES = sa.PHASES

PERIODS = {
    "as": dict(data=ROOT / "hist3/data", l5=OUT / "l5_as", candles=ROOT / "candles3", ext=ROOT / "hist3/vol_ext.pkl",
               d0=date(2026, 8, 1), d1=date(2026, 9, 30), split=1788220800, pol=sa.A0, loader="ampliar"),
    "on": dict(data=ROOT / "hist2/data", l5=OUT / "l5_on", candles=ROOT / "candles2", ext=ROOT / "hist2/candles_ext.pkl",
               d0=date(2026, 10, 1), d1=date(2026, 11, 30), split=1793491200, pol=sh.POLICIES[1], loader="historia"),
}


# --- velas ------------------------------------------------------------------------------------------------------
def load_candles_close(folder: Path, inst: str):
    """(m0, close por minuto con relleno hacia delante, suma acumulada del volumen en $ por minuto)."""
    rows = {}
    for f in sorted(folder.glob(f"{inst}-candlesticks-*.zip")):
        with zipfile.ZipFile(f) as z:
            for m in z.namelist():
                rd = csv.reader(io.TextIOWrapper(z.open(m), encoding="utf-8"))
                next(rd, None)
                for r in rd:
                    rows[int(r[8]) // 60000] = (float(r[4]), float(r[7]))
    if not rows:
        return None
    ks = np.array(sorted(rows))
    m0 = int(ks[0])
    M = int(ks[-1]) - m0 + 2
    close = np.full(M, np.nan)
    vq = np.zeros(M)
    close[ks - m0] = [rows[k][0] for k in ks]
    vq[ks - m0] = [rows[k][1] for k in ks]
    idx = np.where(~np.isnan(close), np.arange(M), 0)
    np.maximum.accumulate(idx, out=idx)
    close = close[idx]
    cs = np.concatenate([[0.0], np.cumsum(vq)])  # cs[m] = volumen de los minutos < m
    return m0, close, cs


# --- variables ----------------------------------------------------------------------------------------------------
def features(d: mr.InstData, t0: int, l5, cand, ext_e) -> dict[str, np.ndarray]:
    """Variables no orientadas por segundo (longitud d.L). l5 = (b5, a5) o None; cand = load_candles_close o None."""
    L = d.L
    mid = (d.bid + d.ask) / 2
    now = t0 + np.arange(L)
    f = {"sig60": mr._roll_std_bp(mid, 60), "sig300": mr._roll_std_bp(mid, 300)}
    for w in (60, 300, 3600):
        ref = np.full(L, np.nan)
        k = np.arange(L) - w
        ok = k >= 0
        ref[ok] = mid[k[ok]]
        if cand is not None:
            m0, close, _ = cand
            cm = (now - w) // 60 - 1 - m0  # última vela terminada antes de t − w
            okc = (cm >= 0) & (cm < len(close))
            need = np.isnan(ref) & okc
            ref[need] = close[cm[need]]
        with np.errstate(invalid="ignore", divide="ignore"):
            f[f"ret{w}"] = mid / ref - 1
    if l5 is not None:
        b5, a5 = l5[0][:L].astype(float), l5[1][:L].astype(float)
        with np.errstate(invalid="ignore", divide="ignore"):
            f["imb5"] = (b5 - a5) / (b5 + a5)
    else:
        f["imb5"] = np.full(L, np.nan)
    if d.tt is not None and len(d.tt):
        sz = np.asarray(d.tsz, float)
        buy = np.asarray(d.tbuy, bool)
        cb = np.concatenate([[0.0], np.cumsum(np.where(buy, sz, 0.0))])
        cv = np.concatenate([[0.0], np.cumsum(np.where(buy, 0.0, sz))])
        hi = d.tidx[:L]  # primera operación del segundo i → solo anteriores
        lo = d.tidx[np.maximum(np.arange(L) - 60, 0)]
        b, s = cb[hi] - cb[lo], cv[hi] - cv[lo]
        with np.errstate(invalid="ignore", divide="ignore"):
            f["ofi60"] = np.where(b + s > 0, (b - s) / (b + s), 0.0)
    else:
        f["ofi60"] = np.zeros(L)
    with np.errstate(invalid="ignore", divide="ignore"):
        f["inner"] = np.where(mid > 0, (d.ask - d.bid - 2 * d.tick) / mid * 1e4, np.nan)
    mm = now // 60
    if ext_e is not None:
        e0, vol = ext_e[0], ext_e[3]
        j = mm - e0
        okv = (j >= 0) & (j < len(vol))
        v = np.full(L, np.nan)
        v[okv] = vol[j[okv]]
        with np.errstate(invalid="ignore", divide="ignore"):
            f["lvol24"] = np.where(v > 0, np.log10(np.maximum(v, 1e-9)), np.nan)
    else:
        f["lvol24"] = np.full(L, np.nan)
    if cand is not None:
        m0, _, cs = cand
        j = mm - m0
        ok = (j - 60 - 1440 >= 0) & (j < len(cs))
        lv = np.full(L, np.nan)
        jj = j[ok]
        v1 = cs[jj] - cs[jj - 60]
        v24 = (cs[jj - 60] - cs[jj - 60 - 1440]) / 24
        with np.errstate(invalid="ignore", divide="ignore"):
            lv[ok] = np.log((v1 + 1.0) / (v24 + 1.0))
        f["lvolchg"] = lv
    else:
        f["lvolchg"] = np.full(L, np.nan)
    return f


def oriented(f: dict, idx, sign) -> np.ndarray:
    """Matriz (n × len(VARS)) en los índices idx con el signo del lado (+1 compra, −1 venta)."""
    cols = []
    for v in VARS:
        x = f[v][idx]
        cols.append(x * sign if v in DIRECTIONAL else x)
    return np.column_stack(cols)


# --- datos por periodo ----------------------------------------------------------------------------------------------
class Period:
    def __init__(self, key: str):
        self.key = key
        self.cfg = PERIODS[key]
        self.specs = mr.load_specs(ROOT / "specs_raw.json")
        self.ctd = json.loads((ROOT / "hist3/ct_day.json").read_text()) if key == "as" else None
        ext = pickle.load(open(self.cfg["ext"], "rb"))
        self.ext = {k: (v[0], None, None, v[3]) for k, v in ext.items()}
        self._cand = {}

    def load_day(self, day: date):
        if self.cfg["loader"] == "ampliar":
            return sa.load_day(self.cfg["data"], day, self.specs, self.ctd)
        return sh.load_day(self.cfg["data"], day, self.specs)

    def cand(self, inst):
        if inst not in self._cand:
            self._cand[inst] = load_candles_close(self.cfg["candles"], inst)
        return self._cand[inst]

    def l5(self, inst, day: date):
        f = self.cfg["l5"] / day.isoformat() / f"{inst}.l5.npz"
        if not f.exists():
            return None
        z = np.load(f)
        return z["b5"], z["a5"]

    def feats(self, ds, inst, day):
        return features(ds.insts[inst], ds.t0, self.l5(inst, day), self.cand(inst), self.ext.get(inst))


# --- simulación (con o sin filtro) -------------------------------------------------------------------------------
def run_sim(key: str, model=None, thr=None, tag="base"):
    """Días encadenados, 4 fases; con modelo, cada día calcula p(golpe) por segundo y lado de cada moneda completa."""
    P = Period(key)
    pol = P.cfg["pol"] if thr is None else replace(P.cfg["pol"], gate_thr=float(thr))
    sims = {}
    day = P.cfg["d0"]
    stats = {"gate_coin_days": 0, "gate_no_l5": 0}
    feats_rows = []  # para el entrenamiento: variables de cada entrada (se rellenan después)
    while day <= P.cfg["d1"]:
        ds, _ = P.load_day(day)
        gate = {}
        if model is not None:
            for inst, d in ds.insts.items():
                if d.L < 86400:
                    continue  # día recortado: el spread nunca llegó al umbral, no hay entradas posibles
                f = P.feats(ds, inst, day)
                stats["gate_coin_days"] += 1
                if np.all(np.isnan(f["imb5"])):
                    stats["gate_no_l5"] += 1
                idx = np.arange(d.L)
                gate[inst] = (predict(model, oriented(f, idx, 1.0)), predict(model, oriented(f, idx, -1.0)))
        for ph in PHASES:
            p = replace(pol, scan_phase=ph)
            shr = sims.get(PHASES[0]) if ph != PHASES[0] else None
            if ph not in sims:
                sims[ph] = mr.Sim(ds, p, ext=P.ext, vol_from_ext=True, share=shr)
            else:
                sims[ph].set_dataset(ds, share=shr)
            sims[ph].gate = gate
            sims[ph].run()
        print(f"{key} {tag} {day} {[len(s.res.trips) for s in sims.values()]}", file=sys.stderr, flush=True)
        for s in sims.values():
            s.ds = None
            for k in ("_mid", "_sig", "_rng", "_flow"):
                s.__dict__.pop(k, None)
        del ds, gate
        day += timedelta(days=1)
    out = {ph: [dict((k, t[k]) for k in ("inst", "side", "entry_ts", "exit_ts", "net_ret", "pnl_usd", "fees",
                                         "notional", "how")) for t in s.res.trips] for ph, s in sims.items()}
    res = {"trips": out, "eq": {ph: s.res.equity_end for ph, s in sims.items()}, "stats": stats,
           "blocked": {ph: s.gate_blocked for ph, s in sims.items()}, "thr": thr}
    pickle.dump(res, open(OUT / f"sim_{key}_{tag}.pkl", "wb"))
    return res


def trip_features(key: str, res) -> tuple[np.ndarray, list]:
    """Variables de cada entrada de una simulación (en el segundo de la decisión que la llenó)."""
    P = Period(key)
    rows = []
    for ph, ts in res["trips"].items():
        for k, t in enumerate(ts):
            rows.append((ph, k, t))
    byday = {}
    for r in rows:
        dd = datetime.fromtimestamp(r[2]["entry_ts"] - mr.TICK_OFFSET, timezone.utc).date()
        byday.setdefault(dd, []).append(r)
    X = np.full((len(rows), len(VARS)), np.nan)
    meta = [None] * len(rows)
    pos = {id(r): n for n, r in enumerate(rows)}
    for day in sorted(byday):
        ds, _ = P.load_day(day)
        cache = {}
        for r in byday[day]:
            t = r[2]
            inst = t["inst"]
            n = pos[id(r)]
            meta[n] = (r[0], t)
            if inst not in ds.insts:
                continue
            if inst not in cache:
                cache[inst] = P.feats(ds, inst, day)
            i = int(math.floor(t["entry_ts"] - ds.t0 - mr.TICK_OFFSET))
            d = ds.insts[inst]
            if not 0 <= i < d.L:
                continue
            X[n] = oriented(cache[inst], np.array([i]), 1.0 if t["side"] == "long" else -1.0)[0]
        del ds, cache
    return X, meta


# --- regresión logística (máxima verosimilitud, Newton) -------------------------------------------------------------
def fit_logit(X: np.ndarray, y: np.ndarray):
    mu = np.nanmean(X, axis=0)
    sd = np.nanstd(X, axis=0)
    sd[sd == 0] = 1.0
    Z = np.nan_to_num((X - mu) / sd)
    A = np.column_stack([np.ones(len(Z)), Z])
    w = np.zeros(A.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-A @ w))
        g = A.T @ (y - p)
        H = (A * (p * (1 - p))[:, None]).T @ A + 1e-9 * np.eye(len(w))
        step = np.linalg.solve(H, g)
        w += step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1 / (1 + np.exp(-A @ w))
    cov = np.linalg.inv((A * (p * (1 - p))[:, None]).T @ A)
    return {"mu": mu, "sd": sd, "w": w, "se": np.sqrt(np.diag(cov)), "vars": VARS}


def predict(m, X: np.ndarray) -> np.ndarray:
    Z = np.nan_to_num((X - m["mu"]) / m["sd"])
    return 1 / (1 + np.exp(-(m["w"][0] + Z @ m["w"][1:])))


# --- métricas -------------------------------------------------------------------------------------------------------
def metrics(trips_by_ph, split, exclude=None) -> dict:
    T = [t for ph in trips_by_ph for t in trips_by_ph[ph] if t["inst"] != exclude]
    nph = len(trips_by_ph)
    a = np.array([(t["entry_ts"], t["net_ret"], t["fees"] / t["notional"], t["pnl_usd"]) for t in T]) \
        if T else np.zeros((0, 4))
    r = {}
    for m, sel in (("m1", a[:, 0] < split), ("m2", a[:, 0] >= split)):
        x = a[sel]
        r[m] = {"n": len(x) / nph, "mean": x[:, 1].mean() if len(x) else math.nan,
                "mean15": (x[:, 1] - 0.5 * x[:, 2]).mean() if len(x) else math.nan,
                "usd": x[:, 3].sum() / nph, "golpes": float(np.mean(x[:, 1] < GOLPE)) if len(x) else math.nan}
    days = (a[:, 0] // 86400).astype(int)
    dm = np.array([a[days == dd, 1].mean() for dd in np.unique(days)])
    r["t"] = dm.mean() / (dm.std(ddof=1) / math.sqrt(len(dm))) if len(dm) > 2 else math.nan
    r["n"] = len(a) / nph
    r["ndays"] = len(dm)
    return r


def choose_thr(scores, usd, nph):
    """Umbral que más $ da en el entrenamiento quitando como mucho el 30 % de las entradas (se quitan score > umbral)."""
    o = np.argsort(-scores)
    s_sorted, u_sorted = scores[o], usd[o]
    base = usd.sum() / nph
    best = (base, math.inf, 0)
    removed_usd = np.cumsum(u_sorted)
    kmax = int(math.floor(MAX_CUT * len(scores)))
    for k in range(1, kmax + 1):
        if k < len(scores) and s_sorted[k] == s_sorted[k - 1]:
            continue  # el umbral debe separar
        thr = s_sorted[k] if k < len(scores) else -math.inf
        val = (usd.sum() - removed_usd[k - 1]) / nph
        if val > best[0]:
            best = (val, float(thr), k)
    return {"usd_kept": best[0], "thr": best[1], "removed": best[2], "removed_frac": best[2] / len(scores),
            "usd_base": base}


def confusion(scores, net, thr):
    g = net < GOLPE
    f = scores > thr
    return {"golpe_filtrada": int(np.sum(g & f)), "golpe_pasa": int(np.sum(g & ~f)),
            "normal_filtrada": int(np.sum(~g & f)), "normal_pasa": int(np.sum(~g & ~f))}


def main(cmd):
    OUT.mkdir(exist_ok=True)
    if cmd == "baseline-as":
        run_sim("as", tag="base")
    elif cmd == "baseline-on":
        run_sim("on", tag="base")
    elif cmd == "train":
        base = pickle.load(open(OUT / "sim_as_base.pkl", "rb"))
        X, meta = trip_features("as", base)
        net = np.array([t["net_ret"] for _, t in meta])
        usd = np.array([t["pnl_usd"] for _, t in meta])
        y = (net < GOLPE).astype(float)
        m = fit_logit(X, y)
        sc = predict(m, X)
        ch = choose_thr(sc, usd, len(PHASES))
        m.update({"choice": ch, "n_train": len(y), "golpes_train": int(y.sum()),
                  "nan_frac": dict(zip(VARS, np.mean(np.isnan(X), axis=0).round(4).tolist())),
                  "confusion_train": confusion(sc, net, ch["thr"])})
        pickle.dump({"model": m, "X": X, "meta": meta, "scores": sc}, open(OUT / "model.pkl", "wb"))
        print(json.dumps({k: v for k, v in m.items() if k not in ("mu", "sd", "w", "se")}, default=str, indent=1))
        for v, w, se in zip(["const"] + VARS, m["w"], m["se"]):
            print(f"{v:8s} {w:+.3f} ± {se:.3f}")
    elif cmd in ("gate-as", "gate-on"):
        M = pickle.load(open(OUT / "model.pkl", "rb"))["model"]
        run_sim(cmd[-2:], model=M, thr=M["choice"]["thr"], tag="gate")
    elif cmd == "feat-on":
        base = pickle.load(open(OUT / "sim_on_base.pkl", "rb"))
        X, meta = trip_features("on", base)
        pickle.dump({"X": X, "meta": meta}, open(OUT / "feat_on.pkl", "wb"))


if __name__ == "__main__":
    if sys.argv[1] != "report":
        main(sys.argv[1])


def report():
    M = pickle.load(open(OUT / "model.pkl", "rb"))
    m = M["model"]
    thr = m["choice"]["thr"]
    out = {"model": {k: v for k, v in m.items() if k not in ("mu", "sd")}}
    for key in ("as", "on"):
        split = PERIODS[key]["split"]
        r = {}
        for tag in ("base", "gate"):
            f = OUT / f"sim_{key}_{tag}.pkl"
            if not f.exists():
                continue
            s = pickle.load(open(f, "rb"))
            r[tag] = {"all": metrics(s["trips"], split), "sin_AKE": metrics(s["trips"], split, "AKE-USDT-SWAP"),
                      "eq": s["eq"], "stats": s["stats"], "blocked": s["blocked"]}
        if key == "as":
            sc, meta = M["scores"], M["meta"]
        else:
            F = pickle.load(open(OUT / "feat_on.pkl", "rb"))
            sc, meta = predict(m, F["X"]), F["meta"]
            r["nan_frac"] = dict(zip(VARS, np.mean(np.isnan(F["X"]), axis=0).round(4).tolist()))
        net = np.array([t["net_ret"] for _, t in meta])
        r["confusion_base"] = confusion(sc, net, thr)
        r["posthoc_usd"] = {"base": sum(t["pnl_usd"] for _, t in meta) / 4,
                            "kept": sum(t["pnl_usd"] for (_, t), x in zip(meta, sc) if x <= thr) / 4}
        out[key] = r
    if "gate" in out["on"]:
        b, g = out["on"]["base"]["all"], out["on"]["gate"]["all"]
        ga = out["on"]["gate"]["sin_AKE"]
        c = out["on"]["confusion_base"]
        out["criterios_on"] = {
            "1_$_filtro>sin_filtro_oct_y_nov": g["m1"]["usd"] > b["m1"]["usd"] and g["m2"]["usd"] > b["m2"]["usd"],
            "2_neto>0_oct_y_nov": g["m1"]["mean"] > 0 and g["m2"]["mean"] > 0,
            "3_t>=2.6": g["t"] >= 2.6,
            "4_>=150_ops": g["n"] >= 150,
            "5_>0_sin_AKE": ga["m1"]["mean"] > 0 and ga["m2"]["mean"] > 0,
            "6_quita<50%_normales": c["normal_filtrada"] / (c["normal_filtrada"] + c["normal_pasa"]) < 0.5,
        }
        out["PASA"] = all(out["criterios_on"].values())
    pickle.dump(out, open(OUT / "report.pkl", "wb"))
    return out


if __name__ == "__main__" and sys.argv[1] == "report":
    import pprint
    pprint.pprint(report(), width=130)
