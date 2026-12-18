"""Cartera de ventajas en papel (docs/autonomia.md §4, reglas fijadas el 17-12-2026).

En vez de esperar a que UNA estrategia demuestre que gana, mide hacia delante cómo le va a una combinación de las que
van bien y no se mueven juntas. Cada lunes (UTC) elige miembros y pesos con reglas fijas; cada día suma la rentabilidad
diaria de cada miembro por su peso. No opera ni da dinero real: es evidencia sobre la combinación.
"""

from __future__ import annotations

import math
import time

MAX_W = 0.30
CORR = 0.7
MIN_COMMON = 20
NOT_MEMBERS = {"arbitrage"}
PASS_DAYS, PASS_DD = 60, -0.15


def daily_values(series: list) -> dict[int, float]:
    """Último valor de cada día UTC de una serie [(ts, valor)]."""
    out: dict[int, float] = {}
    for ts, v in series or []:
        out[int(ts // 86400)] = v
    return out


def daily_returns(series: list) -> dict[int, float]:
    vals = daily_values(series)
    days = sorted(vals)
    return {b: vals[b] / vals[a] - 1 for a, b in zip(days, days[1:]) if vals[a] > 0 and b == a + 1}


def corr(a: dict[int, float], b: dict[int, float]) -> float | None:
    common = sorted(set(a) & set(b))
    if len(common) < MIN_COMMON:
        return None
    x, y = [a[d] for d in common], [b[d] for d in common]
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sx = math.sqrt(sum((v - mx) ** 2 for v in x))
    sy = math.sqrt(sum((v - my) ** 2 for v in y))
    return None if sx == 0 or sy == 0 else sum((p - mx) * (q - my) for p, q in zip(x, y)) / (sx * sy)


def clusters(rets: dict[str, dict[int, float]]) -> dict[str, int]:
    """Grupos de estrategias con correlación ≥ CORR (unión de pares). Devuelve nombre -> tamaño de su grupo."""
    parent = {k: k for k in rets}

    def find(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    names = sorted(rets)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            c = corr(rets[a], rets[b])
            if c is not None and c >= CORR:
                parent[find(a)] = find(b)
    size: dict[str, int] = {}
    for k in names:
        size[find(k)] = size.get(find(k), 0) + 1
    return {k: size[find(k)] for k in names}


def vol(r: dict[int, float]) -> float | None:
    x = list(r.values())
    if len(x) < 10:
        return None
    m = sum(x) / len(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (len(x) - 1)) or None


def weights(rets: dict[str, dict[int, float]], cap: float = MAX_W) -> dict[str, float]:
    """Inverso a la volatilidad, dividido por el tamaño del grupo de correlación, con tope por miembro."""
    if not rets:
        return {}
    grp = clusters(rets)
    raw = {k: 1 / ((vol(r) or 0.01) * grp[k]) for k, r in rets.items()}
    tot = sum(raw.values())
    w = {k: x / tot for k, x in raw.items()}
    for _ in range(20):
        over = {k for k, x in w.items() if x > cap + 1e-12}
        if not over or len(w) * cap < 1:
            break
        extra = sum(w[k] - cap for k in over)
        free = [k for k in w if k not in over]
        base = sum(w[k] for k in free) or 1
        for k in over:
            w[k] = cap
        for k in free:
            w[k] += extra * w[k] / base
    if len(w) * cap < 1:
        w = {k: min(x, cap) for k, x in w.items()}  # el resto, en efectivo
    return w


def why_not(name: str, block: dict, genome_status: dict[str, str]) -> list[str]:
    """Qué le falta a una estrategia para entrar en la cartera (vacío = cumple)."""
    if name in NOT_MEMBERS:
        return ["es una medición, no una estrategia"]
    out = []
    if block.get("halted"):
        out.append("frenada")
    if name in genome_status and genome_status[name] != "ganadora":
        out.append("variante del genoma sin ganar el torneo")
    tr = block.get("trades") or {}
    n, exp = tr.get("n") or 0, tr.get("expectancy")
    if n < 10:
        out.append(f"{n} de 10 operaciones")
    if exp is None or exp <= 0:
        out.append("media por operación ≤ 0")
    days = len(daily_values(block.get("equity_series")))
    if days < 10:
        out.append(f"{days} de 10 días de serie")
    return out


def eligible(name: str, block: dict, genome_status: dict[str, str]) -> bool:
    if name in NOT_MEMBERS or block.get("halted"):
        return False
    if name in genome_status and genome_status[name] != "ganadora":
        return False
    tr = block.get("trades") or {}
    return ((tr.get("n") or 0) >= 10 and (tr.get("expectancy") or 0) > 0
            and len(daily_values(block.get("equity_series"))) >= 10)


class PaperPortfolio:
    def __init__(self, ledger, notify=None):
        self.ledger = ledger
        self.notify = notify or (lambda msg: None)
        self.st: dict = ledger.kv_get("portfolio.state", {}) or {}
        for k, v in (("weights", {}), ("since", {}), ("week", None), ("returns", {}), ("last_day", None)):
            self.st.setdefault(k, v)

    def step(self, state: dict, now: float, genome_status: dict[str, str] | None = None) -> dict:
        strategies = state.get("strategies") or {}
        today = int(now // 86400)
        rets = {n: daily_returns(b.get("equity_series")) for n, b in strategies.items()}
        # día cerrado: ayer. Cuenta una vez, con los pesos vigentes y solo miembros que ya estaban ese día
        yesterday = today - 1
        if self.st["last_day"] != yesterday and self.st["weights"]:
            r, used = 0.0, 0.0
            for n, w in self.st["weights"].items():
                if self.st["since"].get(n, today) <= yesterday and yesterday in rets.get(n, {}):
                    r += w * rets[n][yesterday]
                    used += w
            if used:
                self.st["returns"][str(yesterday)] = r
            self.st["last_day"] = yesterday
        # cada lunes: miembros y pesos
        week = time.strftime("%G-%V", time.gmtime(now))
        if self.st["week"] != week and time.gmtime(now).tm_wday == 0:
            members = {n: rets[n] for n, b in strategies.items() if eligible(n, b, genome_status or {})}
            new = weights(members)
            for n in new:
                self.st["since"].setdefault(n, today)
            for n in set(self.st["since"]) - set(new):
                self.st["since"].pop(n)
            if set(new) != set(self.st["weights"]):
                msg = ("cartera de ventajas: " + (", ".join(f"{n} {w:.0%}" for n, w in sorted(new.items(),
                       key=lambda kv: -kv[1])) if new else "sin miembros (ninguna cumple todavía)"))
                self.ledger.event("info", "cartera", msg, now)
                self.notify(f"🧺 {msg}")
            self.st["weights"], self.st["week"] = new, week
        self.ledger.kv_set("portfolio.state", self.st)
        out = self.summary()
        cands = []
        for n, b in strategies.items():
            if n in NOT_MEMBERS:
                continue
            tr = b.get("trades") or {}
            cands.append({"name": n, "missing": why_not(n, b, genome_status or {}), "n": tr.get("n") or 0,
                          "expectancy": tr.get("expectancy"), "member": n in self.st["weights"]})
        cands.sort(key=lambda c: (not c["member"], len(c["missing"]), -(c["expectancy"] or -1)))
        out["candidates"] = cands
        d, today0 = time.gmtime(now), int(now // 86400)
        ahead = (7 - d.tm_wday) % 7 or 7  # días hasta el próximo lunes
        out["next_review"] = today0 * 86400 if d.tm_wday == 0 and self.st["week"] != time.strftime("%G-%V", d) \
            else (today0 + ahead) * 86400
        return out

    def summary(self) -> dict:
        days = sorted(self.st["returns"], key=int)
        r = [self.st["returns"][d] for d in days]
        eq, peak, dd = 1.0, 1.0, 0.0
        for x in r:
            eq *= 1 + x
            peak = max(peak, eq)
            dd = min(dd, eq / peak - 1)
        half = len(r) // 2
        h1 = math.prod(1 + x for x in r[:half]) - 1 if half else None
        h2 = math.prod(1 + x for x in r[half:]) - 1 if half else None
        sd = math.sqrt(sum((x - sum(r) / len(r)) ** 2 for x in r) / (len(r) - 1)) if len(r) > 1 else 0
        t = (sum(r) / len(r)) / (sd / math.sqrt(len(r))) if sd else None
        crit = [
            {"label": f"≥ {PASS_DAYS} días de serie", "ok": len(r) >= PASS_DAYS, "value": len(r), "fmt": "num"},
            {"label": "Rentabilidad > 0 en todo y en las dos mitades",
             "ok": bool(r) and eq > 1 and (h1 or 0) > 0 and (h2 or 0) > 0, "value": eq - 1},
            {"label": "t ≥ 2 sobre las rentabilidades diarias", "ok": t is not None and t >= 2, "value": t,
             "fmt": "num"},
            {"label": f"Peor caída mejor que {PASS_DD:.0%}", "ok": dd > PASS_DD, "value": dd},
        ]
        return {"weights": self.st["weights"], "days": len(r), "return": eq - 1 if r else None,
                "halves": [h1, h2], "max_drawdown": dd, "t": t, "criteria": crit,
                "passes": all(c["ok"] for c in crit),
                "series": [[int(d) * 86400, x] for d, x in zip(days, r)][-120:]}
