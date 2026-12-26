# El cerebro: un sistema que aprende antes de que pase y decide

Documento de diseño (16-12-2026). Estado: **fase 1 (memoria) construida el 16-12-2026**; el resto, pendiente (§12).
Es el núcleo del proyecto: aquí se decide cómo pasamos de reglas fijas a decisiones aprendidas.

Relacionado: `docs/capa_adaptativa.md` (piezas A y B ya en papel, pieza C preparada), `research/mm_regime.py`,
`research/mm_book.py`, `research/mm_features.py`, `research/news_study.py`.

---

## 1. Qué queremos (en palabras del usuario)

> «Lo que quiero es que se aprenda antes de que suceda, usando conocimiento previo adquirido para saber lo que puede
> pasar, y así mejoraremos mucho nuestras estrategias y sabremos cuál va a ser la ganadora. Las noticias las
> incluimos siguiendo la idea de un bot que sea el que aprende y toma decisiones.»

Traducido a requisitos:

1. **Anticiparse.** No reaccionar después de perder (pausas, frenos), sino reconocer antes de entrar, o mientras se está
   dentro, que una situación se parece a las que acabaron mal.
2. **Conocimiento previo.** Llegar al primer día sabiendo ya algo: aprender de todo el historial disponible, no solo de
   nuestras pocas operaciones.
3. **Varias fuentes.** Precio, libro de órdenes, operaciones, liquidaciones, noticias, calendario macro, estado del
   mercado en general.
4. **Decide el bot.** El sistema toma la decisión (entrar, no entrar, cuánto, cuándo salir) y la explica.
5. **Saber cuál gana.** Medir con honestidad qué combinación de estrategia y decisión gana de verdad, y poner el
   dinero ahí.

## 2. El problema concreto que lo motiva

Microtransacciones v4, a 16-12-2026: **67 operaciones, 64 ganadoras (+0,09 % de media) y 3 de −10 %**. Resultado: −6,9 %.
Una sola pérdida del 10 % se come unas 110 ganancias.

Las tres pérdidas grandes:

- **JELLYJELLY, en corto dos veces:** la moneda subió durante horas contra la posición.
- **O-USDT-SWAP, en largo** a 1,2034, a las 16:59 del 16-12. Fue justo después de una subida del +5 % en ~5 min, con
  velas de 1 min de 3-4 % de rango. Bajó un −8,8 % en 6 min, se recuperó casi del todo y volvió a caer hasta el stop
  de catástrofe.

Lo que ya sabemos con datos:

| Estudio | Resultado |
|---|---|
| Pausas tras pérdidas (`mm_cooldown.py`) | No ayudan: quitan operaciones buenas |
| Filtro de tendencia de horas (`mm_trend.py`) | Empeora |
| Estado del mercado con velas, 30 días (`mm_regime.py`, 53.500 entradas, 709 pérdidas grandes) | Ninguna variable de velas separa las pérdidas grandes; la regla elegida con el pasado falla en los 4 bloques siguientes |
| Stops ajustados (v5, v6, historial) | Peor que el stop de catástrofe |
| Libro de órdenes (pieza C, 24 h) | Indicios (`imb_l1`, `ret_300`) con muy pocos casos |

Dos conclusiones:

1. **Con solo las velas no se ve venir.** Si se puede anticipar, será con información que las velas no tienen: quién
   está empujando el libro, ráfagas de órdenes agresivas, liquidaciones en cadena, noticias y la relación entre lo que
   se mueve la moneda y lo poco que queremos ganar.
2. **En vivo las pérdidas grandes son 3 veces más frecuentes que en el historial** (4,5 % frente a 1-1,7 %). El
   historial daba por ejecutadas todas las órdenes. En la realidad nos ejecutan justo cuando alguien atraviesa
   nuestro precio con fuerza. A eso se le llama **selección adversa** y es el enemigo número uno de quien pone órdenes
   límite.

## 3. Lo que dice la investigación

### 3.1 IA agéntica (modelos de lenguaje que deciden): sí, pero no para cada operación

- Los sistemas de varios agentes que operan (TradingAgents y similares) publican backtests bonitos, pero una
  **reproducción independiente no superó a comprar y mantener** ([ACM](https://dl.acm.org/doi/10.1145/3800973.3801029)).
- **Problema grave del futuro ya visto.** Un modelo de lenguaje se entrena con internet y recuerda lo que pasó después
  de cada fecha de un backtest, aunque le pidas que no lo use. Cuando se controla, gran parte de la ventaja desaparece:
  un trabajo cita caídas del Sharpe del 51-62 % tras la fecha de entrenamiento
  ([Lookahead bias](https://arxiv.org/pdf/2512.23847), [encuesta](https://arxiv.org/pdf/2612.13003)).
- **Donde sí aportan los agentes es la investigación.** Agentes que proponen hipótesis, programan, prueban y
  aprenden de la prueba: R&D-Agent-Quant (Microsoft) y AlphaAgent (KDD 2025) generan y validan factores y reportan
  mejoras, aunque con backtests propios ([R&D-Agent-Q](https://arxiv.org/pdf/2505.15155),
  [AlphaAgent](https://arxiv.org/abs/2502.16789)). R&D-Agent-Q cuesta menos de 10 $ por cada 12 h de búsqueda.

**Consecuencia:** el modelo de lenguaje **no** decide cada operación (es lento, de pago y no se puede validar
honestamente). Sí puede ser **el investigador**: mira los resultados, formula hipótesis y propone cambios. Ese es
exactamente el papel que hacemos ahora tú y yo.

### 3.2 Meta-etiquetado: la estructura correcta para «filtrar las operaciones malas»

López de Prado propone separar dos decisiones:

- un **modelo primario** decide la dirección y genera oportunidades (nuestra estrategia de reglas);
- un **modelo secundario** aprende *cuándo hacer caso* al primario, y su probabilidad sirve para decidir si se entra y
  con cuánto.

Funciona mejor cuando el primario tiene **mucha cobertura**: encuentra casi todas las oportunidades buenas a cambio de
algunas malas. El secundario cambia algo de esa cobertura por precisión
([Wikipedia](https://en.wikipedia.org/wiki/Meta-Labeling),
[Hudson & Thames](https://hudsonthames.org/wp-content/uploads/2022/04/Does-Meta-Labeling-Add-to-Signal-Efficacy.pdf)).

Advertencias:

- **No es una bala de plata** ([QuantConnect](https://www.quantconnect.com/forum/discussion/14706/why-meta-labeling-is-not-a-silver-bullet/)).
- Solo aporta si el secundario recibe **información nueva** que el primario no usa: volatilidad, liquidez, hora,
  desacuerdo entre señales ([Interactive ML](https://interactiveml.org/blog/meta-labeling)).
- La evidencia publicada es sobre todo de ejemplos y blogs, no de grandes estudios independientes.

**Encaja de lleno con la v4:** gana el 95 % (mucha cobertura) y el problema son pocas operaciones malas y carísimas.

### 3.3 Selección adversa y flujo tóxico: lo que hacen los creadores de mercado profesionales

- A muy corto plazo, el precio lo mueve sobre todo el **desequilibrio del flujo de órdenes (OFI)**: explica un 65 % de
  los cambios de precio, frente a un 32 % el desequilibrio de operaciones, con una pendiente inversa a la profundidad
  del libro ([Cont, Kukanov y Stoikov](https://arxiv.org/pdf/1011.6402)).
- **Hay modelos supervisados que predicen la toxicidad de cada operación** (regresión logística, bosques, redes) con
  datos reales de divisas. Un único modelo con variables por cliente gana a un modelo por cliente
  ([Detecting Toxic Flow](https://arxiv.org/pdf/2312.05827)).
- **VPIN** (toxicidad medida en bloques de volumen) es discutido como disparador por sí solo. Se recomienda usarlo como
  indicador de régimen y dejar que señales más rápidas (desequilibrio de compradores y vendedores, saltos en el libro)
  decidan retirar órdenes ([circuit breaker](https://hackernoon.com/designing-a-market-maker-circuit-breaker-for-toxic-order-flow),
  [VPIN, implementación](https://quantmedia.io/paper-vpin-order-flow-toxicity.html),
  [toxic-flow-adaptive-mm](https://github.com/ATGBOOM/toxic-flow-adaptive-mm)).
- **En la teoría clásica (Avellaneda-Stoikov), el spread óptimo crece con la volatilidad.** Si la volatilidad es enorme
  frente al spread que se puede cobrar, lo racional es ampliar o no poner órdenes. Los precios de cripto con saltos
  violan las hipótesis del modelo básico
  ([guía Hummingbot](https://medium.com/hummingbot/a-comprehensive-guide-to-avellaneda-stoikovs-market-making-strategy-102d64bf5df6),
  [AMMs con saltos](https://arxiv.org/html/2405.03496v1), [To Quote, or not To Quote](https://arxiv.org/pdf/2508.16588)).

**Consecuencia:** la variable clave no es «hacia dónde va el precio», sino **«¿está a punto de atravesarnos alguien
con fuerza?»** y **«¿cuánto se mueve esto frente a lo que vamos a ganar?»**.

### 3.4 Bombeos y desplomes en altcoins: se detectan, pero en segundos

- El caso de O tiene la firma de un bombeo.
- Hay detectores con datos de operaciones y del libro que identifican un bombeo **a los 25 s de empezar** con un
  F1 del 94,5 %. Usan sobre todo las «ráfagas de órdenes» (rush orders)
  ([The Doge of Wall Street](https://arxiv.org/pdf/2105.00733)).
- Anticiparse un minuto es mucho más difícil: en un estudio con 43 casos, el acierto bajó del 56 % con 20 s de
  antelación al 19 % con 1 min ([Zúrich](https://arxiv.org/pdf/2412.18848)).

**Consecuencia:** no hace falta adivinar el bombeo. Basta con **no poner órdenes durante ni justo después de uno**, y
eso sí es detectable. Para ello hacen falta datos de cada segundo, que ya graba la grabadora.

### 3.5 Los mercados cambian: aprender sin parar y con olvido

- Los mercados no son estacionarios y los modelos se degradan con el tiempo
  ([Frontiers 2022](https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2022.950659/pdf)).
- Hay detectores de cambio como ADWIN o Page-Hinkley (ya usamos Page-Hinkley en la pieza B) y modelos que se
  reentrenan cuando se detecta el cambio. Pero no hay comparaciones rigurosas en trading entre reentrenar
  periódicamente y reentrenar al detectar un cambio ([RCARF](https://doi.org/10.3390/e21010025)).

**Consecuencia:** reentrenar cada noche, dando más peso a lo reciente, y vigilar en vivo si el modelo sigue bien
calibrado. Si deja de estarlo, se vuelve a lo prudente: no entrar.

### 3.6 Saber cuándo no saber: abstenerse

La predicción conformal da garantías estadísticas sobre la tasa de error y permite **abstenerse** cuando la
incertidumbre es alta. Ya se usa para el VaR con mercados no estacionarios
([VaR conformal](https://arxiv.org/html/2602.03903), [abstención selectiva](https://arxiv.org/pdf/2512.12844)).

Limitación: exige datos «intercambiables», cosa que en mercados no se cumple del todo. No hay pruebas con resultados
reales de trading.

**Consecuencia:** el cerebro tiene que poder decir «no lo sé» y, en ese caso, no entrar. Sirve como principio de
diseño, no como garantía.

### 3.7 Qué modelo usar

- En datos de tabla (filas de oportunidades con columnas de variables), los **árboles con *boosting*** (LightGBM y
  similares) siguen siendo lo más fiable en general. Son pequeños, rápidos y corren en el VPS
  ([Grinsztajn et al.](https://arxiv.org/pdf/2106.03253), [¿Cuándo ganan las redes?](https://arxiv.org/html/2305.02997v4)).
- Con muy pocos datos hay alternativas (TabPFN), pero los estudios generales mezclan filas y no respetan el tiempo.

**Consecuencia:** se empieza con regresión logística, que ya está hecha en la pieza C y sirve de referencia, y después
LightGBM con pocas variables, restricciones de sentido común y validación temporal.

### 3.8 No engañarnos al validar

- Validación cruzada con **purga y embargo**: se quitan los datos que se solapan en el tiempo entre entrenamiento y
  prueba.
- **CPCV:** muchos caminos de prueba en vez de uno.
- **Probabilidad de sobreajuste (PBO)** y **Sharpe deflactado**, que corrigen por el número de cosas probadas
  ([PBO](https://papers.ssrn.com/abstract=2326253), [purged CV](https://en.wikipedia.org/wiki/Purged_cross-validation),
  [QuantInsti](https://blog.quantinsti.com/cross-validation-embargo-purging-combinatorial/)).

### 3.9 Elegir entre estrategias que cambian: bandidos con olvido

Thompson con descuento y sus variantes con contexto se adaptan cuando cambia lo que rinde cada opción
([Discounted TS](https://arxiv.org/pdf/2305.10718), [Bandit Networks](https://arxiv.org/pdf/2410.04217),
[Flow-Corrected TS](https://arxiv.org/abs/2606.23933)). Es lo que ya hace la pieza A (por moneda). Para repartir entre
estrategias no hay estudios directos.

## 4. La idea: un cerebro con cuatro niveles de decisión

Cada nivel decide a una velocidad distinta. Los dos primeros son el corazón; los otros dos se apoyan en ellos.

| Nivel | Decide | Cada cuánto | Quién decide | Estado |
|---|---|---|---|---|
| **1. Entrada** | ¿Pongo esta orden? ¿Con cuánto? | Cada oportunidad (segundos) | Modelo pequeño entrenado (meta-etiquetado) | Nuevo |
| **2. Salida** | Estoy dentro: ¿aguanto o salgo ya? | Cada minuto con posición abierta | El mismo tipo de modelo, entrenado para predecir el riesgo de catástrofe | Nuevo |
| **3. Reparto** | Qué versión o estrategia usa cada moneda y cuánto dinero tiene cada estrategia | Horas o días | Bandido con olvido (pieza A) y director | Existe; se le dará contexto |
| **4. Investigación** | Qué probar, qué datos añadir, qué versión lanzar | Cada noche o semana | **Agente analista** (Claude en una tarea programada) que propone; **el usuario aprueba** | Nuevo |

```
                 datos de cada segundo: libro, operaciones, liquidaciones, funding
                 noticias, calendario macro, estado de BTC y del resto del mercado
                                         │
                                         ▼
                      ┌──────────── VARIABLES ────────────┐   ← el MISMO código en vivo y al entrenar
                      └───────────────┬───────────────────┘
          estrategia de reglas ──► oportunidad ──► [1. ENTRADA] ──► orden
          (primario: v4)                                    │
                                                            ▼
                                            posición ──► [2. SALIDA] ──► aguanta / cierra
                                                            │
                         todas las oportunidades, tomadas o no, con su resultado
                                                            ▼
                      MEMORIA (conjunto de datos) ──► reentreno cada noche ──► modelo nuevo
                                                            │                    (solo si pasa
                                                            ▼                     la validación)
                       [3. REPARTO] por moneda, versión y estrategia
                                                            │
                                                            ▼
               [4. AGENTE ANALISTA]: lee resultados, busca patrones, propone ──► el usuario aprueba
```

### 4.1 Nivel 1: la entrada (meta-etiquetado)

- **Primario:** la estrategia de reglas, que genera la oportunidad (al principio, las de la v4).
- **Pregunta al cerebro:** en situaciones como esta, ¿qué probabilidad hay de una pérdida grande? ¿Cuál es el
  resultado esperado?
- **Decisión** con números, no por intuición. Si se gana `g` (~0,09 %) cuando sale bien y se pierde `L` (~10 %)
  cuando sale muy mal, entrar compensa si:

  `p_grande × L  <  (1 − p_grande) × g`, es decir, `p_grande < g / (g + L)` ≈ **0,9 %**.

  Hoy la tasa en vivo es del 4,5 %. El cerebro tiene que encontrar el grupo de oportunidades (la mayoría) donde la
  probabilidad está por debajo de ~0,9 %, y saltarse el resto. Es exigente. Por eso también existe el nivel 2.
- **Tamaño:** con más confianza, más tamaño (dentro de los límites del lote). Con dudas, menos o nada.
- **Abstenerse:** si la situación no se parece a nada de lo aprendido (moneda nueva o variables fuera de rango), no se
  entra.

### 4.2 Nivel 2: la salida («saber cuándo parar»)

- Con la posición abierta, cada minuto: dado cómo está todo ahora, ¿qué probabilidad hay de llegar a la catástrofe
  antes que al objetivo?
- Si es alta, se sale ya: se acepta una pérdida pequeña para evitar la grande. En el caso de O, a las 17:30 se iba
  −1,9 % antes de caer hasta −10 %.
- **Diferencia con un stop ajustado**, que ya sabemos que empeora: el stop sale *siempre* que el precio va en contra.
  El nivel 2 solo sale cuando *las condiciones* (flujo, liquidaciones, velocidad del movimiento) se parecen a las de
  las catástrofes. Lo normal, que el precio vaya un poco en contra y vuelva, no lo dispara.

### 4.3 Nivel 3: el reparto

- La pieza A (elige versión por moneda con olvido) y el director (reparte el dinero entre estrategias) siguen, pero
  reciben contexto: cómo de peligroso está el mercado según el cerebro.
- **«Cuál va a ser la ganadora»** no se adivina. Se *mide*: cada combinación de estrategia y cerebro tiene su resultado
  validado hacia delante, y el dinero va a las que ganan en datos que no vieron. El cerebro aporta dos cosas: estima
  mejor qué está funcionando *ahora* y nos dice pronto si una estrategia ha dejado de funcionar.

### 4.4 Nivel 4: el agente analista (la parte agéntica)

- **Qué es:** una tarea programada de Claude Code en la nube, con el plan del usuario y sin pagar API. Cada noche o
  cada semana hace lo siguiente:
  1. clona el repositorio privado de copias de seguridad (registro, noticias y, desde la fase 1, la memoria del
     cerebro);
  2. ejecuta los informes y estudios;
  3. busca patrones en las pérdidas y en lo que el cerebro predijo mal;
  4. escribe un diario (`docs/analista/AAAA-MM-DD.md`) con hallazgos y propuestas: variables nuevas, versiones nuevas,
     cosas que ya no funcionan;
  5. avisa por Telegram de lo importante.
- **Qué no hace nunca:** desplegar, cambiar reglas fijadas u operar. Propone; **el usuario aprueba**, y entonces se
  construye.
- **Por qué no tiene el problema del futuro ya visto:** trabaja con nuestros datos en vivo, que son posteriores a su
  entrenamiento.
- **Etiquetar titulares:** también puede leer y etiquetar con más detalle los titulares del día (de qué tratan, a qué
  moneda afectan, si son buenos o malos). Esa etiqueta llega con un día de retraso: sirve para investigar y entrenar,
  no para decidir en vivo.

## 5. El conocimiento previo: de dónde aprende antes de operar

| Fuente | Qué aporta | Cuánto hay | Limitación |
|---|---|---|---|
| **Historial de velas de 1 min de OKX** (todas las monedas tipo escáner, 30-90 días) | El «camino» del precio: bombeos, desplomes, volatilidad frente al spread | Decenas de miles de entradas y cientos de pérdidas grandes | Optimista: da por ejecutadas todas las órdenes y no ve el libro |
| **Grabadora** (libro y operaciones de cada segundo; liquidaciones) | La selección adversa: quién empuja, ráfagas, liquidaciones en cadena | Crece cada día (monedas del escáner desde el 15-12) | Pocos días todavía; no está en la copia de seguridad |
| **Operaciones en papel** de todas las versiones | Lo que pasa de verdad con nuestras órdenes | 1-3 pérdidas grandes al día entre todas | Pocas: sirven para comprobar, no para aprender solas |
| **Noticias y calendario** | Contexto: datos macro, titulares de la moneda, listados y retiradas | Desde el 14-12 | Su peso crecerá con los meses |
| **Contexto del mercado** | Si BTC se desploma, todo cae; funding; liquidaciones en todo el mercado | Grabado | — |

**Cómo se combinan:**

1. Se **preentrena** con el historial, que aporta cantidad: aprende qué caminos de precio llevan a catástrofes.
2. Se **ajusta** con la grabadora, que aporta realismo: ejecución con selección adversa y señales del libro.
3. Se **comprueba** con las operaciones reales, la verdad final.

Cada fuente pesa según lo que se parece a la realidad, y lo reciente pesa más.

**Más adelante, para las estrategias diarias** (IBS, derivas nocturnas): ahí el conocimiento previo es enorme, con 20
años de datos diarios. El mismo cerebro puede filtrar sus operaciones con variables como la volatilidad del mercado,
el VIX o los datos macro de la semana.

## 6. Las variables (qué mira el cerebro)

Pocas al principio (15-25), cada una con una razón. Todas se calculan **solo con datos anteriores** al momento de
decidir.

| Grupo | Variables | Por qué |
|---|---|---|
| **Movimiento frente a lo que ganamos** | Rango y volatilidad de los últimos 1, 5 y 15 min divididos por el spread; tamaño de los saltos | El caso de O: arriesgar el 10 % para ganar el 0,13 % cuando se mueve un 3 % por minuto (Avellaneda-Stoikov) |
| **Quién empuja** | Desequilibrio del libro (`imb_l1`), OFI de 10/60 s, compras frente a ventas agresivas, ráfagas de órdenes, cambios de profundidad | Selección adversa (Cont-Kukanov-Stoikov, flujo tóxico) |
| **Bombeo o desplome en curso** | Movimiento de los últimos 1-15 min, volumen frente a lo normal, ráfagas | Detectores de bombeos |
| **Liquidaciones** | USDT liquidados en la moneda y en el mercado en los últimos 1-15 min, por lado | Las cascadas empujan el precio más de la cuenta |
| **Mercado general** | Movimiento de BTC en 5-60 min; cuántas monedas caen a la vez | Contagio |
| **Noticias y calendario** | Minutos hasta o desde un dato macro de impacto alto; titulares de la moneda en los últimos 30 min; anuncio de listado o retirada | Lo que no está en el precio todavía |
| **Historial de la moneda** | Pérdidas grandes recientes en esa moneda; tiempo en el escáner; funding | Algunas monedas son más peligrosas |
| **Contexto** | Hora, día; lado (compra o venta) frente a la dirección del movimiento | La hora cambia quién opera |

**Versión 2 de las fórmulas (26-12-2026):** `vol_300` (volatilidad de 5 min, la que más pesa en el detector de golpes de
RESULTS §111), `imb_l5` e `imb_l5_60` (desequilibrio de los 5 primeros niveles del libro, la única variable con efecto en
los golpes en §104; tabla `book5_1s`, grabada desde el 25-12) y `bday_month` / `bday_left` (día hábil del mes de la bolsa
de EE. UU., §79). Las 39 de la versión 1 no cambian. Las pruebas fijadas antes (06-01 y sombra 14-01) se hacen sin ellas.

**Principio clave:** el código que calcula las variables es **el mismo** en vivo y al entrenar. Si no, el modelo
aprende con unas variables y decide con otras ligeramente distintas, que es un error clásico y silencioso.

## 7. Cómo sabremos si funciona (reglas fijadas hoy, antes de mirar)

1. **Validación hacia delante por bloques de días**, con purga de 4 h (lo máximo que dura una operación) y embargo.
   Nunca se entrena con un día y se prueba con uno anterior.
2. **Criterio de éxito del nivel 1:** en los bloques que no vio, la política «v4 + cerebro» gana más por oportunidad
   que «v4 sola» **en todos los bloques o en todos menos uno, y en el total**, con al menos 4 bloques. Además tiene que
   evitar al menos la mitad de las pérdidas grandes sin quitar más del 40 % de las ganadoras.
3. **Criterio del nivel 2:** el mismo, comparado con aguantar como la v4.
4. **Calibración:** cuando el cerebro dice «2 % de riesgo», tiene que pasar más o menos un 2 % de las veces. Se mide
   en vivo cada día.
5. **Contar todo lo probado:** cada variante se apunta (como en `robust_paper.py`) y se corrige por el número de
   pruebas (Sharpe deflactado, PBO). Si probamos 50 cosas, alguna saldrá bien por azar.
6. **Primero a la sombra.** El cerebro predice en todas las oportunidades de la v4 sin cambiar nada, y se mide si
   acierta. Solo cuando lo hace, pasa a decidir en papel como estrategia propia, en paralelo a las demás.
7. **Criterio de abandono:** si tras ~4 semanas de sombra la política con cerebro no gana a la v4 sola hacia delante,
   lo concluimos: las pérdidas grandes de Microtransacciones no se pueden anticipar con lo que vemos. Entonces se deja
   de invertir tiempo ahí. El cerebro se reutiliza para otras estrategias, porque el sistema no depende de una
   estrategia concreta.

## 8. Lo que NO puede prometer (para no engañarnos)

- **No adivinará todo.** Un desplome sin ninguna señal previa (un hackeo que aún nadie ha publicado o una ballena que
  vende de golpe) seguirá pasando. El objetivo es inclinar las probabilidades, no eliminar el riesgo.
- **Con pocos casos aprende poco.** Las pérdidas grandes son raras. Por eso el historial es imprescindible, y por eso
  las primeras semanas son de sombra.
- **Puede aprender ruido.** Por eso hay pocas variables, cada una con una razón, validación estricta y conteo de lo
  probado.
- **El mercado cambia.** Lo que aprende hoy puede dejar de valer: se reentrena cada noche y se vigila la calibración.
- **Microtransacciones puede no tener arreglo.** Si la selección adversa se come el margen hagamos lo que hagamos,
  el cerebro nos lo dirá pronto, y eso también es un resultado valioso.

## 9. Restricciones técnicas

- **Ligero:** el modelo pesa unos KB o MB y responde en microsegundos. El entrenamiento corre de noche en el VPS con
  baja prioridad y un tope de memoria (< 400 MB en total). Si no cabe, se entrena en otro sitio con la memoria que va
  en la copia de seguridad.
- **Gratis:** sin API de pago. El analista usa el plan del usuario mediante una tarea programada de Claude Code.
- **Seguro:** el cerebro empieza en sombra, luego pasa a papel, y solo llegaría a dinero real con las reglas del README.
  El analista nunca despliega ni opera.
- **Trazable:** cada decisión queda registrada con sus variables, la predicción, la versión del modelo y el resultado.
  Así se puede explicar por qué entró o no entró.

## 10. Plan por fases

| Fase | Qué se construye | Resultado | Depende de |
|---|---|---|---|
| **0. Diseño** | Este documento | Reglas fijadas antes de mirar | — |
| **1. Memoria** | (a) Variables con un único código para vivo y entrenamiento (`edge_lab/brain/features.py`). (b) Registro de **todas** las oportunidades de la v4 en vivo, tomadas o no, con variables y resultado. (c) Constructor del historial de velas (subconjunto de variables) y de la grabadora. (d) Exportación diaria compacta a la copia de seguridad | Conjunto de datos único y creciente | Nada: se puede empezar ya |
| **2. Aprender** | Entrenamiento (logística como referencia y LightGBM) con validación por bloques, purga y embargo; informe con los criterios de la sección 7; modelo versionado | Saber si hay algo que aprender | Fase 1 y el historial |
| **3. Sombra** | El cerebro predice en vivo en cada oportunidad sin decidir; calibración diaria en el panel y en el resumen | Comprobar en vivo, sin riesgo | Fase 2 |
| **4. Papel** | Estrategia «Microtransacciones con cerebro» (v4 + niveles 1 y 2) en paralelo a las demás | Resultado real en papel | Fase 3 superada |
| **5. Analista** | Tarea programada nocturna o semanal: diario, propuestas y aviso por Telegram | Investigación continua | Fase 1 (memoria en la copia de seguridad) |
| **6. Generalizar** | Cerebro para las estrategias diarias (20 años de datos) y contexto para el director | El cerebro en todo el laboratorio | Fases 2-4 |

**Orden propuesto:** 1 → 2 (con el historial ya se puede entrenar algo) → 3 → 5 → 4 → 6.

El analista (fase 5) va antes que el papel (fase 4) porque necesita poco y ayuda a interpretar la sombra.

## 11. Decisiones abiertas (para el usuario)

1. ¿Empezamos por Microtransacciones, que da muchas operaciones y aprende rápido, o por todo a la vez? Propuesta:
   Microtransacciones, porque es donde el problema es más claro y los datos llegan más rápido.
2. ¿El agente analista escribe en el repositorio principal (diario y propuestas) o solo manda un resumen por
   Telegram? Propuesta: las dos cosas. Escribe en `docs/analista/` en una rama, y el usuario decide qué se incorpora.
3. ¿Ampliamos la copia de seguridad para incluir la memoria del cerebro (comprimida, unos MB al día)? Es necesario para
   el analista. Propuesta: sí.


## 12. Estado de la construcción

### Fase 1, memoria (hecha el 16-12-2026)

Decisiones abiertas de la §11: el usuario eligió empezar; se aplican las propuestas (Microtransacciones primero;
analista en una rama y con resumen por Telegram; la memoria en vivo va a la copia de seguridad).

| Pieza | Dónde | Qué hace |
|---|---|---|
| Variables | `edge_lab/brain/features.py` | 39 variables en 4 familias (velas, libro y operaciones, contexto, derivadas). Funciones puras, con el mismo código en vivo, grabadora e historial. `VERSION` se guarda con cada fila |
| Resultado | `edge_lab/brain/label.py` | Reglas de la v4 con la grabadora (solo se ejecuta si alguien atraviesa el precio) y con velas (optimista) |
| Memoria | `edge_lab/brain/memory.py` | `data/brain/memory.sqlite`: una fila por oportunidad con variables y resultado. El contexto (macro, noticias, anuncios y nuestras pérdidas) se lee igual en vivo y en investigación |
| En vivo | `edge_lab/brain/engine.py` | Recibe de la grabadora cada fila en cuanto se forma y guarda la última hora de las monedas del escáner y de BTC. Cada 60 s apunta compra y venta en las monedas elegidas (`vivo_muestra`) y, en cada entrada real de la v4, lo que se veía (`vivo_v4`). No decide nada |
| Etiquetar | `python -m edge_lab cerebro etiquetar` | Pone el resultado cuando ya ha pasado (muestras: con la grabadora; entradas reales: con el registro). Lo lanza la copia nocturna antes de copiar |
| Copia | `backup.py` | Lo apuntado en vivo, un CSV comprimido por día en `brain/` del repositorio de copias (lo necesitará el analista) |
| Reconstruir | `research/brain_build.py grabadora|historial` | Llena la memoria con la grabadora (todas las variables) y con 30 días de velas de OKX (solo velas y contexto) |
| Estado | `python -m edge_lab cerebro` | Cuántas oportunidades hay por fuente, con resultado, ejecutadas, MAL y grandes |

Comprobaciones con tests:
- Lo que calcula el motor en vivo, fila a fila, es **idéntico** a lo que se calcula desde los archivos de la
  grabadora.
- Cambiar lo que pasa después de t1 no cambia ninguna variable (sin mirar al futuro).
- El constructor de la grabadora da lo mismo que habría visto el motor en ese segundo.

Prueba real en local (16-12): con datos de OKX por REST apunta oportunidades con todas las variables. Las de velas se
rellenan a los 16 min de tener la moneda.

Historial en local (3 monedas, 30 días): 9.544 oportunidades, 166 pérdidas grandes (1,7 %, como `mm_regime.py`).

Límites conocidos:
- Las velas que se construyen desde la grabadora usan el precio medio y los máximos y mínimos de las operaciones; las
  del historial son de precio de operación.
- En el historial no hay spread real (se supone 0,14 %).
- Las noticias y el calendario solo existen desde el 14-12: antes, esas variables quedan vacías, no a cero.

### Fase 2, aprender (primer intento el 16-12-2026, con el historial)

| Pieza | Dónde | Qué hace |
|---|---|---|
| Modelos | `edge_lab/brain/model.py` | Logística (solo numpy) y LightGBM (opcional, parámetros fijos). Umbral `g/(g+L)` medido en el entrenamiento; se guardan en JSON |
| Validación | `research/brain_train.py [--fuente historial]` | Bloques de 5 días hacia delante, cada uno entrenado solo con lo anterior y con purga de 4 h; aplica los criterios de la §7 y guarda el modelo en `data/brain/models/` marcado válido o no |

Resultado con el historial local (9 monedas, 30 días, 54.538 oportunidades, 1.334 pérdidas grandes; 4 bloques de prueba):

| Modelo | Bloques ganados | Total con cerebro / v4 sola | Evita grandes | Quita ganadoras | AUC | Veredicto |
|---|---|---|---|---|---|---|
| Logística | — | — | — | — | ~0,5 | ❌ |
| LightGBM | 4/4 | −4,43 / −16,51 | 76 % | 73 % (límite 40 %) | 0,50-0,57 | ❌ |

En el VPS (16-12, 10 monedas, 57.666 oportunidades, 1.399 grandes), lo mismo: logística 4/4 bloques, −1,10 frente a
−17,83, evita el 96 % y quita el 95 %; LightGBM 4/4, −2,07, evita el 84 % y quita el 80 %; AUC 0,49-0,58. Los dos
❌. Prueba sencilla: si evita casi el mismo porcentaje de pérdidas grandes que de ganadoras, se comporta como no entrar
al azar.

Lectura: **con velas solas no se ven venir las pérdidas grandes.** El modelo apenas separa (AUC ≈ 0,5; la
calibración es casi plana: lo que más riesgo predice pasa un 2,8 % frente a un 1,8 % de lo que menos). «Gana» porque
deja de entrar en ~3 de cada 4 ocasiones y el historial es negativo incluso para la v4 sola, no porque acierte. Coincide
con `mm_regime.py`. Lo que falta es lo que las velas no tienen: libro de órdenes, flujo y liquidaciones (grabadora) y la
selección adversa real (en vivo). No se ha cambiado ninguna regla ni ningún parámetro a la vista de esto.

### Fase 3, a la sombra (preparada el 16-12-2026)

| Pieza | Dónde | Qué hace |
|---|---|---|
| Sombra | `edge_lab/brain/shadow.py` | Carga el último modelo de cada tipo de `data/brain/models/` (revisa cada 10 min) y añade a cada oportunidad en vivo su probabilidad de pérdida grande, el umbral y el modelo usado (`_p_`, `_thr_`, `_m_`). No cambia ninguna decisión |
| Medir | `python -m edge_lab cerebro sombra` | Con lo ya etiquetado: por semana, «v4 sola» frente a «v4 + cerebro», pérdidas grandes evitadas, ganadoras perdidas, AUC y calibración |
| Resumen | Telegram | Línea 🧠 con los últimos 7 días que ya tienen resultado |

**Regla fijada el 16-12-2026, antes de tener ningún dato de sombra** (la de la §7 llevada a semanas): con ≥ 4
semanas completas, la política con cerebro gana a la v4 sola en todas las semanas o en todas menos una, y en el
total; evita ≥ 50 % de las pérdidas grandes y quita ≤ 40 % de las ganadoras. Se juzga cada tipo de modelo (logística,
LightGBM) como proceso: cuenta toda la sombra de ese tipo aunque el modelo se reentrene por el camino (cada
predicción se hizo antes de saber el resultado, con el modelo que había entonces). Cuentan las entradas reales de la
v4 (`vivo_v4`) y las muestras (`vivo_muestra`, con la regla de la v4 simulada con la grabadora); el informe las
separa. Revisión: 14-01-2027. Si no pasa, se aplica la §7.7.

Los primeros días opina con los modelos del historial, que ya sabemos que no separan: sirven de referencia. Al
reentrenar con la grabadora (22-12), la sombra pasa sola al modelo nuevo.

**Siguiente:** el 22-12, `research/brain_build.py grabadora --cada 60` y `research/brain_train.py --fuente grabadora`
(misma regla, mismos modelos). Mientras, el motor en vivo sigue apuntando y la fase 3 (sombra) puede prepararse.
