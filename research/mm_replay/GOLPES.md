# mm-golpes-filtro: filtro de golpes de la v13 con una regresión logística

**Veredicto: NO PASA.** En octubre-noviembre, con el modelo y el umbral congelados y el filtro simulado de verdad dentro del simulador, la v13 con filtro gana bastante menos que sin filtro: +3,9 $ por fase frente a +29,4 $. Además, el filtro quita el 54 % de las operaciones normales, y el límite era < 50 %. Fallan los criterios 1 y 6; los demás se cumplen.

## Qué se hizo (regla de main, sin cambios)

- **Golpe**: operación de A0 / (a) (≥ 5 M$, 12 pb + 2σ60, salida de la v10) con neto < −2 %.
- **Variables**: se calcularon las diez en los dos periodos. Ninguna se sustituyó por otra. Se miden en el segundo de la decisión de cotizar que acabó llenándose:
  - usan el libro hasta ese segundo, que es lo mismo que ve la cotización del simulador;
  - usan solo las operaciones anteriores a ese segundo.
- **Definiciones exactas** (elegidas antes de ver ningún resultado):
  - σ60 y σ300: desviación de los rendimientos de 1 s del precio medio, en pb. Es la misma función que usa el 2σ60 del simulador.
  - ret60, ret300 y ret3600: `mid[i] / mid[i−w] − 1`. Si i < w (principio del día) o falta el precio medio, la referencia es el cierre de la última vela de 1 min terminada antes de t − w. Esto afecta sobre todo a ret3600 en la primera hora de cada día.
  - imb5: (Σ tamaños de los 5 mejores niveles de compra − Σ de los 5 de venta) / suma.
    - Hubo que volver a bajar y reconstruir el libro L2 con un programa nuevo, `cpp/book5`. Su bid y ask coinciden exactamente con los datos ya guardados.
    - Se rehizo para 1150 moneda-días de octubre-noviembre (todos los que podían cotizar; falta 1) y para los 164 moneda-días de agosto-septiembre con operaciones de A0.
  - OFI60: (volumen comprador − vendedor) / (suma) de las operaciones de los 60 s anteriores. Es un cociente entre −1 y 1, no una cantidad en $; así se puede comparar entre monedas. Al empezar el día la ventana solo cubre lo que hay desde las 00:00.
  - spread interior en pb (spread − 2 ticks).
  - lvol24 = log10 del volumen de 24 h del escáner.
  - lvolchg = log(volumen de la última hora / (volumen de las 24 h anteriores / 24)), con las velas.
    - Falta en el 8,6 % de las entradas de agosto-septiembre y en el 0,8 % de las de octubre-noviembre: monedas con menos de 25 h de historia.
    - Los valores que faltan se rellenan con la media del entrenamiento.
  - Las variables con dirección (ret*, imb5, OFI60) se orientan al lado de la entrada: positivo = a favor de la posición.
- **Modelo**: una sola regresión logística (K = 1) con las variables estandarizadas, ajustada por máxima verosimilitud sin penalización. Se entrenó con las 3659 entradas de A0 de agosto-septiembre (las 4 fases juntas), de las que 63 fueron golpes (1,72 %).
- **Umbral**: el que más $ da en agosto-septiembre quitando como mucho el 30 % de las entradas.
  - Sale p > 0,0205, que quita el 26,4 % de las entradas.
  - Con la cuenta a posteriori, los $ por fase pasan de −5,06 a +8,48.
- **Filtro dentro del simulador**: con `Policy.gate_thr`, el simulador no pone (o retira) cada segundo la orden del lado cuya probabilidad de golpe supera el umbral. Así la cotización siguiente puede llegar antes. La probabilidad se calcula por segundo, moneda y lado.

## Coeficientes (variables estandarizadas)

| variable | coef. | e.e. |
|---|---|---|
| constante | −4,134 | 0,137 |
| σ60 | +0,044 | 0,239 |
| σ300 | +0,193 | 0,133 |
| ret60 | +0,032 | 0,118 |
| ret300 | +0,019 | 0,124 |
| ret3600 | −0,095 | 0,133 |
| imb5 (a favor) | **−0,298** | 0,127 |
| OFI60 (a favor) | −0,034 | 0,133 |
| spread interior | −0,088 | 0,212 |
| log vol. 24 h | +0,117 | 0,117 |
| log cambio de vol. 1 h | −0,227 | 0,149 |

Solo imb5 se separa del cero, a unos 2,3 errores estándar: si el libro de 5 niveles está en contra, hay más golpes. Son 63 golpes, que son unos 16 distintos repetidos en las 4 fases, así que el modelo es débil.

## Resultados

En las tablas, mes 1 y mes 2 son agosto y septiembre en el entrenamiento, y octubre y noviembre en la prueba.

### Agosto-septiembre (entrenamiento; con el filtro simulado de verdad)

| versión | ops/fase mes 1 | mes 2 | neto mes 1 | neto mes 2 | ×1,5 mes 1 | ×1,5 mes 2 | $ mes 1 | $ mes 2 | golpes | t diaria (días) |
|---|---|---|---|---|---|---|---|---|---|---|
| sin filtro | 348 | 567 | +0,046 % | −0,001 % | +0,025 % | −0,021 % | +3,13 | −8,20 | 1,72 % | −0,92 (56) |
| con filtro | 349 | 516 | +0,045 % | −0,028 % | +0,025 % | −0,049 % | +8,11 | −9,33 | 1,39 % | −1,23 (54) |

AKE no opera en agosto-septiembre, así que «sin AKE» da lo mismo.

Ojo: en la simulación con filtro de este periodo, imb5 solo está en 164 de los 10 309 moneda-días que podían cotizar, porque solo se rehízo el libro donde A0 operó. En el resto, imb5 = media. Por eso esta fila es solo orientativa. El umbral se eligió, como dice la regla, con las entradas de A0, y ahí imb5 está completo.

### Octubre-noviembre (la prueba, una sola vez; modelo y umbral congelados; imb5 completo)

| versión | ops/fase oct | nov | neto oct | neto nov | ×1,5 oct | ×1,5 nov | $ oct | $ nov | golpes | t diaria (días) |
|---|---|---|---|---|---|---|---|---|---|---|
| (a) sin filtro | 72 | 322 | +0,243 % | +0,151 % | +0,223 % | +0,130 % | +6,44 | +22,91 | 0,95 % | 6,29 (29) |
| (a) sin filtro, sin AKE | 72 | 198 | +0,243 % | +0,059 % | +0,223 % | +0,039 % | +6,44 | +2,62 | 1,39 % | 6,05 (28) |
| **(a) con filtro** | 123 | 204 | +0,045 % | +0,036 % | +0,025 % | +0,016 % | +2,16 | +1,78 | 0,76 % | 3,51 (26) |
| (a) con filtro, sin AKE | 123 | 183 | +0,045 % | +0,023 % | +0,025 % | +0,003 % | +2,16 | +1,51 | 0,82 % | 3,26 (25) |

Cuenta final por fase: sin filtro, 128,1-130,7 $; con filtro, 103,2-105,3 $.

Criterios:

| criterio | resultado |
|---|---|
| 1. más $ con filtro que sin filtro en oct y nov | ✘ (2,16 < 6,44 y 1,78 < 22,91) |
| 2. neto > 0 en los dos meses | ✔ |
| 3. t ≥ 2,6 | ✔ (3,51) |
| 4. ≥ 150 operaciones | ✔ (327 por fase) |
| 5. > 0 sin AKE | ✔ |
| 6. quita < 50 % de las normales | ✘ (54 %) |

### Matriz de aciertos y fallos (sobre las entradas sin filtro, con el umbral congelado)

| periodo | golpe filtrado | golpe que pasa | normal filtrada | normal que pasa |
|---|---|---|---|---|
| ago-sep (dentro de la muestra) | 30 | 33 | 935 | 2661 |
| oct-nov (prueba) | 3 | 12 | 840 | 720 |

En octubre-noviembre solo caza 3 de 15 golpes y quita 840 de 1560 normales (54 %). Las operaciones que filtraría ganaban de media +0,250 %, y las que pasan, +0,072 %. Es decir, quita justo las buenas.

## Por qué falla (descriptivo)

- **El modelo no se traslada a otro periodo.** En octubre-noviembre las entradas tienen, en unidades del entrenamiento:
  - volumen de 24 h 2,3 desviaciones más alto,
  - σ unas 1,0 más alta,
  - spread 1,5 más ancho.
- **Lo que pesa es el volumen, no el libro.** El coeficiente positivo del volumen y de σ300 empuja la probabilidad por encima del umbral. El umbral está muy bajo (2 %), porque la tasa de golpes de partida es del 1,7 %.
- **Se lleva por delante a AKE.** Filtra el 98 % de las operaciones de AKE, que era la moneda ganadora de noviembre, frente al 33 % del resto.
- **No está claro que la idea esté muerta.** La única señal sólida, el libro de 5 niveles en contra, no basta para compensar esto. Con solo unos 16 golpes distintos para entrenar, una regresión de 10 variables no da para más.

## Archivos (todo en agente_c/; el repo no se ha tocado)

Nuevos:
- `research/golpes.py`: variables, simulación con y sin filtro, entrenamiento, elección del umbral e informe. Se ejecuta con `golpes.py baseline-as | baseline-on | train | gate-as | gate-on | feat-on | report`.
- `research/hist_l5.py`: baja el L2, saca la suma de los 5 niveles por segundo y borra el crudo.
- `cpp/book5.cpp` y su compilado `cpp/book5` (`g++ -O2`).

Cambiado:
- `research/mm_replay.py`:
  - `Policy.gate_thr` y `Sim.gate` (+ contador `gate_blocked`), en `_quote_flat`.
  - Sin filtro, los resultados son idénticos a los de antes: A0 de agosto-septiembre repite 937/895/948/879 operaciones, y (a) de octubre-noviembre repite +0,243 % / +0,151 %.
  - Los tests pasan: 10 de 10.

Datos y resultados en `agente_c/golpes/`:
- `model.pkl`, `sim_{as,on}_{base,gate}.pkl`, `feat_on.pkl` y `report.pkl`.
- `l5_on/` y `l5_as/`: imb5 en npz.
