"""Simulador fuera de línea de las microtransacciones (market making en perpetuos de OKX) a partir de datos grabados.

Reproduce la lógica de edge_lab/strategies/market_maker_v2.py (MarketMakerV2 con la configuración de la v10) segundo a
segundo y deja cambiar la política de cotización con un objeto `Policy`, para probar muchas en minutos.

Datos (un SQLite por día UTC, esquema de edge_lab/recorder.py):
  bbo_1s     (ts, inst, bid, ask, bid_sz, ask_sz)                 foto del mejor precio una vez por segundo
  trades_1s  (ts, inst, buy_vol, sell_vol, n, vwap, hi, lo)       operaciones agregadas por segundo (contratos)
  trades_tick(ts, inst, px, sz, side)   OPCIONAL: cada operación con milisegundos (research/okx_hist.py la crea a
                                        partir del historial público de OKX); con ella el llenado es exacto.

Bucle (igual que MarketMakerV2.tick, una vez por segundo, en el instante s + TICK_OFFSET):
  1. cada `scan_secs` el escáner elige hasta `max_instruments` monedas con spread interior ≥ min_inner_bp (dejando un
     tick a cada lado) y volumen de 24 h ≥ min_volume_usd, por volumen (SpreadScanner.evaluate). OJO: en vivo compite
     con TODOS los perpetuos; aquí solo con las monedas que hay en los datos.
  2. por moneda: sin posición → cotiza compra en bid + offset·tick y venta en ask − offset·tick (_quote_flat, con su
     regla de «mantener» si sigue siendo el mejor precio); con posición → stop de catástrofe sobre bid/ask, máximo
     de tiempo, empate pasado `breakeven_after_secs` y orden de cierre fija (_manage_inventory).
  3. llenados con las operaciones del segundo siguiente (on_trade):
     - modo «tick» (exacto, como on_trade): una compra nuestra a px se llena con cualquier operación a precio < px, o
       = px si el agresor vende; con partial_fills la entrada se queda con lo que mide ESA operación (el resto se
       retira) y el cierre se va llenando por partes.
     - modo «agg» (fiel, para trades_1s): hay llenado si lo < px, o lo = px con sell_vol > 0 (no se sabe a qué precio
       fue la venta: puede ser optimista). Entrada: tamaño medio de operación del segundo ((buy+sell)/n). Cierre:
       volumen «elegible» = sell_vol si lo = px; si lo < px, máx(sell_vol, volumen·(px−lo)/(hi−lo)).
     - modo «agg_pes» (pesimista): solo si el precio ATRAVIESA (lo < px); volumen elegible = volumen·(px−lo)/(hi−lo).
     Si en un segundo agregado se tocan los dos lados estando sin posición, se llena primero el del lado del vwap
     (vwap < medio → la compra).
Sin funding (en vivo sí se cobra/paga: diferencia conocida, pequeña en operaciones de minutos).
"""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

TICK_OFFSET = 0.5  # instante del segundo en que «corre» el tick (okx_hist muestrea el libro en s + 0,5)


@dataclass(frozen=True)
class Policy:
    name: str = "v10"
    # escáner (SpreadScanner)
    min_inner_bp: float = 12.0
    decay_start: float = 0.0  # mm-salida-limite-baja: el cierre baja del empate a decay_bp en contra entre decay_start y decay_end (s)
    decay_end: float = 0.0
    decay_bp: float = 0.0
    shock_cut_file: str = ""  # mm-cortar-largos-modelo: JSON con los sacudones que el modelo cerraría (los demás se aguantan)
    shock_pct: float = 0.05  # sensibilidad del seguro (29-12): caída desde el máximo de 60 s
    shock_wait: float = 300.0
    shock_cut_long: bool = False  # mm-cortar-largos-sacudon: comprado y el precio cae ≥ 5 % en 60 s → cerrar a los 300 s
    max_parked: int = 0  # mm-tope-aparcado: > 0 = no abrir nada nuevo con ≥ max_parked posiciones a ≥ parked_bp en contra
    parked_bp: float = 200.0
    max_inner_bp: float = 1e9  # NUEVO: no cotiza si el spread interior es mayor (libros rotos)
    min_volume_usd: float = 5e6
    max_instruments: int = 3
    coin_bp: str = ""  # mm-escaner-por-moneda: "both" (10/12/16 pb según sus 7 días) · "relax" (solo baja a 10 pb)
    scan_order: str = "vol"  # mm-escaner-mejor: "vol" (más volumen primero, como en vivo) · "margin" (spread − k·σ primero)
    scan_secs: int = 60
    scan_phase: int = 0  # segundo del minuto en que corre el escáner (en vivo cambia con cada arranque)
    # cotización
    offset_ticks: int = 1  # 1 = un tick por dentro (v2-v10); 0 = al mejor precio (con cola); −1 = un tick detrás
    offset_spread_frac: float = 0.0  # si > 0: por dentro max(offset_ticks, frac·spread) (redondeado a ticks)
    target_mode: str = "opposite"  # "opposite": la otra orden (v2) · "bp": entrada ± target_bp
    target_bp: float = 12.0
    min_gap_fee_mult: float = 2.5  # el cierre nunca más cerca de la entrada que 2,5 comisiones maker
    # salidas (v10: stop 10 %, 4 h, empate a los 30 min, pausa de 5 min tras pérdida, freno general −20 %)
    stop_bp: float = 1000.0
    stop_on_mid: bool = False
    max_hold_secs: float = 4 * 3600.0
    breakeven_after_secs: float | None = 1800.0
    cooldown_secs: float = 300.0
    stop_cooldown_secs: float = 0.0  # mm-tras-stop-40 (A): tras un stop, tanto sin la moneda (0 = como cualquier pérdida)
    kill_drawdown: float = 0.20
    # sesgo de inventario: con posición, el cierre se acerca al empate tantos ticks por minuto
    skew_ticks_per_min: float = 0.0
    # volatilidad
    vol_secs: int = 60  # ventana de la volatilidad de 1 s (precio medio)
    vol_widen_k: float = 0.0  # spread mínimo = min_inner_bp + k · σ(1 s en bp)
    vol_base_bp: float | None = None  # si se da: spread mínimo = máx(min_inner_bp, vol_base_bp + k·σ)
    pause_range: float = 0.0  # no abre si (máx/mín − 1) del precio medio en pause_secs ≥ pause_range (0 = no)
    pause_secs: int = 1800
    # freno por moneda nerviosa con velas de 1 min de OKX (Sim(ext=…), research/candles.py): no abre si el rango
    # (máx/mín − 1) de los últimos 30 min / 4 h ≥ umbral (0 = no)
    brake30: float = 0.0
    brake4h: float = 0.0
    # un solo lado
    imb_lo: float = 0.0  # imb = bid_sz/(bid_sz+ask_sz): no compra si imb < imb_lo; no vende si imb > 1 − imb_lo
    imb_invert: bool = False  # la hipótesis contraria (no compra si imb > 1 − imb_lo …)
    flow_secs: int = 0  # flujo = (compras − ventas)/total en los últimos N s
    flow_thr: float = 0.0  # no compra si flujo < −thr; no vende si flujo > thr
    flow_invert: bool = False
    # filtro de golpes (mm-golpes-filtro): no cotiza el lado cuya probabilidad de golpe (Sim.gate[inst] = (p_compra,
    # p_venta) por segundo, calculada fuera con datos anteriores) supera gate_thr; sin puntuación, no filtra
    gate_thr: float | None = None
    # deriva: no vende si el precio medio subió ≥ drift_bp en drift_secs; no compra si cayó ≥ drift_bp
    drift_secs: int = 0
    drift_bp: float = 0.0
    drift_invert: bool = False
    # tamaño
    sizing: str = "active"  # "active" (v10) · "fixed" (v4: capital·0,9/3) · "usd" (fixed_usd) · "cap" (v10 con tope 1/3)
    fixed_usd: float = 30.0
    quoted_hourly: bool = False  # cerebro del escáner: apunta (moneda, hora) → veces cotizada
    gap_double_bp: float = 0.0  # mm-gap-lote-doble (27-12): lote ×2 en el lado con gap de Binance a 10 s ≥ esto (0 = no); necesita sim.bn
    inv_net_frac: float = 0.0  # mm-avellaneda (29-12): con la cartera neta larga (o corta) > fracción del capital, no abre más en ese sentido
    leverage: float = 1.0  # mm-apalancamiento (29-12): el lote se calcula sobre capital × apalancamiento (1 = sin apalancamiento)
    cap_frac: float = 1 / 3  # con sizing "cap": tope del lote como fracción de la base (mm-tope-fino, 27-12)
    lot_fraction: float = 0.9
    partial_fills: bool = True
    # regla del lote (30-12, §186): impacto de los cierres a mercado y tope del lote según el volumen
    impact_y: float = 0.0  # cierre a mercado: precio peor en Y · σ_día · √(nocional / volumen 24 h) (ley de la raíz cuadrada; 0 = sin impacto)
    lot_vol_frac: float = 0.0  # tope del lote: esta fracción del volumen de 24 h de la moneda en USD (0 = sin tope)
    # comisiones y cuenta (config.py: EDGE_PERP_MAKER_FEE 0,0002 · EDGE_PERP_TAKER_FEE 0,0005; capital 100)
    maker_fee: float = 0.0002
    taker_fee: float = 0.0005
    capital: float = 100.0
    max_quote_age: float = 5.0
    # datos
    fill_mode: str = "tick"  # "tick" | "agg" | "agg_pes"
    latency: float = 0.0  # s (solo fill_mode "tick"): una orden nueva vale desde now+latency y la que se retira o se mueve sigue viva hasta now+latency (mejoras §2, 27-12)
    agg_lag: int = 0  # con trades_1s: 0 = operaciones del mismo segundo de la foto (como graba la grabadora)


V10 = Policy()


def inner_spread_bp(bid: float, ask: float, tick: float) -> float:
    mid = (bid + ask) / 2
    return (ask - bid - 2 * tick) / mid * 1e4 if mid > 0 else 0.0


# ------------------------------------------------------------------------------------------------------------------
# datos
# ------------------------------------------------------------------------------------------------------------------
@dataclass
class InstData:
    inst: str
    tick: float
    ct: float
    bid: np.ndarray
    ask: np.ndarray
    bsz: np.ndarray
    asz: np.ndarray
    bv: np.ndarray
    sv: np.ndarray
    n: np.ndarray
    vwap: np.ndarray
    hi: np.ndarray
    lo: np.ndarray
    vol24: np.ndarray  # volumen de 24 h en USD (rodante) en cada segundo
    tt: np.ndarray | None = None  # operaciones sueltas: ts
    tp: np.ndarray | None = None
    tsz: np.ndarray | None = None
    tbuy: np.ndarray | None = None
    tidx: np.ndarray | None = None  # primer índice de operación con ts ≥ t0 + off + s + TICK_OFFSET
    off: int = 0  # los arrays empiezan en el segundo t0 + off del Dataset
    L: int = 0


@dataclass
class Dataset:
    t0: int
    T: int
    insts: dict[str, InstData]


def load(files: list[Path], specs: dict[str, dict], insts: list[str] | None = None, max_quote_age: float = 5.0,
         want_ticks: bool = True) -> Dataset:
    """Carga varios días seguidos (archivos de la grabadora u okx_hist) en arrays por segundo.

    Cada moneda guarda sus arrays solo entre su primer y su último segundo con libro (InstData.off = desplazamiento
    respecto a t0), para que la grabadora (~80 monedas que entran y salen) quepa en memoria."""
    files = sorted(files)
    if insts is None:
        insts = sorted(specs)
    code = {x: k for k, x in enumerate(insts)}
    q_inst = f" WHERE inst IN ({','.join('?' * len(insts))})"
    chunks_b: dict[int, list] = {}
    chunks_t: dict[int, list] = {}
    chunks_k: dict[int, list] = {}
    for f in files:
        c = sqlite3.connect(f)
        tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table, cols, dest in (("bbo_1s", "ts, inst, bid, ask, bid_sz, ask_sz", chunks_b),
                                  ("trades_1s", "ts, inst, buy_vol, sell_vol, n, vwap, hi, lo", chunks_t)):
            rows = c.execute(f"SELECT {cols} FROM {table}{q_inst}", tuple(insts)).fetchall()
            if not rows:
                continue
            ic = np.fromiter((code[r[1]] for r in rows), dtype=np.int32, count=len(rows))
            a = np.array([(r[0],) + tuple(r[2:]) for r in rows], dtype=float)
            del rows
            for k in np.unique(ic):
                dest.setdefault(int(k), []).append(a[ic == k])
        if want_ticks and "trades_tick" in tables:
            rows = c.execute(f"SELECT ts, inst, px, sz, side FROM trades_tick{q_inst}", tuple(insts)).fetchall()
            if rows:
                ic = np.fromiter((code[r[1]] for r in rows), dtype=np.int32, count=len(rows))
                a = np.array([(r[0], r[2], r[3], 1.0 if r[4] == "buy" else 0.0) for r in rows], dtype=float)
                del rows
                for k in np.unique(ic):
                    chunks_k.setdefault(int(k), []).append(a[ic == k])
        c.close()
    if not chunks_b:
        raise ValueError("sin datos de bbo_1s")
    t0 = int(min(np.min(ch[:, 0]) for v in chunks_b.values() for ch in v))
    t_last = int(max(np.max(ch[:, 0]) for v in chunks_b.values() for ch in v))
    T = t_last - t0 + 1
    out = {}
    for k, chs in chunks_b.items():
        inst = insts[k]
        sp = specs[inst]
        a = np.concatenate(chs)
        first, last = int(a[:, 0].min()), int(a[:, 0].max())
        off, L = first - t0, last - first + 1 + int(max_quote_age)
        L = min(L, T - off)
        bid, ask, bsz, asz = (np.full(L, np.nan) for _ in range(4))
        idx = a[:, 0].astype(int) - first
        bid[idx], ask[idx], bsz[idx], asz[idx] = a[:, 1], a[:, 2], a[:, 3], a[:, 4]
        # la foto vale como mucho max_quote_age s (state.quote(max_age=5))
        bid, ask, bsz, asz = (_ffill(x, int(max_quote_age)) for x in (bid, ask, bsz, asz))
        bv, sv, n, vwap = (np.zeros(L) for _ in range(4))
        hi, lo = np.full(L, np.nan), np.full(L, np.nan)
        prev_notional = 0.0
        if k in chunks_t:
            a = np.concatenate(chunks_t[k])
            j = a[:, 0].astype(int) - first
            ok = (j >= 0) & (j < L)
            jj, aa = j[ok], a[ok]
            bv[jj], sv[jj], n[jj], vwap[jj], hi[jj], lo[jj] = (aa[:, c_] for c_ in range(1, 7))
            pre = (j < 0) & (j >= -86400)  # operaciones de antes del primer libro: cuentan para el volumen de 24 h
            _ = pre  # (aproximación: se ignoran; okx_hist carga el día anterior completo)
        notional = (bv + sv) * sp["ct"] * vwap
        cs = np.concatenate([[0.0], np.cumsum(notional)])
        kk = np.arange(L)
        vol24 = cs[kk + 1] - cs[np.maximum(kk + 1 - 86400, 0)] + prev_notional
        d = InstData(inst, sp["tick"], sp["ct"], bid, ask, bsz, asz, bv, sv, n, vwap, hi, lo, vol24)
        d.off, d.L = off, L
        if k in chunks_k:
            a = np.concatenate(chunks_k[k])
            a = a[np.argsort(a[:, 0], kind="stable")]
            d.tt, d.tp, d.tsz, d.tbuy = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
            d.tidx = np.searchsorted(d.tt, first + np.arange(L + 1) + TICK_OFFSET, side="left")
        out[inst] = d
    return Dataset(t0, T, out)


def _ffill(x: np.ndarray, limit: int) -> np.ndarray:
    """Rellena hacia delante como mucho `limit` segundos."""
    n = len(x)
    valid = ~np.isnan(x)
    last = np.where(valid, np.arange(n), -10**9)
    last = np.maximum.accumulate(last)
    ok = (np.arange(n) - last) <= limit
    out = np.full(n, np.nan)
    out[ok] = x[last[ok]]
    return out


# ------------------------------------------------------------------------------------------------------------------
# motor
# ------------------------------------------------------------------------------------------------------------------
@dataclass
class Order:
    side: str
    px: float
    qty: float
    placed_ts: float
    queue: float = 0.0  # contratos por delante (solo si offset_ticks ≤ 0)


@dataclass
class Result:
    policy: Policy
    trips: list[dict] = field(default_factory=list)
    equity_end: float = 0.0
    max_dd: float = 0.0
    quoted_secs: dict = field(default_factory=dict)
    quoted_h: dict = field(default_factory=dict)
    halted_ts: float | None = None

    def summary(self) -> dict:
        nets = [t["net_ret"] for t in self.trips]
        how = [t["how"] for t in self.trips]
        return {
            "policy": self.policy.name, "n": len(nets),
            "mean_pct": 100 * float(np.mean(nets)) if nets else 0.0,
            "sum_pct": 100 * float(np.sum(nets)) if nets else 0.0,
            "pnl_usd": sum(t["pnl_usd"] for t in self.trips),
            "win": float(np.mean([x > 0 for x in nets])) if nets else 0.0,
            "stops": sum(h == "taker-stop" for h in how), "timeouts": sum(h == "taker-timeout" for h in how),
            "empates": sum(h == "maker-empate" for h in how), "worst_pct": 100 * min(nets) if nets else 0.0,
            "equity_end": self.equity_end, "max_dd_pct": 100 * self.max_dd,
        }


class Sim:
    def __init__(self, ds: Dataset, pol: Policy, start_ts: float | None = None, end_ts: float | None = None,
                 pauses: list[tuple[float, str, float | None]] = (), down: list[tuple[float, float]] = (),
                 ext: dict | None = None, vol_from_ext: bool = False, share: "Sim | None" = None):
        """share: otra Sim con la misma política salvo scan_phase sobre el mismo ds: reutiliza sus series
        precalculadas (ahorra memoria con varias fases).
        pauses: (cuándo, moneda, hasta | None = quitar la pausa), como «pausar_moneda» del vigilante (usa el
        cooldown). down: intervalos con el laboratorio caído (ni cotiza, ni vigila, ni se ejecuta nada)."""
        self.ds, self.p = ds, pol
        self.ext = ext or {}
        self.vol_from_ext = vol_from_ext  # volumen de 24 h del escáner con velas de 1 min (ext[inst][3])
        self.pauses = sorted(pauses, key=lambda x: x[0])
        self.down = [(int(a) - ds.t0, int(b) - ds.t0) for a, b in down]
        self.start_i = 0 if start_ts is None else max(0, int(start_ts) - ds.t0)
        self.end_i = ds.T if end_ts is None else min(ds.T, int(end_ts) - ds.t0)
        self.pos: dict[str, float] = {}  # signo = lado, en monedas
        self.inv: dict[str, dict] = {}
        self.orders: dict[str, dict[str, Order]] = {i: {} for i in ds.insts}
        self._prev: dict[str, dict] = {}  # latencia: órdenes de antes de la decisión de este segundo
        self.cooldown: dict[str, float] = {}
        self.selected: list[str] = []
        self.realized = 0.0
        self.halted = False
        self.res = Result(pol)
        self.peak = pol.capital
        self.mid_now: dict[str, float] = {}
        self.gate: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        self.gate_blocked: dict[str, int] = {"buy": 0, "sell": 0}  # segundos con el lado quitado por el filtro
        if pol.fill_mode == "tick" and any(d.tt is None for d in ds.insts.values() if d.n.sum() > 0):
            raise ValueError("fill_mode='tick' necesita la tabla trades_tick; usa 'agg' o 'agg_pes'")
        self._prep(share)

    def set_dataset(self, ds: "Dataset", share: "Sim | None" = None) -> None:
        """Encadena otro tramo (p. ej. el día siguiente) conservando posiciones, órdenes, pausas y la cuenta."""
        self.ds = ds
        for i in ds.insts:
            self.orders.setdefault(i, {})
        self.start_i, self.end_i = 0, ds.T
        self.down = []
        self._prep(share)

    def _prep(self, share: "Sim | None" = None) -> None:
        ds, pol = self.ds, self.p
        if share is not None and share.ds is ds:
            for k in ("_mid", "_sig", "_rng", "_flow"):
                if hasattr(share, k):
                    setattr(self, k, getattr(share, k))
            return
        # volatilidad y rango del precio medio (para vol_widen y pause)
        self._mid = {i: (d.bid + d.ask) / 2 for i, d in ds.insts.items()}
        if pol.vol_widen_k > 0:
            self._sig = {i: _roll_std_bp(m, pol.vol_secs) for i, m in self._mid.items()}
        if pol.pause_range > 0:
            self._rng = {i: _roll_range(m, pol.pause_secs) for i, m in self._mid.items()}
        if pol.flow_secs > 0:
            self._flow = {}
            for i, d in ds.insts.items():
                cb = np.concatenate([[0.0], np.cumsum(d.bv)])
                cs_ = np.concatenate([[0.0], np.cumsum(d.sv)])
                k = np.arange(d.L)
                lo_ = np.maximum(k + 1 - pol.flow_secs, 0)
                b, s = cb[k + 1] - cb[lo_], cs_[k + 1] - cs_[lo_]
                with np.errstate(invalid="ignore", divide="ignore"):
                    self._flow[i] = np.where(b + s > 0, (b - s) / (b + s), 0.0)

    # --- cuenta ---------------------------------------------------------------------------------------------------
    def _shock_keep(self, inst: str, now: float) -> bool:
        """mm-cortar-largos-modelo: True si el sacudón está entre los episodios y el modelo NO lo cerraría."""
        if not self.p.shock_cut_file:
            return False
        v = self.__dict__.get("_cuts")
        if v is None:
            import json as _j
            v = self._cuts = _j.load(open(self.p.shock_cut_file))
        near = lambda xs: any(abs(t - now) <= 90 for t in xs)
        return near(v["all"].get(inst, [])) and not near(v["cut"].get(inst, []))

    def _parked(self) -> int:
        """Posiciones abiertas que van ≥ parked_bp en contra (mm-tope-aparcado)."""
        n = 0
        for inst, q in self.pos.items():
            inv, m = self.inv.get(inst), self.mid_now.get(inst)
            if q and inv is not None and m:
                if (m / inv["entry_px"] - 1) * (1 if q > 0 else -1) * 1e4 <= -self.p.parked_bp:
                    n += 1
        return n

    def equity(self) -> float:
        u = 0.0
        for inst, q in self.pos.items():
            inv = self.inv.get(inst)
            m = self.mid_now.get(inst)
            if inv is not None and m is not None:
                u += q * (m - inv["entry_px"])
        return self.p.capital + self.realized + u

    def lot_usd(self, inst: str) -> float:
        p = self.p
        if p.sizing == "usd":
            return p.fixed_usd
        base = p.capital * p.lot_fraction
        if p.sizing == "fixed":
            return base / p.max_instruments
        base = max(self.equity(), 0.0) * p.lot_fraction * p.leverage
        active = set(self.selected) | set(self.pos) | {inst}
        used = sum(abs(q) * self.mid_now.get(i, 0.0) for i, q in self.pos.items() if i != inst)
        lot = max(0.0, min(base / max(len(active), 1), base - used))
        if p.sizing == "cap":
            lot = min(lot, base * p.cap_frac)
        if p.lot_vol_frac > 0:
            v = self._vol24_now(inst)
            if v == v:
                lot = min(lot, p.lot_vol_frac * v)
        return lot

    def _vol24_now(self, inst: str, now: float | None = None) -> float:
        d = self.ds.insts.get(inst)
        if d is None:
            return float("nan")
        t = self.__dict__.get("_now", 0.0) if now is None else now
        if getattr(self, "vol_from_ext", False):  # historial: el volumen de 24 h sale de las velas (como el escáner)
            e = self.ext.get(inst)
            m = int(t // 60) - e[0] if e else -1
            return float(e[3][m]) if e and 0 <= m < len(e[3]) else float("nan")
        i = int(min(max(t - self.ds.t0 - d.off, 0), d.L - 1))
        return float(d.vol24[i])

    def _sigma_day(self, inst: str) -> float:
        """σ diaria del precio medio de la moneda (rendimientos de 60 s × √1440), una vez por día; solo para el coste del impacto."""
        c = self.__dict__.setdefault("_sig_day", {})
        if inst not in c:
            m = self._mid[inst][::60]
            with np.errstate(all="ignore"):
                r = np.diff(np.log(m))
            r = r[np.isfinite(r)]
            c[inst] = float(np.std(r) * math.sqrt(1440)) if len(r) > 10 else 0.05
        return c[inst]

    # --- bucle ----------------------------------------------------------------------------------------------------
    def run(self) -> Result:
        p, ds = self.p, self.ds
        pk = 0
        i = self.start_i
        while i < self.end_i:
            now = ds.t0 + i + TICK_OFFSET
            self._now = now
            while pk < len(self.pauses) and self.pauses[pk][0] <= now:
                _, inst_p, until = self.pauses[pk]
                if until is None:
                    self.cooldown.pop(inst_p, None)
                else:
                    self.cooldown[inst_p] = max(self.cooldown.get(inst_p, 0.0), until)
                pk += 1
            if self.down and any(a <= i < b for a, b in self.down):
                for o in self.orders.values():
                    o.clear()
                i += 1
                continue
            if (ds.t0 + i) % p.scan_secs == p.scan_phase % p.scan_secs or i == self.start_i:
                self._scan(i)
            active = sorted(x for x in set(self.selected) | set(self.pos) | {k for k, o in self.orders.items() if o}
                            if x in ds.insts)  # al encadenar días, una moneda puede faltar ese día
            if not active:
                # nada que hacer hasta el próximo escaneo (o la próxima pausa): salto
                nxt = i + 1 + ((p.scan_phase - (ds.t0 + i + 1)) % p.scan_secs)
                if pk < len(self.pauses):
                    nxt = min(nxt, max(i + 1, int(self.pauses[pk][0] - ds.t0)))
                i = min(nxt, self.end_i)
                continue
            for inst in active:
                d = ds.insts[inst]
                li = i - d.off
                if 0 <= li < d.L:
                    b = d.bid[li]
                    if b == b:
                        self.mid_now[inst] = (b + d.ask[li]) / 2
            if not self.halted:
                self._check_kill(now)
            for inst in active:
                d = ds.insts[inst]
                li = i - d.off
                orders = self.orders[inst]
                bid, ask = (d.bid[li], d.ask[li]) if 0 <= li < d.L else (math.nan, math.nan)
                if not (bid == bid) or bid <= 0 or ask <= bid:
                    if not self.pos.get(inst):
                        orders.clear()
                    continue
                if self.p.latency > 0:
                    self._prev[inst] = {sd: (o, replace(o)) for sd, o in orders.items()}
                if self.pos.get(inst, 0.0) == 0:
                    if self.p.max_parked and self._parked() >= self.p.max_parked:
                        orders.clear()
                        continue
                    self._quote_flat(inst, d, li, now, orders)
                else:
                    self._manage(inst, d, li, now, orders)
            for inst in active:
                if self.orders[inst] or self._prev.get(inst):
                    d = ds.insts[inst]
                    li = i - d.off
                    if 0 <= li < d.L:
                        self._fills(inst, d, li)
            eq = self.equity()
            self.peak = max(self.peak, eq)
            if self.peak > 0:
                self.res.max_dd = max(self.res.max_dd, 1 - eq / self.peak)
            i += 1
        self.res.equity_end = self.equity()
        return self.res

    def _scan(self, i: int) -> None:
        p, ok = self.p, []
        for inst, d in self.ds.insts.items():
            li = i - d.off
            if li < 0 or li >= d.L:
                continue
            b, a = d.bid[li], d.ask[li]
            if not (b == b) or b <= 0 or a <= b:
                continue
            inner = inner_spread_bp(b, a, d.tick)
            if self.vol_from_ext:
                e = self.ext.get(inst)
                m = (self.ds.t0 + i) // 60 - e[0] if e else -1
                vol = e[3][m] if e and 0 <= m < len(e[3]) else 0.0
            else:
                vol = d.vol24[li]
            if inner >= self._coin_min(inst, self.ds.t0 + i) and vol >= p.min_volume_usd:
                if p.scan_order == "margin":
                    sg = self._sig[inst][li] if p.vol_widen_k > 0 else 0.0
                    ok.append((-(inner - p.vol_widen_k * (sg if sg == sg else 0.0)), inst))
                else:
                    ok.append((-vol, inst))
        ok.sort()
        self.selected = [x[1] for x in ok[: p.max_instruments]]

    def _check_kill(self, now: float) -> None:
        if self.equity() < self.p.capital * (1 - self.p.kill_drawdown):
            self.halted = True
            self.res.halted_ts = now

    def _quote_flat(self, inst: str, d: InstData, i: int, now: float, orders: dict) -> None:
        p = self.p
        bid, ask, tick = d.bid[i], d.ask[i], d.tick
        inner = inner_spread_bp(bid, ask, tick)
        need = self._coin_min(inst, now)
        if p.vol_widen_k > 0:
            sg = self._sig[inst][i]
            extra = p.vol_widen_k * (sg if sg == sg else 0.0)
            need = max(need, p.vol_base_bp + extra) if p.vol_base_bp is not None else need + extra
        ok = (not self.halted and inst in self.selected and tick > 0 and now >= self.cooldown.get(inst, 0)
              and need <= inner <= p.max_inner_bp)
        if ok and p.pause_range > 0:
            r = self._rng[inst][i]
            ok = not (r == r and r >= p.pause_range)
        if ok and (p.brake30 > 0 or p.brake4h > 0):
            e = self.ext.get(inst)
            if e is None:
                ok = False  # sin velas no se sabe: no abre (como la v12)
            else:
                m = int(now // 60) - e[0]
                r30 = e[1][m] if 0 <= m < len(e[1]) else math.nan
                r4 = e[2][m] if 0 <= m < len(e[2]) else math.nan
                if (p.brake30 > 0 and not (r30 < p.brake30)) or (p.brake4h > 0 and not (r4 < p.brake4h)):
                    ok = False
        if not ok:
            orders.clear()
            return
        sides = {"buy", "sell"}
        if p.imb_lo > 0:
            bs, as_ = d.bsz[i], d.asz[i]
            imb = bs / (bs + as_) if bs + as_ > 0 else 0.5
            weak_bid, weak_ask = imb < p.imb_lo, imb > 1 - p.imb_lo
            if p.imb_invert:
                weak_bid, weak_ask = weak_ask, weak_bid
            if weak_bid:
                sides.discard("buy")
            if weak_ask:
                sides.discard("sell")
        if p.drift_secs > 0 and p.drift_bp > 0:
            m = self._mid[inst]
            j0 = i - p.drift_secs
            if j0 >= 0 and m[j0] == m[j0] and m[i] == m[i]:
                dr = (m[i] / m[j0] - 1) * 1e4
                up, down = dr >= p.drift_bp, dr <= -p.drift_bp
                if p.drift_invert:
                    up, down = down, up
                if up:
                    sides.discard("sell")
                if down:
                    sides.discard("buy")
        if p.flow_secs > 0 and p.flow_thr > 0:
            fl = self._flow[inst][i]
            sell_flow, buy_flow = fl < -p.flow_thr, fl > p.flow_thr
            if p.flow_invert:
                sell_flow, buy_flow = buy_flow, sell_flow
            if sell_flow:
                sides.discard("buy")
            if buy_flow:
                sides.discard("sell")
        if p.inv_net_frac > 0:
            net = sum(q * self.mid_now.get(j, 0.0) for j, q in self.pos.items() if j != inst)
            lim = p.inv_net_frac * max(self.equity(), 0.0)
            if net >= lim:
                sides.discard("buy")
            if net <= -lim:
                sides.discard("sell")
        if p.gate_thr is not None:
            g = self.gate.get(inst)
            if g is not None:
                for side, arr in (("buy", g[0]), ("sell", g[1])):
                    if side in sides and arr[i] > p.gate_thr:
                        sides.discard(side)
                        self.gate_blocked[side] += 1
        self.res.quoted_secs[inst] = self.res.quoted_secs.get(inst, 0) + 1
        if self.p.quoted_hourly:  # cerebro del escáner (30-12): cuánto se cotizó cada moneda cada hora
            k = (inst, int(now // 3600))
            self.res.quoted_h[k] = self.res.quoted_h.get(k, 0) + 1
        lot = self.lot_usd(inst) / ((bid + ask) / 2)
        if lot <= 0:
            orders.clear()
            return
        k = p.offset_ticks
        if p.offset_spread_frac > 0:
            k = max(k, int(round(p.offset_spread_frac * (ask - bid) / tick)))
        if k > 1:  # nunca cruzar el medio: la compra queda por debajo de la venta
            k = max(1, min(k, int((round((ask - bid) / tick) - 1) // 2)))
        gap = self._bn_gap(inst, d, i) if p.gap_double_bp > 0 else None
        for side, px, best, sz in (("buy", bid + k * tick, bid, d.bsz[i]), ("sell", ask - k * tick, ask, d.asz[i])):
            if side not in sides:
                orders.pop(side, None)
                continue
            q_lot = lot
            if gap is not None and (gap if side == "buy" else -gap) >= p.gap_double_bp:
                q_lot = 2 * lot
                self.res.gap_doubled = getattr(self.res, "gap_doubled", 0) + 1
            o = orders.get(side)
            keep = o is not None and (abs(o.px - px) < 1e-12 or abs(o.px - best) < 1e-12)
            if keep:
                o.qty = q_lot
            else:
                q = 0.0 if k > 0 else (sz if k == 0 else math.inf)
                orders[side] = Order(side, px, q_lot, now + p.latency, queue=q)

    def _bn_gap(self, inst: str, d: InstData, i: int):
        """Gap para una compra: −(cambio de Binance − cambio del medio de OKX) de i−11 a i−1, en pb (como research/mm_binance/adelanta.py).
        Positivo = Binance ya ha bajado más que OKX. Para una venta, el signo contrario. None si falta algún precio."""
        bn = getattr(self, "bn", None)
        b = bn.get(inst) if bn else None
        if b is None or i < 11:
            return None
        g = i + d.off  # bn va por segundo del día; i es el índice propio de la moneda
        if g - 11 < 0 or g - 1 >= len(b):
            return None
        b1, b0 = b[g - 1], b[g - 11]
        m = self._mid[inst]
        o1, o0 = m[i - 1], m[i - 11]
        if not (b1 > 0 and b0 > 0 and o1 > 0 and o0 > 0):
            return None
        return -(math.log(b1 / b0) - math.log(o1 / o0)) * 1e4

    def _manage(self, inst: str, d: InstData, i: int, now: float, orders: dict) -> None:
        p = self.p
        pos = self.pos[inst]
        inv = self.inv[inst]
        orders.pop("buy" if pos > 0 else "sell", None)
        held = now - inv["entry_ts"]
        bid, ask = d.bid[i], d.ask[i]
        be = p.breakeven_after_secs
        side = "sell" if pos > 0 else "buy"
        if be is not None and held > be and not inv.get("even"):
            f = p.min_gap_fee_mult * p.maker_fee
            even = inv["entry_px"] * (1 + f) if pos > 0 else inv["entry_px"] * (1 - f)
            inv["target"] = min(inv["target"], even) if pos > 0 else max(inv["target"], even)
            inv["even"] = True
            orders.pop(side, None)
        if p.stop_on_mid:
            lo_px = hi_px = (bid + ask) / 2
        else:
            lo_px, hi_px = bid, ask
        adverse = (lo_px < inv["entry_px"] * (1 - p.stop_bp / 1e4) if pos > 0
                   else hi_px > inv["entry_px"] * (1 + p.stop_bp / 1e4))
        if p.shock_cut_long and pos > 0:
            if "shock_t" not in inv:
                lo = max(0, i - 60)
                mx = np.nanmax((d.bid[lo:i + 1] + d.ask[lo:i + 1]) / 2)
                if mx > 0 and (bid + ask) / 2 / mx - 1 <= -p.shock_pct:
                    inv["shock_t"] = now
                    inv["shock_keep"] = self._shock_keep(inst, now)
            elif not inv.get("shock_keep") and now >= inv["shock_t"] + p.shock_wait:
                self._taker_close(inst, bid, ask, now, "sacudon")
                return
        if held > p.max_hold_secs or adverse or self.halted:
            self._taker_close(inst, bid, ask, now, "stop" if adverse else ("halt" if self.halted else "timeout"))
            return
        px = inv["target"]
        if p.decay_end > p.decay_start and held > p.decay_start:
            f = p.min_gap_fee_mult * p.maker_fee
            even = inv["entry_px"] * (1 + f) if pos > 0 else inv["entry_px"] * (1 - f)
            worst = inv["entry_px"] * (1 - p.decay_bp / 1e4) if pos > 0 else inv["entry_px"] * (1 + p.decay_bp / 1e4)
            k = min(1.0, (held - p.decay_start) / (p.decay_end - p.decay_start))
            dp = even + k * (worst - even)
            px = min(px, dp) if pos > 0 else max(px, dp)
            px = (math.floor(px / d.tick) if pos > 0 else math.ceil(px / d.tick)) * d.tick
            px = max(px, (math.floor(bid / d.tick) + 1) * d.tick) if pos > 0 else min(px, (math.ceil(ask / d.tick) - 1) * d.tick)
        if p.skew_ticks_per_min > 0:
            f = p.min_gap_fee_mult * p.maker_fee
            floor = inv["entry_px"] * (1 + f) if pos > 0 else inv["entry_px"] * (1 - f)
            shift = p.skew_ticks_per_min * held / 60 * d.tick
            px = max(px - shift, floor) if pos > 0 else min(px + shift, floor)
            px = round(px / d.tick) * d.tick
        o = orders.get(side)
        if o is None or abs(o.px - px) > 1e-12:
            orders[side] = Order(side, px, abs(pos), now + self.p.latency)
        orders[side].qty = abs(pos)

    # --- llenados -------------------------------------------------------------------------------------------------
    def _fills(self, inst: str, d: InstData, i: int) -> None:
        mode = self.p.fill_mode
        if mode == "tick":
            a, b = d.tidx[i], d.tidx[i + 1]
            if self.p.latency > 0:
                a = self._ghost_fills(inst, d, a, b, self.ds.t0 + d.off + i + TICK_OFFSET + self.p.latency)
            for j in range(a, b):
                if not self.orders[inst]:
                    return
                self._on_trade(inst, d, d.tt[j], d.tp[j], float(d.tsz[j]), "buy" if d.tbuy[j] else "sell")
            return
        j = i + self.p.agg_lag
        if j >= d.L or d.n[j] <= 0:
            return
        self._on_agg(inst, d, i, j)

    def _ghost_fills(self, inst: str, d: InstData, a: int, b: int, until: float) -> int:
        """Latencia: hasta `until`, las órdenes que se acaban de retirar o mover siguen en el libro (su retirada no ha llegado) y las
        nuevas todavía no. Si alguna vieja se llena, este segundo no quedan más órdenes (la siguiente decisión ya ve la posición)."""
        prev = self._prev.pop(inst, {})
        cur = self.orders[inst]
        ghosts = {sd: cp for sd, (orig, cp) in prev.items() if cur.get(sd) is not orig}
        if not ghosts:
            return a
        pos0 = self.pos.get(inst, 0.0)
        live = {sd: o for sd, o in cur.items() if sd not in ghosts}
        self.orders[inst] = {**live, **ghosts}
        j = a
        while j < b and d.tt[j] < until:
            if self.orders[inst]:
                self._on_trade(inst, d, d.tt[j], d.tp[j], float(d.tsz[j]), "buy" if d.tbuy[j] else "sell")
            j += 1
        if self.pos.get(inst, 0.0) != pos0:
            self.res.ghost_fills = getattr(self.res, "ghost_fills", 0) + 1
            self.orders[inst] = {}
        else:
            self.orders[inst] = cur
        return j

    def _on_trade(self, inst: str, d: InstData, ts: float, px: float, sz: float, side_t: str) -> None:
        orders = self.orders[inst]
        for side, o in list(orders.items()):
            if ts < o.placed_ts:
                continue
            if side == "buy":
                through, at = px < o.px - 1e-12, abs(px - o.px) <= 1e-12 and side_t == "sell"
            else:
                through, at = px > o.px + 1e-12, abs(px - o.px) <= 1e-12 and side_t == "buy"
            avail = sz
            if at and not through and o.queue > 0:  # con cola por delante (offset ≤ 0): primero se come la cola
                eat = min(o.queue, sz)
                o.queue -= eat
                avail = sz - eat
                if avail <= 0:
                    continue
            if through or at:
                qty = o.qty
                if self.p.partial_fills:
                    qty = min(o.qty, avail * d.ct)
                if qty <= 0:
                    return
                self._apply(inst, o, side, ts, qty)
                return

    def _on_agg(self, inst: str, d: InstData, i: int, j: int) -> None:
        orders = self.orders[inst]
        pes = self.p.fill_mode == "agg_pes"
        bv, sv, n, vwap, hi, lo = d.bv[j], d.sv[j], d.n[j], d.vwap[j], d.hi[j], d.lo[j]
        vol = bv + sv
        hits = []
        for side, o in orders.items():
            if side == "buy":
                through, at, same = lo < o.px - 1e-12, abs(lo - o.px) <= 1e-12, sv
                frac = (o.px - lo) / (hi - lo) if hi > lo else 1.0
            else:
                through, at, same = hi > o.px + 1e-12, abs(hi - o.px) <= 1e-12, bv
                frac = (hi - o.px) / (hi - lo) if hi > lo else 1.0
            if pes:
                if not through:
                    continue
                elig = vol * frac
            else:
                if not (through or (at and same > 0)):
                    continue
                elig = max(same, vol * frac) if through else same
            if o.queue > 0 and not through:
                eat = min(o.queue, elig)
                o.queue -= eat
                elig -= eat
                if elig <= 0:
                    continue
            hits.append((side, o, elig))
        if not hits:
            return
        if len(hits) > 1:
            mid = (d.bid[i] + d.ask[i]) / 2
            hits.sort(key=lambda h: 0 if (h[0] == "buy") == (vwap < mid) else 1)
        side, o, elig = hits[0]
        flat = self.pos.get(inst, 0.0) == 0
        qty = o.qty
        if self.p.partial_fills:
            qty = min(o.qty, (vol / n if flat else elig) * d.ct)
        if qty > 0:
            self._apply(inst, o, side, self.ds.t0 + d.off + j + 0.999, qty)

    def _apply(self, inst: str, o: Order, side: str, ts: float, qty: float) -> None:
        orders = self.orders[inst]
        flat = self.pos.get(inst, 0.0) == 0
        if qty >= o.qty * (1 - 1e-9) or flat:
            orders.pop(side, None)
        else:
            o.qty -= qty
        p = self.p
        fee = qty * o.px * p.maker_fee
        self.realized -= fee
        sign = 1 if side == "buy" else -1
        if flat:
            other = orders.get("sell" if side == "buy" else "buy")
            min_gap = p.min_gap_fee_mult * p.maker_fee
            if p.target_mode == "bp":
                tgt = o.px * (1 + sign * p.target_bp / 1e4)
                other = None
            else:
                tgt = other.px if other else None
            if side == "buy":
                floor = o.px * (1 + min_gap)
                target = max(tgt, floor) if tgt else floor
            else:
                cap = o.px * (1 - min_gap)
                target = min(tgt, cap) if tgt else cap
            self.pos[inst] = sign * qty
            self.inv[inst] = {"side": "long" if side == "buy" else "short", "qty": qty, "entry_px": o.px,
                              "entry_ts": ts, "fee": fee, "target": target, "spread": abs(target / o.px - 1)}
            orders.clear()
            return
        inv = self.inv[inst]
        s = 1 if inv["side"] == "long" else -1
        self.realized += s * qty * (o.px - inv["entry_px"])
        self.pos[inst] += sign * qty
        if abs(self.pos[inst]) <= 1e-12 * max(1.0, inv["qty"]):
            self._close_trip(inst, o.px, ts, fee, "maker-empate" if inv.get("even") else "maker")
        else:
            inv["x_qty"] = inv.get("x_qty", 0.0) + qty
            inv["x_val"] = inv.get("x_val", 0.0) + qty * o.px
            inv["x_fee"] = inv.get("x_fee", 0.0) + fee

    def _taker_close(self, inst: str, bid: float, ask: float, now: float, reason: str) -> None:
        pos = self.pos[inst]
        px = bid if pos > 0 else ask
        if self.p.impact_y > 0:
            v = self._vol24_now(inst, now)
            if v == v and v > 0:
                imp = min(self.p.impact_y * self._sigma_day(inst) * math.sqrt(abs(pos) * px / v), 0.5)
                px = px * (1 - imp) if pos > 0 else px * (1 + imp)
                self.res.impact_usd = getattr(self.res, "impact_usd", 0.0) + abs(pos) * px * imp
        self.orders[inst].clear()
        fee = abs(pos) * px * self.p.taker_fee
        inv = self.inv[inst]
        s = 1 if inv["side"] == "long" else -1
        self.realized += s * abs(pos) * (px - inv["entry_px"]) - fee
        self._close_trip(inst, px, now, fee, f"taker-{reason}")

    def _coin_min(self, inst: str, now: float) -> float:
        """mm-escaner-por-moneda: umbral de spread de la moneda según sus operaciones cerradas de los 7 días anteriores."""
        p = self.p
        if not p.coin_bp:
            return p.min_inner_bp
        h = [x for x in self.__dict__.get("_coin_hist", {}).get(inst, ()) if now - 7 * 86400 <= x[0] <= now]
        if p.coin_bp == "both" and any(hold > 6 * 3600 or net < -0.01 for _, hold, net in h):
            return 16.0
        if len(h) >= 5 and all(hold <= 3600 and net >= 0 for _, hold, net in h):
            return 10.0
        return p.min_inner_bp

    def _close_trip(self, inst: str, px: float, ts: float, fee: float, how: str) -> None:
        inv = self.inv.pop(inst)
        self.pos.pop(inst, None)
        self.orders[inst].clear()
        sign = 1 if inv["side"] == "long" else -1
        notional = inv["qty"] * inv["entry_px"]
        rest = max(inv["qty"] - inv.get("x_qty", 0.0), 0.0)
        exit_px = (inv.get("x_val", 0.0) + rest * px) / inv["qty"]
        fees = inv["fee"] + inv.get("x_fee", 0.0) + fee
        pnl = sign * inv["qty"] * (exit_px - inv["entry_px"]) - fees
        net = pnl / notional
        self.res.trips.append({
            "inst": inst, "side": inv["side"], "entry_ts": inv["entry_ts"], "exit_ts": ts, "entry_px": inv["entry_px"],
            "exit_px": exit_px, "qty": inv["qty"], "notional": notional, "gross_ret": sign * (exit_px / inv["entry_px"] - 1),
            "net_ret": net, "pnl_usd": pnl, "fees": fees, "how": how, "ideal_ret": inv["spread"],
        })
        if self.p.coin_bp:
            self.__dict__.setdefault("_coin_hist", {}).setdefault(inst, []).append((ts, ts - inv["entry_ts"], net))
        cool = self.p.cooldown_secs
        if "stop" in how and self.p.stop_cooldown_secs > 0:
            cool = max(cool, self.p.stop_cooldown_secs)
        if net < 0 and cool > 0:  # nunca acorta una pausa más larga (a168, 30-12)
            self.cooldown[inst] = max(self.cooldown.get(inst, 0.0), ts + cool)


def _roll_std_bp(mid: np.ndarray, w: int) -> np.ndarray:
    r = np.zeros_like(mid)
    with np.errstate(invalid="ignore", divide="ignore"):
        r[1:] = np.log(mid[1:] / mid[:-1]) * 1e4
    r = np.nan_to_num(r)
    c1 = np.concatenate([[0.0], np.cumsum(r)])
    c2 = np.concatenate([[0.0], np.cumsum(r * r)])
    k = np.arange(len(mid))
    lo = np.maximum(k + 1 - w, 0)
    nn = k + 1 - lo
    m = (c1[k + 1] - c1[lo]) / nn
    v = (c2[k + 1] - c2[lo]) / nn - m * m
    return np.sqrt(np.maximum(v, 0))


def _roll_range(mid: np.ndarray, w: int) -> np.ndarray:
    """(máx/mín − 1) del precio medio en los últimos w s (por minutos para que sea barato)."""
    n = len(mid)
    m = np.nan_to_num(mid, nan=np.nan)
    nm = (n + 59) // 60
    pad = np.full(nm * 60, np.nan)
    pad[:n] = m
    blk = pad.reshape(nm, 60)
    with np.errstate(all="ignore"):
        bh = np.nanmax(np.where(np.isnan(blk), -np.inf, blk), axis=1)
        bl = np.nanmin(np.where(np.isnan(blk), np.inf, blk), axis=1)
    wm = max(1, w // 60)
    out = np.full(n, np.nan)
    for b in range(nm):
        a = max(0, b - wm)
        h, l = bh[a:b + 1].max(), bl[a:b + 1].min()  # incluye el minuto en curso hasta su final: ver nota
        if np.isfinite(h) and np.isfinite(l) and l > 0:
            out[b * 60:(b + 1) * 60] = h / l - 1
    # sin mirar al futuro: el minuto en curso se cuenta solo a partir del minuto siguiente
    out = np.concatenate([np.full(60, np.nan), out[:-60]]) if n > 60 else out
    return out


def run(ds: Dataset, pol: Policy, start_ts=None, end_ts=None, **kw) -> Result:
    return Sim(ds, pol, start_ts, end_ts, **kw).run()


def load_specs(path: Path) -> dict[str, dict]:
    import json
    raw = json.loads(Path(path).read_text())
    data = raw["data"] if isinstance(raw, dict) and "data" in raw else raw
    if isinstance(data, dict):
        return data
    return {d["instId"]: {"tick": float(d["tickSz"]), "ct": float(d["ctVal"])} for d in data if d.get("ctVal")}


if __name__ == "__main__":
    import argparse
    import json
    ap = argparse.ArgumentParser(description="Simulador de las microtransacciones")
    ap.add_argument("--specs", required=True, help="JSON de /api/v5/public/instruments?instType=SWAP")
    ap.add_argument("--start", type=float, default=None)
    ap.add_argument("--mode", default="tick")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    ds = load([Path(f) for f in a.files], load_specs(Path(a.specs)))
    r = run(ds, replace(V10, fill_mode=a.mode), a.start)
    print(json.dumps(r.summary(), indent=1))
