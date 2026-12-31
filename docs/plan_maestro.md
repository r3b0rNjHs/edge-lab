# Plan maestro: de 100 € a un sueldo (31-12-2026)

Petición del usuario: «cómo podemos hacer para tener esas ganancias que nos permita que sea como un trabajo para mí… quiero certezas,
cálculos, que mires todo bien». Cálculos: `research/apalancamiento_acciones.py` (§201), §202 de RESULTS y los scripts de esta página.

## 1. Lo que tenemos de verdad (después de 274 ideas)

| Motor | Qué es | Evidencia | Cuánto da | Cuánto dinero cabe |
|---|---|---|---|---|
| **Micro v16** | Órdenes «solo maker» en monedas con spread ancho | Simulador, 4 tramos (198 días de 2026): t por días 3,36; papel en vivo desde el 27-12 | +0,16 %/día de media, pero 2 de 4 tramos planos; peor día −7,5 % | **Poco: unos pocos miles de $ por mercado** (§188) |
| **7 de acciones** | IBS/reversión al cierre en perpetuos de acciones | 15 años de datos, Sharpe ≈ 1,0 con el filtro; papel desde el 14-12 | +9 a +16 %/año a 1-1,5× | **Mucho**: Nasdaq 300 M$/día (SMH y BABA, 0,8 M$) |
| Sucesos (listados OKX EEA, desbloqueos…) | Operaciones sueltas tras un anuncio | Pasan con historia, pocos casos al año | Irregular | Medio |

Lo demás (127 descartadas, la mayoría de las 63 «probadas») no tiene ventaja que aguante. **Las micro y las acciones no se mueven
juntas** (correlación diaria −0,13 en los 137 días comunes): juntas dan una cuenta más estable que cada una sola.

## 2. Por qué 1× sí y 10× no (con nuestros datos)

Cartera de las 7 con filtro, 2011-2026, 20 pb por operación, funding 5 %/año. Capital final de 100 € en 15 años (y peor caída):

| Apalancamiento | Ventaja entera (lo que dice el pasado) | Ventaja a la mitad (lo normal en vivo) | Ventaja a un cuarto |
|---|---|---|---|
| 1× | 418 (−16 %) | 195 (−34 %) | 134 (−44 %) |
| 1,5× | 799 (−23 %) | 255 (−47 %) | 144 (−58 %) |
| 2× | 1.462 (−30 %) | 320 (−58 %) | 149 (−70 %) |
| 4× | 9.666 (−55 %) | 462 (−85 %) | 101 (−92 %) |
| 8× | 71.920 (−89 %) | 164 (−99 %) | 8 (−100 %) |
| 10× | 56.205 (−95 %) | **28 (−100 %)** | **1 (−100 %)** |

Tres razones, de más a menos importante:
1. **No sabemos cuánta ventaja hay de verdad.** Con poco apalancamiento, si la ventaja es la mitad, ganas menos. Con mucho, si es la
   mitad, lo pierdes todo. El apalancamiento «óptimo» depende de la ventaja real, y equivocarse por arriba es mucho peor que por abajo.
2. **Las pérdidas se comen más de lo que parece.** Perder un 50 % pide un +100 % para volver. Con 10×, un mal mes del −5 % es un −50 %.
3. **Días de golpe.** Desde 2011, SOXL cayó más de un 10 % en un día 309 veces; Tesla, 62; Intel, 26; QQQ, 2. A 10×, una caída del 10 %
   liquida la posición entera: con 10× hubo 48 liquidaciones en el periodo.

**En las micro es peor aún** (§176): una orden 10 veces más grande no se llena 10 veces más (lo que pasa por ese precio es lo que es),
pero cuando sale mal, sale mal entera. Lo ganado apenas crece y lo perdido se multiplica.

**Conclusión:** apalancamiento bajo (1-1,5×, 2× como mucho) donde escala (acciones) y ninguno en las micro.

## 3. El cálculo del sueldo (Monte Carlo, 5.000 futuros por caso)

Mitad de la cuenta en micro (hasta su tope de capacidad), el resto en las 7 de acciones a 1,5×. Tres escenarios:
- **Optimista**: todo sale como en el simulador y el pasado; las micro admiten 3.000 €.
- **Prudente**: la ventaja real es la mitad en los dos motores; las micro admiten 1.000 €.
- **Pesimista**: las micro no funcionan en real; las acciones dan un cuarto de su ventaja.

Capital a los 10 años (p10 · mediana · p90) y riesgo:

| Escenario | Empezando con | Aportando | Aportado en total | 10 años | P(≥ 100.000 €) | P(caída ≥ 30 % por el camino) |
|---|---|---|---|---|---|---|
| Optimista | 100 € | 0 | 100 € | 11.060 · 15.053 · 20.827 | 0 % | 0 % |
| Optimista | 100 € | 200 €/mes | 24.300 € | 66.272 · 92.108 · 137.734 | 39 % | 1 % |
| Optimista | 100 € | 500 €/mes | 60.600 € | 119.924 · 169.398 · 257.920 | 98 % | 1 % |
| Prudente | 100 € | 0 | 100 € | 1.231 · 1.763 · 2.550 | 0 % | 0 % |
| Prudente | 100 € | 200 €/mes | 24.300 € | 33.090 · 46.096 · 68.915 | 1 % | 6 % |
| **Prudente** | **100 €** | **500 €/mes** | **60.600 €** | **75.448 · 106.177 · 159.852** | **59 %** | **10 %** |
| Prudente | 5.000 € | 500 €/mes | 65.500 € | 83.081 · 118.829 · 182.972 | 72 % | 11 % |
| Pesimista | 100 € | 500 €/mes | 60.600 € | 64.345 · 90.641 · 136.134 | 37 % | 25 % |

Lo que dicen:
- **Sin aportar, no hay sueldo** en ningún escenario: el % alto de las micro solo vale con poco dinero (capacidad).
- **Lo que decide es la combinación de aportar + no romper la cuenta.** Con 500 €/mes, en el escenario prudente la mediana pasa de
  100.000 € a los 10 años: a un 12 % al año, unos 1.000-1.200 €/mes sin tocar el capital. En el optimista llega antes (~7-8 años).
- Empezar con 5.000 € en vez de 100 € adelanta poco (+12.000 € de mediana): **la constancia pesa más que el empujón inicial.**
- Ni en el pesimista se pierde lo aportado en la mediana (90.641 € frente a 60.600 €), aunque 1 de cada 4 caminos pasa por una caída ≥ 30 %.

**La palanca que más movería estas cifras es la capacidad de las micro** (pasar de 1.000 € a 10.000 € que rindan como ahora): más
mercados legales, capas de órdenes y el trabajo `capital-v16-1` del VPS. Es la investigación con más valor esperado.

## 4. Las puertas: cuándo poner más dinero

Nada se apalanca ni se aporta sin pasar la puerta anterior. Cada puerta tiene números, no sensaciones.

| Fase | Cuándo | Dinero | Qué se hace | Puerta para pasar a la siguiente |
|---|---|---|---|---|
| **0. Papel** | Ahora → revisiones del 26-30/01 | 0 € real | Todo en papel; prueba real pequeña ya conectada (v16 X-Perps prueba) | v16 en X-Perps: ≥ 30 días, t por días ≥ 2, caída ≤ 10 %; la cuenta de prueba cuadra con el papel |
| **1. Real pequeño** | Febrero-abril 2027 | 100-300 € | v16 en X-Perps a 1× + las acciones aprobadas a 1× | 90 días reales: rentab. > 0, caída ≤ 15 %, real y papel se separan < 30 %, cero fallos de órdenes sin explicar |
| **2. Aportar** | Mayo-octubre 2027 | +200-500 €/mes, micro hasta 1.000 € | Acciones a 1,5× (§201) | 6 meses: micro gana más € con más capital (no solo %); acciones dentro de su rango |
| **3. Escalar** | Desde noviembre 2027 | Aportes; micro hasta su capacidad medida | Más mercados de micro; terceras estrategias si aprueban | 12 meses reales; decidir objetivo de retirada |

**Frenos que siempre están:** cuenta −20 % desde su máximo → todo parado y revisión. Un motor −15 % de su parte → ese motor parado.
Nunca más de 2× en acciones ni más de 1× en micro. Nunca apalancar algo que no tenga 90 días en real.

## 5. Qué investigar ahora (por valor esperado)

1. **Capacidad de las micro** (lo que más mueve el plan): resultado de `capital-v16-1`; `mm-capas-tamano` y `mm-cola-tamano`; la v16 en
   Kraken, contado y Hyperliquid (ya en papel desde el 30-12).
2. **Una tercera pata que no se parezca a las otras dos**: listados del contado de OKX Europe (papel, +3 % por suceso); funding de acciones
   en Kraken (casi pasa, solo falla la t con 44 semanas: repetir con más semanas); «dinero nuevo» en BTC semanal (indicio en las dos mitades).
3. **Que el dinero parado rinda**: la parte que no usa ninguna estrategia (la mayoría del tiempo) en algo sin riesgo de mercado.
4. **Comprobar los costes reales** de las 7 de acciones en Hyperliquid y X-Perps con las primeras operaciones de papel: decide 1,5× o 1×.

## 6. Lo que este plan no promete

- Los números salen de 15 años de acciones y de **solo 198 días simulados de micro**. El escenario prudente existe por eso.
- Las 7 de acciones se eligieron mirando el pasado (§199); el papel en vivo lleva 1-3 operaciones cada una.
- Un año malo del mercado puede tocar a la vez a las 7 (son casi todas tecnológicas): por eso el freno del −20 %.
