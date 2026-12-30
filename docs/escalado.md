# Cómo escalar cuando haya más capital (petición del usuario, 30-12-2026)

> «habría que contemplar cómo escalaríamos cuando nuestro capital sea mayor, para seguir creciendo exponencialmente hasta donde podamos»

## Lo que ya sabemos (30-12)

- **El libro de salida no es el límite** (§186, §188): la v16 cierra a mercado unas 4 veces por tramo; el impacto, incluso con 10.000 $, es del 0,01 %.
- **El límite son los llenados** (§188, solo jun-jul): una orden «solo maker» se llena con lo que se opera a su precio, y eso no crece con
  el capital. Con más dinero, lo ganado se estanca (~50 $ desde 3.000 $) y lo perdido crece: las órdenes grandes se llenan enteras justo cuando
  el precio las atraviesa con fuerza (selección adversa).
- Así que cada estrategia, en cada mercado, tiene una **capacidad**: el capital a partir del cual un dólar más ya no gana más (o pierde).

## El plan

1. **Medir la capacidad de cada estrategia y mercado.** Primero la v16 en OKX (`research/mm_dinamica/capital.sh`, en la cola del VPS:
   100, 300, 1.000 y 3.000 $ en los cuatro tramos). Después, lo mismo para las demás micro (X-Perps, Kraken, Hyperliquid, contado) y para la
   v14. Resultado: una tabla «estrategia × mercado → capacidad».
2. **Crecer con interés compuesto hasta la capacidad.** Mientras el capital esté por debajo, se reinvierte todo (el lote ya crece con lo ganado).
3. **Por encima, repartir, no agrandar.** Cada pieza tiene su propia capacidad y se suman:
   - **más monedas** a la vez (hoy, 3 por estrategia): más monedas con lotes pequeños en vez de pocas con lotes grandes;
   - **más mercados** (OKX, X-Perps, Kraken, Hyperliquid, contado y los que salgan de `mercados_spread.py`): mismas reglas, libros distintos;
   - **más estrategias** que no ganen ni pierdan a la vez (la cartera de `edge_lab/portfolio.py`), para que crecer no aumente el riesgo.
4. **El tamaño de cada orden, ligado al mercado de cada momento:** el lote no pasa de una parte de lo que se opera en esa moneda (o del libro
   de 5 niveles, que ya graba la grabadora, también de las X-Perps). Con 100 € no actúa; con más capital es lo que evita la selección adversa.
5. **Vigilarlo en vivo según sube el dinero real** (la escalera de `docs/autonomia.md` §5): por cada escalón, mirar la proporción de órdenes
   llenadas y la pérdida media de las llenadas enteras. Si empeora al subir, esa estrategia ha llegado a su capacidad y el dinero va a otra.
6. **Lo que mejora con el tamaño** (pregunta 4 de CLAUDE.md): con más volumen, los niveles de comisión de los exchanges bajan (y algunos
   pagan por poner liquidez). Eso sube la capacidad de las micro: mirarlo en cada exchange cuando el volumen se acerque al siguiente nivel.

## Estado

Aprobado «de momento» por el usuario (30-12): hay que probarlo e investigarlo más a fondo antes de darlo por bueno. Por investigar, además
de lo de abajo: qué dice la literatura sobre la capacidad de los creadores de mercado pequeños (cómo crece la selección adversa con el
tamaño) y cómo reparten el capital entre mercados los que ya lo hacen.

## Lo que dice la literatura (búsqueda del 30-12)

1. **La capacidad se mide en el margen** (Basilico y Johnsen, resumido por [Alpha Architect](https://alphaarchitect.com/2018/11/05/fund-capacity-analysis-how-much-capital-will-a-strategy-handle/)):
   es el capital a partir del cual **un dólar más** gana menos de un mínimo, no el punto en que el total deja de crecer. Depende sobre todo del
   **número de oportunidades** (para nosotros, monedas y mercados) y del coste de ejecutar. → En `capital-v16-1` hay que mirar lo que añade
   cada escalón (de 100 a 300 $, de 300 a 1.000 $…), no solo el total. Y confirma el paso 3: más oportunidades = más capacidad.
2. **Cuanto más fácil se llena una orden «maker», peor sale después** ([«The Market Maker's Dilemma», Albers y otros, 2025](https://arxiv.org/html/2502.18625v2),
   con órdenes reales en el perpetuo de BTC de Binance): correlación negativa entre la probabilidad de llenarse y lo que da tras llenarse; cotizar
   a los dos lados sin más perdió casi el 60 % en 3,3 días; los llenados al final de una cola larga salen peor. Usaron siempre el tamaño
   mínimo y esperan que órdenes más grandes salgan peor. **Es lo mismo que §188.** Su recomendación: mirar las colas del libro antes de poner
   la orden (no ponerse detrás de una cola grande con el libro en contra).
3. **Más tamaño, cotizado más lejos** ([Barzykin, Bergault, Guéant y Lemmel, 2025](https://arxiv.org/html/2508.20225v1), teoría): el creador de
   mercado pone precios distintos por tramos de tamaño, porque lo grande trae más información. La evidencia empírica de que el tamaño por sí
   solo empeore los llenados es poca ([IEX](https://www.iex.io/article/minimum-quantities-part-i-adverse-selection)).
4. **El impacto crece más deprisa que el tamaño** (ley de la raíz cuadrada: coste ∝ tamaño^1,5; [Concretum](https://concretumgroup.substack.com/i/200587644),
   [arXiv 2511.08571](https://arxiv.org/pdf/2511.08571)), y partir las órdenes alarga la capacidad. Para la v16 casi no cuenta porque casi no
   cierra a mercado (§188), pero sí para los stops con mucho capital: partirlos.
5. **Varios mercados = el dinero partido** ([Fireblocks](https://www.fireblocks.com/report/buyers-guide-market-makers-liquidity-providers),
   proveedor con interés comercial): cada exchange necesita su propio saldo, y ese dinero no se puede usar en otro. Repartir en mercados sube la
   capacidad pero deja capital parado en cada uno; a cambio, reparte el riesgo de que un exchange congele los fondos.
6. **Comisiones por niveles** ([OKX](https://www.okx.com/en-eu/help/fee-details)): se calculan con el volumen de 30 días y el saldo, y se
   actualizan cada día. Falta ver la tabla de OKX Europe y desde qué nivel pagan por poner liquidez.

**Ideas que salen** (en `research/ideas.json`, pendientes de probar con más capital en el simulador del VPS):
`mm-capas-tamano` (con más capital, el lote de siempre en el mejor precio y lo que sobre unos ticks más lejos) y `mm-cola-tamano` (poner el
lote entero solo si la cola de nuestro lado es corta frente a la del otro lado; si no, el mínimo).

## Lo que falta

- El resultado de `capital-v16-1` (VPS) para saber la capacidad de la v16 en los tramos en que gana.
- Medir lo mismo en las demás micro y en la v14.
- Un dato en el panel: capital de cada estrategia frente a su capacidad.
