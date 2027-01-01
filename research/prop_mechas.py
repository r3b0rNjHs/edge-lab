"""¿Aprobaría cazar mechas la prueba de una empresa de fondeo? (idea prop-cazar-mechas, 1-1-2027). Regla en research/ideas.json.
  python research/prop_mechas.py CARPETA   (con lev_okx_ctx.npz, lev_bnhist_ctx.npz y lev_bn2020_ctx.npz de mechas_apalancadas.py)"""
import sys, numpy as np
S = sys.argv[1] if len(sys.argv) > 1 else "."
TARGET, DAILY, TOTAL, MAXD = 0.10, 0.05, 0.10, 90


def days(path, haircut=1.0, calm=False):
    d = np.load(path, allow_pickle=True); m = np.isclose(d["k"], 0.03)
    if calm:  # el filtro de calma de §212 (informativo: no es la regla)
        m &= (d["btc15"] > -0.01) & (d["prior30"] == 0)
    ts, ret, mae = d["ts"][m], d["ret"][m], d["mae"][m]
    if haircut != 1.0:  # ventaja a la mitad: se quita la mitad de la media, sin tocar la forma
        ret = ret - (1 - haircut) * ret.mean(); mae = np.minimum(mae, ret)
    o = np.argsort(ts); ts, ret, mae = ts[o], ret[o], mae[o]
    day = ts // 86400; d0, d1 = day.min(), day.max()
    R = np.zeros(d1 - d0 + 1); W = np.zeros(d1 - d0 + 1)  # por 1 de f: lo ganado y el peor momento del día
    np.add.at(R, day - d0, ret)
    # peor momento: lo ya cerrado ese día + el peor momento (mae) de las compras abiertas a la vez (se solapan si empiezan a < 60 min)
    for i in range(len(ts)):
        k = day[i] - d0
        closed = ret[(day == day[i]) & (ts + 3600 <= ts[i])].sum()
        opened = mae[(ts > ts[i] - 3600) & (ts <= ts[i])].clip(max=0).sum()
        W[k] = min(W[k], closed + opened)
    return R, W


def challenge(R, W, f, start, funded=False):
    """Devuelve (resultado, días): 'ok' al llegar al objetivo, 'diaria'/'total' al romper, 'tiempo' a los 90 días."""
    eq = 1.0
    for i in range(start, len(R)):
        if eq * 1 + f * W[i] * eq <= eq * (1 - DAILY) or eq + f * W[i] * eq <= 1 - TOTAL:
            return ("diaria" if f * W[i] <= -DAILY else "total"), i - start
        eq *= 1 + f * R[i]
        if eq <= 1 - TOTAL:
            return "total", i - start
        if not funded and eq >= 1 + TARGET:
            return "ok", i - start
        if not funded and i - start >= MAXD:
            return "tiempo", i - start
    return "fin", len(R) - start


CALM = "calma" in sys.argv
for name in ("lev_okx_ctx", "lev_bnhist_ctx", "lev_bn2020_ctx"):
    for hc in (1.0, 0.5):
        R, W = days(f"{S}/{name}.npz", hc, CALM)
        for f in ((0.05, 0.10, 0.15) if CALM else (0.02, 0.03, 0.05)):
            res = [challenge(R, W, f, s) for s in range(0, len(R) - 120)]
            ok = [d for r, d in res if r == "ok"]
            why = {k: sum(r == k for r, _ in res) / len(res) for k in ("ok", "diaria", "total", "tiempo")}
            # la cuenta fondeada: cada 30 días se cobra lo ganado (reparto 80 %) y la cuenta vuelve a 1; dura hasta romper una regla
            life, pay = [], []
            for s in range(0, len(R) - 120, 7):
                t, got, eq = s, 0.0, 1.0
                while t < len(R):
                    seg = slice(t, min(t + 30, len(R))); broke = False
                    for i in range(seg.start, seg.stop):
                        if f * W[i] <= -DAILY or eq * (1 + f * W[i]) <= 1 - TOTAL:
                            broke = True; break
                        eq *= 1 + f * R[i]
                        if eq <= 1 - TOTAL:
                            broke = True; break
                    if broke:
                        break
                    got += 0.8 * max(eq - 1, 0); eq = 1.0 if eq > 1 else eq; t = seg.stop
                life.append((t - s) / 30); pay.append(got)
            print(f"{name:15} ventaja×{hc:.1f} f {f:.0%}: aprueba {why['ok']:.0%} (mediana {np.median(ok) if ok else float('nan'):.0f} días) · "
                  f"rompe diaria {why['diaria']:.0%} · total {why['total']:.0%} · tiempo {why['tiempo']:.0%} || fondeada: dura {np.median(life):.1f} meses, "
                  f"cobra {np.median(pay):.1%} de la cuenta (mediana, total)", flush=True)
