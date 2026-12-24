"""¿Cuánto se parece el llenado con datos agregados por segundo (lo que guarda la grabadora) al llenado exacto con cada
operación (historial de OKX)? Mismas monedas, mismos días, misma política v10."""
import sys, pickle
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import mm_replay as mr, validate_v10 as v

files = [Path(f) for f in sys.argv[2:]]
start = datetime.fromisoformat(sys.argv[1]).replace(tzinfo=timezone.utc).timestamp()
specs = {k: x for k, x in mr.load_specs(Path('specs_raw.json')).items() if k.endswith('-USDT-SWAP')}
ds = mr.load(files, specs)
print('monedas', len(ds.insts), 'días', ds.T / 86400, file=sys.stderr)
res = {}
for ph in (0, 30):
    for mode, lag in (('tick', 0), ('agg', 0), ('agg', 1), ('agg_pes', 0), ('agg_pes', 1)):
        pol = replace(mr.V10, fill_mode=mode, agg_lag=lag, scan_phase=ph, kill_drawdown=1.0)
        r = mr.run(ds, pol, start)
        res[(ph, mode, lag)] = r.trips
        net = np.array([t['net_ret'] for t in r.trips])
        print(f"fase {ph:2d} {mode:8s} lag {lag}: n {len(net):5d} · media {100*net.mean():+.3f} % · sustos {np.sum(net<-0.02):3d} · "
              f"media sin sustos {100*net[net>=-0.02].mean():+.3f} % · {sum(t['pnl_usd'] for t in r.trips):+.2f} $", flush=True)
    base = res[(ph, 'tick', 0)]
    for k in res:
        if k[0] == ph and k[1] != 'tick':
            m = v.match(base, res[k], tol=3)
            print(f"   {k}: casan con el exacto {m.get('share', 0):.0%} de sus {len(base)} operaciones; dif. precio entrada {m.get('entry_px_diff_bp_mean', 0):.2f} pb")
pickle.dump(res, open('compare_modes.pkl', 'wb'))
