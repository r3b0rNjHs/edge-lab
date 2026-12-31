"""mm-salida-dinamica, FASE B (regla fijada en research/ideas.json el 26-12, commit 4ecad41).

La puntuación de peligro de la fase A dentro del simulador de las microtransacciones, contra A0 (= v13):
  B1  puerta: no cotiza el lado con p ≥ u1
  B2  B1 + tamaño a la mitad con u2 ≤ p < u1
  B3  B2 + salida: dentro, si la p de su lado ≥ u3, cierra a mercado; stop de catástrofe al 30 % y máximo de 24 h
  B4  B3 + freno por moneda: 2 golpes (pérdida > 2 %) en 24 h entrando con p < u2 → esa moneda 24 h fuera

  score  <data> <ext.pkl> <d0> <d1> <dir_fase_a> <modelo.txt> <desde> <out>
         puntúa cada 20 s todas las monedas que alguna vez fueron candidatas (desde = primer día que se guarda)
  sim    <data> <ext.pkl> <ct.json> <specs.json> <scores> <d0> <d1> <m2> <variante> <u1> <u2> <u3> <out.pkl>
"""
from __future__ import annotations

import json
import math
import os
import warnings
import pickle
import sys
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "mm_replay"))
import fase_a as A  # noqa: E402

STEP = A.STEP


def rows(z: dict, th, T0: int, side: int) -> np.ndarray:
    idx = z["t"] - T0
    sg = float(side)
    c = {}
    for k in A.DIRECTIONAL:
        c[k] = z[k] * sg
    for k in A.SYMMETRIC:
        c[k] = z[k]
    c["m_ret300"] = th["m_ret300"][idx] * sg
    c["m_big"] = th["m_big"][idx]
    c["m_drop"] = (th["m_drop"] if side == 1 else th["m_jump"])[idx]
    c["m_jump"] = (th["m_jump"] if side == 1 else th["m_drop"])[idx]
    c["ch_golpe"] = z["ch_golpe_b"] if side == 1 else z["ch_golpe_s"]
    c["ch_rebote"] = z["ch_rebote_b"] if side == 1 else z["ch_rebote_s"]
    c["hour"] = ((z["t"] % 86400) // 3600).astype(np.float32)
    c["side"] = np.full(len(idx), side, np.float32)
    return np.column_stack([np.asarray(c[k], np.float32) for k in A.FEATS])


def score(data, ext_path, d0, d1, fase_dir, model_path, since, out):
    import lightgbm as lgb
    data, fase_dir, out = Path(data), Path(fase_dir), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    d0, d1, since = date.fromisoformat(d0), date.fromisoformat(d1), date.fromisoformat(since)
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)]
    T0 = int(datetime(d0.year, d0.month, d0.day, tzinfo=timezone.utc).timestamp())
    t_since = int(datetime(since.year, since.month, since.day, tzinfo=timezone.utc).timestamp())
    th = np.load(fase_dir / "thermo.npz")
    assert int(th["T0"]) == T0, "el termómetro debe empezar el mismo día"
    th = {k: th[k] for k in th.files}
    ext = pickle.load(open(ext_path, "rb"))
    booster = lgb.Booster(model_file=str(model_path))
    insts = sorted(f.stem for f in (fase_dir / "coins").glob("*.npz")
                   if len(np.load(f)["t"]) and int(np.load(f)["t"].max()) >= t_since)
    N = len(days) * 86400
    acc = {k: np.zeros(N, np.int32) for k in ("n", "big", "drop", "jump")}
    acc["sum300"] = np.zeros(N)
    for inst in insts:
        o = out / f"{inst}.npz"
        if o.exists():
            continue
        z = A.build_coin(data, inst, days, T0, ext, acc, all_points=True)
        if z is None:
            continue
        keep = z["t"] >= t_since
        z = {k: v[keep] for k, v in z.items()}
        if not len(z["t"]):
            continue
        pb = booster.predict(rows(z, th, T0, 1)).astype(np.float32)
        ps = booster.predict(rows(z, th, T0, -1)).astype(np.float32)
        np.savez(o, t=z["t"], pb=pb, ps=ps)
        print(f"{inst} {len(pb)} puntos · p media {pb.mean():.3f} {ps.mean():.3f}", file=sys.stderr, flush=True)


# --- simulador ----------------------------------------------------------------------------------------------------
def day_arrays(scores: Path, inst: str, t0: int, cache: dict):
    """(p_compra, p_venta) por segundo del día que empieza en t0; cada punto vale para sus 20 s; NaN sin dato."""
    if inst not in cache:
        f = scores / f"{inst}.npz"
        cache[inst] = np.load(f) if f.exists() else None
    z = cache[inst]
    if z is None:
        return None
    t = z["t"]
    a, b = np.searchsorted(t, t0), np.searchsorted(t, t0 + 86400)
    if a == b:
        return None
    pb = np.full(86400, np.nan, np.float32)
    ps = np.full(86400, np.nan, np.float32)
    for k in range(STEP):  # cada punto cubre [t, t+20)
        s = t[a:b] - t0 + k
        ok = s < 86400
        pb[s[ok]] = z["pb"][a:b][ok]
        ps[s[ok]] = z["ps"][a:b][ok]
    return pb, ps


def make_sim_class(mr):
    class SimDyn(mr.Sim):
        variant = "A0"
        u1 = u2 = u3 = None

        def _p(self, inst, li, side):
            g = self.gate.get(inst)
            if g is None or not (0 <= li < len(g[0])):
                return math.nan
            v = (g[0] if side == "buy" else g[1])[li]
            return float(v)

        def _quote_flat(self, inst, d, i, now, orders):
            self._cur = (inst, i)
            return super()._quote_flat(inst, d, i, now, orders)

        def lot_usd(self, inst):
            lot = super().lot_usd(inst)
            if self.variant in ("B2", "B3", "B4") and getattr(self, "_cur", (None,))[0] == inst:
                i = self._cur[1]
                p = max(self._p(inst, i, "buy"), self._p(inst, i, "sell"))
                if p == p and self.u2 <= p < self.u1:
                    lot *= 0.5
            if self.variant == "T1" and getattr(self, "_cur", (None,))[0] == inst:  # mm-tamano-vuelta
                i = self._cur[1]
                p = min(self._p(inst, i, "buy"), self._p(inst, i, "sell"))  # probabilidad de volver (modelo de §123)
                if p == p and p < self.u1:
                    lot *= 0.5
            return lot

        def _manage(self, inst, d, i, now, orders):
            cut = getattr(self, "cut", None)  # (segundos, pb): corte temprano si se va perdiendo
            if cut:
                inv = self.inv[inst]
                held = now - inv["entry_ts"]
                if cut[0] <= held < cut[0] + 1 and not inv.get("cut_checked"):
                    inv["cut_checked"] = True
                    mid = (d.bid[i] + d.ask[i]) / 2
                    s = 1 if self.pos[inst] > 0 else -1
                    if s * (mid / inv["entry_px"] - 1) <= -cut[1] / 1e4:
                        self._taker_close(inst, d.bid[i], d.ask[i], now, "corte")
                        return
            if self.variant == "D1":  # mm-v14-dinamica: perdiendo ≥ 3 % y poca probabilidad de volver → cortar
                inv = self.inv[inst]
                mid = (d.bid[i] + d.ask[i]) / 2
                sg = 1 if self.pos[inst] > 0 else -1
                if sg * (mid / inv["entry_px"] - 1) <= -0.03:
                    p = self._p(inst, i, "buy" if sg > 0 else "sell")
                    if p == p and p < self.u1:
                        self._taker_close(inst, d.bid[i], d.ask[i], now, "no-vuelve")
                        return
            if self.variant in ("B3", "B4", "X1"):
                side = "buy" if self.pos[inst] > 0 else "sell"
                p = self._p(inst, i, side)
                if p == p and p >= self.u3:
                    bid, ask = d.bid[i], d.ask[i]
                    self._taker_close(inst, bid, ask, now, "peligro")
                    return
            return super()._manage(inst, d, i, now, orders)

        def _apply(self, inst, o, side, ts, qty):
            flat = self.pos.get(inst, 0.0) == 0
            super()._apply(inst, o, side, ts, qty)
            if flat and inst in self.inv:
                li = int(ts - self.ds.t0)
                self.inv[inst]["p0"] = self._p(inst, li, side)

        def _close_trip(self, inst, px, ts, fee, how):
            p0 = self.inv.get(inst, {}).get("p0", math.nan)
            super()._close_trip(inst, px, ts, fee, how)
            t = self.res.trips[-1]
            t["p0"] = p0
            if self.variant == "B4" and t["net_ret"] < -0.02 and p0 == p0 and p0 < self.u2:
                h = self.__dict__.setdefault("_hits", {}).setdefault(inst, [])
                h.append(ts)
                h[:] = [x for x in h if ts - x <= 86400]
                if len(h) >= 2:
                    self.cooldown[inst] = max(self.cooldown.get(inst, 0.0), ts + 86400)
                    h.clear()
    return SimDyn


BREAK_LO, BREAK_HI = 0.5, 2.0  # salto de precio que no puede ser mercado: cambio de contrato (MUU, 15-07-2026: de ~760 a ~28)


def contract_breaks(ds, last_mid: dict) -> dict:
    """Cambios de contrato (27-12): {inst: (k, precio bueno anterior)}; k = −1 si el salto es entre el día anterior y este,
    k ≥ 0 si es dentro del día (desde k se borra el libro y las operaciones de ese día). Actualiza last_mid con el último precio."""
    out = {}
    for inst, d in ds.insts.items():
        with np.errstate(all="ignore"):
            mid = (d.bid + d.ask) / 2
        v = np.flatnonzero((d.bid > 0) & (d.ask > 0) & np.isfinite(mid))
        if not len(v):
            continue
        prev = last_mid.get(inst)
        last_mid[inst] = float(mid[v[-1]])
        if prev and not (BREAK_LO <= mid[v[0]] / prev <= BREAK_HI):
            out[inst] = (-1, prev)
            continue
        r = mid[v[1:]] / mid[v[:-1]]
        j = np.flatnonzero((r < BREAK_LO) | (r > BREAK_HI))
        if len(j):
            k = int(v[j[0] + 1])
            out[inst] = (k + getattr(d, "off", 0), float(mid[v[j[0]]]))  # k en segundos del día; se borra desde el índice propio
            k = int(v[j[0] + 1])
            d.bid[k:] = np.nan
            d.ask[k:] = np.nan
            if getattr(d, "tidx", None) is not None:
                d.tidx[k:] = d.tidx[k]
    return out


def load_despl(prefix, coins_json):
    """mm-desplomes-mercado: modelos de desplome (abajo/arriba), sus umbrales y, si se da, qué monedas puntuar cada día."""
    import lightgbm as lgb
    th = json.load(open(f"{prefix}_thr.json"))
    coins = json.load(open(coins_json)) if coins_json else None
    return {"down": lgb.Booster(model_file=f"{prefix}_down.txt"), "up": lgb.Booster(model_file=f"{prefix}_up.txt"), "th": th, "coins": coins}


def despl_gates(despl, data, ds, day):
    """{inst: (peligro de compra, peligro de venta)} con el índice propio de cada moneda; 1,0 = el umbral del 0,5 % de los segundos."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mm_golpes"))
    import desplomes as D
    want = despl["coins"].get(day.isoformat()) if despl["coins"] is not None else None
    out = {}
    for inst, d in ds.insts.items():
        if want is not None and inst not in want:
            continue
        r = D.features_full(str(data / day.isoformat() / f"{inst}.npz"))
        if r is None:
            continue
        _, n, M = r
        pd_ = (despl["down"].predict(M) / despl["th"]["down"]).astype(np.float32)
        pu_ = (despl["up"].predict(M) / despl["th"]["up"]).astype(np.float32)
        o, L = getattr(d, "off", 0), len(d.bid)
        a, b = np.full(L, np.nan, np.float32), np.full(L, np.nan, np.float32)
        k = max(0, min(L, n - o))
        a[:k], b[:k] = pd_[o:o + k], pu_[o:o + k]
        out[inst] = (a, b)
    return out


VPIN_N = 50


def vpin_series(path, n_sec, bucket_usd):
    """(vpin, signo) por segundo del archivo con paquetes de `bucket_usd`; en el segundo i solo cuentan los paquetes cerrados antes
    de i. signo = +1 si en esos paquetes ganan las compras, −1 si las ventas. También devuelve el volumen ($) del día."""
    z = np.load(path)
    tt, tp, ts, tb = z["tt"], z["tp"], z["tsz"].astype(np.float64), z["tbuy"]
    if len(tt) and tt.max() > 1e11:
        tt = tt / 1000.0
    t0 = int(z["t0"])
    usd = tp * ts
    vol = float(usd.sum())
    v = np.full(n_sec, np.nan, np.float32)
    sg = np.zeros(n_sec, np.float32)
    if bucket_usd is None or bucket_usd <= 0 or len(tt) == 0:
        return v, sg, vol
    signed = np.where(tb, usd, -usd)
    cv = np.cumsum(usd)
    b = (cv // bucket_usd).astype(np.int64)  # paquete de cada operación (la que cruza el borde se queda en el suyo: aproximación)
    nb = int(b[-1]) + 1
    imb = np.bincount(b, weights=signed, minlength=nb)
    end_t = np.full(nb, np.inf)
    last = np.r_[np.nonzero(np.diff(b))[0], len(b) - 1]
    end_t[b[last]] = tt[last]
    done = np.arange(nb) < b[-1]  # el último paquete está a medias
    end_t = np.minimum.accumulate(end_t[::-1])[::-1]  # paquetes saltados por una operación grande: se cierran con la siguiente
    imb, end_t = imb[done], end_t[done]
    if len(imb) < VPIN_N:
        return v, sg, vol
    ci = np.r_[0.0, np.cumsum(np.abs(imb))]
    cs = np.r_[0.0, np.cumsum(imb)]
    k = np.arange(VPIN_N, len(imb) + 1)
    vp = (ci[k] - ci[k - VPIN_N]) / (VPIN_N * bucket_usd)
    sgn = np.sign(cs[k] - cs[k - VPIN_N])
    sec_ready = np.floor(end_t[k - 1]).astype(np.int64) - t0 + 1  # se conoce desde el segundo siguiente al cierre del paquete
    for j, (s_, a_, g_) in enumerate(zip(sec_ready, vp, sgn)):
        if 0 <= s_ < n_sec:
            v[s_], sg[s_] = a_, g_
    idx = np.where(np.isfinite(v), np.arange(n_sec), 0)
    np.maximum.accumulate(idx, out=idx)
    v, sg = v[idx], sg[idx]
    return v, sg, vol


def vpin_gates(state, data, ds, day):
    """mm-vpin: {inst: (peligro de compra, peligro de venta)}; ≥ 1 bloquea. `state[inst]` = (paquete, umbral) del día anterior."""
    out, new = {}, {}
    for inst, d in ds.insts.items():
        f = data / day.isoformat() / f"{inst}.npz"
        if not f.exists():
            continue
        z = np.load(f)
        n = int(z["keep"]) if int(z["keep"]) > 0 else len(z["bid"])
        prev = state.get(inst)
        v, sg, vol = vpin_series(f, n, prev[0] if prev else None)
        if prev and prev[1] > 0:
            r = v / prev[1]
            a = np.where(sg < 0, r, 0.0).astype(np.float32)  # ganan las ventas: peligro para la compra
            b = np.where(sg > 0, r, 0.0).astype(np.float32)
            o, L = getattr(d, "off", 0), len(d.bid)
            A, B = np.full(L, np.nan, np.float32), np.full(L, np.nan, np.float32)
            k = max(0, min(L, n - o))
            A[:k], B[:k] = a[o:o + k], b[o:o + k]
            out[inst] = (A, B)
        bucket = vol / float(os.environ.get("MM_VPIN_DIV", VPIN_N))  # mm-vpin: 50 (regla) o 1000 (variante rápida, añadida antes de simular)
        v2, _, _ = vpin_series(f, n, bucket) if bucket > 0 else (np.array([]), None, None)
        fin = v2[np.isfinite(v2)] if len(v2) else v2
        new[inst] = (bucket, float(np.percentile(fin, 95)) if len(fin) >= 100 else 0.0)
    state.clear()
    state.update(new)
    return out


def load_bn_day(bn_dir, ds, day):
    """{inst: último precio de Binance en cada segundo del día (nan si no hay en los 60 s anteriores)}."""
    out = {}
    for inst in ds.insts:
        f = Path(bn_dir) / f"{inst.replace('-USDT-SWAP', 'USDT')}-{day.isoformat()}.npz"
        if not f.exists():
            continue
        z = np.load(f)
        sec, px = z["sec"].astype(np.int64) - int(ds.t0), z["px"].astype(np.float64)
        ok = (sec >= 0) & (sec < ds.T)
        if not ok.any():
            continue
        idx = np.arange(ds.T)
        j = np.searchsorted(sec[ok], idx, side="right") - 1
        a = np.where(j >= 0, px[ok][np.maximum(j, 0)], np.nan)
        a[(j < 0) | (idx - sec[ok][np.maximum(j, 0)] > 60)] = np.nan
        out[inst] = a
    return out


def scan_breaks(data, d0, d1, specs_path, ct_path):
    """python fase_b.py breaks <datos> d0 d1 <specs> <ct>: lista los cambios de contrato de un tramo."""
    import mm_replay as mr
    import sim_ampliar as sa
    specs, ctd, last, day = mr.load_specs(Path(specs_path)), json.load(open(ct_path)), {}, date.fromisoformat(d0)
    while day <= date.fromisoformat(d1):
        ds, _ = sa.load_day(Path(data), day, specs, ctd)
        for inst, (k, px) in contract_breaks(ds, last).items():
            print(day, inst, "entre días" if k < 0 else f"a las {k // 3600:02d}:{k % 3600 // 60:02d}", f"precio bueno {px:.6g}")
        day += timedelta(days=1)


def sim(data, ext_path, ct_path, specs_path, scores, d0, d1, m2, variant, u1, u2, u3, out_pkl):
    import os
    os.environ["MM_D0"], os.environ["MM_D1"], os.environ["MM_M2"] = d0, d1, str(m2)
    import mm_replay as mr
    import sim_ampliar as sa
    SimDyn = make_sim_class(mr)
    u1, u2, u3 = float(u1), float(u2), float(u3)
    pol = replace(sa.A0, name=f"{variant}")
    if os.environ.get("MM_MAX_HOLD"):  # mm-esperar-empate / mm-cortar-pronto: otro máximo de tiempo dentro
        pol = replace(pol, max_hold_secs=float(os.environ["MM_MAX_HOLD"]))
    if os.environ.get("MM_STOP_BP"):
        pol = replace(pol, stop_bp=float(os.environ["MM_STOP_BP"]))
    if os.environ.get("MM_SIZING"):  # mm-tope-tamano: "cap" = como la v10 pero con tope de 1/3 del capital por moneda
        pol = replace(pol, sizing=os.environ["MM_SIZING"])
    if os.environ.get("MM_LATENCY"):  # mejoras §2: latencia en segundos
        pol = replace(pol, latency=float(os.environ["MM_LATENCY"]))
    bn_dir = os.environ.get("MM_BN_SEC")  # mm-gap-lote-doble: carpeta con el último precio de Binance por segundo
    if os.environ.get("MM_GAP_DOUBLE"):
        pol = replace(pol, gap_double_bp=float(os.environ["MM_GAP_DOUBLE"]))
    if os.environ.get("MM_CAP_FRAC"):  # mm-tope-fino
        pol = replace(pol, cap_frac=float(os.environ["MM_CAP_FRAC"]))
    if os.environ.get("MM_LEVERAGE"):  # mm-apalancamiento: margen aislado; el cierre forzoso hace de stop a (1/L − 1 %) si llega antes
        lev = float(os.environ["MM_LEVERAGE"])
        pol = replace(pol, leverage=lev, stop_bp=min(pol.stop_bp, 1e4 / lev - 100.0))
    if os.environ.get("MM_INV_NET"):  # mm-avellaneda
        pol = replace(pol, inv_net_frac=float(os.environ["MM_INV_NET"]))
    if os.environ.get("MM_COIN_BP"):  # mm-escaner-por-moneda
        pol = replace(pol, coin_bp=os.environ["MM_COIN_BP"])
    if os.environ.get("MM_MAX_INST"):  # mm-escaner-mejor
        pol = replace(pol, max_instruments=int(os.environ["MM_MAX_INST"]))
    if os.environ.get("MM_SCAN_ORDER"):
        pol = replace(pol, scan_order=os.environ["MM_SCAN_ORDER"])
    if os.environ.get("MM_DECAY"):  # mm-salida-limite-baja: "inicio,fin,pb"
        a, b, c = (float(x) for x in os.environ["MM_DECAY"].split(","))
        pol = replace(pol, decay_start=a, decay_end=b, decay_bp=c)
    if os.environ.get("MM_SHOCK_CUT_LONG"):  # mm-cortar-largos-sacudon
        pol = replace(pol, shock_cut_long=True, shock_cut_file=os.environ.get("MM_SHOCK_CUT_FILE", ""))
        pol = replace(pol, shock_pct=float(os.environ.get("MM_SHOCK_PCT", 0.05)), shock_wait=float(os.environ.get("MM_SHOCK_WAIT", 300)))
    if os.environ.get("MM_MAX_PARKED"):  # mm-tope-aparcado
        pol = replace(pol, max_parked=int(os.environ["MM_MAX_PARKED"]), parked_bp=float(os.environ.get("MM_PARKED_BP", "200")))
    if os.environ.get("MM_MIN_INNER_BP"):  # mm-v16-spread-10: otro spread mínimo (escáner y al cotizar)
        pol = replace(pol, min_inner_bp=float(os.environ["MM_MIN_INNER_BP"]))
    if os.environ.get("MM_MAKER_FEE"):  # mm-comision-equilibrio: misma v13 con otra comisión maker
        pol = replace(pol, maker_fee=float(os.environ["MM_MAKER_FEE"]))
    if os.environ.get("MM_TAKER_FEE"):  # mm-sim-comision-cero (31-12): Lighter cobra 0 también al coger la orden
        pol = replace(pol, taker_fee=float(os.environ["MM_TAKER_FEE"]))
    if variant in ("B1", "B2", "B3", "B4", "X1"):
        pol = replace(pol, gate_thr=u1)
    if os.environ.get("MM_TODAS"):  # cerebro del escáner (30-12): todas las monedas a la vez, lote fijo y sin competir por el capital
        pol = replace(pol, sizing="usd", fixed_usd=float(os.environ.get("MM_FIXED_USD", "10")), capital=1e7, max_instruments=100000,
                      quoted_hourly=True, cap_frac=1.0)
    if os.environ.get("MM_STOP_COOL_H"):  # mm-tras-stop-40 (A)
        pol = replace(pol, stop_cooldown_secs=float(os.environ["MM_STOP_COOL_H"]) * 3600)
    contra = float(os.environ["MM_CONTRA_PCT"]) if os.environ.get("MM_CONTRA_PCT") else None  # mm-tras-stop-40 (B)
    if contra is not None:
        pol = replace(pol, gate_thr=0.5)
        prev_min = {}  # inst -> (t0 del día, precio medio por minuto de ese día, con el último conocido hacia delante)
    if os.environ.get("MM_CAPITAL"):  # regla del lote (§186): más capital
        pol = replace(pol, capital=float(os.environ["MM_CAPITAL"]))
    if os.environ.get("MM_IMPACT"):  # impacto de los cierres a mercado (ley de la raíz cuadrada, Y)
        pol = replace(pol, impact_y=float(os.environ["MM_IMPACT"]))
    if os.environ.get("MM_LOT_VOL"):  # tope del lote: fracción del volumen de 24 h
        pol = replace(pol, lot_vol_frac=float(os.environ["MM_LOT_VOL"]))
    band = float(os.environ["MM_BANDAZO_PCT"]) if os.environ.get("MM_BANDAZO_PCT") else None  # mm-pausa-tras-bandazo (§187)
    if band is not None:
        pol = replace(pol, gate_thr=0.5)
        last_hour = {}  # inst -> (t0 del día, rango de su última hora de reloj)
    despl = load_despl(os.environ["MM_DESPL"], os.environ.get("MM_DESPL_COINS")) if os.environ.get("MM_DESPL") else None
    vpin_state = {} if os.environ.get("MM_VPIN") else None
    se = os.environ.get("MM_SPREAD_ESTABLE")  # mm-spread-estable: "frac,segundos" (p. ej. 0.8,3600)
    if se:
        se_frac, se_w = float(se.split(",")[0]), int(se.split(",")[1])
        pol = replace(pol, gate_thr=1.0 - se_frac)
        se_tail = {}  # inst -> (t_fin, últimos se_w segundos «ancho» del día anterior)
    if variant in ("B3", "B4"):
        pol = replace(pol, stop_bp=3000.0, max_hold_secs=86400.0)
    specs = mr.load_specs(Path(specs_path))
    ctd = json.load(open(ct_path))
    ext = pickle.load(open(ext_path, "rb"))
    ext = {k: (v[0], None, None, v[3]) for k, v in ext.items()}
    scores = Path(scores)
    cache = {}
    sims = {}
    last_mid = {}  # cambios de contrato
    day = date.fromisoformat(d0)
    end = date.fromisoformat(d1)
    while day <= end:
        ds, _ = sa.load_day(Path(data), day, specs, ctd)
        breaks = contract_breaks(ds, last_mid)
        bn_day = load_bn_day(bn_dir, ds, day) if bn_dir else None
        for inst, (k, px) in breaks.items():
            if k < 0:  # el salto es entre días: se cierra al último precio bueno, antes de empezar el día
                for s_ in sims.values():
                    if s_.pos.get(inst):
                        s_._taker_close(inst, px, px, ds.t0, "cambio-contrato")
        gates = {}
        for inst, d_ in ds.insts.items():
            g = day_arrays(scores, inst, ds.t0, cache)
            if g is not None:  # day_arrays va por segundo del día; el simulador mira con el índice propio de la moneda (desde d.off)
                o_, L_ = getattr(d_, "off", 0), len(d_.bid)
                gates[inst] = (g[0][o_:o_ + L_], g[1][o_:o_ + L_])
        if despl is not None:
            gates.update(despl_gates(despl, Path(data), ds, day))
        if vpin_state is not None:  # con la puerta de desplomes a la vez: manda el mayor de los dos peligros
            for inst, (a_, b_) in vpin_gates(vpin_state, Path(data), ds, day).items():
                if inst in gates:
                    gates[inst] = (np.fmax(gates[inst][0], a_), np.fmax(gates[inst][1], b_))
                else:
                    gates[inst] = (a_, b_)
        if contra is not None:  # no abre corto tras subir ≥ contra en 24 h, ni largo tras bajar lo mismo (solo datos pasados)
            new_prev = {}
            for inst, d in ds.insts.items():
                o_ = getattr(d, "off", 0)
                with np.errstate(all="ignore"):
                    mid = np.where((d.bid > 0) & (d.ask > d.bid), (d.bid + d.ask) / 2, np.nan)
                full = np.full(86400, np.nan)
                n_ = min(len(mid), 86400 - o_)
                full[o_:o_ + n_] = mid[:n_]
                mm = np.nanmean(full.reshape(1440, 60), axis=1) if np.isfinite(full).any() else np.full(1440, np.nan)
                for k in range(1, 1440):  # el último precio conocido hacia delante
                    if not mm[k] == mm[k]:
                        mm[k] = mm[k - 1]
                new_prev[inst] = (ds.t0, mm)
                pv = prev_min.get(inst)
                if pv is None or pv[0] != ds.t0 - 86400:
                    continue
                minute = (o_ + np.arange(len(mid))) // 60
                ago = pv[1][np.minimum(minute, 1439)]
                with np.errstate(all="ignore"):
                    r = mid / ago - 1
                buy = (r <= -contra).astype(np.float32)
                sell = (r >= contra).astype(np.float32)
                if inst in gates:
                    gates[inst] = (np.fmax(gates[inst][0], buy), np.fmax(gates[inst][1], sell))
                else:
                    gates[inst] = (buy, sell)
            prev_min = new_prev
        if band is not None:  # no abre nada la hora de reloj siguiente a una hora con rango (máx/mín − 1) ≥ band (solo datos pasados)
            new_last = {}
            for inst, d in ds.insts.items():
                o_ = getattr(d, "off", 0)
                with np.errstate(all="ignore"):
                    mid = np.where((d.bid > 0) & (d.ask > d.bid), (d.bid + d.ask) / 2, np.nan)
                full = np.full(86400, np.nan)
                n_ = min(len(mid), 86400 - o_)
                full[o_:o_ + n_] = mid[:n_]
                hrs = full.reshape(24, 3600)
                with np.errstate(all="ignore"), warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    rng = np.nanmax(hrs, axis=1) / np.nanmin(hrs, axis=1) - 1
                pv = last_hour.get(inst)
                prev = np.concatenate([[pv[1] if pv is not None and pv[0] == ds.t0 - 86400 else np.nan], rng[:-1]])
                new_last[inst] = (ds.t0, rng[-1])
                hour = np.minimum((o_ + np.arange(len(mid))) // 3600, 23)
                blk = (np.nan_to_num(prev, nan=0.0)[hour] >= band).astype(np.float32)
                if inst in gates:
                    gates[inst] = (np.fmax(gates[inst][0], blk), np.fmax(gates[inst][1], blk))
                else:
                    gates[inst] = (blk, blk.copy())
            last_hour = new_last
        if se:
            new_tail = {}
            for inst, d in ds.insts.items():
                with np.errstate(all="ignore"):
                    mid = (d.bid + d.ask) / 2
                    wide = ((d.bid > 0) & (d.ask > 0) & ((d.ask - d.bid - 2 * d.tick) / mid * 1e4 >= 12.0)).astype(np.float64)
                prev = se_tail.get(inst)
                if prev is not None and prev[0] == ds.t0:
                    w = np.concatenate([prev[1], wide]); off = len(prev[1])
                else:
                    w = np.concatenate([np.full(se_w, np.nan), wide]); off = se_w
                cs = np.concatenate([[0.0], np.cumsum(np.nan_to_num(w, nan=0.0))])
                cn = np.concatenate([[0.0], np.cumsum(~np.isnan(w))])
                idx = np.arange(len(wide)) + off  # ventana [i − se_w, i): solo segundos anteriores
                num, den = cs[idx] - cs[idx - se_w], cn[idx] - cn[idx - se_w]
                frac = np.where(den >= se_w * 0.5, num / np.maximum(den, 1), 0.0)
                val = (1.0 - frac).astype(np.float32)  # bloquea si 1 − frac > 1 − se_frac
                gates[inst] = (val, val)
                if len(wide) == 86400:
                    new_tail[inst] = (ds.t0 + 86400, wide[-se_w:])
            se_tail = new_tail
        for ph in (sa.PHASES[:1] if os.environ.get("MM_TODAS") else sa.PHASES):  # con todas, las fases son iguales
            p = replace(pol, scan_phase=ph)
            sh = sims.get(sa.PHASES[0]) if ph != sa.PHASES[0] else None
            if ph not in sims:
                s = SimDyn(ds, p, ext=ext, vol_from_ext=True, share=sh)
                s.variant, s.u1, s.u2, s.u3 = variant, u1, u2, u3
                if os.environ.get("MM_CUT"):
                    a, b = os.environ["MM_CUT"].split(",")
                    s.cut = (float(a), float(b))
                sims[ph] = s
            else:
                sims[ph].set_dataset(ds, share=sh)
            sims[ph].gate = gates
            sims[ph].bn = bn_day
            sims[ph].run()
            for inst, (k, px) in breaks.items():
                if k >= 0 and sims[ph].pos.get(inst):
                    sims[ph]._taker_close(inst, px, px, ds.t0 + k, "cambio-contrato")
        print(f"{variant} {day} operaciones {[len(s.res.trips) for s in sims.values()]}", file=sys.stderr, flush=True)
        day += timedelta(days=1)
        for s in sims.values():
            s.ds = None
            for k in ("_mid", "_sig", "_rng", "_flow"):
                s.__dict__.pop(k, None)
        del ds
    out = {ph: [(t["entry_ts"], t["net_ret"], t["fees"] / t["notional"], t["how"], t["inst"], t["pnl_usd"],
                 t["exit_ts"] - t["entry_ts"], t.get("p0", math.nan), t["side"], t["notional"]) for t in s.res.trips] for ph, s in sims.items()}
    if pol.latency > 0:
        print("llenados con la orden vieja (latencia):", {ph: getattr(s.res, "ghost_fills", 0) for ph, s in sims.items()}, file=sys.stderr)
    for ph, s in sims.items():  # posiciones que siguen abiertas al cortar el tramo (cuentan en el capital final, no en lo cerrado)
        ab = {i: (s.inv[i]["side"], round(s.inv[i].get("entry_ts", 0)), s.inv[i]["entry_px"], s.mid_now.get(i), round(q * (s.mid_now.get(i, 0) - s.inv[i]["entry_px"]), 2))
              for i, q in s.pos.items() if q and i in s.inv}
        print("abiertas al final", ph, ab, file=sys.stderr)
    quoted = {ph: dict(s.res.quoted_secs) for ph, s in sims.items()}
    if os.environ.get("MM_TODAS"):
        quoted = {ph: dict(s.res.quoted_h) for ph, s in sims.items()}  # mm-sim-calibrar: segundos cotizados por moneda
    pickle.dump((variant, out, quoted, {ph: s.res.equity_end for ph, s in sims.items()}), open(out_pkl, "wb"))


def summary(pkls, m2):
    m2 = int(m2)
    res = {}
    for f in pkls:
        name, out, _, eq = pickle.load(open(f, "rb"))
        allt = [t for ph in out for t in out[ph]]
        nph = len(out)
        r = {}
        for lab, sel in (("m1", lambda t: t[0] < m2), ("m2", lambda t: t[0] >= m2)):
            ts = [t for t in allt if sel(t)]
            r[lab] = dict(n=len(ts) / nph, mean=float(np.mean([t[1] for t in ts])) if ts else 0.0,
                          usd=sum(t[5] for t in ts) / nph, golpes=sum(t[1] < -0.02 for t in ts) / nph,
                          peligro=sum(t[3] == "taker-peligro" for t in ts) / nph)
        days = {}
        for t in allt:
            d = int(t[0] // 86400)
            days[d] = days.get(d, 0.0) + t[5] / nph
        v = np.array(list(days.values()))
        r["t_dia"] = float(v.mean() / (v.std(ddof=1) / math.sqrt(len(v)))) if len(v) > 2 and v.std() > 0 else 0.0
        r["usd"] = r["m1"]["usd"] + r["m2"]["usd"]
        res[Path(f).stem] = r
    return res


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "score":
        score(*sys.argv[2:10])
    elif cmd == "sim":
        sim(*sys.argv[2:15])
    elif cmd == "breaks":
        import os
        os.environ["MM_D0"], os.environ["MM_D1"] = sys.argv[3], sys.argv[4]
        scan_breaks(*sys.argv[2:7])
    elif cmd == "summary":
        r = summary(sys.argv[3:], sys.argv[2])
        for k, v in sorted(r.items(), key=lambda x: -x[1]["usd"]):
            print(f"{k:28s} $ {v['usd']:+7.2f} · mes1 {v['m1']['n']:5.0f} ops {v['m1']['mean']*100:+.3f}% {v['m1']['usd']:+6.2f}$ "
                  f"golpes {v['m1']['golpes']:4.1f} · mes2 {v['m2']['n']:5.0f} ops {v['m2']['mean']*100:+.3f}% "
                  f"{v['m2']['usd']:+6.2f}$ golpes {v['m2']['golpes']:4.1f} · peligro {v['m1']['peligro']+v['m2']['peligro']:4.1f} "
                  f"· t {v['t_dia']:+.2f}")
