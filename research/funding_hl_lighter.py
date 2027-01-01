"""Cobrar la diferencia de funding entre Hyperliquid y Lighter, sin apostar a la dirección (idea funding-hl-lighter, 01-01-2027).

  python research/funding_hl_lighter.py velas <carpeta>     velas diarias de los mercados que están en los dos sitios
  python research/funding_hl_lighter.py funding <carpeta>   funding horario de las semanas en que cada mercado cumple el volumen
  python research/funding_hl_lighter.py medir <carpeta>

Lighter: el funding «1d» no es la suma del día (coincide con una hora suelta): hay que bajar el horario. 750 filas y 60 peticiones/min.
Hyperliquid: 500 filas por petición y límite por peso: se va a unas 50 por minuto y, si dice 429, se espera.
"""
from __future__ import annotations

import collections, json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np

LT, HL = "https://mainnet.zklighter.elliot.ai/api/v1", "https://api.hyperliquid.xyz/info"
DAY, WEEK, END = 86400, 7 * 86400, 1798416000  # END: lunes 28-12-2026 00:00 UTC
START = END - 100 * WEEK
MINVOL, TOP, COST = 1e6, 10, 0.0020
H = httpx.Client(timeout=40)


def call(fn):
    for i in range(8):
        try:
            r = fn()
            if r.status_code == 200:
                return r.json()
        except httpx.HTTPError:
            pass
        time.sleep(4 * (i + 1))
    raise RuntimeError("sin respuesta")


def hl(**body):
    return call(lambda: H.post(HL, json=body))


def lt(path, **p):
    return call(lambda: H.get(f"{LT}/{path}", params=p))


def hl_name(s, main, xyz):
    k = "k" + s[4:] if s.startswith("1000") else s
    return k if k in main else f"xyz:{s}" if s in xyz else None


def candles(folder: Path):
    main = {m["name"] for m in hl(type="meta")["universe"]}
    xyz = {m["name"].split(":")[1] for m in hl(type="meta", dex="xyz")["universe"]}
    ms = [m for m in lt("orderBookDetails")["order_book_details"] if m["market_type"] == "perp"]
    out = {}

    def a(m):
        n = hl_name(m["symbol"], main, xyz)
        if not n:
            return
        c = lt("candles", market_id=m["market_id"], resolution="1d", start_timestamp=START * 1000, end_timestamp=END * 1000 + 1, count_back=500).get("c") or []
        if len(c) >= 500:  # tope de la API: pedir también lo anterior
            c = (lt("candles", market_id=m["market_id"], resolution="1d", start_timestamp=START * 1000, end_timestamp=c[0]["t"] - 1, count_back=500).get("c") or []) + c
        time.sleep(1.9)
        h = hl(type="candleSnapshot", req={"coin": n, "interval": "1d", "startTime": START * 1000, "endTime": END * 1000 + 1})
        out[m["symbol"]] = {"id": m["market_id"], "hl": n, "lt": {x["t"] // 1000: [x["o"], x["c"], x["V"]] for x in c},
                            "hlc": {x["t"] // 1000: [float(x["o"]), float(x["c"]), float(x["v"]) * float(x["c"])] for x in h}}
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(a, ms))
    (folder / "velas.json").write_text(json.dumps(out)); print(len(out), "mercados en los dos sitios")
    plan(folder)


def load(folder):
    d = json.loads((folder / "velas.json").read_text())
    for v in d.values():
        for k in ("lt", "hlc"):
            v[k] = {int(a): b for a, b in v[k].items()}
    return d


def ok(v, w):
    """¿≥ 1 M$ al día de media en los dos sitios en los 7 días antes de w, y velas de la semana para valorar?"""
    days = range(w - WEEK, w, DAY)
    return all(sum(v[k].get(x, [0, 0, 0])[2] for x in days) / 7 >= MINVOL and w in v[k] for k in ("lt", "hlc"))


def plan(folder):
    d = load(folder); weeks = range(START + WEEK, END, WEEK)
    el = {s: [w for w in weeks if ok(v, w)] for s, v in d.items()}
    n = [(w, sum(w in e for e in el.values())) for w in weeks]
    first = next((w for w, c in n if c >= TOP), None)
    print("mercados por semana:", [c for _, c in n]); print("primera con 10:", first and time.strftime("%F", time.gmtime(first)))
    el = {s: [w for w in e if w >= first] for s, e in el.items()}
    spans = {s: (min(e) - WEEK, max(e) + WEEK) for s, e in el.items() if e}
    print(len(spans), "mercados ·", sum(len(e) for e in el.values()), "mercados-semana · peticiones HL",
          sum((b - a) // 3600 // 500 + 1 for a, b in spans.values()), "· Lighter", sum((b - a) // 3600 // 700 + 1 for a, b in spans.values()))
    return spans, el, first


def funding(folder: Path):
    d = load(folder); spans, el, _ = plan(folder); (folder / "f").mkdir(exist_ok=True)

    def want(s):  # horas que hacen falta: la semana de la señal y la de la operación
        return sorted({h for w in el[s] for h in range(w - WEEK + 3600, w + WEEK + 1, 3600)})

    def a_hl(s):
        p = folder / "f" / f"{s}.hl.json"
        if p.exists():
            return
        out = {}; todo = want(s)
        while todo:
            t = todo[0]
            r = hl(type="fundingHistory", coin=d[s]["hl"], startTime=(t - 60) * 1000, endTime=(t + 499 * 3600) * 1000); time.sleep(0.6)
            out |= {round(x["time"] / 3.6e6) * 3600: float(x["fundingRate"]) for x in r}
            todo = [h for h in todo if h > t + 498 * 3600]
        p.write_text(json.dumps(out))

    def a_lt(s):
        p = folder / "f" / f"{s}.lt.json"
        if p.exists():
            return
        out = {}; todo = want(s)
        while todo:
            t = todo[0]
            r = lt("fundings", market_id=d[s]["id"], resolution="1h", start_timestamp=t, end_timestamp=t + 739 * 3600, count_back=740)["fundings"]; time.sleep(0.75)
            out |= {x["timestamp"]: float(x["rate"]) / 100 * (1 if x["direction"] == "long" else -1) for x in r}
            todo = [h for h in todo if h > t + 738 * 3600]
        p.write_text(json.dumps(out))
    with ThreadPoolExecutor(2) as ex:
        x = ex.submit(lambda: [a_hl(s) for s in spans]); y = ex.submit(lambda: [a_lt(s) for s in spans]); x.result(); y.result()
    print("FIN")


def weekly(d, el, F, first, only=None, cost=COST, skip=()):
    rows, prev = [], {}
    for w in range(first, END, WEEK):
        c = []
        for s, e in el.items():
            if w not in e or s in skip or (only and (d[s]["hl"].startswith("xyz:")) != (only == "acciones")):
                continue
            # funding de las 00:00 del día w ya se conoce al decidir; lo de la semana es (w, w + 7 d]
            g = lambda k, a, b: [F[s][k][h] for h in range(a + 3600, b + 1, 3600) if h in F[s][k]]  # noqa: E731
            p = {k: g(k, w - WEEK, w) for k in ("hl", "lt")}; q = {k: g(k, w, w + WEEK) for k in ("hl", "lt")}
            if min(len(p["hl"]), len(p["lt"])) < 150 or min(len(q["hl"]), len(q["lt"])) < 150:
                continue
            last = w + WEEK - DAY; v = d[s]
            if last not in v["lt"] or last not in v["hlc"]:
                continue
            sig = sum(p["hl"]) - sum(p["lt"]); sg = 1 if sig > 0 else -1  # +1: corto en Hyperliquid, largo en Lighter
            fund = sg * (sum(q["hl"]) - sum(q["lt"]))
            rl, rh = v["lt"][last][1] / v["lt"][w][0] - 1, v["hlc"][last][1] / v["hlc"][w][0] - 1
            c.append((abs(sig), s, sg, fund, sg * (rl - rh)))
        if len(c) < TOP and not only:
            prev = {}; continue
        c = sorted(c, reverse=True)[:TOP]
        if len(c) < 3:
            prev = {}; continue
        now = {x[1]: x[2] for x in c}
        # medio coste al entrar y medio al salir
        turn = (sum(prev.get(s) != g for s, g in now.items()) + sum(now.get(s) != g for s, g in prev.items())) / 2
        rows.append((w, np.mean([x[3] for x in c]), np.mean([x[4] for x in c]), turn / len(c) * cost, np.mean([x[0] for x in c]), c)); prev = now
    return rows


def show(tag, rows):
    if len(rows) < 3:
        print(tag, "sin semanas"); return
    a = np.array([[r[1], r[2], r[3]] for r in rows]) * 100; net = a[:, 0] + a[:, 1] - a[:, 2]
    t = lambda x: x.mean() / x.std(ddof=1) * len(x) ** 0.5  # noqa: E731
    print(f"{tag:24s} {len(rows):3d} sem · funding {a[:,0].mean():+.3f} precio {a[:,1].mean():+.3f} coste {a[:,2].mean():.3f} → neto {net.mean():+.3f} % "
          f"(t {t(net):+.2f}) · al año sobre las dos patas {net.mean()*52/2:+.1f} % · gana {np.mean(net>0):.0%} · peor {net.min():+.2f}")


def measure(folder: Path):
    d = load(folder); _, el, first = plan(folder)
    F = {s: {k: {int(a): b for a, b in json.loads((folder / "f" / f"{s}.{k}.json").read_text()).items()} for k in ("hl", "lt")} for s, e in el.items() if e}
    el = {s: set(e) for s, e in el.items() if e}
    r = weekly(d, el, F, first); m = len(r) // 2
    show("todo", r); show("1.ª mitad", r[:m]); show("2.ª mitad", r[m:]); show("costes ×2", weekly(d, el, F, first, cost=2 * COST)); show("últimas 13", r[-13:])
    add = collections.Counter(); cnt = collections.Counter()
    for x in r:
        for _, s, _, f, p in x[5]:
            add[s] += f + p; cnt[s] += 1
    best = [s for s, _ in add.most_common(2)]
    show(f"sin {'+'.join(best)}", weekly(d, el, F, first, skip=best)); show("solo cripto", weekly(d, el, F, first, "cripto")); show("solo acciones", weekly(d, el, F, first, "acciones"))
    print("más aportan:", [(s, cnt[s], round(v * 100, 1)) for s, v in add.most_common(6)], "menos:", [(s, cnt[s], round(v * 100, 1)) for s, v in add.most_common()[-6:]])
    k = np.argsort([x[1] + x[2] for x in r])[:3]
    for i in k:
        print("peor", time.strftime("%F", time.gmtime(r[i][0])), [(s, g, round(f * 100, 2), round(p * 100, 2)) for _, s, g, f, p in r[i][5]])


if __name__ == "__main__":
    P = Path(sys.argv[2]); P.mkdir(parents=True, exist_ok=True)
    {"velas": candles, "funding": funding, "medir": measure, "plan": plan}[sys.argv[1]](P)
