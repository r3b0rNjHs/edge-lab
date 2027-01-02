"""Calendario único de revisiones: qué toca mirar y cuándo.

Es la fuente que usan el resumen diario de Telegram (lo que toca hoy, lo atrasado y lo de los próximos días)
y el comando `python -m edge_lab calendario`. La tabla «Calendario de revisiones» del ROADMAP debe tener las
mismas fechas (lo comprueba un test). Cuando una revisión se hace, se quita de aquí y se apunta en el ROADMAP;
mientras no se quite, el resumen diario la sigue mostrando como atrasada.
"""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

# (fecha, qué, cómo). Las fechas con «~» en el ROADMAP son aproximadas: aquí se fija un día concreto.
REVIEWS: list[tuple[date, str, str]] = [
    (date(2027, 1, 3), "🟡 Anuncios de Binance: ¿los lee el bot? (revisión del 02-01: el precio en vivo y los archivos sí llegan; los anuncios, "
     "sin confirmar). Mirar «lectura» de listing_binance en state.json: si hay vacías o errores, probar la página desde el VPS (palancas.md, 02-01)",
     "state.json → strategies.listing_binance.lectura"),
    (date(2027, 1, 5), "🔁 Micro y caídas de BTC (idea mm-exposicion-btc, petición del usuario 02-01): paso 2 en el simulador con junio-julio, "
     "cuando termine montar-jj-d (~04-01)", "variantes A (tope de exposición a BTC), B (lote por beta) y C (no comprar con BTC ≤ −2 % en la hora) "
     "frente a la v16 · python research/verificar.py · C solo cuenta en jj, sep y días nuevos (RESULTS §228)"),
    (date(2027, 1, 6), "🧠 Cerebro con la grabadora ampliada (~20 días): la prueba que cuenta de la fase 2 con libro",
     "python research/recorder_coverage.py · python research/brain_build.py grabadora · "
     "python research/brain_train.py --fuente grabadora · python research/mm_entry_book.py (la que cuenta)"),
    (date(2027, 1, 7), "📦 Montar el tramo de enero del simulador, primera parte (24-12 → 05-01) en la cola del VPS (docs/datos.md §6, hueco 1): para calibrar el simulador con el papel",
     "cola.json: bash research/mm_replay/montar.sh ene 2026-12-24 2027-01-05 '' {OUT} 2 · luego mm-sim-calibrar"),
    (date(2027, 1, 9), "🔁 Micro real: repetir la medida de selección adversa con una semana de dinero real (RESULTS §231)",
     "cola: python research/mm_real_seleccion.py {OUT} (con un id nuevo) · comparar real y espejo por moneda y lado · ¿alguna moneda u hora se distingue ya?"),
    (date(2027, 1, 13), "🔁 Microtransacciones v2 (30 días)", "python -m edge_lab analizar market_maker_v2"),
    (date(2027, 1, 14), "🔁 Microtransacciones v2 y v4 frente a las archivadas el 28-12 (v3, v5-v10, adaptativa: su papel sigue "
     "en el registro y en research/archivo) (expectativa fijada: v4 > v6 > v5; "
     "pares con y sin pausa parecidos; v10 = % por operación de la v4 con 2-3× rentabilidad y caídas; "
     "antes/después de la ejecución parcial) + repetir mm_cooldown.py y mm_trend.py",
     "python -m edge_lab comparar · y analizar market_maker_vN"),
    (date(2027, 1, 14), "🧠 Cerebro a la sombra: 4 semanas (regla fijada el 16-12; si no pasa, §7.7: dejar de "
     "invertir tiempo en anticipar las pérdidas de microtransacciones)", "python -m edge_lab cerebro sombra"),
    (date(2027, 1, 15), "💥 Liquidaciones (método fijado en RESULTS)", "python -m edge_lab liquidations"),
    (date(2027, 1, 15), "📰 Noticias: ¿algún tipo de noticia anticipa el precio? (H1-H4 fijadas)", "python research/news_study.py"),
    (date(2027, 1, 15), "🧠 Pieza C: ¿hay ~2.000 operaciones para decidir el modelo de entrada?",
     "research/mm_features.py y research/mm_book.py"),
    (date(2027, 1, 16), "🔁 Micro, gemelas de las flaquezas del real: vistazo a las dos semanas, SIN concluir (la revisión es el 01-02)",
     "python -m edge_lab analizar market_maker_v16_xp_lado, market_maker_v16_xp_btc, market_maker_v16_xp_propio, market_maker_v16_xp_corte y market_maker_v16_xp_libro · comparar cada una con market_maker_v16_xp en los mismos días (capital, peor caída, operaciones, t por días) · cuántas veces actuó su cambio (contadores lado.*, btc.*, taker.mercado)"),
    (date(2027, 1, 16), "🛡️ Opciones de OKX Europe: con los 14 días grabados (opciones-libro-1), ¿qué horquilla real hay y se llenaría "
     "una orden puesta en medio? Si sí, put spreads con órdenes maker a papel (§220, docs/riesgo_ruina.md línea 3)",
     "edge-lab-backup/investigacion/opciones-libro-1 · research/opciones_put_spread.py"),
    (date(2027, 1, 19), "🔁 Microtransacciones v12: la v10 con freno de volatilidad (30 días; regla fijada el 20-12 en "
     "ideas.json, mm-v12-freno)", "python -m edge_lab analizar market_maker_v12 · y comparar con la v10"),
    (date(2027, 1, 22), "🔀 Arbitraje (30 días desde el 2.º reinicio, 23-12, con el control de retraso de los datos)",
     "python -m edge_lab analizar arbitrage"),
    (date(2027, 1, 23), "🔁 Microtransacciones v13: la v10 con spread según la volatilidad (30 días; regla fijada el 24-12 "
     "en ideas.json, mm-v13-papel)", "python -m edge_lab analizar market_maker_v13 · y comparar con la v10"),
    (date(2027, 1, 23), "🔁 Microtransacciones v13 en Hyperliquid (30 días; misma regla que la v13, mm-v13-papel, y "
     "mm-hyperliquid)", "python -m edge_lab analizar market_maker_v13_hl · y comparar con la v13 · con funding: python research/mm_hl_funding.py COPIA.sqlite"),
    (date(2027, 1, 23), "🌙 Hora mágica (40 días)", "python -m edge_lab analizar night_hour"),
    (date(2027, 1, 25), "🧠 Cerebro replanteado con datos en vivo: ¿se ven antes las moneda-horas malas de las v16? (regla fijada el "
     "30-12 en ideas.json, cerebro-hora-vivo; solo si hay ≥ 30 malas)", "research/cerebro_peligro.py (ampliarlo con la regla fijada)"),
    (date(2027, 1, 26), "🔁 Microtransacciones v14: la v13 aguantando hasta 24 h con stop al 20 % (30 días; regla fijada el "
     "26-12 en ideas.json, mm-v14-papel)", "python -m edge_lab analizar market_maker_v14 · y comparar con la v13"),
    (date(2027, 1, 27), "🔁 Microtransacciones v15 y v16: la v14 con tope de 1/3 por moneda; la v16, además, aparcando el golpe hasta 7 días "
     "(30 días; reglas fijadas el 26-12 en ideas.json, mm-v15-papel y mm-v16-papel)",
     "python -m edge_lab analizar market_maker_v15 / market_maker_v16 · y comparar con la v14 (t por días, caída máxima, capital)"),
    (date(2027, 1, 28), "📦 Montar el tramo de enero del simulador, segunda parte (hasta el 25-01) en la cola del VPS (docs/datos.md §6, hueco 1): las pruebas de verdad de mm-spread-estable, mm-aparcar, mm-liq-previa y mm-v16-spread-16",
     "cola.json: bash research/mm_replay/montar.sh ene 2026-12-24 2027-01-25 '' {OUT} 2 (lo de la primera parte no se repite) · luego cada prueba con su regla fijada"),
    (date(2027, 1, 28), "🔁 Microtransacciones v17: la v16 con lote doble cuando Binance ya se ha ido en contra (30 días desde el despliegue; "
     "regla mm-v17-papel)", "python -m edge_lab analizar market_maker_v17 · y comparar con la v16 en los mismos días (t por días, capital, contador gap_doubled_secs)"),
    (date(2027, 1, 28), "🔁 Microtransacciones v20 y v21: las dos puertas juntas y la puerta más exigente (30 días desde el despliegue; reglas mm-puerta-y-vpin y mm-puerta-umbral-2)",
     "python -m edge_lab analizar market_maker_v20 · market_maker_v21 · y comparar con la v16 y la v18 en los mismos días (t por días, caída, capital)"),
    (date(2027, 1, 28), "🔁 Microtransacciones v22: la v16 con spread ≥ 0,10 % (30 días desde el despliegue; regla mm-v16-spread-10, empate en el simulador, RESULTS §155)",
     "python -m edge_lab analizar market_maker_v22 · y comparar con la v16 en los mismos días (t por días, caída, capital)"),
    (date(2027, 1, 28), "🔁 Microtransacciones v16 en Hyperliquid (30 días desde el despliegue; regla mm-v16-hl)",
     "python -m edge_lab analizar market_maker_v16_hl · y comparar con la v13 de Hyperliquid en los mismos días (t por días, caída, capital) · con funding: python research/mm_hl_funding.py COPIA.sqlite"),
    (date(2027, 1, 28), "🔁 Microtransacciones v19: la v16 con el VPIN rápido (30 días desde el despliegue; regla mm-v19-papel)",
     "python -m edge_lab analizar market_maker_v19 · y comparar con la v16 en los mismos días (t por días, caída, capital, contadores vpin_block_secs)"),
    (date(2027, 1, 28), "🔁 Microtransacciones v18: la v16 con la puerta de desplomes (30 días desde el despliegue; regla mm-v18-puerta-desplomes)",
     "python -m edge_lab analizar market_maker_v18 · y comparar con la v16 en los mismos días (t por días, caída, capital, contadores crash_block_secs)"),
    (date(2027, 1, 29), "🔁 Microtransacciones v23: la v16 con seguro contra desplomes (30 días desde el despliegue; regla mm-cortar-largos-sacudon, empate en el simulador, RESULTS §159-§160)",
     "python -m edge_lab analizar market_maker_v23 y market_maker_v23_xp (en X-Perps desde el 01-01, donde opera el real: la que cuenta si la de OKX global apenas operó; comparar con la v16_xp en los mismos días) · comparar con la v16 en los mismos días y contar cuántas veces saltó el seguro (counters seguro.saltos, taker.sacudon) y si las monedas volvieron; contar los días de caída general (BTC −1 % en 5 min) desde el 01-12 y, con ≥ 10, repetir §167 (seguro-caida-general)"),
    (date(2027, 1, 29), "🔁 Microtransacciones v24: la v16 con umbral de spread por moneda (30 días desde el despliegue; regla mm-escaner-por-moneda, empate a favor de la fiabilidad en el simulador, RESULTS §169)",
     "python -m edge_lab analizar market_maker_v24 · comparar con la v16 en los mismos días (t por días, caída, capital) y contar cuántas monedas llegaron a 10 pb (kv market_maker_v24.hist)"),
    (date(2027, 1, 29), "🔁 Microtransacciones v16 en Kraken y en contado (30 días desde el despliegue; decisión del usuario 30-12)",
     "python -m edge_lab analizar market_maker_v16_kr / market_maker_v16_spot · comparar con la v16 en X-Perps y con la de OKX en los mismos días (t por días, peor día, caída, capital, operaciones por día) · en contado, cuánto se va en comisiones (la v10 de contado pagó 18 $ de sus 20 $ de pérdida)"),
    (date(2027, 1, 30), "🔁 Microtransacciones v16 en X-Perps (30 días desde el despliegue; regla mm-v16-xperps)",
     "python -m edge_lab analizar market_maker_v16_xp · y comparar con la v16 de OKX en los mismos días (t por días, peor día, caída, capital, operaciones por día) · diferencia de precio con el perpetuo global (mm-precio-separado)"),
    (date(2027, 1, 31), "🔁 Microtransacciones v16 en X-Perps con 6 monedas (30 días; regla mm-xp-6-monedas, petición del usuario 1-1-2027)",
     "python -m edge_lab analizar market_maker_v16_xp6 · comparar con market_maker_v16_xp en los mismos días (t por días, peor día, caída, capital, operaciones por día) · cuántas monedas tuvo activas de media y cuánto apartaría en OKX con sus órdenes puestas"),
    (date(2027, 2, 1), "🔁 Micro, gemelas de las flaquezas del real: tope por lado, pausa si BTC cae, aguantar solo lo propio, corte al minuto y libro en contra (30 días; reglas mm-xp-tope-lado, mm-xp-pausa-btc, mm-xp-aguantar-propio, mm-xp-corte-minuto y mm-entrada-libro, petición del usuario 2-1-2027)",
     "python -m edge_lab analizar market_maker_v16_xp_lado, market_maker_v16_xp_btc, market_maker_v16_xp_propio, market_maker_v16_xp_corte y market_maker_v16_xp_libro · comparar cada una con market_maker_v16_xp en los mismos días (capital, peor caída, operaciones, t por días) · cuántas veces actuó su cambio (contadores lado.*, btc.*, taker.mercado)"),
    (date(2027, 2, 12), "⚡ Ruptura, 💧 liquidez ±20 % y cubierta, 📊 rejilla (60 días)",
     "python -m edge_lab analizar breakout / lp_wide / lp_hedged / grid"),
    (date(2027, 2, 15), "⏱️ Latencia de los avisos de Upbit: ¿≥ 30 avisos medidos? ¿Mediana ≤ 60 s y 70 % ≤ 90 s con "
     "< 5 % de 429? (regla upbit-avisos-segundos)", "kv upbit.latency · edge_lab.upbit_watch.stats"),
    (date(2027, 2, 17), "🔥 Funding extremo (~100 sucesos; regla de RESULTS §32 sin tocar)",
     "python -m edge_lab analizar funding_extreme"),
    (date(2027, 2, 17), "🔓 Desbloqueos de tokens (≥ 40 sucesos; regla de ideas.json sin tocar)",
     "python -m edge_lab analizar token_unlocks"),
    (date(2027, 3, 1), "🇪🇺 Ronda 6: ¿TTWO (Bollinger y RSI(2)) y NOW (VIX alto) ya tienen ≥ 60 días de X-Perp para la "
     "réplica? (RESULTS §45). Y repasar los mercados nuevos de Hyperliquid para el escáner (ibs-more-hl)",
     "python -m research.xperp_check"),
    (date(2027, 3, 10), "🌃🌏 Derivas nocturnas CME, internacional y Asia (60 noches)",
     "python -m edge_lab analizar overnight / world_overnight / asia_overnight"),
    (date(2027, 3, 15), "🇰🇷 Corto 24 h tras un alta en Corea: repetir §64 con las altas grabadas hacia delante "
     "(korea.new_markets, ≥ 30 casos; regla upbit-alta-corto-24h sin tocar) y mirar s010 en el torneo",
     "python research/bithumb_altas.py (RESULTS §64)"),
    (date(2027, 3, 15), "🌐 Radar de Hyperliquid: repetir el funding con más meses", "RESULTS §18"),
    (date(2027, 3, 16), "🔬 Investigador diario: ¿alguna versión propuesta por él gana en papel a la versión de la que "
     "salió? Si no, revisar el diseño", "docs/investigador/diario/ · python -m edge_lab ideas · comparar"),
    (date(2027, 3, 31), "📉 Caída de BTC, comprar las que caen de más (btc_caida_60 y _240): vistazo (~15 sucesos); el veredicto, con 30 sucesos con compra (regla de btc-caida-minutos en ideas.json)",
     "python -m edge_lab analizar btc_caida_60 / btc_caida_240 (RESULTS §236)"),
    (date(2027, 3, 31), "🕯️ Cazar mechas en papel: OKX, X-Perps y Hyperliquid (~100 llenados; §206; ¿el papel da lo de la prueba y se llena igual en los tres sitios?; y la de calma a 3× (§212): ¿liquida y gana como en la prueba?)",
     "python -m edge_lab analizar cazar_mechas / cazar_mechas_xp / cazar_mechas_hl / cazar_mechas_xp_apal"),
    (date(2027, 4, 15), "📊 IBS EE. UU., IBS Nasdaq-100 y Corea en Hyperliquid (30 operaciones; antes si llegan)",
     "python -m edge_lab analizar ibs / ibs_hl / ibs_hl_ewy"),
    (date(2027, 4, 15), "🇪🇺 IBS Nasdaq-100 en OKX Europe frente a Hyperliquid (30 operaciones; ideas.json, ibs-xperps)",
     "python -m edge_lab analizar ibs_xp_qqq / ibs_hl"),
    (date(2027, 4, 15), "🇪🇺 IBS Nasdaq-100 y Corea en Kraken frente a Hyperliquid (30 operaciones; ideas.json, ibs-kraken)",
     "python -m edge_lab analizar ibs_kr_qqq / ibs_kr_ewy"),
    (date(2027, 4, 15), "🆓 Lighter (comisión 0) frente a Hyperliquid y OKX: las de acciones (30 operaciones), cazar mechas "
     "(~70 llenados) y la micro v16; ¿se llena y gana igual sin comisiones? (idea lighter-coste-cero, §213)",
     "python -m edge_lab analizar ibs_lt_qqq / ibs_hl · python -m edge_lab analizar cazar_mechas_lt / cazar_mechas · python -m edge_lab analizar market_maker_v16_lt / market_maker_v16"),
    (date(2027, 5, 17), "🪙 Acciones tokenizadas el fin de semana: repetir con ~20 fines de semana nuevos (misma regla; RESULTS §62 y §68)",
     "python research/tokens_finde.py · python research/tokens_cripto.py"),
    (date(2027, 6, 17), "📊 IBS semiconductores en Hyperliquid (30 operaciones)", "python -m edge_lab analizar ibs_hl_smh"),
    (date(2027, 6, 17), "📣 Listados de Binance: mirada intermedia (sin decidir; ~15-20 sucesos)",
     "python -m edge_lab analizar listing_binance"),
    (date(2027, 9, 15), "📊 IBS Intel en Hyperliquid (20 operaciones)", "python -m edge_lab analizar ibs_hl_intc"),
    (date(2027, 9, 15), "🇪🇺 IBS Intel en Kraken frente a Hyperliquid (20 operaciones; ideas.json, ibs-kraken)",
     "python -m edge_lab analizar ibs_kr_intc / ibs_hl_intc"),
    (date(2027, 9, 17), "📊 IBS SOXL y Alibaba en Hyperliquid (20 y 12 operaciones)", "python -m edge_lab analizar ibs_hl_soxl / ibs_hl_baba"),
    (date(2027, 9, 17), "🇪🇺 IBS SOXL en OKX Europe frente a Hyperliquid (20 operaciones; ideas.json, ibs-xperps)",
     "python -m edge_lab analizar ibs_xp_soxl / ibs_hl_soxl"),
    (date(2027, 9, 17), "🇪🇺 IBS SOXL en Kraken frente a Hyperliquid (20 operaciones; ideas.json, ibs-kraken)",
     "python -m edge_lab analizar ibs_kr_soxl / ibs_hl_soxl"),
    (date(2027, 9, 17), "🇪🇺 IBS SOXL en el contado de OKX Europe frente a Hyperliquid (20 operaciones; ideas.json, ibs-contado-okx)",
     "python -m edge_lab analizar ibs_sp_soxl / ibs_hl_soxl"),
    (date(2027, 10, 15), "↩️ Reversión Tesla en Hyperliquid (12 operaciones)", "python -m edge_lab analizar rev_hl_tsla"),
    (date(2027, 10, 15), "🇪🇺 Reversión Tesla en Kraken frente a Hyperliquid (12 operaciones; ideas.json, ibs-kraken)",
     "python -m edge_lab analizar rev_kr_tsla / rev_hl_tsla"),
    (date(2027, 10, 17), "😨 VIX alto → SOXL en Hyperliquid (12 operaciones)", "python -m edge_lab analizar vix_hl_soxl"),
    (date(2027, 10, 17), "😨 VIX alto → SOXL en OKX Europe frente a Hyperliquid (12 operaciones; RESULTS §45)",
     "python -m edge_lab analizar vix_xp_soxl / vix_hl_soxl"),
    (date(2027, 10, 17), "🇪🇺 VIX alto → SOXL en Kraken frente a Hyperliquid (12 operaciones; ideas.json, ibs-kraken)",
     "python -m edge_lab analizar vix_kr_soxl / vix_hl_soxl"),
    (date(2027, 12, 15), "📉 RSI(2) S&P 500 (10 operaciones)", "python -m edge_lab analizar rsi2"),
    (date(2027, 12, 17), "📣 Listados de Binance (≥ 40 sucesos; regla de ideas.json sin tocar)",
     "python -m edge_lab analizar listing_binance"),
    (date(2027, 12, 31), "🌪️ Las 7 de acciones con filtro de nervios frente a las originales (§200; un año de papel)",
     "python -m edge_lab analizar ibs_hl_vol / ibs_hl (y las otras 6 _vol)"),
    (date(2028, 5, 17), "😨 VIX alto → Lumentum en Hyperliquid (10 operaciones)", "python -m edge_lab analizar vix_hl_lite"),
]


def today(now: float, tz: str = "Atlantic/Canary") -> date:
    return datetime.fromtimestamp(now, ZoneInfo(tz)).date()


def split(now: float, ahead_days: int = 7, tz: str = "Atlantic/Canary"):
    """Devuelve (atrasadas, hoy, próximas en `ahead_days` días)."""
    d = today(now, tz)
    late = [r for r in REVIEWS if r[0] < d]
    due = [r for r in REVIEWS if r[0] == d]
    soon = [r for r in REVIEWS if 0 < (r[0] - d).days <= ahead_days]
    return late, due, soon


def summary_lines(now: float, ahead_days: int = 7, tz: str = "Atlantic/Canary") -> list[str]:
    late, due, soon = split(now, ahead_days, tz)
    if not (late or due or soon):
        nxt = next((r for r in REVIEWS if r[0] > today(now, tz)), None)
        return [f"🗓️ Próxima revisión: {nxt[0]:%d/%m/%Y} · {nxt[1]}"] if nxt else []
    out = ["🗓️ Calendario de revisiones:"]
    out += [f"  ⏰ ATRASADA ({r[0]:%d/%m}) · {r[1]}" for r in late]
    out += [f"  📌 HOY · {r[1]}" for r in due]
    out += [f"  {r[0]:%d/%m} · {r[1]}" for r in soon]
    return out


def table(now: float, tz: str = "Atlantic/Canary") -> str:
    d = today(now, tz)
    rows = []
    for when, what, how in REVIEWS:
        mark = "⏰" if when < d else ("📌" if when == d else "  ")
        rows.append(f"{mark} {when:%d/%m/%Y} · {what}\n      {how}")
    return "\n".join(rows)
