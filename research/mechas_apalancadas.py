"""Cazar mechas con apalancamiento (idea mechas-apalancadas, 31-12-2026; regla en research/ideas.json).

  python research/mechas_apalancadas.py fabricar okx <carpeta OKX> <salida.npz>        compras con su peor bajada (MAE)
  python research/mechas_apalancadas.py fabricar binance <carpeta Binance> <salida.npz>
  python research/mechas_apalancadas.py rejilla <compras.npz> [desde AAAA-MM-DD] [hasta]  f × L, ventanas de 60 días
  python research/mechas_apalancadas.py variantes <compras.npz>                         profundidad, trinquete, ventaja a la mitad

Cada compra: margen aislado = f × capital, nocional = L × margen; suma de márgenes ≤ capital. Liquidación si el mínimo desde el
llenado hasta la venta baja de entrada × (1 − 1/L + MMR): se pierde el margen entero. Si no, gana L × margen × (lo que da la compra).
"""
from __future__ import annotations

import collections, io, math, sys, zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

COST, M, MMR = 0.0009, 60, 0.005
KS = (0.03, 0.05, 0.08)
FS, LS = (0.05, 0.10, 0.20, 0.33, 0.50, 1.00), (1, 2, 3, 5, 10, 20)
WIN = 60  # días


def rows_okx(files):
    out = []
    for f in files:
        z = zipfile.ZipFile(f)
        for r in z.read(z.namelist()[0]).decode(errors="ignore").strip().splitlines()[1:]:
            c = r.split(",")
            try:
                out.append((int(c[8]) // 1000, float(c[3]), float(c[4])))
            except (ValueError, IndexError):
                pass
    return out


def rows_binance(files):
    out = []
    for f in files:
        z = zipfile.ZipFile(f)
        for r in z.read(z.namelist()[0]).decode().strip().splitlines():
            c = r.split(",")
            if c[0].isdigit():
                t = int(c[0]); out.append((t // 1000 if t > 1e11 else t, float(c[3]), float(c[4])))
    return out


def trades_mae(rows, k):
    rows = sorted(set(rows)); t = np.array([r[0] for r in rows]); lo = np.array([r[1] for r in rows]); cl = np.array([r[2] for r in rows])
    out, i = [], 1
    while i < len(rows) - M:
        lim = cl[i - 1] * (1 - k)
        if lo[i] < lim and t[i] - t[i - 1] == 60 and t[i + M] - t[i] == 60 * M:
            c5 = cl[i + 5]
            out.append((int(t[i]), cl[i + M] / lim - 1 - COST, lo[i:i + M + 1].min() / lim - 1,
                        c5 / lim - 1, cl[i + M] / c5 - 1 - 0.0010, lo[i + 6:i + M + 1].min() / c5 - 1,
                        cl[i + 5] / lim - 1 - COST, lo[i:i + 6].min() / lim - 1, cl[i + 15] / lim - 1 - COST, lo[i:i + 16].min() / lim - 1)); i += M + 1
        else:
            i += 1
    return out


def fabricar(src: str, folder: Path, dest: Path):
    groups = collections.defaultdict(list)
    for f in sorted(folder.glob("*.zip")):
        groups[f.name.split("-candlesticks-")[0] if src == "okx" else f.name.split("-1m-")[0]].append(f)
    T, C, K, R, A, P, H = [], [], [], [], [], [], []
    for ci, (inst, files) in enumerate(sorted(groups.items())):
        rows = rows_okx(files) if src == "okx" else rows_binance(files)
        for k in KS:
            for ts, r, mae, c5, r5, m5, *h in trades_mae(rows, k):
                T.append(ts); C.append(ci); K.append(k); R.append(r); A.append(mae); P.append((c5, r5, m5)); H.append(h)
        print(f"{inst}: {len(rows)} minutos", flush=True)
    np.savez(dest, ts=np.array(T), coin=np.array(C), k=np.array(K), ret=np.array(R), mae=np.array(A), pyr=np.array(P), hold=np.array(H), names=np.array(sorted(groups)))


def contexto(p: Path, folder: Path, dest: Path, src: str = "okx"):
    """Añade a cada compra lo que se sabía antes: BTC en los 15 min previos (velas cerradas) y cuántas otras monedas se llenaron en los 30 min previos."""
    d = dict(np.load(p)); btc = {}
    rows = rows_okx(sorted(folder.glob("BTC-USDT-SWAP-*.zip"))) if src == "okx" else rows_binance(sorted(folder.glob("BTCUSDT-1m-*.zip")))
    for ts, lo, cl in rows:
        btc[ts] = cl
    def ret(t, mins):
        a, b = btc.get(t - 60), btc.get(t - 60 - 60 * mins)
        return a / b - 1 if a and b else 0.0
    d["btc15"] = np.array([ret(int(t), 15) for t in d["ts"]])
    base = d["k"] == 0.03; T, C = d["ts"][base], d["coin"][base]; o = np.argsort(T); T, C = T[o], C[o]
    prior = []
    for t, c in zip(d["ts"], d["coin"]):
        a, b = np.searchsorted(T, t - 1800), np.searchsorted(T, t)  # estrictamente antes del minuto del llenado
        prior.append(int(np.sum(C[a:b] != c)))
    d["prior30"] = np.array(prior)
    np.savez(dest, **d)


CALM_BTC = -0.01


def load(p, k=0.03, desde=None, hasta=None, calm_btc=None, hold=60):
    d = dict(np.load(p)); m = d["k"] == k
    if hold != 60:  # venta temprana: columnas (ret 5, mae 5, ret 15, mae 15)
        j = {5: 0, 15: 2}[hold]; d["ret"], d["mae"] = d["hold"][:, j], d["hold"][:, j + 1]
    calm = ((d["btc15"] > (CALM_BTC if calm_btc is None else calm_btc)) & (d["prior30"] == 0)) if "btc15" in d else np.ones(len(m), bool)
    if desde:
        m &= d["ts"] >= datetime.fromisoformat(desde).replace(tzinfo=timezone.utc).timestamp()
    if hasta:
        m &= d["ts"] < datetime.fromisoformat(hasta).replace(tzinfo=timezone.utc).timestamp()
    o = np.argsort(d["ts"][m], kind="stable")
    return [(int(a), float(b), float(c), bool(e)) for a, b, c, e in zip(d["ts"][m][o], d["ret"][m][o], d["mae"][m][o], calm[m][o])]


HOLD = [60]


def sim(tr, tiers, haircut=0.0, ratchet=False, t0=None, t1=None):
    """tr: {k: [(ts, ret, mae, calma)]}; tiers: [(k, f, L)] o [(k, f, L con calma, L sin calma)]. Devuelve (capital final, caída máx., liquidaciones, rentab. por día)."""
    ev = []
    for tier in tiers:
        k, f, L = tier[:3]; L2 = tier[3] if len(tier) > 3 else L
        mean = np.mean([x[1] for x in tr[k]]) if tr[k] else 0.0
        for ts, r, mae, calm in tr[k]:
            if (t0 is None or ts >= t0) and (t1 is None or ts < t1):
                if (L if calm else L2) > 0:
                    ev.append((ts, k, f if calm else min(f, 1.0), L if calm else L2, r - haircut * mean, mae))
    ev.sort(key=lambda e: e[0])
    eq, safe, base, peak, dd, liq, free = 1.0, 0.0, 1.0, 1.0, 0.0, 0, 1.0
    opened = []  # (exit_ts, margin, pnl)
    day = collections.defaultdict(float)
    for ts, k, f, L, r, mae in ev:
        keep = []
        for x, mg, pnl in opened:
            if x <= ts:
                eq += pnl; free += mg + pnl; day[x // 86400] += pnl
            else:
                keep.append((x, mg, pnl))
        opened = keep
        if ratchet and eq >= 2 * base:
            take = (eq - base) / 2; eq -= take; free -= take; safe += take; base = eq
        tot = eq + safe; peak = max(peak, tot); dd = min(dd, tot / peak - 1)
        if eq <= 1e-4:
            break
        mg = min(f * eq, free)
        if mg <= 1e-9:
            continue
        if L > 1 and mae <= -(1 / L - MMR):
            pnl = -mg; liq += 1
        else:
            pnl = mg * L * r
        free -= mg; opened.append((ts + HOLD[0] * 60, mg, pnl))
    for x, mg, pnl in opened:
        eq += pnl; day[x // 86400] += pnl
    tot = eq + safe; peak = max(peak, tot); dd = min(dd, tot / peak - 1)
    return tot, dd, liq, day


def windows(tr, tiers, haircut=0.0, ratchet=False, step=1, win=WIN):
    ts = [x[0] for tier in tiers for x in tr[tier[0]]]
    a, b = min(ts) // 86400, max(ts) // 86400 - win
    out = [sim(tr, tiers, haircut, ratchet, d * 86400, (d + win) * 86400)[0] for d in range(a, b + 1, step)]
    return np.array(out)


def line(tr, tiers, haircut=0.0, ratchet=False):
    tot, dd, liq, day = sim(tr, tiers, haircut, ratchet)
    w = windows(tr, tiers, haircut, ratchet)
    d = np.array(list(day.values())); t = d.mean() / (d.std(ddof=1) / math.sqrt(len(d))) if len(d) > 2 else float("nan")
    return (f"final ×{tot:,.2f} · caída {dd:+.0%} · liq {liq} · t {t:.2f} | 60 d: p10 ×{np.percentile(w,10):.2f} mediana ×{np.median(w):.2f} "
            f"p90 ×{np.percentile(w,90):.2f} · P(×2) {np.mean(w>=2):.0%} P(×5) {np.mean(w>=5):.0%} P(×10) {np.mean(w>=10):.0%} · P(−50 %) {np.mean(w<=0.5):.0%}")


def mae_table(tr):
    x = np.array([t[2] for t in tr]); r = np.array([t[1] for t in tr])
    print(f"{len(x)} compras · media {r.mean():+.2%} · ganan {np.mean(r>0):.0%} · desviación {r.std():.2%} · Kelly f* = {r.mean()/r.var():.1f}× de nocional")
    for L in LS[1:]:
        th = -(1 / L - MMR); hit = x <= th
        print(f"  L {L:>2}: liquida si baja {th:+.1%} tras comprar → {hit.sum()} compras ({hit.mean():.1%}); "
              f"de esas, al final de la hora iban {np.mean(r[hit]) if hit.any() else 0:+.1%}")


def rejilla(p, desde=None, hasta=None, haircut=0.0):
    tr = {k: load(p, k, desde, hasta) for k in KS}
    mae_table(tr[0.03])
    best = None
    for L in LS:
        for f in FS:
            if f * L > 10.01:
                continue
            tiers = [(0.03, f, L)]
            tot, dd, liq, _ = sim(tr, tiers, haircut)
            w = windows(tr, tiers, haircut, step=2)
            p2, pr = np.mean(w >= 2), np.mean(w <= 0.5)
            ok = pr <= 0.05 and dd >= -0.5
            print(f"f {f:>4.0%} L {L:>2} (nocional {f*L:>4.1f}×): final ×{tot:>10,.2f} caída {dd:+.0%} liq {liq:>3} | 60 d mediana ×{np.median(w):.2f} "
                  f"p10 ×{np.percentile(w,10):.2f} P(×2) {p2:.0%} P(×5) {np.mean(w>=5):.0%} P(×10) {np.mean(w>=10):.0%} P(−50 %) {pr:.0%}{'  ✓' if ok else ''}", flush=True)
            if ok and (best is None or p2 > best[0]):
                best = (p2, f, L)
    print("mejor que cumple la regla:", best)
    return best


def calma(p, desde=None, hasta=None):
    for cb in (-0.005, CALM_BTC, -0.02):
        tr = {k: load(p, k, desde, hasta, calm_btc=cb) for k in KS}; a = tr[0.03]
        for name, sub in (("con calma", [t for t in a if t[3]]), ("sin calma", [t for t in a if not t[3]])):
            r = np.array([t[1] for t in sub]); x = np.array([t[2] for t in sub])
            print(f"BTC > {cb:+.1%} · {name}: {len(sub)} compras · media {r.mean():+.2%} · ganan {np.mean(r>0):.0%} · "
                  + " · ".join(f"liquida a {L}× {np.mean(x <= -(1/L-MMR)):.1%}" for L in (3, 5, 10, 20)))
    tr = {k: load(p, k, desde, hasta) for k in KS}
    print("\nCon calma a L (margen f), sin calma a 1× con el mismo margen:")
    for L in (2, 3, 5, 10, 20):
        for f in (0.10, 0.20, 0.33, 0.50, 1.0):
            if f * L > 20.01:
                continue
            print(f"f {f:>4.0%} L {L:>2}/1: " + line(tr, [(0.03, f, L, 1)]), flush=True)
    print("\nCon calma a L, sin calma no se compra:")
    for L in (3, 5, 10):
        for f in (0.20, 0.50, 1.0):
            print(f"f {f:>4.0%} L {L:>2}/0: " + line(tr, [(0.03, f, L, 0)]), flush=True)


CONFIGS = [("hoy en papel: 10 % a 1×", [(0.03, 0.10, 1)]), ("todo el capital a 1×", [(0.03, 1.0, 1)]),
           ("sin filtro 33 % a 3×", [(0.03, 0.33, 3)]),
           ("calma 33 % a 2×", [(0.03, 0.33, 2, 1)]), ("calma 50 % a 2×", [(0.03, 0.50, 2, 1)]),
           ("calma 20 % a 3×", [(0.03, 0.20, 3, 1)]), ("calma 33 % a 3×", [(0.03, 0.33, 3, 1)]), ("calma 50 % a 3×", [(0.03, 0.50, 3, 1)]),
           ("calma 33 % a 5×", [(0.03, 0.33, 5, 1)]), ("calma 100 % a 5×", [(0.03, 1.0, 5, 1)])]


def robustez(sets):
    for path, desde, hasta, hc, tag in sets:
        tr = {k: load(path, k, desde, hasta) for k in KS}
        print(f"\n=== {tag} ({len(tr[0.03])} compras, media {np.mean([x[1] for x in tr[0.03]]):+.2%})")
        for name, tiers in CONFIGS:
            print(f"{name:<24} " + line(tr, tiers, haircut=hc), flush=True)


def bote(S):
    """El bote agresivo con trinquete: ventanas de 60 y 365 días; total = bote + lo apartado."""
    cfgs = [("calma 33 % a 3×", [(0.03, 0.33, 3, 1)], False), ("calma 100 % a 5×", [(0.03, 1.0, 5, 1)], False),
            ("calma 100 % a 5× + trinquete", [(0.03, 1.0, 5, 1)], True), ("calma 50 % a 5× + trinquete", [(0.03, 0.5, 5, 1)], True),
            ("calma 100 % a 3× + trinquete", [(0.03, 1.0, 3, 1)], True), ("calma 50 % a 3× + trinquete", [(0.03, 0.5, 3, 1)], True)]
    for path, desde, hc, tag in ((f"{S}/lev_okx_ctx.npz", None, 0, "OKX 2023-26"), (f"{S}/lev_okx_ctx.npz", None, 0.5, "OKX, ventaja a la mitad"),
                                 (f"{S}/lev_okx_ctx.npz", "2025-01-01", 0, "OKX 2025-26"), (f"{S}/lev_bn2020_ctx.npz", None, 0, "Binance 2020-22")):
        tr = {k: load(path, k, desde) for k in KS}; print(f"\n=== {tag}")
        for name, tiers, rt in cfgs:
            parts = []
            for win in (60, 365):
                w = windows(tr, tiers, hc, rt, step=2, win=win)
                parts.append(f"{win} d: p10 ×{np.percentile(w,10):.2f} mediana ×{np.median(w):.2f} p90 ×{np.percentile(w,90):.2f} "
                             f"P(×2) {np.mean(w>=2):.0%} P(×5) {np.mean(w>=5):.0%} P(×10) {np.mean(w>=10):.0%} P(−50 %) {np.mean(w<=0.5):.0%}")
            print(f"{name:<30} " + " | ".join(parts), flush=True)


def temprana(S):
    cfgs = [("10 % a 1×", [(0.03, 0.10, 1)], False), ("todo a 1×", [(0.03, 1.0, 1)], False), ("sin filtro 50 % a 5×", [(0.03, 0.5, 5)], False),
            ("calma 33 % a 3×", [(0.03, 0.33, 3, 1)], False), ("calma 50 % a 3× + trinquete", [(0.03, 0.5, 3, 1)], True),
            ("calma 50 % a 5×", [(0.03, 0.5, 5, 1)], False), ("calma 100 % a 5× + trinquete", [(0.03, 1.0, 5, 1)], True),
            ("calma 50 % a 10×", [(0.03, 0.5, 10, 1)], False), ("calma 100 % a 10× + trinquete", [(0.03, 1.0, 10, 1)], True)]
    for path, desde, hc, tag in ((f"{S}/lev_okx_ctx.npz", None, 0, "OKX 2023-26"), (f"{S}/lev_okx_ctx.npz", "2025-01-01", 0, "OKX 2025-26"),
                                 (f"{S}/lev_okx_ctx.npz", None, 0.5, "OKX, ventaja a la mitad"), (f"{S}/lev_bnhist_ctx.npz", None, 0, "Binance 2023-26"),
                                 (f"{S}/lev_bn2020_ctx.npz", None, 0, "Binance 2020-22")):
        for hold in (5, 15, 60):
            HOLD[0] = hold; tr = {k: load(path, k, desde, hold=hold) for k in KS}; a = tr[0.03]
            r = np.array([x[1] for x in a]); x = np.array([t[2] for t in a])
            print(f"\n=== {tag} · venta a {hold} min: media {r.mean():+.2%} ganan {np.mean(r>0):.0%} · "
                  + " · ".join(f"liq {L}× {np.mean(x <= -(1/L-MMR)):.1%}" for L in (3, 5, 10, 20)))
            for name, tiers, rt in cfgs:
                tot, dd, liq, day = sim(tr, tiers, hc, rt)
                parts = [f"final ×{tot:,.2f} caída {dd:+.0%} liq {liq}"]
                for win in (60, 365):
                    w = windows(tr, tiers, hc, rt, step=3, win=win)
                    parts.append(f"{win} d: p10 ×{np.percentile(w,10):.2f} med ×{np.median(w):.2f} p90 ×{np.percentile(w,90):.2f} P(×2) {np.mean(w>=2):.0%} P(×10) {np.mean(w>=10):.0%} P(−50 %) {np.mean(w<=0.5):.0%}")
                print(f"  {name:<30} " + " | ".join(parts), flush=True)
    HOLD[0] = 60


if __name__ == "__main__":
    if sys.argv[1] == "temprana":
        temprana(sys.argv[2]); sys.exit()
    if sys.argv[1] == "bote":
        bote(sys.argv[2]); sys.exit()
    if sys.argv[1] == "robustez":
        S = sys.argv[2]
        robustez([(f"{S}/lev_okx_ctx.npz", None, None, 0, "OKX 2023-26"), (f"{S}/lev_okx_ctx.npz", "2025-01-01", None, 0, "OKX solo 2025-26"),
                  (f"{S}/lev_okx_ctx.npz", None, None, 0.5, "OKX 2023-26 con la ventaja a la mitad"),
                  (f"{S}/lev_bnhist_ctx.npz", None, None, 0, "Binance 2023-26"), (f"{S}/lev_bnhist_ctx.npz", None, None, 0.5, "Binance 2023-26, ventaja a la mitad"),
                  (f"{S}/lev_bn2020_ctx.npz", None, None, 0, "Binance 2020-22 (estrés)"), (f"{S}/lev_bn2020_ctx.npz", None, None, 0.5, "Binance 2020-22, ventaja a la mitad")])
        sys.exit()
    cmd = sys.argv[1]
    if cmd == "contexto":
        contexto(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), *(sys.argv[5:6]))
    elif cmd == "calma":
        calma(sys.argv[2], *(sys.argv[3:5]))
    elif cmd == "fabricar":
        fabricar(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    elif cmd == "rejilla":
        rejilla(sys.argv[2], *(sys.argv[3:5]))
    elif cmd == "mitad":
        rejilla(sys.argv[2], *(sys.argv[3:5]), haircut=0.5)
