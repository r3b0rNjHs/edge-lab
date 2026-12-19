# Mapa de territorios

El objetivo no es arreglar las estrategias que ya tenemos, sino **encontrar la táctica ganadora**, venga de donde venga.
Este mapa lo mantienen el investigador y Claude: qué terrenos hay, cuáles se han pisado y qué ha revelado cada fracaso.
**Solo se añade**: un territorio descartado se queda con su motivo, por si un dato nuevo lo reabre.

Límites que no cambian: 100 € para empezar, un VPS pequeño, datos públicos o gratuitos, claves sin permiso de retiro,
nada de matched betting, sin API de Claude de pago.

## Revelaciones (lo que nos han enseñado los fracasos y qué puerta abren)

| Fecha | Revelación | Puerta que abre |
|---|---|---|
| 19-12 (tarde) | **Corea pesa cada vez más.** El aviso de «moneda de riesgo» de Upbit no movía el precio fuera de Corea hasta 2025 y en 2026 sí: corto 24 h +4,95 % neto en la mitad 2 (n=37, t 3,0) frente a −3,08 % en la 1 (n=35) (§53). Es la misma fuerza que las altas de §39, el dinero minorista coreano, ahora hacia fuera; pero un cambio de signo entre mitades no es todavía una ventaja. | Prueba hacia delante del corto tras la etiqueta de riesgo (`upbit-riesgo-papel`) y la etiqueta como filtro de largos. Bithumb, el otro exchange coreano, publica su lista de mercados con etiqueta de riesgo en una API pública (`bithumb-altas`). |
| 19-12 | **En cripto la tendencia es de días tranquilos, no de días nerviosos.** Con la volatilidad de BTC como régimen (§52), seguir la tendencia de 7 días en días nerviosos da ≈ 0 en bruto y en días tranquilos +10 a +24 pb/día en la cesta de §48; ir en contra en calma pierde. Pero en una cesta nueva la ventaja de la calma no aguanta (t 1,4 y la explican 10 días). El régimen no da el signo: en nervioso el precio da bandazos sin dirección. | El régimen sirve para el **tamaño**, no para elegir táctica: lo que ya hace la tendencia en papel (control de volatilidad). Medirlo hacia delante: papel de la tendencia separado por régimen. Y otra confirmación de §37: con costes de minorista, los cambios de signo no se adivinan con un indicador simple. |
| 18-12 (tarde) | **La correlación no es un ancla.** En 276 pares de criptos (2021-2026, >30.000 operaciones por mitad), cuando el diferencial se separa 2 desviaciones lo normal es que siga separándose: la reversión pierde **antes de costes** todos los años (−33 y −19 pb en las dos mitades) y los 10 mejores pares de diseño pierden en validación (§48). Una separación entre criptos suele ser una noticia de una de ellas, no ruido. | Pares solo con un **ancla mecánica** (token de staking frente a su base, envueltos, índice frente a componentes): `pares-con-ancla`. Y una pista para sucesos: la moneda que se separa de su grupo quizá tenga una noticia que aún no vemos. |
| 18-12 | **El calendario también caduca.** En 288 ventanas horarias por mercado (BTC, ETH, cesta de 8; 2020-2026) ninguna gana neta en las dos mitades (§46). La única deriva estable, largo de 21 a 23 h UTC (cierre de EE. UU.), da +6 a +9 pb en bruto, menos que los 13 pb de costes, y en el último año ha desaparecido (+1 pb). | La hora no es una señal propia; como mucho, el **momento de ejecutar** otra estrategia (evitar comprar a las 14 h UTC). Y otra confirmación de la regla de §33: lo que sale en los artículos deja de funcionar; buscar lo que pocos miran. |
| 17-12 | En microtransacciones **somos la parte desinformada**: los stops pierden más de lo que ganan los cierres maker en todas las versiones. El spread ancho de las monedas pequeñas no es dinero gratis: es lo que cobra el mercado por el riesgo de que te llene alguien que sabe más (§29). | Dejar de ser la presa: **seguir** a la parte informada en vez de ofrecerle liquidez. |
| 17-12 | Las velas de 1 min no anticipan nada (AUC ≈ 0,5 en tres pruebas), pero una **ráfaga de operaciones** en los 10 s previos sí lo hace (rush_10, AUC 0,60-0,69 en las dos mitades, §30 y mirada temprana del libro). La información está en el flujo de segundos, no en el precio de minutos. | Estrategias de **flujo**: entrar a favor tras una ráfaga (taker), o cotizar solo del lado contrario a la ráfaga. |
| 17-12 | **El contado de Binance y Upbit sí mueve el precio.** Largo 1 h tras el aviso: +3,3 % y +1,0 % en las dos mitades (§39); Bybit y OKX no. Es el mejor indicio hasta hoy y no ha caducado en 2026 (+1,7 %). | No es «un listado cualquiera», es **dinero minorista nuevo** en los exchanges donde está. Seguir por ahí: Coinbase, Bithumb, Robinhood; la hora exacta del aviso (cuanto antes se vea, más se gana); y dónde se puede operar (Hyperliquid). |
| 17-12 | **Un perpetuo más no es noticia.** Con 362 listados de Binance y Bybit (§38), cuando Bybit lista el perpetuo de una moneda que ya se negocia en Binance, el precio no se mueve. Solo el contado (n=36) apunta algo. | Separar «qué se lista» de «dónde»: lo que trae dinero nuevo es el contado en un exchange con muchos minoristas (Coinbase, Upbit, Binance). Juntar casos de contado de varios exchanges (`listado-contado-grande`). |
| 17-12 | **El flujo de horas cambia de signo con el régimen.** Momento o reversión en tramos de 6 h: en bruto ±5-15 pb, por debajo de los 20 pb de costes, y lo que gana en un trimestre pierde en el siguiente (§37). Tras las peores caídas, el mercado no sigue cayendo. | El flujo a corto plazo no sirve como señal propia con costes de minorista. Puede servir como **filtro dentro de otra estrategia** (no entrar en un suceso si el régimen va en contra) o con órdenes límite. Y para evitar caídas, salirse después no sirve: el riesgo se gestiona con tamaño y stops, no adivinando. |
| 17-12 | **En los desbloqueos manda la cola, no el tipo.** Inversores y equipo no pesan más que el resto (§35); en todos los grupos la mediana reciente es +3 a +5 % y unas pocas subidas fuertes se comen la media. | Gestionar la cola: stop de catástrofe en la pata corta o tamaño según la volatilidad, probado hacia delante (`desbloqueos-stop`). Y una regla general: **cuando la mediana es buena y la media no, el trabajo está en cortar las pérdidas extremas, no en buscar mejores entradas.** |
| 17-12 | **Los desbloqueos sí mueven el precio, y antes del día.** Vender 7 días antes de un cliff ≥ 1 % (cubierto con BTC) gana +5 % hasta 2025 y +0,75 % en el último año (§34); frente a días al azar de las mismas monedas añade +0,9 a +3,7 pp. Cuanto antes se entra, mejor. | Es un suceso **programado**: se puede preparar con días de antelación y no exige velocidad. Puertas: prueba hacia delante en papel; filtrar por tipo de desbloqueo (inversores y equipo frente a ecosistema) y por tamaño frente a lo que circula; cortar las colas con un stop de catástrofe. |
| 17-12 | **Las ventajas de sucesos públicos caducan.** Comprar tras un listado de Binance ganaba +5 % a 1 h hasta 2025 y pierde en 2026 (§33): cuando todos lo saben, el precio reacciona antes de que lleguemos. | Buscar sucesos que **pocos miran** o que llegan **despacio** (exchanges menores, Upbit/Coinbase, desbloqueos programados, funding extremo), comprobar siempre la mitad más reciente por separado, y probar el **lado contrario**: la devolución tras el pico (en 2026 4 h pierde −2,8 % el largo) |
| 17-12 | **El terreno de los segundos es de los rápidos.** Seguir las ráfagas como taker pierde −10 a −18 pb en las 24 configuraciones (§31): llegamos 1 s tarde y los costes de minorista (≥ 10 pb + spread) no los cubre nada en esos segundos. Como maker perdemos porque el precio se mueve en el mismo segundo que nos llena. | Buscar ventaja donde el movimiento esperado es mucho mayor que los costes: **horas o días, sucesos** (anuncios, listados, desbloqueos, funding extremo) y mercados lentos. Las microtransacciones solo tendrían sentido si el cerebro evita las entradas tóxicas (06-01). |
| 15-12 | Las estrategias diarias clásicas (IBS, RSI(2), deriva nocturna) aguantan en datos largos de índices, pero dan pocas operaciones al año. | Más mercados con la misma lógica (Hyperliquid tiene acciones e índices 24/7) antes que más reglas. |

## Territorios

Estado: ⬜ sin explorar · 🔍 explorando · 📄 en papel · ❌ descartado (motivo en `research/ideas.json`).

| Territorio | Estado | Idea de entrada | Datos que hacen falta |
|---|---|---|---|
| Provisión de liquidez (microtransacciones) | 📄 | v2-v10 en papel; pierden por selección adversa | grabadora |
| **Seguir el flujo informado** (ráfagas, desequilibrio del libro) | ❌ | Tras una ráfaga fuerte, entrar a favor como taker y salir en segundos-minutos | grabadora (ya existe) |
| **Adelanto entre exchanges** (lead-lag) | ❌ OKX/HL con velas de 1 min (§36) | Binance o Hyperliquid se mueven antes que OKX en monedas pequeñas: operar el rezagado | precios de 2-3 exchanges por segundo |
| Listados y anuncios de exchanges | ❌ largo (§33) · 📄 corto en papel · 🔍 avisos de riesgo de Upbit (§53) | Comprar en OKX tras un listado de Binance funcionaba hasta 2025 y en 2026 pierde. Queda por mirar: retiradas (delist), anuncios de otros exchanges (Upbit, Coinbase) y el lado corto de la devolución | anuncios (ya se graban) + velas |
| Desbloqueos de tokens (unlocks) | 📄 en papel (§34) | Presión vendedora antes y después de un desbloqueo grande | calendario público de unlocks |
| Funding extremo como señal (no como cobro) | 📄 | Un funding muy alto = demasiados largos apalancados: reversión | funding (ya se graba) |
| Cascadas de liquidaciones | 🔍 | Rebote tras una cascada | grabadora (en papel desde el 14-12) |
| Pares y arbitraje estadístico entre perpetuos | ❌ (§48) | Dos monedas que se mueven juntas y se separan: la separación suele seguir (pierde antes de costes). Queda «pares con ancla» (staking, envueltos, índices) | velas |
| Estacionalidad intradía de cripto | ❌ (§46) | Horas o días con deriva sistemática: existe en bruto (21-23 h) pero no cubre costes y caducó en 2026 | velas |
| Régimen de volatilidad | ❌ (§52) | Cambiar de táctica según el mercado esté tranquilo o nervioso: el interruptor pierde; la tendencia va algo mejor en calma pero no aguanta en otra cesta. Queda como filtro de tamaño | velas |
| Noticias y sentimiento | 🔍 | Titulares etiquetados (cerebro) | noticias (ya se graban) |
| Diarias sobre índices y acciones (IBS, RSI, deriva) | 📄 | Ampliar a más mercados de Hyperliquid | velas diarias |
| Tendencia y ruptura | 📄 | En papel | velas |
| Liquidez concentrada en DEX (LP) | 📄 | En papel | precios on-chain |
| Arbitraje entre exchanges (precio) | 📄 | En papel | precios |
| Funding y basis (cobro) | ❌ | Rentabilidad menor que los costes con 100 € | — |
| Opciones (prima de volatilidad) | ❌ | Sin acceso a opciones con este capital | — |
| Análisis técnico de corto plazo, ICT | ❌ | Sin ventaja tras costes | — |
| Rotación por momentum, miedo y codicia, Polymarket | ❌ | Sin ventaja tras costes | — |

Cada idea nueva de un territorio va también a `research/ideas.json` con su regla antes de probarla.
