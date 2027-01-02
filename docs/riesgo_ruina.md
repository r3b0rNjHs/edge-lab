# Cómo bajar la probabilidad de perderlo todo (investigación abierta el 1-1-2027)

Petición del usuario: «buscar la manera de bajar esa probabilidad alta que comentas de perderlo todo, seguro que hay manera… investiga con
tranquilidad, mirando por todos lados y sé imaginativa. En este mundo todo está inventado; lo que tenemos que hacer es reinventarnos.»

## El problema, en una frase

Pasar de 100 € a un sueldo en 1-2 meses pide multiplicar el dinero por 15-50. Con las ventajas que tenemos (la micro +0,16 %/día en el
simulador, cazar mechas +1 % por compra, las acciones +11 %/año) eso solo sale apalancando o concentrando mucho, y entonces un solo día malo
(un desplome como el del 10-10-2025) se lo lleva todo. **La probabilidad de ruina no viene del apalancamiento en sí, sino de que la pérdida
no tenga techo.** Lo que buscamos son formas de operar en las que la pérdida tenga un techo conocido y la ganancia no.

## Lo que ya sabemos (no repetir)

| Qué | Resultado | Dónde |
|---|---|---|
| Apalancar la micro | No: la ganancia no crece con el tamaño y la pérdida sí | §176 |
| Apalancar las acciones | Sí a 1,5×, 2× con costes bajos; a partir de 3×, liquidaciones | §201 |
| Cazar mechas apalancado | Sin filtro, ruina desde 2×; con calma y lista de hoy aguanta 3×, pero con la lista de cada momento no | §212, §216 |
| «Jugar con lo ganado» (trinquete: apartar lo ganado y apalancar solo la parte que opera) | Ayuda, pero la parte que opera se queda a cero en los desplomes | §212, §216 |
| Empresas de fondeo (pérdida = la tasa) con cazar mechas | **No es viable:** aprueba ≤ 1 de cada 5 pruebas | §218 |
| Vender put spreads semanales de BTC (línea 3, opciones) | **Gana 8-9 de cada 10 semanas pero no gana dinero** con costes: la horquilla se lleva la prima. Con órdenes maker al precio justo saldría bien en 2021-24, pero va a menos en 2025-26 | §220 |
| Techo de pérdida: margen aislado, N compras a la vez y tope diario (línea 1) | **Quita la ruina** (0 % de perder la mitad en 60 días) y en 2023-26 gana más que la base con menos caída, pero no en 2020-22 y **no da velocidad** (×1,02-1,07 en 60 días) | §219 |

## Líneas por investigar (por orden de lo que pueden aportar)

1. **La pérdida con techo por operación: margen aislado pequeño y mucho nocional solo donde la caída máxima está acotada.** Con margen
   aislado, la liquidación solo se lleva el margen de esa posición. El problema de §212 es que las liquidaciones llegan todas el mismo día.
   Idea nueva: limitar cuántas posiciones apalancadas puede haber abiertas a la vez (p. ej. 2) y cuánto puede perderse en un día (tope diario
   de la cuenta), no solo por operación. Se mide con los datos de §212 (`lev_*_ctx.npz`).
2. **Barrido de beneficios (cuenta de riesgo + cuenta segura).** Cada semana lo ganado por encima de la base se pasa a una cuenta que no
   opera. La pérdida máxima es la base de riesgo, no lo ganado. Se mide en la micro (simulador) y en cazar mechas: cuánto cuesta en
   crecimiento frente a cuánto baja la caída.
3. **Opciones.** La cuenta real de OKX Europe enseña opciones en USDC (captura del usuario, 01-01-2027): BTC y ETH hasta junio, SOL y HYPE
   semanales; un contrato de BTC es 0,01 BTC. **Comprobado el 1-1 con `research/okx_opciones.py` (lo lanzó el usuario):** la cuenta ve
   664 opciones de BTC, 510 de ETH, 130 de SOL y 144 de HYPE, pero **no las tiene activadas (opAuth 0)**: si se decide operarlas, el
   usuario las activa en la app. **Grabándose** los libros y las operaciones de opciones (`research/grabar_opciones.py`, trabajo
   `opciones-libro-1` de la cola, del 1-1 al 15-01). Vender put
   spreads no pasa con costes (§220). Lo que sí se quedaría la prima es **ser quien pone los precios** (la micro en opciones), y para eso
   hay que grabar antes los libros reales de OKX. Dos usos:
   (a) un «bote» pequeño, pagado con lo que gane la micro, que compre opciones baratas antes de sucesos (listados, desbloqueos);
   (b) un seguro: opciones de venta de BTC baratas que paguen justo en los desplomes que hoy liquidan cazar mechas apalancado.
4. **Ganar sin depender del precio: puntos y recompensas de exchanges nuevos.** Algunos exchanges descentralizados de perpetuos pagan
   puntos por volumen y luego los cambian por su moneda (Hyperliquid y Lighter, cuya moneda LIT ya cotiza, lo hicieron). La micro a
   comisión 0 hace mucho volumen con poco riesgo de precio. Riesgos: el contrato del exchange y el valor de la moneda. Hay que ver qué
   programas hay en 2027 y si se pueden usar legalmente desde España.
5. **Que la micro admita más dinero (capacidad).** Es lo que más mueve el plan: si la micro rinde igual con 3.000 $ que con 100 $, no hace
   falta apalancar nada. **Avance del 1-1 (diciembre, `capital-dic-1`):** más capital en las mismas 3 monedas no escala (30× capital →
   3,6× lo ganado en cerradas), como ya decía §188. Idea del usuario, en la cola (`mm-capital-monedas`, `capital-monedas-1`): **más
   monedas a la vez, proporcionales al capital, y el lote de cada moneda según su volumen.** Falta octubre-noviembre (`capital-on-1`).
   En vivo: la micro con 6 monedas (xp6, papel desde el 31-12), la micro en Lighter (v16_lt) y comisión cero (`comision-*-1`; diciembre:
   sin comisión gana, con la latencia de Lighter empata).
6. **Cartera de motores que no se mueven juntos.** Micro, acciones, cazar mechas y sucesos: si los días malos de cada uno no coinciden, la
   cuenta entera aguanta más. Medir la correlación en los días en común y qué caída tendría la cuenta con cada reparto.
7. **La cuenta del objetivo.** Para cada forma de operar: probabilidad de llegar a ×2, ×5 y ×10 antes de perder la mitad, en 60 días y en un
   año. Así se compara todo con la misma vara y se ve qué forma da la mejor relación entre llegar y no perder.

8. **Más ventaja por día con ideas nuevas de dirección (1-1-2027).** Tras un sacudón, las subidas se deshacen y las bajadas siguen (§158,
   4 de 4 tramos): ya es la v23 en papel (seguro de los largos, revisión 29-01; si aguanta, proponer pasarlo al real). Idea del usuario,
   sin probar: **`hermanas-sector`**, separar el movimiento de la moneda del de su grupo (IA, memes…) y ver si la parte propia revierte
   (regla en ideas.json).

## Estado de cada línea (02-01-2027, tarde)

| Línea | Estado |
|---|---|
| 1. Techo de pérdida | Probada (§219): quita la ruina, no da velocidad. Falta repetir con la lista de monedas de cada momento (§216) |
| 2. Barrido de beneficios | Sin empezar |
| 3. Opciones | Put spreads **no pasan tal cual** (§220): la horquilla se lleva el 85 % de la ventaja; poniendo nuestra orden en medio sí ganaría 2021-2024. Grabando libros reales hasta el 15-01 (se mira el 16-01: ¿horquilla real?, ¿se llenaría en medio?). La cuenta no las tiene activadas (opAuth 0) |
| 4. Puntos de exchanges nuevos | Sin empezar (Lighter ya está en papel y grabándose) |
| 5. Capacidad de la micro | **§224:** más capital en las mismas 3 monedas: ×30 de capital → ×4 de lo ganado (con 300 $ se dobla lo de 100 $; ojo: más de la mitad de oct-nov es un día de AKE, y diciembre acaba en ~0). **§230:** más monedas, el simulador no lo puede responder (casi nunca pasa más de una); lo responden la xp6 (31-01) y `mm-xp-lote-volumen` (por proponer). **§229/§234:** sin comisión, +3,8 $/mes por 100 $ |
| 6. Cartera de motores | Sin empezar (§202 ya midió micro frente a acciones: correlación −0,13) |
| 7. La cuenta del objetivo | Sin empezar |
| 8. Ventaja por día (dirección) | v23 en papel (29-01); `hermanas-sector` por probar (falta la lista de sectores y los tramos); caídas de BTC con velas de 1 h no pasa (§235), falta mirarlo en minutos |

## La revelación de §218-§219

**El límite para crecer rápido no es el riesgo, es la ventaja por día.** Con el techo, el apalancamiento deja de arruinar, pero tampoco
acelera: la mediana a 60 días no pasa de ×1,07. Para ir más rápido sin más riesgo hace falta **más ventaja por día** (más sucesos,
más mercados, más monedas operadas a la vez) o **más capital** sobre el que aplicarla. Las líneas 4 a 7 van a eso.

## Descartado y por qué (con su salida)

- **Empresas de fondeo con cazar mechas (§218):** con compras pequeñas no llega al objetivo a tiempo; con grandes, los desplomes rompen la
  pérdida diaria. La micro encajaría (gana cada día), pero estas empresas prohíben el HFT y simulan los llenados. Salida: una empresa con
  cuenta real en un exchange y órdenes maker permitidas.
