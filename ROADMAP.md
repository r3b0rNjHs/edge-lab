# Hoja de ruta

Lista única de lo hecho, lo pendiente y las fechas de revisión, para no perder nada por el camino.
Se actualiza en cada cambio. Las fechas están juntas en «Calendario de revisiones». Las reglas de éxito de cada estrategia están en el README (fijadas de antemano).

## Calendario de revisiones (lista única)

Todo lo que hay que mirar en una fecha está aquí y en `edge_lab/reviews.py` (un test comprueba que coinciden).
El resumen diario de Telegram muestra lo que toca hoy, lo atrasado y lo de los próximos 7 días (el semanal, 30);
`python -m edge_lab calendario` lo lista entero. Al hacer una revisión: quitarla de los dos sitios y apuntar el
resultado en su sección. Las fechas por número de operaciones son orientativas: se adelantan si se llega antes.

| Fecha | Qué | Cómo |
|---|---|---|
| 02-01-2027 | 🟡 ¿Sigue llegando Binance tras su cierre en España (31-12)? Avisos de altas y archivos públicos desde el VPS (palanca 1, 21-12) | `pm2 logs edge-lab (buscar «binance») · python research/externos.py` |
| 06-01-2027 | 🧠 Cerebro con la grabadora ampliada (~20 días): la prueba que cuenta de la fase 2 con libro | `python research/recorder_coverage.py · python research/brain_build.py grabadora · python research/brain_train.py --fuente grabadora · python research/mm_entry_book.py` |
| 13-01-2027 | 🔁 Microtransacciones v2 (30 días) | `python -m edge_lab analizar market_maker_v2` |
| 14-01-2027 | 🔁 Microtransacciones v2 y v4 frente a las archivadas el 28-12 (v3, v5-v10, adaptativa; su papel sigue en el registro y en research/archivo) (expectativa fijada: v4 > v6 > v5; pares con y sin pausa parecidos; v10 = % por operación de la v4 con 2-3× rentabilidad y caídas; antes/después de la ejecución parcial) + repetir mm_cooldown.py y mm_trend.py | `python -m edge_lab comparar · y analizar market_maker_vN` |
| 14-01-2027 | 🧠 Cerebro a la sombra: 4 semanas (regla fijada el 16-12; si no pasa, §7.7: dejar de invertir tiempo en anticipar las pérdidas de microtransacciones) | `python -m edge_lab cerebro sombra` |
| 15-01-2027 | 💥 Liquidaciones (método fijado en RESULTS) | `python -m edge_lab liquidations` |
| 15-01-2027 | 📰 Noticias: ¿algún tipo de noticia anticipa el precio? (H1-H4 fijadas) | `python research/news_study.py` |
| 15-01-2027 | 🧠 Pieza C: ¿hay ~2.000 operaciones para decidir el modelo de entrada? | `research/mm_features.py y research/mm_book.py` |
| 17-01-2027 | 🇪🇺 Microtransacciones v10 en OKX Europe: el gemelo en las X-Perps (30 días; regla fijada el 18-12 en ideas.json, mm-v10-xperps) | `python -m edge_lab analizar market_maker_v10_xp` |
| 18-01-2027 | 🔁 Gemelo de la v10 en el contado de OKX Europe (30 días; regla fijada el 18-12 en ideas.json, mm-v10-spot-eea) | `python -m edge_lab analizar market_maker_v10_spot` |
| 18-01-2027 | 🔁 Microtransacciones v10 en Kraken: el gemelo en sus perpetuos (30 días; regla fijada el 19-12 en ideas.json, mm-v10-kraken) | `python -m edge_lab analizar market_maker_v10_kr` |
| 19-01-2027 | 🔁 Microtransacciones v12: la v10 con freno de volatilidad (30 días; regla fijada el 20-12 en ideas.json, mm-v12-freno) | `python -m edge_lab analizar market_maker_v12 · y comparar con la v10` |
| 22-01-2027 | 🔀 Arbitraje (30 días desde el 2.º reinicio, 23-12, con el control de retraso de los datos) | `python -m edge_lab analizar arbitrage` |
| 23-01-2027 | 🔁 Microtransacciones v13: la v10 con spread según la volatilidad (30 días; regla fijada el 24-12 en ideas.json, mm-v13-papel) | `python -m edge_lab analizar market_maker_v13 · y comparar con la v10` |
| 23-01-2027 | 🔁 Microtransacciones v13 en Hyperliquid (30 días; misma regla que la v13, mm-v13-papel, y mm-hyperliquid) | `python -m edge_lab analizar market_maker_v13_hl · y comparar con la v13 · con funding: python research/mm_hl_funding.py COPIA.sqlite` |
| 23-01-2027 | 🌙 Hora mágica (40 días) | `python -m edge_lab analizar night_hour` |
| 26-01-2027 | 🔁 Microtransacciones v14: la v13 aguantando hasta 24 h con stop al 20 % (30 días; regla fijada el 26-12 en ideas.json, mm-v14-papel) | `python -m edge_lab analizar market_maker_v14 · y comparar con la v13` |
| 27-01-2027 | 🔁 Microtransacciones v15 y v16: la v14 con tope de 1/3 por moneda; la v16, además, aparcando el golpe hasta 7 días (30 días; reglas fijadas el 26-12 en ideas.json, mm-v15-papel y mm-v16-papel) | `python -m edge_lab analizar market_maker_v15 / market_maker_v16 · y comparar con la v14 (t por días, caída máxima, capital)` |
| 28-01-2027 | 🔁 Microtransacciones v17: la v16 con lote doble cuando Binance ya se ha ido en contra (30 días desde el despliegue; regla mm-v17-papel) | `python -m edge_lab analizar market_maker_v17 · y comparar con la v16 en los mismos días (t por días, capital, contador gap_doubled_secs)` |
| 28-01-2027 | 🔁 Microtransacciones v20 y v21: las dos puertas juntas y la puerta más exigente (30 días desde el despliegue; reglas mm-puerta-y-vpin y mm-puerta-umbral-2) | `python -m edge_lab analizar market_maker_v20 · market_maker_v21 · y comparar con la v16 y la v18 en los mismos días (t por días, caída, capital)` |
| 28-01-2027 | 🔁 Microtransacciones v22: la v16 con spread ≥ 0,10 % (30 días desde el despliegue; regla mm-v16-spread-10, empate en el simulador, RESULTS §155) | `python -m edge_lab analizar market_maker_v22` |
| 28-01-2027 | 🔁 Microtransacciones v16 en Hyperliquid (30 días desde el despliegue; regla mm-v16-hl) | `python -m edge_lab analizar market_maker_v16_hl` · comparar con la v13 de Hyperliquid en los mismos días · con funding: `python research/mm_hl_funding.py COPIA.sqlite` |
| 28-01-2027 | 🔁 Microtransacciones v19: la v16 con el VPIN rápido (30 días desde el despliegue; regla mm-v19-papel) | `python -m edge_lab analizar market_maker_v19 · y comparar con la v16 en los mismos días (t por días, caída, capital, contadores vpin_block_secs)` |
| 28-01-2027 | 🔁 Microtransacciones v18: la v16 con la puerta de desplomes (30 días desde el despliegue; regla mm-v18-puerta-desplomes) | `python -m edge_lab analizar market_maker_v18 · y comparar con la v16 en los mismos días (t por días, caída, capital, contadores crash_block_secs)` |
| 29-01-2027 | 🔁 Microtransacciones v23: la v16 con seguro contra desplomes (30 días desde el despliegue; regla mm-cortar-largos-sacudon, empate en el simulador, RESULTS §159-§160) | `python -m edge_lab analizar market_maker_v23` · comparar con la v16 y contar cuántas veces saltó el seguro y los días de caída general (§167) |
| 29-01-2027 | 🔁 Microtransacciones v24: la v16 con umbral de spread por moneda (30 días desde el despliegue; regla mm-escaner-por-moneda, empate a favor de la fiabilidad, RESULTS §169) | `python -m edge_lab analizar market_maker_v24` · comparar con la v16 en los mismos días |
| 12-02-2027 | ⚡ Ruptura, 💧 liquidez ±20 % y cubierta, 📊 rejilla (60 días) | `python -m edge_lab analizar breakout / lp_wide / lp_hedged / grid` |
| 15-02-2027 | ⏱️ Latencia de los avisos de Upbit: ¿≥ 30 avisos medidos? ¿Mediana ≤ 60 s y 70 % ≤ 90 s con < 5 % de 429? (regla upbit-avisos-segundos) | kv upbit.latency · edge_lab.upbit_watch.stats |
| 17-02-2027 | 🔥 Funding extremo (~100 sucesos; regla de RESULTS §32 sin tocar) | `python -m edge_lab analizar funding_extreme` |
| 17-02-2027 | 🔓 Desbloqueos de tokens (≥ 40 sucesos; regla de ideas.json sin tocar) | `python -m edge_lab analizar token_unlocks` |
| 01-03-2027 | 🇪🇺 Ronda 6: ¿TTWO (Bollinger y RSI(2)) y NOW (VIX alto) ya tienen ≥ 60 días de X-Perp para la réplica? (RESULTS §45). Y repasar los mercados nuevos de Hyperliquid para el escáner (ibs-more-hl) | `python -m research.xperp_check` |
| 10-03-2027 | 🌃🌏 Derivas nocturnas CME, internacional y Asia (60 noches) | `python -m edge_lab analizar overnight / world_overnight / asia_overnight` |
| 15-03-2027 | 🇰🇷 Corto 24 h tras un alta en Corea: repetir §64 con las altas grabadas hacia delante (≥ 30 casos; regla sin tocar) y mirar s010 | `python research/bithumb_altas.py` (RESULTS §64) |
| 15-03-2027 | 🌐 Radar de Hyperliquid: repetir el funding con más meses | `RESULTS §18` |
| 16-03-2027 | 🔬 Investigador diario: ¿alguna versión propuesta por él gana en papel a la versión de la que salió? Si no, revisar el diseño | `docs/investigador/diario/ · python -m edge_lab ideas · comparar` |
| 15-04-2027 | 📊 IBS EE. UU., IBS Nasdaq-100 y Corea en Hyperliquid (30 operaciones; antes si llegan) | `python -m edge_lab analizar ibs / ibs_hl / ibs_hl_ewy` |
| 15-04-2027 | 🇪🇺 IBS Nasdaq-100 en OKX Europe frente a Hyperliquid (30 operaciones; ideas.json, ibs-xperps) | `python -m edge_lab analizar ibs_xp_qqq / ibs_hl` |
| 15-04-2027 | 🇪🇺 IBS Nasdaq-100 y Corea en Kraken frente a Hyperliquid (30 operaciones; ideas.json, ibs-kraken) | `python -m edge_lab analizar ibs_kr_qqq / ibs_kr_ewy` |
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

### 1. Ahora (no espera datos)

- **Binance en milisegundos (`mm-ms-adelanto`, §145):** en diciembre separa los golpes (−0,21 % y 9 veces más golpes cuando Binance se ha
  ido en contra en el último medio segundo); en octubre-noviembre no. Desempate con junio-julio hecho (§147): no pasa. Grabadora Binance-OKX al cuarto de segundo conectada
  (`leadlag.py`, monedas fijas + las de las micro que tiene Binance): **falta desplegar (usuario)**; sus archivos no van a la copia, así
  que en unos días habrá que subirlos como los de la grabadora.
- **Mejoras de la investigación del 27-12 (`docs/mejoras_2026-12.md`, petición del usuario), por orden:** (0) ~~probar con el historial de Binance si va por delante~~ hecho, no pasa (§143): con datos por segundo no se
  ve, y más de la mitad de las operaciones son en monedas sin Binance; (2) ~~latencia en el simulador~~ hecho (§144): la v16 aguanta 0,3 s (t 3,50), pero diciembre queda casi a cero; desde ahora
  todo se compara con 0,3 s; medido el 27-12 desde el VPS: 0,3 s con conexión nueva, ~0,1-0,15 s estimado con la conexión abierta, así que 0,3 s es prudente; (1) grabar cada segundo el precio de
  Binance de las monedas del escáner: según la literatura, las micro solo ganan con una señal externa (Claude lo prepara, el usuario despliega);
  (2) latencia en el simulador y repetir la v16 con ella (Claude); (3) ~~pruebas por familia y Sharpe deflactado en el auditor~~ (hecho el 28-12, `edge_lab/multitest.py`: el auditor
  lo enseña con ≥ 14 días; despliegue con lo siguiente) y una «bóveda» de datos que se usa una sola vez (jun-jul ya usada para la v16, §147);
  decisión del usuario (28-12): solo informativo, se mide y se enseña en el panel («¿Ventaja o suerte?», pestaña de auditoría), no se exige para el dinero real; (4) ~~un verificador fijo que intente romper cada resultado~~ (hecho el 28-12: `research/verificar.py`; con §148 y §149 da los
  mismos veredictos que razonamos: doble lote y puerta = empate, salir en cada aviso = pierde, salida fuerte = empate en contra de la fiabilidad); (5) `mm-vpin`, cortacircuitos
  por flujo tóxico, con datos de Binance (Claude); (5b) `mm-avellaneda`: inclinar las órdenes según el inventario, la salida
  dinámica clásica (Claude); (6) decisiones del usuario: servidor barato de investigación y despliegue automático.
- **Desplegar el cambio de la grabadora (usuario, con el próximo despliegue):** graba el perpetuo global de las X-Perps de la v10_xp
  (`mm-precio-separado`, §142). Las X-Perps pasaron su revisión del 28-12 (10 monedas), pero la v10_xp pierde: la clave parece ser no
  entrar cuando la X-Perp está muy separada del global. Prueba el 17-01 (Claude).
- **El cerebro decide la salida de las posiciones aparcadas (`mm-cerebro-aparcado`, petición del usuario 27-12):** con solo las velas no
  pasa (§136). Se reintenta con las posiciones aparcadas reales de la v16 y la grabadora cuando haya ≥ 100 (~febrero, Claude). Aviso de §136:
  en general aguantar ≈ salir, así que la v16 hay que juzgarla por su papel (27-01).
- **v16 en papel = v15 + aparcar el golpe (7 días, stop del 40 %; `mm-aparcar`, §135): en marcha desde el despliegue (sí del usuario, 27-12).** La primera variante que gana en
  los tres tramos (t 3,95; caída máxima −2,54 $). Prueba de verdad con el historial del 26-12 al 25-01 (~27-01, Claude).
- **v15 en papel = v14 con tope de 1/3 del capital por moneda (`mm-tope-tamano`, §134): en marcha desde el despliegue (sí del usuario, 27-12).** Más fiable que la v14 en los
  tres tramos (t 2,06 frente a 1,92; caída máxima de diciembre −7,5 $ frente a −11,4 $) a cambio de ganar menos.
- ~~**Atascos del bucle**~~ **resueltos (26-12, 20:30 UTC, lectura de 1 h tras el despliegue de 373b774):** 11 s por hora después del
  arranque (límite 60) y el peor de 1,3 s (límite 2). Antes: ~160 s/h (24-12), ~71 (26-12 mañana), ~47 (26-12 tarde). Lo que quedaba: montar
  el panel de una vez (0,56 s de media, hasta 2,4 s), ahora por pasos (el paso más largo, 0,65 s). Queda algo en `compare` (`round_trips` y
  `equity_series`, ~1 s cada vez): solo si vuelve a subir. (Recoge a106, a108, a109, a113, a121, a126, a131, a133 y a139.)
- ~~**Variables nuevas en `features.py`**~~ hechas el 26-12 (versión 2 de las fórmulas; las de la 1 no cambian): `vol_300` (σ de 300 s),
  `imb_l5` e `imb_l5_60` (desequilibrio de 5 niveles, de `book5_1s`; vacías sin ese libro) y `bday_month` / `bday_left` (día hábil de
  la bolsa de EE. UU.; festivos de NYSE de 2026 añadidos a `korea.NYSE_CLOSED`). Iguales en vivo y en la grabadora (test). Las pruebas
  fijadas antes (cerebro 06-01, sombra 14-01) van sin ellas: `brain_train.py` solo las usa con `--v2`. Desplegado el 26-12 a las 19:29 UTC.
- ~~**Escáner grabado cada minuto (§98)**~~ hecho el 26-12: tabla `scanner_1m (ts, inst, bid, ask, vol_usd, inner_bp, selected)` en la
  grabadora, con cada perpetuo de spread interior ≥ 6 pb en cada pasada del escáner principal; la fase (segundo del minuto) queda en `ts`.
  Desplegado el 26-12 a las 19:29 UTC.
- ~~**`reequilibrio-comprar` (investigador, §127)**~~ hecha el 27-12 (§138): no pasa en 1986-2002; lo explican pocos meses.
- ~~**`etf-apalancados-solitaria` (investigador, §138, 27-12)**~~ hecha el 28-12 (§154): spread medido (unos 2,7 pb con comisión) y no pasa, con el signo contrario.
- **`funding-acciones-cesta` (investigador, §154, 28-12):** cesta semanal de acciones de Hyperliquid según su funding. Bajar el historial (~30 min) y prueba única.
- **`dividendo-perpetuo` (investigador, §154, 28-12):** contar los dividendos ≥ 1 % de las acciones de `xyz:` en 2026; con < 15 queda solo como regla de riesgo.
- **Microtransacciones y apertura de EE. UU. (vigilante a155, 28-12):** medir si conviene evitar los perpetuos de acciones (USAR y similares) en los primeros
  minutos tras las 14:30 UTC, contando lo que se dejaría de ganar. Regla antes de mirar; es un solo caso (−10,8 % en la v4).
- **El aviso de pérdida grande, con su importe (vigilante a156, 28-12):** el oyente despierta a la IA por porcentaje (−6 %) aunque sean 0,08 $. Propuesta: enseñar el
  importe y no despertar por menos de un mínimo (p. ej. 0,5 % de la cuenta); dejarlo en el registro. Cambio en `edge_lab/watcher.py` (Claude).
- **La v10 en OKX Europe se paró por su freno el 27-12 a las 03:34 UTC, a los 8 días (vigilante a146).** No llega a los 30 días que pide su regla.
  De lo perdido (−20,1 % en 1.834 operaciones), unas tres cuartas partes son HOME (−9,0 $) y BTW (−6,2 $). **Decide el usuario:** (1) si se adelanta y se
  cierra la revisión del 17-01 (calendario, `reviews.py` e idea `mm-v10-xperps`); (2) si otra versión toma el relevo en las X-Perps, porque era la
  única que medía allí. Recomendación: cerrarla y esperar al examen de la v13 (23-01) antes de elegir relevo. No se reanuda.
- **Hipótesis H4 de las noticias (retirada → cae en 1 h) con el historial de Binance (investigador, §146, 27-12):** para la revisión del 15-01 no hace falta
  esperar casos de Binance: hay avisos desde 2022 con su hora. Ojo: −9 % de mediana ocurre en el primer minuto, así que cuenta desde cuándo se entra.
- **`calendario-resultados` (investigador, §106):** ¿pierden más las IBS de acciones sueltas (Intel) con resultados en la ventana? Regla antes.
- ~~Reiniciar el servidor una vez~~ **Hecho el 28-12 a las 14:34 UTC (núcleo 6.8.0-155; PM2 volvió solo).**
- **`mm-v16-hl` (investigador, 28-12): sí del usuario (28-12), `market_maker_v16_hl` en marcha desde el 28-12 a las 14:35 UTC.** Revisión
  el 28-01 frente a la v13 de Hyperliquid, con el funding medido aparte (con 7 días dentro puede pesar).
- **`seguro-caida-general` (investigador, §165, 29-12; Claude):** antes del 29-01, mirar si el historial de OKX tiene octubre de 2025 y simular ahí la v16 y la v23 el día del
  desplome general (10-10-2025). Si la v23 vende en el suelo, probar que el seguro no salte cuando caen ≥ 5 monedas a la vez. Regla fijada.
- **Las v14-v21 dependen hoy de una sola moneda (investigador, 29-12):** casi todas sus operaciones son AXIS en 24 horas (146 de 150 en la v16), y la v15, la v16, la v17 y la v19 han hecho las mismas.
  En las revisiones del 26 al 28-01, contar días y monedas distintas, no operaciones, y dar cada resultado con y sin AXIS. Es otro día de frenesí para `mm-dias-frenesi`.
- **Que el auditor cuente también las pérdidas abiertas (investigador, 29-12; Claude):** la v16 de Hyperliquid sale con el 100 % de aciertos, pero arrastra una compra de INIT con −17,5 %
  (−5,43 $ de unos 100). Desde que las versiones aparcan, la tabla «Ganadoras» engaña. Cambio en `edge_lab/audit.py`.
- **¿Llegarán con datos las v14-v21 a sus revisiones del 26 al 28-01? (investigador, 28-12):** (corregido el 28-12: sí operan, 20 cerradas cada una) contar sus operaciones el 07-01; si son pocas,
  proponer al usuario mover las fechas antes de mirar resultados.

### 2. Esperando datos (sin fecha fija)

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
- **Módulo de órdenes reales de microtransacciones en OKX Europe:** cuando una versión de micro pase su revisión y la v10_xp lleve días
  midiendo qué órdenes se ejecutan de verdad.
- **Kraken:** si el gemelo da buenos números (revisión 18-01), abrir cuenta sin ingresar para ver si activa derivados en España.
- **Horas de datos de EE. UU. (§65):** cuando haya meses de operaciones, ¿pierden más las micro esas horas?
- **Volatilidad como filtro (20-12, del descarte del régimen):** tendencia solo en calma, sucesos de caída solo en nervioso; con los meses de 2027.
- **Avisos de Upbit como filtro de riesgo de las micro (§53b, §60):** revisar en 2027 (Upbit avisa mucho más desde 2025); incluye no abrir largos de sucesos con etiqueta de riesgo de Upbit o Bithumb.
- **Upbit 429:** si tras noches tranquilas siguen los 429 del lector de sucesos, leer altas y etiquetas desde la API oficial (21-12).

### 3. Notas para las revisiones con fecha (se miran en esa revisión)

- **13-14/01, avisos de Corea y micro v2-v10:** INIT (a085 y a117: stops con Upbit «en vigilancia» y Bithumb «precaución», también en
  Hyperliquid), monedas con varias etiquetas a la vez (a079, HOME), repetir `research/mm_funding.py` (§86) y `research/mm_upbit.py` (§60).
  INIT otra vez (a154, 27-12: −10,4 % en la v13 de Hyperliquid tras recomprar con la moneda cayendo un 11 % en 12 min): medir si el freno de
  la v12 (3 % en 30 min) lo habría evitado y cuánto se dejaría de ganar.
- **19-01, v12:** qué monedas y horas tumbaron la v3 y la v10 (detenidas el 23-12; no se reabren a mano), JELLYJELLY (a094), DGAI (a104) y GPRO (a157, 28-12: corto
  contra una subida de varias horas, abierto quizá justo al soltarse el freno; stop de −10,1 %, unos 0,27 $. Comprobar la hora y medir, con regla antes, si conviene evitarlo).
- **13-01 y 23-01, INIT en Hyperliquid (vigilante a159, 29-12):** quinto y sexto stop de la v13 de Hyperliquid (28-12 a las 23:02 y 29-12 a la 01:40 UTC). Por las velas, el freno de la v12 no
  habría evitado el último: comprobarlo con el registro. Medir, con regla antes, si compensa no operar monedas «en vigilancia» en Upbit. La v16 de Hyperliquid no es un contraejemplo: gana 3,35 $ cerrados en INIT y pierde 5,43 $ abiertos.
- **23-01, v13 y v13 en Hyperliquid:** funding real con `research/mm_hl_funding.py` (decisión del usuario: no se toca la versión), STRN
  frente a la v12 (a138), repetir `research/mm_euforia.py` (§108), `mm-precio-separado` (a130, regla antes de mirar) y el peso de AKE.
- **Calibrar el simulador con la v13 real (`mm-sim-calibrar`, §132), ~06-01, Claude:** bajar el historial de OKX del 24-12 al 05-01 y
  comparar día a día con la v13 en papel. El 24-25-12 el simulador dio +3,72 $ y la real −7,99 $.
- **26-01, v14** (en el simulador perdió en diciembre, §132: −5,31 $; para el dinero real tiene que ganar en papel sin un día de frenesí): dar el resultado con y sin la moneda que más gana (§131: en el simulador, AKE fue el 70 % de octubre-noviembre en un
  solo día). Solo informa; la regla `mm-v14-papel` no cambia.
- **17-02, funding extremo y sucesos (s005, s006, s014):** dos cuentas, por operación y por moneda y ráfaga (a077; `analizar` ya da días y
  cadenas); s014 con y sin INIT y las compras con etiquetas de Corea (a132); prima coreana ≥ +15 % al entrar (a118); s005 «sin decidir» si el
  control no llega a 40 (a088); recalcular con tamaño = min(1, 4 % / volatilidad de 30 días) como regla de riesgo (§72).
- **15-03, Corea:** repetir §64 con las altas grabadas hacia delante (≥ 30 casos); si el vigilante ve «EUFORIA COREANA» en una moneda de las
  micro, repetir `mm-filtro-corea` (§74).
- **01-03, ronda 6:** TTWO, NOW y el escáner de Hyperliquid (`ibs-more-hl`).
- **Derivas nocturnas (10-03):** mirar aparte las noches de cambio de mes (§79, §91).
- **06-2027:** repetir HLP (§118, `research/fondos_hl.py`).
- **12-2027, repetir con la misma regla:** `reequilibrio-vuelta` (§127), interés abierto (§100), `cola-a-favor` (§105), monedas nuevas (§83),
  posición de minoristas B (§87), cestas (§102), BtcTurk (§76), `tendencia-en-calma` (§52) y `etf-apalancados-noche` (§138).

### 4. Reglas de riesgo para el dinero real (deciden cuando toque)

- Tope de 30 $ por moneda con 100 € (§66). Ningún corto sin stop puede perder más del 10 % de la cuenta si la moneda se multiplica por 8 en una
  semana: ≤ 1,4 % de la cuenta por corto o margen aislado (`riesgo-corto-x8`, §102). En sucesos con colas grandes, tamaño = min(1, 4 % /
  volatilidad diaria de 30 días) (§72). Stop del 30 % en el funding extremo (§57). Claves sin permiso de retiro.
- El saldo parado en USDC (Simple Earn ~4 %) solo con capital de miles y fuera de MiCA asumido (palanca 5).
- Riesgo regulatorio: los gemelos (X-Perps, Kraken, contado) existen para poder mudarse si un exchange deja de ofrecer perpetuos en España.

### 5. Algún día (sin fecha ni dato)

- Escáner universal: cada estrategia probada en cada mercado, con aprobación por mercado.
- Sentimiento de noticias sin coste (FinBERT, fuera del VPS).
- Interactive Brokers, cuando haya una estrategia de bolsa probada y varios miles de capital (`funding-fx-cubierto`).
- Informe fiscal cuando haya dinero real.
- LP con `feeGrowthInside` en una versión nueva, solo si se crean LP de rango estrecho (§89).
- Grabadora en la copia: a mano cuando haga falta para el simulador (no se automatiza: ~2 GB al mes).
- Más monedas a la vez en las micro (hoy máximo 3; poco efecto esperado).

- ~~mm-gap-lote-doble~~ (§148, no pasa: la t baja). El gap como aviso para no cerrar con pérdida (28-12): en los cuatro tramos la v16 cierra con pérdida solo 6 veces; 5 tardaron horas o
  días (un aviso de 10 s no cambia nada) y 1 fue rápida (RE, −42 % en 18 min, junio). Con 1 caso no se puede probar: se vuelve a mirar con
  la grabadora Binance-OKX cuando junte golpes rápidos en vivo (revisión de la v17, 28-01). La puerta de desplomes (v18) es la que ataca
  ese tipo de golpe.

- ~~mm-desplomes-mercado~~ (§149: el aviso pasa; la puerta empata a favor de la fiabilidad).

- **Herramientas de fuera (Claude, de `docs/mejoras_2026-12.md`):** comparar nuestro simulador `mm_replay` con hftbacktest en un mismo día (cola y latencia); mirar NautilusTrader como motor común simulación-vivo; Tardis.dev (de pago) solo si hace falta libro de Binance antiguo.
- **Volver a mirar los empates con el papel (Claude):** a partir de ahora los empates van a papel (decisión del usuario, 27-12). Primera: v17 (revisión 28-01).

- **Memoria cerca del límite (28-12, Claude lo vio en la lectura):** tras desplegar la v19, el bot sube de 230 MB a ~333 MB en 2 h y salta
  a 379-380 MB a las 04:20-04:30 (coincide con la copia nocturna: el cerebro etiqueta y el panel relee). El límite de PM2 es 400 MB:
  si se pasa, reinicia y corta las posiciones abiertas. Ya hecho: los búferes de la v18 ocupan un tercio (8901a94). Medido el 28-12 por el usuario: casi todo es memoria propia de Python (Anonymous 183-225 MB), el VPS
  tiene 7,7 GB con ~5 GB libres, y el bot se reinició 2 veces por el límite antes de las 08:40. Hecho: límite a 600 MB (necesita
  recargar PM2 una vez) y `edge_lab/memwatch.py`, que cada 30 min apunta qué contenedores crecen (kv `loop.mem`, en la lectura).
  Medidas del 28-12 (09:11-11:41): 272 → 385 MB sin más objetos de Python (unas 33.000 listas siempre): no es un objeto que crezca. Probado
  aquí: ni la predicción de LightGBM ni el camino entero de la v20 pierden memoria. Sospecha: fragmentación de malloc con varios hilos
  (OpenMP de LightGBM, el volcado del panel en otro hilo). Arreglos (28-12): LightGBM con un hilo, MALLOC_ARENA_MAX=2 en PM2 (recargar
  PM2 otra vez), y el recorte de la v18 para monedas que dejan de cotizarse. Tras el arreglo (12:33) crece igual al principio (225 → 269 MB en 28 min, antes 272 → 313):
  no basta, o el crecimiento de la primera hora es normal (búferes de 1 h que se llenan). memwatch apunta ahora cada 15 min el
  desglose de malloc (usada, huecos libres, mmap), los bloques de Python y los hilos, para saber si es fragmentación o memoria viva.
  Resultado (13:36-14:06): la memoria usada de malloc quieta (55 → 59 MB) y los huecos libres que guarda sin devolver creciendo
  (28 → 78 MB): es fragmentación. Arreglo: `malloc_trim` cada 5 min (memwatch.trim; kv `loop.mem` → trim). Los objetos de Python
  también suben (1,18 → 1,41 M) mientras se llenan los búferes de 1 h: mirar si se aplanan pasada la primera hora.
- **v20 (las dos puertas juntas) y v21 (puerta el doble de exigente), §151, robustas a comisiones ×1,5 (§152): hechas la noche del 28-12, desplegadas el 28-12 por la mañana.**
  Sus reglas fijadas antes decían «a papel» (v20) y «se propone» (v21): el usuario decide al desplegar.
- **v19 = v16 + VPIN rápido (§150, sí del usuario 28-12): desplegada (28-12, 02:03 UTC).** Cotiza como la v16 hasta juntar 12 h de
  una moneda; revisión 28-01. Probado con la puerta de desplomes: §151 (v20).
- **v18 = v16 + puerta de desplomes: desplegada (28-12, 00:15 UTC).** Variables en `brain/features.py`, modelo en `edge_lab/brain/models/` (5,6 MB, 24 MB de memoria), revisión 28-01.
- **Aviso de desplomes con los datos nuevos (Claude, finales de enero):** liquidaciones, 5 niveles y Binance en vivo de la grabadora, para subir la precisión hasta que salir al avisar compense (§149).

- **Agente del VPS: despliegue automático e investigación en el propio VPS (decisión del usuario, 28-12: «del despliegue automático me
  parece bien», «encontramos alguna solución para el investigador y así seguir usando este vps»).** Un solo proceso pequeño en el VPS,
  cada 10 min: (1) si main tiene un commit nuevo con el CI en verde y es horario permitido (nunca 20:45-23:10 UTC), despliega; si el bot
  no arranca bien, vuelve al commit anterior y avisa por Telegram; interruptor del usuario para pararlo. (2) Corre las simulaciones de
  una cola en el repositorio, con tope de memoria (2-3 GB), prioridad baja y 2 núcleos, y sube los resultados a la copia de seguridad:
  el bot y los otros servicios del VPS no lo notan. **Hecho (28-12): `deploy/agente.sh`, probado en una copia (despliegue, solo
  documentación sin reiniciar, espera de 2 h, tests rotos, interruptor, trabajo de la cola y subida). Instalado por el usuario el 28-12 a las 16:05 UTC
  (topes de memoria con systemd de usuario: sí).** Falta: comprobar un trabajo real de la cola; luego, pasar las simulaciones (y sus datos de historial) a la cola.
- **Recursos que gastamos sin usar (idea del usuario, 28-12):** medir cuánto CPU y memoria se lleva cada parte (estrategias paradas por
  su freno que siguen recibiendo datos, búferes de versiones que no los usan, grabaciones duplicadas) y proponer qué apagar. Claude.
  Medido el 28-12 (lectura): 13 micro paradas por su freno desde hace 1,5-14 días (v1-v3, v5-v11, v10_xp, v10_kr, v10_spot) y
  s005. Cada una costaba ~0,012 s del panel cada 30 s y recorría sus monedas en cada paso del bucle. Hecho (28-12): sin nada abierto, su
  bloque del panel se rehace cada 10 min (dashboard.FROZEN) y su paso del bucle no hace nada. Sin cambio en resultados (no pueden abrir).
  Falta: medir con loop.panel cuánto bajó, y revisar el resto (grabaciones, cerebro) con memwatch.

- **Plan del 28-12 (petición del usuario: ciclo de vida, orden de la web, revisión diaria y simulaciones en el VPS).** Detalle en
  `docs/ciclo_de_vida.md`. Por partes, cada una con su commit:
  - **A1 Archivar estrategias terminadas.** Una estrategia con decisión final (descartada tras su revisión, o parada por su freno y sin
    revisión pendiente) se archiva: su resultado final (resumen, operaciones, curva) va a `research/archivo/<nombre>.json`, sale del bot
    (no se crea, no recibe datos, no está en el panel activo) y se ve en una pestaña «Archivo» que solo lee ese archivo. El historial de
    SQLite no se borra. El código solo se borra si ninguna versión posterior hereda de él. Lista propuesta: ver el documento (usuario).
  - **A2 Ideas.** En la web, tres grupos: «por hacer» (con quién y cuándo), «esperando datos hasta <fecha>» y «cerradas» (plegadas).
    Una fecha pasada sale en rojo y el auditor la apunta (staleness.py ya lo detecta).
  - **A3 Cerebro.** Cada modelo y medidor con su fecha de revisión y su estado; los modelos viejos se archivan igual que las estrategias.
  - **A4 Datos.** Política de cuánto se guarda en el VPS (grabadora, libro de 5 niveles, historial) y qué solo en la copia.
  - **A5 Código muerto.** Repaso de lo que ya no usa nadie (p. ej. `.github/workflows/deploy.yml`, sustituido por el agente) y fuera.
  - **B1 Web: la misma ficha para todas las estrategias** (capital, rentabilidad, caída máxima, operaciones, % ganadoras, última
    operación, estado, fecha de revisión), y el detalle propio de cada una plegado debajo.
  - **B2 Web: auditoría revisada a primera hora.** Hoy lo revisado por el investigador solo se ve al fusionar su PR (tarde). Propuesta
    al usuario: que los PR del investigador que solo tocan sus archivos (auditoría revisada, ideas, RESULTS, diario, MAPA, ROADMAP)
    se fusionen solos con el CI en verde, con una acción de GitHub. Y si a mediodía la auditoría del día sigue sin revisar, aviso por
    Telegram (agente).
  - **D Simulaciones en el VPS.** D1 pasar al repositorio los scripts que montan el historial (hoy en el contenedor de Claude);
    D2 trabajos de la cola que descargan y montan junio-diciembre (~30 GB aquí; en el VPS solo lo compacto, borrando los zip);
    D3 las simulaciones de fase_b y el verificador como trabajos de la cola.

- **28-12, archivo de estrategias (A1, hecho; sí del usuario: «empieza el plan entero»):** la v1, v3, v5-v11 y la adaptativa salen del bot.
  Foto final en `research/archivo/<nombre>.json` (resumen, curva diaria y operaciones) y en la web (Investigación → Archivo). Borrado el
  código que no heredaba nadie (v1, v3, v5-v9, v11, adaptativa, LowSpreadScanner); la clase de la v10 se queda (base de la v11-v21).
  La revisión del 14-01 compara la v2 y la v4 con las archivadas (su papel sigue en el registro); la del 18-01 queda solo para el gemelo de contado.
- **Probar el umbral de 0,10 % de la v11 dentro de la v16-v21** (las que sí aguantan los golpes): de las cuatro preguntas al archivar la v11.
  Con el simulador: `bash research/mm_dinamica/sim_tramo.sh TRAMO A0 OUT MM_MIN_INNER_BP=10 ...` (si fase_b lo acepta; si no, añadirlo).
- **28-12, fusión automática del investigador (B2, hecho):** `.github/workflows/investigador-automerge.yml` fusiona solos, con los tests en verde,
  sus PR que solo tocan sus archivos; el agente del VPS avisa por Telegram si a mediodía la auditoría del día sigue sin revisar.
- **28-12, ficha común (B1, hecho):** todas las tarjetas de estrategias llevan la misma fila de fiabilidad (ganadoras, media por operación,
  % de días en positivo, peor día y t por días), calculada igual para todas a partir de sus operaciones y su curva. Lo de «Detalles» sigue siendo
  propio de cada estrategia (sus reglas). Hecho el 28-12 (lo pidió el usuario): en Estrategias, «Orden: más fiables primero» ordena por la t por días.
- **28-12, ideas en grupos (A2, hecho):** en la web, «por hacer», «esperando datos» (con la fecha en que se miran, sacada de su siguiente
  paso), «en papel» y «cerradas» (`lab_view.idea_group`). Una espera cuya revisión ya pasó vuelve sola a «por hacer». Para que funcione,
  cada idea abierta tiene que decir en «siguiente» cuándo se mira («~27-01» o «revisión el 27-01-2027») o qué número de casos espera.
- **28-12, código muerto (A5, hecho):** fuera `.github/workflows/deploy.yml` (desactivado; lo sustituye el agente del VPS). Repaso por
  importaciones: todos los módulos de `edge_lab/` se usan desde la app. Lo borrado con el archivo (A1) está en el historial de git.
- **28-12, inventario del cerebro (A3, hecho):** `edge_lab/brain/inventory.py` y en la web (Cerebro → Piezas del cerebro): cada pieza
  con su estado (en uso, a la sombra, grabando, archivado), desde cuándo y su revisión; un test comprueba que cada revisión está en el calendario.
- **Dirección de lo aparcado (28-12, petición del usuario; `docs/direccion_aparcadas.md`):** (1) en marcha `mm-rebote-direccion`;
  (2) si pasa, simular en la v16 cortar lo aparcado que el modelo dice que no vuelve; (3) OI de Binance cada 5 min
  (`data.binance.vision`, futures/um/daily/metrics) en los sacudones de monedas que están en los dos; (4) comprobar qué graba ya la
  grabadora (liquidaciones, OI) y grabar en OKX el OI cada 5 min y la prima; (5) salidas al estilo profesional en el simulador: venta
  límite que baja hasta el mercado en H horas, salida parcial del 50 %, stop en múltiplos de la volatilidad.
- **De §156-157 (28-12):** (a) enseñar en el panel cuántas posiciones aparcadas (≥ 2 % en contra) tiene cada microtransacción a la vez,
  como termómetro del mercado; (b) cuando haya dinero real en varias estrategias, un tope de lo aparcado **entre todas** en
  `edge_lab/portfolio.py`; (c) con el tramo de enero, repetir el tope por **lado** (no abrir más cortos con cortos aparcados).
- **28-12, política de datos (A4, hecho):** la grabadora se copia sola a edge-lab-backup cada día (agente, desde la 01:00 UTC); en el VPS
  quedan 120 días. El disco libre y lo que ocupa cada cosa salen en `lectura.json → agente.disco_gb`. Ver `docs/ciclo_de_vida.md`, «Datos».
- **Hacia marzo de 2027: la copia de la grabadora en GitHub pasará de ~5 GB** (~2 GB al mes). Decidir antes: guardar solo los últimos
  N meses en la copia o mover lo viejo a otro sitio (de A4).
- **28-12, simulaciones en el VPS (D, en marcha):** `research/mm_replay/montar.sh` monta un tramo del historial en `~/agente/datos/historia/`
  (comprobado aquí: el día montado es idéntico al de diciembre) y `research/mm_dinamica/sim_tramo.sh` simula sobre él. En la cola: `montar-dic` falló el 28-12 (arrancó con el agente viejo y el python del sistema, sin numpy; las velas ya están bajadas)
  → `montar-dic-2`. Faltan unas 150 monedas por día en las velas: son las que no existían en diciembre (404), lo esperado.
  Falta: montar los otros tres tramos (jj, sep, on: ~25 GB) y lanzar las simulaciones desde la cola.

- Comprobar con el tramo de enero la hipótesis de §161 (bajada brusca con el OI de Binance subiendo ≥ 2 % → sigue cayendo en 72 h); regla ya fijada en mm-oi-sacudon. El OI de OKX ya se graba cada 5 min (tabla oi_5m de la grabadora, desde el despliegue del 29-12); falta el de Binance en vivo (`leadlag.py`) si hiciera falta (Claude, 29-12).

- Con el tramo de enero: seguro de la v23 al 7 % frente al 5 % (regla fijada en §164; si el 7 % no pierde, se cambia la v23) (Claude, 29-12).

- **`seguro-caida-general` (§167; decisión del usuario 29-12: la v23 se queda igual):** volver a mirarlo con más días de caída general (BTC −1 % en 5 min). En la revisión de la v23 (29-01-2027) contar cuántos hay desde el 01-12-2026; con ≥ 10, repetir §167 con la misma regla (`research/mm_golpes/seguro_general.py`) (Claude).

- ~~Número de aparcadas en el panel (§157)~~ hecho el 29-12: cada tarjeta de micro enseña «aparcadas N (peor x %)» y la pestaña Microtransacciones, el total. Lo primero que enseña: 12 aparcadas en 11 estrategias, en solo 3 monedas (AXIS, BANANA, INIT), porque todas usan el mismo escáner. **Corrección del usuario (29-12):** un tope entre estrategias no tiene sentido (las versiones son experimentos en papel y cada una puede operar distinto en la misma moneda); lo que hay que mejorar es **el escáner**: hoy elige las 3 de más volumen entre las que tienen spread ≥ 12 pb. Ver `mm-escaner-mejor` (Claude).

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
