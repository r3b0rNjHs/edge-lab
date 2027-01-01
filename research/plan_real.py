"""El plan maestro recalculado desde lo que hay en real (petición del usuario, 1-1-2027): misma simulación que plan_montecarlo.py
(5.000 futuros, bloques de 20 días en acciones y 10 en micro, tres escenarios), pero empezando con el dinero real de cada motor y
mirando también a 1, 3, 6 y 12 meses. Uso: python research/plan_real.py CARPETA (con acc15.csv y v16_daily.json de §202).
Casos: (micro $, acciones $, apalancamiento de acciones, aporte al mes que va a acciones). La micro nunca pasa de su capacidad C:
lo que la micro gana por encima de C pasa a acciones si hay acciones en el caso; si no, queda parado (0 %).
Cazar mechas no entra (no hay serie diaria de su cuenta): en pausa en real desde el 1-1-2027."""
import sys, json, numpy as np, pandas as pd
S = sys.argv[1] if len(sys.argv) > 1 else "."
acc15 = pd.read_csv(f"{S}/acc15.csv", index_col=0)['r'].values  # cartera de las 7 con filtro a 1,5× (§201)
v = json.load(open(f"{S}/v16_daily.json")); tr = [np.array(list(t.values())) / 100 for t in v.values()]
rng = np.random.default_rng(7); N = 5000; YEARS = 10; D = 365 * YEARS


def boot_acc(acc):
    nb = 252 * YEARS // 20 + 2; st = rng.integers(0, len(acc) - 20, (N, nb)); x = acc[(st[:, :, None] + np.arange(20)).reshape(N, -1)][:, :252 * YEARS]
    out = np.zeros((N, D)); pos = (np.arange(252 * YEARS) * 365 / 252).astype(int); out[:, pos] = x; return out


def boot_mm():
    pool = np.concatenate(tr); starts = np.concatenate([np.arange(len(t) - 10) + sum(len(u) for u in tr[:i]) for i, t in enumerate(tr)])
    nb = D // 10 + 1; st = starts[rng.integers(0, len(starts), (N, nb))]; return pool[(st[:, :, None] + np.arange(10)).reshape(N, -1)][:, :D]


A15 = boot_acc(acc15); M0 = boot_mm()
SC = {"optimista": dict(fv=1.0, C=3000, fa=1.0), "prudente": dict(fv=0.5, C=1000, fa=0.5), "pesimista": dict(fv=0.0, C=1000, fa=0.25)}
CASOS = [("hoy: 105 $ en la micro, sin aportar", 105, 0, 1.0, 0),
         ("fase 1: micro 105 $ + acciones 300 $ a 1×, sin aportar", 105, 300, 1.0, 0),
         ("fase 1 + 200 $/mes", 105, 300, 1.0, 200),
         ("fase 1 + 500 $/mes", 105, 300, 1.0, 500),
         ("fase 1 + 500 $/mes, acciones a 1,5× desde el principio", 105, 300, 1.5, 500)]
SNAP = {30: "1 mes", 91: "3 meses", 182: "6 meses", 365: "1 año", 1095: "3 años", 3650: "10 años"}
rows = []
for sc, p in SC.items():
    for nombre, m0, a0, lev, aporte in CASOS:
        A = A15 * lev / 1.5; mu = A.sum(1).mean() / D
        A = A - (1 - p['fa']) * mu * 365 / 252 * (A != 0)
        M = M0 * p['fv']
        mic = np.full(N, float(m0)); ac = np.full(N, float(a0)); parado = np.zeros(N)
        tot0 = m0 + a0; idx = np.ones(N); peak = np.ones(N); worst = np.zeros(N); snap = {}
        for d in range(D):
            before = mic + ac + parado
            mic = np.maximum(mic * (1 + M[:, d]), 0); ac = np.maximum(ac * (1 + A[:, d]), 0)
            extra = np.maximum(mic - p['C'], 0); mic -= extra  # por encima de la capacidad
            if a0 > 0 or aporte > 0: ac += extra
            else: parado += extra
            after = mic + ac + parado
            idx *= np.where(before > 0, after / np.maximum(before, 1e-9), 1); peak = np.maximum(peak, idx); worst = np.minimum(worst, idx / peak - 1)
            if (d + 1) % 30 == 0 and aporte: ac += aporte
            if d + 1 in SNAP: snap[d + 1] = after.copy()
        r = dict(escenario=sc, caso=nombre, **{SNAP[k]: [int(np.percentile(snap[k], q)) for q in (10, 50, 90)] for k in SNAP},
                 aportado_10a=tot0 + aporte * 121, p_caida30=round(float((worst <= -.3).mean()), 3), caida_mediana=round(float(np.median(worst)), 3))
        rows.append(r); print(json.dumps(r, ensure_ascii=False), flush=True)
json.dump(rows, open(f"{S}/plan_real.json", "w"), ensure_ascii=False)
