# Capa adaptativa: que el sistema aprenda de lo que pasa en vivo

Documento de diseño (15-12-2026). Estado: **piezas A y B construidas y en papel** (`edge_lab/strategies/mm_adaptive.py`,
estrategia *Microtransacciones adaptativa*). Pieza C pendiente de datos.

## 1. El problema

Idea del usuario: una estrategia con reglas fijas acabará dejando de funcionar algún día o a alguna hora, y hoy la
única defensa es el freno de pérdidas (−20 %). Eso significa perder hasta el freno antes de reaccionar. El sistema
debería ir aprendiendo de las operaciones en vivo y decidir con lo que aprende, no con una regla estática.

Ejemplo real que lo motiva: Microtransacciones. La v2 pierde con un stop al 1 %. En la simulación con precios reales,
quitar el stop ajustado le da la vuelta (sección 10 de `research/mm2_diagnose.py`). Pero eso es casi un solo día y
una sola moneda (TRUTH). Con otra moneda u otro día puede no servir, y no sabemos de antemano cuándo pasará.

## 2. Lo que dice la investigación

### 2.1 Las ventajas cambian con el tiempo (por qué hace falta adaptarse)

La **hipótesis de los mercados adaptativos** de Andrew Lo sostiene que los mercados no son siempre eficientes, sino
competitivos y cambiantes. La rentabilidad de cada estrategia varía según el entorno y según quién esté operando. Las
que ganan se copian y su ventaja se erosiona. Un estudio de la Reserva Federal de St. Louis sobre reglas técnicas en
divisas encontró justo eso: las ventajas bajan con los años pero no desaparecen del todo.
([Lo, MIT](https://dspace.mit.edu/handle/1721.1/75362) ·
[Fed St. Louis](https://fraser.stlouisfed.org/docs/publications/frbsl_wp/2006-046.pdf))

**Consecuencia para nosotros:** tiene sentido no confiar en una regla para siempre. La propia teoría avisa de que
sirve para entender por qué una estrategia decae, no para predecir cuándo.

### 2.2 Elegir entre varias opciones que cambian: algoritmos de "bandido" no estacionarios

Es el problema clásico de elegir, una y otra vez, entre varias opciones cuya recompensa cambia con el tiempo. Las
soluciones estudiadas olvidan poco a poco el pasado:

- **Ventana deslizante** (SW-UCB): solo cuentan las últimas W observaciones.
  ([Garivier y Moulines](https://www.arxiv.org/abs/0805.3415))
- **Descuento** (Discounted UCB y Thompson Sampling con descuento): cada observación pesa menos cuanto más antigua
  es. ([Raj y Kalyani](https://arxiv.org/abs/1707.09727) · [Qi, Wang y Zhu](https://arxiv.org/abs/2305.10718))

Ambas tienen garantías teóricas cuando el entorno cambia de golpe o poco a poco. Su punto débil: hay que elegir cuánto
olvidar (el tamaño de la ventana o el descuento), y lo ideal depende de lo rápido que cambie el mercado, que no se
conoce.

**Matiz importante:** en el caso de microtransacciones no hace falta "explorar" a ciegas, como en un bandido. La v2,
la v3 y la v4 ya corren a la vez en papel con las mismas entradas, así que vemos el resultado de **todas** las
opciones en cada momento. Técnicamente es un problema de "predicción con expertos" (información completa), más
sencillo y con menos riesgo que un bandido.

### 2.3 Detectar que algo ha dejado de funcionar: detección de cambios

Las pruebas **CUSUM / Page-Hinkley** acumulan cuánto se desvía un resultado de lo esperado y dan la alarma cuando esa
suma pasa de un umbral. Se usan para vigilar si un modelo empeora. En trading, la dificultad conocida es distinguir un
bache pasajero de una pérdida real de la ventaja. Una heurística práctica es vigilar a la vez una ventana corta (~20
operaciones) y otra larga (100 o más): si solo salta la corta, probablemente es ruido; si saltan las dos, es un
cambio de verdad. Es una heurística de practicantes, no un resultado validado.
([detección de cambios](https://link.springer.com/content/pdf/10.1007/s10994-013-5433-9.pdf) ·
[aplicación a estrategias, MQL5](https://www.mql5.com/en/articles/25055))

### 2.4 Aprender cuándo SÍ entrar: meta-etiquetado

De Marcos López de Prado (*Advances in Financial Machine Learning*, cap. 3). Se separan dos decisiones:
- el **modelo primario** decide la operación (aquí: la estrategia de microtransacciones);
- un **modelo secundario** aprende, con el historial, si esa operación concreta acabará bien o mal, y decide si
  hacerla y con cuánto.

La etiqueta encaja con nuestras salidas: objetivo, stop o tiempo máximo (la "triple barrera"). El objetivo es acertar
más (menos stops) sin perder demasiadas operaciones buenas. Límites reconocidos: no arregla un modelo primario sin
ventaja, y funciona mejor cuando el primario es sencillo, como el nuestro.
([meta-labeling](https://en.wikipedia.org/wiki/Meta-Labeling) ·
[crítica en QuantConnect](https://www.quantconnect.com/forum/discussion/14706/why-meta-labeling-is-not-a-silver-bullet/))

### 2.5 Por qué saltan los stops en microtransacciones: selección adversa

- **Desequilibrio del flujo de órdenes (OFI):** a muy corto plazo, el precio se mueve sobre todo por la diferencia
  entre la presión compradora y la vendedora en el mejor precio. Es una medida directa de cuándo nos van a "pillar a
  contrapié". ([Cont, Kukanov y Stoikov](https://arxiv.org/abs/1011.6402))
- **VPIN, "toxicidad" del flujo:** mide el desequilibrio de volumen comprador/vendedor como aviso de riesgo para quien
  da liquidez. Está discutido: hay estudios que dudan de su capacidad de predicción. Lo usaríamos como una señal más,
  no como verdad. ([Easley, López de Prado y O'Hara](https://papers.ssrn.com/abstract=1695596) ·
  [crítica de Andersen y Bondarenko](https://repec.econ.au.dk/repec/creates/rp/13/rp13_43.pdf))
- **Avellaneda-Stoikov:** el modelo clásico de cómo un creador de mercado ajusta sus precios según el inventario que
  acumula. Es la base teórica de por qué no conviene acumular posición en una dirección.
  ([artículo original](https://math.nyu.edu/%7Eavellane/HighFrequencyTrading.pdf))
- **Aprendizaje por refuerzo** para creadores de mercado en cripto: hay trabajos, pero necesitan mucho más dato y son
  opacos. No es para esta fase.
  ([Sadighian](https://www.arxiv.org/abs/1911.08647) · [selección adversa con datos tick](https://arxiv.org/html/2306.17179v1))

**Lo que ya tenemos grabado sirve:** la grabadora guarda cada segundo el mejor precio con su tamaño a cada lado y el
volumen comprador y vendedor. Con eso se calculan el OFI del mejor nivel, el desequilibrio de volumen y la
volatilidad reciente.

### 2.6 No engañarse: validación

- **Validación hacia delante con purga:** el modelo se entrena con días pasados y se evalúa solo con días
  posteriores. Se deja un hueco (purga y embargo) para que ninguna operación de entrenamiento "vea" el periodo de
  prueba; aquí, como mínimo las 4 h que puede durar una operación de la v4.
  ([purged CV](https://en.wikipedia.org/wiki/Purged_cross-validation))
- **Sharpe "desinflado":** cuantas más variantes se prueban, más fácil es que la mejor parezca buena por casualidad.
  Hay que llevar la cuenta de cuántas se han probado y corregir por ello.
  ([Bailey y López de Prado](https://papers.ssrn.com/abstract=2460551))

## 3. Diseño propuesto

Tres piezas, de la más sencilla a la más ambiciosa. Todo empieza en papel, con su propia cuenta de 100 $ y reglas
fijadas antes de arrancar, igual que cualquier otra estrategia: **el aprendizaje también se pone a prueba.**

### Pieza A — Selector por moneda (fase 1, se puede construir ya)

Una estrategia nueva, **Microtransacciones adaptativa**, que en cada moneda opera con la versión (v2, v3 o v4) que
mejor va últimamente, o no opera.

- **De dónde aprende:** del resultado neto, después de comisiones, de cada operación de las versiones en papel en esa
  moneda, con descuento: el peso se reduce a la mitad cada N operaciones (vida media). Todas las versiones corren a la
  vez, así que la información es completa (apartado 2.2).
- **Cómo decide, a la contra:** no elige la versión con mejor media, sino la de mejor **cota inferior** (media menos
  su incertidumbre). Solo opera si esa cota es positiva. Con pocos datos la incertidumbre es grande y no opera: así se
  evita apostar por una racha de suerte.
- **"No operar" es una opción más.** Si ninguna versión tiene cota positiva en una moneda, esa moneda no se opera.
- **Parámetros fijados de antemano**, no ajustados viendo resultados: vida media de 50 operaciones, mínimo 30
  operaciones en esa moneda para decidir, y cota al 80 % de confianza.

### Pieza B — Freno inteligente (fase 1, junto con A)

Sustituye "perder hasta el −20 %" por "parar en cuanto deja de funcionar, moneda a moneda":

- **Page-Hinkley** sobre el resultado de cada operación real de la adaptativa, por moneda, con dos ventanas: corta (20
  operaciones) y larga (100). Si saltan las dos, esa moneda se pausa.
- **Vuelta automática:** la moneda vuelve cuando las versiones en papel, que siguen corriendo, muestran otra vez una
  cota inferior positiva. Así se reacciona a la recuperación sin arriesgar dinero.
- El freno del −20 % sigue existiendo como última línea, pero debería no llegar a usarse.
- **Parámetros fijados:** pérdida acumulada (CUSUM, tolerancia 0,05 % por operación) > 3 % en las últimas 20
  operaciones **y** > 5 % en las últimas 100; para volver, ≥ 20 operaciones en papel posteriores a la pausa con cota
  inferior positiva.

### Pieza C — Modelo que aprende cuándo entrar (fase 2, cuando haya 2-4 semanas de datos)

Meta-etiquetado (apartado 2.4) sobre las entradas de microtransacciones:

- **Etiqueta:** si la operación acabó en objetivo o empate (bien) o en stop o tiempo (mal).
- **Datos de entrada** en el momento de entrar, todos grabados ya: spread, desequilibrio de tamaños en el mejor
  precio, OFI de los últimos 10 y 60 s, volumen comprador frente a vendedor, volatilidad y movimiento de 1, 5 y 15
  min, funding, hora y volumen de la moneda.
- **Modelo sencillo y explicable:** primero regresión logística; si no basta, árboles potenciados pequeños. Corre en
  el VPS, gratis, en segundos. Nada de redes neuronales ni de API de pago.
- **Reentrenado cada noche** con validación hacia delante y purga de 4 h (apartado 2.6).
- **Uso:** solo se entra si la probabilidad de acabar bien cubre el coste esperado de las malas. Más adelante, el
  tamaño de la posición según la confianza.
- **Datos necesarios:** unas 2.000 entradas etiquetadas de varias monedas. Al ritmo actual, unas 2-4 semanas.

### Más adelante — lo mismo para todas las estrategias

El director ya decide qué estrategia recibe dinero real. Con la misma lógica que la pieza A (resultado reciente con
descuento y cota inferior) podría repartir el dinero entre estrategias aprobadas según cómo van últimamente, y no solo
según si un día cumplieron sus reglas.

## 4. Guardarraíles (para que aprender no sea otra forma de perder)

1. **Límites fijos:** el sistema elige entre opciones ya probadas (v2/v3/v4, no operar) y ajusta dentro de rangos
   cerrados. No inventa estrategias nuevas solo.
2. **Nunca decide con pocos datos:** mínimo de operaciones antes de actuar, y decisión por cota inferior, no por
   media.
3. **El aprendizaje se prueba en papel** con su cuenta y sus reglas de éxito, y solo pasa a dinero real con el
   director, como todo.
4. **Registro de todo lo probado,** para corregir por pruebas múltiples (Sharpe desinflado).
5. **Freno de última línea** intacto (−20 %) y stop de catástrofe en cada operación.
6. **Explicable:** el panel mostrará, por moneda, qué versión está usando, por qué, y si está en pausa.

## 5. Limitaciones honestas

- **Todo sistema adaptativo llega tarde:** aprende después del cambio, nunca antes. Reduce lo que se pierde cuando algo
  deja de funcionar, pero no lo evita del todo.
- **Puede dar bandazos** si olvida demasiado rápido: un par de malas operaciones no deberían cambiar la decisión. Por
  eso la vida media y el mínimo de operaciones.
- **La pieza A depende de que el papel se parezca a la realidad.** Si la simulación de las versiones es optimista, el
  selector elegirá con datos optimistas. Antes del dinero real se comprueba con órdenes reales mínimas, como en el
  resto.
- **Si ninguna versión tiene ventaja,** la adaptativa no inventa una: simplemente operará poco o nada. Ese también es
  un buen resultado, porque evita pérdidas.

## 6. Calendario propuesto

| Cuándo | Qué |
|---|---|
| Ya | Piezas A y B en papel (Microtransacciones adaptativa), con panel de por qué decide cada cosa |
| Ya | Datos para la pieza C: la grabadora ya guarda cada segundo precio, tamaños y volumen de las monedas que se operan; se reconstruyen las condiciones de entrada de cada operación |
| Ya (15-12) | Pieza C preparada: `research/mm_features.py` reconstruye las condiciones de entrada, las analiza una a una y valida hacia delante un modelo logístico. Se ejecuta cuando se quiera; con pocos datos da un indicio |
| ~2-4 semanas | Con ~2.000 operaciones: si el modelo mejora en todas las partes de prueba, a papel como filtro de entrada |
| ~14-01-2027 | Revisión conjunta: v2, v3, v4 y adaptativa |
| Después | Extender la lógica al director (reparto entre estrategias) |
