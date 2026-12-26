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
| 28-12-2026 | 🇪🇺 ¿Microtransacciones en las X-Perps de OKX Europe (vía regulada)? Spreads de una semana (regla fijada el 18-12 en ideas.json, mm-xperps: ≥ 3 monedas con spread ≥ 12 pb en ≥ 30 % de las fotos) | `python research/xperp_spreads.py` |
| 02-01-2027 | 🟡 ¿Sigue llegando Binance tras su cierre en España (31-12)? Avisos de altas y archivos públicos desde el VPS (palanca 1, 21-12) | `pm2 logs edge-lab (buscar «binance») · python research/externos.py` |
| 06-01-2027 | 🧠 Cerebro con la grabadora ampliada (~20 días): la prueba que cuenta de la fase 2 con libro | `python research/recorder_coverage.py · python research/brain_build.py grabadora · python research/brain_train.py --fuente grabadora · python research/mm_entry_book.py` |
| 13-01-2027 | 🔁 Microtransacciones v2 (30 días) | `python -m edge_lab analizar market_maker_v2` |
| 14-01-2027 | 🔁 Microtransacciones v3-v10 y adaptativa (expectativa fijada: v4 > v6 > v5; pares con y sin pausa parecidos; v10 = % por operación de la v4 con 2-3× rentabilidad y caídas; antes/después de la ejecución parcial) + repetir mm_cooldown.py y mm_trend.py | `python -m edge_lab comparar · y analizar market_maker_vN` |
| 14-01-2027 | 🧠 Cerebro a la sombra: 4 semanas (regla fijada el 16-12; si no pasa, §7.7: dejar de invertir tiempo en anticipar las pérdidas de microtransacciones) | `python -m edge_lab cerebro sombra` |
| 15-01-2027 | 💥 Liquidaciones (método fijado en RESULTS) | `python -m edge_lab liquidations` |
| 15-01-2027 | 📰 Noticias: ¿algún tipo de noticia anticipa el precio? (H1-H4 fijadas) | `python research/news_study.py` |
| 15-01-2027 | 🧠 Pieza C: ¿hay ~2.000 operaciones para decidir el modelo de entrada? | `research/mm_features.py y research/mm_book.py` |
| 17-01-2027 | 🇪🇺 Microtransacciones v10 en OKX Europe: el gemelo en las X-Perps (30 días; regla fijada el 18-12 en ideas.json, mm-v10-xperps) | `python -m edge_lab analizar market_maker_v10_xp` |
| 18-01-2027 | 🔁 Microtransacciones v11 (spread ≥ 0,10 %) y gemelo de la v10 en el contado de OKX Europe (30 días; reglas fijadas el 18-12 en ideas.json, mm-v11-spread-10 y mm-v10-spot-eea) | `python -m edge_lab analizar market_maker_v11 / market_maker_v10_spot` |
| 18-01-2027 | 🔁 Microtransacciones v10 en Kraken: el gemelo en sus perpetuos (30 días; regla fijada el 19-12 en ideas.json, mm-v10-kraken) | `python -m edge_lab analizar market_maker_v10_kr` |
| 19-01-2027 | 🔁 Microtransacciones v12: la v10 con freno de volatilidad (30 días; regla fijada el 20-12 en ideas.json, mm-v12-freno) | `python -m edge_lab analizar market_maker_v12 · y comparar con la v10` |
| 22-01-2027 | 🔀 Arbitraje (30 días desde el 2.º reinicio, 23-12, con el control de retraso de los datos) | `python -m edge_lab analizar arbitrage` |
| 23-01-2027 | 🔁 Microtransacciones v13: la v10 con spread según la volatilidad (30 días; regla fijada el 24-12 en ideas.json, mm-v13-papel) | `python -m edge_lab analizar market_maker_v13 · y comparar con la v10` |
| 23-01-2027 | 🔁 Microtransacciones v13 en Hyperliquid (30 días; misma regla que la v13, mm-v13-papel, y mm-hyperliquid) | `python -m edge_lab analizar market_maker_v13_hl · y comparar con la v13 · con funding: python research/mm_hl_funding.py COPIA.sqlite` |
| 23-01-2027 | 🌙 Hora mágica (40 días) | `python -m edge_lab analizar night_hour` |
| 26-01-2027 | 🔁 Microtransacciones v14: la v13 aguantando hasta 24 h con stop al 20 % (30 días; regla fijada el 26-12 en ideas.json, mm-v14-papel) | `python -m edge_lab analizar market_maker_v14 · y comparar con la v13` |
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

- **Lectura de solo lectura para Claude (26-12, petición del usuario).** `edge_lab/lectura.py` + `deploy/setup_lectura.sh`: cron cada 10 min escribe `lectura.json` (commit, PM2, atascos, `loop.panel`, contadores, operaciones de 72 h, avisos de 24 h) fuera del proceso; Caddy deja ver el panel sin contraseña a quien traiga la cabecera `X-Lectura-Token`. La clave vive en `/etc/caddy/edge-lab-lectura.token` y en el entorno de Claude, nunca en el repositorio. Hecho el 26-12 (~19:00 UTC): desplegado, instalador lanzado y clave guardada; Claude lee `https://edge.yoqze.com/lectura.json` (comprobado, 200). Con eso Claude comprueba despliegues y mediciones sin pedir comandos; desplegar y tocar el VPS sigue siendo del usuario.
- ~~Funding en el simulador de S20 (vigilante a130)~~: medido en §126, despreciable (−0,16 $ en dos meses). La v13 de Hyperliquid no simula funding: **decisión del usuario (26-12): no se toca la versión en marcha**; en su revisión del 23-01 se corrige con `research/mm_hl_funding.py` (funding horario real de Hyperliquid). Primera medida: −0,31 $ → −1,08 $ en 87 operaciones (casi todo INIT).
- ~~Funding en el simulador de S20 (vigilante a130)~~: medido en §126, despreciable (−0,16 $ en dos meses). **Sigue pendiente:** la v13 de Hyperliquid no simula funding en vivo (se cobra cada hora; en INIT −0,5 %/h el 24 y 25-12): añadírselo.
- **Comprar bolsa a fin de mes cuando va peor que los bonos (investigador 26-12 tarde, §127, `reequilibrio-comprar`):** la regla completa no pasa, pero el lado
  comprador da +1,45 % en SPY (73 casos, visto después). Siguiente tanda: la prueba única en 1986-2002, con la regla ya fijada en `ideas.json`. Si pasa, versión
  en papel en `xyz:SP500`. No urge: la próxima entrada posible es a finales de enero.
- **Reequilibrio, la vuelta (§127):** repetir `reequilibrio-vuelta` en 12-2027 con la misma regla (`python research/flujos_obligados.py`).
- **STRN (vigilante a138, 26-12):** en la revisión de la v13 (23-01) y al comparar con la v12, mirar el stop de −10,3 % de la v4 en STRN (de 0,048 a 0,065 y a 0,056 en
  unos 40 min). Comprobar si a la v12 y la v13 las frenó su regla o no la tenían en su lista, y contar lo que dejaron de ganar. Una sola moneda, no una prueba.
- **Atascos (vigilante a131 y a139, 26-12):** de 80 s por hora (06:08 UTC) a 40 (16:16), por debajo del límite de 60, con solo 2,2 h medidas. Lo que más pesa ahora:
  `ledger.equity_series` desde `equity_first_ts`, `dashboard._clean` y `ledger.round_trips`. Confirmar con una lectura más larga.
- **Precio separado entre exchanges (vigilante a130, 26-12):** INIT llegó a valer en Hyperliquid un 14 % menos que en OKX, y en contado iba de 0,17 (KuCoin) a 0,28 (Gate). Idea a medir con regla fijada antes de mirar: no cotizar una moneda cuando su precio se separa más de un X % del de otro exchange grande, contando lo que se habría dejado de ganar (`mm-precio-separado`). Una sola moneda: no es una prueba.
- **Revisión de s014 del 17-02 (vigilante a132):** dar el resultado con y sin INIT (cerró a +80,9 %, unos 8 $, casi toda la ganancia; un 31 % de precio y el resto funding cobrado) y contar aparte las compras con Upbit «en vigilancia» o Bithumb «precaución».
- **Atascos (vigilante a133):** recogido en la tarea de atascos del 26-12 (medición `loop.panel`).
- **Atascos del bucle (26-12, lectura de 3,5 h tras la v14):** 362 atascos y 249 s (≈ 71 s/h; antes ≈ 160 s/h). Las funciones culpables tardan 15 veces más en el VPS que aquí (0,04 s frente a 0,6 s), así que, además del código, se sospechó falta de CPU, pero **el VPS está libre** (4 núcleos, 93 % ocioso, sin presión de CPU ni de disco): el laboratorio usa un solo núcleo. Medición por fases y por estrategia en kv `loop.panel` (commit 983294b) y atascos del arranque aparte (fa15112), desplegados el 26-12 ~18:00 UTC para decidir qué sacar a otro proceso. Arreglos (desplegados el 26-12, ~14:15 UTC; con ellos ≈ 47 s/h): panel cada 30 s, director escribe solo si cambia, `compare._start` sin copiar la curva. Además, la referencia de los tokens del fin de semana usa el último cierre real de la bolsa (festivos de NYSE).
- **Libro de 5 niveles y dirección en segundos (`mm-libro5-segundos`, §122):** a mediados de enero, con ≥ 3 semanas de grabadora, medir la dirección a 10-60 s con 5 niveles y si quitar la orden del lado amenazado mejora la v14.
- ~~Salida dinámica encima de la v14 (`mm-v14-dinamica`)~~: probada en §123 (26-12). Se ve qué caídas vuelven (AUC 0,64), pero cortar las de poca vuelta empeora la v14. Comprar caídas que suelen volver (`reversion-caidas-vuelta`) no pasa (§124): pierde en septiembre con todos los filtros. Sigue pendiente `mm-tamano-vuelta` (tamaño según la vuelta).
- **Microtransacciones, fase C (`mm-salida-deriva`, 26-12):** la pérdida de la v13 está en los cierres por tiempo a las 4 h (§112: 14 por fase se comen +17 $). Detector de deriva lenta en contra estando dentro. Además, con octubre-noviembre cuando acabe la bajada de hist4, las pruebas únicas de B4 (§112), H24 (§115) y **S20 = máximo de 24 h con stop al 20 %**: hecho (§116, §117 y §121). Pasa dentro de muestra y en diciembre; fuera de muestra cumple 4 de 5 criterios (t 5,13) y falla el 5 por 2 $ en octubre. **El usuario decidió lanzar la v14 en papel (26-12)**: `market_maker_v14` (la v13 con máximo de 24 h y stop al 20 %); revisión el 26-01 con la regla `mm-v14-papel`. Falta desplegar. Pendiente: la prueba única de B4 (§112) con octubre-noviembre: hecho (§125, no pasa).
- **Microtransacciones, nueva tanda (26-12, con el usuario):** probar en el simulador, con regla fijada antes, `mm-tick-grande`, `mm-cortar-pronto`, `mm-un-lado-libro`, `mm-comision-equilibrio`, `mm-esperar-empate` (esperar a empatar con stop de catástrofe; medida rápida: −4,8 % frente a −8,5 % del stop, pero caídas de hasta −107 % por el camino) y `mm-moneda-propia` (cada moneda como única, aprendiendo en vivo). **Las tres de salida se prueban juntas como `mm-salida-dinamica`:** decidir cada entrada (¿riesgo de desplome en esta moneda ahora?) y cerrar ganando o perdiendo según el estado actual y reciente de la propia moneda, no con valores fijos (precisiones del usuario, 26-12). La forma de pensar está en `docs/microtransacciones_vision.md`.
- **Volatilidad de 300 s en las microtransacciones (§110, 25-12):** con una σ de 300 s en vez de 60 s, la media por operación se duplica y hay menos golpes, pero la mayoría de los días pierde (t por días negativa). Pendiente: (a) bajar octubre y noviembre de los archivos de OKX y repetir D3 y D4 como prueba fuera de muestra, con regla fijada; (b) añadir sigma_300s a features.py para que el cerebro la vea.
- **Calendario e ideas al día (25-12, petición del usuario).** Fuera del calendario las dos revisiones atrasadas que ya estaban hechas: la pieza C del 22-12 (§66 y §67) y los spreads de Hyperliquid del 24-12 (§101, la v13 en Hyperliquid en papel). En ideas.json, siete «pendiente» corregidas: `brain-book`, `mm-xperps` y `upbit-avisos-segundos` pasan a «probando» (medidores en marcha); `mm-v11-v12` a «papel»; `mm-cuando-cotizar-libro` y `corea-control-subida` a «probada» (§67, §104 y §85); `mm-dynamic-spread` sigue pendiente, en parte cubierta por la v13. Las 8 pendientes que quedan son ideas de verdad para el investigador. **Para que no vuelva a pasar:** `edge_lab/staleness.py` detecta solo las revisiones atrasadas y las ideas abiertas cuya revisión ya pasó o que llevan más de 21 días sin resultado. El auditor lo apunta cada noche como hallazgo «desfase», el panel lo enseña arriba en Investigación y el investigador lo resuelve en la tanda de la mañana. En la pestaña, además: ideas con lo abierto primero y lo más nuevo arriba (filtro «abiertas» por defecto), el marcador con lo más nuevo arriba y los diarios marcados como «mañana» o «tarde». Desplegado el 25-12 a las ~23:20 UTC.
- **Revisión de la auditoría en el panel (25-12).** `research/auditoria_revisada.json` guarda el estado y la nota de cada hallazgo revisado. El panel lo enseña en cada hallazgo, la casilla «Auditor» cuenta solo lo que falta por revisar y lo revisado va al final. El investigador lo lee antes de elegir (docs/investigador.md). Cada auditoría nueva sale sin revisar. **Decisión del usuario (25-12):** la tanda de las 05:43 del investigador revisa cada auditoría nueva y lo apunta en su PR (INSTRUCCIONES.md §2.1). Llega al panel cuando se fusiona su PR y se despliega. El investigador y el vigilante leen primero `docs/investigador/CONTEXTO.md` (25-12, petición del usuario: contexto rico). Claude lo mantiene al día. Desplegado el 25-12 a las ~23:20 UTC.
- **Reinicios solos hacia las 06:10 UTC: causa encontrada (25-12).** No es la memoria (5,5 GB libres de 7,7; PM2 no cuenta ningún reinicio). Son las actualizaciones automáticas de Ubuntu: `apt-daily-upgrade` instala parches y `needrestart` reinicia `pm2-deploy.service` (visto en journalctl el 25-12 a las 06:10:49). Arreglo: `/etc/needrestart/conf.d/50-edge-lab-pm2.conf` con `$nrconf{override_rc}{qr(^pm2-)} = 0;`, añadido también a `deploy/setup.sh`. Aplicado en el VPS el 25-12. Los parches de librerías se cargan en el siguiente despliegue. **Pendiente:** el núcleo instalado es el 6.8.0-155, pero corre el 6.8.0-134 desde el 08-07 (needrestart KSTA 3): reiniciar el servidor una vez, a mano y en un momento tranquilo (no entre las 20:45 y las 23:10 UTC), para que entren los parches de seguridad del núcleo.
- **Auditoría del 25-12, 53 hallazgos revisados.** Lo que pesa: (1) el 3,6 % de operaciones que cierran en taker-stop (257 de 7.112) explica entre el 65 % y el 94 % de lo perdido en 10 versiones de microtransacciones, igual que en §97, §103 y §104. (2) CRML el 24-12: cuatro golpes del −9 al −11 % en 45 min en la v4, la v12 y la v13, todos cortos mantenidos durante una subida; justo después la misma moneda dio decenas de operaciones del +0,15 al +0,3 %, así que una pausa las habría perdido (como en §107). (3) Las 8 posiciones dobles de s006 son de antes del arreglo del 22-12 y cerraron por plazo el 25-12: no es un fallo nuevo. (4) El cerebro a la sombra habría evitado 110 de las 146 pérdidas grandes, a cambio del 68 % de las ganadoras: la v4 pasa de −5,86 a −1,48, sigue en negativo. Los 23 «puntos fuertes» (moneda u hora sueltas) son de pocas operaciones y no se usan para nada sin una regla fijada antes.
- **Euforia y microtransacciones (25-12, §108, vigilante a125):** 0 de 13.011 operaciones abiertas con euforia; no pasa. Repetir `python research/mm_euforia.py COPIA.sqlite` en la revisión de la v13 (23-01).
- **Atascos del bucle, tercer arreglo (25-12, de las lecturas a113, a121 y a126 del vigilante).** Después del 24-12 seguía habiendo unos 150 s por hora (~4 %), atribuidos a `dashboard._clean` y `write_state`. Aquí el panel entero (1,5 MB) tarda 0,04 s, así que la sospecha es el recolector de memoria de Python: sus recogidas completas recorren cientos de miles de objetos y caen en quien está asignando memoria en ese momento. Arreglo: `gc.freeze()` tras el arranque; el panel suelta el bucle entre fase y fase y escribe el JSON en un hilo; el vigilante de atascos mide también las recogidas de la generación 2. Falta desplegar. Comprobar tras 3 h con el comando de los atascos (ahora con una línea del recolector). **Va en el mismo despliegue:** el libro en 5 niveles de las monedas del escáner (tabla `book5_1s`, §104), probado en vivo con DOGE. Falta añadir `imb_l5` a `features.py` cuando haya una semana grabada, y volver a probar el filtro de golpes con la grabadora en marzo de 2027.
- **Desequilibrio del libro en 5 niveles (24-12, de §104).** El filtro de golpes no pasa (son muy pocos casos, unos 16 distintos), pero el desequilibrio del libro en 5 niveles es la única variable con efecto (con el libro en contra, más golpes). Hay que añadirlo a `features.py` y grabarlo en vivo para el cerebro, y volver a probar el filtro con la grabadora en marzo de 2027, cuando haya cientos de golpes. Los golpes como suceso (caídas de más del 2 % en minutos) también pueden servir para las estrategias de sucesos.
- **Microtransacciones: filtro de golpes (24-12, de §103).** La ampliación de la v13 no pasa: más monedas o un spread más estrecho = peor, y la v13 no se confirma en agosto-septiembre (t −0,92); sigue en papel hasta el 23-01. Lo que hunde la ganancia normal (+0,11 %) es el 1,7 % de entradas con golpes de más del 2 %. Siguiente: fijar la regla de `mm-golpes-filtro` y entrenar con el simulador (ago-sep para entrenar, oct-nov para probar). De las cuatro preguntas: los golpes también pueden ser señal para las estrategias de sucesos, y la ganancia crece si bajan las comisiones maker (palancas).
- ~~**Vigilante a111 (24-12): contar también por cadenas de la misma moneda en la revisión del 17-02**~~ Hecho el 24-12: `analizar` da, además de la cuenta por días, la cuenta por cadenas (reentrada en la misma moneda < 6 h = la misma racha; O y BTW perdieron −36 % dos veces seguidas). Solo informa; la regla fijada no cambia.
- **v13 ampliada (24-12, en marcha con el simulador):** agosto y septiembre de 2026, regla fijada en ideas.json (`mm-v13-ampliar`): más monedas (≥ 2 y ≥ 1 M$/día) o base de 8 pb, y tercera prueba de la v13 tal cual.
- **v13 en papel (24-12, §99, desplegada el 24-12):** la v10 exigiendo spread ≥ 12 pb + 2·σ de 60 s; la única forma de entrar que gana en octubre y noviembre (+0,24 % y +0,15 % por operación, t 6,3), pero opera poco. Revisión 23-01-2027 (`mm-v13-papel`). **Siguiente con el simulador:** (1) la misma regla en más monedas (bajar el mínimo de volumen o de spread si σ es baja) para que opere más; (2) en Kraken y X-Perps; (3) regla nueva fijada con diciembre (desde el 23-12) y enero para (a) y (c) con el mínimo de operaciones sobre el total; (4) comprobar el peso de AKE.
- **Escáner grabado cada minuto (24-12, propuesta del simulador, §98):** que el escáner de las microtransacciones grabe `scanner_1m (ts, inst, bid, ask, vol_usd, inner_bp, selected)` de cada perpetuo con spread interior ≥ 6 pb, y la fase (segundo del minuto) en cada arranque: es lo único que no se descarga después del historial de OKX. Agrupar con el próximo despliegue.
- **Grabadora en la copia (23-12):** subida a mano (`edge-lab-backup/externos/grabadora/`, 9 días, ~560 MB comprimidos, ~70 MB por día). No se automatiza en la copia de cada noche porque el repositorio crecería ~2 GB al mes (límites de GitHub); repetir el comando a mano cuando haga falta para el simulador (está en la conversación del 23-12 y se puede convertir en subcomando de `research/recolectar.py`).
- **Reinicios y posiciones abiertas (23-12, §96):** en las microtransacciones el 25 % de las pérdidas grandes atravesaban un reinicio; arreglado con `reconcile_mm_gap` (desplegado el 23-12 a las ~23:15 UTC; Kraken fuera). Confirmado con las últimas 24 h del VPS: de −15,54 $ de la v10, −12,17 $ eran de 9 operaciones que atravesaban un reinicio (v10_xp −5,23 de −7,23). El contador de 591 reinicios de PM2 viene casi todo del bucle de fallos del 18-12 (1 h relanzándose cada 5 s); los arranques reales son despliegues. Pendiente: (a) ~~revisar el mismo sesgo en el resto~~ revisado el 23-12 con la copia: las diarias (deriva nocturna, IBS) y los sucesos no tienen stop dentro del día que un reinicio retrase; night_hour sí (−0,75 % con reinicio frente a +0,10 %, solo 6 casos): **no desplegar entre las 20:50 y las 23:10 UTC ni entre las 20:45 y las 21:05 UTC (cierre de EE. UU., IBS y deriva)**; (b) **agrupar los despliegues** (cada uno reinicia el laboratorio); (c) separar en las revisiones lo de antes y después del arreglo.
- **Microtransacciones a fondo (23-12, petición del usuario: «vamos a por todas»).** Diagnóstico de hoy: no es un cambio nuestro (los commits desde el 16-12 no tocan la lógica de la v10); cada ganadora +0,10 %, cada stop −10 %, y con 1,4 % de stops se pierde (hace falta < 1 %). Los 2 primeros días fueron suerte (18-12: 229 ganadoras y 0 stops). Pierden todas las versiones, por los dos lados (`mm-solo-cortos`, no pasa). En marcha: (A) auditoría de todo lo probado y las 10 hipótesis más prometedoras; (B) descomposición de la caída de la v10 (tamaño concentrado por size_by_active, markout a 1-60 min, contexto de 1-24 h); (C) simulador fuera de línea con la grabadora (bbo y operaciones por segundo desde el 15-12) para probar muchas formas de cotizar en minutos; (D) señales de las otras estrategias y de Binance cada 5 min (interés abierto, ratio taker, posición) como aviso de peligro. **Necesita la grabadora del VPS en la copia** (comando dado al usuario el 23-12). Resultados de A, B y D en RESULTS §95-§97: no es un cambio nuestro; 25 % de las pérdidas grandes en reinicios (§96, arreglado); lo que cierra en < 5 min gana y lo que dura > 30 min pierde. Siguiente: simulador (C) con la grabadora para probar con reglas fijadas: freno por moneda nerviosa (rango de 4 h), tope de tamaño (1/3 del capital), cotizar más lejos con volatilidad, un solo lado, markout de 5-60 s.
- **Microtransacciones v3 y v10 detenidas (23-12, 18:46 y 20:51 UTC):** las dos saltaron su freno (cuenta −20 %). Confirma §6 y §30 (somos la parte desinformada). En la revisión de la v12 (19-01), mirar qué monedas y qué horas causaron la caída de la v10 antes de proponer otra versión; no se reabren a mano. s016 y s017 en espera por el cupo de 3 nuevas al día: entran solas desde las 00:00 UTC del 24-12.
- **Filtro de posición en los cortos tras euforia (23-12, §94): pasa con la historia** (cuentas muy largas: +3,67 % frente a −0,61 %, t 2,29), aunque en Corea 2022-06/2025 sale al revés. Montar variantes **nuevas** en papel (gemelas de s012 y s015 que solo entran si el ratio de cuentas de OKX rubik del día anterior está por encima de su mediana de 30 días); s012 y s015 no se tocan. Código hecho el 23-12: parámetro `minoristas` en `events.py` (sin dato no entra; contador «sin dato de posición»). Desplegado el 23-12; s016 (s012 + `minoristas: 1.0`) y s017 (s015 + `minoristas: 1.0`) añadidas al genoma el 23-12. Comparar cada pareja en la revisión de sucesos.
- ~~**Tamaño de mercado como filtro de los cortos tras euforia (23-12, §90):**~~ probado el 23-12 con la historia (§93): no pasa; la mitad grande gana más pero tiene las peores colas (ALICE, UMA). Las colas no se explican por tamaño ni edad; en Corea las pequeñas no rinden (−0,07 %), a mirar con los sucesos en papel de s012.
- ~~**LP de un par que se mueve junto (23-12, §82):** stETH/ETH, cbBTC/WBTC o USDC/USDT con rango estrecho. Medir un año con `research/lp_historia.py` (idea `lp-par-correlado`).~~ **Hecho (§88):** wstETH/WETH pasa, pero con +1 % al año en ETH; no es fuente de dinero.
- ~~**LP de dos dólares (23-12, §88, `lp-dolares`):** USDC/USDT con rango estrecho, rendimiento en dólares sin riesgo de precio; comparar con prestar USDC. Buscar el fondo con volumen y medir un año.~~ **Hecho (§89): no pasa** (3,2-3,6 % al año con el contador de dentro del rango).
- **LP en papel con el contador de dentro del rango (23-12, §89):** `liquidity.py` cobra con `feeGrowthGlobal`; en ±20 % y ±10 % el error es pequeño, pero lo exacto es `feeGrowthInside` (leer `ticks()` de los extremos). Cambiarlo en una versión nueva si se crean LP de rango estrecho; de momento no hace falta.
- ~~**LP sin recolocar o solo en calma (23-12, §81):** el LP ±20 % pierde −12 pp frente a HODL en un año de historia real; con ±30 % queda en tablas. Probar con el mismo historial: ±30/±50 % sin recolocar y ±20 % solo con volatilidad baja (idea `lp-ancho-sin-recolocar`). lp_wide y lp_hedged **no son candidatas a dinero real**; siguen en papel hasta el 12-02. También: `feeGrowthGlobal` como variable de volumen para el cerebro.~~ Probado en §82: no pasa ninguna.
**Regla:** toda tarea que se proponga o se pida se apunta aquí en el mismo momento, aunque no se vaya a hacer ya. Al hacerla,
se tacha aquí y se apunta en «Hecho recientemente». El investigador apunta aquí las suyas en cada PR, y el resumen diario de
Telegram dice qué PR suyo espera revisión y qué hizo el vigilante. Las revisiones con fecha van en el calendario de arriba.

**Ahora**
1. ~~Autonomía: `/estado` de Telegram con el módulo de OKX Europe, y el resumen diario comparando la v10 con su gemelo de OKX
   Europe~~: hecho el 18-12 (también IBS y VIX de SOXL frente a sus X-Perps).
2. ~~Investigación: macro antes de los datos~~: hecho el 18-12 (RESULTS §49): no pasa; el IPC queda como indicio, el empleo
   va al revés. Abre la idea `inflacion-previa-cripto` (abajo, en Después).
2b. ~~**Tope de pérdida de la v10**~~: probado el 20-12 (RESULTS §54 y §55). Ni un stop más cerca ni un freno de
   volatilidad pasan su regla; el freno sí mejora mucho a la familia (v4, v7, v11), pero no a la v10, cuyas peores
   pérdidas son derivas lentas (WOO, AXIS). ~~Freno en papel~~: el usuario pidió lanzarlo el 20-12, en marcha como
   `market_maker_v12` (revisión 19-01). Quedan sin lanzar: stop 1 % · 1 h y ~~tamaño máximo por moneda en la v10~~ (22-12, RESULTS §66: v4 y v10 son iguales por
   operación, −0,03 %; el tamaño solo agranda ganancias y pérdidas. No se lanza versión; queda como **regla de riesgo para el dinero real**: tope de 30 $ por moneda con 100 €). Texto original: **Tope de pérdida de la v10 (prioridad, 20-12).** Del 19-12 al 20-12 la v10 bajó de ~107 a 97,66: 241 operaciones,
   −8,84 €; 237 dieron +7,1 € y cuatro se lo comieron todo (WOO −6,87 € por stop, AXIS −5,39 € al agotar las 4 h,
   JELLYJELLY −2,63 y −1,08 € por stop). Sin cortar esas colas no va a dinero real. Fijar la regla en ideas.json, medirlo
   con sus operaciones y lanzar una versión nueva (no cambiar la v10).
2c. ~~**Filtro de avisos de Upbit para las microtransacciones**~~: probado el 21-12 (RESULTS §60): solo 1 de 8.643 operaciones cayó en una moneda con aviso; las pérdidas grandes son de monedas que Upbit no lista. Quedan: repetir la medida (`python research/mm_upbit.py <round_trips.sql> <upbit_avisos.jsonl>`) en la revisión del 13-14/01; ~~que el vigilante vea en su resumen qué monedas operadas tienen etiqueta de Upbit o Bithumb~~ (hecho el 21-12: `edge_lab/korea.py`, cada 30 min, bloque «ETIQUETAS DE COREA»; desplegado y comprobado en el VPS el 21-12); ~~guardar los avisos de Bithumb~~ (21-12: su canal de avisos bloquea las lecturas automáticas, error 403; en su lugar `edge_lab/korea.py` apunta cada etiqueta puesta o quitada en Upbit y Bithumb, con su hora, en `korea.changes` del ledger; la copia de cada noche lo guarda en `ledger/kv.sql`. Historial hacia delante desde el despliegue (21-12 por la tarde): repetir §60 con él en la revisión del 13-14/01). Texto original: **(20-12, de §53 y §53b).** Los avisos de Upbit mueven el precio en
   minutos y las colas grandes (JELLYJELLY) son lo que hunde la familia: no cotizar una moneda en las horas siguientes a un
   aviso de Upbit (o con etiqueta de riesgo de Upbit o Bithumb). Medirlo primero con las pérdidas grandes ya registradas.
2d. ~~**IBS en Kraken**~~: en marcha en papel el 20-12 (seis gemelos: QQQ, Corea, Intel, SOXL, VIX → SOXL y Tesla; `ibs_kraken.py`; revisiones con sus versiones de Hyperliquid). Texto original: **(20-12, palanca 4b, `ibs-kraken`).** Kraken (regulado en España) tiene perpetuos de SOXL, Intel, Corea,
   SPY y QQQ: los mismos de las IBS que solo tenían sitio en Hyperliquid. Gemelos en papel, como los de X-Perps.
2e. ~~**Comisión de contado de OKX Europe por grupo de pares**~~: hecho el 21-12. Todos los pares en USDC y USDT pagan 0,10 % maker y 0,20 % taker (grupo 12), la mitad de lo simulado; aplicado al gemelo de contado y a s007/s008. Texto original: código hecho el 20-12 (`okx-comprobar`
   enseña los grupos y la comisión de BTC, ETH, SOL, DOGE y PEPE en USDC). **Falta:** que el usuario lo lance en el VPS y, si
   los pares salen más baratos, poner esas comisiones en el gemelo de contado y en s007/s008 (apuntándolo en el registro).
2f. ~~El investigador repetía estudios~~: hecho el 20-12. No veía sus PR sin fusionar; ahora sus instrucciones y su tarea
   programada le obligan a leer todos los abiertos y a numerar tras ellos.

**Cuando haya datos**
3. Módulo de órdenes reales de microtransacciones en OKX Europe (órdenes maker que se ponen, mueven y cancelan), cuando el
   gemelo `market_maker_v10_xp` lleve días midiendo cuántas órdenes se ejecutan de verdad.
~~4. Cerrar el tono de noticias con GDELT completo~~: hecho el 22-12 (RESULTS §51): NO PASA (miedo en validación −0,51 %, t −1,48; euforia sin casos).
~~5. Confirmar §39 (altas de contado en Upbit) cuando la copia termine de bajar el historial de avisos.~~ Hecho el 21-12 (§63): **NO CONFIRMA** (137 casos nuevos, +0,03 % por operación). s002 y s008 siguen en papel sin tocar; en la revisión del torneo, recordar que su base histórica ya no se sostiene.
~~5b. Idea nueva `upbit-alta-corto-24h`: probar en Bithumb.~~ Hecho el 21-12 (§64): NO PASA (t 1,57; peor −106 %), pero la dirección se repite. s010 en papel (corto h1→h24 tras alta en Upbit, stop 30 %) y grabador de altas y avisos de Corea cada 10 min (korea.py; desplegado y comprobado el 21-12: 934 mercados de Upbit, 502 de Bithumb, 5 avisos).
5c. Hacia el 15-03-2027: repetir §64 con las altas de Corea grabadas hacia delante (`korea.new_markets`, ≥ 30 casos), con la misma regla. Y valorar en las microtransacciones no ponerse largo el primer día tras un alta en Corea (§64, pregunta 1). **Mirado el 22-12 (§74, `mm-filtro-corea`): no pasa.** Las monedas del escáner no han tenido prima coreana alta (máximo +2,6 %); repetir si el vigilante ve «EUFORIA COREANA» en una moneda de las microtransacciones.

**Del investigador (apuntado por él o al revisar su PR)**
- **Decisión del usuario: ¿microtransacciones en Hyperliquid? (investigador 24-12, RESULTS §101, `mm-hyperliquid`).** La regla del 17-12 pasa:
  14 monedas con spread ≥ 9 pb (hacían falta 3) en 6 días grabados. **Propuesta:** si se construye, que sea con el filtro de volatilidad de la v13 y
  no una copia de la v10, que pierde también en octubre y noviembre (§99). Lo programa Claude, en papel. Nada urgente: se puede esperar a la v13 (23-01).
- **Interés abierto en los días de golpe (investigador 24-12, RESULTS §100, `interes-abierto-golpe`):** no pasa ni el largo ni el corto. Quedan para
  12-2027: repetir con la misma regla (`python research/interes_abierto.py bajar`, luego sin `bajar`, cambiando antes las fechas del script) y mirar
  `venta-forzada-segundo-dia` (regla fijada; solo sucesos desde el 01-12-2026).
- **Vigilante a109 (24-12): atascos del bucle, siguen por encima del límite.** Lectura con la copia de las 04:20 UTC del 24-12: 1.056 atascos y 690 s
  desde las 23:16 UTC del 23-12 (unos 138 s por hora; el límite es 60), el peor de 2,1 s. Casi la mitad es `dashboard.write_state` (323 s) y luego
  `dashboard._clean` (95 s). A medir: adelgazar `state.json`, escribirlo menos a menudo o generarlo en otro proceso. Lo hace Claude.
- **Comprar rupturas en muchas monedas (investigador 25-12, RESULTS §105, `cola-a-favor`):** no pasa, ni sola ni cubierta con BTC. Quedan: (a) repetir en
  12-2027 con la misma regla (`python research/cola_a_favor.py bajar` y luego sin `bajar`, cambiando antes las fechas del script); (b) el investigador deja
  las apuestas de dirección en monedas pequeñas y busca en índices y acciones en las próximas tandas.
- **Vigilante a117 (25-12), sigue a a085:** en la medida de avisos de Corea del 13-14/01, añadir el segundo caso de INIT (corto de la v13 de Hyperliquid a
  −10,7 %, con Upbit «en vigilancia» y Bithumb «precaución»). Incluir los mercados de Hyperliquid, comprobar si las etiquetas siguieron puestas desde el
  22-12 y contar también lo que se habría dejado de ganar. Son dos saltos de una sola moneda.
- **Vigilante a118 (25-12):** en la revisión del funding extremo (s006, s014 y `funding_extreme`, 17-02), contar cuántas compras se abrieron con la prima de
  Corea en +15 % o más y cómo acabaron frente al resto (caso: BTW en s006, −41 % sin contar el funding). Falta saber qué prima tenía al entrar. No
  cambia la regla de s006.
- **s015 y s017 abren la misma operación (auditoría del 25-12):** el −31 % de UP cuenta en las dos porque una es la otra con filtro. En sus revisiones, contarlo
  como un solo suceso.
- **Monedas que estrenan perpetuo (investigador 23-12 tarde, RESULTS §83, `monedas-nuevas-desangre`):** el corto no pasa. Quedan:
  (a) `edad-filtro-cortos` (regla fijada), cuando s010, s011, s012 y s015 sumen ≥ 60 sucesos, a la vez que `posicion-filtro-euforia` (PR 12);
  (b) repetir §83 en 12-2027 con la misma regla (`python research/monedas_nuevas.py bajar` y luego sin `bajar`).
- **Fondos de Hyperliquid (investigador 26-12, RESULTS §118):** ni seguir a los fondos con mejor historial ni aparcar el dinero en HLP pasan su regla. Queda repetir
  HLP en 06-2027 con la misma regla (`python research/fondos_hl.py bajar <carpeta>`, ~8 min, y luego `probar <carpeta>`).
- **Resultados trimestrales (investigador 25-12 tarde, RESULTS §106):** no pasa ni comprar antes, ni aguantar el anuncio, ni seguir la reacción. Quedan:
  (a) ~~`resultados-empresas-nuevas`, en las empresas de Hyperliquid que no se miraron~~ (26-12, §119: no pasa); (b) `calendario-resultados`: mirar si las IBS de acciones
  sueltas (Intel, por ejemplo) pierden más cuando hay resultados en la ventana, con la regla fijada antes.
- ~~**Vigilante a120 y a128 (25-12), siguen a a087:** BTW (cuarto stop, −10,1 %, unas 42 h después de acabar su pausa) y HOME (tercero, −10,2 %, unas 20 h
  después) repiten golpe en la v10_xp. Medir si tras dos stops grandes en pocos días conviene dejar la moneda más tiempo o hasta que se calme, contando lo
  que se habría dejado de ganar. En HOME las etiquetas de Corea no avisaban esta vez (para la medida de a079).~~ **Hecho el 25-12 (§107): no se sostiene por estrategias; la pausa sigue en 24 h.**
- **Vigilante a121 y a126 (25-12), siguen a a113:** los atascos del bucle siguen en unos 155 s por hora (límite, 60) tres horas después del reinicio. Casi dos
  tercios son `dashboard._clean` y `dashboard.write_state`. Lo hace Claude (propuestas en a109).
- **Vigilante a125 (25-12):** medir cómo acaban las compras de las microtransacciones en monedas con prima ≥ +5 % en Coinbase o ≥ +15 % en Bithumb frente al resto,
  con la regla antes (caso: UP en la v13, −10,1 % con prima de +12 %). La v4 y la v12 ganan en UP en 7 días.
- **Vigilante a104 (23-12):** en la revisión de la v12 (19-01), mirar aparte DGAI del 23-12: subió un 6 % en media hora sin ningún minuto
  del 2 %, el freno no saltó y perdió el mismo −10,1 % que la v4 y la v10. Idea a medir con el historial, con su regla antes: frenar también
  por el movimiento acumulado en 30-60 min. Es un solo caso.
- **Vigilante a106 y a108 (23-12):** atascos del bucle, ~9 % del tiempo parado entre las 11:58 y las 13:54 UTC (588 s), por `equity_series`,
  `round_trips` y `fee_total`. Es anterior a la caché de la curva de capital (desplegada sobre las 15:00), que solo quita la primera: en la
  lectura del 24-12, comprobar si `round_trips` y `fee_total` siguen atascando y, si es así, guardarlos también en memoria. Lo hace Claude. **Hecho el 23-12 (noche):** `round_trips`, `fee_total` y `open_cost` también se guardan en memoria y solo leen lo nuevo; desplegado el 23-12. Comprobar en la lectura del 24-12.
- **Posición de los minoristas (investigador 23-12, RESULTS §87, `posicion-minorista`):** no pasa. Quedan: (a) `posicion-filtro-euforia`
  (regla fijada), cuando s010, s011, s012 y s015 sumen ≥ 60 sucesos; (b) repetir la hipótesis B en 12-2027 con la misma regla
  (`python research/posicion_minorista.py bajar` y luego sin `bajar`); (c) ~~el interés abierto de Binance `metrics`, sin probar~~ (24-12, §100: no pasa).
- Vigilante a094 (23-12): en la revisión de la v12 (19-01), mirar aparte JELLYJELLY del 23-12: la v4 y la v10 perdieron un −10,9 % en un
  corto tras una vela de 1 min con un 4 % de rango. Comprobar a qué hora abrieron y si a la v12 la libró su freno o no la cotizaba. Es un caso.
- ~~Vigilante a096 (23-12): la tabla «resultado por moneda y estrategia» del aviso solo trae las 10 peores monedas (`coin_table`,
  `edge_lab/watcher.py`). Incluir siempre las monedas de los sucesos que despiertan al vigilante (O no salía el 23-12). Es código: lo hace Claude.~~ **Hecho el 23-12:** `coin_table` añade siempre las monedas de los sucesos.
- `suceso_s006` sigue con posiciones repetidas (DOS, EDEN, INIT, KAT; auditoría del 23-12): se abrieron el 22-12 antes del arreglo de las 20:07.
  No es un fallo nuevo; se cierran por plazo el 25-12. Si la auditoría del 26-12 aún lo marca, entonces sí hay que mirarlo.
- **Avisos de Upbit en minutos (21-12, §56, descartado a +5 min).** (a) ~~`upbit-avisos-segundos`~~ **montado el 21-12** (`edge_lab/upbit_watch.py`, regla fijada, revisión 15-02-2027; pasivo desde el 21-12 noche: leer Upbit por su cuenta frenaba a los sucesos, 37 veces en una hora; desplegado). **Ojo (22-12, 00:20):** aun en pasivo, 3 de 5 lecturas del lector de sucesos recibieron 429 (con varios despliegues seguidos). Si se repite tras una noche tranquila, las variantes de Upbit (s002, s008-s010) pierden avisos: leer altas y etiqueta de riesgo desde la API oficial `api.upbit.com/v1/market/all` (sin Cloudflare). **Recomprobado el 22-12 a las 09:05: 48 de 137 lecturas con 429 (35 %), unas 8 h ciego por noche.** Arreglado el mismo día: segunda vía por la lista oficial de mercados de Upbit cada minuto (alta y «en vigilancia»), con un mismo suceso contado una sola vez; desplegado el 22-12. En la revisión de s002/s008-s010, distinguir los sucesos que vengan de la lista (hora de detección, no la del aviso): que el vigilante guarde la hora a la que ve cada aviso de Upbit y el precio del perpetuo en Hyperliquid a 0, +1, +5 y +15 min, para medir nuestra latencia real (código: Claude o un PR); (b) **filtro de riesgo**: no abrir microtransacciones ni largos de sucesos en una moneda con aviso de Upbit en las últimas 24 h (UXLINK −42 % y STMX −26 % en una hora); medirlo sobre las operaciones de papel; (c) revisar con los avisos de 2027 si el primer minuto sigue dando (t 3,7 en 2026, nada antes).
- **Primer día hábil del mes (23-12, de §79):** en SPY y QQQ rinde 2-5 veces un día normal (+0,14 a +0,29 %) en 1993-2009 y en 2010-2026. ~~IBS~~: probado el 23-12 (§80), no pasa (empeora SMH en validación). ~~Queda la deriva nocturna~~: probado el 23-12 (§91), no pasa por poco (QQQ t 1,86), pero desde 2010 el empujón llega entero de noche. En las revisiones de world_overnight y asia_overnight, mirar aparte las noches de cambio de mes. Variable candidata para `features.py`.
- **Atascos del bucle (23-12, `edge_lab/loopwatch.py`):** en calma los cuatro exchanges llegaban con p95 de 0,7-1,5 s de retraso aunque Kraken y Bitvavo responden en 24-39 ms: apunta a que el propio proceso se atasca a ratos y todas las estrategias deciden con datos viejos en esos momentos. Un hilo vigilante apunta cada atasco > 0,5 s y la función del laboratorio que lo provoca (kv `loop.blocks`). **Primera lectura (23-12, minutos tras desplegar):** 9 atascos, 17 s, el peor 3,6 s; todos lecturas de SQLite en el bucle: `equity_series`, `fee_total` y `open_cost` del panel cada 15 s, `round_trips` de la v2 y la sombra del cerebro (4 s, releía todo cada 5 min). **Arreglado:** índices por estrategia en `fills` y `round_trips` (no tenían) y la sombra solo relee el último día. Desplegado el 23-12 (~12:00 UTC). Después, la curva de capital del panel se guarda en memoria (arrays de 16 bytes por fila) y solo se piden las filas nuevas: antes se leían las ~80.000 filas cada 15 s (desplegado el 23-12). **Siguiente:** volver a leerlo el 24-12 (recordatorio a las 12:00).
- **Comisiones de contado puestas a pelo (23-12, corregido):** arbitrage, trend y grid seguían con 0,10 % taker y 0,08 % maker en OKX (el `.env` del VPS lo fijaba); la cuenta paga 0,20 % y 0,10 % (palanca 2b). Variables nuevas `EDGE_OKX_SPOT_TAKER_FEE` y `EDGE_OKX_SPOT_MAKER_FEE` (registro 23-12 12:00). **El arbitraje del 14 al 22-12 queda en +2,36 $ (32 oportunidades) en vez de +3,98 $**, y sale casi todo de **saltos bruscos del precio** (13:09 del 20-12: ETH-EUR +1,7 % en un minuto; 14:00: −3 %), cuando el EUR de OKX va unos segundos por detrás de Kraken y Bitvavo. Pendiente antes de pensar en dinero real: (a) ¿se llenaría de verdad? Con la cuenta de OKX Europe se puede probar una orden pequeña real en el siguiente salto; (b) tener dinero en los dos exchanges a la vez; (c) ¿pasa la regla a los 30 días? **Actualización 23-12 (tarde):** en los archivos de operaciones de OKX, el 20-12 el EUR se movió **en el mismo segundo** que el USDT (barrido de bots en 200 ms; a las 14:00 el EUR bajó incluso antes). Las «oportunidades» de ≥ 2 s eran **nuestro retraso**: los precios se fechan al llegar y en los saltos el laboratorio va segundos por detrás (p99 1,5 s en calma). Arreglado: solo cuenta con < 0,5 s de retraso en los dos exchanges, y la medición se reinicia (revisión el 22-01).
- **Prima de BtcTurk (23-12, RESULTS §76):** con el corto fijado de antemano no pasa (+1,0 %, t 0,9 en 2024-2026). Matiza §73 y §75: s012 y s015 siguen en papel sin tocar; repetir Turquía en 12-2027.
- **Prima de Coinbase (23-12, RESULTS §75):** no pasa (el diseño eligió seguir con 16 sucesos), pero visto después el corto 24 h gana +3,3 % (t 2,5, 98 sucesos en 2024-2026): la misma euforia minorista que se deshace que en Corea. **`prima-coinbase-corto` montado el 23-12:** korea.py graba `coinbase.prima` (foto a las 00:00 UTC), la fuente «prima» tiene el parámetro `plaza`, el vigilante ve «EUFORIA EN COINBASE» (≥ +5 %) desplegado el 23-12 y **s015** (corto 24 h en OKX) añadida al genoma. **23-12 10:40:** las dos primas llevaban 2 h sin actualizarse (un dato raro tumbaba la lectura entera y el error se tragaba sin aviso): ahora cada lote y cada moneda van por su lado y el error sale en el log. **s014 y s015 estaban «en espera»:** el torneo admitía 12 vivas por familia y sucesos ya tenía 12; **el usuario decidió subir sucesos a 16** (`genome.MAX_ALIVE_BY_FAMILY`, 23-12), porque sus variantes comparten una sola lectura de las fuentes. Las demás familias siguen en 12. Desplegado el 23-12: s014 y s015 vivas y las dos primas al día otra vez. **Filtro de calidad para las dos primas:** más de ±50 % se descarta (QNT de OKX es otra moneda: 63 $ frente a 121 $; en §73 había 18 casos así, y sin ellos la conclusión se mantiene).
- **Prima coreana (22-12, RESULTS §73):** seguir un subidón no pasa; a 72 h el precio mundial cae (−3,9 %, t −2,25), igual que tras las altas de Corea (§63, §64). **`prima-corea-corto` montado el 22-12:** korea.py graba la prima por moneda (cada 10 min y foto diaria de las 15:00 UTC, kv `korea.prima`), la fuente «prima» de la plantilla avisa del subidón y el vigilante ve la euforia (≥ +15 %). Desplegado el 22-12 (230 monedas con prima) y **s012** (corto 72 h en OKX) añadida al genoma y viva desde el 22-12 18:30 UTC. Revisión con ≥ 30 sucesos. **Arreglo de paso:** el centro de sucesos reentrega cada suceso 26 h; antes s010 y s011 (entrada a 1 h) no habrían llegado a entrar nunca (todavía no habían tenido ningún suceso).
- **Auditoría de estrategias mudas (22-12, copia de las 04:44):** (1) **arreglado:** las variantes de sucesos apilaban posiciones en la misma moneda (s005: 4 en O, 3 en BTW, 2 en KAT, porque cada liquidación de funding es un suceso nuevo); ahora una por moneda, como `funding_extreme`, y el repetido cuenta como «ya dentro» (dup), no como perdido. Desplegado el 22-12. **s005 se paró el 22-12 12:55 por su freno (−20 %)**: unos 12 de los 20 $ los perdió por las repeticiones (4 en O, 3 en BTW). Le sustituye **s014** (misma regla, con el arreglo) como control del filtro de flujo de s006; s006 se compara con s014 desde su nacimiento. Lo que tenía abierto s005 se cierra a su plazo. Los «perdidos» de s005 (213) eran casi todos por el tope de 10 abiertas, lleno con esas repeticiones. (2) Paradas por su freno del −20 %, como debe ser: v1, v2, v7, v8, v9, **v11 y v10_spot**; la adaptativa, en pausa propia (−2,9 %). (3) Sin sucesos todavía y sin señales de fallo: s001, s002, s007, s008 (no ha habido altas en Binance ni en Upbit desde que nacieron) y las IBS de bolsa (señal poco frecuente). **Automatizada el 22-12:** el auditor nocturno avisa ya él solo (salud) de posiciones repetidas en la misma moneda, variantes que pierden ≥ 50 % de sus sucesos y estrategias paradas por su freno desde la noche anterior; con la copia de esa mañana habría avisado del fallo de s005 antes de que saltara su freno. Desplegado el 22-12.
- **Rebote tras avisos de Upbit (22-12, `upbit-avisos-rebote`):** variante **s013** (largo de la 2.ª hora a las 24 h tras un aviso de riesgo, OKX, stop 30 %), gemela contraria de s009, solo hacia delante. Revisión con ≥ 30 sucesos contados por días. `mm-toxic-flow` cerrada: ya la cubrió la Pieza C (§67).
- **¿Corea o la subida? (investigador 22-12 tarde, RESULTS §85).** El corto tras un volumen disparado en Upbit no pasa y da lo
  mismo que el control sin Corea. Pendiente `corea-control-subida` (regla fijada): cuando s010, s011 y s012 tengan ≥ 30 sucesos,
  compararlos con monedas que subieron lo mismo sin suceso coreano, antes de pensar en dinero real.
- **Filtro de funding en las microtransacciones (22-12 tarde, RESULTS §86, `mm-filtro-funding`):** no pasa. Repetir
  `python research/mm_funding.py <ledger.sqlite>` en la revisión del 13-14/01, con más operaciones y la misma regla.
- **Cestas de cortos (investigador 24-12 tarde, RESULTS §102):** no pasa ninguna de las tres. Quedan: (a) **`riesgo-corto-x8`**, regla de riesgo para el
  dinero real: ningún corto sin stop debe poder perder más del 10 % de la cuenta si la moneda se multiplica por 8 en una semana (AIN lo hizo el
  26-10-2026), es decir, como mucho un 1,4 % de la cuenta por corto, o margen aislado; decide el usuario cuando toque. Mirar antes cuánto pierden así
  los cortos en papel sin stop; (b) repetir en 12-2027 (`python research/cestas.py bajar` y luego sin `bajar`, cambiando antes las fechas del script).
- **Vigilante a113 (24-12, 14:02 UTC): los atascos no bajan** (sigue a a109, PR 14): 275 atascos y 182 s en 1,3 h, unos 140 s por hora (límite, 60). Tres
  cuartas partes son `dashboard.write_state` y `dashboard._clean`. Prioridad: el volcado del panel. Lo hace Claude.
- Vigilante a085 (22-12): en la medida de avisos de Corea del 13-14/01, añadir el caso de INIT (stop de la v4 y la v10 a −10,2 % con
  Upbit «en vigilancia» y Bithumb «precaución») y mirar si las etiquetas ya estaban antes de entrar.
- ~~Vigilante a087 (22-12): medir si las pausas de 24 h por moneda se quedan cortas (BTW en la v10_xp: −6,4, −10,1 y −10,2 % en tres
  días) y si es mejor esperar a que la moneda se calme. El funding extremo no sirve de aviso (§86); probar el movimiento de las últimas
  horas, con la regla fijada antes.~~ **Hecho el 25-12 (§107): no se sostiene por estrategias; la pausa sigue en 24 h.**
- Vigilante a088 (22-12): s005 saltó su freno con 15 operaciones y la pareja `flujo-filtro-sucesos` pide 40 en el control.
  **Propuesta:** cerrarla «sin decidir» en funding (decide el usuario). Un tope de una posición por moneda queda apuntado, sin
  prioridad: el PR 10 no encuentra ventaja en esa familia.
- **Escáner de Hyperliquid (22-12, `ibs-more-hl`):** repasado: solo TWST y GigaDevice son nuevos con historia larga; el resto ya está cubierto o tiene < 3 años. Repetir el 01-03-2027 con la ronda 6 (o antes si salen ≥ 5 mercados nuevos con ≥ 5 años de historia).
- **Desbloqueos con stop (22-12, RESULTS §71):** probado con 32 monedas nuevas: el stop de catástrofe **empeora** (las subidas contra el corto vuelven antes de D+2). Las variantes en papel no llevan stop: se dejan así. ~~Sale `desbloqueos-tamano`~~: probado el 22-12 (RESULTS §72): no pasa por poco (11 de 12 condiciones), pero baja el peor 5 % un 30-50 % en todas las casillas → **regla de riesgo para el dinero real**: en los sucesos con colas grandes (desbloqueos, Corea, funding extremo), tamaño = min(1, 4 % / volatilidad diaria de 30 días). En la revisión del 17-02, recalcular las operaciones en papel de s003 con ese tamaño (sin cambiar la regla de la revisión).
- **Decisión del usuario (22-12, RESULTS §84): ¿seguir gastando papel en el funding extremo?** *(24-12, en vivo: funding_extreme 20 operaciones = 4 días (−9,4 % por día, 1/4 ganadores) = 15 cadenas (−5,8 %, 6/15); s005 20 operaciones = 2 días = 11 cadenas (−18,0 %, 2/11). Va en la misma dirección que los 10.108 sucesos de Binance.)* **Decidido por el usuario el 24-12: siguen hasta su revisión del 17-02, con la regla fijada sin tocar.** Con 10.108 sucesos de Binance la regla de `funding_extreme` y s005 no gana (−0,60 %, t 0,01). Por reglas fijadas siguen hasta su revisión (17-02) y el torneo; propuesta: no llevarlas a dinero real aunque salgan bien por suerte, y no añadir más variantes de esa familia.
- `mm-filtro-funding` (22-12, de §84): ¿evita pérdidas no abrir microtransacciones en monedas con funding ≥ 0,2 % por 8 h? Regla ya fijada en `ideas.json`; se prueba con la copia, sin el VPS.
- Vigilante a077 (22-12): en la revisión de s005 y s006, dar dos cuentas, por operación y por moneda y ráfaga (AXIS entró 3 veces en la misma). Sin cambiar la regla fijada.
- Vigilante a079 (22-12): al repetir la medida de avisos de Corea (13-14/01), medir aparte las monedas con varias etiquetas de Upbit a la vez (HOME tenía tres cuando el stop de la v10_xp salió a −12,5 %).
- **Funding extremo (21-12, auditoría).** Las 8 operaciones se abrieron el 17-12 en la misma ráfaga de funding negativo (cuentan como un solo suceso): BTW −46 % en el largo pese a cobrar +11,4 % de funding. No es un fallo (no tiene stop por diseño), pero la próxima revisión debe contar los sucesos por días, no por operaciones, y valorar un stop de catástrofe como versión nueva (como `desbloqueos-stop`). **Probado el 21-12 (RESULTS §57): no pasa** (en reversión el stop cuesta casi lo que salva). Queda apuntado: cuando funding_extreme opte a dinero real, valorar el stop del 30 % (peor −31 % en vez de −58 %, misma media en el total) y un tamaño menor en monedas ya lanzadas; contar los sucesos por días en su revisión (132 sucesos = 63 días). **Hecho el 22-12:** `python -m edge_lab analizar <estrategia>` muestra ya la línea «por días (sucesos independientes)» con la media, la mediana y la t sobre las medias de cada día, para esta y todas las estrategias.
- ~~Palancas 1 (exchanges) y 6 sin revisar desde el 17-12~~: revisadas el 21-12 (docs/palancas.md, registro). Sin cambio de exchange. De la 6: acción `apuntar` del vigilante (desplegada el 21-12).
- **02-01-2027: ¿sigue llegando Binance tras el cierre en España (31-12)?** Desde el VPS: avisos de altas (`events.py`, `news.py`) y archivos públicos (`research/externos.py`). Si falla, la fuente «binance» de s001 y s007 se queda sin sucesos.
- ~~`pares-con-ancla`~~: mirado el 22-12 en el contado de OKX Europe. STETH-ETH oscila 0,1 % al día frente a 0,20 % de coste, y JITOSOL es ilíquido (62.000 $/día): no cabe. De las cuatro preguntas: un descuento grande de stETH frente a ETH como aviso de tensión para el vigilante: **hecho el 22-12** (korea.py lo lee cada 10 min; alerta por debajo de 0,995; desplegado el 22-12).
- ~~Territorio ⬜ «régimen de volatilidad»~~: descartado el 19-12 (§52) y otra vez el 20-12 con otra configuración (§52b).
  ~~Queda `regimen-contrario`~~ probado el 22-12 con 61 perpetuos nuevos (RESULTS §69): no pasa (positivo pero t < 1; mirar con 2027). Texto original: `regimen-contrario` (indicio: reversión en días nerviosos, tendencia en calma), pendiente de datos nuevos con regla
  fijada antes. Palancas 2, 3 y 4 revisadas el 19 y 20-12; la 6 sin revisar desde el 17-12.
- Del descarte del régimen (cuatro preguntas, 20-12): usar la volatilidad frente a su mediana anual como **filtro** de otras
  estrategias (tendencia solo en calma; sucesos de caída solo en nervioso) y revisar tendencia y contrario con los meses de 2027.
- ~~**Comisión de contado de OKX Europe por grupo de pares (19-12, palanca 2b).**~~ Hecho el 21-12 (punto 2e). OKX cobra por grupos desde 2026; `okx-comprobar`
  solo lee la cifra general (0,20 / 0,35 %) y DefiLlama da 0,08 / 0,10 % para el contado. Leer `feeGroup` de
  `account/trade-fee` (lo hace Claude, toca el módulo de OKX, no el investigador) y, si los pares grandes salen más baratos,
  recalcular el gemelo de contado de la v10 y s007/s008.
- **Corea (19-12 tarde, de §53 y palanca 3b).** (a) `upbit-riesgo-papel` (**código hecho el 21-12**: tipo `riesgo` en la fuente `upbit`, parámetro `tipo_upbit`; desplegado y s009 admitida en el genoma el 21-12, confirmado por Telegram): tipo `riesgo` en la fuente `upbit` de `events.py` (aviso «거래 유의 종목 지정» o cambio de `market_event.warning` en `/v1/market/all`) para probar en papel el corto 24 h en Hyperliquid; (b) ~~`bithumb-altas`~~ **hecho el 21-12** (fuente `bithumb` en events.py, s011 corto h1→h24 en el genoma; desplegado el 22-12): fuente `bithumb` (moneda nueva en `api.bithumb.com/v1/market/all`, cada minuto, como `coinbase`) y subcomando de `recolectar.py` para el historial de avisos de Bithumb (feed.bithumb.com, 403 desde el contenedor); (c) no abrir largos de sucesos ni microtransacciones en monedas con etiqueta de riesgo de Upbit/Bithumb (filtro a medir). Código: Claude o un PR.
- **Tendencia por régimen, hacia delante (19-12, de §52).** Separar el resultado en papel de la tendencia en días tranquilos y
  nerviosos (volatilidad de 30 días de BTC frente a su mediana de 365) en su revisión, para ver si el control de volatilidad
  debería ser más fuerte. Volver a medir `tendencia-en-calma` con un año más de datos (12-2027).
  **Hecho el 22-12:** `python -m edge_lab analizar <estrategia>` muestra la línea «por régimen de BTC» (días tranquilos y nerviosos, medias por día; régimen calculado con velas diarias cerradas de OKX, sin mirar al futuro). Sirve para todas las estrategias, no solo la tendencia. Mirarla en cada revisión. Primera lectura (22-12, v10): sus 7 días con entradas fueron nerviosos (1/7 ganadores, −0,24 % por día, t −1,79); en la revisión del 17-19/01 comparar con los días tranquilos y, si solo pierde en los nerviosos, proponer una versión que se frene con el régimen nervioso.

**Sacar más partido a la v10 (ideas del 18-12, el usuario quiere mirarlas)**: opera solo el ~8 % del tiempo porque casi
nunca hay una moneda con spread ≥ 0,12 % y ≥ 5 M$/día; el resto del dinero está parado.
- ~~**Pausas del vigilante por estrategia, no en bloque**~~: hecho el 20-12 (el aviso lleva la tabla «resultado por moneda y estrategia» de 7 días y VIGILANTE.md le pide pausar solo donde pierde). Texto original: **(19-12, al repasar las 345 operaciones de la v10).** El vigilante pausó
  AXIS a todas las microtransacciones a la vez, pero para la v10 es su mejor moneda (96 operaciones, +2,67 €) y quien pierde
  ahí es la v11 y otras. Cambiar las instrucciones del vigilante (`docs/investigador/VIGILANTE.md`) para que mire el
  resultado de cada estrategia en esa moneda antes de pausarla. Lo mismo para O, donde la v10 sí pierde.
- ~~**Las pocas pérdidas grandes de la v10 (19-12).**~~ Hecho: tope de pérdida y tiempo NO PASA (§54); freno de volatilidad NO PASA en el historial (§55) pero va en papel como v12 (revisión 17-19/01). 342 de 345 operaciones ganan (unos céntimos cada una), pero dos en O
  (−2,46 € el 16-12 y −1,36 € el 17-12) se comieron unas 120 ganadoras. Probar una versión con tope de pérdida o de
  tiempo por posición (la moneda se escapa y la posición se queda colgada) antes de llevarla a dinero real, con su regla
  fijada antes en ideas.json.
- ~~Buscar en más sitios: Binance y Bybit desde el VPS~~: descartado el 18-12 (palancas 1b): Binance cierra las cuentas de
  España el 31-12-2026 y Bybit EU solo ofrece contado; nunca se podrían operar con dinero real. Los sitios operables ya se
  miden: X-Perps de OKX Europe (gemelo de la v10, spreads el 28-12) e Hyperliquid (spreads el 24-12).
- Contado de OKX Europe (pregunta del usuario, 18-12): la v10 solo mira los 573 perpetuos de OKX global. En el contado de
  OKX Europe (1.082 pares) una foto del 18-12 daba 1 par con la regla de la v10 y 20 con ≥ 0,5 M$/día (24 en perpetuos).
  Pegas: comisión ~4× (≈ 0,16 % ida y vuelta, confirmar) y solo se vende lo que se tiene. ~~Gemelo en papel~~: en marcha el
  18-12 (`market_maker_v10_spot`, revisión 18-01).
- ~~Confirmar las comisiones de contado~~: 18-12, `okx-comprobar` da 0,20 % maker y 0,35 % taker (Lv1), 10 veces las de
  X-Perps. Ya son las del gemelo de contado.
- ~~Ser menos exigente: una versión aparte con spread ≥ 0,10 %~~: en marcha el 18-12 (`market_maker_v11`, revisión 18-01).
- Más monedas a la vez (hoy máximo 3; casi nunca llega: poco efecto esperado).
- ~~Que el dinero parado rinda (rendimiento del USDC)~~: mirado el 18-12 (palancas 5): OKX Europe lo ofrece (Simple Earn, USDC
  ~4 %), pero fuera de las protecciones de MiCA, con riesgo de perder lo depositado y sin servir de margen. Con 100 € son
  ~3,7 € al año: se retoma con dinero real y capital de miles (abajo, en Después). La otra vía (otra estrategia con ese
  dinero) es la cartera de ventajas: revisión el 21-12.

**Repaso de los descartes del 18-12 con las cuatro preguntas (pedido por el usuario)**
- ~~**Binance como señal para las microtransacciones**~~ Probado el 21-12 (RESULTS §58): no se adelanta. (pregunta 2): Binance mueve mucho más volumen y suele adelantarse a
  OKX. Si su precio salta, retirar las órdenes de OKX antes de que nos ejecuten en el peor momento (lo que hundió la v1).
  Primero, estudio con datos (operaciones de Binance de data.binance.vision frente a las de OKX: ¿cuánto se adelanta?).
- **Altas de Upbit y Binance en el contado de OKX Europe** (pregunta 1): probado el 18-12 (RESULTS §50): **pasa la regla**
  con precios en USDT (+3,00 % neto a 1 h, t 2,81), pero se debilita desde 2025 y USDT no se puede operar en OKX Europe;
  los pares en USDC tienen ~44 pb de spread. ~~(a) Mirar en la app si se puede operar USDT~~: confirmado el 19-12 con
  captura, en el contado de la cuenta solo hay pares en USDC y EUR (ninguno en USDT). Siguiente: (b) variante en papel
  hacia delante en el contado de OKX Europe con el libro en vivo del par en USDC: código hecho el 19-12 (exchange
  `okx_eea_contado` en los sucesos); variantes s007 (Binance) y s008 (Upbit) añadidas al genoma el 19-12 tras desplegar (entran en ≤ 30 min). Se
  juzgan con las reglas del torneo (≥ 40 sucesos), comparadas con s001/s002 en Hyperliquid.
- ~~**Acciones tokenizadas en contado de OKX Europe**~~: hecho el 21-12 (RESULTS §59). 245 acciones y ETF, 0,10/0,20 %;
  XSOXL 8 M$/día, XQQQ 1,8 M$. Con 0,20 % solo pasa la IBS de SOXL → gemelo en papel `ibs_sp_soxl` (revisión 17-09-2027).
  Salen de ahí: (a) **IBS de QQQ y EWY en contado si baja la comisión**: necesitan ≤ 0,06-0,07 % por lado; revisar el grupo
  de comisiones de OKX Europe en cada revisión de palancas y al subir de nivel. (b) ~~**El token cotiza 24/7: ¿su precio del
  fin de semana anticipa el hueco del lunes?**~~ Probado el 21-12 (RESULTS §62): no pasa (seguir gana en oct-dic, no en
  jul-oct; corregir pierde siempre). **Repetir con la misma regla hacia mayo de 2027** (20 fines de semana nuevos):
  `python research/tokens_finde.py`. Salen dos ideas sin prisa: ~~avisar a las IBS el lunes con el movimiento del token~~ (hecho el 22-12: el vigilante ve los tokens frente al cierre del viernes, `korea.weekend_lines`; desplegado el 22-12, primera comprobación el fin de semana del 26-27), y
  ~~mirar si las criptos del fin de semana se mueven con los tokens~~ (22-12, RESULTS §68: se mueven a la vez, +0,59, pero ninguno se adelanta; solo 16 sucesos, no pasa; se repite en mayo con §62).
  (c) Ventaja del contado: sin funding, sin vencimiento, MiCA (no le afecta lo de los CFD).
- **Rendimiento del USDC** (pregunta 3): no es «3,7 € al año» sino +3,7 % al año sobre toda la cuenta, encima de cada
  estrategia y creciendo con el capital. Lo que frena es el riesgo (fuera de MiCA), no el tamaño: sigue en el punto 12.

**Más exchanges con licencia europea (pregunta del usuario, 19-12: ¿por qué solo OKX?)**: hasta hoy solo se habían mirado
Binance, Bybit, MEXC, OKX e Hyperliquid. Kraken sí ofrece perpetuos regulados (MiFID II por CySEC) con las comisiones de OKX.
- ~~Buscar en la CNMV «Payward Europe Digital Solutions»~~: confirmado el 19-12, ESI del EEE en libre prestación, n.º 4474
  desde el 05-01-2018 (Chipre). Kraken es la segunda vía regulada para perpetuos, con OKX Europe.
- ~~Gemelo en papel de la v10 en los perpetuos de Kraken~~: en marcha el 19-12 (`market_maker_v10_kr`, `edge_lab/kraken.py`,
  regla mm-v10-kraken, revisión 18-01). Sin funding simulado (limitación apuntada).
- **Si el gemelo de Kraken da buenos números:** abrir cuenta en Kraken (sin ingresar) para ver si activa los derivados a un
  residente en España (test de conveniencia) y qué comisiones asigna; clave de API solo cuando toque dinero real.
- ~~Comprobar Coinbase y Crypto.com con fuentes oficiales~~: hecho el 21-12 con el registro de ESMA (`docs/palancas.md`).
  Los dos tienen MiCA con pasaporte a España (contado). Sus derivados van por otra sociedad de Chipre (MiFID II): Coinbase en
  26 países sin lista publicada; Crypto.com, según la prensa, solo a profesionales. ~~Buscar en la CNMV «Coinbase Financial Services
  Europe»~~: confirmado el 21-12: ESI del EEE en libre prestación, n.º 4854 desde el 23-10-2019 (Chipre), como
  Kraken. Coinbase es la **tercera vía regulada** para perpetuos. **Siguiente (cuando interese, sin prisa):** saber qué
  futuros ve un cliente español (la API pública solo enseña los del mercado de EE. UU.) y sus comisiones; la forma segura es
  abrir cuenta sin ingresar, como se propuso con Kraken. **Empezada por el usuario el 21-12 y aparcada** (no pudo terminarla): al retomarla, en «¿Para qué utilizarás Coinbase?» elegir «Comercio» (= trading); mirar en Advanced si salen futuros, el test de conveniencia, la lista (¿acciones?), las comisiones y el apalancamiento, sin ingresar ni crear clave de API. Si tiene acciones con perpetuo (INTC, TSLA…), gemelos como los de Kraken.
  ~~Pendiente: «A.N. Allnew Investments» (Crypto.com)~~: no aparece en la CNMV (usuario, 22-12): Crypto.com sin derivados para España, solo contado; revisar en la próxima revisión de la palanca 1. Si Coinbase sale: comprobar comisiones de sus futuros y si interesa un gemelo.
- **Riesgo regulatorio (21-12):** la CNMV trata los perpetuos para minoristas como CFD (2:1, sin publicidad). Si algún
  exchange deja de ofrecerlos en España, las estrategias deben poder irse a otro sitio o al contado: por eso los gemelos.
- ~~Con Kraken también: IBS y VIX en sus perpetuos de acciones e índices~~: hecho el 20-12 (gemelos `ibs_kr_*`, `vix_kr_soxl`, `rev_kr_tsla` en papel, revisión con los demás gemelos). **Sí los tiene** (investigador, 20-12,
  palanca 4b): 40 perpetuos no cripto en su MTF, entre ellos SOXL, Intel, EWY, SPY y QQQ (spread 3-7 pb). Idea `ibs-kraken`
  (pendiente de código, PR): gemelos en papel de las IBS de Hyperliquid con precios y comisiones de Kraken.

**De los estudios del 21-12 (§58)**
- ~~Binance como aviso para las microtransacciones~~: no pasa (RESULTS §58): los dos mercados se mueven en el mismo segundo.
  Quedan: (a) ~~medir el adelanto en **milisegundos**~~: hecho el 22-12 (RESULTS §70): adelanto mediano 0 ms, no pasa; la grabadora en vivo (`edge_lab/leadlag.py`) queda escrita y sin conectar; (b) ~~**pares entre mercados**~~: probado el 21-12 (RESULTS §61): no pasa; cuando se separan, OKX no vuelve en
  el minuto siguiente (bruto ≈ 0).

**Después**
- ~~`inflacion-previa-cripto` (§49): probar PCE e IPP~~: hecho el 21-12 (§65), NO PASA y va al revés (BTC baja antes del PCE y del IPP). Familia «subida antes de un dato» descartada.
- De §65 (cuatro preguntas): (a) ~~calendario de días de dato como aviso de riesgo~~ **hecho el 22-12**: el aviso del vigilante lleva el bloque «DATOS DE EE. UU. DE ALTO IMPACTO» de las próximas 24 h (calendario de Forex Factory que ya grababa news.py; desplegado el 22-12). Pendiente, si hiciera falta: medir en papel si las microtransacciones pierden más esas horas (cuando haya meses de operaciones); (b) corto antes de PCE e IPP solo como prueba hacia delante (~24 datos al año; idea sacada de los mismos datos); (c) la sorpresa del dato (publicado frente a esperado), si aparece una fuente gratuita de consenso.
6. ~~Ronda 6b del escáner~~: hecho el 21-12 (RESULTS §45, final): en sesión el diferencial casi no baja (mediana 18,5 pb frente a 21,1); INTC y AVGO no se salvan por el coste. Para el 01-03-2027: TTWO tiene 16,5 pb en sesión (6,3 de noche), tenerlo en cuenta.
7. Escáner universal: cada estrategia probada en cada mercado; aprobación por mercado.
8. Clasificación de sentimiento de noticias sin coste (FinBERT, fuera del VPS).
9. ~~Mirar los reinicios del laboratorio~~ (aviso ya montado; pedido el 17-12 «para futuro»). **Mirado el 22-12** con `watcher.boots` de la copia: 13 arranques del 21-12 00:56 al 22-12 00:19, cada uno con un commit distinto, así que todos son despliegues y **ninguno es un reinicio por fallo**. Los 1.002 del 18-12 a las 21 h fueron el error de `asyncio` (arreglado), y el último reinicio por memoria fue el 05-12. Volver a mirarlo si el aviso salta.
10. Interactive Brokers: cuando haya una estrategia de bolsa probada y varios miles de capital (ver más abajo).
11. Informe fiscal cuando haya dinero real.
12. Con dinero real y capital de miles: el saldo parado en Simple Earn de USDC, sacándolo por API antes de cada operación
    (palancas 5). Antes, mirar en la app si a una cuenta española le aparece.
- Investigador 20-12 (tarde), de §53b (avisos de Upbit, descartado a 1-72 h): `upbit-retiradas-minutos` (corto entrando 2-5 min
  después del aviso, velas de 1 min de Binance; regla por fijar) y `upbit-avisos-rebote` (largo a 24-72 h tras el pánico; indicio
  débil, necesita datos nuevos). Cuatro preguntas del descarte: usar un aviso de Upbit como **filtro de riesgo** de las
  microtransacciones (no cotizar esa moneda unas horas tras «유의 촉구», «유의 종목 지정» o «거래지원 종료»), y revisar en 2027
  (Upbit avisa mucho más desde 2025).
- Palanca 2 revisada el 20-12 (tarde): sin cambios; los mercados `xyz:` de Hyperliquid siguen en modo crecimiento (≈ 0,009 %).
  Siguen sin revisar desde el 17-12 las palancas 3 y 6.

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
