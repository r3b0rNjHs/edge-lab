# Agente B · Por qué pierden las microtransacciones (v10 y hermanas)

> Copiado de la sesión del 23-12; los scripts de esta carpeta usan rutas fijas del scratchpad de esa sesión (cambiarlas para repetirlo).

## Regla fijada ANTES de mirar los datos de contexto (pregunta 3)

Escrita antes de calcular ninguna variable de contexto:

- Unidad: cada entrada única (moneda, lado, minuto de entrada) de las market_maker* en OKX (perpetuos y contado de
  OKX; quedan fuera v10_kr y v10_xp porque no hay velas públicas iguales). Si varias versiones entraron en el mismo
  minuto, cuenta una vez; la etiqueta es «pérdida > 2 %» si en alguna versión acabó con net_ret < −2 %.
- Variables (todas con datos ANTERIORES a la entrada): de la moneda, rendimiento con signo según el lado y absoluto a
  1, 4 y 24 h, rango a 1, 4 y 24 h, volumen 1 h y 4 h frente a su media de 24 h, volatilidad 1 h frente a 24 h,
  volatilidad 24 h, posición en el rango de 24 h según el lado, mayor salto de 1 min en 24 h, rendimiento frente a BTC;
  de BTC, rendimiento con signo y absoluto y rango a 1, 4 y 24 h; del mercado (media de ETH, SOL, XRP, DOGE, SUI, BNB,
  HYPE), rendimiento con signo y rango a 1, 4 y 24 h; funding (valor absoluto, con signo según quién paga, intervalo);
  hora del día.
- Una variable «sirve» si su AUC para separar las pérdidas > 2 % es ≥ 0,62 (o ≤ 0,38, misma dirección) en LAS DOS
  mitades: antes y después del 19-12-2026 12:00 UTC. Para la hora: se elige en la 1.ª mitad el bloque de 4 h con más
  pérdidas y se mide en la 2.ª mitad (solo cuenta fuera de muestra).
- Con ~40 variables, por azar alguna pasará en una mitad; exigir las dos mitades es el freno.

## Resumen en una frase

La v10 no se ha estropeado ni la hemos cambiado: gana lo mismo en el día a día (+10,6 pb por operación, el 99 % de
las operaciones gana) antes y después de su mejor momento. Lo que cambió es cuántos **sustos de −10 %** le cayeron:
3 en sus primeras 344 operaciones y 9 en las 374 siguientes. Cada susto se come el beneficio de unas 90-95
operaciones buenas. Con solo 12 sustos en total, que antes cayeran pocos fue sobre todo suerte.

## 1. La v10, día a día (ledger hasta el 23-12 04:17 UTC)

Cuenta de 100 $. Máximo 107,33 $ (+7,3 %) el 18-12 a las 23:38; ahora 90,93 $ (−9,1 %). Las cifras de «+18 %» y
«−20 %» de la web son con casi total seguridad la «rentabilidad sobre el capital usado» (`capital_use`: rentabilidad de
la cuenta dividida entre la parte media del capital que estuvo operando, un 3-20 %). Ese cociente se dispara en
ambas direcciones (llegó a +88 % el 18-12 y está en −73 %) y no sirve para juzgar. Las cifras buenas son las de la cuenta.

| día (entrada) | ops | resultado real | si cada op fuera de 25 $ | tamaño medio / máx. | rent. media | sustos < −2 % |
|---|---|---|---|---|---|---|
| 16-12 | 13 | −1,85 $ | −2,28 $ | 54 $ / 90 $ | −70 pb | O −10,2 % (24 $) |
| 17-12 | 102 | +3,01 $ | −2,67 $ | 46 $ / 91 $ | −10 pb | GRVT, O −10 % (1 $ y 13 $) |
| 18-12 | 230 | +6,22 $ | +6,08 $ | 26 $ / 96 $ | +11 pb | ninguno |
| 19-12 | 201 | −9,87 $ | −3,83 $ | 28 $ / 97 $ | −8 pb | AXIS −5,6 % (96,7 $), WOO −10,3 % (66,9 $), JELLY −11,1 % y −10,3 % |
| 20-12 | 80 | +1,27 $ | −1,00 $ | 26 $ / 88 $ | −5 pb | OL −11,9 % (7 $) |
| 21-12 | 12 | −0,92 $ | −2,32 $ | 34 $ / 88 $ | −77 pb | XDP −10,4 % |
| 22-12 | 67 | −1,72 $ | −2,03 $ | 25 $ / 87 $ | −12 pb | INIT −10,2 %, JELLY −5,5 % (4 h) |
| 23-12 | 13 | −4,35 $ | −2,37 $ | 42 $ / 82 $ | −73 pb | JELLY −10,9 % (45,4 $) |
| **total** | 718 | **−8,21 $** | −10,42 $ (a 30 $: −12,52 $) | 30 $ de media | | 12 sustos |

Monedas que eligió el escáner: los primeros días JELLYJELLY, CAP, O, AEON y GRVT; el 18-12 AXIS, CP y PROS (el mejor
día); el 19-12 OL, JELLYJELLY, AXIS y WOO; después OL, RESOLV, XDP, ASTS y JELLYJELLY. Son siempre monedas pequeñas y
nerviosas, porque son las que tienen el spread ancho que busca el escáner.

**Cuerpo y colas** (cuerpo = operaciones que no perdieron más de un 2 %, colas = sustos de más del 2 %):

| tramo | ops | cuerpo | colas | total | a 30 $ fijo |
|---|---|---|---|---|---|
| hasta el máximo (16-12 12:00 → 18-12 23:38) | 344 | +11,32 $ | 3 sustos: −3,96 $ | +7,36 $ | +1,32 $ |
| desde el máximo | 374 | +11,17 $ | 9 sustos: −26,73 $ | −15,56 $ | −13,82 $ |

- **El cuerpo es idéntico en los dos tramos.** Todo el bajón (de +7,4 $ a −15,6 $, 23 $ de diferencia) se explica por los sustos.
- **Cuánto pesa la concentración del tamaño.** En el total ayudó: −8,2 $ reales frente a −12,5 $ con 30 $ fijos. Las
  operaciones de 80 $ o más (108) ganaron +4,75 $. En el bajón empeoró las cosas solo en 1,7 $ (−15,6 frente a −13,8).
  En cambio, el máximo de +7 % se debió en su mayor parte al tamaño: +7,4 $ reales frente a +1,3 $ con 30 $ fijos, es
  decir, tamaños grandes en operaciones que salieron bien.
  Los dos golpes más caros sí se deben al tamaño. El corto de AXIS del 19-12 a las 00:00 (96,7 $, todo el capital
  porque solo había una moneda activa) se cerró por tiempo a las 4 h con −5,6 % = −5,39 $, más 0,78 $ de funding (lo
  pagaban los cortos, −0,52 % en 2 h). La compra de WOO del 19-12 a las 15:44 (66,9 $) costó −6,87 $. Con 30 $ habrían
  costado unos −1,7 $ y −3,1 $.
- **La v4, con las mismas reglas y 30 $ fijos, hace lo mismo:** +2,6 $ hasta el 18-12 23:38 y −10,2 $ desde entonces.
  No es un defecto propio de la v10.
- **Cambios nuestros:** según el registro (`edge_lab/registry.py`), a la v10 solo le afectó la caída del laboratorio el
  18-12 entre las 20:55 y las 21:55 (no cambió reglas). Ningún cambio de código de la v10 después del 16-12. El
  funding neto de la v10 es de −0,86 $ en total.
- **El vigilante:** hubo pausas de moneda para la v10 (PROS, AXIS ×3, O ×2, WOO, BTW, XDP, INIT, JELLYJELLY). Siempre
  llegan **después** del golpe: la pausa solo impide abrir más, no cierra lo abierto. El corto de AXIS de 96,7 $ se
  abrió 10 min antes de la pausa a024. Las primeras pausas no se respetaron: la v10 abrió 7 veces en PROS durante su
  pausa de 6 h y 34-40 veces en AXIS durante las pausas del 18-12 (todas ganadoras, +1,2 $); un reinicio a las 00:26
  borró además otra. Desde que las pausas sobreviven a los reinicios (`watcher.coin_pauses`), ya no ha vuelto a entrar
  en una moneda pausada. Influencia en el resultado: pequeña.
- **Cuántos sustos se pueden permitir.** La ganancia media del cuerpo es de unos +11 pb y un susto cuesta unos
  −900 pb, así que la v10 empata con un susto por cada ~85 operaciones (1,2 %). Antes del máximo tuvo un 0,9 %; después,
  un 2,4 %; en total, un 1,7 % (12 de 718; con tan pocos casos, el margen de azar va del 0,9 % al 2,9 %). Sus gemelas
  con las mismas reglas: v4 1,7 %, v7 2,5 %, v10_xp 3,7 %, v10_kr 4,3 %. **Con el escáner actual, la tasa de sustos
  está por encima del empate en todas: la familia v4 tiene esperanza negativa**, y la racha buena de los dos primeros
  días encaja con la misma estrategia con suerte en los sustos.
- **Dónde está la pérdida según cuánto dura la operación** (v10, a 30 $):

| duración | ops | a 30 $ | ganadoras | sustos |
|---|---|---|---|---|
| < 1 min | 536 | +14,10 $ | 535 | 1 |
| 1-5 min | 96 | +0,37 $ | 95 | 1 |
| 5-30 min | 54 | −7,89 $ | 51 | 3 |
| > 30 min | 32 | −19,09 $ | 25 | 7 |

  En la v10_xp y la v10_kr pasa lo mismo: más de 30 min = −55 $ y −57 $. Lo que no se cierra en unos minutos es que el
  precio se ha ido en contra y tiende a seguir yéndose.

## 2. Movimiento del precio tras cada entrada (markout)

8.545 entradas de las market_maker* con velas de OKX (todas menos kr y xp). Signo + = a favor de la operación. Se mide
con el cierre de la vela de 1 min que contiene el instante t+k, frente al precio de entrada.

- **A 1 min no hay deriva en contra sistemática.** Mediana −1 pb, media 0 pb; el 51 % va en contra a 1 min (v10:
  mediana −1,1 pb, media +3,8 pb). A 5 min: mediana +8 pb y solo el 44-46 % en contra. Es lo esperable al cobrar medio
  spread, sin selección adversa general.
- **El problema está en las colas.** Percentiles a 60 min: p1 −29 %, p5 −7,7 %, p50 +0, p95 +8,7 %, p99 +30 %.
  Media a 60 min +19 pb; quitando el 5 % de cada cola, +11 pb.
- **Las entradas que acaban en susto ya van mal desde el primer minuto.** Familia v4 (v4, v7, v10, v12; 41 sustos):
  mediana −73 pb a 1 min, −323 pb a 5 min, −514 pb a 15 min, −809 pb a 60 min. El resto (2.118 entradas): −1, +13,
  +9, +15 pb. En el minuto anterior a la entrada, el precio ya estaba +54 pb por encima de una compra (o por debajo de
  una venta, a la inversa) frente a +4 pb en el resto: entra en mitad de un desplome que atraviesa la orden. Es una
  variable de 1 min, ya cubierta por research/mm_entry_timing.py, así que no la he vuelto a probar.
- **Asimetría por lado:** las monedas elegidas cayeron en el periodo. Largos: −149 pb de media a 60 min (mediana −58);
  cortos: +220 pb (mediana +85). Como la ganancia está limitada al spread, los cortos no aprovechan esa caída y los
  largos sí se comen los sustos. En la v10, los largos perdieron −7,13 $ (9 de los 12 sustos) y los cortos −1,08 $.
- **Por moneda** (a 60 min, mediana): WOO −432 pb, AEON −68 pb, BARD −262 pb, OL −84 pb, JELLYJELLY −43 pb; en el otro
  extremo, CP +92 pb, PROS +91 pb, O +85 pb. Las tablas completas salen de `markout.py`.
- **Cortar a los 5 o 15 min si va un 1-5 % en contra** (con el precio de cierre de la vela; es optimista): no mejora de
  forma estable en las dos mitades (v10: con −1 % a 15 min, m1 de +0,45 $ a −3,45 $ y m2 de −12,96 $ a −8,17 $).
  Coincide con lo ya visto en la v5, la v6 y la v8: cortar pronto convierte el cuerpo en pérdida.

## 3. Contexto de las pérdidas grandes (regla fijada arriba)

2.527 entradas únicas, 103 con pérdida > 2 % (35 en la 1.ª mitad y 68 en la 2.ª).

**Resultado: NINGUNA variable cumple la regla** (AUC ≥ 0,62 en las dos mitades).

| variable | AUC m1 | AUC m2 | mediana pérdidas / resto |
|---|---|---|---|
| \|rendimiento 24 h\| de la moneda | 0,72 | 0,59 | 17,4 % / 11,1 % |
| volumen 1 h frente a la media de 24 h | 0,67 | 0,57 | 2,5× / 0,95× |
| rango 4 h de la moneda | 0,66 | 0,58 | 14,5 % / 10,1 % |
| rango 1 h de la moneda | 0,66 | 0,58 | 7,3 % / 4,7 % |
| volatilidad 1 h frente a 24 h | 0,65 | 0,57 | 1,42 / 0,98 |
| \|rendimiento 4 h\| de la moneda | 0,64 | 0,60 | 6,6 % / 4,3 % |
| rango 24 h de la moneda | 0,65 | 0,59 | 31 % / 21 % |
| rendimiento de la moneda con signo según el lado (1/4/24 h) | 0,61-0,64 | 0,47-0,55 | cambia de sentido |
| BTC (rendimiento y rango 1/4/24 h) | 0,49-0,69 | 0,46-0,55 | rango 1 h de BTC: 0,79 % / 0,82 % |
| mercado (7 grandes) | 0,50-0,67 | 0,47-0,53 | igual |
| funding (absoluto / quién paga) | 0,60 / 0,56 | 0,57 / 0,58 | |

- **BTC, el mercado entero y la hora del día no sirven** (AUC ≈ 0,5 en la 2.ª mitad). Hora: el peor bloque de la
  1.ª mitad (00-04 UTC, 5,3 % de sustos) también lo es en la 2.ª (11,5 % frente a una media del 8,1 %), pero con una
  AUC de 0,52: no cumple. Lo que más se repite es que de 00 a 08 UTC hay el doble de sustos (6-7 %) que de 08 a 16
  (2,3 %); me limito a apuntarlo.
- **Lo único con signo constante es lo nerviosa que está la propia moneda** en las 1-24 h previas (AUC de 0,57 a 0,72
  en las dos mitades, siempre por encima de 0,5). Es poco para clasificar entradas una a una.
- **Exploratorio (NO cumple la regla, umbral elegido en la 1.ª mitad y medido en la 2.ª):** no abrir si el rango de 4 h
  de la moneda supera su percentil 70 (~16-18 %), o si \|rendimiento 24 h\| supera ~18-20 %. Lo que se quita pierde
  dinero en las dos mitades y en las cinco versiones medidas:

| versión | m1: lo quitado | m2: lo quitado | m2: lo que queda |
|---|---|---|---|
| v10 | −6,05 $ (3 de 4 sustos) | −10,29 $ (5 de 8) | −2,67 $ |
| v4 | −5,14 $ | −7,25 $ | |
| v3 | −7,14 $ | −8,12 $ | |
| v7 | −5,55 $ | −21,67 $ | +1,40 $ |
| v11 | | −10,41 $ | |

  Pero las versiones comparten entradas (no son pruebas independientes) y lo quitado lo deciden 3-8 sustos. Ni con el
  filtro la v10 llega a positivo en la 2.ª mitad. Es un candidato para una variante con regla fijada antes, no una
  conclusión.

## 4. Otras cosas que explican las pérdidas

1. **La forma de las ganancias es la de recoger monedas delante de una apisonadora:** el 99 % gana unos +11 pb y el
   1,7 % pierde unos −900 pb. El escáner busca spreads anchos, y los spreads anchos están justo en las monedas que dan
   saltos del 10-80 % (INIT +80 % en 2 h, JELLY +12 % en 25 min, WOO, AXIS, O y BTW con funding en el tope). **El
   mismo criterio que da la ganancia trae los sustos.**
2. **El stop de catástrofe del 10 % se ejecuta peor de lo previsto** (−10,2 % a −11,9 %) y la regla del empate
   después de 30 min deja vivas 4 h las operaciones que van mal (AXIS −5,6 %, JELLY −5,5 % por tiempo). Más de 30 min
   = −19 $ en la v10 frente a +14 $ por debajo de 1 min.
3. **size_by_active es una lotería de tamaño:** pone de 1 a 97 $ según cuántas monedas haya activas en ese momento. No
   cambia la esperanza, pero dispara la varianza: el +7 % inicial y los dos peores golpes vienen de ahí.
4. **El funding cuenta en las monedas desbocadas:** −0,78 $ en el único corto de AXIS (cortos pagando −0,5 % cada 2 h,
   señal de cortos apretados a punto de ser exprimidos).
5. **Las gemelas de otros exchanges (xp, kr) tienen más sustos** (3,7-4,3 %), con colas de −55/−57 $ en lo que dura
   más de 30 min, aunque su cuerpo es igual o mejor (+15 pb en xp).

## Propuestas (para que el coordinador decida; no he cambiado nada)

- Variante «v10 con tamaño fijo» (o tope de 1/3 del capital por operación): misma esperanza, sin la lotería de tamaño.
- Variante con filtro de moneda nerviosa (rango 4 h ≥ 16 % o \|rendimiento 24 h\| ≥ 18 % → no abrir), con su regla
  fijada antes y medida desde el despliegue. Es lo más prometedor que sale de aquí, pero solo es un indicio.
- Medir con los datos de la v12 (freno de volatilidad de 30 min) si su freno ya recoge lo mismo: 74 operaciones,
  +1,17 $, 1 susto; todavía no hay datos suficientes.
- Una salida por «inventario atascado» que no sea un stop corto: por ejemplo, cerrar a mercado si a los 5 min el
  precio está por debajo del de entrada **y** la moneda está en tendencia de 1 h en contra. Está sin probar; es una idea.

## Archivos

Scripts: /tmp/claude-0/s/497661298088/scratchpad/agente_b/ (q1.py, q1b.py, q1c.py, markout.py, contexto.py, auc.py,
filtro.py, corte.py, fetch.py, fund.py). Velas: /tmp/claude-0/s/497661298088/scratchpad/agente_b/cache/. Funding:
/tmp/claude-0/s/497661298088/scratchpad/agente_b/funding.json. Variables por entrada:
/tmp/claude-0/s/497661298088/scratchpad/agente_b/contexto.json.
