"""Oportunidades cuando cae BTC, paso 1 descriptivo (usuario, 02-01-2027; idea btc-caida-oportunidades, regla fijada antes de mirar).

    python research/btc_caida.py bajar DIR      # velas de 1 h de los 947 perpetuos USDT de Binance (también los retirados) → DIR/*.npz
    python research/btc_caida.py medir DIR SALIDA

Cada suceso es una vela de 1 h de BTC que cierra un 2 % o más por debajo de la anterior (y, aparte, un día UTC del −5 % o peor), con 24 h
entre sucesos. Para cada moneda se compara lo que cayó con lo que le tocaba por su beta frente a BTC (720 h anteriores). Se mide cómo va
después, frente a BTC, el tercio que más cayó de más comparado con el resto. También si BTC sigue cayendo o rebota. Solo datos de antes
de cada suceso para elegir; de después, solo para medir.
"""
from __future__ import annotations

import io
import json
import re
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from externos import BV, BV_LIST, _get, binance_symbols  # noqa: E402

H = (1, 4, 24, 72)
PERIODS = (("P1 2020-2021", "2020-01-01", "2022-01-01"), ("P2 2022-2023", "2022-01-01", "2024-01-01"), ("P3 2024-2026", "2024-01-01", "2027-01-01"))
DROP_H, DROP_D, GAP = -0.02, -0.05, 24 * 3600
BETA_WIN, BETA_MIN, MIN_QVOL = 720, 600, 1e6


def _months(sym: str) -> list[str]:
    pre = f"data/futures/um/monthly/klines/{sym}/1h/"
    r = httpx.get(BV_LIST, params={"delimiter": "/", "prefix": pre}, timeout=60)
    r.raise_for_status()
    return sorted(set(re.findall(re.escape(sym) + r"-1h-(\d{4}-\d{2})\.zip<", r.text)))


def _one(sym: str, out: Path) -> str:
    f = out / f"{sym}.npz"
    if f.exists():
        return "ya"
    ts, cl, qv = [], [], []
    for m in _months(sym):
        if m < "2019-12":
            continue
        data = _get(f"{BV}/monthly/klines/{sym}/1h/{sym}-1h-{m}.zip")
        if not data:
            continue
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            txt = z.read(z.namelist()[0]).decode()
        for line in txt.splitlines():
            p = line.split(",")
            if not p[0].isdigit():
                continue  # cabecera
            t = int(p[0])
            ts.append(t // 1000 if t < 1e14 else t // 1_000_000)
            cl.append(float(p[4]))
            qv.append(float(p[7]))
    if not ts:
        np.savez_compressed(f, ts=np.zeros(0, np.int64), close=np.zeros(0), qvol=np.zeros(0))
        return "vacía"
    a = np.array(ts, np.int64)
    o = np.argsort(a, kind="stable")
    a, c, q = a[o], np.array(cl)[o], np.array(qv)[o]
    k = np.r_[True, np.diff(a) > 0]
    np.savez_compressed(f, ts=a[k], close=c[k], qvol=q[k])
    return str(int(k.sum()))


def bajar(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    syms = [s for s in binance_symbols(out / "_lista") if s.endswith("USDT")]
    print(len(syms), "perpetuos USDT", flush=True)
    done = 0
    with ThreadPoolExecutor(12) as ex:
        for s, r in zip(syms, ex.map(lambda s: _safe(s, out), syms)):
            done += 1
            if done % 50 == 0 or r.startswith("fallo"):
                print(done, s, r, flush=True)
    print("hecho", flush=True)


def _safe(s: str, out: Path) -> str:
    try:
        return _one(s, out)
    except Exception as e:  # noqa: BLE001 — una moneda que falla no para la descarga; se reintenta al volver a lanzar
        return f"fallo {type(e).__name__}: {e}"[:160]


# --- medir ----------------------------------------------------------------------------------------------------------
def _load(d: Path) -> tuple[np.ndarray, dict]:
    btc = np.load(d / "BTCUSDT.npz")
    grid = btc["ts"]
    coins = {}
    for f in sorted(d.glob("*.npz")):
        if f.stem == "BTCUSDT":
            continue
        z = np.load(f)
        if len(z["ts"]) < BETA_WIN:
            continue
        idx = np.searchsorted(grid, z["ts"])
        ok = (idx < len(grid)) & (grid[np.minimum(idx, len(grid) - 1)] == z["ts"])
        c = np.full(len(grid), np.nan)
        q = np.full(len(grid), np.nan)
        c[idx[ok]] = z["close"][ok]
        q[idx[ok]] = z["qvol"][ok]
        coins[f.stem] = (c, q)
    return grid, {"BTC": btc["close"], **{k: v for k, v in coins.items()}}


def _events(grid: np.ndarray, b: np.ndarray, daily: bool) -> list[int]:
    """Índice de la vela (hora) en que termina el suceso."""
    out, last = [], -1e18
    if daily:
        day = grid // 86400
        ends = np.flatnonzero(np.r_[day[1:] != day[:-1], False])  # última hora de cada día
        for k in range(1, len(ends)):
            i, j = ends[k], ends[k - 1]
            if grid[i] - grid[j] == 86400 and b[i] / b[j] - 1 <= DROP_D and grid[i] - last >= GAP:
                out.append(int(i))
                last = grid[i]
        return out
    r = b[1:] / b[:-1] - 1
    for i in np.flatnonzero(r <= DROP_H) + 1:
        if grid[i] - grid[i - 1] == 3600 and grid[i] - last >= GAP:
            out.append(int(i))
            last = grid[i]
    return out


def _tstat(x) -> float:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))) if len(x) > 2 and x.std(ddof=1) > 0 else float("nan")


def medir(d: Path, out: Path) -> None:
    grid, data = _load(d)
    b = data.pop("BTC")
    rb = np.r_[np.nan, b[1:] / b[:-1] - 1]
    names = list(data)
    C = np.array([data[k][0] for k in names])        # monedas × horas
    Q = np.array([data[k][1] for k in names])
    R = np.full_like(C, np.nan)
    R[:, 1:] = C[:, 1:] / C[:, :-1] - 1
    L = ["# Oportunidades cuando cae BTC, paso 1 (idea btc-caida-oportunidades; regla fijada antes de mirar)\n",
         f"Monedas con historia: {len(names)} (de los perpetuos USDT de Binance, también retirados). Velas de 1 h, 2020 → 2026.\n"]
    res = {}
    for kind, daily in (("hora de BTC ≤ −2 %", False), ("día de BTC ≤ −5 %", True)):
        ev = _events(grid, b, daily)
        span = 24 if daily else 1
        rows = []
        for i in ev:
            i0 = i - span  # cierre anterior al suceso
            if i0 - BETA_WIN < 0:
                continue
            win = slice(i0 - BETA_WIN + 1, i0 + 1)
            x = rb[win]
            Y = R[:, win]
            n_ok = np.isfinite(Y).sum(1)
            qv24 = np.nansum(Q[:, i0 - 23:i0 + 1], 1)
            okc = (n_ok >= BETA_MIN) & (qv24 >= MIN_QVOL) & np.isfinite(C[:, i0]) & np.isfinite(C[:, i])
            if okc.sum() < 9:
                continue
            xm = np.where(np.isfinite(Y), x, np.nan)
            cov = np.nanmean((Y - np.nanmean(Y, 1, keepdims=True)) * (xm - np.nanmean(xm, 1, keepdims=True)), 1)
            var = np.nanvar(xm, 1)
            beta = np.where(var > 0, cov / var, np.nan)
            ev_rc = C[:, i] / C[:, i0] - 1
            ev_rb = b[i] / b[i0] - 1
            excess = ev_rc - beta * ev_rb
            okc &= np.isfinite(excess) & np.isfinite(beta)
            idx = np.flatnonzero(okc)
            if len(idx) < 9:
                continue
            order = idx[np.argsort(excess[idx])]
            top = order[: len(order) // 3]      # las que más cayeron de más
            rest = order[len(order) // 3:]
            row = {"ts": int(grid[i]), "btc_ev": float(ev_rb), "n": int(len(idx))}
            for h in H:
                j = i + h
                if j >= len(grid) or grid[j] - grid[i] != h * 3600:
                    continue
                post = C[:, j] / C[:, i] - 1 - beta * (b[j] / b[i] - 1)
                pt, pr = post[top], post[rest]
                if np.isfinite(pt).sum() >= 3 and np.isfinite(pr).sum() >= 3:
                    row[f"d{h}"] = float(np.nanmean(pt) - np.nanmean(pr))
                    row[f"top{h}"] = float(np.nanmean(pt))
                    row[f"rest{h}"] = float(np.nanmean(pr))
                row[f"btc{h}"] = float(b[j] / b[i] - 1)
            rows.append(row)
        res[kind] = rows
        L.append(f"\n## Sucesos: {kind} ({len(rows)} con monedas suficientes)\n")
        L.append("### Idea (1): ¿el tercio que más cayó de más vuelve frente a BTC? (tercio − resto, %; t entre sucesos)\n")
        L.append("| Periodo | Sucesos | Monedas por suceso | " + " | ".join(f"a {h} h" for h in H) + " | ¿Pasa a 24 h? |")
        L.append("|---|---|---|" + "---|" * len(H) + "---|")
        npass = 0
        for name, a, z in PERIODS:
            t0 = np.datetime64(a).astype("datetime64[s]").astype(int)
            t1 = np.datetime64(z).astype("datetime64[s]").astype(int)
            xs = [r for r in rows if t0 <= r["ts"] < t1]
            cells = []
            for h in H:
                v = [r[f"d{h}"] for r in xs if f"d{h}" in r]
                cells.append(f"{np.mean(v) * 100:+.2f} (t {_tstat(v):+.1f}, n {len(v)})" if v else "—")
            v24 = [r["d24"] for r in xs if "d24" in r]
            ok = len(v24) >= 30 and np.mean(v24) >= 0.01 and _tstat(v24) >= 2
            npass += ok
            L.append(f"| {name} | {len(xs)} | {np.median([r['n'] for r in xs]) if xs else 0:.0f} | " + " | ".join(cells)
                     + f" | {'sí' if ok else 'no'} |")
        L.append(f"\n**Idea (1), {kind}: {'PASA' if npass >= 2 else 'no pasa'}** ({npass} de 3 periodos).\n")
        L.append("### Idea (2): ¿BTC sigue cayendo o rebota? (rentabilidad de BTC desde el cierre del suceso, %)\n")
        L.append("| Periodo | Sucesos | " + " | ".join(f"a {h} h" for h in H) + " | A 24 h |")
        L.append("|---|---|" + "---|" * len(H) + "---|")
        cont = reb = 0
        for name, a, z in PERIODS:
            t0 = np.datetime64(a).astype("datetime64[s]").astype(int)
            t1 = np.datetime64(z).astype("datetime64[s]").astype(int)
            xs = [r for r in rows if t0 <= r["ts"] < t1]
            cells = []
            for h in H:
                v = [r[f"btc{h}"] for r in xs if f"btc{h}" in r]
                cells.append(f"{np.mean(v) * 100:+.2f} (t {_tstat(v):+.1f})" if v else "—")
            v24 = [r["btc24"] for r in xs if "btc24" in r]
            m, t = (np.mean(v24), _tstat(v24)) if v24 else (0, 0)
            c_, r_ = m <= -0.005 and t <= -2, m >= 0.005 and t >= 2
            cont += c_
            reb += r_
            L.append(f"| {name} | {len(xs)} | " + " | ".join(cells) + f" | {'sigue' if c_ else 'rebota' if r_ else 'nada claro'} |")
        L.append(f"\n**Idea (2), {kind}: {'SIGUE CAYENDO' if cont >= 2 else 'REBOTA' if reb >= 2 else 'nada claro'}** "
                 f"(sigue en {cont}, rebota en {reb} de 3 periodos).\n")
    out.mkdir(parents=True, exist_ok=True)
    (out / "resumen.md").write_text("\n".join(L) + "\n")
    (out / "sucesos.json").write_text(json.dumps(res))
    print("\n".join(L))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "bajar":
        bajar(Path(sys.argv[2]))
    elif cmd == "medir":
        medir(Path(sys.argv[2]), Path(sys.argv[3]))
