"""mm-esperar-empate, prueba de diciembre (regla fijada en research/ideas.json el 26-12): A0 (= v13) frente a S20
(máximo 24 h, stop 20 %) con la grabadora propia del 14 al 22-12, en modo agregado como research/mm_replay/validate_v10.py.

  python diciembre.py <carpeta_grabadora> <specs.json> <salida.json>
"""
import json
import sys
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mm_replay"))
import mm_replay as mr  # noqa: E402

A0 = replace(mr.V10, name="A0", min_inner_bp=12.0, vol_widen_k=2.0, vol_secs=60, kill_drawdown=1.0,
             fill_mode="agg", min_volume_usd=0.0, scan_secs=1)
S20 = replace(A0, name="S20", max_hold_secs=86400.0, stop_bp=2000.0)


def main(hist, specs_path, out):
    files = sorted(Path(hist).glob("*.sqlite"))
    specs = {k: v for k, v in mr.load_specs(Path(specs_path)).items() if k.endswith("-USDT-SWAP")}
    ds = mr.load(files, specs, want_ticks=False)
    ds.insts = {k: v for k, v in ds.insts.items() if k.endswith("-USDT-SWAP")}
    res = {}
    for pol in (A0, S20):
        r = mr.run(ds, pol)
        tr = r.trips
        by = defaultdict(lambda: [0, 0.0])
        how = defaultdict(lambda: [0, 0.0])
        for t in tr:
            by[t["inst"]][0] += 1
            by[t["inst"]][1] += t["pnl_usd"]
            how[t["how"]][0] += 1
            how[t["how"]][1] += t["pnl_usd"]
        worst = sorted(tr, key=lambda t: t["net_ret"])[:5]
        res[pol.name] = {"ops": len(tr), "usd": sum(t["pnl_usd"] for t in tr),
                         "media": sum(t["net_ret"] for t in tr) / max(len(tr), 1),
                         "por_salida": {k: [v[0], round(v[1], 2)] for k, v in how.items()},
                         "peores": [(t["inst"], t["side"], round(t["net_ret"] * 100, 1), t["how"],
                                     round((t["exit_ts"] - t["entry_ts"]) / 3600, 1)) for t in worst],
                         "por_moneda": sorted(([k, v[0], round(v[1], 2)] for k, v in by.items()), key=lambda x: x[2]),
                         "max_dd": r.max_dd, "capital_final": r.equity_end}
        print(pol.name, json.dumps({k: v for k, v in res[pol.name].items() if k != "por_moneda"}, ensure_ascii=False),
              flush=True)
    s, a = res["S20"], res["A0"]
    res["pasa"] = bool(s["usd"] > a["usd"] and min(x[2] for x in s["peores"]) >= -21.0)
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("PASA" if res["pasa"] else "NO PASA")


if __name__ == "__main__":
    main(*sys.argv[1:4])
