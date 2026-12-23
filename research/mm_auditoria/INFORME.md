# Auditoría de las microtransacciones (agente A, 23-12-2026)

> Copiado de la sesión del 23-12; los scripts de esta carpeta usan rutas fijas del scratchpad de esa sesión (cambiarlas para repetirlo).

Fuentes leídas: `research/RESULTS.md` (§6, §6b, §8, §13, §28-§31, §36, §54, §55, §58, §60, §66, §67, §70, §74, §86),
`research/ideas.json` (todas las ideas mm-*, brain-*, flujo, seguir-rafagas), `docs/cerebro.md` (§3.3, §3.4, §7, §12),
`docs/flujo_corto_plazo.md`, `docs/investigador/MAPA.md`, `ROADMAP.md` (líneas 15-29, 72-73, 89-97, 120-162, 182-201, 342-360),
`edge_lab/strategies/market_maker.py`, `market_maker_v2.py`, `mm_adaptive.py`, `edge_lab/recorder.py`, `edge_lab/registry.py`,
`edge_lab/okx.py` y los docstrings de `research/mm_*.py` y `mm2_diagnose.py`.

Cifras nuevas calculadas aquí con la copia del ledger `scratchpad/bk2.sqlite` (operaciones hasta el 23-12 04:32 UTC; no
incluye la caída final de la v10 de ese día). No se ha tocado el VPS ni el repositorio.

---

## (a) Todo lo probado

| # | Idea | Cómo | Datos | Resultado | Dónde |
|---|---|---|---|---|---|
| 1 | v1: cotizar en el mejor bid/ask, al final de la cola | En vivo, papel | 708 ops, 2,9 h | −20 % (freno). A 1 s de entrar, −0,02/−0,03 % en contra frente a +0,024/+0,042 % de medio spread | §6b, `mm_diagnose.py` |
| 2 | Filtros de spread, flujo de 10 s o volatilidad de 60 s (v1) | Terciles | v1 | Todos −0,08/−0,10 % | §6b |
| 3 | v2: un tick por dentro, spread interior ≥ 12 pb, ≥ 5 M$/día, cierre fijo, stop 1 %, 10 min, pausa 5 min | Papel | 865 ops | −20 % (freno). 85 % ganan +0,11 %, 15 % pierden −1,19 %; bruto −0,04 % (pierde sin comisiones) | ROADMAP 342-360, `mm2_diagnose.py` |
| 4 | Tendencia de 1/5/15 min, rachas de stops, más spread, objetivos mayores | Velas de 1 min sobre entradas reales | 336 ops v2 | Nada mejora en las dos mitades; más spread = algo más de stops | ROADMAP 354-358 |
| 5 | Stop más ancho y más tiempo (v3: 3 %, 30 min) | Simulado y luego en papel | 966 ops | Pierde menos que la v2 en simulación; en papel −16,5 $, freno el 23-12 | ROADMAP; ledger |
| 6 | v4: sin stop, empate a los 30 min, 4 h, stop catástrofe 10 % | Papel | 809 ops | −12,3 $. 770 cierres maker +0,109 %; 12 stops −10,5 % se comen todo | ledger |
| 7 | v5 (cierra al primer negativo del medio), v6 (stop 0,2 %) | Papel | 636 / 745 | −0,10 % y −0,087 % por op. La v5 sale por stop en el **60 %** de las entradas a los **11 s** de media | ledger |
| 8 | Pausa tras pérdida (v7-v9 sin pausa; `mm_cooldown.py`) | Entradas de las otras versiones durante la pausa | — | Ninguna política mejora en las dos mitades. v7/v8/v9: freno −20 % | ideas `mm-cooldown`, cerebro §2 |
| 9 | Filtro de tendencia de horas y límite por moneda (`mm_trend.py`) | Velas 1 min | pocas pérdidas | No mejora (empeora) | ideas `mm-trend` |
| 10 | Adaptativa (elige reglas por moneda con cota inferior, CUSUM) | Papel | 8 ops | Casi no opera; −2,9 $ | `mm_adaptive.py` |
| 11 | v10: v4 con todo el capital (`size_by_active`) | Papel | 718 ops | −0,058 %/op, igual que la v4; solo agranda | §66 |
| 12 | Tope por moneda para la v10 | Simulación | 639 ops | No cambia la expectativa; sirve como regla de riesgo | §66 |
| 13 | Stop intermedio en la v4 (50-500 pb) | Velas 1 min | 110 entradas | Todos pierden menos que 10 %, ninguno t ≥ 2, todos negativos | §28 |
| 14 | Quitar monedas nuevas o de poco volumen | Ops reales sin simular | 1.792 | No pasa; pérdidas grandes en monedas de 139-630 días y 11-78 M$ | §29 |
| 15 | Predecir con velas qué entrada acaba en stop (logística, LightGBM) | 2 mitades | 729 entradas | AUC 0,42-0,56; no pasa | §30 |
| 16 | Cerebro con velas (historial 30 días, 54.538 oportunidades) | Bloques hacia delante | VPS y local | AUC 0,49-0,58; «gana» solo por no entrar | cerebro §12 fase 2, `brain-bars` |
| 17 | `mm_regime.py`: estado de mercado con velas | 53.500 entradas simuladas | 30 días | Nada separa las pérdidas grandes | cerebro §2 |
| 18 | Seguir las ráfagas como taker | Grabadora, 1 s de retraso | 25 monedas | −10 a −18 pb en las 24 configuraciones | §31 |
| 19 | Adelanto OKX → Hyperliquid (1 min) | Velas | 20 monedas | Pierde en las 36 configuraciones | §36 |
| 20 | Stop más cerca o menos tiempo en la familia de la v10 | Velas 1 min | 2.133 ops | 1 %·1 h mejor en las dos mitades, pero la peor sigue en −12 % (cola instantánea) | §54 |
| 21 | Freno de volatilidad (vela ≥ R en N min) | Velas 1 min | 2.133 ops | Efecto grande (agitada −98 % / −54 % de suma; calma +33 % / −37 %), pero se salta el 38-42 %. En papel como v12 | §55, v12 |
| 22 | Binance avisa antes (1 s) | Archivos de operaciones | 11 monedas | Adelanto mediano 0 s | §58 |
| 23 | Binance avisa antes (ms) | Rejilla 50 ms | 5.107 golpes | Adelanto mediano 0 ms | §70 |
| 24 | Filtro de avisos de Upbit | Ops reales | 8.643 | 1 sola op afectada | §60 |
| 25 | Libro y flujo antes de entrar (Pieza C, `mm_entry_book.py`, `mm_features.py`, `mm_book.py`) | Grabadora, 2 mitades | 2.012 entradas, 412 tóxicas | AUC 0,49-0,52; ninguna variable sola > 0,51. (La mirada temprana con 424 entradas daba rush_10 AUC 0,60-0,69: no se sostuvo) | §67, ideas `mm-cuando-cotizar-libro` |
| 26 | Filtro coreano (cotiza en won, prima) | Ops reales | 6.792 | No pasa; ninguna prima ≥ 5 % | §74 |
| 27 | Filtro de funding extremo | Ops sin repetir | 2.207 | No pasa; con el filtro perfecto se seguiría en −0,126 %/op | §86 |
| 28 | Solo cortos | Ops reales por mitades | 11 versiones | 3/11; los dos lados pierden | `mm_lados.py` (abajo) |
| 29 | Spread mínimo 10 pb (v11) | Papel | 318 ops | −0,197 %/op, peor que la v10 | ledger |
| 30 | Gemelos en X-Perps, Kraken y contado EEA | Papel | 882 / 810 / 500 | −0,11 %, −0,13 %, −0,43 %/op. Cierres maker mejores (+0,20 % en X-Perps) pero muchas salidas por tiempo a −2,8/−3 % | ledger |
| 31 | Rejilla de 0,1-0,2 % | Velas 5 min, 2021-2026 | BTC/ETH/SOL | Pierde en los tres | §13 |

Pendientes con fecha: spreads de Hyperliquid (24-12), spreads de X-Perps (28-12), cerebro con la grabadora (06-01), revisiones
de v2-v12 (13-19/01), cerebro a la sombra (14-01, con la cláusula §7.7 de abandono). `mm-dynamic-spread` («idea de la
literatura») sigue **sin regla y sin probar**.

---

## (b) Lo que se sabe con seguridad sobre POR QUÉ pierden

1. **El problema está en la entrada, no en la salida.** Todas las reglas de salida dan lo mismo por operación: entre −0,06 % y
   −0,10 % neto (v4 −0,066, v10 −0,058, v6 −0,087, v3 −0,080, v2 −0,082, v5 −0,100). Las reglas de salida solo cambian cómo se
   reparte la pérdida: muchas pequeñas (v5/v6) o pocas enormes (v4/v10). Prueba directa: en la v4 el spread que se intenta
   cobrar es +0,148 % y el **bruto medio es −0,025 %**. La selección adversa se come el spread entero y un poco más. **Aun con
   comisión cero se perdería.** Las comisiones (0,04 % ida y vuelta) solo añaden el resto.
2. **El precio cruza nuestra entrada en segundos.** En la v5, el 60 % de las entradas (383 de 636) ven el precio medio
   pasar por debajo de la entrada (en largos) a los 11 s de media. En la v8, el 64 %. En la v6, el 41 % pierde un 0,2 % en
   26 s. Es la misma huella que en la v1 (§6b: −0,02/−0,03 % a 1 s). Nos llena justo quien mueve el precio.
3. **La aritmética de la v10.** Ganadora media +0,110 % (681). Stop medio −10,57 % (10) y dos salidas por tiempo a −5,5 %. Para
   empatar hacen falta menos de un 1,0 % de stops (0,11 / 10,7). Hay 1,4 % en la v10 y 1,5 % en la v4.
4. **La caída de la v10 no la causó ningún cambio nuestro.** `registry.py` solo apunta para la v10 la caída del laboratorio
   del 18-12 (~1 h) y las pausas del vigilante (desde el 17-12, PROS, AXIS y O). La ejecución parcial (16-12 12:00) es anterior a la
   v10. Día a día, v4 y v10 son las mismas operaciones con distinto tamaño (las dos ganan el 18-12, 0 stops en 230-231 ops, y pierden
   el 19-12 con 4 stops). Los «dos días buenos» fueron días sin stops. Con un 1,4 % de stops, que en 230 operaciones no salga
   ninguno pasa un ~4 % de las veces: fue suerte, no un cambio de régimen. Hay un efecto nuestro indirecto: el vigilante pausó AXIS,
   la mejor moneda de la v10, el 18-19/12 (deshecho a las 02:54 del 19-12, ROADMAP 184).
5. **Las colas son de dos tipos** (§54-§55). (i) Desplomes de segundos en monedas ya agitadas (JELLYJELLY el 19-12: 11 stops en
   una hora entre versiones). Ningún stop los corta, un freno sí. (ii) Derivas lentas de 13-114 min (WOO 69 min, OL 114, O 36,
   GRVT 37, XDP 41). No las arreglan ni el freno ni el stop del 1 %.
6. **En las versiones de stop ancho, las pérdidas grandes son casi todas de largos.** En la v10, 9 de 10 stops son largos (largos
   −0,143 %/op, cortos +0,039 %/op). En la v4, 9 de 12 (−0,117 % frente a −0,008 %). Con stop ajustado (v5, v6) los dos lados pierden
   igual, y `mm_lados.py` no pasa (3/11). Encaja con §83: las monedas que estrenan perpetuo caen de mediana un 19 % frente a BTC en
   un mes. Ir largo en monedas pequeñas que se desangran es tener el inventario del lado malo.
7. **Las colas no se ven venir con lo probado.** Ni las velas (§30, cerebro fase 2, `mm_regime`), ni el libro L1 y el flujo de
   1 s (§67, 2.012 entradas, AUC 0,49-0,52), ni Binance (§58, §70), ni Corea (§60, §74), ni el funding (§86). Ojo: lo que se intentó
   predecir era siempre la **cola rara** (acabar en stop), nunca la **pérdida inmediata frecuente** (punto 2). Ver (c).
8. **Elegir la moneda por el spread elige el peligro.** El escáner busca spread interior ≥ 12 pb en monedas de ≥ 5 M$/día. Un
   spread ancho en una moneda con volumen suele significar que los creadores de mercado profesionales se han retirado (volatilidad
   o flujo informado). La v11 (10 pb) va peor por operación (−0,197 %) y las X-Perps y Kraken (spreads más anchos, menos
   volumen) tienen cierres maker más grandes pero más salidas por tiempo. Es la idea de §29 y MAPA 17-12: el spread ancho «es lo
   que cobra el mercado por el riesgo».
9. **Indicio nuevo (calculado hoy, pocos casos): la hora 00 UTC.** Con las entradas únicas en perpetuos de OKX (moneda, lado y
   tramo de 5 min), salen 1.136 entradas y 22 con alguna versión por debajo de −5 %. Las abiertas entre las 00:00 y las 00:59 UTC
   tienen un **9,3 %** de pérdidas grandes (5 de 54) frente al ~1,9 % del total, con una media de −0,43 %/op. Son 5 sucesos de días y
   monedas distintos (O y GRVT el 17-12, AXIS el 19-12, JELLYJELLY el 23-12...). Las 00 UTC son las 09:00 de Corea (abre el día de
   Upbit) y una liquidación de funding. Las 08 y las 16 UTC (otras liquidaciones) no destacan. Hay que comprobar si coincide con
   reinicios del laboratorio (el vigilante cita uno a las 00:26 del 19-12). La hora 19 (8,2 %) es un solo suceso (JELLYJELLY).

---

## (c) Huecos y fallos de método

### Hipótesis nunca probadas o con muy pocos datos
- **Nunca se ha cotizado más lejos del precio.** Todas las versiones v2-v12 ponen la orden un tick por dentro del spread (el
  sitio más tóxico). La v1 cotizaba en el mejor precio. Nadie ha probado a poner la orden 2-5 veces la volatilidad de corto plazo
  por detrás, ni con un spread que se adapte (Avellaneda-Stoikov). `mm-dynamic-spread` sigue en «idea de la literatura».
- **Nunca se ha cotizado de un solo lado** según el desequilibrio o la deriva, y nunca se ha sesgado el inventario. Siempre se
  ponen las dos órdenes simétricas.
- **Siempre se ha predicho la etiqueta equivocada.** En §30, §67 y en el cerebro la etiqueta era «acabó en stop» (1-20 %
  de los casos, decidido 30-240 min después). Nunca se ha predicho **lo que pasa en los 5-60 s siguientes al llenado** (frecuente:
  60 % en la v5), que es lo que según Cont-Kukanov-Stoikov sí explica el libro. Con 2.000 entradas y una etiqueta rara, una AUC de
  0,5 no descarta que el libro sí prediga la pérdida inmediata.
- **VPIN y toxicidad por bloques de volumen**: citado en cerebro §3.3, nunca calculado.
- **Hora del día y calendario** (00 UTC, liquidaciones de funding, datos de EE. UU.): nunca probado como filtro de las
  microtransacciones.
- **Monedas con tick grande** (spread = 1 tick, cola larga): solo la v1, al final de la cola y 3 horas. La posición en la cola
  (Moallemi-Yuan) nunca se ha modelado bien.
- **Freno por movimiento acumulado de 30-60 min** (caso DGAI del 23-12, ROADMAP 120): un solo caso, sin regla.
- **Muestras pequeñas**: §28 (110 entradas), §54-§55 (5 días), v12 (74 ops). Las pérdidas grandes son ~30-40 sucesos distintos
  en todo el laboratorio: la misma caída se cuenta muchas veces (JELLYJELLY 19-12: 11 operaciones de 5 versiones). Ningún estudio
  ha contado sucesos independientes, solo operaciones.

### Fallos o dudas en la simulación (`market_maker_v2.py`)
1. **Llenado optimista: «somos los primeros a nuestro precio» (`queue=0.0`).** Cualquier operación contraria a nuestro precio, o
   peor, nos llena. Supone (i) latencia cero (la orden vale desde el `now` del bucle de 1 s), (ii) que ningún otro bot ha
   mejorado el precio a la vez que nosotros, y (iii) que nadie reacciona a nuestra orden. En la realidad otros bots también se
   ponen un tick por dentro y nos tocaría ir detrás, así que solo nos llenarían cuando el nivel se agota: más selección adversa.
   Ese error **juega a favor** del papel. Si en papel ya se pierde, en real se perdería más.
2. **Cotizar con datos viejos.** `max_quote_age=5.0`: se cotiza con un mejor precio de hasta 5 s de antigüedad, y
   `loopwatch.py` mide atascos del bucle con p95 de 0,7-1,5 s (ROADMAP 137). Con un precio viejo, la compra «un tick por dentro»
   puede quedar por encima del mercado real. La simulación la llena como maker al precio malo (en real, una orden *post-only* sería
   rechazada). Esto **en contra** del papel puede inflar las pérdidas inmediatas. Hay que medirlo: comparar el precio de entrada con
   el bbo grabado de ese segundo.
3. **Stops sin profundidad.** El cierre taker se hace al mejor precio con todo el tamaño, sin recorrer el libro. Con 30-97 $ en
   estas monedas suele bastar, pero en los desplomes es optimista.
4. **Tamaños sin redondear al contrato.** `swap_specs` solo lee `ctVal` y `tickSz`, no `lotSz` ni `minSz`. Con la ejecución
   parcial salen posiciones de 1,4 $ (GRVT 17-12) que quizá no se pueden abrir en OKX. Afecta poco al % por operación y bastante a
   las cuentas en $.
5. **`size_by_active` (v10).** El capital de ahora (con lo ganado) × 0,9 se reparte entre las monedas elegidas más las que tienen
   posición. Si el escáner elige una sola moneda, entra hasta el 90 % del capital en ella. Además, con la ejecución parcial, el tamaño
   real depende del tamaño de la operación que nos llena (de 1,4 $ a 96,7 $). El resultado en $ de la v10 son, por tanto, %
   ponderados al azar: dos operaciones (WOO 66,9 $ y AXIS 96,7 $) pesan más que 300 ganadoras. Hay que juzgar siempre el % por
   operación (§66).
6. **Comisiones.** En perpetuos OKX son 0,02 % maker y 0,05 % taker (`config.py`: `EDGE_PERP_MAKER_FEE=0.0002`,
   `EDGE_PERP_TAKER_FEE=0.0005`). En X-Perps y Kraken son las mismas (`xperps.py`, `kraken.py`). Coinciden con las de la cuenta. El
   contado EEA va con el grupo 12 (0,10/0,20 %). Falta comprobar si algún perpetuo pequeño de OKX tiene otro grupo de comisión,
   como pasó con el contado (`/api/v5/account/trade-fee` con `instType=SWAP`). En todo caso las comisiones no explican la pérdida:
   el bruto ya es negativo (b.1).
7. **Los reinicios borran memoria.** La pausa de 5 min (`self.cooldown`) y las órdenes vivas solo están en memoria. Las pausas del
   vigilante se borraron con el reinicio de las 00:26 del 19-12 y la v11 volvió a entrar. Hay que cruzar las entradas con las
   horas de despliegue.
8. **Las versiones no son independientes**: comparten escáner, monedas y segundos. Compararlas entre sí está bien, pero sumar
   «evidencias» entre versiones no.
9. **La grabadora solo guarda el primer nivel del libro** (bbo_1s: bid, ask y sus tamaños) y operaciones agregadas por
   segundo (trades_1s: buy_vol, sell_vol, n, vwap, hi, lo). No hay profundidad ni operaciones sueltas. Para simular la cola y los
   llenados dentro del segundo hacen falta los archivos públicos de operaciones de OKX (traderecords, con ms y lado, que ya
   usan §58/§70 desde el contenedor). Las monedas del escáner solo se graban hasta 24 h después de su última selección.

---

## (d) Las 10 hipótesis más prometedoras, en orden

Base común para todas: un **simulador fuera de línea** (pieza C del ROADMAP 72) que use bbo_1s + trades_1s de la grabadora
(15-12 →) y, donde haga falta precisión, las operaciones con ms de OKX (traderecords). Llenado conservador: solo si alguien opera
**atravesando** nuestro precio, como `mm_book.py`. Comisiones 0,02 % maker y 0,05 % taker. Corte por la mediana de la fecha y
**contando sucesos**, no solo operaciones (una moneda y hora = un suceso para las colas). Métrica principal: el **markout**, es
decir, el precio medio a +5 s, +60 s, +5 min y +30 min respecto a la entrada, con signo. Así no depende de la regla de salida. Cada regla se
apunta en `ideas.json` antes de mirar.

### 1. Cotizar lejos, según la volatilidad (Avellaneda-Stoikov / «cazar el golpe»)
- **Idea:** en vez de un tick por dentro, poner la compra en medio − k·σ y la venta en medio + k·σ, con σ = volatilidad de
  60-300 s, k ∈ {1, 2, 3, 5}, y salir con orden maker al precio medio de antes del golpe o a los T min.
- **Por qué:** en A-S el spread óptimo crece con σ. En monedas pequeñas el impacto temporal de una orden grande se deshace (el
  «nervio se devuelve» de §52b, a otra escala). Lejos del precio solo nos llenan los barridos, que son los que más revierten, y no el
  goteo informado que nos atraviesa por un tick (b.2).
- **Datos:** bbo_1s y trades_1s (hi/lo por segundo dan el barrido). Mejor con traderecords en ms.
- **Prueba:** rejilla fijada k × T ∈ {1, 5, 30 min}. Pasa si la configuración elegida en una mitad gana en la otra con
  comisión ×1 y ×2, t ≥ 2, ≥ 200 llenados por mitad y sin las 5 mejores sigue positiva.

### 2. Predecir la pérdida inmediata (markout a 5-60 s), no el stop
- **Idea:** reentrenar la Pieza C con la etiqueta «el precio medio a +10 s y +60 s va en contra más de medio spread». Cotizar solo el
  lado cuyo markout predicho es ≥ 0.
- **Por qué:** es frecuente (40-60 % de las entradas, b.2), así que hay mucha señal. OFI y desequilibrio del primer nivel explican
  el cambio de precio de segundos (Cont-Kukanov-Stoikov; Detecting Toxic Flow, cerebro §3.3). §67 midió otra cosa (el stop, raro y
  lejano).
- **Datos:** las variables de `edge_lab/brain/features.py` (imb_l1, ofi_10, flow_10, rush_10, vol_60) desde la grabadora, y las
  2.012 entradas reales más oportunidades simuladas cada 5 s.
- **Prueba:** AUC ≥ 0,58 en las dos mitades y, sobre todo, markout medio de lo que se cotiza mejor que el de todo, por encima del p95
  de quitar al azar, con la suma neta mejorando con ×1 y ×2.

### 3. Cotizar solo con el desequilibrio del libro a favor (cotización de un lado)
- **Idea:** poner la compra solo si el tamaño del bid supera al del ask (imb_l1 ≥ θ) y el flujo de 10 s no es vendedor, y al
  revés para la venta. θ ∈ {0,2; 0,4; 0,6}.
- **Por qué:** cuando la cola de nuestro lado es gruesa y la del otro fina, el siguiente tick suele ir a nuestro favor (es lo que
  hacen los profesionales: retirar el lado que va a ser atravesado).
- **Datos:** bbo_1s (bid_sz, ask_sz) y trades_1s.
- **Prueba:** la misma de la hipótesis 1, con markout a 60 s como primera puerta (debe ser ≥ +0,02 % neto en las dos mitades).

### 4. Sesgo de inventario contra la deriva: no ir largo en monedas que se desangran
- **Idea:** precio de reserva de A-S con deriva (r = medio − q·γσ²τ + μτ). En la práctica, solo ventas (cortos) o una compra más
  lejos en monedas con rendimiento de 24 h o 7 días negativo frente a BTC, o con perpetuo de menos de 90 días.
- **Por qué:** 9 de 10 stops de la v10 y 9 de 12 de la v4 son largos (b.6), y §83 muestra que los perpetuos nuevos caen un 19 % al
  mes frente a BTC. `mm_lados` no pasa como «solo cortos» a secas, pero nunca se condicionó a la deriva.
- **Datos:** ledger (lado, moneda), velas diarias y horarias de OKX y la fecha de alta del perpetuo (`monedas_nuevas.py`).
- **Prueba:** sobre las operaciones reales sin simular (método de `mm_coin_filter.py`). Pasa si los largos en monedas con
  deriva negativa pierden más por operación que el resto en las dos mitades y quitarlos mejora la suma sin quitar > 30 % de
  la ganancia. Luego, versión en papel.

### 5. Exigir spread frente a volatilidad, no spread a secas
- **Idea:** cotizar solo si el spread interior ≥ c·σ_300s·√(tiempo medio hasta el cierre), con c fijado. Sustituye al umbral
  fijo de 12 pb.
- **Por qué:** el spread de 12 pb solo compensa si el precio no se mueve más que eso mientras esperamos. §55 ya mostró un efecto
  grande de la agitación (agitada −98 % / −54 % frente a calma +33 % / −37 %), pero con un umbral fijo de rango que quitaba el 40 %.
  El cociente es más fino.
- **Datos:** bbo_1s (σ por segundo) y las entradas reales.
- **Prueba:** terciles del cociente. Pasa si el tercil alto gana por operación en las dos mitades y está por encima de cero neto con
  ×1 (no solo «pierde menos»).

### 6. VPIN / toxicidad por bloques de volumen como interruptor de régimen
- **Idea:** VPIN con cubos de volumen igual a 1/50 del volumen diario y ventana de 50 cubos, a partir de buy_vol y sell_vol de
  trades_1s. No cotizar con VPIN en el quintil alto de la propia moneda (percentil calculado solo con el pasado).
- **Por qué:** Easley-López de Prado-O'Hara: el VPIN alto anticipa episodios de flujo informado y de liquidez rota. Cerebro §3.3
  lo recomienda como régimen, no como disparador.
- **Datos:** trades_1s.
- **Prueba:** entradas reales y simuladas. Pasa si las de VPIN alto tienen más pérdidas grandes **contadas por sucesos** y
  peor markout a 5 min en las dos mitades, quitando ≤ 30 % de las operaciones.

### 7. Calendario: no cotizar a las 00 UTC ni en torno a sucesos conocidos
- **Idea:** pausa de 23:50 a 01:00 UTC (apertura de Corea y liquidación de funding), ±10 min en las otras liquidaciones de funding
  de la moneda, ±30 min en datos de EE. UU. de alto impacto (el calendario ya lo graba `news.py`) y 24 h tras un alta o un aviso en
  Corea o Binance.
- **Por qué:** indicio de hoy (b.9: 9,3 % de pérdidas grandes en la hora 00 frente al 1,9 %, cinco sucesos distintos). Encaja
  con que los golpes coreanos duran minutos (§56) y con que los datos macro mueven todo. No necesita velocidad.
- **Datos:** ledger, horas de funding de OKX y el calendario de `news.py`. Antes, descartar que la hora 00 sea un efecto de los
  reinicios del laboratorio.
- **Prueba:** regla fijada antes con la hora exacta. Primero con la copia (mitades por fecha). Como con 5 sucesos no basta, sobre
  todo **hacia delante**: una versión en papel (v10 + calendario) con ≥ 15 sucesos de la hora 00 contados.

### 8. Monedas de tick grande con buena posición en la cola
- **Idea:** volver a las monedas «atascadas» (spread = 1 tick de 5-10 pb, ADA, WLD o PI según §6), pero entrar en la cola cuando
  se forma un nivel nuevo (ser de los primeros) y cancelar cuando la cola de delante baja del X % de lo que había (cuando la cola se
  agota, el precio va a moverse).
- **Por qué:** en activos de tick grande la ventaja está en la prioridad de la cola (Moallemi-Yuan, «The value of queue position»).
  La selección adversa por llenado es menor porque el precio solo se mueve a saltos. La v1 perdió por ponerse al final y no cancelar.
- **Datos:** bbo_1s (tamaño del primer nivel cada segundo) para la cola, y traderecords en ms para saber qué se negoció a
  nuestro precio. Habría que añadir estas monedas fijas a la grabadora si no están.
- **Prueba:** simulación con cola FIFO pesimista (las cancelaciones de otros no nos adelantan) y markout a 60 s. Pasa con neto
  > 0 en las dos mitades, n ≥ 300 llenados por mitad y t ≥ 2.

### 9. Cerrar ya cuando el markout a 30-60 s es malo, en vez de esperar al empate o al 10 %
- **Idea:** si a los 60 s de entrar el precio medio va en contra más de X (X ∈ {0,15; 0,3; 0,5} %), cerrar a mercado. Si va a
  favor, dejar la orden maker como la v4.
- **Por qué:** separa las dos colas de §55. Las derivas lentas (WOO, OL, O, GRVT, de 13 a 114 min) empiezan seguramente con
  un markout malo al minuto, y las ganadoras cierran de media en 82 s. No es un stop fijo de precio (§28/§54), que corta ganadoras
  que pasan por −1 % y vuelven: es un corte **por tiempo y precio a la vez**.
- **Datos:** bbo_1s alrededor de cada entrada real de v4, v7, v10 y v11 (2.133+ ops).
- **Prueba:** contrafactual con la grabadora, no con velas, sobre las entradas reales. Pasa si mejora la suma en las dos mitades
  con ×1 y ×2 y reduce las pérdidas ≤ −5 % contadas por sucesos al menos a la mitad.

### 10. Tamaño inverso a la volatilidad y tope por moneda y día (riesgo, no ventaja)
- **Idea:** tamaño = presupuesto de riesgo / (σ_1h de la moneda), tope de 30 $ por moneda (§66) y pérdida máxima diaria por
  moneda (−1 % del capital) que la saca 24 h.
- **Por qué:** no cambia la expectativa (§66), pero sí la forma de perder: la v10 metía hasta el 90 % en una moneda. Es
  obligatorio antes de tener dinero real, y combina con cualquiera de las anteriores. Se pone la última porque no hace rentable nada
  por sí sola.
- **Datos:** ledger y velas de 1 h.
- **Prueba:** recalcular las operaciones reales con el tamaño nuevo. Pasa si baja la peor semana y la caída máxima sin bajar el
  % medio por operación.

### Orden de trabajo propuesto
Primero el simulador fuera de línea con markout (sirve para 1, 2, 3, 5, 6, 8 y 9). Antes de nada, la comprobación del fallo
de método 2 (entradas con precio viejo) y de la hora 00 frente a los reinicios. Se puede hacer en un día cuando la grabadora del
VPS esté en la copia: es el comando que ya se le pidió al usuario el 23-12, según la ROADMAP 72. Las hipótesis 4 y 7 se pueden
empezar **ya** con el ledger de la copia y velas de OKX, sin la grabadora.
