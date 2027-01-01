"""Datos fijos de la página «El plan con el dinero real» de la web (web/plan.json, petición del usuario, 1-1-2027).
Uso: python research/plan_web.py CARPETA (con v16_daily.json de §202 y plan_real.json de research/plan_real.py).
- bandas: cuánto se multiplica el dinero de la micro día a día durante un año (p10, p50, p90; 5.000 futuros, bloques de 10 días del
  simulador; optimista = la ventaja entera, prudente = la mitad). Con pocos miles de dólares la capacidad no frena, así que vale para
  cualquier capital de ahora: la web lo multiplica por el saldo real.
- casos: la tabla de research/plan_real.py (fase 1 con acciones y aportes), de referencia.
- puertas: las del plan maestro (§4) para pasar de la fase 1 a la 2."""
import sys, json, time, numpy as np
S = sys.argv[1] if len(sys.argv) > 1 else "."
v = json.load(open(f"{S}/v16_daily.json")); tr = [np.array(list(t.values())) / 100 for t in v.values()]
rng = np.random.default_rng(7); N, D = 5000, 365
pool = np.concatenate(tr); starts = np.concatenate([np.arange(len(t) - 10) + sum(len(u) for u in tr[:i]) for i, t in enumerate(tr)])
st = starts[rng.integers(0, len(starts), (N, D // 10 + 1))]; M = pool[(st[:, :, None] + np.arange(10)).reshape(N, -1)][:, :D]
bandas = {}
for sc, fv in (("optimista", 1.0), ("prudente", 0.5)):
    mult = np.cumprod(1 + M * fv, axis=1)
    bandas[sc] = {f"p{q}": [round(float(x), 5) for x in np.percentile(mult, q, axis=0)] for q in (10, 50, 90)}
casos = json.load(open(f"{S}/plan_real.json"))
out = {"generado": time.strftime("%Y-%m-%d"), "dias_simulados": int(sum(len(t) for t in tr)),
       "bandas": bandas, "casos": casos,
       "puertas": {"dias": 90, "rent_min": 0.0, "caida_max": 0.15, "separacion_max": 0.30}}
json.dump(out, open("web/plan.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("web/plan.json", {k: [bandas[k][p][x] for p in ("p10", "p50", "p90") for x in (29, 364)] for k in bandas})
