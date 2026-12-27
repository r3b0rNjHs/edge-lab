"""mm-cerebro-aparcado, paso 1 (regla fijada en ideas.json el 27-12, commit 31bc0d0): entrena con las entradas del 01-08 al
31-10 y prueba una vez con las del 01-11 al 19-12.
  python cerebro_aparcado.py <ep1.pkl> <ep2.pkl> <ep3.pkl> <modelo.txt>
"""
import math
import pickle
import sys
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np

FEATS = ["level", "mins", "r5", "r60", "r240", "r1440", "rng24", "pos24", "vratio", "lv24", "hour", "sg"]
CUT = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())


def main(*args):
    import lightgbm as lgb
    eps = [e for f in args[:-1] for e in pickle.load(open(f, "rb"))]
    tr = [e for e in eps if e["entry_ts"] < CUT]
    te = [e for e in eps if e["entry_ts"] >= CUT]
    X = lambda E: np.array([[e[k] for k in FEATS] for e in E], dtype=np.float32)
    y = lambda E: np.array([e["y"] for e in E], dtype=np.float32)
    print(f"entrenamiento {len(tr)} · prueba {len(te)} · y media (aguantar − salir) entrenamiento {100 * y(tr).mean():+.2f} % "
          f"· prueba {100 * y(te).mean():+.2f} %")
    m = lgb.train(dict(objective="regression", num_leaves=31, learning_rate=0.05, min_data_in_leaf=200, verbose=-1, seed=1),
                  lgb.Dataset(X(tr), y(tr)), num_boost_round=300)
    m.save_model(args[-1])
    pred = m.predict(X(te))
    gain = np.where(pred < 0, -y(te), 0.0)  # salir en vez de aguantar: se gana −y
    day = defaultdict(float)
    mon = defaultdict(list)
    for e, g in zip(te, gain):
        day[e["ts"] // 86400] += g
        mon[datetime.fromtimestamp(e["ts"], timezone.utc).strftime("%Y-%m")].append(g)
    x = np.array(list(day.values()))
    t = x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))
    sal = pred < 0
    print(f"prueba: sale en {100 * sal.mean():.1f} % de los episodios · ganancia media por episodio {100 * gain.mean():+.3f} % · "
          f"t por días {t:+.2f} ({len(x)} días)")
    for k, v in sorted(mon.items()):
        print(f"  {k}: {len(v)} episodios · ganancia media {100 * np.mean(v):+.3f} %")
    for L in (0.03, 0.06, 0.10):
        s = np.array([e["level"] == L for e in te])
        print(f"  nivel {L:.0%}: sale {100 * sal[s].mean():.1f} % · ganancia {100 * gain[s].mean():+.3f} % · "
              f"y media de las que sale {100 * y(te)[s & sal].mean() if (s & sal).any() else float('nan'):+.2f} % · de las que aguanta "
              f"{100 * y(te)[s & ~sal].mean() if (s & ~sal).any() else float('nan'):+.2f} %")
    imp = sorted(zip(m.feature_importance("gain"), FEATS), reverse=True)
    print("  importancia:", ", ".join(f"{k} {v / sum(i for i, _ in imp):.0%}" for v, k in imp[:6]))


if __name__ == "__main__":
    main(*sys.argv[1:])
