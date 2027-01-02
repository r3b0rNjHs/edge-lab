# Hoja de ruta

> **La foto corta de lo que vale la pena está en [`docs/lo_que_vale.md`](docs/lo_que_vale.md)** (en real, confirmado, en papel, investigándose y lo que decides tú). Se actualiza con cada resultado o decisión.

Lista única de lo hecho, lo pendiente y las fechas de revisión, para no perder nada por el camino.
Se actualiza en cada cambio. Las fechas están juntas en «Calendario de revisiones». Las reglas de éxito de cada estrategia están en el README (fijadas de antemano).

## Calendario de revisiones (lista única)

Todo lo que hay que mirar en una fecha está aquí y en `edge_lab/reviews.py` (un test comprueba que coinciden).
El resumen diario de Telegram muestra lo que toca hoy, lo atrasado y lo de los próximos 7 días (el semanal, 30);
`python -m edge_lab calendario` lo lista entero. Al hacer una revisión: quitarla de los dos sitios y apuntar el
resultado en su sección. Las fechas por número de operaciones son orientativas: se adelantan si se llega antes.

| Fecha | Qué | Cómo |
|---|---|---|
| 03-01-2027 | 🟡 Anuncios de Binance: ¿los lee el bot? (revisión del 02-01: el precio en vivo y los archivos sí llegan; los anuncios, sin confirmar). Mirar «lectura» de listing_binance; si hay vacías o errores, probar la página desde el VPS | `state.json → strategies.listing_binance.lectura` (palancas.md, 02-01) |
| 05-01-2027 | 🔁 Micro y caídas de BTC (idea mm-exposicion-btc, petición del usuario 02-01): paso 2 en el simulador con junio-julio, cuando termine montar-jj-d (~04-01) | variantes A, B y C frente a la v16 · `python research/verificar.py` · C solo cuenta en jj, sep y días nuevos (§228) |
| 06-01-2027 | 🧠 Cerebro con la grabadora ampliada (~20 días): la prueba que cuenta de la fase 2 con libro | `python research/recorder_coverage.py · python research/brain_build.py grabadora · python research/brain_train.py --fuente grabadora · python research/mm_entry_book.py` |
| 07-01-2027 | 📦 Montar el tramo de enero del simulador, primera parte (24-12 → 05-01), para calibrar (docs/datos.md §6, hueco 1) | cola.json: `bash research/mm_replay/montar.sh ene 2026-12-24 2027-01-05 '' {OUT} 2` |
| 09-01-2027 | 🔁 Micro real: repetir la medida de selección adversa con una semana (§231) | cola: `python research/mm_real_seleccion.py {OUT}` (id nuevo) · comparar real con espejo |
| 13-01-2027 | 🔁 Microtransacciones v2 (30 días) | `python -m edge_lab analizar market_maker_v2` |
| 14-01-2027 | 🔁 Microtransacciones v2 y v4 frente a las archivadas el 28-12 (v3, v5-v10, adaptativa; su papel sigue en el registro y en research/archivo) (expectativa fijada: v4 > v6 > v5; pares con y sin pausa parecidos; v10 = % por operación de la v4 con 2-3× rentabilidad y caídas; antes/después de la ejecución parcial) + repetir mm_cooldown.py y mm_trend.py | `python -m edge_lab comparar · y analizar market_maker_vN` |
| 14-01-2027 | 🧠 Cerebro a la sombra: 4 semanas (regla fijada el 16-12; si no pasa, §7.7: dejar de invertir tiempo en anticipar las pérdidas de microtransacciones) | `python -m edge_lab cerebro sombra` |
| 15-01-2027 | 💥 Liquidaciones (método fijado en RESULTS) | `python -m edge_lab liquidations` |
| 15-01-2027 | 📰 Noticias: ¿algún tipo de noticia anticipa el precio? (H1-H4 fijadas) | `python research/news_study.py` |
| 15-01-2027 | 🧠 Pieza C: ¿hay ~2.000 operaciones para decidir el modelo de entrada? | `research/mm_features.py y research/mm_book.py` |
| 16-01-2027 | 🔁 Micro, gemelas de las flaquezas del real: vistazo a las dos semanas, SIN concluir | `python -m edge_lab analizar market_maker_v16_xp_lado` / `_btc` / `_propio` · comparar con la v16_xp en los mismos días · cuántas veces actuó su cambio |
| 16-01-2027 | 🛡️ Opciones de OKX Europe: horquilla real y si se llenaría una orden en medio (14 días de opciones-libro-1); si sí, put spreads maker a papel (§220) | edge-lab-backup/investigacion/opciones-libro-1 · research/opciones_put_spread.py |
| 19-01-2027 | 🔁 Microtransacciones v12: la v10 con freno de volatilidad (30 días; regla fijada el 20-12 en ideas.json, mm-v12-freno) | `python -m edge_lab analizar market_maker_v12 · y comparar con la v10` |
| 22-01-2027 | 🔀 Arbitraje (30 días desde el 2.º reinicio, 23-12, con el control de retraso de los datos) | `python -m edge_lab analizar arbitrage` |
| 23-01-2027 | 🔁 Microtransacciones v13: la v10 con spread según la volatilidad (30 días; regla fijada el 24-12 en ideas.json, mm-v13-papel) | `python -m edge_lab analizar market_maker_v13 · y comparar con la v10` |
| 23-01-2027 | 🔁 Microtransacciones v13 en Hyperliquid (30 días; misma regla que la v13, mm-v13-papel, y mm-hyperliquid) | `python -m edge_lab analizar market_maker_v13_hl · y comparar con la v13 · con funding: python research/mm_hl_funding.py COPIA.sqlite` |
| 23-01-2027 | 🌙 Hora mágica (40 días) | `python -m edge_lab analizar night_hour` |
| 25-01-2027 | 🧠 Cerebro replanteado con datos en vivo: ¿se ven antes las moneda-horas malas de las v16? (regla fijada el 30-12 en ideas.json, cerebro-hora-vivo; solo si hay ≥ 30 malas) | `research/cerebro_peligro.py (ampliarlo con la regla fijada)` |
| 26-01-2027 | 🔁 Microtransacciones v14: la v13 aguantando hasta 24 h con stop al 20 % (30 días; regla fijada el 26-12 en ideas.json, mm-v14-papel) | `python -m edge_lab analizar market_maker_v14 · y comparar con la v13` |
| 27-01-2027 | 🔁 Microtransacciones v15 y v16: la v14 con tope de 1/3 por moneda; la v16, además, aparcando el golpe hasta 7 días (30 días; reglas fijadas el 26-12 en ideas.json, mm-v15-papel y mm-v16-papel) | `python -m edge_lab analizar market_maker_v15 / market_maker_v16 · y comparar con la v14 (t por días, caída máxima, capital)` |
| 28-01-2027 | 📦 Montar el tramo de enero del simulador, segunda parte (hasta el 25-01): pruebas de verdad de mm-spread-estable, mm-aparcar, mm-liq-previa y mm-v16-spread-16 | cola.json: `bash research/mm_replay/montar.sh ene 2026-12-24 2027-01-25 '' {OUT} 2` |
| 28-01-2027 | 🔁 Microtransacciones v17: la v16 con lote doble cuando Binance ya se ha ido en contra (30 días desde el despliegue; regla mm-v17-papel) | `python -m edge_lab analizar market_maker_v17 · y comparar con la v16 en los mismos días (t por días, capital, contador gap_doubled_secs)` |
| 28-01-2027 | 🔁 Microtransacciones v20 y v21: las dos puertas juntas y la puerta más exigente (30 días desde el despliegue; reglas mm-puerta-y-vpin y mm-puerta-umbral-2) | `python -m edge_lab analizar market_maker_v20 · market_maker_v21 · y comparar con la v16 y la v18 en los mismos días (t por días, caída, capital)` |
| 28-01-2027 | 🔁 Microtransacciones v22: la v16 con spread ≥ 0,10 % (30 días desde el despliegue; regla mm-v16-spread-10, empate en el simulador, RESULTS §155) | `python -m edge_lab analizar market_maker_v22` |
| 28-01-2027 | 🔁 Microtransacciones v16 en Hyperliquid (30 días desde el despliegue; regla mm-v16-hl) | `python -m edge_lab analizar market_maker_v16_hl` · comparar con la v13 de Hyperliquid en los mismos días · con funding: `python research/mm_hl_funding.py COPIA.sqlite` |
| 28-01-2027 | 🔁 Microtransacciones v19: la v16 con el VPIN rápido (30 días desde el despliegue; regla mm-v19-papel) | `python -m edge_lab analizar market_maker_v19 · y comparar con la v16 en los mismos días (t por días, caída, capital, contadores vpin_block_secs)` |
| 28-01-2027 | 🔁 Microtransacciones v18: la v16 con la puerta de desplomes (30 días desde el despliegue; regla mm-v18-puerta-desplomes) | `python -m edge_lab analizar market_maker_v18 · y comparar con la v16 en los mismos días (t por días, caída, capital, contadores crash_block_secs)` |
| 29-01-2027 | 🔁 Microtransacciones v23: la v16 con seguro contra desplomes (30 días desde el despliegue; regla mm-cortar-largos-sacudon, empate en el simulador, RESULTS §159-§160) | `python -m edge_lab analizar market_maker_v23` y `market_maker_v23_xp` (X-Perps, desde el 01-01, frente a la v16_xp) · comparar con la v16 y contar cuántas veces saltó el seguro y los días de caída general (§167) |
| 29-01-2027 | 🔁 Microtransacciones v24: la v16 con umbral de spread por moneda (30 días desde el despliegue; regla mm-escaner-por-moneda, empate a favor de la fiabilidad, RESULTS §169) | `python -m edge_lab analizar market_maker_v24` · comparar con la v16 en los mismos días |
| 29-01-2027 | 🔁 Microtransacciones v16 en Kraken y en contado (30 días desde el despliegue; decisión del usuario 30-12) | `python -m edge_lab analizar market_maker_v16_kr` / `market_maker_v16_spot` · comparar con la v16 en X-Perps y la de OKX · en contado, cuánto se va en comisiones |
| 30-01-2027 | 🔁 Microtransacciones v16 en X-Perps (30 días desde el despliegue; regla mm-v16-xperps) | `python -m edge_lab analizar market_maker_v16_xp` · comparar con la v16 de OKX en los mismos días · diferencia de precio con el perpetuo global (mm-precio-separado) |
| 31-01-2027 | 🔁 Microtransacciones v16 en X-Perps con 6 monedas (30 días; regla mm-xp-6-monedas, petición del usuario 1-1-2027) | `python -m edge_lab analizar market_maker_v16_xp6` · comparar con la v16_xp en los mismos días · monedas activas de media y cuánto apartaría en OKX |
| 01-02-2027 | 🔁 Micro, gemelas de las flaquezas del real: tope por lado, pausa si BTC cae, aguantar solo lo propio, corte al minuto y libro en contra (30 días; reglas mm-xp-tope-lado, mm-xp-pausa-btc, mm-xp-aguantar-propio, mm-xp-corte-minuto, mm-entrada-libro) | `python -m edge_lab analizar market_maker_v16_xp_lado` / `_btc` / `_propio` · comparar con la v16_xp en los mismos días · cuántas veces actuó su cambio |
| 12-02-2027 | ⚡ Ruptura, 💧 liquidez ±20 % y cubierta, 📊 rejilla (60 días) | `python -m edge_lab analizar breakout / lp_wide / lp_hedged / grid` |
| 15-02-2027 | ⏱️ Latencia de los avisos de Upbit: ¿≥ 30 avisos medidos? ¿Mediana ≤ 60 s y 70 % ≤ 90 s con < 5 % de 429? (regla upbit-avisos-segundos) | kv upbit.latency · edge_lab.upbit_watch.stats |
| 17-02-2027 | 🔥 Funding extremo (~100 sucesos; regla de RESULTS §32 sin tocar) | `python -m edge_lab analizar funding_extreme` |
| 17-02-2027 | 🔓 Desbloqueos de tokens (≥ 40 sucesos; regla de ideas.json sin tocar) | `python -m edge_lab analizar token_unlocks` |
| 01-03-2027 | 🇪🇺 Ronda 6: ¿TTWO (Bollinger y RSI(2)) y NOW (VIX alto) ya tienen ≥ 60 días de X-Perp para la réplica? (RESULTS §45). Y repasar los mercados nuevos de Hyperliquid para el escáner (ibs-more-hl) | `python -m research.xperp_check` |
| 10-03-2027 | 🌃🌏 Derivas nocturnas CME, internacional y Asia (60 noches) | `python -m edge_lab analizar overnight / world_overnight / asia_overnight` |
| 15-03-2027 | 🇰🇷 Corto 24 h tras un alta en Corea: repetir §64 con las altas grabadas hacia delante (≥ 30 casos; regla sin tocar) y mirar s010 | `python research/bithumb_altas.py` (RESULTS §64) |
| 15-03-2027 | 🌐 Radar de Hyperliquid: repetir el funding con más meses | `RESULTS §18` |
| 16-03-2027 | 🔬 Investigador diario: ¿alguna versión propuesta por él gana en papel a la versión de la que salió? Si no, revisar el diseño | `docs/investigador/diario/ · python -m edge_lab ideas · comparar` |
| 31-03-2027 | 📉 Caída de BTC, comprar las que caen de más (btc_caida_60 y _240): vistazo (~15 sucesos); veredicto con 30 sucesos con compra (regla btc-caida-minutos) | `python -m edge_lab analizar btc_caida_60 / btc_caida_240` (RESULTS §236) |
| 31-03-2027 | 🕯️ Cazar mechas en papel (también la de calma a 3×, §212): OKX, X-Perps y Hyperliquid (~100 llenados; §206; ¿el papel da lo de la prueba y se llena igual en los tres sitios?) | `python -m edge_lab analizar cazar_mechas / cazar_mechas_xp / cazar_mechas_hl` |
| 15-04-2027 | 📊 IBS EE. UU., IBS Nasdaq-100 y Corea en Hyperliquid (30 operaciones; antes si llegan) | `python -m edge_lab analizar ibs / ibs_hl / ibs_hl_ewy` |
| 15-04-2027 | 🇪🇺 IBS Nasdaq-100 en OKX Europe frente a Hyperliquid (30 operaciones; ideas.json, ibs-xperps) | `python -m edge_lab analizar ibs_xp_qqq / ibs_hl` |
| 15-04-2027 | 🇪🇺 IBS Nasdaq-100 y Corea en Kraken frente a Hyperliquid (30 operaciones; ideas.json, ibs-kraken) | `python -m edge_lab analizar ibs_kr_qqq / ibs_kr_ewy` |
| 15-04-2027 | 🆓 Lighter (comisión 0) frente a Hyperliquid y OKX: las de acciones (30 operaciones), cazar mechas (~70 llenados) y la micro v16; ¿se llena y gana igual sin comisiones? (idea lighter-coste-cero, §213) | `python -m edge_lab analizar ibs_lt_qqq / ibs_hl · python -m edge_lab analizar cazar_mechas_lt / cazar_mechas · python -m edge_lab analizar market_maker_v16_lt / market_maker_v16` |
| 17-05-2027 | 🪙 Acciones tokenizadas el fin de semana: repetir con ~20 fines de semana nuevos (misma regla; RESULTS §62 y §68) | `python research/tokens_finde.py` · `python research/tokens_cripto.py` |
| 17-06-2027 | 📊 IBS semiconductores en Hyperliquid (30 operaciones) | `python -m edge_lab analizar ibs_hl_smh` |
| 17-06-2027 | 📣 Listados de Binance: mirada intermedia, sin decidir | `python -m edge_lab analizar listing_binance` |
| 15-09-2027 | 📊 IBS Intel en Hyperliquid (20 operaciones) | `python -m edge_lab analizar ibs_hl_intc` |
| 15-09-2027 | 🇪🇺 IBS Intel en Kraken frente a Hyperliquid (20 operaciones; ideas.json, ibs-kraken) | `python -m edge_lab analizar ibs_kr_intc / ibs_hl_intc` |
| 17-09-2027 | 📊 IBS SOXL y Alibaba en Hyperliquid (20 y 12 operaciones) | `python -m edge_lab analizar ibs_hl_soxl / ibs_hl_baba` |
| 17-09-2027 | 🇪🇺 IBS SOXL en OKX Europe frente a Hyperliquid (20 operaciones; ideas.json, ibs-xperps) | `python -m edge_lab analizar ibs_xp_soxl / ibs_hl_soxl` |
| 17-09-2027 | 🇪🇺 IBS SOXL en Kraken frente a Hyperliquid (20 operaciones; ideas.json, ibs-kraken) | `python -m edge_lab analizar ibs_kr_soxl / ibs_hl_soxl` |
| 17-09-2027 | 🇪🇺 IBS SOXL en el contado de OKX Europe frente a Hyperliquid (20 operaciones; ideas.json, ibs-contado-okx) | `python -m edge_lab analizar ibs_sp_soxl / ibs_hl_soxl` |
| 15-10-2027 | ↩️ Reversión Tesla en Hyperliquid (12 operaciones) | `python -m edge_lab analizar rev_hl_tsla` |
| 15-10-2027 | 🇪🇺 Reversión Tesla en Kraken frente a Hyperliquid (12 operaciones; ideas.json, ibs-kraken) | `python -m edge_lab analizar rev_kr_tsla / rev_hl_tsla` |
| 17-10-2027 | 😨 VIX alto → SOXL en Hyperliquid (12 operaciones) | `python -m edge_lab analizar vix_hl_soxl` |
| 17-10-2027 | 😨 VIX alto → SOXL en OKX Europe frente a Hyperliquid (12 operaciones; RESULTS §45) | `python -m edge_lab analizar vix_xp_soxl / vix_hl_soxl` |
| 17-10-2027 | 🇪🇺 VIX alto → SOXL en Kraken frente a Hyperliquid (12 operaciones; ideas.json, ibs-kraken) | `python -m edge_lab analizar vix_kr_soxl / vix_hl_soxl` |
| 15-12-2027 | 📉 RSI(2) S&P 500 (10 operaciones) | `python -m edge_lab analizar rsi2` |
| 17-12-2027 | 📣 Listados de Binance (≥ 40 sucesos; regla de ideas.json sin tocar) | `python -m edge_lab analizar listing_binance` |
| 31-12-2027 | 🌪️ Las 7 de acciones con filtro de nervios frente a las originales (§200; un año de papel) | `python -m edge_lab analizar ibs_hl_vol / ibs_hl (y las otras 6 _vol)` |
| 17-05-2028 | 😨 VIX alto → Lumentum en Hyperliquid (10 operaciones) | `python -m edge_lab analizar vix_hl_lite` |

Vigilancia continua (sin fecha): cualquier operación de microtransacciones peor que −6 % sale en el resumen
diario con 🚨 para revisarla (fijado al lanzar la v4). Retraso de los datos por exchange: cada semana, en el
resumen semanal.

Fechas de creación y cambios: `edge_lab/registry.py` (creada, cambios que afectan a los resultados y desde cuándo
hay cada dato grabado). `analizar <estrategia>` muestra la fecha del código, el primer dato real en el VPS, los días
que lleva y sus cambios.

## Tareas pendientes (lista única)

**Regla:** toda tarea que se proponga o se pida se apunta aquí en el mismo momento, aunque no se vaya a hacer ya, con
**quién** la hace y **cuándo** (o qué dato espera). Al hacerla se tacha, y en la limpieza siguiente pasa al archivo. El
investigador apunta aquí las suyas en cada PR y el vigilante las suyas con la acción `apuntar`. Las revisiones con fecha
van en el calendario de arriba; lo que hay que mirar *dentro* de una revisión va en el apartado 3, bajo su fecha.

*Limpieza del 26-12-2026 (petición del usuario):* se comprobó entrada por entrada contra `ideas.json`, `RESULTS.md` y el
código. Las 90 entradas antiguas, con su texto completo, están en [`docs/roadmap_archivo.md`](docs/roadmap_archivo.md);
aquí queda solo lo abierto.

**Despliegues:** agrupados (cada uno reinicia el laboratorio) y nunca entre las 20:45 y las 23:10 UTC (cierre de EE. UU., IBS,
deriva nocturna y hora mágica, §96).

*Limpieza del 29-12-2026 (petición del usuario: «ordénamela»):* las 82 entradas, una por una. Lo hecho o ya en papel pasó a
[`docs/roadmap_archivo.md`](docs/roadmap_archivo.md) (texto completo, apartado del 29-12). Lo que queda, por grupos y en orden.

### 0. Decide el usuario
- **¿Manda el torneo o el 17-02 en s006 y s014? (vigilante a180, 02-01-2027):** dijiste el 24-12 que seguían hasta el 17-02, pero el torneo juzga a los 14 días. Ya retiró s006 el 02-01 (pierde de media; cerró siete compras antes de tiempo, unos −6 $) y puede
  retirar s014 hacia el 06-01 (−7,7 %). Recomendación del investigador: que mande el torneo; su regla estaba fijada, y funding extremo ya junta los mismos datos hasta el 17-02. En la revisión, contar aparte los siete cierres. Si se elige el 17-02, hay que cambiarlo en el código antes del 06-01.
- **Sequía de monedas en OKX global para la micro (visto con el usuario, 1-1-2027, 21:40):** de 556 perpetuos USDT, ninguno cumple la regla de la v13-v23 (spread ≥ 12 pb y ≥ 5 M$/día); el más ancho con volumen, 5,5 pb (UB). Las monedas que la alimentaban (AXIS, CRML, XDP, CYPH, AKE, APR) han bajado a 0,2-2 M$/día. Desde las 10:29 la v13-v23 no abren nada (históricamente, el escáner encuentra alguna moneda el 29 % de los minutos). Las de X-Perps (0,5 M$), Hyperliquid, Kraken y contado sí operan. **Problema:** la v23 (el seguro para el real, revisión 29-01) corre en OKX global y apenas junta datos. **Hecho (el usuario dijo «Poner v23 en XPerps»):** `market_maker_v23_xp` en papel en las X-Perps desde el 01-01 (idea `mm-v23-xp`), revisión el 29-01 con la v23. Mirar también si el mínimo de 5 M$ de OKX global sigue teniendo sentido (la v16_xp usa 0,5 M$).
- **Qué datos usa cada tarea (petición del usuario, 02-01-2027):** hecho en `docs/datos.md` §6 (huecos y tareas) y en el campo `datos` de cada idea abierta (`usa` y `falta`; obligatorio, lo comprueba `edge_lab/ideas.py`). **Hueco principal:** nadie tenía previsto montar el tramo de enero del simulador, del que dependen cuatro pruebas de verdad de ~27-01; apuntado en el calendario el 07-01 (primera parte) y el 28-01 (segunda). Otros huecos: velas de cazar mechas borradas del contenedor, precio de marca de OKX, ratio rubik de s010-s015, lista de sectores, X-Perps por debajo del segundo y lista diaria de instrumentos de Kraken y del contado.
- **Bajar la comisión de creador de mercado en OKX (propuesta de Claude, 02-01-2027, por §229):** sin comisión, la v16 gana ~2,4 $ al mes por cada 100 $ en el simulador. Leer la documentación de OKX Europe sobre niveles de comisión y programas de creador de mercado (qué volumen o saldo piden y si aplican a las X-Perps) y decir cuánto costaría llegar. Datos: documentación de OKX; el volumen que mueve la micro sale del registro del bot. **Con los cuatro tramos (§234): cero comisión gana +15,25 $ en ~4 meses por cada 100 $ (≈ 3,8 $/mes); es el techo de lo que vale esta tarea.**
- **Oportunidades cuando cae BTC (usuario, 02-01-2027; idea `btc-caida-oportunidades`): paso 1 hecho (§235), NO PASA.** El rebote de las monedas que caen de más existió en 2020-2021 y se ha apagado; BTC no sigue cayendo de media tras una hora ≤ −2 %. **Pendiente:** (a) lo mismo con velas de 1 min en las monedas de cazar mechas (el rebote rápido; faltan las velas, archivos públicos de Binance); (b) volver a mirar los días ≤ −5 % a 4 h con más sucesos en 2027; (c) funding tras liquidaciones, spreads y prima de Coinbase (faltan datos). **En minutos (§236, 2024-2026):** las que caen ≥ 1 % más que su beta rebotan +0,60 % más que el resto a 60 min (PASA la regla), pero comprarlas de verdad empata (+0,25 % neto, t 0,85; a 240 min +0,77 %). **En papel desde el 02-01 (usuario: «Ponerla en papel»):** `btc_caida_60` y `btc_caida_240` (OKX global); vistazo el 31-03, veredicto con 30 sucesos. Apoya la gemela `_propio`.
- **Lote según lo que negocia cada moneda, en X-Perps (`mm-xp-lote-volumen`, idea del usuario del 01-01 que el simulador no pudo probar, §230):** la v16_xp6 con cada orden ≤ 0,02 % del volumen de 24 h de su moneda, en papel con 300 $. Proponer la regla al usuario; si dice que sí, gemela.
- **Arreglar cómo entra la micro (usuario, 02-01-2027, tras §231: «si nos la cuelan un poco al principio ya es algo malo», «−48 pb al minuto es un claro indicio de que algo hicimos muy mal», «16 de 99 … sería calculable»):** (a) **hecho (§232): empate** (real +2,47 $ con 60 s y −25 pb, pero en contra en las micros de papel); a papel como `market_maker_v16_xp_corte`. Calculado en $ con el precio de salida a mercado y la comisión (`seleccion-real-3` con el real, `seleccion-papel-1` con las micros de papel de X-Perps desde el 29-12); (b) **ver venir la mala entrada antes de entrar: hecho (§233), pasa** el desequilibrio del primer nivel del libro (entradas con nuestro lado casi vacío: −16 pb a 60 s frente a −0,3 pb), pero en $ es poco (~1 $); a papel como `market_maker_v16_xp_libro`. La grabadora no guardaba las operaciones de las X-Perps: arreglado el 02-01; repetir con las variables de flujo el 16-01: qué había en el libro y en las operaciones justo antes de cada llenado (desequilibrio del libro, quién compraba y vendía los últimos 10-60 s, si el precio ya caía, BTC) y si separa las entradas que van en contra de las que no, con la grabadora (`features.py`); (c) con lo que salga, una gemela en papel con la regla fijada antes. Datos: registro del bot y grabadora del VPS; nada que bajar.
- **Flaquezas de la micro vistas en el real (con el usuario, 02-01-2027; propuestas, decide el usuario):** **En marcha (usuario: «Medida y tres gemelas»):** (4) la medida, en la cola del VPS (`seleccion-real-1`, `research/mm_real_seleccion.py`); (1), (2) y (3) como gemelas en papel `market_maker_v16_xp_lado`, `_btc` y `_propio` (ideas mm-xp-tope-lado, mm-xp-pausa-btc, mm-xp-aguantar-propio; vistazo el 16-01, revisión el 01-02). **Medida (4) hecha (§231):** selección adversa pequeña al entrar (−4 pb a 10 s), ninguna moneda ni hora clara; las 4 abiertas son compras que ya iban mal al minuto, pero 16 de 99 ganadoras también: cortar pronto no sirve con estos datos. Se repite el 09-01. Pendientes: (5) y (6). en ~19 h, 103 operaciones, 92 % ganadas, +2,50 $ cerrados, pero 5 compras abiertas −7,38 $ (todas largas, ~90 $ de 100) y 317 órdenes sin saldo (el espejo hizo 196 operaciones). Propuestas: (1) gemela en papel en X-Perps con **tope por lado** (≤ 50 % del capital en compras, o en ventas, a la vez); (2) gemela con **pausa de compras si BTC cae ≥ 2 % en la hora**; (3) **aguantar o cortar según por qué cae**: partir la caída de una aparcada en la parte de BTC (beta) y la propia; aguantar si es propia, no aguantar si es del mercado (`docs/direccion_aparcadas.md`, Baldi-Lanfranchi et al. 2026); (4) **medir ya la selección adversa del real por moneda y hora** con sus llenados, el espejo y la grabadora del 01-01 (sin tocar nada); (5) **lote más pequeño en el real** si la xp6 y el espejo confirman que se pierde más por falta de saldo que por el tamaño; (6) **interés abierto**: no comprar si el interés abierto sube mientras el precio cae (entran cortos nuevos; falta grabarlo en las X-Perps). Cubrir con BTC: la investigación dice que en monedas pequeñas ayuda poco (~17 % de los casos); no es prioridad.
- **Exposición a BTC de la micro (petición del usuario, 02-01: «parece que puede ser muy importante»; idea `mm-exposicion-btc`):** varias compras de monedas que siguen a BTC son la misma apuesta repetida (XPL sigue a BTC en un 40 %, PENGU 24 %, LIT 15 %, VVV 7 %; el 01-01 por la noche las 4 del real perdían a la vez ~7 $ con BTC −4 %). Primero medir en los pkl de dic y on qué parte de lo perdido cae cuando BTC baja ≥ 2 % en 1 h; si es ≥ 50 %, probar en el simulador un tope de exposición a BTC (beta de los 7 días anteriores). Regla fijada en ideas.json. **Paso 1 hecho (§228):** el 100 % de lo perdido en dic y on cae en una caída de BTC ≥ 2 % en 1 h, pero son solo 2 casos (CP y PURR), y los dos **se compraron en plena caída**. Paso 2, con una variante C más (no comprar en la hora en que BTC va −2 %), juzgado en jj y sep. **Con junio-julio (02-01):** solo el 29 % (sus pérdidas grandes no tienen que ver con BTC); los tres juntos, 48 %: empate en la raya del 50 %. Paso 2 rebajado; C no se puede juzgar con jj (ninguna compra en hora de caída).
- **Mejorar el escáner de la micro (usuario, 1-1-2027: «me suena a que no es tan fiable o rápido»):** repasado. La lista se rehace cada minuto, pero el bot mira el spread en vivo (WebSocket) antes de cada orden, así que la velocidad no es el problema; y un cerebro que ordenaba las monedas perdió frente al filtro simple (§182). Pruebas nuevas apuntadas: `escaner-llenables` (ordenar por lo que se negocia en los mejores precios, no por el volumen de 24 h) y `escaner-volumen-reciente` (volumen de la última hora). En marcha o con fecha: más monedas con más capital (`mm-capital-monedas`, en la cola), spread estable (27-01), liquidaciones antes de entrar (27-01), el cerebro del peligro con datos en vivo (06-01) y más mercados (`mm-mas-mercados`).
- ~~**Stop de respaldo en OKX para el dinero real**~~ hecho el 1-1-2027 (el usuario dijo «Preparar stop respaldo»): `edge_lab/mm_real.py` pone a cada posición de la micro una orden condicional de OKX (closeFraction=1, a mercado, precio de marca, reduceOnly, cxlOnClosePos) al stop del bot + 5 puntos (45 %); la mueve si cambia la entrada, la quita sin posición, la recoge al reiniciar y, si saltó con el bot apagado, apunta sus llenados antes del cuadre. Leído en la documentación de OKX: no aparta saldo y cancel-all-after solo quita órdenes del libro. Cazar mechas no lo lleva (no tiene stop). **Falta comprobar en OKX** tras el despliegue: que aparece en «TP | SL» de cada posición y que sigue ahí tras un despliegue (cancel-all-after).
- **Más capital en más monedas (`mm-capital-monedas`, petición del usuario, 1-1-2027):** **Resultado (§230, 02-01): SIN EFECTO en el simulador** (en su mercado casi nunca pasa más de una moneda; escala hasta 300 $, no más). La prueba de verdad es la xp6 en X-Perps (31-01). la prueba de capital metía todo en las mismas 3 monedas; ahora monedas proporcionales al capital y lote según el volumen de cada moneda. En la cola (capital-monedas-1), regla en ideas.json.
- **¿Cazar mechas sin órdenes puestas, en papel? (investigador, §221-§223, 01-01-2027):** respuesta a la opción (c) del reparto de saldo. Las órdenes con disparador de OKX no apartan saldo (lo dice su documentación), pero llegan tarde:
  ganan el 29 % de lo que gana la orden puesta. Comprar a mercado al cerrar el minuto conserva el 83 % en las 11 monedas del bot (de +25 a +20 % al año en la prueba) y deja libres los ~72-104 $. Propuesta: versión nueva en papel
  `cazar_mechas_xp_cierre`; la real no se toca. *02-01 (§226):* en 2021-2022 también conserva el 87 % por compra, aunque en la cuenta baja de +73 a +45 % al año. Si va a papel, que apunte dónde cierra el minuto. Si el usuario dice que sí, la programa Claude. Ojo: en real solo compraría si la micro deja saldo libre en ese momento.
- **29-01: ¿el seguro de la v23 al dinero real?** (surgió con el usuario el 1-1-2027): el real corre la v16 sin el seguro contra desplomes (cerrar lo comprado tras una bajada brusca, §159). Si en la revisión de la v23 aguanta en papel, proponer al usuario pasarlo al real (con su espejo y `tests/test_papel_igual_real.py`).
- **Hermanas del mismo sector (idea del usuario, 1-1-2027, `hermanas-sector`):** ¿revierte más la parte del movimiento que es solo de la moneda, comparada con sus hermanas (IA, memes, capa 1…)? Regla fijada en ideas.json; se prueba con los sacudones de §158.
- ~~**Cazar mechas real: LINK y AVAX no caben con 50 $**~~ Decidido (usuario, 1-1-2027): **saldo compartido**, los dos bots con todo
  el saldo y cupo 100 %; operan si hay saldo libre en OKX. Topes: 26 $ cazar mechas y 17 $ la micro (usuario, 1-1-2027).
- ~~**¿Freno de 5 compras por hora en cazar mechas real?**~~ **Decidido (usuario, 1-1-2027): sin freno** (el real y su espejo, BRAKE = 0). Hoy el bot real NO lo lleva (solo la
  variante de papel `cazar_mechas_xp_freno`). §208: con freno, la caída máxima pasa de −15,5 % a −8,7 % y el peor día de −12,9 % a
  −8,2 %, pero gana un ~40 % menos (× 2,64 → × 1,89 en 3,5 años). Empate: decide el usuario antes de encender.
- **Vigilar si cazar mechas se queda sin saldo en las caídas** (saldo compartido, 1-1-2027): mirar su contador «sin_saldo» en los días
  de caída de las primeras semanas. Si sube, darle prioridad (la micro deja libre lo de un par de compras de cazar mechas).
- ~~**Encender la prueba con dinero real** (cazar mechas + micro v16 en X-Perps, 50 + 50 USDC, cupo del 50 % de la cuenta cada una,
  topes de 12,5 $ y 8 $; espejos en papel). Todo listo en el código (1-1-2027): el usuario pone el permiso y la clave del mando en el
  `.env`, lanza `deploy/setup_mando.sh`, despliega y enciende cada bot desde el panel de la web, según `docs/dinero_real_prueba.md`. Revisión a los 30 llenados de cada una y final el 31-03-2027.~~ **Hecho el 1-1-2027 a las 12:30** (105 $ cada uno sobre el saldo compartido, cupo 100 %, topes 26 y 17 $). Cazar mechas en pausa desde las 12:48 para dejar saldo a la micro (usuario).
- ~~**Mando del dinero real por órdenes**~~ **Hecho el 1-1-2027** (con panel en la web, petición del usuario), `docs/dinero_real_prueba.md`: `python -m edge_lab.real <orden>`
  en el VPS (estado, encender con capital/cupo/tope, pausar, parar con o sin cerrar, reanudar, aportar, retirar, rearmar, diario), que
  el bot lee en segundos sin reiniciar, apuntado en el diario, y las básicas también por Telegram. El permiso de dinero real se queda
  una sola vez en el `.env` (lo protege el freno). Sustituye a la tarea de abajo.
- ~~**Meter más dinero a un bot de verdad a mitad de prueba**~~ Hecho con el mando (aportar / retirar). (pregunta del usuario 1-1-2027). `EDGE_*_REAL_CAPITAL` solo fija el capital
  del primer día; después el bot crece o baja con lo que gana o pierde, y cambiar ese número ya no hace nada. Si se ingresan más USDC,
  los bots no los usan (solo crece su cupo). Hace falta un comando «aportar <estrategia> <$>» que sume al capital y al punto de partida
  del tope, y que quede apuntado en el diario. Se hace cuando el usuario quiera meter más.
- ~~**¿La cuenta real de OKX tiene las mismas monedas restringidas que la de prueba?**~~ **No** (1-1-2027, 00:24): la real deja las 14 probadas; solo restringe la de prueba (`docs/mechas_real.md`).
- **Plan maestro (31-12, `docs/plan_maestro.md`, §202):** fases 0-3 con puertas en números para pasar a real, aportar y apalancar. Decide el usuario si lo adopta y cuánto aportaría al mes (el Monte Carlo usa 0, 200 y 500 €). *Recalculado el 01-01-2027 con el dinero real (§7 del plan, `research/plan_real.py`), y cuánto haría falta para las acciones en real (≥ 200 $, cómodo 500 $, 5 de las 7 están en X-Perps). El usuario quiere ir viendo el cálculo con lo que hay en real.* *Página en la web desde el 01-01 (pestaña Dinero real, «El plan con el dinero real»): las puertas de la fase 1 → 2 con los datos reales, la cuenta frente a lo previsto y la previsión con el saldo de ahora (web/plan.json de `research/plan_web.py`; rehacerlo cuando cambie la simulación de la micro, p. ej. tras capital-v16-2).*
- **Apalancar las 7 de acciones (§201):** 1,5× con filtro de nervios pasa la regla con todos los costes (+16 %/año, caída −21 %); 2× solo con costes bajos. Decide el usuario al pasar a real; propuesta: empezar a 1× y subir a 1,5× si el papel confirma los costes. Cuentas de sueldo: el cuello de botella es el capital (con 200 €/mes, 15 años a 1,5×).

- ~~**¿Filtro de seguro por resultados en Intel y Tesla? (§189, 30-12):** no entrar si la empresa presenta resultados antes de la venta prevista.
  No hay pruebas de que gane (4 y 8 casos), pero quita la cola: la peor operación de Intel (−26 %) fue con resultados, y saltarse esas
  operaciones afecta al 0,6 % (Intel) y al 3,6 % (Tesla). Necesita un calendario de resultados con fecha previa. Recomendación de Claude: sí, como seguro.~~ *Decidido por el usuario (30-12): en papel.* Puesto en `ibs_hl_intc`, `rev_hl_tsla`, `ibs_kr_intc` y `rev_kr_tsla`: no compran si hay resultados hoy o la sesión siguiente (fecha de Yahoo; si no se lee, no se salta nada).

- ~~**30-12: cambiar las claves del .env del VPS**~~ *Hecho el 30-12 (usuario):* clave de OKX Europe nueva (leer y operar, sin retiro, atada a la IP del VPS; comprobada con okx_cuenta.py), token del vigilante y clave de FRED nuevos. Telegram no se cambia (decisión del usuario: no aparece en el historial).
- **Hacia marzo de 2027: la copia de la grabadora en GitHub pasará de ~5 GB** (~2 GB al mes). Decidir antes: guardar solo los últimos *En espera (usuario, 01-01-2027): «de momento la dejamos en stand-by».*
  N meses en la copia o mover lo viejo a otro sitio (de A4).

- ~~**¿Sigue funding extremo hasta el 17-02? (vigilante a177, 31-12):** ya no puede aprobar esa revisión: su peor caída llegó al −25,26 % y el límite es −25 %. Lo que más pesa es BTW, comprada a 0,422 y a 0,261 a las 15:54 UTC (−38 % sin contar el funding). Decide el usuario si sigue solo para reunir datos, como dijo el 24-12, o se cierra antes. La regla no cambia.~~ **Decidido (usuario, 1-1-2027): sigue en papel hasta el 17-02** para juntar datos, sabiendo que ya no puede aprobar (caída −25,3 % > −25 %). Sin avisos de Telegram.

### 1. Ahora, Claude (por este orden)
- **`auditor-aportes` (investigador, 02-01-2027), primero:** la columna «Cuenta» de la auditoría divide el último capital por el primero (`edge_lab/audit.py:208`) y cuenta los aportes como ganancia. Al bot **con dinero real** le da +1,24 % cuando va de 105 a 101,2 $ (−3,6 %), y a su espejo, +102,7 %. Medir contra `start_capital`, que el mando ya actualiza, y mirar si el panel, el resumen o el marcador hacen lo mismo.
- **`real-aparcadas-diario` (investigador y Claude, 02-01-2027):** la micro con dinero real tiene cuatro compras aparcadas (LIT, PENGU, VVV y XPL) que van −6,21 $; son ~86 $ de sus 105 y todas del mismo lado. El espejo va igual (−6,05 $). Mirarlo cada mañana hasta que se cierren; el tope de pérdida es 17 $.
- **`auditor-apartados` (investigador, 02-01-2027):** los registros apartados (`__demo`, `__apartado_…`) salen cada noche como «no apunta su capital». Que el auditor los salte.
- **Aviso de pérdidas a la vez (vigilante a181, 02-01-2027):** si una estrategia cierra varias pérdidas grandes juntas, `watcher.throttle` deja pasar solo la primera. Con la retirada de s006 avisó de −0,81 $ y calló la de BICO (−2,27 $) y otras tres. Un solo aviso por estrategia con cuántas, la suma, la peor y si es una retirada del torneo.
- ~~**Dos datos nuevos para `docs/datos.md` (investigador, 02-01-2027):** contado de Binance de 15 monedas con ancla, velas de 1 min, 01-2020 → 11-2026 (`research/ancla_despegue.py bajar`, ~30 s), y las señales de mecha de las 60 maduras, 01-2021 → 12-2022 (`research/mechas_cierre.py bajar`, ~2 min). Solo estaban en el contenedor: se pierden y se rehacen. Ese archivo no entra en la fusión automática.~~ Hecho el 02-01 (docs/datos.md §4).
- **Quitar del calendario la revisión de Binance del 02-01 (investigador, hecha el 02-01-2027):** Binance sigue llegando (resultado en `docs/palancas.md`). Falta borrarla de `edge_lab/reviews.py` y de la tabla de arriba en el mismo commit; el investigador no puede tocar `edge_lab/` en el PR que se fusiona solo.
- ~~**`auditor-vps-0101` (usuario y Claude; investigador, 01-01-2027):** la auditoría de esta noche no salió del VPS: ni está en la copia de las 04:57 ni en el panel, que sigue con la del 31-12. El mismo programa con los datos de la copia acaba sin errores, así que el fallo es de allí y desde aquí no se ve la causa (los datos de mercado no van en la copia y la máquina iba cargada: 5,4 con 4 núcleos). En el VPS: `cd ~/edge-lab && .venv/bin/python -m edge_lab auditar | tail -5`. Si falla, pasarle el error a Claude. El aviso de Telegram de la copia solo dice «el auditor falló»: que lleve también la última línea del error.~~ **Hecho (01-01-2027):** el usuario lo lanzó y salió `TypeError: _f() got multiple values for argument 'n'`: con la selección adversa mala (primera vez que pasa el umbral), el auditor le pasaba «n» dos veces. Arreglado en `audit.py`, con prueba. Ojo: que salte quiere decir que la selección adversa de las micro fue mala en las últimas 24 h; mirarlo en la auditoría de esta noche. Queda aparte lo de que el aviso de Telegram lleve el error dentro.
- **¿Cómo repartir el saldo entre cazar mechas y la micro en real? (usuario, 1-1-2027)** Cazar mechas aparta en OKX unos 72 $ en compras puestas que casi nunca se llenan y deja a la micro con ~3 $ (`docs/papel_vs_real.md` §3b). Opciones: (a) dejarlo así (la micro opera con lo que sobre); (b) cazar mechas con menos monedas o menos por compra; (c) compras con orden condicionada de OKX, que no aparta saldo hasta que el precio baja (leer antes la documentación: se llena peor en una mecha rápida); (d) subcuentas o más saldo. **Cálculo (01-01, con 105 $ cada uno):** cazar mechas tiene puestas siempre sus 11 compras, 103,8 $ (BTC 9,60 · ETH 9,43 · SOL 10,05 · XRP 10,19 · DOGE 10,41 · SUI 10,40 · LINK 7,35 · AVAX 5,51 · DOT 10,03 · NEAR 10,43 · ARB 10,42; el redondeo a contratos deja LINK y AVAX por debajo del 10 %). La micro, sin nada abierto, 3 monedas × compra y venta de 31,5 $ (90 % del capital entre 3, tope 1/3): 189 $ si OKX aparta por las dos órdenes de cada moneda, 94,5 $ si solo por la mayor (sin confirmar); con posiciones abiertas baja (lo abierto cuenta, sus ventas de salida no apartan). Juntos: 198-293 $ frente a 105 $ de saldo. Pendiente de decidir por el usuario tras este cálculo.
- **¿Hace falta más saldo en real? (usuario, 1-1-2027)** El espejo de la micro no se cambia: lo que opera el papel y el real no (sin saldo, `docs/papel_vs_real.md` §3c) es el dato. Medir tras unos días cuánto resultado se pierde por «sin_saldo» (real frente a espejo) y decidir entre más saldo, menos monedas a la vez o lotes más pequeños. Medir también con el diario si OKX aparta saldo por la compra y la venta de una misma moneda o solo por la mayor.
- **Micro con más monedas a la vez (usuario, 1-1-2027):** gemela en papel `market_maker_v16_xp6` (hasta 6 monedas, lote 1/6) desde el 01-01, regla `mm-xp-6-monedas`, revisión el 31-01. Ojo: no baja lo que aparta en OKX (sigue siendo el 90 % del capital por lado), solo lo reparte entre más monedas.
- **Bajar la probabilidad de perderlo todo (usuario, 1-1-2027; `docs/riesgo_ruina.md`):** «investiga con tranquilidad… sé imaginativa». Hecho: empresas de fondeo con cazar mechas, no viable (§218). Hecho también: techo de pérdida (§219, quita la ruina, no da velocidad) y put spreads de BTC (§220, no pasan con costes). Siguen (estado de cada una en la tabla de `docs/riesgo_ruina.md`): (1) repetir §219 con la lista de cada momento, (2) barrido de beneficios, (3) opciones: la cuenta las ve pero no las tiene activadas (opAuth 0); grabando libros hasta el 15-01, (4) puntos de exchanges nuevos, (5) capacidad de la micro: capital, comisión cero y más monedas en la cola, (6) cartera de motores, (7) la cuenta del objetivo (×2/×5/×10 antes de perder la mitad), (8) más ventaja por día: v23 y `hermanas-sector`. **Que no se pierda (petición del usuario, 1-1-2027, tarde).**
- **Memoria de la cola (usuario, 1-1-2027: «Arregla la memoria»):** **Ojo (02-01):** «salida 143» en un trabajo casi siempre es que pasó de su «mem» (systemd para todo el trabajo); montar-jj-d murió así con 800 MB y se relanzó como montar-jj-e con 2 GB. lectura.json no enseña todos los trabajos terminados: mirar `investigacion/<id>/fin` en la copia. hecho en `deploy/agente.sh`: la reserva de un trabajo es la «mem» de cola.json (bajable en marcha) y nunca menos de 1,5 × lo que usa; lectura.json enseña la memoria real. Las tres grabadoras bajan a 400 MB. **Entra cuando el usuario despliegue** (hay un commit [manual] pendiente). *16:10:* funciona (grabadoras 27-52 MB reales; `opciones-libro-1` arrancó a las 16:00). **El VPS tiene 7,6 GB** (5,3 libres): un trabajo de 6 GB no cabe nunca, así que el agente ya no reparte más que lo libre de verdad menos 1 GB. **Decisión del usuario (1-1-2027): no tocar el simulador («la simulación de la micro es súper importante») y correr las pruebas en el contenedor de Claude (16 GB).** Intentado el 1-1 a las 16:35 UTC en el contenedor: a los ~10 min el contenedor avisó de que la sesión se quedaba sin disco, memoria o tiempo, y se paró (junio-julio sí se comprobó: el tramo local da las mismas 2.862 operaciones que §202; una simulación de jj usa 2,4 GB). **Avance del 1-1 (19:10), solo diciembre, sin veredicto:** capital (con impacto): lo cerrado sube de +9,55 $ con 100 $ a +34,26 $ con 3.000 $ (×3,6 por ×30 de capital: no escala), y contando lo que queda abierto al final el resultado es ~0 con cualquier capital (+0,04 / −2,63 / −5,40 / −1,46 $). Comisión cero: cero GANA (+2,35 $, t día a día +5,29), lighter (0 comisión, 0,6 s) EMPATA (−0,05 $), lighter8 pierde (−15,1 $). Resultados en edge-lab-backup/investigacion/capital-dic-1 y comision-dic-1. **Octubre-noviembre (1-1, 20:00, §224):** lo cerrado sube de +22,5 $ con 100 $ a +91,1 $ con 3.000 $ (×4 por ×30 de capital; más de la mitad, de un día de AKE), y lo perdido no crece; el final va de +21 % a +2,8 %. Con dic: **no escala con 3 monedas**; con 300 $ se recoge la mitad de lo que da 3.000 $. Sigue capital-monedas-1. **Comisión cero con dic y on (1-1, 21:22, §225):** cero GANA (+6,9 $ en 3 meses con 100 $, 8 de 8 fases); lighter (0,6 s) GANA con objeción (+2,4 $, 5 golpes); lighter8 EMPATA en contra (caída −10 $). La comisión vale ~3 $/mes por cada 100 $; lo que decide es la grabación de Lighter (08-01). **capital-monedas-1 no arranca (23:00):** pide 4 GB y el VPS solo tiene 3,2 GB libres (el bot usa 0,3 GB y las grabaciones 0,14 GB: el resto es de otros servicios del VPS); arranca sola cuando se libere. *02-01, 05:40:* la memoria ya estaba libre (5,2 GB; a las 23:00 la tenían otros servicios del VPS: java con navegador, 0,9 GB, y la caché), pero `montar-jj-c` (5 a la vez, cpu 300) había cogido toda la CPU de la cola. Parado y seguido como `montar-jj-d` con 2 a la vez (lo hecho, 868 de 13.300 moneda-días, no se repite), para que entre capital-monedas-1; grabadoras a 100 MB reservados. **Desplegado el 01-01 por la noche:** el stop de respaldo (4 posiciones con su stop en OKX) y la v23_xp. Decisión del usuario (1-1, 16:50): diciembre y octubre-noviembre en la cola del VPS, de uno en uno con 4 GB (capital-dic-1, comision-dic-1, capital-on-1, comision-on-1). Después: jj cuando acabe montar-jj-c; sep (> 6 GB) no cabe en el VPS, queda para una sesión nueva de Claude. `comision-cero-2` no arrancará en el VPS (6 GB): sobra.
- **Opciones en OKX Europe (usuario, 1-1-2027; §220):** (a) hecho el 01-01: la cuenta las ve y la clave opera, pero **las opciones no están activadas** (`opAuth` 0): si se decide operarlas, el usuario las activa en la app; (b) grabando 14 días en la cola (`opciones-libro-1`, `research/grabar_opciones.py`: horquilla real, sesgo, llenados maker); (c) con eso, decidir si se prueba en papel la micro en opciones o vender spreads con órdenes maker.
- ~~**Inventario de datos (usuario, 1-1-2027):**~~ hecho en `docs/datos.md`; lo pequeño del contenedor, guardado en `research/datos/` (decisión del usuario).
- **Vigilar la selección adversa de las micro (Claude, 1-1-2027):** la auditoría del 01-01 dio −7,1 pb a los 60 s (809 ejecuciones, 52 % en contra), la peor con más de 50 ejecuciones; los 8 días anteriores, entre −2,9 y +3,9. Es la suma de todas las versiones en papel y un solo día (Año Nuevo, poca liquidez). Si pasa de −5 pb tres días seguidos, mirar la v16 en X-Perps por separado antes de seguir con la micro real. *02-01:* −4,7 pb (1.027 ejecuciones): no llega a −5, la cuenta de días vuelve a cero.
- **Apalancamiento de cazar mechas: veredicto rebajado (investigador, §216, 01-01-2027):** con la lista de cada momento, el 3× en calma deja sin dinero la parte que opera. Sigue en papel con sus 11 monedas fijas; no llevarlo a dinero real ni a una lista que se renueve sola sin `mechas-calma-maduras` (meses nuevos, diciembre de 2027).
- ~~**Dos secciones §209 en RESULTS.md (Claude, 01-01-2027, investigador):** la del investigador y la de la escalera llevan el mismo número. Renombrar la segunda a §209b y sus citas.~~ Hecho el 01-01-2027: la de la escalera es ahora §209b, con sus citas.
- **Volumen de las monedas de la v14 en X-Perps, cada mes** (1-1-2027): AXIS, CNPY y MINA existen en X-Perps pero casi sin volumen (AXIS 0,05 M$/día). Si pasan de 0,5 M$/día, el escáner de la v16_xp las elegirá solo; mirar si pasa (`docs/palancas.md`).
- **Lighter, comisión 0 (§213, 31-12):** (a) grabadora de libro de Lighter 7 días en la cola del VPS (spread y profundidad por minuto en
  los mercados de IBS, cazar mechas y micro); (b) con ese coste, repetir `volatilidad-contra-lighter`, `mm-lighter-cero` e `ibs-lighter`;
  (c) si algo pasa, papel en Lighter.
  **Simulador (§225, §229, 02-01-2027):** sin comisión y con la latencia de OKX, la v16 GANA con claridad (+10,76 $ en 3 tramos, ~2,4 $ al mes por cada 100 $); con la latencia de Lighter (0,6 s), EMPATA en contra (le cuesta LAB en junio-julio). Falta sep (`comision-sep-1`) y, sobre todo, los libros de Lighter.
  **(d) Hecho el 31-12: en papel en Lighter las 7 de acciones y cazar mechas (normal y calma a 3×), revisión el 15-04-2027.**
  (e) Dinero real en Lighter (no hecho): cartera nueva con USDC, clave ECDSA limitada a una lista de mercados (no puede retirar),
  y un módulo de órdenes firmadas; antes, decide el usuario. **(f) Hecho el 31-12: micro v16 en Lighter en papel (`market_maker_v16_lt`).**
  Bono de OKX Europa: la ronda abierta (8 % a 52 semanas, hasta el 11-01-2027) no admite España.
- **Apalancamiento en cazar mechas (§212, petición del usuario 31-12):** sin filtro, 2× o más acaba en ruina (desplomes de todo el mercado).
  Con el «filtro de calma» (no apalancar si BTC cayó > 1 % en 15 min o ya se llenaron otras monedas), 3× sin liquidaciones en 2023-26.
  (a) **En papel desde el 01-01-2027** (`cazar_mechas_xp_apal`, sí del usuario el 31-12); pendiente: (b) filtro de manías
  (`mechas-filtro-manias`); (c) liquidación con precio de marca (`mechas-precio-marca`); (d) comprobar en la documentación de OKX
  el margen aislado y el de mantenimiento de cada X-Perp.
- **Cazar mechas, regla escrita para elegir monedas (`mechas-regla-monedas`, investigador, §209, 31-12):** una versión gemela en papel con una lista que se rehace cada mes: las 20 más negociadas del mes anterior con ≥ 12 meses cotizando. La de ahora no se toca. Antes, sacar del papel cuánto cuesta de verdad la venta a los 60 minutos.
- ~~**Detalle de `research/cazar_mechas.py` (investigador, §209, 31-12):** ordenar las compras del mismo minuto por nombre y no por resultado; hoy entran primero las peores y la cuenta sale algo pesimista.~~ Hecho el 01-01-2027 (`sorted(..., key=(minuto, moneda))`). Las cifras ya publicadas con ese script eran algo pesimistas; no se han recalculado.
- **Otras maneras de operar (31-12, petición del usuario: «amplía horizontes, corto plazo, mucho %»):**
  (a) *Cazar mechas* (§205-206): **CONFIRMADA en 2023-2026** (+1,06 % por llenado, t 3,85; cuenta +32 %/año con caída −16 %, y escala). **En papel desde el 31-12** (OKX, X-Perps, Hyperliquid; revisión 31-03-2027). Repetida con el historial de OKX 2023-2026 (§207: +0,99 % por llenado, t 3,74). Stop medido (§208): un stop la destroza; el freno de 5 compras por hora reduce el riesgo a la mitad a cambio del 40 % de la ganancia. **Decide el usuario** el tamaño para el dinero real (10 %, 5 % o 10 % con freno). **Comprobación de riesgo para el dinero real hecha (31-12, `docs/mechas_real.md`, §211):** en X-Perps hay menos mechas y ganan la mitad (+0,51 % frente a +1,03 %, 46 compras); capital mínimo ~100 $. **Módulo real escrito (31-12, «Escribir el módulo»):** `edge_lab/wick_real.py`, apagado (`EDGE_MECHAS_REAL_MODE`, por defecto off), 6 tests. **(e1) hecho: ensayo en la cuenta de prueba 5 de 5 (31-12, 19:52, DOGE: compra post_only llenada, venta a mercado a los 2 min, cuadre a cero).** **(e2) encendida en la cuenta de prueba el 31-12 a las 20:05** (compras puestas en BTC, ETH, XRP, DOGE y AVAX; DOT, ARB, SUI y LINK restringidos allí por la normativa local, 51155; NEAR bajo el mínimo). Pendiente: (e2) unos días frente al papel; (e3) dinero real solo con su sí y `cazar_mechas_xp` aprobada. Los tres en papel en X-Perps desde el 31-12 (`cazar_mechas_xp`, `_xp_5`, `_xp_freno` y, desde el 31-12, `_xp_escalera`: 5 % a −3 %, 10 % a −5 %, 20 % a −8 %, §209b) para elegir con datos en la revisión del 31-03-2027. **Ojo (§209, investigador, 31-12):** con las 20 monedas más negociadas de cada momento gana la mitad por compra (+0,47 %), casi nada en la segunda mitad (desde finales de 2025), y la cuenta cae un 43 %; el −16 % es de una lista elegida en 2026. Tenerlo en cuenta al decidir el tamaño.
  (b) *Días de frenesí* (§204): indicio en oct-dic; repetir con dic-ene del historial.
  (c) *Seguir a las mejores carteras de Hyperliquid* (todo es público): ¿las cuentas que ganaban fuera de muestra siguen ganando, y se llega a tiempo copiándolas? Distinto de los fondos (§118, descartado). *31-12, investigador (§210): primera prueba con 1.200 cuentas, sin decidir por pocas válidas (+2,3 % por semana, t 1,2). Claude: poner en la cola `hl-carteras-1`: `python research/hl_carteras.py bajar {OUT} 10000 32 3`, 10 h, cpu 25; luego `medir` (`hl-mejores-carteras-grande`).*
  (d) *Primeras horas de un perpetuo nuevo*: spreads enormes y mucha gente; las micro con poco capital ahí (la capacidad no importa con 100 €).
  (e) *Liquidaciones en vivo como aviso* para (a) y para las micro (la grabadora ya las guarda; revisión 15-01).
  (f) *Mercados de predicción*: antes, comprobar si son legales desde España.

- ~~**`instrumento-retirado` (Claude, urgente; investigador, 31-12):** OKX ha retirado el perpetuo de INIT (última operación nuestra, el 30-12 a las 07:59 UTC; hoy la API dice que no existe). La v13-v21 y la v23 tienen ahí un corto de 10 INIT (~2 $). El precio guardado se perdió en el reinicio de las 09:32 y desde entonces `snapshot_equity` no apunta su capital y `_check_kill` (`market_maker_v2.py:637`) sale sin mirar el **freno del −20 %**. Los stops de las demás monedas sí funcionan. Funding extremo, s006 y s014 también tienen compras de INIT: se valoran al último precio y no podrán cerrarse a su hora (31-12 17:02, 01-01 15:01 y 02-01 01:00 UTC). Propuesta: (1) si un contrato ya no está en `public/instruments`, cerrar al último precio conocido, con el motivo «retirado»; (2) guardar en disco el último precio de cada posición; (3) leer `expTime` de `public/instruments` (la hora de retirada, según la documentación de OKX), no abrir en las 24 h anteriores y cerrar antes; (4) avisar si una estrategia activa pasa 1 h sin poder calcular su capital; (5) lo mismo en el módulo real, en Hyperliquid (`isDelisted`) y en Kraken; con tests. Al arreglarlo, apuntar el hueco de capital en `registry.py`: afecta a los días que cuentan en las revisiones del 19 al 29-01.~~ *Hecho el 31-12 (Claude, `edge_lab/retired.py`, con tests):* (1) cierre al último precio conocido con motivo «retirado» en las micro, el funding extremo y los sucesos; (2) precio de cada posición en disco; (3) `expTime` de OKX: sin abrir 24 h antes y cierre 1 h antes; (4) aviso tras 1 h sin capital; (5) OKX, X-Perps y Hyperliquid (`isDelisted`). El módulo real sigue a su papel, así que cierra solo. **Falta:** Kraken y el contado de OKX Europe (no se detectan aún). Hueco de capital apuntado en `registry.py`.
- **Retirados en Kraken y en el contado de OKX Europe (Claude, 31-12):** detectar también ahí los contratos y pares que desaparecen (lista de instrumentos de cada uno) y su hora de retirada si la dan.
- ~~**`auditor-abierto-lp` (Claude, 31-12, investigador):** el auditor dice que la liquidez cubierta tiene −402 $ abiertos y su cuenta está en 98,23 $. En `open_positions` (`edge_lab/audit.py`) lo cerrado se suma como `net_ret · qty · precio`, y en las operaciones de LP `qty` son unidades de liquidez, no monedas. Excluir las estrategias de LP o usar su capital.~~ *Hecho el 31-12:* el auditor ya no suma lo cerrado de la liquidez (con test).
- **Plan de escalado (petición del usuario, 30-12; `docs/escalado.md`):** «contemplar cómo escalaríamos cuando nuestro capital sea mayor, para
  seguir creciendo exponencialmente hasta donde podamos». Pasos: (1) medir la capacidad de cada estrategia y mercado: la v16 en la cola del VPS
  (`capital-v16-1` se cortó por memoria el 01-01; relanzado como `capital-v16-2` con 6 GB, y `comision-cero-2` igual), luego las demás micro y la v14; (2) interés compuesto hasta la capacidad; (3) por encima, repartir en más monedas, más
  mercados y más estrategias; (4) lote ligado a lo que se opera en cada moneda; (5) en vivo, vigilar los llenados en cada escalón de la escalera;
  (6) niveles de comisión que bajan con el volumen. Falta: el resultado del VPS y el dato «capital frente a capacidad» en el panel. *Usuario (30-12): «bien de momento», pero hay que probarlo e investigarlo más a fondo (literatura sobre capacidad y selección adversa incluida).* *Literatura leída (30-12, en `docs/escalado.md`):* la capacidad se mide en el margen (lo que añade cada dólar); llenarse fácil = salir peor (Binance, 2025); más tamaño, más lejos; cada exchange necesita su saldo. Ideas `mm-capas-tamano` y `mm-cola-tamano`, después de `capital-v16-1`.

- *31-12 (usuario):* la cola del VPS deja ya hasta 4 trabajos mientras la CPU pedida entre todos no pase de 400 % (antes 2 fijos: dos grabaciones ligeras tapaban los montajes). `capital-v16-1` va antes que `montar-jj-c`.
- **28-12, simulaciones en el VPS (D, en marcha):** `research/mm_replay/montar.sh` monta un tramo del historial en `~/agente/datos/historia/`
  (comprobado aquí: el día montado es idéntico al de diciembre) y `research/mm_dinamica/sim_tramo.sh` simula sobre él. En la cola: `montar-dic` falló el 28-12 (arrancó con el agente viejo y el python del sistema, sin numpy; las velas ya están bajadas)
  → `montar-dic-2`. Faltan unas 150 monedas por día en las velas: son las que no existían en diciembre (404), lo esperado.
  Falta: montar los otros tres tramos (jj, sep, on: ~25 GB) y lanzar las simulaciones desde la cola.
  *29-12:* por qué tarda tanto: el libro de 400 niveles de diciembre son **253 GB de descarga** (36,6 MB por moneda-día, 7.072
  moneda-días) que se descomprimen y se reducen a 3,5 GB, con 2 núcleos y prioridad baja. A las 13:20 iba por ~90 % (4,0 GB de 4,0 que
  ocupa al final aquí): unas 19 h en total. Los otros tres tramos tienen el doble de días cada uno: ~1,5-2 días por tramo. Hecho:
  `montar.sh` apunta su avance cada 10 min (los siguientes montajes) y `research/mm_dinamica/comparar.sh` compara una variante con la
  v16 en los tramos que haya montados y pasa el verificador, como un solo trabajo de la cola (Claude).
  *29-12, 17:40:* agosto-septiembre a ~265 moneda-días por hora (acabaría hacia el 01-01, dentro de su tope de 72 h). El usuario prefiere
  los tramos enteros a media muestra (29-12): se sigue igual.
  *29-12, 18:10:* el VPS tiene **4 núcleos** y ya va a carga 5,8 (los dos montajes a 2 núcleos cada uno). Más CPU solo cuando acabe diciembre
  (20:30): agosto-septiembre pasa a 3 núcleos y 5 moneda-días a la vez («cpu» y «parar» nuevos en la cola). Más que eso pediría un VPS mayor.
  *29-12, 20:40:* **diciembre montado entero** (7.073 moneda-días, 3,5 GB, acabó a las 19:47). Agosto-septiembre con 3 núcleos va a ~620 moneda-días por hora
  (antes 270): acabaría hacia el 30-12 por la noche. En la cola detrás: `montar-jj-b` (1 núcleo) y `montar-on-b` (3 núcleos). *30-12, 00:40:* agosto-septiembre (`montar-sep-2`) se cortó el 29-12 a las 20:37 UTC (salida 143, señal de parar; causa sin aclarar) con 1.716 de 16.567 moneda-días. Junio-julio (`montar-jj-b`) iba a 1 núcleo, a ~25 por hora: parado. Siguen: `montar-on-b` (1.568 de 17.455), luego `rpi-grabar-1`, `montar-sep-3` y `montar-jj-c`, que retoman lo ya hecho.

- **Documentación de OKX leída (§178, 29-12).** Salió lo siguiente (a, b y c son las tareas del grupo 1):
  *30-12, respuesta del soporte (§178):* al mismo precio las órdenes normales van antes que las RPI, así que el papel no pierde por eso; separación de las RPI: 2 niveles orgánicos o 20 pb del mejor precio contrario. (a) pasa a medir el flujo de la app para la oportunidad (b2). *30-12, noche (§190, avance de 8 h):* el flujo de la app va en contra de quien le vende (−12,5 pb a 60 s en las monedas de la v16, −1,7 pb en las grandes): de momento no hay ventaja en las RPI; repetir con una semana seguida antes de descartarlo. (b2) puede probarse antes en papel con la grabación: operaciones a precios con solo RPI = flujo de la app, y qué hace el precio después.
  (a) **Medir las órdenes RPI en la v16_xp (Claude, ya):** en las X-Perps, 23 de las 40 con más volumen tienen el mejor precio ocupado sobre todo por órdenes RPI, que no vemos (solo se cruzan con clientes de la app). Grabar `books-rpi` y `trades` de las monedas de la v16_xp unos días y contar cuántas de las ejecuciones que se apunta el papel caen con RPI a su mismo precio o mejor. *30-12:* `rpi-grabar-1` (5 días) no arrancó porque los dos huecos estaban ocupados; se paró `montar-jj-b` (1 núcleo, iba a tardar ~5 días) para dejarle sitio. Si son muchas, el papel de las X-Perps es optimista y hay que contarlo así. *30-12, 13:45:* `rpi-grabar-1` grababa las 15 X-Perps con más volumen y casi
  ninguna de la v16 (solo LIT). Grabador ampliado con las monedas del escáner de la v16 en X-Perps; `rpi-grabar-1` parado y `rpi-grabar-2` en
  su lugar (5 días); otra grabación de 8 h aquí para un primer resumen (`research/rpi_resumen.py`). Primera foto: las RPI se ponen un tick
  por delante del mejor precio normal, justo donde pone la v16 (al mismo precio vamos primero). Con 10 min no se mide el flujo; resumen con
  horas de datos hacia las 21:30 UTC.
  (b) ~~El usuario lanza `research/okx_cuenta.py`~~ *Hecho el 30-12 (§178):* **la cuenta puede poner órdenes RPI en las 274 X-Perps, a la misma comisión (0,02 %).** Siguiente: (b1) averiguar en qué consiste la «regla de separación» de las RPI (a qué distancia del mejor precio se pueden poner) y si cuenta la cola junto a las normales, con la documentación, preguntando al soporte o con una prueba de una orden mínima que no se llene; (b2) si cabe, una prueba real diminuta con órdenes RPI de 1 contrato (como la de latencia, la lanza el usuario) para ver cuántas se llenan y si el precio se vuelve en contra después; (b3) con la grabación de rpi-grabar-1, medir cuánto flujo de la app hay. Decide el usuario antes de cualquier orden que pueda llenarse. (b4) ~~Comisiones reales en el papel del contado~~ *hecho el 30-12 (decisión del usuario):* v10_spot e ibs_sp_soxl al 0,08/0,10 %.
  (c) *30-12:* el soporte no conoce el reparto del Booster: buscar el aviso o la página de la campaña en la app o la web (el usuario). En la API el programa se llama `x_perps_spot` (lo vio el usuario). Su consulta (`account/liquidity-booster-budget`) responde 404 en eea.okx.com incluso sin clave: aún no está publicada ahí, no es un problema de permisos. **Preguntar a OKX Europe (el usuario, por el chat de soporte) por el «X-Perps & Spot Booster» (`x_perps_spot`):** quién entra y cómo se reparte. Y si una cuenta particular puede poner órdenes RPI.
  Para el módulo real (grupo 4): `cancel-all-after`, `amend` con `cxlOnFail`, `expTime`, lotes, `system/status` antes de un mantenimiento, y probar la mecánica en el modo de prueba de OKX Europe (wseeapap).
  Algún día: GLP (comisiones de VIP 6-9 para market makers) cuando haya capital y volumen; `trades-all` para afinar la cola del papel; SBE no compensa hoy.

- ~~**a168 (vigilante, 30-12)**~~ *Hecho y revisado el 30-12:* una pérdida borraba la pausa de moneda del vigilante; arreglado con test (edfd0f8). Revisadas las 131 pausas del buzón frente al registro (copia del 30-12, 04:34): **desde el 20-12 solo la a162 se saltó** (INIT, v13 de Hyperliquid, 17 operaciones con +2,27 $ hasta la copia, y después el stop de −1,99 $ de las 08:26 que repuso la a167). Las 29 de los días 18 y 19-12 se saltaron sobre todo porque las pausas se perdían al reiniciar (arreglado el 19-12 con restore_coin_pauses), en estrategias ya archivadas casi todas.

- **`mm-tras-stop-40` (Claude, §180, 30-12):** los dos stops del 40 % de BANANA en la v16 de Hyperliquid. Probado (§180): A sin efecto; B empata según el verificador, pero solo quita ganancias (ninguna operación que se salta era una pérdida). Decisión del usuario (30-12): B fuera de papel. Se reabre con más casos de golpes (junto al cerebro, §181).

- **`cerebro-v16-aparcadas` (Claude, 30-12, regla fijada):** el cerebro apunta ya las entradas de la v16 (vivo_v16). Paso 1 hecho (§181): NO PASA; las aparcadas no cuestan, lo caro son los stops (6 casos). Paso 2: en vivo, hacia el 20-01, con el objetivo en los golpes caros y la puntuación para el tamaño.

- *30-12, noche (Claude, a petición del usuario):* repasado. Con lo del libro de OKX no queda más (A §182, B §187). Lo que falta es información de fuera del libro en vivo, y hoy hay 82 moneda-horas de las v16 con 1 sola mala: regla fijada (`cerebro-hora-vivo`) y revisión el 25-01-2027 con ≥ 30 malas. Lo graba todo ya la grabadora (interés abierto, liquidaciones, libro) y el leadlag (Binance): no hace falta tocar el bot.
- **Cerebro replanteado (usuario, 30-12; `docs/cerebro_replanteo.md`):** los cinco intentos fallan porque preguntan «¿esta operación sí o no?» y los golpes caros son 5 de 312 moneda-días. Propuesta: (A) cerebro del escáner, que elige dónde cotizar con decenas de miles de casos; primero se comprueba si la moneda buena una hora lo sigue siendo la siguiente. (B) Cerebro del peligro, empezando por las 131 pausas del vigilante. (C) Salida de las aparcadas con datos en vivo. Empezado por A (usuario, 30-12): **no pasa** (§182). El spread de 12 pb ya separa las horas desastrosas, y un modelo con el libro no lo mejora. El cerebro espera a las variables en vivo (Binance, liquidaciones; 06-01 y vivo_v16). Propuesta: el mismo filtro en más mercados. **B, el peligro (usuario, 30-12, §187): NO PASA como cerebro** (un modelo no mejora la regla simple), **pero la regla simple tiene mucha señal:** tras una hora con un rango ≥ 11,5 %, la siguiente también lo es el 42 % de las veces (frente al 2,6 %). `mm-pausa-tras-bandazo` en el simulador (jun-jul): **pierde**, solo quita ganadoras (−1,26 a −3,54 $, 0 de 4 fases). Las horas movidas son las que dan dinero a la v16; lo que haría falta es prever la dirección, con datos en vivo.

- ~~**`mm-mas-mercados` (Claude, §183, 30-12)**~~ **Hecho el 02-01 (§183):** pasan Kraken (0,52 monedas por minuto), OKX Europe (0,86) y OKX global (0,89); Hyperliquid 0,06 y Bitstamp 0 no. Binance (4,2) y Bybit (6,2) solo como dato: **volver a mirarlos si obtienen licencia en España**. La v16_kr sigue en papel (29-01); una cuenta de Kraken la decide el usuario.

- **Vídeos de TikTok sobre trading con IA (usuario, 31-12):** el usuario pasa capturas y enlaces; Claude los analiza (herramienta: `$S/video.sh <enlace> <nombre>`, fotogramas sin audio).
  (1) *Ryan's Trading, NQ con Tradecopia:* trading a mano de futuros del Nasdaq copiado a varias cuentas de empresas de fondeo («prop firms»). No hay regla que copiar. Lo aprovechable es la **palanca del capital de fondeo**: pagar una cuota fija por operar una cuenta de 50-150 k$ con un tope de pérdida (solo cobra ~7 % de los que lo intentan, FPFX 2024). Sirve solo con una ventaja probada en futuros dentro del día, y casi todas obligan a cerrar antes del cierre, así que la IBS (que duerme fuera) no encaja. Pendiente: mirar qué empresas permiten automatizar, aceptan residentes en España y dejan pasar la noche.
      *31-12, primera búsqueda (blogs de comparación, muchos con enlaces de afiliado: pistas, no hechos):* dejan bots FundedNext Futures, Lucid, Topstep (por su API, fuera de la cuenta en vivo), Tradeify y MyFundedFutures (bots propios, no comprados) y Bulenox; los prohíben Apex, Take Profit Trader y Top One. España no sale en las listas de países vetados de los agregadores, pero nadie lo confirma empresa a empresa. Lo que encaja es algo dentro del día sobre NQ/ES, y hoy no tenemos ninguna ventaja así en índices (§196 y rango de apertura, descartadas). El negocio de estas empresas son las cuotas de examen y la «cuenta fondeada» suele ser simulada. **Conclusión: aparcada hasta tener una ventaja intradía probada;** entonces mirar en la web de cada una bots, España, pagos por SEPA y reglas de caída diaria.
  (2) *TradingCalls, bot de memecoins en Solana («de 183 $ a 6.377 $»):* copia «carteras listas» con filtros de estafa. Son 30 operaciones, con nombres de monedas que parecen de mentira, y estas cuentas viven de comisiones de bots (Trojan, GMGN). Datos: el 98,6 % de las monedas de pump.fun acaban en estafa o desplome (Solidus Labs 2025) y solo el 0,4 % de las carteras ganó más de 10 k$ (Dune). Copiar carteras lo explotan bots que se adelantan (arXiv 2601.08641). Para nosotros: territorio de baja prioridad (custodia propia, competir en velocidad con bots en Rust). Lo aprovechable es la lista de filtros (compras agrupadas, liquidez sin bloquear, cartera del creador > 5 %, ticker copiado) como **dato de suceso**, y medir antes de nada con datos públicos de la cadena si una regla fija de «comprar las que pasan los filtros» tiene esperanza positiva tras comisiones.
  (3) *wavaai.feeds, «One-Person AI Hedge Fund» (prompt «filtrado» para Claude Code):* un equipo de 7 agentes, 4 regímenes (calma, rango, nervioso, caída libre) con una estrategia de manual por régimen, freno de emergencia, prueba walk-forward de 5 años contra comprar y mantener, VPS, Telegram, revisión nocturna con «apply 1/skip» y 30 días de papel. No trae ninguna ventaja: es la estructura, y edge-lab ya tiene casi toda (investigador, vigilante, verificar.py, papel, kill). Dos cosas para mirar: (a) ~~comparar contra comprar y mantener~~ hecho el 31-12 (§197): en dinero, mantener gana en QQQ, SMH y Tesla; en caída y en 2022 ganan las estrategias; el bote compartido, descartado; `acciones-capital-parado` probada (§198): ninguna variante pasa; queda como palanca cobrar interés por el efectivo parado (+2,8 puntos al año en papel) y como duda que las 7 rinden poco en 2011-18 (posible elección por los últimos años); (b) ~~un *hook* de Claude Code que bloquee las órdenes reales~~ hecho el 31-12: `.claude/hooks/sin_dinero_real.py` frena a Claude (esta sesión, investigador y vigilante) si intenta poner un `EDGE_*_MODE=real`, quitar la marca de cuenta de prueba de OKX o entrar al VPS por ssh. Pendiente: que el bot mismo exija una comprobación de riesgo antes de su primera orden real (la otra mitad de la idea).
  (4) *Lee, oro en MT5 (+5.705 $ en un día):* los precios son reales (comprobado con xyz:GOLD de Hyperliquid), pero compra en el mínimo del día y vende en el máximo, con «Deposit 0,00»: día elegido o cuenta de demostración; el formato es el de la venta de «bots de oro». Nada que copiar; el oro está a mano en Hyperliquid si algún día queremos probar ideas allí (baja prioridad).
  (5) *trading.calls, «dejé a mi bot operar de noche con una regla»* (la misma cuenta que el 2): una pantalla con 4 exchanges a la vez, 20-25× y «Grok Dip». **Precios falsos:** pone DOGE 0,0431-0,0436 y HYPE 54,8-55,7 el 17-12 a las 00 h, cuando HYPE iba a 63-65; esa pareja solo se dio el 05-12. Es una maqueta. Nada que copiar.
  (6) *keyzecom, «You can't make a trading bot with Claude» («LIT Data Farm»):* un panel hecho con Claude que etiqueta los patrones de «smart money» / ICT (bolsas de liquidez, barridos, FVG, order blocks, rupturas de estructura) en futuros de índices: 98 días, 5 instrumentos, 240 mil sucesos, con un «libro de resultados» y las entradas que vio y no tomó. **No enseña ningún resultado.** No hay ningún estudio independiente que muestre ventaja en ICT/SMC; solo backtests de vendedores (y en un paseo aleatorio el 83 % de los FVG se «rellenan»). Lo bueno es el método (apuntar todas las entradas, también las no tomadas). ~~Prueba del barrido de liquidez~~ hecha el 31-12 (§196): pierde y no supera a los días barajados.
  (7) *trading.calls otra vez, «Wake up.» con «Claude Opus 5.6 / decision log»:* de 150 $ a 3.441 $ (+2.194 %) en una noche, con 10-40× en BTC, ETH, HYPE y DOGE. **Ninguna hora de noviembre ni de diciembre cuadra** con sus cuatro precios a la vez (Hyperliquid), y la letra pequeña de abajo parece decir «simulated session · demo fills · not financial advice». Maqueta. Nada que copiar.
  (8) *alxcooks_off, «mi mayor ida y vuelta del año»:* un streamer compra 11,11 SOL de una memecoin recién creada («tst», a ~2,8 k$ de capitalización) en el terminal padre.gg, ve llegar la subida a ~130 k$ (+300 SOL sobre el papel) y acaba con +80 SOL porque vende tarde y por partes (al final «all orders have failed»). La ventaja real es ser **KOL**: su público compra después que él. No es repetible para nosotros. Nada que copiar.
- **Las 7 de acciones, ¿elegidas por los últimos años? (§198, 31-12):** con 1/7 fijo cada una rinden +3,5 % al año en 2011-18 (Sharpe 0,41) y +23 % en 2019-26 (1,47). ~~Revisar cada una por mitades~~ hecho el 31-12 (§199): no es elección a dedo (los umbrales vecinos dan lo mismo y las 7 ganan en las dos mitades); la diferencia la explica la volatilidad (más nervios, más ganancia). Solo Intel bate a mantener en las dos. ~~Probar `acciones-solo-con-volatilidad`~~ hecho el 31-12 (§200): empate; baja la caída de la cartera (−16,5 → −12,7 %) y con 20 pb sale mejor, pero solo mejora en 2 de 7 valores. **En papel desde el 31-12 (decisión del usuario):** las 7 gemelas `_vol`, revisión el 31-12-2027. Y una palanca: dónde poner el efectivo parado para que cobre interés (en Hyperliquid no cobra).

### 1b. Ahora, el investigador

- ~~**`mechas-cierre-hondo` (investigador, §222, 01-01-2027):** comprar a mercado solo si el minuto cierra un 3 % o más abajo.~~ *Hecho el 02-01-2027 (§226):* empate, no pasa. Repetir en diciembre de 2027.
- **Precio a los 0,3, 1 y 3 s de cada mecha en X-Perps (Claude, §223, 01-01-2027):** que el papel de cazar mechas lo apunte, para saber si allí el rebote es tan rápido como en Binance.
- **Repetir `mechas-descuento-indice` (investigador, §222), diciembre de 2027.**
- ~~**`datos-indices-minuto` (investigador, 30-12, tarde):** velas de 1 min del S&P 500 y el Nasdaq 100 con muchos años, para ideas dentro del día en índices (en Hyperliquid cuestan ~1 pb de spread o menos). Primero, comprobar en Dukascopy que existen y desde cuándo; después, un subcomando para `research/recolectar.py` en un PR aparte, para el usuario.~~ *Hecho el 30-12 por Claude:* `research/indices_minuto.py histdata <carpeta>` baja de HistData (gratis, un zip por año, ~3 min en total) **S&P 500 desde 11-2010 y Nasdaq 100**, por minuto: 4,7 y 5,3 millones de velas. Es el mismo dato que Dukascopy (comparado minuto a minuto en noviembre y julio: diferencia 0,0); las horas van en hora de Nueva York con cambio de verano (no como dice su documentación). Dukascopy también sirve (`bajar`, desde 2013-2014) pero aquí va a ~37 s por día. Huecos: 2023 tiene unas 60 sesiones sin datos (de febrero a julio, en trozos de una semana); HistData llega hasta el 13-11-2026. No hace falta subcomando del VPS: baja desde cualquier sitio.
- ~~**Ideas dentro del día en índices (investigador, siguiente):** con esos datos, probar las clásicas en el S&P 500 y el Nasdaq 100 con los costes de Hyperliquid (~1 pb de spread + comisión): impulso de la última media hora (Gao, Han, Li y Zhou 2018), la primera media hora que predice la última, rangos de apertura, y la vuelta tras un movimiento fuerte del día. Apuntar cada una en ideas.json con su regla antes de probarla. Ojo con los huecos de 2023.~~ *Hecho el 30-12 (§191): las tres pierden con costes, en los dos índices y en las dos mitades.* Con orden límite (§194, petición del usuario): peor, porque la límite solo se llena en las roturas que fallan. `idx-gamma-ultima-media-hora` (§192), probada fuera de EE. UU.: pierde en DAX, FTSE, Nikkei y Euro Stoxx. Queda solo mirarla una vez al año en el S&P 500 con datos nuevos (desde 12-2026).
- ~~**`funding-acciones-misma` (investigador, §173, 29-12):** la misma acción en Hyperliquid y en las X-Perps de OKX Europe (o Kraken).~~ *Hecho el 30-12 (§179):* con OKX Europe pierde; con Kraken queda en positivo pero no pasa.
- **`funding-acciones-kraken-nuevas` (investigador, §179, 30-12), julio de 2027:** repetir la pareja Hyperliquid-Kraken solo con semanas desde el 05-01-2027. Regla fijada; no mirar antes.
- **Latencia con OKX en un momento movido (Claude, §177, 30-12, investigador):** repetir `research/okx_latencia.py`, que se midió con 10 órdenes por tipo.
- *30-12, noche (§193, avance de 9 fotos):* con la bolsa abierta, Hyperliquid 1,6 pb de mediana (0,4-1,1 en QQQ, SOXL, Intel y Tesla), Kraken 5,5 y X-Perps 17,4 (QQQ 4,9, SOXL 2,8, Intel 7,1, Tesla 8,3, **Corea 24**). Repetir con una semana de enero (grabación relanzada en el contenedor, 24 h); para el dinero real pesa a favor de Hyperliquid (sin MiCA: decide el usuario en las revisiones). ~~Arreglar el volumen de Hyperliquid en el resumen (sale 0).~~ *Hecho el 31-12* (las fotos nuevas lo traen: Nasdaq-100 306 M$ al día, Tesla 12,6 M$, Intel 8,5 M$).
- **Spread de las acciones de Kraken y OKX Europe con la bolsa abierta (investigador, §179, 30-12):** medirlo en una tanda de tarde. Hoy solo hay una foto de madrugada. *30-12, 14:39 (Claude, pedido por el usuario):* `research/spread_acciones.py` grabando cada 10 min durante 8 h
  (abierta y cerrada) en OKX Europe, Kraken y Hyperliquid. Primera foto con la bolsa abierta, spread completo mediano: **Hyperliquid 3,8 pb**
  (XYZ100 0,4, TSLA 1,5, INTC 1,6, EWY 2,4, SOXL 3,8), **Kraken 9,7 pb** (QQQ 4,4, TSLA 11,8), **X-Perps más ancho** (QQQ 9,9, SOXL 8,1,
  TSLA 14,4, INTC 20,9). Resumen con abierta frente a cerrada hacia las 22:40 UTC. *17:55:* el contenedor de Claude se reinició y las tres
  grabaciones de aquí (acciones, RPI y mercados) se habían parado a las 13:54 y 14:39: relanzadas (acciones 4,5 h, RPI 6 h, mercados 30 h).
  En el VPS, `rpi-grabar-2` no leía las monedas de la v16 (el panel público no contesta a la propia máquina): arreglado (lee el state.json
  local) y relanzado como `rpi-grabar-3`.
- ~~**`calendario-resultados` (investigador, §106):** ¿pierden más las IBS de acciones sueltas (Intel) con resultados en la ventana? Regla antes.~~ *Hecho el 30-12 (§189): NO CONCLUYENTE (4 casos en Intel, 8 en Tesla); la peor operación de Intel (−26 %) fue con resultados.* Pasa al grupo 0: ¿filtro de seguro?

### 2. Esperando datos (sin fecha fija)
- **`mechas-calma-maduras` (investigador, §216, 01-01-2027), diciembre de 2027:** el 3× en calma solo en monedas con un año o más, con meses nuevos. Regla fijada.
- **Repetir en diciembre de 2027 sin tocar la regla (investigador, 01-01-2027):** `mechas-arriba` (§215) y `funding-hl-lighter` (§217, mirando aparte las acciones).
- **Elegir sitio por el funding (Claude, §217, 01-01-2027):** si algún día una estrategia de varios días puede operar en Hyperliquid o en Lighter, abrir donde el funding le favorezca. Mirarlo en la revisión de Lighter del 15-04.

- **`mm-v16-spread-16` (Claude, ~27-01, §185):** la v16 con spread mínimo de 16 pb, una sola vez, con el historial del 26-12 al 25-01. Regla fijada.
- **`funding-soxl-soxs` (investigador, §154, 28-12):** SOXL y SOXS a la vez, cobrando funding; ≥ 60 sesiones desde el 29-12 (finales de marzo de 2027). Regla fijada.
- **`dinero-nuevo-dos-puertas` (investigador, §153, 28-12):** largo en BTC solo con las dos señales altas; semanas desde el 04-01-2027, repetir en 01-2028.
- **`mm-liq-previa` (Claude, ~27-01):** no entrar si acaban de liquidar a otros del mismo lado (5 min). Pista en la exploración (6,8 % de
  golpes frente al 2,1 %, pero con solo 5 golpes); regla fijada; prueba con el 26-12 al 25-01.
- **`edad-filtro-cortos` y `posicion-filtro-euforia` (§83, §87, §94):** cuando s010, s011, s012 y s015 sumen ≥ 60 sucesos; comparar s016 con
  s012 y s017 con s015. A la vez, `corea-control-subida` (§85): s010-s012 frente a monedas que subieron lo mismo sin Corea (≥ 30 sucesos).
- **s007 y s008 (altas de Binance y Upbit en el contado de OKX Europe, §50):** con ≥ 40 sucesos, por las reglas del torneo, frente a
  s001 y s002 en Hyperliquid.
- **`retirada-contado-24h` (investigador, §146, 27-12):** corto de 24 h tras una retirada del contado de Binance, solo con avisos desde el 28-12-2026
  (≥ 30 monedas; recuento en 06-2027). Regla fijada.
- **`venta-forzada-segundo-dia` (§100):** con ≥ 30 sucesos desde el 01-12-2026 (regla fijada).
- **`prima-corea-corto` (s012) y `prima-coinbase-corto` (s015, s017):** revisión con ≥ 30 sucesos. s015 y s017 abren la misma operación:
  contarla como un solo suceso (auditoría del 25-12).
- **Noticias (H1-H4):** con ≥ 30 sucesos por hipótesis (calendario: 15-01).
- **Días de frenesí (`mm-dias-frenesi`, §131):** con ≥ 10 días así (bajar diciembre y enero de OKX, ~mediados de febrero), fijar la regla
  con agosto-noviembre y probar con diciembre-enero. Y el «tiempo hasta llenarse» como variable del cerebro.
- **Libro de 5 niveles (`mm-libro5-segundos`, §122):** mediados de enero, con ≥ 3 semanas de grabadora: dirección a 10-60 s y si quitar la
  orden del lado amenazado mejora la v14. Y el filtro de golpes con el libro (§104), cuando haya cientos de golpes (~03-2027).
- **Kraken:** si el gemelo da buenos números (revisión 18-01), abrir cuenta sin ingresar para ver si activa derivados en España.
- **Horas de datos de EE. UU. (§65):** cuando haya meses de operaciones, ¿pierden más las micro esas horas?
- **Volatilidad como filtro (20-12, del descarte del régimen):** tendencia solo en calma, sucesos de caída solo en nervioso; con los meses de 2027.
- **Avisos de Upbit como filtro de riesgo de las micro (§53b, §60):** revisar en 2027 (Upbit avisa mucho más desde 2025); incluye no abrir largos de sucesos con etiqueta de riesgo de Upbit o Bithumb.
- **Upbit 429:** si tras noches tranquilas siguen los 429 del lector de sucesos, leer altas y etiquetas desde la API oficial (21-12).
- **El cerebro decide la salida de las posiciones aparcadas (`mm-cerebro-aparcado`, petición del usuario 27-12):** con solo las velas no
  pasa (§136). Se reintenta con las posiciones aparcadas reales de la v16 y la grabadora cuando haya ≥ 100 (~febrero, Claude). Aviso de §136:
  en general aguantar ≈ salir, así que la v16 hay que juzgarla por su papel (27-01).
- **Aviso de desplomes con los datos nuevos (Claude, finales de enero):** liquidaciones, 5 niveles y Binance en vivo de la grabadora, para subir la precisión hasta que salir al avisar compense (§149).
- Comprobar con el tramo de enero la hipótesis de §161 (bajada brusca con el OI de Binance subiendo ≥ 2 % → sigue cayendo en 72 h); regla ya fijada en mm-oi-sacudon. El OI de OKX ya se graba cada 5 min (tabla oi_5m de la grabadora, desde el despliegue del 29-12); falta el de Binance en vivo (`leadlag.py`) si hiciera falta (Claude, 29-12).
- Con el tramo de enero: seguro de la v23 al 7 % frente al 5 % (regla fijada en §164; si el 7 % no pierde, se cambia la v23) (Claude, 29-12).
- **Tope de aparcadas por lado (de §156-157, punto c):** con el tramo de enero, repetir el tope por lado (no abrir más cortos con cortos
  aparcados). El tope entre estrategias (punto b) no se hace: corrección del usuario del 29-12 (son experimentos en papel).

### 3. Notas para las revisiones con fecha (por fecha; se miran en esa revisión)

- **14-01 y 19-01, CNPY en la v4 (vigilante a179, 01-01-2027, con a138 y a172):** stop de −11,4 % (−3,41 $) a las 18:57 UTC. El registro confirma la compra a las 17:48, dos minutos después de un salto: el freno de la v12 la habría evitado. Contar también las ganadoras que quitaría y cuánto se pasa el stop del 10 % en caídas de un minuto. Un caso.
- **14-01, v4 en acciones a la apertura de EE. UU. (vigilante a176, 31-12):** segundo caso (sigue a a155 y a `mm-apertura-eeuu`, que dejó fuera la v4 y la v12). CYPH saltó de 21,37 a 22,77 en dos minutos y cayó a 19,92; stop de la v4 a −10,4 % (3,11 $) tras nueve ganadoras de +0,1 a +0,2 %. Contar lo que gana y pierde la v4 en acciones en la primera media hora, con la regla fijada antes. Dos casos.
- **23-01, POPCAT en la v13 de Hyperliquid (vigilante a172, 31-12, sigue a a169):** la compra acabó en stop, −10,2 % (3,36 $), a las 06:48 UTC. El freno de la v12 (velas de 1 min con rango ≥ 3 % en la media hora anterior) la habría evitado, al contrario que en INIT y BANANA. Al medir la idea de a169, comparar con ese freno y contar también las ganadoras que habría quitado. Un caso.
- **17-02, compras con euforia coreana en funding extremo (vigilante a174, 31-12, sigue a a118):** MINA, comprada a 0,04716 en plena subida; a las 10:24 tenía una prima del +46 % en Bithumb y el precio había caído un 6,8 %. Añadirla a los casos de a118 y mirar en lo grabado qué prima tenía al comprar.

- **23-01, v13 y v16 de Hyperliquid tras un alta en Corea (vigilante a169, 31-12):** POPCAT subió de 0,026 a 0,033 con su alta en Upbit (04:28-04:45 UTC). Las dos hicieron varias operaciones ganadoras y se quedaron
  compradas a 0,02988 después de las 04:56 (−2,80 y −2,45 $ sin cerrar a las 05:32), con la s010 corta en la misma moneda. Medir, con la regla fijada antes y contando lo que se dejaría de ganar, si conviene no abrir largos en las 24 h
  siguientes a un alta en Upbit o Bithumb (§63, §64). Un solo caso.
- **17-10-2027, VIX alto → SOXL (investigador, §195, 31-12):** separar las operaciones según la curva del VIX (VIX por encima o por debajo de VIX3M). Solo informativo: con 12 operaciones no decide nada.
- **Repetir en 12-2028 con la misma regla:** `vix-curva-invertida` (§195).
- **Calibrar el simulador con la v13 real (`mm-sim-calibrar`, §132), ~06-01, Claude:** bajar el historial de OKX del 24-12 al 05-01 y
  comparar día a día con la v13 en papel. El 24-25-12 el simulador dio +3,72 $ y la real −7,99 $.
- **¿Llegarán con datos las v14-v21 a sus revisiones del 26 al 28-01? (investigador, 28-12):** (corregido el 28-12: sí operan, 20 cerradas cada una) contar sus operaciones el 07-01; si son pocas,
  proponer al usuario mover las fechas antes de mirar resultados.
- **23-01, v13 y v16 en Hyperliquid, negociación repartida (vigilante a160 y a161, 29-12):** BANANA (stop de −7,6 % en un corto, unos 3 €) tenía 1,1 M$ en 24 h, pero 0,7 M$ de un solo salto, y
  34 de los 60 minutos anteriores sin ninguna operación; el freno de la v12 no lo habría evitado. Medir, con la regla fijada antes de mirar, si el escáner debe exigir un mínimo de minutos con
  operaciones o de volumen sin contar la mejor hora, sumando lo que se dejaría de ganar. Es un solo caso (investigador o Claude).
- **23-01, cortos de la v16 de Hyperliquid en una moneda disparada (vigilante a164, a165 y a166, 30-12):** dos cortos de BANANA perdidos en menos de 10 h: −25,8 % (−7,74 $, del 29-12 a las 06:21 a las 19:10
  UTC) y −40,5 % (−4,11 $, del 30-12 a las 03:15 a las 04:43). Tras el primero volvió a abrir a los 21 minutos. Medir, con regla antes y contando lo que se dejaría de ganar, si conviene no ponerse corto en una moneda que ha
  subido mucho en 24 h o esperar más tras un stop del 40 % (§107 midió pausas, no con este stop). Una sola moneda, no una prueba. Corrige a a160: la v16 sí perdía en BANANA, pero lo tenía abierto.
- ~~**Aviso del vigilante con lo abierto por moneda (Claude, vigilante a166, 30-12):** la tabla que ve solo cuenta lo cerrado, y por eso no pausó BANANA en la v16 de Hyperliquid.~~
  *Hecho el 30-12 (Claude):* lo que el vigilante recibe al despertar lleva una tabla nueva, «ABIERTO AHORA EN LAS MICRO», con cada posición
  sin cerrar de lo más en contra a lo menos (%, dólares, entrada y precio de ahora). Con test. Sigue sin despertarlo una posición abierta en
  contra: eso sería otra regla (proponerla si en enero se repite lo de BANANA).
- ~~**El auditor no debe vigilar estrategias archivadas (Claude, 30-12, investigador):** avisa de que la adaptativa «no apunta su capital», pero está archivada desde el 28-12.~~ *Hecho el 30-12 (Claude):* las que tienen foto en `research/archivo/` no se miran (con test).
- ~~**`research/investigador/datos.py` tarda más de dos minutos (Claude, 30-12, investigador):** guarda en disco fila a fila. Con `PRAGMA synchronous=OFF` y `journal_mode=OFF` al reconstruir (la base es desechable) tarda 2 segundos.~~ *Hecho el 30-12 (Claude): 3,7 s.*
- **13-01 y 23-01, INIT en Hyperliquid (vigilante a159, 29-12):** quinto y sexto stop de la v13 de Hyperliquid (28-12 a las 23:02 y 29-12 a la 01:40 UTC). Por las velas, el freno de la v12 no
  habría evitado el último: comprobarlo con el registro. Medir, con regla antes, si compensa no operar monedas «en vigilancia» en Upbit. La v16 de Hyperliquid no es un contraejemplo: gana 3,35 $ cerrados en INIT y pierde 5,43 $ abiertos.
  *30-12 (a162 y a163):* séptimo stop (−10,2 %, −2,21 $): compró a las 02:02 UTC, 19 minutos después de acabar la pausa, y esta vez fue una bajada lenta de dos horas. Medir también no operar la moneda mientras siga «en vigilancia», en vez de encadenar pausas de 24 h.
- **13-14/01, avisos de Corea y micro v2-v10:** INIT (a085 y a117: stops con Upbit «en vigilancia» y Bithumb «precaución», también en
  Hyperliquid), monedas con varias etiquetas a la vez (a079, HOME), repetir `research/mm_funding.py` (§86) y `research/mm_upbit.py` (§60).
  INIT otra vez (a154, 27-12: −10,4 % en la v13 de Hyperliquid tras recomprar con la moneda cayendo un 11 % en 12 min): medir si el freno de
  la v12 (3 % en 30 min) lo habría evitado y cuánto se dejaría de ganar.
- **Desplegar el cambio de la grabadora (usuario, con el próximo despliegue):** graba el perpetuo global de las X-Perps de la v10_xp
  (`mm-precio-separado`, §142). Las X-Perps pasaron su revisión del 28-12 (10 monedas), pero la v10_xp pierde: la clave parece ser no
  entrar cuando la X-Perp está muy separada del global. Prueba el 17-01 (Claude). *29-12:* ya desplegado y grabando; queda solo la prueba.
- **19-01, v12:** qué monedas y horas tumbaron la v3 y la v10 (detenidas el 23-12; no se reabren a mano), JELLYJELLY (a094), DGAI (a104) y GPRO (a157, 28-12: corto
  contra una subida de varias horas, abierto quizá justo al soltarse el freno; stop de −10,1 %, unos 0,27 $. Comprobar la hora y medir, con regla antes, si conviene evitarlo).
- **23-01, relevo en las X-Perps de OKX Europe (decisión del usuario 29-12: la v10_xp archivada):** tras el examen de la v13, proponer
  qué versión (v13-v24) pasa a medir en las X-Perps; su escáner sigue en marcha (Claude).
- **23-01, v13 y v13 en Hyperliquid:** funding real con `research/mm_hl_funding.py` (decisión del usuario: no se toca la versión), STRN
  frente a la v12 (a138), repetir `research/mm_euforia.py` (§108), `mm-precio-separado` (a130, regla antes de mirar) y el peso de AKE.
- **26-01, v14** (en el simulador perdió en diciembre, §132: −5,31 $; para el dinero real tiene que ganar en papel sin un día de frenesí): dar el resultado con y sin la moneda que más gana (§131: en el simulador, AKE fue el 70 % de octubre-noviembre en un
  solo día). Solo informa; la regla `mm-v14-papel` no cambia.
- **Las v14-v21 dependen hoy de una sola moneda (investigador, 29-12):** casi todas sus operaciones son AXIS en 24 horas (146 de 150 en la v16), y la v15, la v16, la v17 y la v19 han hecho las mismas.
  En las revisiones del 26 al 28-01, contar días y monedas distintas, no operaciones, y dar cada resultado con y sin AXIS. Es otro día de frenesí para `mm-dias-frenesi`.
- **`seguro-caida-general` (§167; decisión del usuario 29-12: la v23 se queda igual):** volver a mirarlo con más días de caída general (BTC −1 % en 5 min). En la revisión de la v23 (29-01-2027) contar cuántos hay desde el 01-12-2026; con ≥ 10, repetir §167 con la misma regla (`research/mm_golpes/seguro_general.py`) (Claude).
- **17-02, funding extremo y sucesos (s005, s006, s014):** dos cuentas, por operación y por moneda y ráfaga (a077; `analizar` ya da días y
  cadenas); s014 con y sin INIT y las compras con etiquetas de Corea (a132); prima coreana ≥ +15 % al entrar (a118); s005 «sin decidir» si el
  control no llega a 40 (a088); recalcular con tamaño = min(1, 4 % / volatilidad de 30 días) como regla de riesgo (§72).
- **01-03, ronda 6:** TTWO, NOW y el escáner de Hyperliquid (`ibs-more-hl`).
- **Derivas nocturnas (10-03):** mirar aparte las noches de cambio de mes (§79, §91).
- **15-03, Corea:** repetir §64 con las altas grabadas hacia delante (≥ 30 casos); si el vigilante ve «EUFORIA COREANA» en una moneda de las
  micro, repetir `mm-filtro-corea` (§74).
- **06-2027:** repetir HLP (§118, `research/fondos_hl.py`).
- **12-2027, repetir con la misma regla:** `noche-persistente-volatiles` (§174), `hueco-noche-devuelve` y `perdedoras-de-la-semana` (§185), `reequilibrio-vuelta` (§127), interés abierto (§100), `cola-a-favor` (§105), monedas nuevas (§83),
  posición de minoristas B (§87), cestas (§102), BtcTurk (§76), `tendencia-en-calma` (§52) y `etf-apalancados-noche` (§138).

### 4. Reglas de riesgo para el dinero real (deciden cuando toque)

- **Para el módulo real de micro (29-12, visto por el usuario en la web de OKX):** OKX publica un bot de market making de ejemplo en Python y su SDK. Leerlos antes de escribir el módulo, como referencia, no para copiarlos. Herramientas de su API que nos sirven: mover una orden en un solo mensaje (amend-order, en vez de cancelar y poner otra: una ida en lugar de dos), «cancel-all-after» (si el bot se cae o pierde la conexión, OKX cancela sus órdenes solo) y órdenes en lote. Todo por el WebSocket privado, que ya funciona (§177). Y medir el saldo en USDC.
- **Frenos iguales en papel y en real (pregunta del usuario, 29-12):** el módulo real tiene frenos que el papel no tiene (pérdida diaria máxima del 5 %, tope por orden, precio a menos del 1 % del índice). **Decidido por el usuario (29-12): el módulo real se ajusta al papel, no al revés.** Frenos, tamaños y escalera del real se revisan para que hagan exactamente lo que hace la estrategia ganadora en papel; si algún freno del real se quiere conservar (parada de emergencia), se mide antes en papel.
  *30-12 (Claude), revisado el módulo nuevo de las micro (`mm_real.py`):* usa la misma estrategia que el papel (misma clase), así que entradas,
  salidas, stops y tamaños son los mismos. Los frenos de la lista (pérdida diaria del 5 %, precio a menos del 1 % del índice) son del módulo
  viejo (`execution.py`), no de este. Lo único que el real hace distinto: (1) el tope por orden de 35 $ habría recortado el lote del papel en
  cuanto pasara de 116 $ de capital; **cambiado:** ahora es 1,2 × el lote del papel (solo para pillar un fallo, con test); (2) se para si su
  posición no cuadra con la de OKX; (3) no pide una entrada sin USDC libre; (4) sin órdenes 10 min antes de un mantenimiento de OKX. Las tres
  últimas no cambian lo que haría la estrategia con el dinero que tiene; son de seguridad. La escalera de capital se mira al pasar al real (m5).
- **Latencia de punta a punta (pregunta del usuario, 29-12):** medido con la grabadora (28-12, 1,7 M de cambios por lado): el precio tarda ≥ 110 ms en llegar al VPS desde OKX y desde Binance (mediana 160-175 ms, que incluye la espera de hasta 250 ms de la grabadora). Con otros ~110 ms de ida de la orden, ver un cambio y cancelar cuesta ~0,25 s: casa con los 0,3 s del simulador (§144). Pendiente: (a) **el papel en vivo no tiene latencia** (llena al instante): **decisión del usuario (29-12): se le mete la latencia que den las medidas reales ((b) + (c)), no una cifra puesta a ojo**; (b) medir el tiempo de confirmación de una orden real (orden post-only lejos del precio que nunca se llena, y cancelarla) en OKX Europe, con la clave sin retiro; (c) medir el retraso del precio de las X-Perps (eea.okx.com) grabando su hora de bolsa en ms. Deciden: (a) y (b) el usuario.
  *29-12, 22:27 (primera medida desde el VPS, `research/okx_latencia.py`):* **la vuelta en X-Perps: mínimo 94 ms, mediana 97 ms, p90 102 ms** (1.926 cambios de 6 X-Perps; reloj a +3 ms de OKX). La ida y vuelta pública con eea.okx.com es de solo 35 ms (la entrada está en Europa), así que casi todo el retraso es de dentro de OKX hasta su salida. **La ida no se pudo medir:** por REST, «This API Key does not have trading permission for the market» (la clave no tiene permiso para las X-Perps; lo arregla el usuario en OKX Europe); por WebSocket faltaba `instIdCode` (arreglado). Saldo libre visto: 10,41 $.
  *29-12, 22:57 (§177): medida completa.* Ida: confirmación de orden 171 ms de mediana (p90 220), cancelación 166 ms; 137 ms son de dentro de OKX. Hecho: el papel en vivo lleva 0,11 s de ida (p90) desde el 30-12 en todas las micro; el simulador sigue con 0,3 s (prudente). (a), (b) y (c) cerradas.
  *29-12, 22:51:* tras el test de X-Perps y marcar «Vencimiento» en la clave, OKX acepta la clave pero pide **margen en USDC**: los euros de la cuenta no cuentan («Insufficient USDC balance»). Para el módulo real: el saldo libre se mide en USDC, no con totalEq. Vuelta: mediana 85 ms en tres medidas más.
- **v16 gemela en X-Perps en papel, pronto (29-12):** desde España la vía regulada es OKX Europe (X-Perps); la v10_xp perdió −20 % en 8 días, pero era la v10. Hace falta saber cuanto antes si la v16 aguanta en ese libro. **Sí del usuario (29-12): montada como market_maker_v16_xp**, revisión el 30-01.
- **Módulo de órdenes reales de microtransacciones en OKX Europe:** cuando una versión de micro pase su revisión y la v16_xp (en papel en
  las X-Perps desde el 30-12, revisión el 30-01) confirme que la ventaja existe en ese libro.
  *30-12, «Pasa al módulo real»: escrito, apagado.* `edge_lab/mm_real.py`: la gemela `market_maker_v16_xp_real` es la misma clase de la
  v16_xp (mismas decisiones, mismo escáner y mismos datos); solo cambia que sus órdenes se ponen en OKX (post_only, mover con amend y
  cxlOnFail, quitar; reduceOnly en los cierres; stop y timeout a mercado reduceOnly) y que los llenados y las comisiones son los de OKX
  (canal `orders` del WebSocket privado). Frenos: `data/PARAR`, cancel-all-after a 30 s renovado cada 10 s, tope por orden, cuadre de
  posiciones con OKX cada 30 s (para si no cuadra dos veces), al arrancar quita lo que haya y no opera si OKX tiene algo que no conoce;
  en real, además, solo con la v16_xp aprobada por el director. 9 tests. Se enciende con `EDGE_MM_REAL_MODE=demo|real` (por defecto off).
  **Pendiente:** (m1) el usuario crea una clave del modo de prueba (OKX → Trading → Demo Trading → Demo Trading API) y la pone en el
  `.env` del VPS como EDGE_OKX_DEMO_KEY/SECRET/PASSPHRASE, sin pegarla aquí. *Comprobado (30-12):* el modo de prueba tiene X-Perps
  de 55 de las 275 monedas, con otro vencimiento y otro código (la gemela las traduce por moneda) y **su propio libro** (precio parecido,
  otro spread y otro volumen): sirve para probar la mecánica, no la ganancia;
  (m2) unos días en demo comparando con la v16_xp de papel (mismas entradas, llenados, comisiones, rechazos de post_only); (m3) panel:
  enseñar la gemela y su `summary()`; (m4) saldo en USDC, no totalEq; (m5) el dinero real solo con un sí del usuario y la v16_xp aprobada. *30-12, 12:15:* encendida en el VPS en el modo de prueba
  (clave de prueba en el .env). Nombres en el panel (petición del usuario): «Microtransacciones v16 en X-Perps» (papel) y
  «Microtransacciones v16 en X-Perps (prueba)». **Decisión del usuario: la de prueba, del mismo tamaño que la de papel** (100 $, hasta 30 $
  por moneda; tope por orden 35 $). *30-12, 13:15:* **(m1) hecho: ensayo de la mecánica en la cuenta de prueba, 10 de 10 pasos bien (§184).**
  Las monedas de la v16 no están en la cuenta de prueba, así que la de prueba casi no operará. Pendiente de la mecánica: probar a propósito
  la reconexión y el cancel-all-after (cortar la conexión con una orden puesta y ver que OKX la quita a los 30 s). Escrito: `research/okx_ensayo_corte.py` (pedido por el usuario). De paso, el cancel-all-after pasa a ser por
  etiqueta (documentación de OKX): solo quita las órdenes del bot, no las de un ensayo ni las puestas a mano. *13:22:* cortes 7 de 7 (§184).
  *30-12, tarde (pedido por el usuario):* **llenados a medias.** Arreglado en `mm_real.py`: al mover una orden ya llenada en parte, OKX pide
  en `newSz` el tamaño TOTAL y se le mandaba solo lo que quedaba (habría encogido la orden; con test). Escrito `research/okx_ensayo_parcial.py`
  (compra «solo maker» de ≈ 30 $ en DOGE, espera un llenado a medias, la mueve, pasa a cerrar, stop y cuadre): lo lanza el usuario en el VPS.
  *Cinco intentos (30-12, 16:33-17:11 hora del usuario):* en la cuenta de prueba no se consigue un llenado a medias: DOGE se llena entera de
  golpe (hasta 5.400 DOGE) y OPENAI no recibe ninguna venta en 5 min (ni al mejor precio ni un tick por delante). Lo que sí se vio: la
  confirmación de OKX llega y se entiende, y una «solo maker» movida que ya cruzaría la quita OKX («canceled by system») y el módulo la
  vuelve a poner. **Propuesta (pendiente del usuario): parar aquí** (la cuenta de prueba no tiene flujo de verdad): el caso queda cubierto por los tests y por el cuadre cada
  30 s, que para todo si la posición de OKX y la de la estrategia no coinciden. Se comprobará con los primeros llenados de verdad.
  *17:27-17:30 (el usuario probó 5.000, 15.000, 50.000 y 100.000 $ de juguete):* **la cuenta de prueba llena cualquier tamaño de una sola vez**
  (1.080.380 DOGE en un único llenado): no simula llenados a medias. **Fallo de verdad encontrado:** el cierre a mercado de 108.038 contratos
  lo rechazó OKX (tope `maxMktSz` = 100.000) y el módulo no lo apuntaba en ningún sitio. Arreglado: los cierres a mercado se parten en trozos
  ≤ maxMktSz y un rechazo se cuenta (`rechazo_cierre.<código>`) y queda como último error (con test). Con 35 $ por orden no habría pasado, pero
  un stop rechazado sin aviso es justo lo que no puede pasar. *17:34:* comprobado con OKX: la posición de 1.080.380 DOGE se cerró en dos
  órdenes (100.000 + 8.038 contratos) y OKX mandó **718 llenados a trozos**, que el módulo sumó exactos (−1.080.380). Es la prueba que
  faltaba, con mensajes de verdad: los trozos se suman bien. Las «solo maker» la cuenta de prueba las llena enteras; el caso queda cerrado.
  (El ensayo apuntaba esa limpieza a su estrategia y luego pidió una compra «solo para reducir»: 51169. Arreglado en el ensayo.)
  *18:15 (Claude, en solitario; el usuario dejó seguir con la lista):* **fallo grave encontrado mirando el panel:** la «v16 en X-Perps (prueba)»
  del bot se apuntó **los 759 llenados de los ensayos** (escucha todas las órdenes de la cuenta) y se paró: «la posición de DOGE no cuadra».
  Con dinero real habría pasado lo mismo con cualquier orden puesta a mano en la cuenta. Arreglado: solo apunta los llenados de sus órdenes
  (prefijo «mm»); los demás se cuentan como `llenados_ajenos` (con test). Su registro se limpia una sola vez al desplegar y vuelve a empezar
  con 100 $. **Hechos también (m3, m4 y mantenimiento):** el panel enseña la conexión con OKX (conectada, parada, mantenimiento, órdenes
  puestas, saldo y USDC libre, llenados, rechazos, último aviso y un aviso rojo si se rechaza un cierre); el saldo en USDC se lee cada minuto y
  no se pide una entrada sin USDC libre (`sin_saldo`); `system/status` cada 5 min: con un mantenimiento del servicio de órdenes o del WebSocket
  a menos de 10 min, se quitan las órdenes y no se ponen hasta 1 min después de acabar (los cierres a mercado siguen). Queda (m5): el dinero
  real solo con un sí del usuario y la v16 en X-Perps aprobada.
- Tope de 30 $ por moneda con 100 € (§66). Ningún corto sin stop puede perder más del 10 % de la cuenta si la moneda se multiplica por 8 en una
  semana: ≤ 1,4 % de la cuenta por corto o margen aislado (`riesgo-corto-x8`, §102). En sucesos con colas grandes, tamaño = min(1, 4 % /
  volatilidad diaria de 30 días) (§72). Stop del 30 % en el funding extremo (§57). Claves sin permiso de retiro.
- El saldo parado en USDC (Simple Earn ~4 %) solo con capital de miles y fuera de MiCA asumido (palanca 5).
- **Dividendos en los perpetuos de acciones y ETF (`dividendo-perpetuo`, §173):** el perpetuo cae lo que vale el dividendo. Antes de aguantar una noche en `xyz:`, mirar si al día siguiente hay
  dividendo ≥ 1 % (en 2026: EWY 11,5 %, EWT 9,2 %, MUU 3,7 %, EWZ 3,2 %, COST 2,7 %, SKHX 1,9 %, SMSN 1,7 %; casi todos entre el 24-11 y el 15-12).
- Riesgo regulatorio: los gemelos (X-Perps, Kraken, contado) existen para poder mudarse si un exchange deja de ofrecer perpetuos en España.

- **DEX con billetera propia (nota que leyó el usuario, 30-12):** la vía legal para productos que OKX Europe no tiene. Ya la usamos en papel
  (Hyperliquid es un DEX: «v16 en Hyperliquid»). Sin regulador ni fondo de garantía (riesgo del contrato y del puente); tributa igual. Sería
  la segunda vía después de X-Perps si la v16 en Hyperliquid pasa su revisión (hoy −4,6 $ por los dos stops de BANANA, §180).

- **Profundidad del libro antes de subir el tamaño (ensayo del 30-12, §184):** en la cuenta de prueba, vender 1.000.000 DOGE a mercado bajó el
  precio un 7 % de media y un 29 % en el último trozo. Antes de pasar de 35 $ por orden o de usar el apalancamiento, medir con los libros
  grabados cuánto se mueve el precio al cerrar a mercado cada tamaño en las monedas de la v16 (y si el stop del 40 % cabe en el libro).
  *30-12 (Claude, §186):* en OKX global, con 5 niveles: el lote de 30 $ cabe casi siempre (falta en el 0,1 % de los segundos, mediana entre
  monedas); 100 $ falta en el 0,7 %; 300 $, en el 6,8 %; 1.000 $, en el 61 %. En los segundos agitados el libro cae mucho (HOME 63 $, GPRO 32 $).
  **Escalar las micro pide repartir en más monedas o limitar el lote a una parte del libro.** Pendiente: lo mismo en las X-Perps (grabar 5
  niveles de las X-Perps de la v16) y fijar la regla del lote antes de subir de 35 $.
  *30-12 noche (Claude, §188, petición del usuario):* en el simulador (jun-jul), el impacto de los cierres a mercado casi no cuesta y el tope
  por volumen no hace nada. **Lo que limita es la capacidad:** con más capital lo ganado se estanca (~50 $ desde 3.000 $) y lo perdido crece
  (selección adversa). **Pendiente:** repetir con 100, 300, 1.000 y 3.000 $ en ago-sep, oct-nov y dic en el VPS cuando estén montados (los de
  este contenedor se borraron al liberar disco); de ahí sale hasta qué capital escalar la v16 y cuándo repartir en más monedas o mercados. *Hecho lo primero (Claude, 30-12):* la grabadora graba ya el mejor
  precio y los 5 niveles de las X-Perps y del contado de OKX Europe (estaban suscritos pero no se guardaban). Con ~2 semanas, repetir §186.

### 5. Algún día (sin fecha ni dato)

- **Apalancamiento en la v16 (pregunta del usuario, 29-12; probado en §176: no pasa, las ganancias suben ~50 % con 2× y las pérdidas se triplican):** hoy no sirve: la v16 usa de media el 6,7 % de su capital (lectura del 29-12). Le faltan oportunidades, no dinero, y el apalancamiento solo añade dinero. Además, el cierre forzoso a 3× llega antes que su stop del 40 % y las pérdidas de las aparcadas se multiplican. La pregunta útil es si la v16 escala con lotes más grandes (= más capital): probarlo en el simulador con 200 y 300 € midiendo en % (t por días, peor día, caída) cuando haya receta o si el capital en uso sube de ~50 %. Si escala, 2× sería el techo (el cierre forzoso queda al 50 %, más lejos que el stop) y en España quizá también el límite legal para minoristas en cripto (palancas.md, sin verificar).
- **Cuando haya receta ganadora (idea del usuario, 29-12):** gran parte de lo montado (historial de cuatro tramos, simulaciones en el VPS, grabadoras
  ampliadas) sirve para buscarla. Encontrada, repasar qué sigue haciendo falta y apagar o archivar lo demás. Los datos de Claude no se pasan al
  VPS (decisión del usuario, 29-12): el VPS los monta a su ritmo.
- **Retiradas de Binance como aviso de riesgo de las micro (§170, 29-12):** no abrir largos en una moneda que Binance acaba de retirar. Y si algún día
  se pudiera operar en Bybit, la retirada de perpetuos daba +8,84 % por aviso en 1 h (2025-2026).
- **Herramientas de fuera (de `docs/mejoras_2026-12.md`):** hftbacktest ya comparado (§171, 29-12: nuestro simulador no sale más optimista). Quedan: repetirlo con
  el libro tick a tick si algún día se monta; NautilusTrader como motor común simulación-vivo; Tardis.dev (de pago) solo si hace falta libro de Binance antiguo.
- Escáner universal: cada estrategia probada en cada mercado, con aprobación por mercado.
- Sentimiento de noticias sin coste (FinBERT, fuera del VPS).
- Interactive Brokers, cuando haya una estrategia de bolsa probada y varios miles de capital (`funding-fx-cubierto`).
- Informe fiscal cuando haya dinero real.
- LP con `feeGrowthInside` en una versión nueva, solo si se crean LP de rango estrecho (§89).
- Grabadora en la copia: a mano cuando haga falta para el simulador (no se automatiza: ~2 GB al mes).

## En marcha en el laboratorio (papel, 100 $ ficticios cada una)

| Estrategia | Desde | Revisión (reglas del README) |
|---|---|---|
| 🌙 Hora mágica (BTC/ETH 21-23 UTC) | 14-12-2026 | ~23-01-2027 (40 días) |
| 📈 Tendencia (14 monedas) | 14-12-2026 | Valida ejecución; su ventaja es a largo plazo |
| ⚡ Ruptura (BTC/ETH) | 14-12-2026 | ~12-02-2027 (60 días) |
| 💧 Liquidez ±20 % y cubierta (Uniswap, Base) | 14-12-2026 | ~12-02-2027 (60 días) |
| 📊 Rejilla (ETH) | 14-12-2026 | ~12-02-2027 (60 días, comparada con la liquidez) |
| 🔀 Arbitraje entre exchanges (medición) | 14-12-2026 (reiniciada el 15-12 con el control de mercado parado) | ~14-01-2027 (30 días) |
| 🔁 Microtransacciones v2 + escáner | 14-12-2026 | ~13-01-2027 (30 días) |
| 🔁 Microtransacciones v3 | 15-12-2026 | ~14-01-2027 (30 días, comparada con la v2) |
| 🌃 Deriva nocturna (micro futuros CME) | 14-12-2026 | ~marzo 2027 (60 noches) |
| 🌏 Deriva nocturna internacional (DAX, IBEX, Nikkei, Hang Seng) | 14-12-2026 | ~marzo 2027 (60 noches por mercado) |
| 📉 RSI(2) S&P 500 | 14-12-2026 | ~finales de 2027 (10 operaciones) |
| 🌏 Deriva nocturna de Asia (KOSPI, Nifty 50) | 14-12-2026 | ~marzo 2027 (60 noches por mercado) |
| 📊 IBS EE. UU. (Nasdaq-100, semiconductores) | 14-12-2026 | ~abril 2027 (30 operaciones) |
| 📊 IBS Nasdaq-100 en Hyperliquid (candidata a 100 € reales) | 14-12-2026 | ~abril 2027 (30 operaciones) |
| 📊 IBS Corea en Hyperliquid (candidata a 100 € reales) | 14-12-2026 | ~abril 2027 (30 operaciones) |
| 📊 IBS Intel en Hyperliquid (candidata a 100 € reales) | 14-12-2026 | ~septiembre 2027 (20 operaciones) |
| ↩️ Reversión Tesla en Hyperliquid (candidata a 100 € reales) | 14-12-2026 | ~octubre 2027 (12 operaciones; poca potencia, se valida sobre todo la ejecución) |
| 🔁 Microtransacciones v1 | — | Cerrada: −20 % en 3 h (diagnóstico en RESULTS §6 y `research/mm_diagnose.py`) |

## Grabando datos para analizar

| Qué | Desde | Análisis |
|---|---|---|
| 💥 Liquidaciones (OKX) | 14-12-2026 | 15-01-2027: `python -m edge_lab liquidations` (método fijado en RESULTS) |
| 🌐 Radar de Hyperliquid (~160 mercados/min + 12 en vivo) | 14-12-2026 | Funding ya probado con el histórico (RESULTS §18: descartado por ahora); repetir hacia marzo con más meses |
| 📰 Noticias, anuncios y calendario macro | 14-12-2026 | 15-01-2027: `research/news_study.py` (método fijado el 16-12, abajo) |
| ⏱️ Retraso de los datos por exchange | 14-12-2026 | Revisión semanal |

## Plan de mejoras (17-12-2026, pedido por el usuario: hacer las seis)

Cuello de botella: la evidencia llega despacio (pocos sucesos al mes) y los costes se comen los indicios.

**Palancas de base (17-12-2026):** el usuario avisó de que nadie había propuesto operar en Binance. Desde entonces,
`docs/palancas.md` recoge las decisiones de base (exchanges, comisiones, datos, instrumentos, dinero parado) con sus
propuestas, y el investigador revisa una en cada tanda. **1b hecha el mismo día:** Binance cierra las cuentas de España el 31-12-2026, Bybit EU no ofrece perpetuos y MEXC
está fuera; Hyperliquid sigue usable. Binance y Bybit quedan como fuentes de datos y sucesos, no para operar.
**Altas de contado (17-12, §39):** el mejor indicio hasta hoy (largo 1 h tras un alta de contado en Binance o Upbit
gana en las dos mitades; no pasa por t en una). En papel hacia delante como variantes del genoma s001 (Binance) y s002
(Upbit), en Hyperliquid, juzgadas por el torneo. Confirmación fijada con el resto del historial de Upbit cuando el
recolector lo complete. **1a hecha (17-12):** parámetro `exchange: hyperliquid` en la plantilla de sucesos. **2a en medición:** una foto
mostró spreads estrechos en Hyperliquid (0 de 25 mercados grandes con ≥ 6 pb; 5 de 30 medianos con ≥ 9 pb); el VPS
mide los spreads cada 10 min y se decide el 24-12 con la regla `mm-hyperliquid`. **3a hecha (17-12):** el historial de Binance y Bybit sale de sus archivos públicos (`research/externos.py`), sin
relevo. Siguientes: **4a** IBS en
todo lo TradFi de Hyperliquid · confirmar qué ofrece OKX Europe.

| # | Mejora | Qué es | Estado |
|---|---|---|---|
| 1 | **Cartera de ventajas** | El director reparte entre varias estrategias que no se mueven juntas (reglas fijas), en vez de buscar una sola ganadora. | **hecho 17-12** (reglas en docs/autonomia.md §4): el director agrupa las que se mueven juntas (correlación ≥ 0,7); `edge_lab/portfolio.py` mide en papel, hacia delante, una cartera de las que van bien (miembros cada lunes; pasa con ≥ 60 días, > 0 en las dos mitades, t ≥ 2, caída > −15 %). Primer reparto: lunes 21-12. En el panel desde el 18-12 (Resumen y Dinero real). |
| 2 | **Órdenes límite en sucesos** | Opción de entrar y salir con orden límite en la plantilla de sucesos (simulación prudente: solo se ejecuta si el precio la atraviesa); de ~20-30 pb a ~4-6 pb. | **hecho 17-12** (`orden: limite`, `espera_limite_h`; el investigador ya puede usarlo) |
| 3 | **Más casos: exchanges y fuentes** | Comprobar desde el VPS si Binance y Bybit responden (desde el contenedor están bloqueados); añadir monedas nuevas de Coinbase como fuente de sucesos. | **hecho 17-12**: fuentes `coinbase` y `bybit` (anuncios de listados) en la plantilla de sucesos. Desde el VPS responden Binance y Bybit (200); desde el contenedor del investigador siguen bloqueados, así que lo de Bybit solo se prueba hacia delante |
| 4 | **Capa común de riesgo** | Tamaño según la volatilidad, stop de catástrofe y límite de pérdida diaria para todas las estrategias: las pérdidas extremas se comen la ganancia típica (§35, microtransacciones). | **hecho 17-12** en la plantilla de sucesos (`tamano: volatilidad`, `perdida_dia_max`, `stop`); las estrategias en marcha no se tocan (regla: versiones nuevas), las microtransacciones ya tienen `stop_bp` y `lot_fraction` en su genoma |
| 5 | **Investigador dos veces al día** | Una segunda tanda por la tarde, dentro del plan Pro. | **hecho 17-12**: 05:43 y 17:43 UTC (misma tarea; por la tarde rama `investigador/AAAA-MM-DD-tarde` y lee antes lo de la mañana) |
| 6 | **Flujo a corto plazo** | Documentarse e investigar si el movimiento de los últimos minutos y horas de cada moneda muestra patrones que sirvan para entrar mejor y, sobre todo, para evitar las caídas (filtro de régimen). Partir de lo ya probado (§30, §31, `mm-cuando-cotizar-libro`, cerebro) y de la literatura (desequilibrio del libro, momento intradía, volatilidad). | **primera prueba hecha 17-12**: `momento-6h` no pasa (§37); documento en `docs/flujo_corto_plazo.md` con los siguientes pasos (filtro dentro de otras estrategias, órdenes límite) |

Hecho 18-12: aviso inmediato si el laboratorio se reinicia más de 3 veces en una hora con la misma versión (`watcher.record_boot`).

## Revisión estrategia por estrategia (empezada el 15-12-2026)

Se revisan una a una con `python -m edge_lab analizar <estrategia>`. Aquí queda lo concluido y lo que falta hacer
con cada una, para no perderlo.

### 🔁 Microtransacciones v2 — revisada el 15-12-2026

- **Situación:** 330 operaciones, −8,6 % en ~1 día. Gana el 85 % de las veces +0,11 % y pierde el 15 % −1,19 %
  (stops); para empatar haría falta acertar el 92 %. Sin comisiones también perdería (bruto −0,04 %): el problema
  es la selección adversa (solo nos llenan cuando el precio atraviesa nuestra orden). Los stops llegan en rachas y
  en tendencia (p. ej. tres stops de venta seguidos mientras TRUTH subía). El 96 % de las operaciones son de TRUTH.
- **Decisión del usuario:** dejarla correr hasta su freno (−20 %); después refactorizar a v3, no descartar.
- **Hecho:** `research/mm2_diagnose.py` (velas de 1 min de OKX + registro): movimiento antes de entrar, markout,
  rachas de stops, variantes de stop y tiempo máximo, y filtro de tendencia. Regla fijada: una variante solo
  cuenta si mejora en las dos mitades de la muestra. La grabadora guarda desde ahora también el libro de las
  monedas que elige el escáner (24 h tras su última selección), para diagnosticar la v3 con el libro completo.
- **Resultado del diagnóstico (15-12, 336 operaciones; calibración: simulado −0,274 frente a real −0,295):**
  - ❌ Entrar contra la tendencia no da más stops (1, 5 y 15 min sin patrón). ❌ Los stops no vienen en rachas
    (13 % tras un stop frente a 15 % en general). ❌ El filtro de tendencia no mejora cada operación (solo opera
    menos). ❌ Más spread al entrar no ayuda (más spread = algo más de stops). ❌ Objetivos mayores que el spread
    empeoran.
  - Los stops son saltos bruscos: un minuto después de entrar ya van −0,68 %.
  - ✅ Único cambio que mejora en las dos mitades: stop más ancho y más tiempo (3 % / 30 min: −0,121 frente a
    −0,274), pero sigue perdiendo (~−0,04 % por operación). Las comisiones (~0,04 % por operación) son justo el
    margen que falta: sin comisiones quedaría cerca de empatar, no ganando.
  - Hipótesis sin confirmar (vista después de mirar, un solo día): de 18 a 24 h UTC casi empata (8 % de stops) y de
    6 a 12 h es lo peor. No se aplica: se vuelve a comprobar con los días nuevos cuando salte el freno.
- **Pendiente:**
  1. ~~Ejecutar el diagnóstico en el VPS y revisarlo con el usuario.~~ Hecho el 15-12.
  2. ✅ 15-12: el usuario decide lanzar la **v3** en papel en paralelo a la v2 (stop 3 %, 30 min; reglas en el
     README). Revisión: ~14-01-2027 (30 días), comparando v2 y v3 por operación en los mismos días.
  2b. (Antes) diseñar la v3 (candidatas: filtro de tendencia, inclinar las órdenes según la posición,
     otro stop/tiempo, más spread o varias monedas). Fijar sus reglas antes de probarla.
  3. Cuando salte el freno de la v2: repetir el diagnóstico con todas sus operaciones y lanzar la v3 en papel.

### 🌙 Hora mágica — revisada el 15-12-2026

- **Situación:** una noche operada (14-12): BTC −2,8 %, ETH −4,1 % → −3,45 %. Entradas ejecutadas al 100 %.
- **Contexto (Binance 2023-2026, 1.430 noches):** una noche así pasa 1 de cada ~300; la media es +0,06 % (BTC) y
  +0,09 % (ETH) por noche con una desviación de 0,7-0,9 %. Una noche no dice nada de la ventaja.
- **Lo importante:** (1) con 40 noches, el error de la media (±0,11-0,15 %) es mayor que la ventaja esperada: la
  regla «ganar tras 40 noches» depende mucho de la suerte; no se cambia (está fijada), pero en la revisión se
  mirará sobre todo el **coste de ejecución** (real frente a ideal), que tiene mucha menos variabilidad. (2) Esa
  noche costó 0,24 % en BTC y 0,18 % en ETH frente al cierre ideal (la venta límite persigue al precio cuando cae):
  más del doble de la ventaja esperada. (3) En 2026 la media de las noches es ~0 en BTC y ETH: la ventaja parece
  haberse agotado (coincide con la nota «dudosa»).
- **Decisión del usuario (15-12):** sigue en papel sin cambios hasta su revisión (~23-01-2027); si entonces el coste de ejecución sigue en ~0,2 % por noche o las noches siguen sin ventaja, se propone retirarla. Pendiente para esa revisión: coste de
  ejecución medio por noche y media de las noches de 2026-2027.

### 📊 Rejilla y 💧 liquidez (±20 % y cubierta) — revisadas el 15-12-2026

- **Situación (~1 día, ETH de ~1.450 a ~1.390, −4 %):** rejilla −2,2 %, liquidez ±20 % −2,3 %, liquidez cubierta
  −0,3 %. Las comisiones del fondo se leen de la blockchain (exactas): 0,24 $ en ±20 % (87 % anual) y 0,33 $ en la
  cubierta (122 % anual), en un día de mucho movimiento.
- **Rejilla y ±20 %** pierden por tener ~50 % en ETH mientras cae (guardar la misma mezcla habría perdido −2,0 %).
  Se comportan casi igual, como dice la teoría (la liquidez es una rejilla continua). En la ±20 % las comisiones
  cubrieron la pérdida impermanente pero no los costes de abrir (0,23 $).
- **Cubierta**, la que importa: quita el precio y deja «comisiones − pérdida por volatilidad − costes de la
  cobertura». Primer día: comisiones +0,33 $, costes de abrir −0,22 $ (una vez), cobertura −0,04 $, pérdida por
  volatilidad ≈ −0,41 $ → unos −0,1 $/día sin contar lo de abrir, en un día muy volátil. La literatura dice que en
  fondos grandes esto suele acabar cerca de cero; hay que verlo con días tranquilos.
- **Riesgo:** el precio (~1.390) está a ~5 % del borde inferior del rango cubierto (1.318); si sale 1 h, se
  recoloca pagando ~0,25 $ (casi un día de comisiones).
- **Corregido:** la rejilla no guardaba la hora de compra de cada escalón (el informe mostraba 499.258 h).
- **Decisión del usuario (15-12):** sin cambios hasta su revisión (~febrero, 60 días). En la revisión: neto
  diario de la cubierta sin los costes de abrir, separando días tranquilos y volátiles, y cuántas recolocaciones.

### 🔀 Arbitraje — revisado el 15-12-2026

- **Situación:** +0,32 $ en 22 «oportunidades», 20 de ellas entre las 08:22 y las 08:38 en rutas con Kraken.
- **Hallazgo:** comprobado con las velas públicas de Kraken: entre las 08:17 y las 08:38 Kraken **no tuvo ni una
  operación** en BTC-USDT ni en BTC-EUR (volumen 0) mientras OKX se movía ~1 %; su precio publicado estaba
  congelado. Eran oportunidades imposibles de operar. La única fuera de ese hueco (ETH-EUR Bitvavo→OKX, 14-12
  22:33) dejó +0,003 $.
- **Corregido:** el laboratorio recibe ahora las operaciones reales y el estado del sistema de Kraken y Bitvavo;
  una ruta solo cuenta si los dos exchanges han tenido operaciones en ese par en los últimos 2 min y ninguno anuncia
  mantenimiento. La medición se reinicia desde el arreglo (las operaciones antiguas quedan en el registro pero no
  cuentan).
- **Recordatorio:** el beneficio simulado no incluye mover dinero entre exchanges (se supone saldo en los dos);
  con márgenes netos de +0,002 % a +0,07 % sobre comisiones de 0,1-0,4 %, cualquier coste extra lo anula.
- **Decisión del usuario (15-12):** seguir midiendo 30 días desde el reinicio (~14-01-2027).

### 🌃🌏 Derivas nocturnas (CME, internacional, Asia) — revisadas el 15-12-2026

- **Situación (1 noche):** CME +0,9 % (aún dentro; vende hoy a las 9:30 de Nueva York), internacional −0,10 %
  (DAX −0,15 %, IBEX −0,23 %), Asia +0,15 % (Nifty +0,31 %). Ruido: una noche se mueve ±0,7-1 % y la ventaja
  esperada es de +0,03 a +0,1 % por noche.
- **Mismo problema estadístico que la hora mágica:** con 60 noches, la regla «gana después de costes» de la
  internacional y la de Asia depende sobre todo de la suerte. No se cambia (está fijada); en la revisión se mirará
  la media por noche de cada mercado con su margen de error, frente a lo esperado por el backtest.
- **Lo que valida el papel:** usa los mismos precios de Yahoo (cierre y apertura del índice) que el backtest, así
  que no prueba la ejecución en futuros; añade noches nuevas fuera de la muestra.
- **No operables con 100 €:** necesitan futuros (micro futuros del CME, FDXS, MEFF, GIFT Nifty…) y un bróker como
  Interactive Brokers, con varios miles de euros de garantía; los perpetuos de Hyperliquid no recogen la deriva
  (RESULTS §19). Son candidatas para cuando haya más capital.
- **Corregido:** la del CME invertía el 100 % y la comisión dejaba el efectivo en −0,004 $; ahora reserva la
  comisión.
- **Decisión del usuario (15-12):** sin cambios hasta su revisión (~marzo, 60 noches).

### 📊📉📈⚡ IBS EE. UU., RSI(2), tendencia, ruptura, las cuatro de Hyperliquid y Microtransacciones v1 — revisadas el 15-12-2026

- **Todas funcionan como está previsto; ningún error.**
- **IBS EE. UU.:** compró QQQ y SMH el 14-12 (IBS 0,00 y 0,01); vende en el primer cierre con IBS alto.
- **Filtros de mercado bajista activos:** RSI(2) tuvo señal (RSI 7,9) pero el S&P está bajo su media de 200 días
  (697 frente a 735) y no compra; tendencia (cripto) todo en efectivo; ruptura sin operar (BTC y ETH bajo su
  media). Es lo que deben hacer, pero si el mercado sigue bajista pueden pasar semanas sin operar y sus revisiones
  se retrasarán (sobre todo RSI(2), que necesita 10 operaciones).
- **Hyperliquid:** IBS Nasdaq-100 comprado el 14-12 a 25.978 (+0,9 %); Corea no operó por el freno del precio de
  referencia (−5 %); Intel y Tesla deciden por primera vez el 15-12. La coincidencia de la señal de las 15:58 con
  la del cierre se comprueba en la decisión siguiente (aún 0 días).
- **Microtransacciones v1:** detenida por su freno (−20 %) el 14-12; sustituida por la v2 y la v3. Se queda
  detenida como registro.
- **Decisión del usuario (15-12):** sin cambios; cada una sigue hasta su fecha de revisión.

### Primera ronda de revisión: completa (15-12-2026)

Revisadas todas las estrategias. Cambios hechos en la ronda: v3 de microtransacciones, diagnóstico de la v2,
grabación del libro de las monedas del escáner, arbitraje sin exchanges parados (medición reiniciada), hora de
compra en la rejilla y comisión reservada en la deriva del CME.

## Hecho recientemente

- **21-12: comisiones reales del contado de OKX Europe.** Los pares en USDC y USDT son del grupo 12 de la cuenta: 0,10 % maker y 0,20 % taker (no 0,20/0,35 %). Gemelo de contado de la v10 y sucesos s007/s008 cambiados (registro 21-12 01:00). `okx-comprobar` espera entre consultas (OKX limita 5 cada 2 s).
- **20-12: IBS en los perpetuos de Kraken** (palanca 4b, idea `ibs-kraken`): seis gemelos en papel de las versiones de Hyperliquid (Nasdaq-100, Corea, Intel, SOXL, VIX → SOXL, Tesla), con el libro, el índice, la comisión (0,05 %), el lote y el funding reales de Kraken. Vía regulada desde España (CNMV n.º 4474).
- **20-12: el vigilante pausa por estrategia.** Su aviso trae el resultado de 7 días de cada estrategia en cada moneda operada en las últimas 24 h (`watcher.coin_table`), y sus instrucciones le piden pausar una moneda solo en las estrategias que pierden en ella (salvo desplome o retirada).
- **20-12: Microtransacciones v12 en papel** (pedida por el usuario): la v10 con freno de volatilidad (no abre si algún minuto de la última media hora tuvo un rango ≥ 3 %; velas de 1 min de OKX cada minuto; sin velas recientes no abre). RESULTS §54-§55, idea `mm-v12-freno`, revisión 19-01.
- **20-12: fusionados los PR 4-7 del investigador.** El 4 entró con el 5; en el 6 y el 7 lo repetido queda como segunda prueba (§52b régimen, `research/regimen_b.py`; §53b avisos de Upbit, `research/upbit_retiradas_corto.py`; idea `regimen-volatilidad-b`). Instrucciones y tarea programada del investigador: leer todos sus PR abiertos antes de elegir.
- **Investigador 20-12 (mañana):** régimen de volatilidad probado y descartado (RESULTS §52b, segunda prueba de §52): cambiar a tendencia cuando el mercado está nervioso pierde en las dos mitades; al revés es indicio (`regimen-contrario`). Palanca 4 revisada: Kraken tiene perpetuos de SOXL, Intel, EWY, SPY y QQQ (idea `ibs-kraken`, 4b).
- **19-12: las pausas por moneda del vigilante sobreviven a los reinicios.** Antes, cada despliegue las borraba (el 19-12 a las 00:26 se perdieron las de AXIS y O y la v11 perdió un −10,4 % en AXIS hasta que el vigilante las repuso a las 01:12). Ahora se guardan en la base (`watcher.coin_pauses`) y `restore_coin_pauses` las repone al arrancar; las caducadas se olvidan. También las reconstruye desde el historial del buzón (`watcher.done`), así que las del 19-12 de AXIS y O vuelven tras el despliegue.
- **Investigador 18-12 (tarde):** pares entre perpetuos probados y descartados (RESULTS §48): en 276 pares la reversión del diferencial pierde antes de costes todos los años y los 10 mejores de diseño pierden en validación (−4,1 pb, n=1.159). Idea pendiente: `pares-con-ancla`.
- **Investigador 18-12 (mañana):** estacionalidad intradía en cripto probada y descartada (RESULTS §46): 0 de 288 ventanas netas en las dos mitades; la deriva de 21-23 h UTC no cubre costes y caducó en 2026. Palanca 5 revisada (dinero parado: préstamo de USDC en Hyperliquid ≈ 3 %, Simple Earn de OKX Europe ≈ 3,5 %; propuesta 5b). Idea pendiente: `pares-perpetuos`.

- Arbitraje (15-12-2026): solo cuenta si los dos exchanges están operando de verdad (operaciones reales en los últimos 2 min, sin mantenimiento); medición reiniciada. Se reciben las operaciones de Kraken y Bitvavo.
- Microtransacciones v3 en papel (15-12-2026), en paralelo a la v2: stop al 3 % y hasta 30 min por operación.
- La grabadora también guarda el libro de las monedas que elige el escáner de la v2 (antes solo las fijas).
- Comando `python -m edge_lab analizar <estrategia>`: informe completo de una estrategia (reglas, robustez, operaciones cerradas por mercado y tipo de cierre, comisiones, curva por día y últimos eventos) para revisarlas una a una con el usuario.
- 14-12-2026: panel rediseñado (camino A: un solo HTML, sin compilar). Pestañas Resumen · Estrategias ·
  Dinero real · Mercados · Registro (barra inferior en el móvil), gráficos de TradingView Lightweight Charts,
  fuentes Inter/JetBrains Mono e iconos Lucide servidos desde `web/vendor/` (sin CDN). Ganancia/pérdida en
  turquesa/naranja (par validado para daltonismo) y siempre con signo y flecha. El usuario se queda con este
  diseño; el camino B (React + shadcn/ui) queda descartado por ahora.
- 14-12-2026: aviso de disco (Telegram si quedan < 5 GB; borra los días grabados más antiguos, nunca los
  últimos 30). Disco del VPS: 72 GB, 53 GB libres; la grabadora ocupa ~150-250 MB/día.

- 14-12-2026: director (propone el reparto del capital real entre las estrategias aprobadas; panel y
  resumen diario). Hoy: ninguna aprobada, todo en efectivo.
- 14-12-2026: deriva nocturna internacional y RSI(2) del S&P 500 en papel.
- 19-12-2026: **Kraken, segunda vía regulada para perpetuos** (pregunta del usuario: ¿por qué solo OKX?). Revisados
  Kraken, Coinbase, Bitpanda, Bit2Me, Bitget y Crypto.com (palancas 1). Kraken: 195 perpetuos MiFID II (CySEC 342/17),
  inscrito en la CNMV con el n.º 4474 (confirmado por el usuario), comisiones de la API como OKX. **Gemelo de la v10 en
  Kraken** (`market_maker_v10_kr`, `edge_lab/kraken.py`: WebSocket público con libro y operaciones), regla fijada antes.
- 18-12-2026: **Microtransacciones v11 y gemelo de la v10 en contado** (reglas fijadas antes en ideas.json:
  mm-v11-spread-10 y mm-v10-spot-eea). La v11 es la v10 conformándose con un spread ≥ 0,10 % (reusa los datos del escáner
  principal, sin otra llamada a OKX). El gemelo de contado mira los pares en USDT/USDC de OKX Europe (≥ 0,5 M$/día), solo
  compra para abrir y comparte el WebSocket de eea con el de X-Perps. `okx-comprobar` muestra ahora las comisiones reales
  de contado y de X-Perps de la cuenta. Revisión de las dos el 18-01-2027.
- 18-12-2026: **Laboratorio caído ~1 h (529 reinicios)** por un `import asyncio` dentro de `main()` (comando okx-comprobar):
  Python lo trataba como local en toda la función y `run` fallaba. Arreglado, con test (`tests/test_main_imports.py`).
  `deploy.sh` ahora comprueba el arranque 45 s después de reiniciar y, si falla, vuelve solo a la versión anterior y avisa
  por Telegram.
- 18-12-2026: **Qué se puede operar desde España** (docs/palancas.md §1, sin fuente primaria todavía): OKX Europe solo ofrece derivados como «X-Perps» (vencimiento a 5 años, máx. 10×, ~15 cripto grandes + 7 grandes de EE. UU., oro, plata, petróleo, SPY y QQQ). **Las microtransacciones sobre monedas pequeñas de OKX no serían operables desde España**; Hyperliquid no tiene licencia (decisión del usuario). Propuesta 1d: IBS por las X-Perps de QQQ/SPY.
- 18-12-2026: **Corrección con la API de OKX:** hay **274 X-Perps**, no ~15, incluidas monedas pequeñas (NOT, WLD, CAP, ADA, ZK, FET…) y acciones. 8 tienen diferencial ≥ 12 pb y ≥ 0,5 M$/día: las microtransacciones **sí podrían tener versión regulada** (propuesta 1e: grabar y probar en papel). IBS: SOXL (2,4 pb) y QQQ (4,5 pb) caben por X-Perps; SPY (14 pb) no.
- 18-12-2026: **Palancas 1d y 1e en marcha.** 1e: medidor `xperp_spread` (cada 10 min, las 274 X-Perps y el perpetuo global de la misma moneda); revisión el 28-12 con `research/xperp_spreads.py` (regla fijada en ideas.json, mm-xperps). 1d: `ibs_xp_qqq` e `ibs_xp_soxl`, las mismas IBS de Hyperliquid ejecutadas en las X-Perps de OKX Europe (taker 0,05 %, lotes y funding reales, solo papel); se comparan con su versión de Hyperliquid en sus revisiones. Comisión de X-Perps según OKX Europe: 0,02 % maker, 0,05 % taker.
- 18-12-2026: **Ronda 6 del escáner: X-Perps de OKX Europe** (RESULTS §45): 90 mercados, 1.461 pares, 38 aprobados, 5 robustos. A papel `vix_xp_soxl`; el IBS de SOXL en X-Perp (ya en papel) queda confirmado. TTWO y NOW se repiten el 01-03-2027 (faltan días de X-Perp). Aviso: `ibs_xp_qqq` no es robusta a costes. Pendiente opcional: ronda 6b con el diferencial en sesión de la grabadora (INTC, AVGO).
- 18-12-2026: **Flujo como filtro en marcha** (paso 1 de docs/flujo_corto_plazo.md): parámetros `flujo_h` y `flujo_contra_max` en la plantilla de sucesos; variantes s003-s006 en parejas con y sin filtro (desbloqueos y funding extremo). Regla fijada en ideas.json (`flujo-filtro-sucesos`): se decide cuando el control tenga ≥ 40 sucesos.
- 18-12-2026: Microtransacciones **v8 detenida por su freno** (−20 %, 10:11 UTC): sin cambios, se juzga el 14-01. El auditor fallaba con operaciones antiguas de la rejilla sin hora de entrada (sin auditoría del 18-12 en la copia): corregido, y la copia nocturna avisa por Telegram si un paso falla.
- 18-12-2026: **Gemelo de la v10 en OKX Europe** (`market_maker_v10_xp`, idea mm-v10-xperps, regla fijada antes). La v10 gana en
  papel (+7 %, 330 operaciones; sin las 3 mejores sigue +6,7 €) y sus monedas existen como X-Perps en la cuenta regulada del usuario.
  El gemelo usa la misma lógica sobre los libros y operaciones reales de las X-Perps (WebSocket de eea.okx.com, estado de mercado
  propio), su escáner (≥ 0,5 M$/día) y sus comisiones (0,02 % / 0,05 %). Probado en vivo: elige CAP, O y PIEVERSE y opera. Revisión
  el 17-01-2027. Es la base del futuro módulo de órdenes maker de OKX Europe (las órdenes reales de microtransacciones), que se
  construye cuando el gemelo dé datos. No hace falta clave de API: todo es con datos públicos.
- 18-12-2026: **Módulo de dinero real para OKX Europe** (`edge_lab/execution_okx.py`). Las X-Perps de OKX Europe Markets
  están inscritas en la CNMV (registro 5024, comprobado por el usuario): es la vía regulada. El módulo hereda los frenos y el
  reparto del de Hyperliquid, firma las órdenes como OKX (HMAC) y arranca en **ensayo**: firma sin enviar, y lo apunta en el panel
  (Dinero real → OKX Europe). `ibs_xp_qqq`, `ibs_xp_soxl` y `vix_xp_soxl` ya le pasan sus decisiones. El director dice qué módulo
  operaría cada estrategia. Para pasar a real hace falta: que el director apruebe alguna, abrir cuenta en OKX Europe, crear la clave
  sin retiro y `EDGE_OKX_EXEC_MODE=real`. Probado en ensayo contra los datos reales de OKX. El usuario abrió su cuenta de OKX Europe el 18-12-2026 y dejó puesta la clave de API (solo leer y operar, atada a la IPv4 del VPS, modo neto; `okx-comprobar` en verde). Sin depósito y en ensayo; el envío real se probará con la primera orden pequeña.
- 18-12-2026: **Noticias, primera ronda.** (1) Deriva previa a la Fed (RESULTS §47): ya no está en bolsa; en BTC las 24 h previas suben +0,67 % (cuatro veces lo normal, las dos mitades) pero t 1,64: indicio. Nueva idea `macro-previa-cripto` (IPC y empleo, más criptos). (2) Tono de las noticias con GDELT (idea `tono-noticias-btc`, regla fijada): GDELT bloquea al contenedor; recolector nuevo `research/recolectar.py gdelt-tono` (también cada noche en la copia) y estudio `research/tono_noticias.py` listo para cuando estén los datos. **Provisional con el 71 % de los días: no pasa** (miedo → comprar BTC: −0,51 % en validación). GDELT también limita al VPS: el recolector para en cuanto bloquea y la copia de cada noche rellena los huecos sola; el 22-12 se repite `python -m research.tono_noticias <copia>` con los datos completos y se apunta el veredicto en RESULTS §51 (la 48 es del PR 3, la 49 la de macro y la 50 la de altas en el contado de OKX Europe).
- 18-12-2026: **Carry en divisas** (RESULTS §44): el carry clásico no pasa en EUR, JPY y GBP 2004-2026; el funding de los perpetuos de Hyperliquid sí paga un carry (3-6 % al año, el doble del diferencial de tipos), pero sin cubrir el cambio domina el riesgo del par. No va a papel. Idea nueva `funding-fx-cubierto` para cuando haya Interactive Brokers.
- 18-12-2026: **Cartera de ventajas en el panel** (Resumen y Dinero real): miembros y pesos, días medidos, rentabilidad y lo que le falta a cada estrategia para entrar (≥ 10 operaciones, media > 0, ≥ 10 días). Primer reparto posible: lunes 21-12. **Aviso de reinicios hecho** (`watcher.record_boot`): más de 3 reinicios en una hora con la misma versión (los despliegues no cuentan) → Telegram al momento y despierta al vigilante. El panel enseña también las posiciones abiertas junto a las operaciones cerradas («6 +3 ab.»): lo abierto mueve la rentabilidad antes de contar como operación.
- ~~**Pendiente 24-12 (palanca 1c, pedido por el usuario):** revisión del medidor de diferenciales de Hyperliquid~~ **Hecha el 24-12: PASA** (14 monedas sirven, 8 con muchas fotos; ideas.json `mm-hyperliquid`). **Hecha el 24-12: `market_maker_v13_hl`** (la v13 en Hyperliquid, 0,015/0,045 %, ≥ 1 M$/día; desplegada el 24-12 a las 12:44 UTC). Ojo: en muchas de las 14 monedas el spread es un solo salto de precio y no se puede cotizar por dentro; con hueco: XTEN y PURR (62 % del tiempo), RESOLV (51 %), MNT (30 %), CASHCAT (20 %), INIT (15 %). Pendiente: reconciliar sus posiciones tras un reinicio con velas de Hyperliquid (`candleSnapshot`); funding no simulado. Texto original: revisión del medidor de diferenciales de Hyperliquid (`python research/hl_mm_spreads.py`). Si pasa (≥ 3 monedas con ≥ 9 pb el 30 % del tiempo y ≥ 1 M$/día, ≥ 5 días), la siguiente versión de microtransacciones se hace en Hyperliquid (maker 0,015 % frente a 0,02 % de OKX), en papel con sus precios y comisiones. Si no pasa, se apunta y se revisa la palanca 1c con otras estrategias.
- 18-12-2026: **Divisas con datos de Dukascopy** (RESULTS §43; el VPS las recoge con `recolectar.py dukascopy-fx`, también en la copia de cada noche): 0 de 39 pares con p < 0,05. Puerta cerrada; la palanca 4a queda terminada.
- 17-12-2026: **Ronda 4 del escáner** (RESULTS §41, mercados nuevos de Hyperliquid): 4 robustas y en papel: `ibs_hl_soxl`, `vix_hl_soxl`, `vix_hl_lite`, `ibs_hl_baba`. SOXL es SMH ×3 y las dos de VIX comparten señal: una apuesta correlacionada. Revisiones: 17-09-2027, 17-10-2027 y 17-05-2028.
- 17-12-2026: **IBS semiconductores en Hyperliquid en papel** (`ibs_hl_smh`, RESULTS §40, palanca 4a): Hyperliquid lista xyz:SMH desde 06-2026; réplica 0,999 y Sharpe de validación 1,17 con costes del perpetuo frente a 0,97 manteniendo SMH (caída −21 % frente a −45 %). Revisión con 30 operaciones el 17-06-2027.
- 14-12-2026: cruce de lo aprobado con perpetuos de Hyperliquid (RESULTS §23): solo Corea (EWY) IBS es operable además del Nasdaq-100 (+15,5 % anual con costes del perpetuo; juntos, Sharpe 1,29 y caída −12 %).
- 14-12-2026: módulo de dinero real (`execution.py`) en modo ensayo, conectado al IBS en Hyperliquid: firma verificada contra la red de pruebas de Hyperliquid, frenos y parada de emergencia (archivo, CLI y /parar por Telegram).
- 14-12-2026: IBS y RSI(2) con perpetuos de Hyperliquid (RESULTS §22): el perpetuo replica el índice (correlación 0,999); con el modo crecimiento de xyz el IBS del Nasdaq-100 conserva +15 % anual y es operable con 100 €. En papel desde el mismo día con ejecución real en el perpetuo (ibs_hl).
- 15-12-2026: cierre del proceso más rápido (PM2 lo mataba a los 10 s en algunas actualizaciones): tope de 5 s a
  las tareas, WebSockets con close_timeout de 2 s y salida inmediata una vez guardado el estado. El escáner de
  spreads escribe una línea por racha de fallos de OKX en vez de una traza por minuto.
- 15-12-2026: el fin de semana en los perpetuos de Hyperliquid (RESULTS §27): 61 fines de semana, 122 mercados;
  el lunes no se corrige el movimiento del fin de semana ni se sigue de forma fiable. Sin ventaja; repetible con
  más datos (research/hl_weekend.py).
- 15-12-2026: pruebas de robustez de todo lo que está en papel (RESULTS §26), como nota informativa para cada
  revisión (no cambian reglas): sólidas tendencia, derivas CME y Asia, RSI(2), IBS EE. UU., Corea e Intel; mixtas
  ruptura (BTC floja) y deriva internacional (IBEX floja); dudosas hora mágica, IBS Nasdaq-100 en Hyperliquid (por
  poco) y reversión Tesla. La nota sale en el detalle de cada tarjeta del panel.
- 14-12-2026: el módulo de dinero real reparte el capital como en RESULTS §25: junta las decisiones de las 15:58,
  cierra salidas, reparte la cuenta a partes iguales entre las que quedan dentro (máx. 50 % cada una) y ajusta las
  abiertas si se desvían > 25 %. En ensayo usa EDGE_REAL_CAPITAL como cuenta.
- 14-12-2026: las 4 estrategias de Hyperliquid juntas (RESULTS §25): se complementan (correlación 0,08-0,49);
  reparto recomendado para el dinero real: compartido con tope del 50 % por estrategia; expectativa sin el año
  excepcional 2026: ~10-12 % anual, caída hasta −22 %. IBS Intel fue plana en 2020-2025 (vigilar en papel).
- 14-12-2026: escáner universal, ronda 3 (20 acciones con perpetuo en Hyperliquid, VIX y 5 familias nuevas):
  56 aprobados, de los que 19 pasan las pruebas de robustez fijadas antes (momento frente a la subida general,
  costes ×3, tercios). Operables con 100 € y nuevas: reversión 1 día en TSLA e IBS en INTC (RESULTS §24).
  La deriva nocturna del DAX no aguanta costes ×3: tenerlo en cuenta en su revisión.
  En papel desde el mismo día: IBS Intel y reversión Tesla, ambas en perpetuos de Hyperliquid con orden firmada en ensayo.
- 14-12-2026: escáner universal, ronda 2 (77 mercados × 13 familias, divisas excluidas por datos de Yahoo desfasados): 19 aprobados; nuevos IBS en QQQ/SMH/GDX/EWY, deriva nocturna KOSPI/Nifty, RSI(2) XLY (RESULTS §21). En papel desde el mismo día: IBS EE. UU. (QQQ, SMH) y deriva nocturna de Asia (KOSPI, Nifty).
- 14-12-2026: escáner universal (95 mercados × 7 familias, corrección por pruebas múltiples): 7 pares
  aprobados (RESULTS §20). Se repite con más mercados y más datos.
- 14-12-2026: copia de seguridad diaria del registro y las noticias en el repositorio privado
  edge-lab-backup (texto, un .sql por tabla). La grabadora no se copia.

## Lo que tiene que hacer el usuario

- ~~Abrir y verificar la cuenta de OKX EU~~: hecho el 18-12-2026, con la clave de API puesta y comprobada.
- Interactive Brokers: solo cuando decidamos dar ese paso. Hablado el 18-12: hoy no compensa. Pegas: mínimo de ~1 $ por orden (un 1 % con 100 €), PRIIPs impide a un particular europeo comprar ETF de EE. UU. (SOXL, QQQ, SPY: habría que usar UCITS, micro futuros u opciones) y su pasarela gasta ~500 MB (más que el límite del VPS). Tiene sentido cuando una estrategia de bolsa esté probada y el capital sea de varios miles.

## Descartado (con datos; detalles en research/RESULTS.md)

Fin de semana en perpetuos de Hyperliquid (corregir o seguir el lunes; sin ventaja en 61 fines de semana, §27),
arbitraje de funding BTC/ETH hoy (rinde menos que una Letra), reglas ICT (~550 variantes = azar), momentum
intradía, estacionalidad semanal, rotación entre criptomonedas, vender opciones del S&P (peor que el índice
ajustado por riesgo), sentimiento Fear & Greed, rejillas finas, *matched betting* (decisión del usuario),
Polymarket/Kalshi (bloqueados en España), carry de funding direccional en Hyperliquid (§18, repetir con
más datos), deriva nocturna con perpetuos de Hyperliquid (§19).

## Revisión del panel con datos reales (15-12-2026)

Comparado el panel con `python -m edge_lab report`: capital total, rentabilidades, caídas, operaciones y reglas
cuadran. Corregido:
- IBS EE. UU.: subida falsa del 2 % de madrugada (Yahoo devolvió otro cierre fuera de horario). Ahora un día ya
  decidido se valora con el cierre oficial y se ignoran velas de sesiones que no han abierto. La caída −2,11 % ya
  guardada en la curva es de ese fallo (no afecta a sus reglas: el límite es −25 %).
- Hora mágica: ya no sale en "Abiertas ahora" con las dos patas cerradas; fases en español; "días operados"
  cuenta noches (antes contaba patas: 2 en vez de 1); la regla de ganancia usa el resultado de la cuenta (−3,45 %),
  no la suma de las dos patas (−6,8 %); "versión ideal" pasa a media ideal por operación.
- Arbitraje: curva y peor caída desde el reinicio de la medición; tabla de rutas que cabe en la tarjeta.
- "Avisos 24 h" se calcula en el servidor (antes solo miraba los 60 últimos eventos y el arbitraje los tapaba).
- Liquidez cubierta: muestra la exposición a ETH en vez de "frente a guardar ETH/USDC".
- Rejilla en "Abiertas ahora"; comas decimales; "1 detenida", "1 orden".
- Tarjetas: línea "cerrado / abierto ahora" bajo la rentabilidad. Lo cerrado ya está ganado o perdido (comisiones
  y funding incluidos); lo abierto es la posición actual a precio de ahora (precio medio reconstruido con todas las
  ejecuciones). "Ganadoras" pasa a "ganadoras (cerradas)". No se muestra si el historial no explica la posición
  (liquidez, que se valora aparte). Dentro de "Detalles": tabla "Abiertas ahora" con mercado, lado, entrada,
  precio actual, tamaño y resultado; nombres legibles de los mercados (DAX, Nasdaq…).

## Microtransacciones: ¿cerrar a mercado al acabarse el tiempo? (15-12-2026)

Duda del usuario: el tiempo máximo cierra "a ciegas" a mercado (comisión cara y peor lado del spread). Alternativa a
probar: al acabarse el tiempo, bajar la orden límite al precio de empate (cubre las dos comisiones maker) y esperar
60 o 240 min más con el stop puesto. Añadida como sección 9 de `research/mm2_diagnose.py` (también con
`--estrategia market_maker_v3`). Regla fijada antes de ver datos: solo cuenta si mejora en LAS DOS mitades. Si
mejora → v4 en papel en paralelo; la v3 no se toca.
- **Resultado (VPS, 15-12):** con la configuración de la v3 (stop 3 %, 30 min) el tiempo máximo solo salta en el
  1,6 % de las operaciones de la v2 y en ninguna de la v3 (30 operaciones). Dejar la orden al empate no mejora en las
  dos mitades (−0,130 frente a −0,124). Solo "mejora" con 10 min, porque equivale a esperar más (queda igual que
  30 min a mercado). **Conclusión:** el cierre a ciegas por tiempo no es el problema de la v3; lo son los stops
  (~3,5 % de las operaciones, a −3 %, se comen las ganancias). No se lanza v4. Todas las variantes siguen negativas.
- **Sin stop (sección 10, VPS 15-12):** aguantar sin stop hasta 4 h: +0,334 frente a −0,113 (v3), mejor en las dos
  mitades, gana el 99,7 %, peor operación −4,3 %. Hasta 1 h: +0,113, peor −6,3 %. **Decisión del usuario:** lanzar
  **Microtransacciones v4** en papel en paralelo (empate a los 30 min, máximo 4 h, stop de catástrofe 10 %, una
  posición por moneda). Revisión ~14-01-2027 junto a la v3; aviso si alguna operación pierde más del −6 %.
- **Cerrar al primer negativo (idea del usuario, 15-12):** en vez de esperar a que una operación en pérdidas se
  recupere, cerrarla nada más verla en negativo. Los datos previos (sección 4: stops más ajustados, peor) apuntan a
  que pierde más, pero se prueba en vivo: **v5** (cierra si el precio medio queda en contra de la entrada; medido con
  el precio de cierre saltaría en el primer segundo de casi todas, porque al ejecutarse nuestra orden el mejor precio
  vuelve a quedar un tick detrás) y **v6** (stop al 0,2 % del precio de cierre). Todo lo demás igual que la v4.
  Expectativa fijada antes: v4 > v6 > v5. La adaptativa también puede elegir sus reglas. Revisión ~14-01-2027.
- **Pausa tras pérdidas (duda del usuario, 15-12):** todas las versiones paran 5 min en una moneda tras cualquier
  operación con pérdida neta. Ese valor nunca se probó, y lo que sabíamos (tras un stop no hay más stops) dice que
  quizá solo quita operaciones. Preparado `research/mm_cooldown.py`: usa las entradas de las otras versiones dentro
  de la pausa de una (operan las mismas monedas a la vez), las juzga todas con las reglas de la v4 y compara: sin
  pausa, 2/5/15 min, solo el lado que perdió, escalonada y «hasta que el mercado se calme». Regla fijada: mejorar en
  las dos mitades.
- **Resultado (VPS 15-12, 412 entradas, 66 pérdidas, 212 entradas en los 15 min tras una pérdida):** ninguna pausa
  mejora a «sin pausa» en las dos mitades. La de 5 min actual es algo peor en las dos (0,345 frente a 0,352): las
  33 entradas que quita ganaban de media +0,02 %. Las pausas largas, solo del lado perdedor, escalonadas o «hasta que
  se calme» quitan muchas operaciones buenas (15 min: −55 %). Entrar del mismo lado tras una pérdida no sale peor.
  Indicio débil: de 1 a 5 min tras una pérdida el precio va algo en contra (markout −0,2 % a 15 min, n=31); la pausa
  de 2 min mejora solo en la segunda mitad. Límite: todo juzgado con las reglas de la v4, que casi no pierden.
  Conclusión: la pausa no es de donde salen las pérdidas; lo que funciona tras pérdidas es cambiar las reglas de
  salida (v4) y, a nivel de moneda, el freno de la adaptativa.
- **Decisión del usuario (15-12):** no tocar las versiones en marcha y crear otras nuevas («estamos muy al
  principio, no descartar nada»): **v7, v8 y v9** = v4, v5 y v6 sin pausa. La adaptativa puede elegir también sus
  reglas, y ahora aplica la pausa de la versión elegida. Repetir `mm_cooldown.py` en la revisión del 14-01.
- **Capital quieto (duda del usuario, 16-12):** cada entrada usaba un tercio del capital y casi siempre hay una sola
  moneda: ~70 $ quietos. Hecho: (1) **ejecución parcial** en todas las versiones desde la v2, porque con órdenes
  grandes el simulador era optimista (daba por ejecutada la orden entera con cualquier operación a nuestro precio);
  (2) **v10** = v4 con todo el capital repartido entre las monedas activas y con lo ganado; (3) en el panel, capital
  en uso de media y rentabilidad sobre lo usado. Ojo: desde el 16-12 las versiones en marcha se simulan con ejecución
  parcial; con ~30 $ el efecto esperado es pequeño, pero en la revisión se compara antes y después.
- **Primera pérdida grande de la v4 (16-12):** 52 operaciones ganadoras (+1,4 $) y una de −10,2 % (−3,07 $, stop de
  catástrofe): corto en JELLYJELLY mientras subía durante horas; a las 10:46 abrió otro corto en la misma moneda que
  iba −8,4 %. La v7 igual. La adaptativa se llevó la primera, pero su freno por moneda la paró a las 09:39 y evitó la
  segunda. Con ~0,09 % por operación, la v4 necesita ~110 ganadoras por cada pérdida del 10 %.
  Preparado `research/mm_trend.py`: filtro de tendencia de 1, 2 y 4 h (no ir contra un movimiento de X %) y límite de
  pérdida por moneda (tras perder > 2 % o > 5 %, 2, 6 o 24 h fuera), con el método de `mm_cooldown.py`. Muy pocas
  pérdidas grandes: orienta, no prueba.
- **Resultado (VPS 16-12, 525 entradas, 6 pérdidas grandes con las reglas de la v4, suma +0,033):**
  - ❌ No ir contra un movimiento de horas: empeora casi siempre. Las entradas contra un movimiento > 5 % en 4 h son
    de las mejores (+0,10 % de media, 0 pérdidas grandes).
  - Sorpresa (vista después de mirar, hipótesis): 4 de las 6 pérdidas grandes llegan cuando el precio venía A FAVOR
    > 2 % en 4 h (media −0,08 %, 205 entradas): el golpe llega cuando el movimiento se da la vuelta.
  - Límite por moneda «pierde > 2 % → 24 h fuera»: suma +0,345 frente a +0,033, evita 5 de 6 pérdidas grandes, las
    que quita perdían −0,21 % de media. No pasa la regla de las dos mitades por muy poco (mitad 1: 0,2203 frente a
    0,2222) porque todas las pérdidas grandes cayeron en la mitad 2 (16-12): en la mitad 1 casi no actúa.
- **Revisión por el aviso del −6 % (16-12, tercera pérdida grande de la v4):** largo en O-USDT-SWAP a 1,2034 a las
  16:59, justo tras una subida violenta (+5 % en ~5 min, velas de 1 min con 3-4 % de rango). Cayó a 1,097 (−8,8 %)
  en 6 min, se recuperó a 1,18 a las 17:30 y a las 17:35 tocó el stop de catástrofe (1,0813, −10,2 %). La v4 lleva 67
  operaciones: 64 ganadoras (+0,09 % de media) y 3 de −10 % (4,5 %, frente a 1-1,7 % en el historial de 30 días,
  que era optimista porque daba por ejecutadas todas las órdenes). Resultado −6,9 %. Lectura: la pérdida grande llega
  cuando la moneda se mueve muchísimo más que nuestro objetivo (rango de minutos ≫ spread); es la selección adversa
  que el historial de velas no ve.

- **Estudio con el historial (idea del usuario, 16-12): «que el bot vea cómo se mueve la moneda y sepa cuándo
  parar».** `research/mm_regime.py`: velas de 1 min de OKX de 30 días y 9 monedas del escáner, 53.500 entradas
  simuladas (cada 5 min, largo y corto, reglas de la v4; optimista en absoluto porque supone que todas se ejecutan),
  709 pérdidas grandes. Resultados:
  - ❌ Estado del mercado antes de entrar (volatilidad frente a la normal, movimiento de 1 y 4 h, posición en el rango
    del día, volumen, rotura de máximos/mínimos): ninguna variable separa bien las pérdidas grandes (1 %-1,7 % en
    todos los quintiles). La regla elegida con el pasado empeora el bloque siguiente en los 4 bloques de 5 días.
  - ❌ Límite por moneda tras una pérdida (2 % o 5 %, 1-24 h fuera): empeora; las entradas que quita ganaban de media.
    El buen resultado del día 16 era un solo día con pérdidas seguidas en JELLYJELLY.
  - Salidas: stop 10 % con 2-4 h es lo mejor; cuanto más ajustado el stop, peor (1 %: −6,8 frente a +8,3). Confirma
    con 30 días lo visto con la v2 y apunta a que v5/v6/v8/v9 perderán a la larga. 2 h frente a 4 h: empate.
  - Conclusión: con precios y volumen no se ve venir la operación complicada; es el coste de la estrategia. Lo que
    las velas no ven es el libro de órdenes (quién empuja): pieza C con la grabadora.
  - **Decisión del usuario (16-12):** no lanzar v11 ni v12; seguir con la pieza C.
- **Pieza C, una semana (22-12, RESULTS §67):** 2.012 entradas con libro; ningún modelo ni variable anuncia las tóxicas (AUC ≈ 0,5). La revisión del 15-01 sigue en pie, con este indicio en contra.
- **Pieza C con la grabadora (16-12):** `research/mm_book.py` simula entradas cada 2 min en las monedas grabadas
  (spread ≥ 0,14 %) con la foto del libro y las operaciones de cada segundo. Solo se ejecutan si alguien opera
  atravesando nuestro precio (selección adversa incluida), salida de la v4, y las 13 variables de `mm_features.py`
  antes de entrar. Terciles con dos mitades y el modelo validado hacia delante. Ejecutar ahora para un primer vistazo
  y otra vez hacia el 22-12 con una semana grabada.
  - **Primer vistazo (VPS 16-12, 24 h, 168 entradas ejecutadas, solo 4 MAL, casi todo JELLYJELLY):** sin
    conclusiones. Lo único estable en las dos mitades: entrar cuando el precio de los últimos 5 min venía en contra
    (`ret_300` bajo) da más MAL (5 % frente a 0 %), pero son 4 casos. El modelo aún no puede entrenarse. Repetir el
    22-12 con `--cada 30` (4 veces más entradas).

- **Comparador para la revisión del 14-01 (16-12):** `python -m edge_lab comparar`. Cada comparación solo usa las
  horas en que todas sus versiones estaban en marcha, y se repite en las dos mitades. Umbrales fijados hoy, antes de
  ver los datos: v4 > v6 > v5 en rentabilidad de la cuenta; pares con/sin pausa (v4/v7, v5/v8, v6/v9) a menos de
  1 punto; v10 con la media por operación de la v4 a menos de 0,05 puntos y rentabilidad y caída de 1,5× a 4× las de
  la v4. También: antes/después de la ejecución parcial (corte 16-12 13:00 UTC, `--corte` para cambiarlo) y la
  adaptativa frente a cada versión fija (sin regla, orientativo).

## Estudio de noticias (preparado el 16-12-2026, se ejecuta el 15-01-2027)

`research/news_study.py`. Método fijado antes de mirar: se opera al minuto siguiente de VER la noticia, con velas
de 1 min de OKX, 0,10 % de coste ida y vuelta, y solo noticias frescas (≤ 60 min de retraso; sin la primera lectura,
que trae titulares atrasados). Cuatro hipótesis deciden; lo demás es exploratorio:
- **H1** datos macro de impacto alto de EE. UU.: BTC/ETH se mueven ≥ 1,5× lo normal a esa hora en los 15 min
  siguientes, en las dos mitades y con ≥ 10 datos → proponer una versión de microtransacciones que no abra de −5 a
  +15 min alrededor de esos datos (la utilidad más probable: evitar la selección adversa, no adivinar la dirección).
- **H2** hackeo → la moneda cae en 1 h; **H3** listado en Binance → la moneda (con perpetuo en OKX) sube en 1 h;
  **H4** retirada (OKX/Binance) → cae en 1 h. Regla: ≥ 20 casos en la mitad 2, media neta > 0 con t ≥ 2, y > 0 en
  la mitad 1.
- También mide cuánto tarda en llegarnos cada fuente y si el precio ya se había movido la hora anterior (si es así,
  llegamos tarde). Probado en local con 177 titulares de las pruebas: funciona; sin resultados todavía.

## El cerebro: aprender antes de que pase (diseño, 16-12-2026) — núcleo del proyecto

Idea del usuario: un bot que aprenda con conocimiento previo (historial, libro, noticias…) a ver venir lo que puede
pasar y que tome las decisiones. Investigación y diseño completos en `docs/cerebro.md`: meta-etiquetado para la
entrada, riesgo de catástrofe para la salida, bandidos para el reparto y un agente analista (tarea programada de
Claude, sin API de pago) que investiga y propone; el usuario aprueba. Criterios de éxito y de abandono fijados en la
sección 7.
- **Fase 1, memoria (hecha el 16-12):** variables con un solo código para vivo, grabadora e historial (un test
  comprueba que vivo = grabadora); memoria `data/brain/memory.sqlite`. En vivo apunta cada 60 s compra y venta en las
  monedas del escáner y lo que se veía en cada entrada real de la v4, sin decidir nada. Se etiqueta y se copia cada
  noche. `research/brain_build.py` reconstruye desde la grabadora y desde 30 días de velas. Detalle en
  `docs/cerebro.md` §12. Fase 2 (16-12): `research/brain_train.py`; con el historial (solo velas) **no pasa**: LightGBM evita el 76 % de las pérdidas grandes pero quita el 73 % de las ganadoras (AUC ≈ 0,5). **Siguiente:** repetir con la grabadora el 22-12 (`brain_train.py --fuente grabadora`), solo como indicio. Cobertura (16-12, `research/recorder_coverage.py`): ~260 oportunidades en 3 días porque las monedas que abren spread solo se grababan mientras el escáner las elegía. Desde el 17-12 la grabadora sigue también las 10 candidatas del escáner (volumen ≥ 5 M$, spread por dentro ≥ 6 pb) sin operarlas; la prueba que cuenta pasa al 06-01-2027 (~20 días). Fase 3 (16-12): el cerebro opina a la sombra en cada oportunidad en vivo con el último modelo de cada tipo, sin decidir; `python -m edge_lab cerebro sombra` y una línea 🧠 en el resumen diario; revisión el 14-01-2027.
- **Investigador** (`docs/investigador.md`, 16-12): que el laboratorio haga el ciclo de investigación solo. Auditor nocturno en el VPS (sin IA) más una tarea semanal de Claude en la nube que propone versiones nuevas en un PR; el usuario aprueba. El usuario lo quiere **diario** (16-12). Hechos A (auditor: `python -m edge_lab auditar`, cada noche con la copia, línea 🔎 en el resumen) y B (registro de ideas: `research/ideas.json`, `python -m edge_lab ideas`). Hechos también C (`docs/investigador/INSTRUCCIONES.md`) y D (tarea diaria en la nube a las 05:43 UTC: diario en `docs/investigador/diario/`, PR en borrador en ramas `investigador/AAAA-MM-DD`, aviso al móvil). Ensayo de la cadena nocturna (16-12): copia → datos del investigador → todos sus comandos → tests, con un clon limpio; faltaba el estado del panel en la copia (`report` y `analizar` no funcionaban): ahora se copia en `state/` y se restaura con `EDGE_PUBLIC_DIR`. Hecho E (16-12): marcador (`python -m edge_lab marcador`, panel Investigación → Marcador, línea 🔬 en el resumen); regla fijada antes de la primera propuesta: una versión suya gana si su cuenta rinde más que su base en todo el periodo y en las dos mitades, con ≥ 14 días y ≥ 30 operaciones. Siguiente: revisar el investigador el 16-03-2027 (criterio: ≥ 1 versión suya gana en papel a la versión de la que salió). Primera sesión diaria (17-12): idea `mm-v4-stop-intermedio` probada, no pasa (RESULTS §28).
- **Autonomía** (`docs/autonomia.md`, 17-12): el objetivo real del usuario es que el sistema decida, aprenda y crezca solo y que gane permiso para usar dinero real de menos a más. Diseño: la IA solo inventa y quita riesgo; un **torneo** con reglas fijas elige y retira variantes (genoma de parámetros que entran solas en papel); el director reparte; una **escalera** sube el capital real 0 → 10-15 € → 25 € → 50 € → 100 € → techo del usuario, y lo baja sola; la IA se despierta por eventos y actúa por un buzón de acciones que quitan riesgo. Paso 1 hecho (17-12): genoma (`research/genoma.json` en la rama `genoma`, leída cada 30 min; rangos fijos; variantes congeladas; ≤ 12 vivas y ≤ 3 nuevas al día) y torneo cada noche desde las 03:00 UTC (reglas fijadas el 17-12: ≥ 14 días y ≥ 30 operaciones; se retira si va peor que la v4 en todo o en una mitad, si salta su freno o a los 60 días; gana con t ≥ 2 + 0,5·log2(N)). Las ganadoras optan al director; el resto no. `python -m edge_lab genoma`. Siguiente: paso 2 (reentreno nocturno del cerebro) hacia el 06-01. **IA por eventos investigada (17-12, §6 de autonomia.md):** el VPS puede lanzar una tarea de Claude con una llamada HTTP y un token que solo dispara esa tarea, gastando del plan Pro (sin API de pago). Construido el 17-12: oyente → tarea «Vigilante edge-lab» → buzón (rama `acciones`) con acciones que solo quitan riesgo, `/deshacer` por Telegram; topes de 6 despertares al día y uno cada 3 h por tipo. Probado de punta a punta el 17-12 (aviso a001 llegado por Telegram); las dos tareas necesitan los repositorios en sus ajustes (añadidos el 17-12). **Funding extremo en papel (17-12):** `funding_extreme` en OKX con la regla exacta de RESULTS §32 (≥ 0,2 % por 8 h → contra los apalancados 72 h, 10 posiciones de 10 $, 20 pb ida y vuelta); revisión con ~100 sucesos el 17-02-2027. Pruebas del 17-12 (§29-30 de RESULTS): ni el filtro de monedas ni las velas anticipan las entradas que acaban en stop; la pérdida es selección adversa al entrar. Preparada la prueba con el libro sobre entradas reales (`research/mm_entry_book.py`, regla fijada antes de los datos) para el 22-12 y el 06-01. `/ayuda` por Telegram y `python -m edge_lab ayuda [--send]`: chuleta de todos los comandos (`edge_lab/help_text.py`; añadir ahí cada comando nuevo, el test lo exige). **Decisión del usuario (17-12):** no hacer la escalera (paso 3) por ahora: cuando una estrategia pase sus reglas, el director le da capital real dentro del techo que fije el usuario (`EDGE_REAL_CAPITAL`, empezando pequeño), con los frenos de `edge_lab/execution.py`. **Listados de Binance en papel (17-12):** comprar tras un listado ganaba hasta 2025 y pierde en 2026 (RESULTS §33); la idea contraria se prueba solo hacia delante en `listing_binance` (corto 4 h, 10 $ por moneda; a la sombra largo y corto a 15 min, 1 h y 4 h). ~3 sucesos al mes: mirada intermedia el 17-06-2027 y revisión con ≥ 40 el 17-12-2027. **Sucesos como datos (17-12):** `edge_lab/events.py`: una plantilla para las estrategias de sucesos (fuente funding, listado o desbloqueo; filtro; entrada respecto al suceso; plazo; sentido; cobertura con BTC; stop de catástrofe) que el investigador lanza solo desde el genoma (ids `s001`…), sin PR ni despliegue. Torneo con reglas absolutas fijadas antes (docs/autonomia.md §4). Un concentrador lee las fuentes una vez para todas (calendario en proceso aparte: 49 MB el principal). **Pendiente para el futuro (petición del usuario, 17-12):** que el oyente del vigilante avise al momento si el laboratorio se reinicia más de 3 veces en una hora (el 17-12 un bucle de reinicios por memoria solo se vio a mano). **Desbloqueos en papel (17-12):** el mejor indicio de sucesos (RESULTS §34: +0,9 a +3,7 pp sobre días al azar) se prueba hacia delante en `token_unlocks`: corto 10 $ en la moneda + largo 10 $ en BTC de D−7 a D+2 en cliffs ≥ 1 % (DefiLlama), con funding real, ≤ 5 abiertos; revisión con ≥ 40 sucesos el 17-02-2027. La lectura diaria del calendario va en un proceso aparte (≈ 120 MB: dentro del proceso principal superaba el límite de 400 MB de PM2 y reiniciaba el laboratorio).
- **Panel rediseñado (16-12):** pestañas Resumen (con «Hoy»: auditor, próximas revisiones, cerebro e investigador), Estrategias (familia Microtransacciones aparte con el comparador; cada tarjeta muestra desde cuándo existe, su revisión y sus cambios), **Cerebro** (memoria, modelos y sombra con calibración), **Investigación** (auditoría, calendario, ideas, investigador y fechas), Dinero real y Sistema (mercados + registro). Los datos nuevos salen de `edge_lab/lab_view.py`, cada 5 min.

## Capa adaptativa (propuesta, 15-12-2026)

Idea del usuario: que el sistema aprenda de las operaciones en vivo en vez de depender de reglas fijas y del freno.
Investigación y diseño en `docs/capa_adaptativa.md` (mercados adaptativos, selección con olvido, detección de
cambios, meta-etiquetado, selección adversa, validación). **Pendiente de aprobar:** piezas A (selector por moneda
entre v2/v3/v4 o no operar) y B (freno por moneda con Page-Hinkley), y la C (modelo de entrada) en ~2-4 semanas.
- **Decisión del usuario (15-12):** construir A y B. Hecho: estrategia **Microtransacciones adaptativa**
  (`market_maker_adapt`) en papel, en paralelo. Necesita la v4 desplegada para aprender de ella. Al principio operará
  poco (≥ 30 operaciones de una versión en una moneda). Revisión ~14-01-2027 con v2/v3/v4. Pieza C: ~mediados de
  enero, con los datos de la grabadora.
- **Pieza C preparada (15-12):** `research/mm_features.py`. Reconstruye con la grabadora 13 variables al entrar
  (spread, desequilibrio de tamaños, OFI, flujo comprador/vendedor, movimiento previo, volatilidad, actividad, hora),
  las analiza por terciles con comprobación en dos mitades y valida hacia delante una regresión logística (hueco de
  4 h; se salta la entrada si su valor esperado previsto es negativo). Probado con datos sintéticos con una señal
  conocida. Ejecutar en el VPS de vez en cuando; decisión con ~2.000 operaciones.
- **Primer indicio (VPS, 15-12, 94 operaciones con datos, solo 8 MAL):** el desequilibrio de tamaños en el mejor
  precio (`imb_l1`) apunta en la dirección esperada y estable en las dos mitades: con el libro en contra, 12,5 % MAL;
  a favor, 0 %. El OFI de 60 s es la más fuerte pero no estable. Con 8 operaciones malas no es concluyente: dos
  operaciones pueden cambiarlo. El modelo aún no puede entrenarse (mínimo 50 operaciones por parte de entrenamiento).
  Volver a ejecutar hacia el 22-12.
