"""Tablas en markdown del resultado de sim_ampliar.py."""
import pickle
import sys


def pct(x):
    return "—" if x != x else f"{100 * x:+.3f} %"


def main(path):
    d = pickle.load(open(path, "rb"))
    ev = d["eval"]
    print("| política | ops/fase ago | ops/fase sep | neto ago | neto sep | ×1,5 ago | ×1,5 sep | sustos | $ ago | $ sep | t diaria (días) | PASA |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for n, r in ev.items():
        a, s = r["ago"], r["sep"]
        print(f"| {n} | {a['n_fase']:.0f} | {s['n_fase']:.0f} | {pct(a['mean'])} | {pct(s['mean'])} | {pct(a['mean15'])} | "
              f"{pct(s['mean15'])} | {pct((a['scare']*a['n_fase']+s['scare']*s['n_fase'])/max(a['n_fase']+s['n_fase'],1e-9))} | "
              f"{a['usd_fase']:+.2f} | {s['usd_fase']:+.2f} | {r['t_daily']:.2f} ({r['days_with_trades']}) | {'SÍ' if r['PASA'] else 'no'} |")
    print("\nCriterios:\n")
    for n, r in ev.items():
        print(f"- {n}: " + " · ".join(f"{k} {'✔' if v else '✘'}" for k, v in r["pass"].items()))
    print("\nSin la moneda que más opera (filtrando sus operaciones, sin volver a simular):\n")
    print("| política | moneda quitada | ops/fase ago | ops/fase sep | neto ago | neto sep | ×1,5 ago | ×1,5 sep | $ ago | $ sep | t diaria | criterios |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for n, r in ev.items():
        q = r["sin_top"]
        a, s = q["ago"], q["sep"]
        cr = "".join("✔" if v else "✘" for v in r["pass_sin_top"].values())
        print(f"| {n} | {r['top_inst']} | {a['n_fase']:.0f} | {s['n_fase']:.0f} | {pct(a['mean'])} | {pct(s['mean'])} | "
              f"{pct(a['mean15'])} | {pct(s['mean15'])} | {a['usd_fase']:+.2f} | {s['usd_fase']:+.2f} | {q['t_daily']:.2f} | {cr} |")
    print("\nPor fase del escáner (cuenta final, ops y neto por mes):\n")
    print("| política | fase | ops ago | neto ago | ops sep | neto sep | cuenta final |")
    print("|---|---|---|---|---|---|---|")
    for n, r in ev.items():
        for ph, x in r["per_phase"].items():
            print(f"| {n} | {ph} s | {x['ago']['n_fase']:.0f} | {pct(x['ago']['mean'])} | {x['sep']['n_fase']:.0f} | "
                  f"{pct(x['sep']['mean'])} | {x['eq']:.2f} |")
    for n, r in ev.items():
        print(f"\nTop 10 monedas de {n} (por número de operaciones; media de las 4 fases):\n")
        print("| moneda | ops/fase | neto medio | $ por fase | sustos |")
        print("|---|---|---|---|---|")
        for k, nn, m, usd, sc in r["per_inst"][:10]:
            print(f"| {k} | {nn:.1f} | {pct(m)} | {usd:+.2f} | {100*sc:.1f} % |")
        print(f"\n({len(r['per_inst'])} monedas operadas en total)")


if __name__ == "__main__":
    main(sys.argv[1])
