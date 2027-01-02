"""Desde cuándo existe cada estrategia y qué cambios importantes ha tenido (para saber qué datos son comparables).

Fechas en UTC, del código (commit). En el VPS una estrategia empieza a contar cuando se despliega: el informe
`python -m edge_lab analizar <estrategia>` muestra las dos (creada en el código y primer dato real en el registro).
Regla: toda estrategia nueva y todo cambio que afecte a sus resultados se apunta aquí (un test lo exige para las
estrategias). Al comparar periodos, no mezclar datos de antes y después de un cambio sin decirlo.
"""

from __future__ import annotations

from datetime import datetime, timezone

CREATED: dict[str, tuple[str, str]] = {
    # nombre: (creada, qué es / commit)
    "night_hour": ("2026-12-14 10:37", "v1 del laboratorio (2b794d2)"),
    "trend": ("2026-12-14 10:37", "v1 del laboratorio (2b794d2)"),
    "breakout": ("2026-12-14 11:37", "da6ebde"),
    "market_maker": ("2026-12-14 11:37", "Microtransacciones v1 (da6ebde); detenida por su freno el 14-12"),
    "lp_wide": ("2026-12-14 12:05", "01cf4ea"),
    "lp_hedged": ("2026-12-14 12:05", "01cf4ea"),
    "grid": ("2026-12-14 12:48", "702b1e8"),
    "arbitrage": ("2026-12-14 12:48", "702b1e8; medición reiniciada el 15-12 12:37"),
    "market_maker_v2": ("2026-12-14 15:29", "escáner de spreads y cierre fijo (e0cc7ec)"),
    "overnight": ("2026-12-14 15:49", "af7031a"),
    "world_overnight": ("2026-12-14 17:10", "85dc22d"),
    "rsi2": ("2026-12-14 17:10", "85dc22d"),
    "ibs": ("2026-12-14 17:27", "c17ef1a"),
    "asia_overnight": ("2026-12-14 17:27", "c17ef1a"),
    "ibs_hl": ("2026-12-14 17:36", "7697b47"),
    "ibs_hl_ewy": ("2026-12-14 17:52", "9caab46"),
    "ibs_hl_intc": ("2026-12-14 22:39", "5ada331"),
    "rev_hl_tsla": ("2026-12-14 22:39", "5ada331"),
    "ibs_hl_smh": ("2026-12-17 22:30", "IBS < 0,3 en xyz:SMH (RESULTS §40)"),
    "ibs_hl_soxl": ("2026-12-17 23:30", "ronda 4 del escáner (RESULTS §41)"),
    "ibs_kr_qqq": ("2026-12-21 00:00", "palanca 4b: gemelo en Kraken de su versión de Hyperliquid (ideas.json, ibs-kraken)"),
    "ibs_kr_ewy": ("2026-12-21 00:00", "palanca 4b: gemelo en Kraken de su versión de Hyperliquid (ideas.json, ibs-kraken)"),
    "ibs_kr_intc": ("2026-12-21 00:00", "palanca 4b: gemelo en Kraken de su versión de Hyperliquid (ideas.json, ibs-kraken)"),
    "ibs_sp_soxl": ("2026-12-21 17:00", "gemelo en el contado tokenizado de OKX Europe (XSOXL) de ibs_hl_soxl (ideas.json, ibs-contado-okx; RESULTS §59)"),
    "ibs_kr_soxl": ("2026-12-21 00:00", "palanca 4b: gemelo en Kraken de su versión de Hyperliquid (ideas.json, ibs-kraken)"),
    "vix_kr_soxl": ("2026-12-21 00:00", "palanca 4b: gemelo en Kraken de su versión de Hyperliquid (ideas.json, ibs-kraken)"),
    "rev_kr_tsla": ("2026-12-21 00:00", "palanca 4b: gemelo en Kraken de su versión de Hyperliquid (ideas.json, ibs-kraken)"),
    "ibs_xp_qqq": ("2026-12-18 12:00", "palanca 1d: IBS QQQ en la X-Perp de OKX Europe (ideas.json, ibs-xperps)"),
    "ibs_xp_soxl": ("2026-12-18 12:00", "palanca 1d: IBS SOXL en la X-Perp de OKX Europe (ideas.json, ibs-xperps)"),
    "vix_xp_soxl": ("2026-12-18 12:00", "ronda 6 del escáner (RESULTS §45): VIX alto → SOXL en la X-Perp de OKX Europe"),
    "ibs_hl_baba": ("2026-12-17 23:30", "ronda 4 del escáner (RESULTS §41)"),
    "vix_hl_soxl": ("2026-12-17 23:30", "ronda 4 del escáner (RESULTS §41)"),
    "vix_hl_lite": ("2026-12-17 23:30", "ronda 4 del escáner (RESULTS §41)"),
    "market_maker_v3": ("2026-12-15 12:20", "v2 con stop 3 % y 30 min (f80b920)"),
    "market_maker_v4": ("2026-12-15 17:48", "empate a los 30 min, 4 h, stop de catástrofe 10 % (0eeb6a6)"),
    "market_maker_adapt": ("2026-12-15 17:58", "elige versión por moneda y se frena sola (a9feac6)"),
    "market_maker_v5": ("2026-12-15 18:20", "v4 cerrando al primer negativo (d105031)"),
    "market_maker_v6": ("2026-12-15 18:20", "v4 con stop 0,2 % (d105031)"),
    "market_maker_v7": ("2026-12-15 18:35", "v4 sin pausa tras pérdidas (f6379a7)"),
    "market_maker_v8": ("2026-12-15 18:35", "v5 sin pausa tras pérdidas (f6379a7)"),
    "market_maker_v9": ("2026-12-15 18:35", "v6 sin pausa tras pérdidas (f6379a7)"),
    "funding_extreme": ("2026-12-17 14:00", "prueba hacia delante de funding-extremo, RESULTS §32"),
    "listing_binance": ("2026-12-17 18:00", "prueba hacia delante de listado-binance-devolucion, RESULTS §33"),
    "token_unlocks": ("2026-12-17 21:00", "prueba hacia delante de desbloqueos, RESULTS §34"),
    "market_maker_v10": ("2026-12-16 12:00", "v4 con todo el capital repartido (e6e8a20)"),
    "market_maker_v10_xp": ("2026-12-18 22:00", "gemelo de la v10 en las X-Perps de OKX Europe (idea mm-v10-xperps)"),
    "market_maker_v10_kr": ("2026-12-19 01:00", "gemelo de la v10 en los perpetuos de Kraken (idea mm-v10-kraken)"),
    "market_maker_v12": ("2026-12-20 22:00", "v10 con freno de volatilidad: 3 % en 30 min (idea mm-v12-freno, RESULTS §55)"),
    "market_maker_v13": ("2026-12-24 12:00", "v10 con spread ≥ 12 pb + 2·σ de 60 s (idea mm-sim-historia, RESULTS §98-§99)"),
    "market_maker_v14": ("2026-12-26 12:00", "la v13 aguantando hasta 24 h con stop al 20 % (idea mm-esperar-empate, RESULTS §115-§121; decisión del usuario)"),
    "market_maker_v15": ("2026-12-27 00:00", "la v14 con tope de 1/3 del capital por moneda (idea mm-tope-tamano, RESULTS §133-§134; decisión del usuario)"),
    "market_maker_v20": ("2026-12-28 05:00", "la v16 con las dos puertas a la vez (desplomes de la v18 y VPIN rápido de la v19; manda el mayor peligro); RESULTS §151, empate a favor de la fiabilidad; empieza al desplegar"),
    "market_maker_v24": ("2026-12-29 18:00", "la v16 con umbral por moneda: ≥ 5 operaciones en 7 días sin pérdida ni > 1 h → 10 pb; el resto 12 pb (idea mm-escaner-por-moneda, RESULTS §169: empate a favor de la fiabilidad); empieza al desplegar"),
    "market_maker_v23": ("2026-12-29 12:00", "la v16 con seguro: comprada y −5 % en 60 s → cierre a los 300 s (idea mm-cortar-largos-sacudon, RESULTS §159-§160: empate); empieza al desplegar"),
    "market_maker_v22": ("2026-12-28 21:00", "la v16 con spread ≥ 10 pb y su propio escáner (idea mm-v16-spread-10, RESULTS §155: empate en el simulador); empieza al desplegar"),
    "market_maker_v21": ("2026-12-28 05:00", "la v18 con la puerta de desplomes el doble de exigente (bloquea con peligro ≥ 2); RESULTS §151, gana a la v18 en el simulador; empieza al desplegar"),
    "market_maker_v19": ("2026-12-28 03:00", "la v16 con el VPIN rápido (idea mm-vpin, RESULTS §150): paquetes de volumen = volumen de 24 h / 1000, ventana de 50 paquetes, umbral = p95 propio de cada moneda en ~24 h; no pone la orden del lado contra el que va el flujo; cotiza como la v16 hasta juntar 12 h de una moneda; empate en el simulador (un golpe esquivado), a papel por decisión del usuario; empieza al desplegar"),
    "market_maker_v18": ("2026-12-28 01:00", "la v16 con la puerta de desplomes (modelo de §149 entrenado con los cinco tramos, variables en brain/features.py): no pone la compra si ve venir una caída ≥ 5 % en el próximo minuto, ni la venta si ve venir una subida; empate a favor de la fiabilidad en el simulador, a papel por decisión del usuario; empieza al desplegar"),
    "market_maker_v17": ("2026-12-27 22:00", "la v16 con lote doble cuando Binance ya se ha ido ≥ 10 pb en contra en 10 s (mm-gap-lote-doble, RESULTS §148: empate en el simulador; a papel por decisión del usuario, «los empates a papel»); empieza al desplegar"),
    "market_maker_v16": ("2026-12-27 00:00", "la v15 aparcando el golpe hasta 7 días con stop al 40 % (idea mm-aparcar, RESULTS §135; decisión del usuario)"),
    "market_maker_v16_lt": ("2027-01-01 00:00", "la v16 en los perpetuos de Lighter, comisión 0, latencia de órdenes 0,41 s (300 ms de la cuenta estándar), funding estimado de Lighter, escáner ≥ 0,5 M$/día (petición del usuario 31-12, §213)"),
    "market_maker_v16_kr": ("2026-12-30 15:00", "la v16 en los perpetuos de Kraken, 0,02/0,05 %, escáner ≥ 0,5 M$/día (decisión del usuario; sustituye a la v10 de Kraken)"),
    "market_maker_v16_spot": ("2026-12-30 15:00", "la v16 en el contado de OKX Europe, solo compra para abrir, 0,08/0,10 % (decisión del usuario; sustituye a la v10 de contado)"),
    "market_maker_v16_xp_real": ("2026-12-30 14:00", "la v16_xp con órdenes de verdad en OKX Europe (edge_lab/mm_real.py): modo de prueba (demo) desde el 30-12 12:15; del mismo tamaño que la de papel (100 $) desde el despliegue siguiente (decisión del usuario)"),
    "market_maker_v23_xp": ("2027-01-01 22:00", "la v23 (v16 con seguro contra desplomes) en las X-Perps, donde opera el real; idea mm-v23-xp, petición del usuario: en OKX global la v23 casi no opera (sin monedas que cumplan la regla)"),
    "market_maker_v16_xp6": ("2027-01-01 16:00", "la v16_xp con hasta 6 monedas a la vez (lote = capital entre las activas, tope 1/3); idea mm-xp-6-monedas, petición del usuario"),
    "market_maker_v16_xp_lado": ("2027-01-02 08:45", "la v16_xp con tope por lado: nunca más de la mitad del capital en compras (o en ventas) a la vez; idea mm-xp-tope-lado, gemela de las flaquezas del real (petición del usuario)"),
    "market_maker_v16_xp_btc": ("2027-01-02 08:45", "la v16_xp con pausa si BTC cae: sin comprar mientras BTC baje ≥ 2 % en la última hora; idea mm-xp-pausa-btc, gemela de las flaquezas del real (petición del usuario)"),
    "market_maker_v16_xp_propio": ("2027-01-02 08:45", "la v16_xp que solo aguanta lo propio: cierra si la caída viene sobre todo de BTC; aguanta si es de la moneda; idea mm-xp-aguantar-propio, gemela de las flaquezas del real (petición del usuario)"),
    "market_maker_v16_xp_corte": ("2027-01-02 10:45", "la v16_xp con corte al minuto (cierra a mercado si a los 60 s va 25 pb o más en contra); idea mm-xp-corte-minuto, petición del usuario"),
    "market_maker_v16_xp_libro": ("2027-01-02 10:45", "la v16_xp sin orden de compra (venta) si el primer nivel del libro tiene un desequilibrio ≤ −0,945 (≥ +0,945); idea mm-entrada-libro, RESULTS §233"),
    "market_maker_v16_xp": ("2026-12-29 23:30", "la v16 en las X-Perps de OKX Europe, 0,02/0,05 %, escáner ≥ 0,5 M$/día (idea mm-v16-xperps, decisión del usuario)"),
    "market_maker_v16_hl": ("2026-12-28 16:00", "la v16 en los perpetuos de Hyperliquid, 0,015/0,045 % (idea mm-v16-hl, decisión del usuario)"),
    "market_maker_v13_hl": ("2026-12-24 13:00", "la v13 en los perpetuos de Hyperliquid, 0,015/0,045 % (ideas mm-hyperliquid, mm-v13-papel)"),
    "market_maker_v11": ("2026-12-19 00:00", "v10 con spread ≥ 0,10 % (idea mm-v11-spread-10)"),
    "market_maker_v10_spot": ("2026-12-19 00:00", "gemelo de la v10 en el contado de OKX Europe; comisiones prudentes 0,10/0,15 % hasta confirmarlas (idea mm-v10-spot-eea)"),
    "ibs_hl_vol": ("2026-12-31 18:00", "gemela de ibs_hl con el filtro de nervios: solo compra si la volatilidad de 20 días supera su mediana del año (RESULTS §200; decisión del usuario 31-12)"),
    "ibs_hl_ewy_vol": ("2026-12-31 18:00", "gemela de ibs_hl_ewy con el filtro de nervios: solo compra si la volatilidad de 20 días supera su mediana del año (RESULTS §200; decisión del usuario 31-12)"),
    "ibs_hl_smh_vol": ("2026-12-31 18:00", "gemela de ibs_hl_smh con el filtro de nervios: solo compra si la volatilidad de 20 días supera su mediana del año (RESULTS §200; decisión del usuario 31-12)"),
    "ibs_hl_intc_vol": ("2026-12-31 18:00", "gemela de ibs_hl_intc con el filtro de nervios: solo compra si la volatilidad de 20 días supera su mediana del año (RESULTS §200; decisión del usuario 31-12)"),
    "ibs_hl_soxl_vol": ("2026-12-31 18:00", "gemela de ibs_hl_soxl con el filtro de nervios: solo compra si la volatilidad de 20 días supera su mediana del año (RESULTS §200; decisión del usuario 31-12)"),
    "ibs_hl_baba_vol": ("2026-12-31 18:00", "gemela de ibs_hl_baba con el filtro de nervios: solo compra si la volatilidad de 20 días supera su mediana del año (RESULTS §200; decisión del usuario 31-12)"),
    "rev_hl_tsla_vol": ("2026-12-31 18:00", "gemela de rev_hl_tsla con el filtro de nervios: solo compra si la volatilidad de 20 días supera su mediana del año (RESULTS §200; decisión del usuario 31-12)"),
    "cazar_mechas": ("2026-12-31 20:00", "cazar mechas: compra a −3 % del minuto anterior en monedas grandes, venta a 60 min (RESULTS §205-206; decisión del usuario 31-12)"),
    "cazar_mechas_xp": ("2026-12-31 20:00", "cazar mechas: compra a −3 % del minuto anterior en monedas grandes, venta a 60 min (RESULTS §205-206; decisión del usuario 31-12)"),
    "cazar_mechas_hl": ("2026-12-31 20:00", "cazar mechas: compra a −3 % del minuto anterior en monedas grandes, venta a 60 min (RESULTS §205-206; decisión del usuario 31-12)"),
    "cazar_mechas_xp_espejo": ("2027-01-01 02:30", "espejo en papel de cazar mechas con dinero real: mismo capital (50 $) y regla, para comparar papel y real (petición del usuario 1-1-2027)"),
    "market_maker_v16_xp_espejo": ("2027-01-01 02:30", "espejo en papel de la v16_xp con dinero real: mismo capital (50 $), escáner y regla, para comparar papel y real (petición del usuario 1-1-2027)"),
    "cazar_mechas_xp_5": ("2026-12-31 21:30", "variante de tamaño de cazar_mechas_xp para elegir el del dinero real (RESULTS §206 y §208; petición del usuario 31-12)"),
    "cazar_mechas_xp_freno": ("2026-12-31 21:30", "variante de tamaño de cazar_mechas_xp para elegir el del dinero real (RESULTS §206 y §208; petición del usuario 31-12)"),
    "cazar_mechas_xp_apal": ("2027-01-01 00:00", "cazar_mechas_xp con margen del 50 %, 3× solo en calma y trinquete (RESULTS §212; petición del usuario 31-12)"),
    "ibs_lt_qqq": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de ibs_hl: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "ibs_lt_ewy": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de ibs_hl_ewy: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "ibs_lt_intc": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de ibs_hl_intc: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "ibs_lt_soxl": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de ibs_hl_soxl: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "ibs_lt_baba": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de ibs_hl_baba: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "vix_lt_soxl": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de vix_hl_soxl: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "rev_lt_tsla": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de rev_hl_tsla: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "btc_caida_60": ("2027-01-02 12:45", "caída de BTC (≥ 1,5 % en 15 min): comprar las 19 de cazar mechas que caen ≥ 1 % más que su beta, venta a 60 min (RESULTS §236; usuario 02-01-2027: «Ponerla en papel»)"),
    "btc_caida_240": ("2027-01-02 12:45", "la misma compra de btc_caida_60, venta a las 4 h (RESULTS §236)"),
    "cazar_mechas_lt": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de cazar_mechas: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "cazar_mechas_lt_apal": ("2027-01-01 00:00", "gemela en Lighter (comisión 0, DEX) de cazar_mechas_xp_apal: misma regla, ejecución y funding de Lighter (RESULTS §213; petición del usuario 31-12)"),
    "cazar_mechas_xp_escalera": ("2026-12-31 23:30", "escalera de cazar_mechas_xp: 5 % a −3 %, 10 % a −5 %, 20 % a −8 % (RESULTS §209b; petición del usuario 31-12)"),
    "cazar_mechas_xp_real": ("2026-12-31 23:59", "cazar_mechas_xp con órdenes de verdad en X-Perps (edge_lab/wick_real.py; apagada salvo EDGE_MECHAS_REAL_MODE=demo|real; petición del usuario 31-12)"),
}

_MM_RUNNING = ("market_maker_v2", "market_maker_v3", "market_maker_v4", "market_maker_v5", "market_maker_v6",
               "market_maker_v7", "market_maker_v8", "market_maker_v9", "market_maker_adapt")

# (cuándo, a qué estrategias, qué cambió). Solo lo que puede cambiar resultados.
CHANGES: list[tuple[str, tuple[str, ...], str]] = [
    ("2026-12-14 12:58", ("market_maker",), "corrige la parada falsa al reiniciar (0da0777)"),
    ("2026-12-14 17:52", ("ibs_hl", "ibs_hl_ewy"), "el papel respeta el freno de precio frente al oráculo (9caab46)"),
    ("2026-12-15 12:29", ("grid",), "guarda la hora de compra de cada escalón (01d1a9e)"),
    ("2026-12-15 12:37", ("arbitrage",), "ignora exchanges parados o sin operaciones; medición reiniciada (1e763c5)"),
    ("2026-12-15 12:40", ("overnight",), "reserva la comisión al comprar (b9fe53e)"),
    ("2026-12-15 18:20", ("market_maker_adapt",), "puede elegir también v5 y v6 (d105031)"),
    ("2026-12-15 18:35", ("market_maker_adapt",), "puede elegir v7-v9 y aplica la pausa de la versión elegida (f6379a7)"),
    ("2026-12-16 12:00", _MM_RUNNING, "ejecución parcial de las órdenes (e6e8a20; desplegada ~13:00)"),
    ("2026-12-18 20:55", _MM_RUNNING + ("market_maker_v10", "market_maker_v10_xp"), "laboratorio caído ~1 h (≈ 20:55-21:55 UTC, import asyncio en main): sin operar ni vigilar lo abierto; no es un cambio de reglas (6319d52)"),
    ("2026-12-18 23:00", ("market_maker_v10_spot",), "comisiones reales de contado de la cuenta (0,20 % maker, 0,35 % taker) en vez de las prudentes 0,10/0,15 % de la primera hora; contar desde aquí"),
    ("2026-12-21 01:00", ("market_maker_v10_spot",), "comisión real de contado por grupo de pares (también los sucesos s007/s008): todos los pares en USDC y USDT son del grupo 12 de la cuenta (0,10 % maker, 0,20 % taker), no la general de 0,20/0,35 % (okx-comprobar e instruments de eea.okx.com, 21-12); contar desde aquí"),
    ("2026-12-23 12:00", ("arbitrage", "trend", "grid"), "comisión real del contado de OKX Europe: taker 0,20 % (antes 0,10 %) y maker 0,10 % (antes 0,08 %), grupos 12/18 de la cuenta. Variables nuevas EDGE_OKX_SPOT_TAKER_FEE / EDGE_OKX_SPOT_MAKER_FEE porque el .env del VPS fijaba 0,10 %. Con la comisión real, el arbitraje del 14 al 22-12 habría ganado +2,36 $ en vez de +3,98 $"),
    ("2026-12-23 13:00", ("arbitrage",), "solo cuenta si los dos exchanges llegan con < 0,5 s de retraso (max_feed_lag; los precios se fechan al llegar y en los saltos el laboratorio iba segundos por detrás: el 20-12 el EUR de OKX se movió en el mismo segundo que el USDT). Medición reiniciada (clave lag_guard_since)"),
    ("2026-12-23 23:30", ("market_maker_v2", "market_maker_v3", "market_maker_v4", "market_maker_v5", "market_maker_v6", "market_maker_v7", "market_maker_v8", "market_maker_v9", "market_maker_v10", "market_maker_v10_xp", "market_maker_v10_spot", "market_maker_v11", "market_maker_v12", "market_maker_adapt"), "tras un reinicio, las posiciones abiertas se cierran como lo habrían hecho sus órdenes en el exchange durante el tiempo caído (velas de 1 min; RESULTS §96: el 25 % de las pérdidas grandes atravesaban un reinicio); antes se gestionaban tarde, al volver"),
    ("2026-12-28 19:30", ("market_maker", "market_maker_v3", "market_maker_v5", "market_maker_v6", "market_maker_v7", "market_maker_v8", "market_maker_v9", "market_maker_v10", "market_maker_v11", "market_maker_adapt"), "archivadas (decisión del usuario, docs/ciclo_de_vida.md): salen del bot; foto final en research/archivo/ y su papel sigue en el registro"),
    ("2026-12-29 15:00", ("market_maker_v10_xp",), "archivada (decisión del usuario, 29-12): parada por su freno el 27-12 con −20,1 %; foto final en research/archivo/; su escáner sigue para la grabadora"),
    ("2026-12-30 00:00", ("market_maker_v2", "market_maker_v4", "market_maker_v12", "market_maker_v13", "market_maker_v14",
                          "market_maker_v15", "market_maker_v16", "market_maker_v17", "market_maker_v18", "market_maker_v19",
                          "market_maker_v20", "market_maker_v21", "market_maker_v22", "market_maker_v23", "market_maker_v24",
                          "market_maker_v13_hl", "market_maker_v16_hl", "market_maker_v16_xp", "market_maker_v10_spot",
                          "market_maker_v10_kr"),
     "latencia de las órdenes en papel: 0,11 s (p90 de la ida medida desde el VPS en OKX Europe, research/okx_latencia.py; decisión del usuario). Una orden nueva vale desde ahora + 0,11 s y una entrada retirada puede llenarse hasta entonces (contador ghost_fills). Los resultados de antes y después no se comparan sin más"),
    ("2026-12-30 00:30", ("market_maker_v10_spot", "ibs_sp_soxl"), "comisiones del contado de OKX Europe las reales de la cuenta del usuario (§178; decisión del usuario): maker 0,08 % y taker 0,10 % en pares USDT/USDC (antes 0,10 % y 0,20 %)"),
    ("2026-12-30 10:00", ("market_maker_v13_hl", "market_maker_v16_hl", "market_maker_v13", "market_maker_v16", "market_maker_v14"), "una pérdida ya no acorta la pausa de moneda del vigilante (a168: en _close_trip la pisaba con los 5 min normales; afectaba a toda micro con pausa puesta con la posición abierta)"),
    ("2026-12-30 12:00", ("market_maker_v16",), "el cerebro apunta también lo que se veía en cada entrada de la v16 (vivo_v16) y lo etiqueta cada noche con su registro; la sombra fijada no lo usa"),
    ("2026-12-30 15:00", ("market_maker_v10_spot", "market_maker_v10_kr"), "archivadas (decisión del usuario, 30-12): paradas por su freno con −20,1 % y −20,1 %; foto final en research/archivo/; en su lugar la v16 en contado y en Kraken, con los mismos escáneres"),
    ("2026-12-30 18:15", ("market_maker_v16_xp_real",), "registro limpiado: se había apuntado los 759 llenados de los ensayos de la cuenta de prueba (ahora solo apunta sus órdenes, prefijo mm) y se paró por no cuadrar; desde aquí empieza de cero con 100 $. Además: saldo en USDC, pausa por mantenimiento de OKX y cierres a mercado partidos por maxMktSz"),
    ("2026-12-30 21:30", ("ibs_hl_intc", "rev_hl_tsla", "ibs_kr_intc", "rev_kr_tsla"), "filtro de seguro por resultados (§189, decisión del usuario): no compra si la empresa presenta resultados hoy o la sesión siguiente (fecha de Yahoo); las ventas no cambian"),
    ("2026-12-31 11:00", ("market_maker_v13", "market_maker_v14", "market_maker_v15", "market_maker_v16", "market_maker_v17", "market_maker_v18", "market_maker_v19", "market_maker_v20", "market_maker_v21", "market_maker_v23", "funding_extreme"), "contratos retirados: OKX retiró INIT el 30-12 con posiciones dentro; desde el 30-12 09:29 UTC estas cuentas no apuntaban su capital y las micro no tenían freno del −20 %. Ahora se cierra al último precio conocido («retirado»), se guarda el precio en disco, se lee la retirada anunciada (expTime: sin abrir 24 h antes, cierre 1 h antes) y se avisa tras 1 h sin capital. También cierra las compras de INIT de suceso_s006 y suceso_s014 (genoma). Hueco de capital del 30-12 09:29 a este cambio: tenerlo en cuenta en las revisiones del 19 al 29-01"),
    ("2027-01-01 08:00", ("market_maker_v16_xp_real", "cazar_mechas_xp_real"), "las monedas que OKX no deja operar a la cuenta de prueba (51155: SUI, LINK, DOT, ARB, TRIA y XPL) se guardan en disco y no se vuelven a pedir tras cada reinicio. La cuenta real sí deja las 14 monedas probadas (1-1-2027, research/okx_comprobar_real.py): el papel no cambia y, mientras sea de prueba, la de verdad no puede operar esas monedas; al comparar con el papel, solo cuentan las otras"),
    ("2027-01-01 08:30", ("market_maker_v16_xp_real", "cazar_mechas_xp_real"), "preparadas para el dinero real de las dos a la vez en la misma cuenta (decisión del usuario): cada una usa como mucho su parte del saldo (EDGE_*_REAL_SHARE), con un tope de pérdida que deja de abrir y solo cierra (se guarda y sigue tras reiniciar; lo rearma el usuario) y un diario de cada orden, respuesta, llenado, saldo y cuadre (data/real_diario, copiado cada día a edge-lab-backup). Al pasar de prueba a real, el registro de prueba queda aparte (<nombre>__demo) y empiezan de cero"),
    ("2027-01-01 09:00", ("market_maker_v16_xp_real", "cazar_mechas_xp_real", "market_maker_v16_xp_espejo", "cazar_mechas_xp_espejo"), "el mando del dinero real (edge_lab/real_control.py; petición del usuario): en real empiezan apagadas y se encienden, pausan, paran, aportan o retiran por la web, el comando del VPS o Telegram; cada orden queda en el diario. Los espejos siguen al real: solo operan cuando opera, empiezan con su capital al encender y reciben lo mismo al aportar o retirar"),
    ("2027-01-01 09:30", ("cazar_mechas_xp_real", "cazar_mechas_xp_espejo", "market_maker_v16_xp_espejo"), "revisión papel frente a real (docs/papel_vs_real.md): cazar mechas real pone la compra del minuto en cuanto OKX confirma la venta de los 60 min (antes se quedaba ese minuto sin compra y el espejo sí compraba); los espejos se paran mientras el real está bloqueado (tope, no cuadra, parada general, mantenimiento); el espejo de la micro ya no avisa por Telegram"),
    ("2027-01-01 21:30", ("market_maker_v16_xp_real",), "stop de respaldo en OKX (petición del usuario): cada posición tiene en OKX una orden condicional que la cierra entera a mercado si el precio de marca pasa el stop del bot + 5 puntos (45 %). Solo actúa con el bot caído; si salta, se apunta como cierre a mercado «stop_respaldo». El papel no lo tiene (docs/papel_vs_real.md)"),
]

# Datos grabados: desde cuándo hay cada cosa (para saber qué periodo puede usar un estudio)
DATA: list[tuple[str, str]] = [
    ("2026-12-14 10:37", "grabadora de libro y operaciones de BTC/ETH y las monedas fijas"),
    ("2026-12-14 12:48", "liquidaciones de OKX"),
    ("2026-12-14 16:28", "noticias, anuncios, calendario macro y radar de Hyperliquid"),
    ("2026-12-15 12:11", "grabadora del libro de las monedas que elige el escáner (pieza C)"),
    ("2026-12-16 19:30", "memoria del cerebro en vivo (vivo_muestra cada 60 s y vivo_v4 en cada entrada real); empieza al desplegar"),
    ("2026-12-17 00:00", "cerebro a la sombra: predicción de cada modelo en cada oportunidad en vivo (_p_*); empieza al "
                         "desplegar la fase 3"),
    ("2026-12-17 00:00", "grabadora ampliada: también las 10 monedas candidatas del escáner (volumen ≥ 5 M$ y spread "
                         "por dentro ≥ 6 pb), sin operarlas; empieza al desplegar"),
    ("2026-12-17 02:00", "genoma y torneo: las variantes de research/genoma.json (rama genoma) entran solas en papel; "
                         "el torneo las juzga cada noche (docs/autonomia.md §4); empieza al desplegar"),
    ("2026-12-17 12:00", "vigilante: puede pausar microtransacciones, variantes o monedas por el buzón (eventos «vigilante»); "
                         "empieza al desplegar con el token puesto"),
    ("2026-12-17 19:00", "medidor de spreads de Hyperliquid (tabla hl_spread, cada 10 min, cripto con ≥ 1 M$/día) para la "
                         "idea mm-hyperliquid; empieza al desplegar"),
    ("2026-12-18 12:00", "medidor de spreads de las X-Perps de OKX Europe (tabla xperp_spread, cada 10 min, todas las X-Perps y el perpetuo global de la misma moneda) para la idea mm-xperps (palanca 1e); empieza al desplegar"),
    ("2026-12-21 22:00", "Corea hacia delante: altas de mercados de Upbit y Bithumb y avisos de Bithumb (kv korea.new_markets y korea.bithumb_notices, cada 10 min; §64)"),
    ("2026-12-21 23:00", "medidor de latencia de los avisos de Upbit (kv upbit.latency, pasivo: lo alimenta el lector de sucesos cada 120 s, precio de Hyperliquid a 0/+1/+5/+15 min; idea upbit-avisos-segundos); empieza al desplegar"),
    ("2026-12-22 00:30", "sucesos: fuente bithumb (mercado KRW nuevo en Bithumb que Upbit no tiene; §64) para s011; empieza al desplegar"),
    ("2026-12-22 10:00", "sucesos de Upbit: segunda vía por la lista oficial de mercados (api.upbit.com, cada minuto; alta = mercado nuevo, riesgo = pasa a «en vigilancia», hora = detección) porque la API de avisos dio 429 en 48 de 137 lecturas; un mismo suceso cuenta una vez en 72 h. Afecta a s002, s008, s009 y s010; empieza al desplegar"),
    ("2026-12-22 13:00", "tokens de bolsa el fin de semana (kv tokens.weekend: QQQ, SPY, SOXL, EWY, INTC y TSLA del contado de OKX Europe frente al cierre del viernes; cada 10 min con la bolsa cerrada; solo para el vigilante, de §62)"),
    ("2026-12-22 18:00", "prima coreana por moneda (kv korea.prima: frente a la de BTC, precio de Bithumb y del perpetuo de OKX; ahora cada 10 min y foto diaria a las 15:00 UTC; §73). Fuente «prima» de la plantilla de sucesos. Y arreglo: el centro de sucesos reentrega 26 h cada suceso; hasta ahora una variante con entrada_h > 0 (s010, s011) no llegaba a entrar (ninguna había tenido suceso todavía)"),
    ("2026-12-22 20:00", "sucesos del genoma: una posición por moneda, como funding_extreme (s005 llegó a tener 4 abiertas en O y 3 en BTW porque cada liquidación de funding era un suceso nuevo); el suceso repetido se apunta como «ya dentro» (contador dup), no como perdido. Afecta a los resultados de s005 y s006 desde el despliegue"),
    ("2026-12-23 01:00", "prima de Coinbase por moneda (kv coinbase.prima, foto diaria a las 00:00 UTC; §75) y parámetro plaza de la fuente «prima» (bithumb o coinbase). Y filtro de calidad para las dos primas: más de ±50 % se descarta como otra moneda con el mismo nombre (QNT de OKX 63 $ frente a 121 $ en Coinbase); afecta a s012 desde el despliegue"),
    ("2026-12-23 14:00", "atascos del bucle asyncio (kv loop.blocks: cuántos > 0,5 s, cuánto duran y qué función del laboratorio los provoca); empieza al desplegar"),
    ("2026-12-23 20:00", "ratio de cuentas largas/cortas de OKX (rubik) por moneda, leído solo cuando una variante con el filtro «minoristas» va a entrar (§94); empieza al desplegar"),
    ("2026-12-26 00:00", "grabadora: libro en 5 niveles de las monedas del escáner de OKX y X-Perps (tabla book5_1s: suma de tamaños de los 5 primeros niveles de cada lado, cada segundo; canal books5) para el desequilibrio en 5 niveles, la única señal del filtro de golpes (§104); empieza al desplegar"),
    ("2026-12-27 14:00", "grabadora: el perpetuo global (USDT-SWAP) de cada X-Perp que mira la v10_xp, cada segundo en bbo_1s, para comparar el precio de OKX Europe con el global (mm-precio-separado, §142); empieza al desplegar"),
    ("2026-12-27 18:00", "grabadora Binance-OKX al cuarto de segundo (edge_lab/leadlag.py, data/leadlag/AAAA-MM-DD.csv.gz): estaba escrita desde el 22-12 pero nunca se había conectado; ahora graba las monedas fijas y además las del escáner de las micro que tienen perpetuo en Binance (mm-ms-adelanto, §145); empieza al desplegar"),
    ("2026-12-30 19:00", "grabadora: mejor precio (bbo_1s) y libro de 5 niveles (book5_1s) también de las X-Perps y del contado de OKX Europe que miran las micro de allí (antes solo se grababan los de OKX global), para medir la profundidad de las X-Perps (§186); empieza al desplegar"),
    ("2027-01-02 10:45", "grabadora: operaciones (trades_1s) también de las X-Perps que miran las micro de allí; antes solo su libro, y §233 quedó sin las variables de flujo (flow, rush, vsurge); empieza al desplegar"),
]


def ts(s: str) -> float:
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp()


def created(name: str) -> tuple[str, str] | None:
    return CREATED.get(name)


def changes(name: str) -> list[tuple[str, str]]:
    return [(when, what) for when, names, what in CHANGES if name in names]


def lines(name: str, first_data_ts: float | None, now: float) -> list[str]:
    c = created(name)
    out = []
    if c:
        out.append(f"Creada: {c[0]} UTC ({c[1]})")
    if first_data_ts:
        days = (now - first_data_ts) / 86400
        out.append(f"En marcha en el VPS desde: {datetime.fromtimestamp(first_data_ts, timezone.utc):%Y-%m-%d %H:%M} "
                   f"UTC · {days:.1f} días")
    for when, what in changes(name):
        out.append(f"  Cambio {when} UTC: {what}")
    return out
