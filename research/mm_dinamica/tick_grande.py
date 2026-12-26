"""mm-tick-grande (regla fijada en research/ideas.json el 26-12, commit b2f6d32).

¿Ganan más las microtransacciones (S20 = v14) en monedas cuyo salto mínimo de precio es grande (≥ 10 pb)?
  python tick_grande.py <specs_raw.json> <data_dir> <pkl> [<data_dir> <pkl> ...]
"""
import json
import pickle
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

TICK_BP = 10.0


def mid_by_month(data: Path, inst: str, cache: dict):
    """Precio medio (mediana del medio) de la moneda en cada mes, con un día de cada mes que tenga datos."""
    if inst in cache:
        return cache[inst]
    out = {}
    for d in sorted(p for p in data.iterdir() if p.is_dir()):
        m = d.name[:7]
        if m in out:
            continue
        f = d / f"{inst}.npz"
        if f.exists():
            z = np.load(f)
            b, a = z["bid"][: int(z["keep"])], z["ask"][: int(z["keep"])]
            v = (b + a) / 2
            v = v[np.isfinite(v) & (v > 0)]
            if len(v):
                out[m] = float(np.median(v))
    cache[inst] = out
    return out


def t_days(rows):
    by = defaultdict(float)
    for ts, net in rows:
        by[int(ts // 86400)] += net
    v = np.array(list(by.values()))
    return float(v.mean() / (v.std(ddof=1) / np.sqrt(len(v)))) if len(v) > 2 and v.std() > 0 else float("nan")


def main(specs_path, *pairs):
    sp = json.load(open(specs_path))
    tick = {x["instId"]: float(x["tickSz"]) for x in sp["data"]}
    for data, pkl in zip(pairs[::2], pairs[1::2]):
        data = Path(data)
        name, out, _, _ = pickle.load(open(pkl, "rb"))
        cache = {}
        grp = {"tick grande": [], "resto": [], "sin dato": []}
        for ph in out.values():
            for t in ph:
                entry, net, fee, _, inst = t[:5]
                m = datetime.fromtimestamp(entry, timezone.utc).strftime("%Y-%m")
                px = mid_by_month(data, inst, cache).get(m)
                if not px or inst not in tick:
                    grp["sin dato"].append((entry, net, fee))
                    continue
                grp["tick grande" if tick[inst] / px * 1e4 >= TICK_BP else "resto"].append((entry, net, fee))
        nph = len(out)
        print(f"== {pkl}")
        for k, v in grp.items():
            if not v:
                continue
            net = np.array([x[1] for x in v])
            n15 = net - 0.5 * np.array([x[2] for x in v])
            print(f"  {k:11s}: {len(v) / nph:7.1f} ops/fase · media {net.mean() * 100:+.3f} % · ×1,5 {n15.mean() * 100:+.3f} % · "
                  f"t por días {t_days([(x[0], x[1]) for x in v]):+.2f} · monedas {len({1}) if False else ''}")


if __name__ == "__main__":
    main(*sys.argv[1:])
