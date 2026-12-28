# Cómo exprimir más el proyecto: investigación del 27-12-2026

Petición del usuario: «no estamos exprimiendo al máximo el potencial… a nivel de cómo trabajamos, cómo operamos y el sistema
que tenemos montado». Lo que sigue es lo que dice la literatura y la práctica de 2025-2026, comparado con lo que hacemos.
Cada punto lleva lo que cambiaría y quién lo hace. Las tareas están también en la lista única del ROADMAP.

## 1. Lo más importante: las micro necesitan una señal externa (y la que hay es Binance)

**Lo que dice la investigación.** El estudio más serio y reciente sobre poner órdenes maker en un perpetuo de cripto
(Albers, Cucuringu, Howison y Shestopaloff, «The Market Maker's Dilemma», arXiv 2502.18625, con 232.897 órdenes reales en
Binance) llega a la misma conclusión que nosotros con nuestros golpes, pero lo explica:
- **Cuanto más fácil es que te ejecuten una orden, peor va el precio justo después.** Es la selección adversa: te llenan
  cuando alguien sabe más que tú.
- **Gran parte de esa pérdida viene de «cotizaciones viejas»:** el precio de un sitio se ajusta con retraso al de otro, y
  quien lo ve primero se come las órdenes que siguen en el precio antiguo.
- **Las órdenes maker solo ganan si van acompañadas de una señal externa.** Sin ella, pierden.

**Lo que pasa en nuestro sistema:**
- La grabadora apunta el precio de Kraken, Bitvavo y Hyperliquid, **pero no el de Binance**, que es donde se forma el
  precio de casi todas las monedas.
- Nuestras pruebas de los golpes (§133) solo usaron variables de la propia moneda en OKX. Por eso nada separaba los golpes.
- Lo que vimos hoy en las X-Perps (§142) es exactamente esto: entrar «barato» frente al precio global es lo peor.

**Propuesta (la de más valor de todo el documento):**
1. Grabar cada segundo el precio de Binance de las monedas del escáner. El VPS llega a Binance; desde aquí no. Las
   monedas pequeñas que operamos suelen tener perpetuo en Binance.
2. Con dos o tres semanas de datos, medir si el precio de Binance va por delante del de OKX y cuántos segundos. Fijar la
   regla antes de mirar.
3. Si va por delante, crear una puerta: no cotizar (o retirar la orden) cuando Binance ya se ha movido y OKX todavía no.
   Es la idea `mm-precio-separado` aplicada a los perpetuos globales.

**Quién:** Claude prepara el cambio de la grabadora. El usuario lo despliega.

## 2. Un simulador más honesto: latencia

**Lo que dice la práctica.** Las herramientas de referencia para simular market making con datos tick a tick (hftbacktest,
abierta, en Python y Rust) modelan tres cosas: la posición en la cola, **la latencia del aviso y de la orden**, y el libro
completo.

**Lo que pasa en nuestro sistema:**
- El simulador (`mm_replay`) ya modela la cola y las ejecuciones parciales.
- **No modela latencia, y el papel tampoco.** Suponemos que vemos el precio al instante y que retiramos la orden al
  instante. Con dinero real, entre que el precio cambia y nuestra orden se cancela pasan decenas o cientos de
  milisegundos. En ese rato es justo cuando nos llenan mal.
- Esto rompe el principio 2 de CLAUDE.md («nunca suponer mejor ejecución que la que se tendría en vivo»).

**Propuesta:**
1. Añadir al simulador un retraso configurable, por ejemplo 1 segundo, ya que los datos van por segundos. La orden sigue
   viva durante ese tiempo después de decidir retirarla.
2. Repetir la v16 con retraso. Si deja de ganar, hay que saberlo antes de poner dinero.
3. Medir desde el VPS la latencia real a OKX (cuánto tarda en llegar un ping y en confirmarse una orden).

**Quién:** Claude.

## 3. Cómo trabajamos: el peligro de probar demasiadas ideas

**Lo que dice la investigación.** Con muchas pruebas, alguna sale bien por pura suerte. Bailey y López de Prado lo miden con
dos herramientas:
- El **Sharpe deflactado**, que corrige el resultado por el número de pruebas hechas.
- La **probabilidad de sobreajuste (PBO, con validación cruzada combinatoria)**.

La regla práctica que se usa es reducir a la mitad cualquier resultado de una simulación.

**Lo que pasa en nuestro sistema:**
- Hay **190 ideas** en `ideas.json` y unas 140 secciones de resultados.
- Fijamos las reglas antes de mirar, que es lo más importante y lo hacemos bien. Pero **no contamos cuántas variantes de la
  misma familia hemos probado**. En las micro llevamos v1 a v16 más muchas variantes en el simulador.
- Una t de 2 tiene un valor después de 3 pruebas y otro muy distinto después de 40.

**Propuesta:**
1. Añadir a cada idea de `ideas.json` el número de pruebas de su familia. El auditor calcula el Sharpe deflactado y lo
   enseña al lado de la t.
2. Guardar una **bóveda**: un tramo de datos que no se mira nunca y se usa una sola vez por versión candidata, antes de
   pasar a dinero real. Junio y julio (lo que se está simulando hoy) es la primera prueba de este tipo. A partir de ahora,
   cada mes nuevo de historial se divide entre una parte para explorar y otra para la bóveda.
3. Las cifras del simulador se presentan siempre «a la mitad», como hace la práctica.

**Quién:** Claude, en el auditor y en `ideas.json`.

## 4. Cómo trabajan los equipos de IA que lo hacen bien

**Lo que se ve en 2026.** Hay muchos sistemas de investigación cuantitativa con agentes de IA: AutoScientist-Quant, X-Alpha,
AlphaPilot y AQuA, además de una revisión general de este tipo de trabajos y un banco de pruebas, Quant-Arena. Son preprints
recientes y sus resultados de simulación hay que tomarlos con cautela. Todos repiten tres ideas:
- **Roles separados:** uno investiga, otro programa y otro verifica. El que verifica intenta romper el resultado.
- **Memoria de lo probado**, para no repetir ideas y para que lo aprendido guíe lo siguiente.
- **Un controlador de recursos** que decide en qué gastar cálculo.

Los propios autores avisan de que un agente que busca libremente acaba encontrando una simulación bonita: hay que fijar qué
puede tocar.

**Lo que ya tenemos:** el investigador (dos veces al día), el vigilante, el auditor nocturno, el registro de ideas, las
reglas fijadas antes de mirar y los PR que revisa el usuario. Está muy por encima de lo que cuentan la mayoría de los
blogs.

**Lo que falta:**
1. **Un verificador que intente romper cada resultado antes de apuntarlo.** Buscaría errores de mirar al futuro, ventanas
   distintas (como el error de §137, que encontré tarde), supervivencia de monedas y costes. Puede ser un paso fijo del
   investigador o una tarea programada que revise cada §RESULTS nueva.
2. **Que la máquina pesada no sea este contenedor.** Las simulaciones se cortan cuando el contenedor se reinicia, hoy dos
   veces, y no caben más de 3 a la vez por memoria. El VPS no sirve porque está compartido y el límite es de 400 MB.
   Opciones: (a) un servidor barato solo para investigación, unos 5-15 € al mes con 8-16 GB, donde las simulaciones duran
   días sin cortarse; (b) GitHub Actions para tareas cortas. **Decisión del usuario.**
3. **Despliegue sin depender de que estés delante.** Hoy cada cambio espera a que lances el despliegue. Se podría hacer que
   el VPS despliegue solo cuando main pasa los tests y se está en horario permitido, con un interruptor tuyo para
   pararlo. Es cómodo, pero quita un control humano. **Decisión del usuario:** la recomendación es mantenerlo manual
   hasta que haya dinero real y entonces pensarlo.

## 5. Cómo operamos: freno por flujo tóxico

**Lo que se usa.** VPIN, que agrupa las operaciones en paquetes de igual volumen y mide cuánto van hacia un solo lado, se
dispara antes de los movimientos fuertes. En cripto el lado de cada operación se conoce exactamente. Un estudio de enero y
febrero de 2026 lo midió en Binance, Gate y OKX. Se usa su percentil frente a la propia historia de la moneda, no un valor
fijo. Hay diseños de «cortacircuitos» para market makers que paran de cotizar cuando el flujo es tóxico **y** el precio se
separa del de otros exchanges.

**Lo que pasa en nuestro sistema:** la grabadora tiene las operaciones por segundo (compras y ventas) de las monedas
seguidas, así que se puede calcular el VPIN sin datos nuevos. Encaja con la visión «cada moneda es única», porque se
compara con su propia historia.

**Propuesta:** idea `mm-vpin` con la regla fijada antes de mirar. Se prueba junto a la puerta de Binance (punto 1), porque
juntas forman el cortacircuitos de la literatura.

**Quién:** Claude.

## 6. Expectativas: dónde puede estar el sueldo

- El **funding y la base** (cobrar la diferencia entre contado y perpetuo) han caído al 3-5 % anual en 2026, al nivel de
  los bonos. Con cuentas pequeñas, las comisiones se lo comen. Esto confirma lo que vimos.
- Las **micro** son la única familia que escala con el tiempo de máquina y no con el capital. Pero según la literatura
  solo funcionan con una señal externa (punto 1) y con latencia baja (punto 2). Es ahí donde hay que poner el esfuerzo,
  no en más variantes del mismo motor.
- La **bóveda** (punto 3) es la que nos dirá con honestidad si algo merece dinero real.

## 7. Herramientas y repositorios útiles (investigación del 27-12, segunda parte)

| herramienta | qué es | para qué nos sirve | veredicto |
|---|---|---|---|
| **Archivos públicos de Binance** (data.binance.vision) | operaciones de los perpetuos de Binance con marca de milisegundos (`aggTrades`), gratis, día a día. Comprobado hoy desde aquí: hay de CRML en diciembre y de BTC desde hace años. El `bookTicker` (mejor precio) dejó de publicarse en 2024 | **probar YA, con historia, si Binance va por delante de OKX**, sin esperar semanas de grabadora: para cada golpe de agosto a diciembre, mirar si el precio de Binance se movió antes. Cubre el punto 1 y quita la espera | **usar ya** |
| **hftbacktest** (Python/Rust, libre) | simulador de market making tick a tick con cola, latencia de aviso y de orden, y libro L2 | (a) comparar nuestro `mm_replay` en unos días concretos, como segunda opinión; (b) copiar su modelo de latencia en el nuestro | **leer y copiar la idea**; mudarse entero sería mucho trabajo |
| **NautilusTrader** (Rust con Python, LGPL) | motor de trading profesional: el mismo código para simulación y vivo, latencia y modelos de ejecución configurables, muchos exchanges | sería el «laboratorio de mayores» si un día pasamos a dinero real en serio | **no ahora**: cambia mucho entre versiones y obligaría a rehacer todo |
| **purgedcv** (Python, MIT, alfa) y **ml4t-diagnostic** | Sharpe deflactado, Sharpe probabilístico, PBO con CSCV, validación cruzada con purga | punto 3: el auditor calcula el Sharpe deflactado con el número de pruebas de cada familia | **usar** (o copiar las fórmulas, que son cortas, y comprobarlas con el artículo) |
| **Tardis.dev** | historial tick a tick de pago (libro completo, operaciones, liquidaciones, funding) de OKX y Binance, con varios años | libro de Binance y de OKX antes de junio de 2026; el primer día de cada mes es gratis | **solo si hiciera falta**: cuesta de 350 a 6.000 $ al mes; la muestra gratis sirve para validar |
| **Hummingbot** (Avellaneda-Stoikov) | bot libre de market making con el modelo clásico (el spread y la inclinación de las órdenes dependen del inventario y de la volatilidad) | idea concreta: inclinar las órdenes según el inventario en vez de un objetivo fijo; es la salida dinámica de la visión de las micro | **idea para probar** (`mm-avellaneda`); no publica resultados, así que no se copia a ciegas |

**El hallazgo de esta segunda parte:** con las operaciones públicas de Binance se puede probar la idea más importante de todo el
documento (Binance va por delante) **con agosto-diciembre**, hoy mismo, en lugar de esperar a que la grabadora junte semanas.

## Lo que salió al probar (27-12)

- **Punto 1, con el historial de Binance (§143): no pasa.** Con precios por segundo, cuando Binance ya se ha ido en contra la operación sale
  mejor, no peor. Más de la mitad de nuestras operaciones son en monedas que Binance no tiene. El adelanto del estudio es de milisegundos.
  Consecuencia: **la latencia (punto 2) pasa a ser lo primero**, y grabar Binance solo tiene sentido en milisegundos.

- **Punto 2, latencia (§144): la v16 sigue en pie** con 0,3 s (t 3,50; capital final +17,33, +21,27 y +0,07 $). Diciembre queda casi a
  cero; con 1 s, −3,15 $. Desde ahora las micro se comparan con 0,3 s.

## Orden recomendado

1. **Probar ya con el historial de Binance (operaciones públicas) si su precio va por delante del de OKX en nuestros golpes** (punto 7). En paralelo, grabar Binance en vivo (punto 1) para tener también su mejor precio.
2. Latencia en el simulador (punto 2), y repetir la v16 con ella.
3. ~~Pruebas por familia y Sharpe deflactado en el auditor (punto 3).~~ Hecho el 28-12: `edge_lab/multitest.py`.
4. Un verificador fijo que intente romper los resultados (punto 4.1).
5. VPIN (punto 5), cuando haya datos de Binance.
6. Decisiones del usuario: servidor de investigación (4.2) y despliegue automático (4.3).

## Fuentes

- Albers et al., «The Market Maker's Dilemma» (Binance, órdenes maker reales): https://arxiv.org/abs/2502.18625
- VPIN en Binance, Gate y OKX (2026): https://themicrostructurelab.substack.com/p/toxic-flow-segmentation-measuring
- Cortacircuitos de market maker por flujo tóxico: https://hackernoon.com/designing-a-market-maker-circuit-breaker-for-toxic-order-flow
- Libro de Binance en un desplome repentino: https://arxiv.org/abs/2602.00776
- hftbacktest (cola y latencia): https://github.com/nkaz001/hftbacktest
- Sharpe deflactado: https://papers.ssrn.com/abstract=2460551 · PBO y CSCV: https://escholarship.org/content/qt2329p290/qt2329p290.pdf
- Riesgo de implementación en las simulaciones: https://arxiv.org/pdf/2603.20319
- Agentes de investigación cuantitativa: https://arxiv.org/html/2608.28632v1 (AutoScientist-Quant), https://arxiv.org/pdf/2607.08332 (X-Alpha),
  https://arxiv.org/pdf/2610.15488 (AlphaPilot), https://arxiv.org/pdf/2608.31041 (revisión), https://arxiv.org/pdf/2610.30113 (Quant-Arena)
- Agentes que buscan una simulación bonita: https://freecodecamp.org/news/build-a-multi-agent-trading-research-system-with-langchain-deep-agents-handbook
- Archivos públicos de Binance: https://github.com/binance/binance-public-data/ · NautilusTrader: https://pypi.org/project/nautilus_trader/
- purgedcv: https://github.com/eslazarev/purged-cross-validation · ml4t-diagnostic: https://pypi.org/project/ml4t-diagnostic/0.1.0a9/
- Tardis.dev: https://tardis.dev/okx · Hummingbot (Avellaneda-Stoikov): https://hummingbot.org/strategies/avellaneda-market-making/
- Rendimiento de la base en 2026: https://www.cobo.com/agentic-wallet/news/crypto-basis-returns-fall-below-treasuries-as-arbitrage-capital-eyes-u-s
- Arbitraje de funding con poco capital: https://www.panaprium.com/blogs/i/delta-neutral-basis-trade-retail
