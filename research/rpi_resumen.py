"""Resumen de la grabación de órdenes RPI de las X-Perps (`research/rpi_grabar.py`; §178, tareas a, b3; 30-12-2026).

Uso:  python research/rpi_resumen.py <rpi_*.jsonl.gz ...>

Por moneda (las de la v16 en X-Perps aparte de las grandes):
1. Cuánto se esconde: % de fotos del libro con el mejor precio solo de RPI (orgánico 0) y spread orgánico frente al spread con RPI.
2. Flujo de la app: parte del volumen operado a precios donde solo había RPI (dentro del spread orgánico de la última foto); en $ al día.
3. ¿Es buen flujo para quien le vende? Movimiento del precio medio orgánico 30 y 60 s después, a favor (+) o en contra (−) del que pone la
   orden (el lado contrario al agresor). Con datos de cada 3 s: es aproximado.
4. (Quitado, 30-12: mal planteado.) Para el papel no hace falta: una RPI solo se cruza con clientes de la app, al mismo precio las normales
   van primero (soporte, §178) y el papel solo nos llena cuando una operación llega a nuestro precio o lo pasa, que es cuando la RPI de
   delante ya se ha gastado.
"""
from __future__ import annotations

import bisect
import gzip
import json
import sys
from collections import defaultdict


def lv(x):  # [precio, total, orgánico]
    return float(x[0]), float(x[1]), float(x[2]) if len(x) > 2 and x[2] not in ("", None) else float(x[1])


def contract_values() -> dict[str, float]:
    import httpx
    r = httpx.get("https://eea.okx.com/api/v5/public/instruments", params={"instType": "FUTURES"}, timeout=30).json()["data"]
    return {i["instId"]: float(i["ctVal"]) for i in r}


def read_members(path: str) -> list[str]:
    """Líneas de un .gz hecho de trozos pegados; si un trozo quedó a medias (corte del grabador), se salta lo roto y se sigue
    con el siguiente (30-12-2026: un reinicio del contenedor dejó un trozo sin cerrar en medio del archivo)."""
    import zlib
    raw = open(path, "rb").read()
    starts = [i for i in range(len(raw) - 2) if raw[i:i + 3] == b"\x1f\x8b\x08"]
    out: list[str] = []
    for k, a in enumerate(starts):
        b = starts[k + 1] if k + 1 < len(starts) else len(raw)
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            text = d.decompress(raw[a:b])
        except zlib.error:
            continue  # el «inicio» era una casualidad dentro de datos comprimidos, o el trozo está roto
        out.extend(text.decode("utf-8", "replace").splitlines(True))
    return out


def main(paths: list[str]) -> None:
    ct = contract_values()
    books: dict[str, list] = defaultdict(list)
    trades: dict[str, list] = defaultdict(list)
    lists = []
    for p in paths:
        lines = read_members(p)
        for line in lines:
            if True:
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r["k"] == "b" and r["b"] and r["a"]:
                    books[r["i"]].append((r["t"], [lv(x) for x in r["b"]], [lv(x) for x in r["a"]]))
                elif r["k"] == "t":
                    trades[r["i"]].append((r["t"], float(r["p"]), float(r["s"]), r["d"]))
                elif r["k"] == "l":
                    lists.append(r["insts"])
    big = set(lists[0][:15]) if lists else set()
    rows = []
    for inst, bk in books.items():
        bk.sort()
        ts = [b[0] for b in bk]

        def org_best(levels):
            for px, tot, org in levels:
                if org > 0:
                    return px
            return None

        hid = n = 0
        sp_org, sp_tot = [], []
        mids = []
        for t, b, a in bk:
            ob, oa = org_best(b), org_best(a)
            if ob is None or oa is None or oa <= ob:
                mids.append(None)
                continue
            n += 1
            hid += (b[0][2] <= 0) or (a[0][2] <= 0)
            m = (ob + oa) / 2
            mids.append(m)
            sp_org.append((oa - ob) / m * 1e4)
            sp_tot.append((a[0][0] - b[0][0]) / m * 1e4)
        if n < 20:
            continue
        tr = sorted(trades.get(inst, []))
        vol = vol_app = 0.0
        mk = {30: [], 60: []}
        paper = paper_rpi = 0
        for t, px, sz, side in tr:
            k = bisect.bisect_right(ts, t) - 1
            if k < 0 or t - ts[k] > 5000:
                continue
            _, b, a = bk[k]
            ob, oa = org_best(b), org_best(a)
            if ob is None or oa is None:
                continue
            usd = px * sz * ct.get(inst, 1.0)  # sz en contratos
            vol += usd
            inside = ob + 1e-12 < px < oa - 1e-12
            if inside:
                vol_app += usd
                m0 = mids[k]
                for h in (30, 60):
                    j = bisect.bisect_left(ts, t + h * 1000)
                    if j < len(bk) and mids[j] and m0:
                        d = (mids[j] - m0) / m0 * 1e4
                        mk[h].append(-d if side == "buy" else d)  # a favor del que puso la orden
            # papel: orden de compra a ob + tick ≈ un poco por encima de ob; la llena una venta a ese precio o menos
            if side == "sell" and px <= ob + 1e-12:
                paper += 1
                if any(lp >= px and tot > org for lp, tot, org in b):
                    paper_rpi += 1
            if side == "buy" and px >= oa - 1e-12:
                paper += 1
                if any(lp <= px and tot > org for lp, tot, org in a):
                    paper_rpi += 1
        hours = (ts[-1] - ts[0]) / 3.6e6 or 1
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        mean = lambda xs: sum(xs) / len(xs) if xs else None
        rows.append({"inst": inst.split("-")[0], "grande": inst in big, "horas": hours, "fotos": n, "oculto_%": 100 * hid / n,
                     "spread_org_pb": med(sp_org), "spread_rpi_pb": med(sp_tot), "ops": len(tr), "app_%vol": 100 * vol_app / vol if vol else None,
                     "app_ops": len(mk[30]), "a_favor_30s_pb": mean(mk[30]), "a_favor_60s_pb": mean(mk[60]),
                     "papel_ops": paper, "papel_con_rpi_delante_%": 100 * paper_rpi / paper if paper else None})
    rows.sort(key=lambda r: (r["grande"], r["inst"]))
    f = lambda v, d=1: "-" if v is None else f"{v:.{d}f}"
    print(f"{'moneda':10} {'grupo':6} {'h':>4} {'oculto%':>8} {'sprOrg':>7} {'sprRPI':>7} {'ops':>6} {'app%vol':>8} {'appOps':>6} "
          f"{'+30s':>6} {'+60s':>6}")
    for r in rows:
        print(f"{r['inst']:10} {'grande' if r['grande'] else 'v16':6} {r['horas']:4.1f} {f(r['oculto_%']):>8} {f(r['spread_org_pb']):>7} "
              f"{f(r['spread_rpi_pb']):>7} {r['ops']:6d} {f(r['app_%vol']):>8} {r['app_ops']:6d} {f(r['a_favor_30s_pb']):>6} "
              f"{f(r['a_favor_60s_pb']):>6}")
    print("\nNotas: «oculto%» = fotos con el mejor precio solo de RPI; «app%vol» = volumen a precios donde solo había RPI (flujo de la app);"
          " «+30s/+60s» = pb a favor del que puso la orden (media).")


if __name__ == "__main__":
    main(sys.argv[1:])
