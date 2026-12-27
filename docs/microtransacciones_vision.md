# Microtransacciones: hacia dónde vamos (conversación con el usuario, 26-12-2026)

Este documento guarda **la forma de pensar** que acordamos el 26-12, no solo las tareas. Las tareas concretas están en
`research/ideas.json` y en la lista única del ROADMAP. Quien trabaje en las microtransacciones (Claude, el investigador, el
vigilante) lo lee antes de proponer o probar nada en esa familia.

## Por qué el usuario apuesta por las micro

- Lo que se gana sale de **ganancia por operación × número de operaciones × dinero que se mueve**. Las micro hacen cientos de
  operaciones al día, así que, si tienen una ventaja limpia, son lo que más rápido hace crecer poco capital. Para el usuario,
  son la vía con techo suficiente para llegar a un sueldo «o mucho más».
- La misma cuenta funciona al revés: sin ventaja, más volumen solo hace perder antes (v3 y v10 llegaron a su freno así). Las
  micro tampoco escalan sin límite (libros pequeños). Sirven para hacer crecer el capital; otras familias lo sostienen cuando
  ya es grande.
- **No se cierran.** Se busca la pieza que falta. Ninguna forma «asegura» ganar: se busca una ventaja pequeña y repetible, medida
  con datos que el modelo no ha visto.

## La idea central del usuario

> «la decisión de cierre de operación tanto ganando como perdiendo no sea a partir de valores estáticos sino que sea dinámico
> según el estado actual y anterior en N tiempo de la propia moneda en la que se opera»

1. **Cada moneda es única.** Tratarlas todas igual es perder: cada una tiene su forma de ganar o de perder. Se analiza el
   **flujo de la propia moneda** (quién compra y quién vende, el libro, cómo se mueve) para decidir cómo actuar en ella.
2. **Cada entrada se piensa, siempre.** Antes de cada operación se decide si entrar o no, con la probabilidad de que la moneda
   se desplome según cómo se la ha visto hasta ese momento. Haber ganado muchas veces seguidas en una moneda **no** da
   confianza para seguir entrando sin pensar. Si el riesgo es alto, esa moneda no opera, aunque otras sigan operando (o todas
   paradas, si ninguna lo merece): depende de cada moneda en ese momento.
3. **Nada de valores fijos para salir.** Ni objetivo fijo, ni stop fijo, ni tiempo fijo. Cada segundo tras entrar se decide
   seguir o cerrar con el estado de esa moneda **ahora y en los N minutos u horas anteriores**: si sigue empujando a favor, se
   deja correr; si todo apunta a que va a más en contra, se corta pronto; si esa moneda suele rebotar en ese estado, se aguanta.
4. **Análisis en vivo, 24/7.** No basta con «cómo fue los últimos días»: la IA que algún día opere con dinero real tiene que estar
   mirando cada moneda en directo antes de cada operación y ajustarse a lo que ve, como haría una persona muy experta a mano.
5. **Entrar donde se ven tramos de oportunidad.** No operar monedas al azar: entrar en las que muestran tramos con alta tasa de
   éxito, salir, analizar y volver a entrar donde se vuelva a ver.
6. **«Si la gente gana, sabe algo que aún no usamos».** No es solo velocidad. Lo que suele separar a quien gana: control del riesgo
   (operar pequeño, sobrevivir a las colas), selección (solo las situaciones que entiende) y leer el flujo. Hay que llegar ahí.

## Barreras fijas y decisiones dinámicas (usuario, 27-12)

El usuario insiste en que la solución definitiva es dinámica y la decide el cerebro, que es quien operará con dinero real. Lo
fijo (tope de 1/3 por moneda y stop de catástrofe del 40 % de la v16) es solo el cinturón de seguridad, para que un error del
cerebro no hunda la cuenta. Dentro de esas barreras, el cerebro decide con el estado de cada moneda: primero si una posición en
pérdida va a volver (`mm-cerebro-aparcado`); después, el tamaño y la entrada.

## Cinco piezas más (propuestas por Claude, aprobadas por el usuario el 26-12)

1. **Termómetro del mercado.** Además de cada moneda, se mira el conjunto: si cae BTC o hay golpes en varias monedas a la vez,
   no entra ninguna. Y no se acumulan operaciones en monedas que se mueven juntas.
2. **Tamaño según el riesgo.** No solo entrar o no: riesgo bajo, tamaño normal; medio, la mitad; alto, no entrar.
3. **Memoria que olvida.** Lo reciente de cada moneda pesa más que lo de hace un mes. Una moneda con pocos datos se compara con
   monedas parecidas hasta conocerla.
4. **Apuntar lo que no se hizo.** Cada entrada rechazada se sigue en sombra: si casi siempre habría ganado, la puerta es demasiado
   estricta.
5. **Freno por moneda cuando el sistema se equivoca con ella.** Si dice «poco riesgo» y pierde una y otra vez, esa moneda se aparta
   hasta que vuelva a acertar.

## Escalas de tiempo (precisión del usuario, 26-12)

El usuario cree que el nerviosismo de la moneda hay que mirarlo **por segundos**, no por horas. No se sabe: lo de las horas es lo
único medido hasta ahora (§97). Las pruebas miden **todas las escalas a la vez** (10 s, 60 s, 5 min, 1 h, 4 h, 24 h) y deciden los
datos. Indicio a favor: en §110, la volatilidad de 5 min redujo los golpes frente a la de 1 min.

## Lo que dicen los datos (para no engañarnos)

- **Aguantar no es magia (§136).** Con 1,27 M de caídas de todas las monedas, aguantar o salir da casi lo mismo. Y el cerebro, con solo
  las velas, no sabe cuáles vuelven. Hacen falta los datos de la grabadora y nuestras propias posiciones.

- **Paciencia con tope (§133-§135).** Cortar antes empeora siempre, también con un stop distinto para cada moneda. Los golpes suelen deshacerse
  en unos días: aguantar hasta 7 días (stop del 40 %) con un tope de 1/3 del capital por moneda gana en los tres tramos, diciembre incluido.
  Lo que sí ayuda es limitar el tamaño, no adivinar la entrada.

- **Diciembre (§132): la v14 pierde en el simulador (−5,31 $; la v13, −3,01 $).** Sin días de frenesí, los golpes se comen el goteo.
  Y el simulador puede ser optimista: el 24-25-12 dio +3,72 $ a la v13 y la real hizo −7,99 $ (`mm-sim-calibrar`).

- **La ganancia de la v14 depende de pocos días (§131).** En octubre-noviembre, el 70 % salió de AKE en un solo día de frenesí
  (spread ancho, llenado en 6 s). Las monedas buenas cambian cada mes: no sirve quedarse con las que ganaron; hay que reconocer el
  día en el momento (`mm-dias-frenesi`).

- **El problema está en la entrada y en las colas, no en el lado.** Largos y cortos pierden igual (§109). La pérdida viene de los
  «golpes»: unas pocas operaciones grandes en contra se comen cientos de pequeñas ganadoras (v10: 681 × +0,11 % frente a
  10 × −10,6 %).
- **Las salidas fijas dan todas lo mismo** (entre −0,06 % y +0,03 % por operación). Una salida que mire el estado de la moneda
  segundo a segundo **no se ha probado nunca**: es el hueco que abre la idea del usuario.
- **¿Se habrían recuperado los stops?** (26-12, `research/mm_stops_recuperan.py`, 61 pérdidas de más del 4 % en OKX): 41 de 61
  vuelven al precio de entrada en 7 días. Esperar a empatar (o salir a los 7 días) deja −4,8 % de media frente al −8,5 % del stop.
  El usuario acierta en eso. **Pero** por el camino hay caídas de −107 % (cortos en JELLYJELLY) y −88 % (O): sin tamaño pequeño
  y un stop de catástrofe lejano, eso es liquidación. Una tasa de acierto cercana al 100 % suele ser la señal de ese peligro.
- **Filtros de entrada probados hasta ahora:** ninguno pasa con reglas generales para todas las monedas (§97: 40 variables, AUC < 0,62; §104: solo 63 golpes en 3.659 entradas, demasiado pocos). Lo único con signo constante es **lo nerviosa que estaba la propia moneda** en las 1-24 h anteriores. Un filtro por moneda y en vivo no se ha probado.
- La única variable de libro con señal contra los golpes es el **desequilibrio en 5 niveles** (§104). Se graba en vivo desde el
  25-12.
- Lo que pasó en un periodo no siempre vale para otro (§104: el filtro de verano quitó AKE, la que ganaba en otoño). Por eso
  todo se prueba hacia delante.

## Cómo se prueba (sin excepciones)

- Regla fijada en `ideas.json` **antes** de simular. Aprender con un periodo (agosto-septiembre) y probar **una vez** con otro
  (octubre-noviembre).
- En cada decisión, solo datos **anteriores** a ese momento, igual que en vivo.
- Siempre un stop de catástrofe como red y tamaño acotado.
- Comparar contra la v13 tal como está. Si algo pasa, sale como **versión nueva** en papel; la v13 no se toca.

## Ideas abiertas de esta línea

| id | qué |
|---|---|
| `mm-salida-dinamica` (con las cinco piezas y todas las escalas) | La central: decidir **entrar** y **salir** según el estado de la moneda (agrupa las tres siguientes) |
| `mm-esperar-empate` | Aguantar hasta empatar con stop de catástrofe lejano |
| `mm-cortar-pronto` | Cerrar ya si los primeros 30-60 s van mal |
| `mm-moneda-propia` | Cada moneda como única, aprendiendo en vivo cómo rebota |
| `mm-tick-grande` | Monedas cuyo salto mínimo de precio obliga a un spread ancho |
| `mm-un-lado-libro` | Cotizar solo del lado que favorece el libro en 5 niveles |
| `mm-comision-equilibrio` | Con qué comisión pasarían a ganar, y qué volumen pide cada exchange |

## En papel

- **Ojo: la v14 usa valores fijos (24 h y 20 %).** No es el destino, es una base mejor. Lo dinámico se probó primero
  (§111-§113) y empeoró, porque con los datos de agosto a noviembre se ve cuánto se moverá la moneda pero no hacia dónde
  (52 %). El siguiente paso es la salida dinámica **encima de la v14**: cuando una operación va perdiendo, decidir con el estado
  de esa moneda si aguantar o cortar (`mm-v14-dinamica`), y repetirlo con el libro de 5 niveles grabado desde el 25-12.
- **v14 (`market_maker_v14`, 26-12):** la v13 aguantando hasta 24 h con stop de seguridad al 20 %: la idea del usuario de esperar a
  que se recupere (§115-§121). Revisión el 26-01-2027 con la regla `mm-v14-papel`.
