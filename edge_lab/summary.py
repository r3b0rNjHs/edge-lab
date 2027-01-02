"""Resúmenes por Telegram: uno diario (qué ha pasado en 24 h) y uno semanal (más detalle y reglas de éxito)."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .ledger import Ledger
from .reviews import summary_lines as review_lines

LABELS = {
    "night_hour": "🌙 Hora mágica",
    "trend": "📈 Tendencia",
    "breakout": "⚡ Ruptura",
    "market_maker": "🔁 Microtransacciones v1",
    "market_maker_v2": "🔁 Microtransacciones v2",
    "market_maker_v3": "🔁 Microtransacciones v3",
    "market_maker_v4": "🔁 Microtransacciones v4",
    "market_maker_v5": "🔁 Microtransacciones v5",
    "market_maker_v6": "🔁 Microtransacciones v6",
    "market_maker_v7": "🔁 Microtransacciones v7",
    "market_maker_v8": "🔁 Microtransacciones v8",
    "market_maker_v9": "🔁 Microtransacciones v9",
    "market_maker_v10": "🔁 Microtransacciones v10",
    "market_maker_v10_xp": "🔁 Microtransacciones v10 en OKX Europe",
    "market_maker_v11": "🔁 Microtransacciones v11",
    "market_maker_v12": "🔁 Microtransacciones v12",
    "market_maker_v13": "🔁 Microtransacciones v13",
    "market_maker_v14": "🔁 Microtransacciones v14",
    "market_maker_v15": "🔁 Microtransacciones v15",
    "market_maker_v16": "🔁 Microtransacciones v16",
    "market_maker_v17": "🔁 Microtransacciones v17",
    "market_maker_v18": "🔁 Microtransacciones v18",
    "market_maker_v19": "🔁 Microtransacciones v19",
    "market_maker_v20": "🔁 Microtransacciones v20",
    "market_maker_v21": "🔁 Microtransacciones v21",
    "market_maker_v22": "🔁 Microtransacciones v22",
    "market_maker_v23": "🔁 Microtransacciones v23",
    "market_maker_v24": "🔁 Microtransacciones v24",
    "market_maker_v13_hl": "🔁 Microtransacciones v13 en Hyperliquid",
    "market_maker_v16_hl": "🔁 Microtransacciones v16 en Hyperliquid",
    "market_maker_v16_xp": "🔁 Microtransacciones v16 en X-Perps",
    "market_maker_v16_xp6": "🔁 Microtransacciones v16 en X-Perps con 6 monedas",
    "market_maker_v16_xp_lado": "🔁 Microtransacciones v16 en X-Perps con tope por lado",
    "market_maker_v16_xp_btc": "🔁 Microtransacciones v16 en X-Perps con pausa si BTC cae",
    "market_maker_v16_xp_propio": "🔁 Microtransacciones v16 en X-Perps que solo aguanta lo propio",
    "market_maker_v16_xp_corte": "🔁 Microtransacciones v16 en X-Perps con corte al minuto",
    "market_maker_v16_xp_libro": "🔁 Microtransacciones v16 en X-Perps sin entrar con el libro en contra",
    "market_maker_v23_xp": "🔁 Microtransacciones v23 en X-Perps",
    "market_maker_v16_xp_real": "🔁 Microtransacciones v16 en X-Perps (prueba)",
    "market_maker_v16_kr": "🔁 Microtransacciones v16 en Kraken",
    "market_maker_v16_lt": "🔁 Microtransacciones v16 en Lighter",
    "market_maker_v16_spot": "🔁 Microtransacciones v16 en contado",
    "market_maker_v10_kr": "🔁 Microtransacciones v10 en Kraken",
    "market_maker_v10_spot": "🔁 Microtransacciones v10 en contado (OKX Europe)",
    "market_maker_adapt": "🧠 Microtransacciones adaptativa",
    "overnight": "🌃 Deriva nocturna (CME)",
    "world_overnight": "🌏 Deriva nocturna internacional",
    "rsi2": "📉 RSI(2) S&P 500",
    "asia_overnight": "🌏 Deriva nocturna de Asia",
    "ibs": "📊 IBS EE. UU.",
    "ibs_hl": "📊 IBS Nasdaq-100 en Hyperliquid",
    "ibs_hl_ewy": "📊 IBS Corea en Hyperliquid",
    "ibs_hl_intc": "📊 IBS Intel en Hyperliquid",
    "ibs_hl_smh": "📊 IBS semiconductores en Hyperliquid",
    "ibs_hl_soxl": "📊 IBS SOXL en Hyperliquid",
    "ibs_kr_qqq": "📊 IBS Nasdaq-100 en Kraken",
    "ibs_kr_ewy": "📊 IBS Corea en Kraken",
    "ibs_kr_intc": "📊 IBS Intel en Kraken",
    "ibs_kr_soxl": "📊 IBS SOXL en Kraken",
    "ibs_sp_soxl": "📊 IBS SOXL en el contado de OKX Europe",
    "vix_kr_soxl": "😨 VIX alto → SOXL en Kraken",
    "rev_kr_tsla": "↩️ Reversión Tesla en Kraken",
    "ibs_xp_qqq": "📊 IBS Nasdaq-100 en OKX Europe",
    "ibs_xp_soxl": "📊 IBS SOXL en OKX Europe",
    "vix_xp_soxl": "😨 VIX alto → SOXL en OKX Europe",
    "ibs_hl_baba": "📊 IBS Alibaba en Hyperliquid",
    "vix_hl_soxl": "😨 VIX alto → SOXL en Hyperliquid",
    "vix_hl_lite": "😨 VIX alto → Lumentum en Hyperliquid",
    "rev_hl_tsla": "↩️ Reversión Tesla en Hyperliquid",
    "ibs_hl_vol": "📊 IBS Nasdaq-100 en Hyperliquid (solo con nervios)",
    "ibs_hl_ewy_vol": "📊 IBS Corea en Hyperliquid (solo con nervios)",
    "ibs_hl_smh_vol": "📊 IBS semiconductores en Hyperliquid (solo con nervios)",
    "ibs_hl_intc_vol": "📊 IBS Intel en Hyperliquid (solo con nervios)",
    "ibs_hl_soxl_vol": "📊 IBS SOXL en Hyperliquid (solo con nervios)",
    "ibs_hl_baba_vol": "📊 IBS Alibaba en Hyperliquid (solo con nervios)",
    "rev_hl_tsla_vol": "↩️ Reversión Tesla en Hyperliquid (solo con nervios)",
    "funding_extreme": "🔥 Funding extremo",
    "listing_binance": "📣 Listados de Binance",
    "token_unlocks": "🔓 Desbloqueos de tokens",
    "cazar_mechas": "🕯️ Cazar mechas en OKX",
    "cazar_mechas_xp": "🕯️ Cazar mechas en X-Perps",
    "cazar_mechas_hl": "🕯️ Cazar mechas en Hyperliquid",
    "cazar_mechas_xp_real": "🕯️ Cazar mechas en X-Perps (prueba)",
    "cazar_mechas_xp_escalera": "🕯️ Cazar mechas en X-Perps (escalera)",
    "cazar_mechas_xp_apal": "🕯️ Cazar mechas en X-Perps (calma a 3×)",
    "cazar_mechas_xp_5": "🕯️ Cazar mechas en X-Perps (5 % por compra)",
    "btc_caida_60": "📉 Caída de BTC: las que caen de más (60 min)",
    "btc_caida_240": "📉 Caída de BTC: las que caen de más (4 h)",
    "cazar_mechas_xp_freno": "🕯️ Cazar mechas en X-Perps (con freno)",
    "ibs_lt_qqq": "📊 IBS Nasdaq-100 en Lighter",
    "ibs_lt_ewy": "📊 IBS Corea en Lighter",
    "ibs_lt_intc": "📊 IBS Intel en Lighter",
    "ibs_lt_soxl": "📊 IBS SOXL en Lighter",
    "ibs_lt_baba": "📊 IBS Alibaba en Lighter",
    "vix_lt_soxl": "😨 VIX alto → SOXL en Lighter",
    "rev_lt_tsla": "↩️ Reversión Tesla en Lighter",
    "cazar_mechas_lt": "🕯️ Cazar mechas en Lighter",
    "cazar_mechas_lt_apal": "🕯️ Cazar mechas en Lighter (calma a 3×)",
    "lp_wide": "💧 Liquidez ±20 %",
    "lp_hedged": "💧 Liquidez cubierta",
    "grid": "📊 Rejilla",
    "arbitrage": "🔀 Arbitraje",
}
MAX_LEN = 4000  # Telegram admite 4096 caracteres por mensaje


# la misma estrategia en la cuenta regulada del usuario (OKX Europe) y donde nació: ¿se mantiene la ventaja?
TWINS = {"market_maker_v16_lt": "market_maker_v16", "ibs_lt_qqq": "ibs_hl", "ibs_lt_ewy": "ibs_hl_ewy", "ibs_lt_intc": "ibs_hl_intc", "ibs_lt_soxl": "ibs_hl_soxl", "ibs_lt_baba": "ibs_hl_baba", "vix_lt_soxl": "vix_hl_soxl", "rev_lt_tsla": "rev_hl_tsla", "cazar_mechas_lt": "cazar_mechas", "cazar_mechas_lt_apal": "cazar_mechas_xp_apal", "cazar_mechas_xp_real": "cazar_mechas_xp", "cazar_mechas_xp_apal": "cazar_mechas_xp", "cazar_mechas_xp_escalera": "cazar_mechas_xp", "cazar_mechas_xp_5": "cazar_mechas_xp", "cazar_mechas_xp_freno": "cazar_mechas_xp", "cazar_mechas_xp": "cazar_mechas", "cazar_mechas_hl": "cazar_mechas", "ibs_hl_vol": "ibs_hl", "ibs_hl_ewy_vol": "ibs_hl_ewy", "ibs_hl_smh_vol": "ibs_hl_smh", "ibs_hl_intc_vol": "ibs_hl_intc", "ibs_hl_soxl_vol": "ibs_hl_soxl", "ibs_hl_baba_vol": "ibs_hl_baba", "rev_hl_tsla_vol": "rev_hl_tsla", "ibs_sp_soxl": "ibs_hl_soxl", "ibs_kr_qqq": "ibs_hl", "ibs_kr_ewy": "ibs_hl_ewy", "ibs_kr_intc": "ibs_hl_intc", "ibs_kr_soxl": "ibs_hl_soxl", "vix_kr_soxl": "vix_hl_soxl", "rev_kr_tsla": "rev_hl_tsla", "market_maker_v10_xp": "market_maker_v10", "market_maker_v16_xp": "market_maker_v16", "market_maker_v16_xp_real": "market_maker_v16_xp", "market_maker_v16_spot": "market_maker_v16_xp", "market_maker_v16_kr": "market_maker_v16_xp", "ibs_xp_soxl": "ibs_hl_soxl", "vix_xp_soxl": "vix_hl_soxl"}


def twin_lines(state: dict, ledger: Ledger, since: float) -> list[str]:
    S = state.get("strategies") or {}
    out = []
    for xp, base in TWINS.items():
        if xp not in S or base not in S:
            continue
        a, b = S[xp], S[base]
        ta, tb = len(period_trades(ledger, xp, since)), len(period_trades(ledger, base, since))
        where = ("en contado de OKX Europe" if xp.endswith("_spot") else "en Kraken" if xp.endswith("_kr")
                 else "en OKX Europe")
        out.append(f"  {LABELS.get(base, base)}: {_pct(b['return'])} ({tb} op.) · {where} {_pct(a['return'])} ({ta} op.)")
    return (["", "🇪🇺 Los sitios regulados (OKX Europe, Kraken) frente a donde nació cada estrategia (total; operaciones del periodo):"] + out
            if out else [])


def _pct(x: float | None, d: int = 2) -> str:
    return "—" if x is None else f"{x:+.{d}%}"


def _crit_value(c: dict) -> str:
    v = c.get("value")
    if v is None:
        return "—"
    if c.get("fmt") == "num" or not isinstance(v, float) or abs(v) >= 5:
        return str(v)
    return _pct(v, 2 if abs(v) >= 0.001 or v == 0 else 3)


def period_change(ledger: Ledger, name: str, equity_now: float, since: float) -> float | None:
    series = ledger.equity_series(name, since=since)
    if not series or series[0][1] <= 0:
        return None
    return equity_now / series[0][1] - 1


def period_trades(ledger: Ledger, name: str, since: float) -> list[dict]:
    return [t for t in ledger.round_trips(name) if t["status"] == "closed" and (t["exit_ts"] or 0) >= since]


def build_summary(state: dict, ledger: Ledger, now: float, weekly: bool = False,
                  tz: str = "Atlantic/Canary", brain: str | None = None,
                  audit: list[str] | None = None, prs: list[dict] | None = None) -> str:
    days = 7 if weekly else 1
    since = now - days * 86400
    local = datetime.fromtimestamp(now, ZoneInfo(tz))
    head = "📅 Resumen semanal" if weekly else "☀️ Resumen diario"
    period = "últimos 7 días" if weekly else "últimas 24 h"
    lines = [f"{head} · {local:%d/%m/%Y} ({period})", "Papel: 100 $ ficticios por estrategia.", ""]

    rows = []
    genome = [(n, s) for n, s in state.get("strategies", {}).items() if n.startswith("market_maker_g")]
    for name, s in state.get("strategies", {}).items():
        if name.startswith("market_maker_g"):
            continue  # variantes del genoma: una sola línea al final, para no llenar el resumen
        label = LABELS.get(name, name)
        chg = period_change(ledger, name, s["equity"], since)
        trips = period_trades(ledger, name, since)
        crit = s.get("criteria") or []
        ok = sum(1 for c in crit if c.get("ok"))
        line = f"{label}: {s['equity']:.2f} $ ({_pct(s['return'])} total, {_pct(chg)} en el periodo)"
        extra = []
        if trips:
            net = [t["net_ret"] for t in trips if t["net_ret"] is not None]
            wins = sum(1 for r in net if r > 0)
            extra.append(f"{len(trips)} operaciones, {wins} ganadoras")
        if s.get("max_drawdown"):
            extra.append(f"peor caída {_pct(s['max_drawdown'])}")
        if crit:
            extra.append(f"reglas {ok}/{len(crit)}")
        rows.append((s["return"], line, extra, crit))

    if genome:
        best = max(genome, key=lambda x: x[1].get("return") or 0)
        rows.append((-1e9, f"🧬 Genoma: {len(genome)} variantes en papel · mejor {best[0].replace('market_maker_', '')} "
                     f"({_pct(best[1].get('return'))})", ["detalle: python -m edge_lab genoma"], []))
    for _, line, extra, crit in sorted(rows, key=lambda r: -r[0]):
        lines.append(line)
        if extra:
            lines.append("   " + " · ".join(extra))
        if weekly:
            for c in crit:
                lines.append(f"   {'✅' if c.get('ok') else '⏳'} {c['label']}: {_crit_value(c)}")
    # aviso fijado al lanzar la v4: cualquier operación de microtransacciones peor que −6 % se revisa
    big = [(name, t) for name in sorted(state.get("strategies", {})) if name.startswith("market_maker")
           for t in period_trades(ledger, name, since) if (t.get("net_ret") or 0) < -0.06]
    if big:
        lines += ["", "🚨 Operaciones de microtransacciones peores que −6 % (revisar):"]
        for name, t in big[:8]:
            when = datetime.fromtimestamp(t["exit_ts"], ZoneInfo(tz))
            lines.append(f"  {LABELS.get(name, name)} · {t['inst']} · {_pct(t['net_ret'])} · {when:%d/%m %H:%M}")
    lines += twin_lines(state, ledger, since)
    from .team import team_lines
    lines += team_lines(ledger, since, prs)
    if audit:
        lines += ["", *audit]
    if brain:
        lines += ["", brain]
    lines.append("")
    lines += review_lines(now, 30 if weekly else 7, tz)
    lines.append("")

    # salud del laboratorio
    feed = state.get("feed", {})
    age = feed.get("last_message_age")
    live = feed.get("connected") and age is not None and age < 60
    rec = state.get("recorder") or {}
    errors = [e for e in ledger.events(500) if e["level"] == "error" and e["ts"] >= since]
    lines.append(f"Datos: {'en vivo ✅' if live else 'SIN CONEXIÓN ⚠️'} · grabadora {rec.get('days_stored', 0)} días, "
                 f"{rec.get('disk_mb', 0)} MB")
    lat = feed.get("latency_ms")
    if lat:
        lines.append(f"Retraso de los datos de OKX hasta el VPS: {lat['p50']} ms de mediana, {lat['p95']} ms en el 5 % peor")
    if errors:
        lines.append(f"⚠️ {len(errors)} errores en el periodo. Último: {errors[0]['message'][:150]}")
    else:
        lines.append("Sin errores en el periodo.")
    d = state.get("director")
    if d:
        appr = [r for r in d["rows"] if r["status"] == "aprobada"]
        rev = [r for r in d["rows"] if r["status"] in ("revisar", "detenida")]
        lines += ["", f"🧭 Director ({d['capital']:.0f} € reales): " +
                  (", ".join(f"{LABELS.get(r['name'], r['name'])} {r['allocation']:.0f} €" for r in appr if r["allocation"])
                   or "ninguna estrategia aprobada todavía; todo en efectivo")]
        if rev:
            lines.append("  A revisar: " + ", ".join(f"{LABELS.get(r['name'], r['name'])} ({r['why']})" for r in rev))
    news = state.get("news") or {}
    events = [e for e in news.get("upcoming", []) if now - 3600 <= e["event_ts"] <= now + 86400]
    if events:
        lines += ["", "📰 Datos macro de impacto alto en las próximas 24 h (hora local):"]
        for e in events[:8]:
            when = datetime.fromtimestamp(e["event_ts"], ZoneInfo(tz))
            lines.append(f"  {when:%d/%m %H:%M} · {e['country']} · {e['title']}")
    if news:
        lines.append(f"Noticias grabadas: {news.get('last_24h', 0)} en 24 h ({news.get('total', 0)} en total)")
    if weekly:
        lines += ["", "Recuerda: con tan pocos días los resultados son sobre todo azar. Las reglas de éxito "
                      "deciden (40-60 días)."]
    text = "\n".join(lines)
    return text if len(text) <= MAX_LEN else text[: MAX_LEN - 20] + "\n… (recortado)"


def next_run(now: float, hour: int, tz: str = "Atlantic/Canary") -> float:
    """Próxima vez que sean las `hour`:00 en la zona horaria dada (respeta el horario de verano)."""
    zone = ZoneInfo(tz)
    local = datetime.fromtimestamp(now, zone)
    target = datetime(local.year, local.month, local.day, hour, tzinfo=zone)
    if target <= local:
        d = local.date() + timedelta(days=1)
        target = datetime(d.year, d.month, d.day, hour, tzinfo=zone)
    return target.timestamp()
