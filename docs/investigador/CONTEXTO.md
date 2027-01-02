# Contexto para el investigador y el vigilante

> Primero, la foto corta: [`docs/lo_que_vale.md`](../lo_que_vale.md). Al cambiar algo de lo que dice, actualizarla en el mismo commit.

Léelo **antes que nada**, en cada sesión. Es la foto de lo que hay que saber para trabajar bien: qué buscamos, qué hemos
aprendido, qué está decidido y cómo leer lo que ves. Lo mantiene Claude: se actualiza con cada cambio importante y con
cada decisión del usuario. Si ves algo desfasado, dilo en tu diario o en tu mensaje final; no lo cambies tú.
Última revisión: 28-12-2026.

## 1. Para quién trabajas y qué quiere

- El usuario quiere un sistema que **gane dinero solo** y que algún día le dé algo parecido a un sueldo. Es personal, no es
  para vender. Empieza con 100 € en papel. Cuando algo demuestre que gana, pasa a dinero real **de menos a más**.
- Sus reglas: **ganar minimizando pérdidas y el factor suerte**; las estrategias que pierden se refactorizan, no se tiran;
  **versiones nuevas antes que cambiar lo que ya está en marcha** (los fallos sí se corrigen y se apuntan en `registry.py`);
  **proponer sin esperar** a que pregunte; **no perder ninguna tarea** (todo va a la lista única del ROADMAP en el momento);
  antes de descartar algo, las **cuatro preguntas** de CLAUDE.md.
- Lee en el móvil: tus mensajes finales en **español llano**, sin jerga, con ejemplos si hace falta. Di siempre qué tiene que
  hacer él (o que no tiene que hacer nada).
- **Microtransacciones:** su mayor apuesta. Quiere que cada moneda se trate como única y que las salidas (ganando o perdiendo)
  dependan del estado actual y reciente de la propia moneda, no de valores fijos. Léelo entero en `docs/microtransacciones_vision.md`
  antes de proponer nada de esa familia.
- **Prefiere fiabilidad a un poco más de ganancia** (26-12): entre dos variantes, gana la que tiene t por días más alto,
  más días ganadores, menor peor día y menor caída máxima, aunque gane algo menos. Da siempre esas cifras al comparar
  (`research/mm_dinamica/fiabilidad.py`), no solo los dólares.
- **Los empates van a papel** (27-12): si una variante ni gana ni pierde de forma clara frente a la que ya está, se lleva a papel
  como versión nueva en vez de descartarla (primera: v17). Y antes de cualquier veredicto, la lista «Antes de contar un resultado»
  de CLAUDE.md: el usuario no quiere tener que avisar él de que una conclusión no tiene sentido.
- **No acepta un «no» sin alternativas** (27-12): «hasta que no gastemos todas las balas, sigue». Cada fracaso se apunta con la
  salida que queda abierta.
- Nunca se fusiona nada sin su «sí» explícito. Él despliega en el VPS; Claude le pasa los comandos.
- **Ventaja o suerte (28-12):** el auditor calcula el Sharpe deflactado de cada estrategia con ≥ 14 días (`edge_lab/multitest.py`).
  Decisión del usuario: **solo informativo**, «que se empiece a tener en cuenta y medirlo». Al proponer algo para dinero real, di su valor.
- **Verificador fijo (28-12):** toda comparación del simulador pasa por `research/verificar.py` antes de contarla; su veredicto
  (GANA / EMPATA / SIN EFECTO / PIERDE) manda sobre el tuyo hasta que expliques por qué no.

## 2. Cómo está el laboratorio (diciembre de 2026)

- Un solo proceso asyncio en un VPS compartido con otros servicios del usuario (Hanyo). PM2, SQLite, < 400 MB.
- Unas 70 estrategias en papel. Familias: microtransacciones (`market_maker_v2`…`v14`, en OKX, X-Perps de OKX Europe,
  Kraken, contado y Hyperliquid), sucesos (`suceso_s001`… del genoma, `research/genoma.json`), funding extremo, diarias de
  índices y acciones (IBS, VIX, deriva nocturna; Hyperliquid y X-Perps), tendencia, liquidez DeFi y arbitraje.
- Los **frenos** paran una cuenta que cae un 20 % (o la regla de cada una). Un freno que salta es lo esperado, no un fallo.
- Revisiones con fecha: `python -m edge_lab calendario` (y la tabla del ROADMAP). Las próximas que importan: 23-01 la v13 y la
  v13 en Hyperliquid; 17-02 funding extremo, s005, s006 y s014 (el usuario decidió **seguir hasta el 17-02**).

**Dinero real (1-1-2027):** el usuario decidió una prueba de ejecución con 100 USDC en OKX Europe: cazar mechas y la micro v16
en X-Perps, 50 $ cada una, sin haber pasado las reglas de éxito (lo autoriza él con `EDGE_REAL_PRUEBA`). Cada bot usa como mucho el
50 % de la cuenta y tiene un tope de pérdida (12,5 $ y 8 $) que le hace dejar de abrir. Sus espejos en papel (`*_espejo`) tienen la
misma regla y capital: **comparar real y espejo es la pregunta de la prueba** (¿papel = real?). Diario de órdenes en
`externos/real_diario/` de edge-lab-backup. Se maneja con el mando (web, comando del VPS y Telegram); cada orden queda en el
diario («mando»): al comparar, partir los resultados por los cambios de regla. Saldo compartido (decisión del usuario 1-1-2027): los dos bots con todo el saldo (~105 $) y cupo 100 %; operan si hay saldo libre
en OKX. Al analizar: el contador «sin_saldo» dice cuántas veces uno se quedó sin hueco; los espejos no reproducen esa competencia. Topes de pérdida: 26 $ cazar mechas y 17 $ la micro. Cazar mechas real sin freno de 5 compras por hora (decisión del usuario). Qué es igual y qué no entre cada real y su espejo: `docs/papel_vs_real.md` (el usuario exige que papel = real en las decisiones;
`tests/test_papel_igual_real.py` lo comprueba). Todo en `docs/dinero_real_prueba.md`.

## 3. Lo que ya sabemos (no lo vuelvas a descubrir)

**Microtransacciones (la prioridad del usuario).**
- **Junio-julio explicado (28-12, §156-157):** casi toda la pérdida de la v16 es lo que queda aparcado al cortar (LITE en corto,
  que sigue subiendo hasta +45 %); en diciembre, seis aparcadas que tampoco se recuperan. Es el riesgo de aparcar, no un fallo del
  tramo. Un tope de aparcadas para toda la cuenta empata en contra de la fiabilidad (no va a papel).
- **Dirección tras un sacudón (28-12, §158-159):** con 4.607 sacudones del mercado, tras una bajada brusca el precio sigue cayendo
  (−5,2 % de media en 72 h, los 4 tramos; ojo, §165: la t de §158 contaba como independientes sacudones del mismo día y estaba inflada; lo que se repite es la mediana, −5 %) y tras una subida se desinfla (+4,5 % para el corto). Cerrar lo comprado tras una bajada
  brusca en la v16 es un seguro: arregla junio-julio (LAB) y cuesta ~1 $ en otros tramos (empate en contra de la fiabilidad). **En papel como v23** (sí del usuario, 29-12); el seguro barato con el modelo sale igual (§160) y es sólido con 4-7 % y 60-900 s (§164). Fuera de papel por decisión del usuario (29-12): la salida con límite que baja (§162) y la v21 con 10 pb (§163), porque empeoran la fiabilidad. Callar el seguro cuando cae todo el mercado (§167): no pasa la regla; a favor el 10-10-2025, en contra CP el 04-12-2026; decisión del usuario (29-12): la v23 se queda igual; repetir con ≥ 10 días nuevos de caída general.
- **v22 (28-12, §155):** la v16 con spread ≥ 0,10 % y su propio escáner. EMPATE en el verificador (gana en sep y on, pierde en dic;
  descansa en 24 golpes) → en papel desde el despliegue; revisión el 28-01 frente a la v16.
- **Lo vigente (28-12):** la v16 (la v13 aguantando hasta 7 días con stop al 40 %, tope de 1/3 por moneda) es la base más fiable
  del simulador: t por días 3,36 y 95 % de días ganadores en cuatro tramos, pero pierde en junio-julio (la bóveda, §147). En papel,
  junto a ella: **v17** (doble lote cuando Binance va por delante, §148), **v18** (no entra si el modelo ve venir un desplome en el
  próximo minuto, §149) y **v19** (no se pone delante con el VPIN rápido alto, §150). Las tres son empates; revisión el 28-01.
  Casi todo lo que pierde la v16 son 6 golpes en cuatro tramos: la pregunta abierta es cómo esquivarlos sin dejar de ganar.
- La operación normal gana (+0,10 a +0,11 % cada una). Lo que hunde todas las versiones es la **cola**: el ~2-4 % de las
  operaciones que acaban en stop (taker-stop, −5 a −11 %) explica entre el 65 % y el 94 % de lo perdido (§29, §97).
- **La palanca es la entrada, no la salida.** Con la misma entrada, esperar (v4) gana a cortar (v2, v3, v5, v6) (§97).
- La v13 (v10 + spread mínimo 12 pb + 2·σ de 60 s) ganaba en octubre-noviembre (§99), pero no se confirma en agosto-septiembre,
  y con más monedas o un spread más estrecho es peor (§103). Está en papel hasta el 23-01; manda ese examen.
- Filtro de golpes con 10 variables: no pasa, porque hay muy pocos golpes para aprender (unos 16 distintos). La única señal es el
  **desequilibrio del libro en 5 niveles** (§104), que se graba desde el 26-12 (`book5_1s`).
- Pausas más largas tras un golpe: no ayudan en general (solo en la v7, §107). La euforia de Coinbase o Corea casi nunca coincide
  con las monedas del escáner (0 de 13.011 operaciones, §108).
- Los reinicios cortan las operaciones abiertas y fueron la mayor parte de lo perdido en algunos días (§97). Por eso importan los
  atascos y los reinicios (sección 5).

**Sucesos y euforia.** El contado nuevo en Binance o Upbit mueve el precio (§39, s001). La euforia minorista que se deshace
(altas en Corea, subidón de la prima de Bithumb o Coinbase) da cortos de días (§63, §64, §73 y §75: s010, s011, s012 y s015).
Ojo: «lo que cae es lo que ha subido» explica buena parte (§85, §100), así que **toda idea nueva necesita un control**. Los
avisos de Upbit se cobran en 1-2 minutos y ahí somos los lentos (§56).

**Lo que no funciona con nuestros costes:** funding extremo como señal (§84), pares entre criptos (§48), estacionalidad
(§46), régimen de volatilidad como interruptor (§52), adelanto entre exchanges (§70), comprar la cola (§105), cestas de
cortos (§102), resultados de empresas (§106), LP que recoloca (§81). El mapa completo, con la puerta que abre cada fracaso,
está en `docs/investigador/MAPA.md`.

- **30-12: módulo real de micro escrito y apagado** (`edge_lab/mm_real.py`): la gemela `market_maker_v16_xp_real` decide con el
  mismo código que la v16_xp de papel; solo las órdenes y los llenados son de OKX. Primero en el modo de prueba de OKX Europe
  (EDGE_MM_REAL_MODE=demo). El dinero real necesita un sí del usuario y la v16_xp aprobada. No lo enciendas tú. Ensayo de la mecánica en DOGE: 10 de 10 bien (§184).

- **30-12, tarde: llenados a medias (§184).** La cuenta de prueba llena enteras las «solo maker»; un cierre a mercado de 1.000.000 DOGE llegó en
  718 trozos y el módulo los sumó exactos. Arreglados dos fallos del módulo real: `newSz` con el tamaño total y los cierres a mercado partidos
  por `maxMktSz`, con sus rechazos apuntados.
- **30-12, noche: escalar y el peligro (§186-§188, `docs/escalado.md`).** El lote de 30 $ cabe casi siempre en el libro de 5 niveles; 1.000 $ no
  cabe el 61 % del tiempo. Pero la v16 casi no cierra a mercado, así que el libro no la limita: **la limitan los llenados.** Con más capital, lo
  ganado se estanca (~50 $ desde 3.000 $ en jun-jul) y lo perdido crece (selección adversa). Escalar = más monedas, mercados y estrategias, no
  lotes más grandes (prueba en el VPS: `capital-v16-1`). Los bandazos se repiten (tras una hora de ≥ 11,5 %, otra el 42 %), pero pausar tras
  ellos solo quita ganadoras: las horas movidas son las que dan dinero a la v16. No lo vuelvas a proponer sin prever la dirección.
- **30-12: la v16 también en Kraken y en contado de OKX Europe** (decisión del usuario), en papel, revisión el 29-01. Archivadas las v10 de
  Kraken y de contado (paradas en −20 %; la de contado pagó 18 $ de comisiones de sus 20 $ de pérdida).

- **Apalancamiento (§212, 31-12):** el usuario lo pidió como vía a «mucho capital en 1-2 meses». Con nuestra ventaja no lo es: sin filtro,
  2× ya liquida en los desplomes de todo el mercado; con el filtro de calma aguanta ~3× (un año ×1,6-×3, 60 días +9-25 % de mediana).
  5× con todo el capital dobla en 60 días un 26-40 % de las veces pero se arruina en otros datos. No volver a probar rejillas de L sin filtro.

- **«Crecer a tope» (§213, 31-12):** el usuario pregunta si el problema son las micro o el mercado. Lo investigado: la bolsa no es más
  rápida (IBS da +10-25 %/año, Sharpe ~1); casi ningún particular vive del trading diario (Brasil: <1 %; Taiwán: ~20 % gana algo).
  Lo nuevo es **Lighter**: 0 % de comisión y acciones, índices y cripto en un sitio, sin restringir España. Las ideas muertas por
  costes se repiten con su spread. Desde el 01-01-2027 en papel en Lighter: `ibs_lt_*` (6 acciones y el VIX) y `cazar_mechas_lt` /
  `cazar_mechas_lt_apal` y la micro `market_maker_v16_lt` (comisión 0, latencia 0,41 s); revisión el 15-04-2027. El dinero real allí aún no tiene módulo ni la decisión del usuario. Copiar carteras de Hyperliquid y Polymarket siguen fuera (persistencia débil; bloqueado en España).

## 4. Cómo leer la auditoría (y revisarla, en la tanda de la mañana)

Las revisiones van a `research/auditoria_revisada.json` (INSTRUCCIONES.md §2.1). Mira las de días anteriores: los
hallazgos se repiten, así que reutiliza la nota y actualízala.

| Hallazgo típico | Cómo tratarlo |
|---|---|
| «X % de lo perdido viene de taker-stop» o «de duración 30 min-4 h» | **conocido**: es la cola de §97/§103/§104. Solo es nuevo si sale en una familia que no son las microtransacciones. |
| Pérdida grande de −9 a −11 % en una market_maker | **conocido** si es un stop durante un movimiento fuerte. Es nuevo si es mayor que el stop, si hay muchas en minutos en la misma moneda y versión, o si cae en la v13. |
| Pérdida grande en funding extremo, s005, s006 o s014 | **conocido** (decisión del usuario hasta el 17-02); cuéntala por días y por rachas de la misma moneda. |
| «Pierde en total pero gana con moneda u hora X» / «lo perdido se concentra en X» | **sin acción**: con tantas combinaciones siempre sale alguno por casualidad. Solo sirve si propones una regla fijada antes y la pruebas con datos que no hayas mirado. |
| Reinicios del laboratorio | Hasta el 25-12, cada mañana a las 06:10 los provocaban las actualizaciones de Ubuntu (arreglado). Un reinicio fuera de un despliegue es **a medir**: avisa. |
| Freno saltado o estrategia parada por su freno | **sin acción**: el freno está para eso. |
| «Pruebas múltiples: t … en … días; la probabilidad de que no sea suerte es del …» (desde el 28-12, `edge_lab/multitest.py`) | **importante para decidir**: la t sola no basta. Es informativo (decisión del usuario, 28-12: «prefiero que se empiece a tener en cuenta y medirlo»): no cambia las reglas del dinero real, pero al proponer algo para dinero real hay que decir su valor; «aguanta la corrección» es la primera señal seria. N son las pruebas de su familia (prudente: se queda corto). |
| Errores en 24 h | Lee el texto: si es el aviso de un freno, **sin acción**; si es una excepción del código, **a medir** y avísalo. |
| Cerebro a la sombra | **conocido**: evita la mayoría de las pérdidas grandes, pero también muchas ganadoras. Revisión del cerebro el 06-01. |
| «desfase»: revisión atrasada o idea desfasada | **Resuélvelo primero** (INSTRUCCIONES §2.1): hazla o mueve la fecha con el motivo, y pon el estado de la idea. Nunca lo marques como revisado sin arreglarlo. |
| Selección adversa (precio 60 s después) | Neutra hasta ahora (−2 pb, t −0,5). Muy negativa (t < −3) sería nueva: avisa. |

## 5. Salud del sistema: lo que ya pasó

- **Atascos del bucle** (`loop.blocks`): hubo ~4 % del tiempo parado, que cayó en el panel y en el recolector de memoria. El
  arreglo es del 25-12 (`gc.freeze`, panel por fases). El límite es 60 s por hora; más es un fallo, no mala suerte.
- **Reinicios a las 06:10**: eran las actualizaciones automáticas (needrestart). Arreglado el 25-12.
- Despliegues: nunca entre las 20:45 y las 23:10 UTC (night_hour, IBS, deriva nocturna).
- Binance y Bybit están bloqueados desde el contenedor de Claude, pero el VPS sí llega; sus archivos públicos se bajan con
  `research/externos.py`. Un límite del contenedor no es un límite del proyecto.

## 6. Qué es un buen trabajo

- **Sacar dinero, no informes.** Cada tanda tiene que acercarnos a algo que gane: una versión en papel, una variante del genoma
  o una revelación que cierre una puerta y abra otra.
- **Regla antes de mirar**, con un commit. **Control** siempre (las mismas monedas en días al azar, o subidas sin el suceso).
  Mitad reciente en positivo. Costes reales (13/26 pb en sucesos y comisiones maker y taker reales en microtransacciones).
- Pocos casos = indicio, nunca evidencia. Si no sabes algo, dilo: «a medir» es mejor que inventar.
- El usuario quiere **resultados y propuestas concretas**, con lo que tiene que hacer él al final.

- **28-12, decisiones del usuario:** fusión automática de los PR del investigador que solo tocan sus archivos (ver INSTRUCCIONES, paso 1); el agente del VPS despliega solo y corre la cola de investigación (CLAUDE.md, «Agente del VPS»); archivar las estrategias terminadas (`docs/ciclo_de_vida.md`).

- **29-12:** el escáner deja pasar 0,31 monedas por pasada (§168): elegir más o en otro orden no cambia nada. Umbral por moneda (10 pb a las que cumplen, §169) empata a favor de la fiabilidad → **v24 en papel**.
- **29-12, decisión del usuario:** la v10 en OKX Europe (v10_xp) se cierra antes de su revisión y se archiva (−20,1 %, parada por su freno el 27-12). Su escáner sigue para la grabadora; el relevo en las X-Perps se decide tras el examen de la v13 (23-01).
- **29-12, auditoría:** «Ganadoras» solo cuenta lo cerrado. La columna nueva «Abierto ahora» dice cuántas posiciones siguen abiertas y cuánto van, y el hallazgo «pérdida abierta» salta con ≤ −2 % de la cuenta (alta en micro; media en sucesos y funding, que aguantan días por diseño). Probado con la copia del 29-12: v16 de Hyperliquid −5,46 $ en INIT (−17,6 %), funding_extreme −6,69 $, s014 −5,52 $, s006 −2,40 $.

- **29-12, decisión del usuario:** el módulo de dinero real se ajustará al papel (frenos, tamaños, escalera), nunca el papel al real. Opera el mismo bot y el mismo código que en papel.
- **29-12:** la v16 en las X-Perps de OKX Europe en papel (market_maker_v16_xp, idea mm-v16-xperps), por decisión del usuario: es la única vía regulada desde España.
- **01-01-2027:** la v16_xp con hasta 6 monedas a la vez en papel (market_maker_v16_xp6, idea mm-xp-6-monedas, petición del usuario). En X-Perps pasan el filtro 4,1 monedas por pasada (en el simulador 0,31). Revisión el 31-01 frente a la v16_xp.
- **01-01-2027, noche:** la v23 (seguro contra desplomes) también en X-Perps (market_maker_v23_xp, idea mm-v23-xp, petición del usuario): en OKX global la v13-v23 llevaban desde las 10:29 sin monedas que cumplan la regla (≥ 12 pb y ≥ 5 M$/día; las que la alimentaban, AXIS, CRML, XDP, CYPH, AKE y APR, han bajado a 0,2-2 M$/día). Revisión el 29-01 frente a la v16_xp.
- **02-01-2027:** idea `mm-exposicion-btc` (petición del usuario, «puede ser muy importante»): la micro trata cada moneda aparte, pero las que siguen a BTC caen juntas (XPL 40 % de su movimiento, PENGU 24 %, LIT 15 %, VVV 7 %). Pendiente: medir en dic y on cuánto de lo perdido cae en caídas de BTC y, si es la mayor parte, probar un tope de exposición a BTC.
- **29-12, latencia medida (§177):** el precio llega en ~85-100 ms y una orden tarda ~85-110 ms en llegar al motor de OKX. Desde el 30-12 el papel de las micro lleva 0,11 s de ida (decisión del usuario: latencia sacada de datos reales). Los resultados en papel de antes y después no se comparan sin más.
- **29-12, documentación de OKX (§178):** en las X-Perps de OKX Europe el mejor precio es casi todo órdenes RPI ocultas (solo se cruzan con clientes de la app). El papel y el simulador no las ven: el papel de las X-Perps puede ser optimista hasta medirlo (idea mm-rpi-oculto). Herramientas para el dinero real: cancel-all-after, amend, expTime, modo de prueba.
- **30-12, cuenta de OKX Europe (§178):** nivel Lv1; X-Perps al 0,02/0,05 %; **la cuenta puede poner órdenes RPI en todas las X-Perps, al mismo 0,02 %** (vía para cruzarse solo con clientes de la app). Contado USDT/USDC real al 0,08/0,10 % (el papel usa 0,10/0,20 %).
- **30-12, soporte de OKX:** al mismo precio las órdenes normales van antes que las RPI: el papel de las X-Perps no es optimista por las RPI. Regla de separación de las RPI: 2 niveles orgánicos o 20 pb del mejor precio contrario. Oportunidad: órdenes RPI propias (solo flujo de la app).
- **30-12, a168 arreglado:** una pérdida ya no acorta la pausa de moneda del vigilante. Revisadas las 131 pausas: desde el 20-12 solo se saltó la a162 (INIT, v13 de Hyperliquid). No hace falta volver a mirarlo.
- **30-12, cerebro:** a petición del usuario, el cerebro pasa a mirar la v16: apunta cada entrada (vivo_v16) e idea `cerebro-v16-aparcadas` con su regla fijada. Las pruebas del 06-01 y del 14-01 siguen igual.
- **30-12, §181:** el cerebro sobre la v16 no pasa (historial). Las aparcadas de la v16 acaban casi todas en empate y no cuestan; lo caro son 2-3 stops por tramo. El cerebro tiene que apuntar a los golpes, y hacen falta más casos.
- **30-12, decisión del usuario:** `mm-tras-stop-40` B (no ir contra ≥ 30 % en 24 h) fuera de papel: solo quita ganancias. A, sin efecto.
- **30-12, cerebro replanteado** (`docs/cerebro_replanteo.md`): dejar de preguntar «¿esta operación sí o no?» y preguntar «¿qué moneda?» (escáner) y «¿qué hora es peligrosa?». Pendiente de que el usuario elija por dónde empezar.
- **30-12, §182:** el cerebro del escáner no pasa. Por debajo de 12 pb no hay dinero constante y están casi todas las horas desastrosas; el spread ya hace de cerebro. Para ganar más: más mercados con spreads anchos, o información de fuera del libro en vivo.
- **30-12, más mercados (§183):** solo exchanges legales en España (MiCA + MiFID): OKX Europe, Kraken, Bitstamp, Coinbase, Backpack EU, Nexo; Hyperliquid es descentralizado. Bitget, MEXC, BingX y Binance no. Kraken es el candidato (0,02/0,05 %).

- **31-12-2026, decisión del usuario:** las 7 de acciones tienen gemelas en papel con el filtro de nervios (`*_vol`, §200: solo compran con la volatilidad de 20 días sobre su mediana del año). Empate en la prueba que baja la caída; revisión el 31-12-2027.

- **31-12-2026, cazar mechas (§205-206):** compras a −3 % del minuto anterior en 20 perpetuos grandes y venta a 60 min. Confirmada en 2023-2026 sin tocar la regla (+1,06 % por llenado, t 3,85). Primera ventaja con % alto que escala. En monedas pequeñas pierde. Falta: datos del sitio donde se operaría y papel.

- **31-12-2026, cazar mechas en 2020-2022 (§209b):** la base (10 % a −3 %) gana +51/+193/+22 % en años nunca mirados (LUNA y FTX incluidos), caída −13 %. Cuanto más honda la mecha, más gana y más veces (−8 %: 80 % de aciertos, +7,6 %). La escalera gana más pero cae más (−23 %): empate.
- **31-12-2026:** el usuario pone en papel la escalera de mechas (`cazar_mechas_xp_escalera`). Cree que el mercado de 2025-26 (con IA) no es el de 2020-22: la referencia de cazar mechas es lo reciente (+4 a +26 % al año), no 2021.
- **31-12-2026, cazar mechas en X-Perps (§211, `docs/mechas_real.md`):** en X-Perps hay menos mechas que en OKX global y ganan la mitad (+0,51 % por compra, 46 casos). Capital mínimo para operarla en real: ~100 $. El módulo real no existe todavía.
- **31-12-2026, módulo real de cazar mechas:** `edge_lab/wick_real.py` (`cazar_mechas_xp_real`), apagado; usa el puente de las micro con la etiqueta «mh». Ensayo en la cuenta de prueba: `research/okx_ensayo_mechas.py`.

- **1-1-2027: la cuenta REAL de OKX Europe deja operar las 14 X-Perps probadas** (incluidas SUI, LINK, DOT, ARB, TRIA y XPL, que la de
  prueba rechaza con 51155 «normativa local»). Comprobado con órdenes que no podían llenarse (`research/okx_comprobar_real.py`). Los
  rechazos 51155 de la cuenta de prueba no dicen nada de la real: el papel sigue valiendo con todas sus monedas.

**Órdenes para el usuario en el VPS (01-01-2027):** el bot está en `/home/deploy/edge-lab` y el usuario entra como `ubuntu`. Toda orden
para el bot se le da así: `sudo -u deploy bash -lc 'cd ~/edge-lab && …'` (con `2>&1` si se espera un error). Un `cd ~/edge-lab` a secas
falla («No such file or directory»).

**Telegram (usuario, 1-1-2027):** los ensayos de órdenes de las IBS (💶/🇪🇺 «ensayo…», «BLOQUEADA» en ensayo) y funding extremo (🔥) ya no avisan
por Telegram; siguen en los eventos y en la web. La parada de emergencia y todo lo del dinero real sí avisan.

**Funding extremo (usuario, 1-1-2027):** sigue en papel hasta su revisión del 17-02 solo para juntar datos; ya no puede aprobar (su peor caída,
−25,3 %, pasa del −25 % fijado). No volver a preguntar si se cierra antes.

**Memoria de la cola (usuario, 1-1-2027):** cada trabajo puede pedir «mem» en MB en cola.json (por defecto 2500, como mucho 8000); entre todos
nunca pasan de la memoria del VPS menos 2 GB para el bot y el sistema (`MEM_RESERVE`), y corren con oom_score_adj 1000 (si faltara
memoria, se corta antes un trabajo que el bot). Condición del usuario: que no afecte al dinero real. Una simulación de un tramo (sep)
pasa de 2,5 GB: capital-v16-1 y comision-cero-1 se cortaron por eso (salida 143).

- **01-01-2027, bajar el riesgo de perderlo todo (petición del usuario, `docs/riesgo_ruina.md`):** la ruina viene de que la pérdida no tenga techo. Empresas de fondeo con cazar mechas: no viable (§218). Siete líneas abiertas en ese documento, en orden.

- **01-01-2027, inventario de datos (petición del usuario):** `docs/datos.md` dice qué datos hay y dónde; mirarlo antes de descargar nada y apuntar ahí lo nuevo.
- **01-01-2027, tarde (usuario: «que no se pierda»):** las líneas para no perderlo todo siguen vivas, con su estado en la tabla de `docs/riesgo_ruina.md`. Nuevas hoy: más capital en más monedas con lote según el volumen de cada una (`mm-capital-monedas`, en la cola) y `hermanas-sector`. Las opciones: la cuenta real no las tiene activadas; se están grabando los libros hasta el 15-01. Las simulaciones de la micro corren en la cola del VPS de una en una (4 GB cada una); el contenedor de Claude no sirve para ellas.

- **02-01-2027 · Flaquezas de la micro vistas en el real y tres gemelas en papel (decisión del usuario):** en ~19 h de dinero real, 92 % de
  operaciones ganadas (+2,50 $ cerrados), pero 5 compras abiertas a la vez (~90 $ de 100, −7,38 $) y 317 órdenes sin saldo. Tres gemelas de
  la v16_xp con UN cambio cada una: `market_maker_v16_xp_lado` (≤ 50 % del capital por lado), `_btc` (sin compras si BTC va ≤ −2 % en la
  hora) y `_propio` (cierra si la caída viene sobre todo de BTC). Reglas fijadas en sus ideas; vistazo 16-01 (sin concluir), revisión
  01-02. La medida de selección adversa por moneda y hora está en la cola (`seleccion-real-1`). El real no se toca hasta que decida el usuario.
- **02-01-2027 · Cómo entra la micro (petición del usuario, §231-§233):** cortar al minuto EMPATA (§232, gemela `_corte`). El
  desequilibrio del primer nivel del libro SÍ avisa de la entrada mala (§233: con nuestro lado casi vacío, −16 pb a 60 s frente a −0,3 pb),
  pero en $ es poco (~1 $); gemela `_libro`. Las pérdidas grandes vienen de lo que hace el mercado después (BTC), no de cómo se entra.
  La grabadora no guardaba las operaciones de las X-Perps: arreglado el 02-01. Idea nueva del usuario: `btc-caida-oportunidades`. Con velas de 1 h no pasa (§235); en minutos (§236, 2024-2026) las que caen de más que su beta rebotan frente al resto (pasa), pero comprarlas empata tras costes: en papel desde el 02-01 (`btc_caida_60` y `_240`, decisión del usuario). Binance tras su cierre en España: el precio en vivo y los archivos siguen llegando; los anuncios también (el usuario lo probó desde el VPS; Binance no anuncia listados desde el 19-12).
