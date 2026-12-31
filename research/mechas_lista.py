"""Cazar mechas con las 20 monedas grandes de CADA momento, retiradas incluidas (idea mechas-lista-de-entonces, 31-12-2026).

  python research/mechas_lista.py lista <carpeta>     ordena por volumen del mes anterior y guarda lista.json
  python research/mechas_lista.py bajar <carpeta>     velas de 1 minuto de las monedas-mes que hacen falta
  python research/mechas_lista.py medir <carpeta>
  python research/mechas_lista.py bajar_maduras | maduras <carpeta>     puestos 21-60, antiguas frente a nuevas (idea mechas-monedas-maduras)

§205-207 probaron en 2023-2026 una lista elegida por el volumen de 2026. Aquí no se mira al futuro para elegir las monedas. Regla y costes de
`cazar_mechas.py` sin tocar; si la serie se corta antes de los 60 min, se sale al último cierre en vez de olvidar el llenado.
"""
from __future__ import annotations

import collections, json, re, sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from cazar_mechas import COST, show  # noqa: E402
from externos import BV, BV_LIST, _cached, _csv_from_zip, binance_symbols  # noqa: E402

K, M, TOP = 0.03, 60, 20
FIXED = {("1000PEPE" if c == "PEPE" else c) + "USDT" for c in
         "BTC ETH SOL XRP DOGE BNB ADA SUI LINK AVAX LTC WIF PEPE TRX DOT NEAR AAVE ARB OP APT".split()}
MONTHS = [str(p) for p in pd.period_range("2020-01", "2026-11", freq="M")]
# Lo que no es una criptomoneda suelta (índices, estables, metales, acciones). Se completa mirando la lista, antes de medir.
NOT_CRYPTO: set[str] = set((Path(__file__).parent / "mechas_no_cripto.txt").read_text().split()) if (Path(__file__).parent / "mechas_no_cripto.txt").exists() else set()


def url(sym, itv, m):
    return f"{BV}/monthly/klines/{sym}/{itv}/{sym}-{itv}-{m}.zip"


def months_of(sym):
    r = httpx.get(BV_LIST, params={"prefix": f"data/futures/um/monthly/klines/{sym}/1d/"}, timeout=60); r.raise_for_status()
    return sorted(set(re.findall(r"-1d-(\d{4}-\d{2})\.zip</Key>", r.text)) & set(MONTHS))


def volume(sym, m, cache):
    d = _cached(url(sym, "1d", m), cache)
    if not d:
        return None
    df = _csv_from_zip(d)
    return sym, m, len(df), float(pd.to_numeric(df.iloc[:, 7]).sum())


def build(folder: Path):
    cache = folder / "dia"; syms = [s for s in binance_symbols(cache) if re.fullmatch(r"[A-Z0-9]+USDT", s)]
    with ThreadPoolExecutor(32) as ex:
        have = dict(zip(syms, ex.map(months_of, syms)))
        rows = [x for x in ex.map(lambda a: volume(*a, cache), [(s, m) for s in syms for m in have[s]]) if x]
    (folder / "volumen.json").write_text(json.dumps(rows))
    print(f"{len(syms)} perpetuos USDT · {len(rows)} monedas-mes")
    choose(folder)


def choose(folder: Path):
    by = collections.defaultdict(list)
    for s, m, n, v in json.loads((folder / "volumen.json").read_text()):
        if n >= pd.Period(m).days_in_month and s not in NOT_CRYPTO:  # el mes anterior completo
            by[m].append((v, s))
    lst = {str(pd.Period(m) + 1): [s for _, s in sorted(by[m], reverse=True)[:TOP]] for m in MONTHS[:-1] if by[m]}
    (folder / "lista.json").write_text(json.dumps(lst))
    c = collections.Counter(s for v in lst.values() for s in v)
    print(f"{len(lst)} meses · {len(c)} monedas distintas · {sum(c.values())} monedas-mes · fuera de la lista fija {sum(n for s, n in c.items() if s not in FIXED)}")
    print(" ".join(f"{s[:-4]}:{n}" for s, n in c.most_common()))


def needed(folder: Path):
    lst = json.loads((folder / "lista.json").read_text())
    return sorted({(s, m) for m, v in lst.items() for s in set(v) | FIXED})


def fetch(folder: Path):
    need = needed(folder)
    with ThreadPoolExecutor(24) as ex:
        ok = sum(x for x in ex.map(lambda a: _cached(url(a[0], "1m", a[1]), folder / "min") is not None, need))
    print(f"{len(need)} monedas-mes pedidas · {ok} con velas")


def one(a):
    folder, sym, m = a
    d = _cached(url(sym, "1m", m), folder / "min")
    if not d:
        return []
    df = _csv_from_zip(d); t = pd.to_numeric(df.iloc[:, 0]).to_numpy(float)
    t = np.where(t > 1e14, t // 1e6, t // 1e3).astype(np.int64)
    lo, cl = pd.to_numeric(df.iloc[:, 3]).to_numpy(float), pd.to_numeric(df.iloc[:, 4]).to_numpy(float)
    _, u = np.unique(t, return_index=True); t, lo, cl = t[u], lo[u], cl[u]
    end = int((pd.Period(m) + 1).start_time.timestamp())
    hit = np.flatnonzero((lo[1:] < cl[:-1] * (1 - K)) & (np.diff(t) == 60)) + 1
    out, free = [], -1
    for i in hit:
        if t[i] <= free or t[i] + 60 * M >= end:  # aún dentro de la anterior, o la salida cae en el mes siguiente
            continue
        j = np.searchsorted(t, t[i] + 60 * M, side="right") - 1
        out.append((int(t[i]), cl[j] / (cl[i - 1] * (1 - K)) - 1 - COST, sym, bool(t[j] != t[i] + 60 * M), m)); free = t[i] + 60 * M
    return out


def account(tr, f=0.10):
    """Como `account` de cazar_mechas.py; la caída se mide al cerrar cada operación."""
    eq = peak = 1.0; dd = 0.0; op = []
    for ts, r, *_ in sorted(tr, key=lambda z: (z[0], z[2])):  # a igual minuto, por nombre: ordenar por resultado sesga quién entra
        op = [o for o in op if o > ts]; w = min(f, max(0.0, 1 - f * len(op)))
        if w <= 1e-9:
            continue
        op.append(ts + M * 60); eq *= 1 + w * r; peak = max(peak, eq); dd = min(dd, eq / peak - 1)
    return eq, dd


def block(title, tr):
    print(f"\n== {title}")
    if not tr:
        print("   sin llenados"); return
    x = [y[:3] for y in tr]; show("todo", x)
    mid = np.median([y[0] for y in x]); show("1.ª mitad", [y for y in x if y[0] < mid]); show("2.ª mitad", [y for y in x if y[0] >= mid])
    for y in sorted({z[4][:4] for z in tr}):
        show(y, [z[:3] for z in tr if z[4][:4] == y])
    day = collections.Counter()
    for ts, r, *_ in tr:
        day[ts // 86400] += r
    tot = sum(day.values()); b, w = day.most_common(1)[0], min(day.items(), key=lambda z: z[1])
    eq, dd = account(tr); yrs = (max(x)[0] - min(x)[0]) / (365 * 86400)
    print(f"   total {tot*100:+.0f} puntos · mejor día {pd.Timestamp(b[0]*86400, unit='s').date()} {b[1]*100:+.0f} · peor día "
          f"{pd.Timestamp(w[0]*86400, unit='s').date()} {w[1]*100:+.0f} · series cortadas {sum(z[3] for z in tr)}")
    print(f"   cuenta al 10 % por llenado: × {eq:.2f} ({eq ** (1/yrs) - 1:+.0%} al año) · caída máx. {dd:+.0%}")


def measure(folder: Path):
    lst = json.loads((folder / "lista.json").read_text())
    with ProcessPoolExecutor(4) as ex:
        tr = [x for r in ex.map(one, [(folder, s, m) for s, m in needed(folder)], chunksize=8) for x in r]
    then = [x for x in tr if x[2] in lst[x[4]]]; fixed = [x for x in tr if x[2] in FIXED]
    late, early = (lambda x: x[4] >= "2023"), (lambda x: "2020-02" <= x[4] < "2023")
    for tag, f in (("2023-01 → 2026-11", late), ("2020-02 → 2022-12", early)):
        block(f"LISTA DE ENTONCES · {tag}", [x for x in then if f(x)])
        block(f"lista fija de §206 · {tag}", [x for x in fixed if f(x)])
        block(f"solo las de entonces que NO están en la fija · {tag}", [x for x in then if f(x) and x[2] not in FIXED])
    print()
    for m in ("2020-03", "2021-05", "2022-05", "2022-11"):
        show(m + " (entonces)", [x[:3] for x in then if x[4] == m])
    c = collections.Counter()
    for ts, r, s, *_ in then:
        c[s] += r
    print("peores monedas:", " · ".join(f"{s[:-4]} {v*100:+.0f}" for s, v in c.most_common()[-6:]), "| mejores:", " · ".join(f"{s[:-4]} {v*100:+.0f}" for s, v in c.most_common(6)))


def ranks(folder: Path):
    """Puestos 21-60 de cada mes desde 2023 y si la moneda llevaba ≥ 12 meses completos cotizando."""
    full = collections.defaultdict(set); by = collections.defaultdict(list)
    for s, m, n, v in json.loads((folder / "volumen.json").read_text()):
        if n >= pd.Period(m).days_in_month and s not in NOT_CRYPTO:
            full[s].add(m); by[m].append((v, s))
    out = {}
    for m in MONTHS[:-1]:
        nxt = str(pd.Period(m) + 1)
        if nxt >= "2023":
            out |= {(s, nxt): sum(x < nxt for x in full[s]) >= 12 for _, s in sorted(by[m], reverse=True)[TOP:60]}
    return out


def fetch_mature(folder: Path):
    need = sorted(ranks(folder))
    with ThreadPoolExecutor(24) as ex:
        ok = sum(x for x in ex.map(lambda a: _cached(url(a[0], "1m", a[1]), folder / "min") is not None, need))
    print(f"{len(need)} monedas-mes pedidas · {ok} con velas")


def mature(folder: Path):
    old = ranks(folder)
    with ProcessPoolExecutor(4) as ex:
        tr = [x for r in ex.map(one, [(folder, s, m) for s, m in sorted(old)], chunksize=8) for x in r]
    A, B = [x for x in tr if old[(x[2], x[4])]], [x for x in tr if not old[(x[2], x[4])]]
    print(f"monedas-mes: maduras {sum(old.values())} · nuevas {len(old) - sum(old.values())}")
    block("MADURAS (≥ 12 meses), puestos 21-60", A); block("NUEVAS (< 12 meses), puestos 21-60", B)
    # Diferencia de medias con el error agrupado por días
    ma, mb = np.mean([x[1] for x in A]), np.mean([x[1] for x in B]); g = collections.Counter()
    for x in A:
        g[x[0] // 86400] += (x[1] - ma) / len(A)
    for x in B:
        g[x[0] // 86400] -= (x[1] - mb) / len(B)
    # Informativo, con datos ya vistos: los puestos 1-20 partidos igual
    lst = json.loads((folder / "lista.json").read_text())
    vol = [(m, s) for s, m, n, _ in json.loads((folder / "volumen.json").read_text()) if n >= pd.Period(m).days_in_month]
    top = sorted({(s, m) for m, v in lst.items() if m >= "2023" for s in v}); have = collections.defaultdict(set)
    for m, s in vol:
        have[s].add(m)
    with ProcessPoolExecutor(4) as ex:
        t20 = [x for r in ex.map(one, [(folder, s, m) for s, m in top], chunksize=8) for x in r]
    aged = {(s, m): sum(x < m for x in have[s]) >= 12 for s, m in top}
    block("ya visto: puestos 1-20, maduras", [x for x in t20 if aged[(x[2], x[4])]]); block("ya visto: puestos 1-20, nuevas", [x for x in t20 if not aged[(x[2], x[4])]])
    print(f"\nmaduras − nuevas: {(ma - mb)*100:+.2f} % por llenado · t {(ma - mb) / np.sqrt(sum(v * v for v in g.values())):+.2f}")


if __name__ == "__main__":
    F = Path(sys.argv[2]); F.mkdir(parents=True, exist_ok=True)
    {"lista": build, "elegir": choose, "bajar": fetch, "medir": measure, "bajar_maduras": fetch_mature, "maduras": mature}[sys.argv[1]](F)
