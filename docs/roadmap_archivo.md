# Archivo de la lista única del ROADMAP

Texto completo de las entradas de «Tareas pendientes» hasta la limpieza del 26-12-2026 (petición del usuario).
Lo que seguía abierto se reescribió en el ROADMAP; aquí no se borra nada.

## Lista única tal como estaba el 26-12-2026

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

## Limpieza del 29-12-2026

Entradas hechas, ya en papel o sustituidas (texto completo tal como estaba):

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
- ~~Reiniciar el servidor una vez~~ **Hecho el 28-12 a las 14:34 UTC (núcleo 6.8.0-155; PM2 volvió solo).**
- ~~mm-gap-lote-doble~~ (§148, no pasa: la t baja). El gap como aviso para no cerrar con pérdida (28-12): en los cuatro tramos la v16 cierra con pérdida solo 6 veces; 5 tardaron horas o
  días (un aviso de 10 s no cambia nada) y 1 fue rápida (RE, −42 % en 18 min, junio). Con 1 caso no se puede probar: se vuelve a mirar con
  la grabadora Binance-OKX cuando junte golpes rápidos en vivo (revisión de la v17, 28-01). La puerta de desplomes (v18) es la que ataca
  ese tipo de golpe.
- ~~mm-desplomes-mercado~~ (§149: el aviso pasa; la puerta empata a favor de la fiabilidad).
- ~~Número de aparcadas en el panel (§157)~~ hecho el 29-12: cada tarjeta de micro enseña «aparcadas N (peor x %)» y la pestaña Microtransacciones, el total. Lo primero que enseña: 12 aparcadas en 11 estrategias, en solo 3 monedas (AXIS, BANANA, INIT), porque todas usan el mismo escáner. **Corrección del usuario (29-12):** un tope entre estrategias no tiene sentido (las versiones son experimentos en papel y cada una puede operar distinto en la misma moneda); lo que hay que mejorar es **el escáner**: hoy elige las 3 de más volumen entre las que tienen spread ≥ 12 pb. Ver `mm-escaner-mejor` (Claude).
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
- **v16 en papel = v15 + aparcar el golpe (7 días, stop del 40 %; `mm-aparcar`, §135): en marcha desde el despliegue (sí del usuario, 27-12).** La primera variante que gana en
  los tres tramos (t 3,95; caída máxima −2,54 $). Prueba de verdad con el historial del 26-12 al 25-01 (~27-01, Claude).
- **v15 en papel = v14 con tope de 1/3 del capital por moneda (`mm-tope-tamano`, §134): en marcha desde el despliegue (sí del usuario, 27-12).** Más fiable que la v14 en los
  tres tramos (t 2,06 frente a 1,92; caída máxima de diciembre −7,5 $ frente a −11,4 $) a cambio de ganar menos.
- **`mm-v16-hl` (investigador, 28-12): sí del usuario (28-12), `market_maker_v16_hl` en marcha desde el 28-12 a las 14:35 UTC.** Revisión
  el 28-01 frente a la v13 de Hyperliquid, con el funding medido aparte (con 7 días dentro puede pesar).
- **`seguro-caida-general` (investigador, §165, 29-12; Claude):** antes del 29-01, mirar si el historial de OKX tiene octubre de 2025 y simular ahí la v16 y la v23 el día del
  desplome general (10-10-2025). Si la v23 vende en el suelo, probar que el seguro no salte cuando caen ≥ 5 monedas a la vez. Regla fijada.
- Más monedas a la vez en las micro (hoy máximo 3; poco efecto esperado).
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
- **Agente del VPS: despliegue automático e investigación en el propio VPS (decisión del usuario, 28-12: «del despliegue automático me
  parece bien», «encontramos alguna solución para el investigador y así seguir usando este vps»).** Un solo proceso pequeño en el VPS,
  cada 10 min: (1) si main tiene un commit nuevo con el CI en verde y es horario permitido (nunca 20:45-23:10 UTC), despliega; si el bot
  no arranca bien, vuelve al commit anterior y avisa por Telegram; interruptor del usuario para pararlo. (2) Corre las simulaciones de
  una cola en el repositorio, con tope de memoria (2-3 GB), prioridad baja y 2 núcleos, y sube los resultados a la copia de seguridad:
  el bot y los otros servicios del VPS no lo notan. **Hecho (28-12): `deploy/agente.sh`, probado en una copia (despliegue, solo
  documentación sin reiniciar, espera de 2 h, tests rotos, interruptor, trabajo de la cola y subida). Instalado por el usuario el 28-12 a las 16:05 UTC
  (topes de memoria con systemd de usuario: sí).** Falta: comprobar un trabajo real de la cola; luego, pasar las simulaciones (y sus datos de historial) a la cola.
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

Decidida por el usuario el 29-12 («Cierra la v10 Europe»): archivada.

- **La v10 en OKX Europe se paró por su freno el 27-12 a las 03:34 UTC, a los 8 días (vigilante a146).** No llega a los 30 días que pide su regla.
  De lo perdido (−20,1 % en 1.834 operaciones), unas tres cuartas partes son HOME (−9,0 $) y BTW (−6,2 $). **Decide el usuario:** (1) si se adelanta y se
  cierra la revisión del 17-01 (calendario, `reviews.py` e idea `mm-v10-xperps`); (2) si otra versión toma el relevo en las X-Perps, porque era la
  única que medía allí. Recomendación: cerrarla y esperar al examen de la v13 (23-01) antes de elegir relevo. No se reanuda.

Hecho el 29-12 (Claude): la tabla del auditor tiene la columna «Abierto ahora» (cuántas posiciones y cuánto van) y una pérdida abierta ≤ −2 % de la cuenta es un hallazgo «pérdida abierta» (alta en las micro, media en las demás).

- **Que el auditor cuente también las pérdidas abiertas (investigador, 29-12; Claude):** la v16 de Hyperliquid sale con el 100 % de aciertos, pero arrastra una compra de INIT con −17,5 %
  (−5,43 $ de unos 100). Desde que las versiones aparcan, la tabla «Ganadoras» engaña. Cambio en `edge_lab/audit.py`.

Hecho el 29-12 (Claude): el aviso dice el importe y la parte de la cuenta; con menos del 0,5 % de la cuenta no despierta a la IA y queda en el registro («pérdida pequeña, no despierta»).

- **El aviso de pérdida grande, con su importe (vigilante a156, 28-12):** el oyente despierta a la IA por porcentaje (−6 %) aunque sean 0,08 $. Propuesta: enseñar el
  importe y no despertar por menos de un mínimo (p. ej. 0,5 % de la cuenta); dejarlo en el registro. Cambio en `edge_lab/watcher.py` (Claude).

Cerrado el 29-12 (Claude) con la medición de `loop.panel` y `loop.blocks` (38 min tras el despliegue de las 14:42): el panel tarda 0,68 s de media cada 30 s; atascos de más de 0,5 s, 8 en 38 min con 9 s en total (≈ 13 por hora y 14 s por hora), frente a 228 en 3,7 h con 174 s (≈ 62 por hora y 47 s por hora) el 26-12: unas 4-5 veces menos. Memoria 251 MB (tope 600). Lo que queda va en la tarea del comparador.

- **Recursos que gastamos sin usar (idea del usuario, 28-12):** medir cuánto CPU y memoria se lleva cada parte (estrategias paradas por
  su freno que siguen recibiendo datos, búferes de versiones que no los usan, grabaciones duplicadas) y proponer qué apagar. Claude.
  Medido el 28-12 (lectura): 13 micro paradas por su freno desde hace 1,5-14 días (v1-v3, v5-v11, v10_xp, v10_kr, v10_spot) y
  s005. Cada una costaba ~0,012 s del panel cada 30 s y recorría sus monedas en cada paso del bucle. Hecho (28-12): sin nada abierto, su
  bloque del panel se rehace cada 10 min (dashboard.FROZEN) y su paso del bucle no hace nada. Sin cambio en resultados (no pueden abrir).
  Falta: medir con loop.panel cuánto bajó, y revisar el resto (grabaciones, cerebro) con memwatch.
  *29-12:* lo que queda es medir con `loop.panel` cuánto bajó (Claude).

Hecho el 29-12 (Claude): `lab_view.compare_lines` guarda su resultado 10 min (COMPARE_TTL).

- **El comparador de versiones atasca el bucle (de la medición del 29-12, Claude):** tras archivar y congelar, lo que más para el bucle es
  `compare.account` y `compare._trips` (leen la curva y las operaciones enteras: 3 atascos y ~3 s cada uno en 38 min). Guardar su resultado
  y rehacerlo cada 10 min, como las estrategias congeladas.

Hecho el 29-12 (Claude): RESULTS §170.

- **Hipótesis H4 de las noticias (retirada → cae en 1 h) con el historial de Binance (investigador, §146, 27-12):** para la revisión del 15-01 no hace falta
  esperar casos de Binance: hay avisos desde 2022 con su hora. Ojo: −9 % de mediana ocurre en el primer minuto, así que cuenta desde cuándo se entra.

Hecho el 29-12 (Claude, `research/mm_golpes/apertura_eeuu.py`): descartado; en la v16 del simulador las 130 operaciones de acciones en los 15 min tras abrir NY suman +5,41 $ sin ninguna pérdida (ideas.json, mm-apertura-eeuu).

- **Microtransacciones y apertura de EE. UU. (vigilante a155, 28-12):** medir si conviene evitar los perpetuos de acciones (USAR y similares) en los primeros
  minutos tras las 14:30 UTC, contando lo que se dejaría de ganar. Regla antes de mirar; es un solo caso (−10,8 % en la v4).

Cerrado el 29-12 (Claude): desplegada (27-12) y con copia diaria (agente, 29-12). Lo que queda (volver a probar con lo grabado) va en la revisión de mm-ms-adelanto.

- **Binance en milisegundos (`mm-ms-adelanto`, §145):** en diciembre separa los golpes (−0,21 % y 9 veces más golpes cuando Binance se ha
  ido en contra en el último medio segundo); en octubre-noviembre no. Desempate con junio-julio hecho (§147): no pasa. Grabadora Binance-OKX al cuarto de segundo conectada
  (`leadlag.py`, monedas fijas + las de las micro que tiene Binance): **falta desplegar (usuario)**; sus archivos no van a la copia, así
  que en unos días habrá que subirlos como los de la grabadora.
  *29-12:* la grabadora Binance-OKX ya está desplegada (27-12) y graba. ~~Falta solo subir sus archivos a la copia~~ hecho el 29-12: `deploy/agente.sh` (paso leadlag_step) copia cada día cerrado a edge-lab-backup, `externos/leadlag/`, desde la 01:00 UTC. (Cambio solo del agente: no reinicia el bot.)

Hecho el 29-12 (Claude): descartada, RESULTS §172.

- **`mm-avellaneda` (Claude, de `docs/mejoras_2026-12.md` punto 5b, apuntada en ideas.json el 29-12):** inclinar las órdenes según el inventario
  (la salida dinámica clásica de los creadores de mercado). Fijar la regla antes de simular sobre la v16.
