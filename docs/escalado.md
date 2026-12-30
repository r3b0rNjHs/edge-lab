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

## Lo que falta

- El resultado de `capital-v16-1` (VPS) para saber la capacidad de la v16 en los tramos en que gana.
- Medir lo mismo en las demás micro y en la v14.
- Un dato en el panel: capital de cada estrategia frente a su capacidad.
