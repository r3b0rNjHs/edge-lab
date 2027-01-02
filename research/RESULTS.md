# Resultados de la investigación (diciembre 2026)

Todo se puede reproducir:

```bash
bash research/download_data.sh                      # datos públicos de data.binance.vision
python research/funding_stats.py && python research/funding_backtest.py
python research/trend_btc_eth.py
python research/short_term.py
python research/multi_asset_trend.py && python research/robustness.py
python research/seasonality.py
```

Supuestos comunes: comisiones y deslizamiento **supuestos** (no medidos), precios de Binance como referencia
del mercado, decisiones tomadas siempre con datos del periodo anterior (sin mirar al futuro).

## 1. Arbitraje de funding (contado largo + perpetuo corto)

Funding bruto anualizado sobre el nominal (BTC): 2021 30,6% · 2024 11,9% · 2025 5,1% · **2026 3,4%**.
Neto sobre capital (50-67% de eficiencia por el límite 2:1 en España, costes incluidos): **2026 ≈ 1,6-2,1%**,
por debajo de las Letras del Tesoro (3,07%). Entrar/salir según el funding reciente **empeora** el resultado.
**Descartada por ahora.**

## 2. Trading de corto plazo (velas de 1 h y 5 min)

Rebote RSI, Bollinger, ruptura, cruce de medias y entradas aleatorias en BTC/ETH, 2023-2026 (1 h) y 2025-2026 (5 min).
Sin comisiones casi no superan a operar al azar (0,00-0,2% por operación). Con 0,1% por lado todas pierden;
en 5 min pierden entre el 73% y el 100%. **Descartado.** Coincide con la literatura: 97% de los day traders
persistentes pierden (Chague et al., Brasil) y 4 de 6 IAs perdieron en Alpha Arena (2025).

## 3. Tendencia multi-activo con control de volatilidad (base de `edge_lab/strategies/trend.py`)

17 monedas, incluidas LUNA, FTT y MATIC (quebradas o retiradas) para reducir el sesgo de supervivencia.
Comisión + deslizamiento 0,3% por operación. Julio 2018 – noviembre 2026:

| | Estrategia | Mantener BTC | Mantener las 17 |
|---|---|---|---|
| Rentabilidad anual | 28% | 30% | 37% |
| Peor caída | **-30%** | -77% | -83% |
| Peor mes | -10% | -37% | -43% |
| Sharpe | **1,13** | 0,74 | 0,80 |

Por año: 2018 -5% · 2019 +15% · 2020 +79% · 2021 +132% · 2022 -1% · 2023 +39% · 2024 +37% · 2025 -6% · 2026 -1%.
Robustez: 27 combinaciones de parámetros, todas positivas en el periodo completo y en 2023-2026; con comisión
doble, 26% anual. Simulación de 10.000 años (bloques de 30 días): 19% de probabilidad de perder en 12 meses
si el futuro se parece a 2018-2026; **66%** si se parece a los últimos 2 años. Invertida de media el 25% del tiempo.

## 4. Hora mágica 21:00-23:00 UTC (base de `edge_lab/strategies/night_hour.py`)

Publicada en 2022 (Quantpedia; Padysak y Vojtko) con datos 2015-2022. **Verificada aquí fuera de muestra**
(2023-2026, datos que el estudio no vio), manteniendo BTC/ETH solo esas 2 horas al día:

| Comisión por lado | BTC | ETH |
|---|---|---|
| 0% | +25% anual | +36% anual |
| 0,02% (maker en perpetuos) | +8% | +17% |
| 0,04% | -7% | +1% |
| 0,10% | -40% | -35% |

Bruto por año BTC: 2023 +26% · 2024 +47% · 2025 +35% · **2026 -4%** (ETH 2026: -2%). Peor caída bruta -11% (BTC).
Viable solo con órdenes límite y comisión de maker; 2026 sugiere que el efecto puede estar debilitándose.
Por eso se prueba en papel con ejecución realista antes de arriesgar dinero.

## 5. Ruptura de volatilidad (base de `edge_lab/strategies/breakout.py`) — `research/breakout.py`

Regla de Larry Williams: comprar si el precio supera apertura + k × (máximo − mínimo de ayer), solo si el cierre
de ayer está por encima de su media de 20 días, y vender al cierre del día. Costes de perpetuos con taker:
0,05% + 0,03% de deslizamiento al entrar y 0,05% al salir.

| Prueba (k = 0,6, con filtro) | Rentab. anual | Peor caída |
|---|---|---|
| BTC 2018-2022 (diseño) | 33% | −23% |
| BTC 2023-2026 (fuera de muestra) | 12,8% | −22,6% |
| ETH 2023-2026 | 25,4% | −11,9% |
| 14 monedas a partes iguales 2023-2026 | 10,2% | −16,8% |
| Igual, sin filtro de tendencia | 4,5% | — |
| Igual, con el doble de costes | 2,3% | — |

Por años (14 monedas): 2023 +18,6%, 2024 +42,1%, 2025 −11,8%, 2026 −1,7%. Funciona con k de 0,5 a 0,8.
**Conclusión:** candidata razonable pero sensible a los costes y más débil en monedas no usadas para diseñarla.
Se prueba en papel solo en BTC y ETH (las más líquidas, donde el deslizamiento es menor).

## 6. Microtransacciones / market making (base de `edge_lab/strategies/market_maker.py`)

No se puede probar con datos históricos públicos (haría falta el libro de órdenes completo), así que es un
experimento en vivo. Las dos comisiones de maker suman 0,04%, por lo que solo puede funcionar donde el spread
es mayor: en BTC y ETH es de 0,0002-0,0007% (imposible competir), pero en monedas medianas con el precio
"atascado" en el salto mínimo es de 0,05-0,12% (spreads en vivo en OKX el 14-12-2026: ADA 0,081%, PI 0,068%,
WLD 0,048%). El riesgo es la selección adversa: te ejecutan justo cuando el precio va en tu contra. El
laboratorio mide exactamente eso: spread al entrar frente a lo ganado de verdad.

### 6b. Diagnóstico de la v1 y diseño de la v2 (14-12-2026) — `research/mm_diagnose.py`

La v1 se detuvo por el freno (−20,06 $ en 2,9 h, 708 operaciones; PI −17,1 $). Resultados en el VPS:

- **Selección adversa inmediata:** 1 s después de cada entrada el precio estaba −0,02/−0,03 % en contra, frente a
  un medio spread esperado de +0,024/+0,042 %. Al estar al final de la cola solo nos ejecutaban cuando el nivel se
  agotaba, justo antes de moverse el precio.
- **Ningún filtro lo arreglaba:** por terciles de spread, flujo de 10 s o volatilidad de 60 s, todos −0,08/−0,10 %.
- **No perseguir el precio ayudaba pero no bastaba:** cierre fijo esperando 10 min, ADA −0,036 %, WLD −0,055 %.
- **Comisiones 4,64 $ y stops 6,8 $ (PI).** Muchas operaciones cerraron con bruto 0 (la orden de cierre perseguía
  el precio hasta la entrada) y la comisión las convertía en pérdida.

v2: un tick por dentro del spread (primeros de la cola), solo con spread interior ≥ 12 pb (3× comisiones) y
≥ 5 M$/día, elegidas por regla fija; cierre fijo nunca por debajo de entrada + comisiones; salida a mercado a los
10 min o con −1 %; pausa de 5 min tras perder. En el momento de diseñarla, **ningún perpetuo cumplía la regla**;
el escáner mide cuánto tiempo hay oportunidades.

## 7. Proveedor de liquidez en Uniswap v3 (base de `edge_lab/strategies/liquidity.py`)

En vez de pagar comisiones, cobrarlas: depositar ETH y USDC en un fondo y llevarse parte de la comisión de cada
compraventa. El riesgo es la pérdida impermanente: el fondo te vende lo que sube y te compra lo que baja.

- Estudio de Topaze Blue y Bancor (2021, 17 fondos, 43 % del dinero de Uniswap v3): el **49,5 %** de los
  proveedores perdía frente a simplemente guardar sus monedas, y en el 80 % de los fondos la pérdida impermanente
  superaba las comisiones.
- Análisis académico (arXiv 2205.08904): cuanto más estrecho el rango, más rápido crece la pérdida impermanente.
- La variante cubierta (corto en perpetuos del mismo tamaño que el ETH de la posición) es una idea conocida,
  pero no hay estudios publicados con sus resultados: por eso se prueba.

**Medición propia del 14-12-2026 (5 minutos, en directo):** el WETH/USDC 0,3 % de Uniswap en Base, que DefiLlama
daba con 73 M$ depositados, 32 M$ de volumen diario y un 40 % anual, **no tuvo ni una compraventa** (precio y
comisiones acumuladas sin cambios). Los fondos al 0,05 % (Uniswap y PancakeSwap) sí: su ritmo de comisiones
equivalía a un 50 % anual con rango ±20 % y a un 95 % con ±10 %, en una ventana de 5 minutos con movimiento de
precio (muy ruidoso, y sin restar la pérdida impermanente). Lección: no fiarse de las rentabilidades que publican
las webs de estadísticas; el laboratorio mide sobre el fondo real.

## 8. Tercera ronda (14-12-2026): rejilla, arbitraje entre exchanges y liquidaciones

- **Rejilla:** en el fondo es lo mismo que ser proveedor de liquidez (vende al subir, compra al bajar): gana en
  mercados laterales y pierde en tendencias. Se prueba junto a la liquidez ±20 % con el mismo rango.
- **Arbitraje entre exchanges:** primera medición (2 min por REST): la diferencia media entre OKX, Kraken y
  Bitvavo es de ±0,01 %, mientras que las dos comisiones de taker suman 0,35-0,65 %. El mejor margen neto visto
  fue −0,33 %. Se deja midiendo 30 días por WebSocket para ver si aparecen huecos puntuales (p. ej. en caídas
  bruscas). Comisiones de nivel base: OKX 0,10 %, Kraken 0,40 %, Bitvavo 0,25 %.
- **Cascadas de liquidaciones:** hipótesis y método fijados en `edge_lab/liquidations.py` antes de tener datos.

## 9. Ideas descartadas en la segunda ronda — `research/other_ideas.py`

| Idea | Resultado |
|---|---|
| Saltarse el jueves / solo lunes y miércoles | Parecía bueno, pero es sobre todo exposición al mercado, sale de minar datos y tiene caídas grandes |
| Rebote tras caídas fuertes de 1 h | Inconsistente fuera de muestra |
| Par BTC/ETH (reversión a la media) | Negativo después de costes |
| Reversión y momentum semanal entre monedas | Negativos en 2023-2026 |
| Carry de funding en altcoins (cubierto) | ~2% anual: menos que una Letra del Tesoro |
| Funding extremo como señal contraria | Al revés: tras funding alto el precio sigue subiendo (momentum), no da señal contraria útil |

## 10. Otras ideas revisadas

| Idea | Conclusión |
|---|---|
| Momentum transversal (Liu y Tsyvinski; factor CTREND) | El factor más sólido en cripto, a semanas/meses: ya incluido en la tendencia |
| Efecto de cambio de vela (15 min) | Real pero ~0,006%/min: inviable con comisiones de particular |
| Desequilibrio del libro de órdenes | Predice segundos; se debilita fuera de muestra; terreno HFT |
| Cascadas de liquidación | Un estudio de 2026 no encuentra señal fiable caso a caso: se graban datos para investigarlo |
| Mercados de predicción | Polymarket y Kalshi bloqueados en España desde mayo de 2026 |
| Memecoins / sniping | Competencia con bots MEV en el mismo bloque; la mayoría de tokens son estafas |

Las estrategias publicadas pierden de media un 33-44% de su rendimiento tras publicarse (Quantpedia), y el
paper trading se parece más a la realidad que los backtests (arXiv 2609.34510): de ahí este laboratorio.

## 11. Reglas ICT / Smart Money Concepts (14-12-2026) — `research/ict.py`, `ict_timeframes.py`, `ict_cme.py`

Reglas escritas de forma objetiva: FVG (borde o mitad, R 1,5/2/3), OTE (retroceso 61,8/70,5/78,6 % tras ruptura de
estructura), barrida del máximo/mínimo del día anterior + FVG, y SMT entre BTC/ETH/SOL; con y sin sesgo de
temporalidad mayor y killzones. Simulación conservadora (límite solo si se atraviesa, stop antes que objetivo).

- **Control:** entradas al azar pierden −0,18 R, exactamente las comisiones: el simulador no está sesgado.
- **Cripto 5 min (2021-2026, 444 variantes): ninguna gana** en ninguno de los dos periodos. Sin comisiones, las
  reglas rinden entre −0,05 y +0,08 R: lo mismo que el azar. En 5 min los stops son tan cortos (0,2-0,8 %) que las
  comisiones cuestan 0,06-0,2 R por operación.
- **15 min, 1 h y 4 h:** con stops mayores las comisiones pesan menos, pero el bruto sigue alrededor de 0. Algunos
  positivos sueltos (SOL 4h FVG +0,16/+0,05 R; ETH 15m barrida +0,06/+0,01 R) están dentro del ruido esperable
  tras probar ~40 combinaciones (error típico ≈ 0,07 R).
- **Futuros CME (Nasdaq, S&P 500, oro; 1h 2 años y 5m 60 días)** con comisiones de micro futuros (~0,002 %): el
  bruto también ronda 0 (casi todo dentro de ±1,5 errores típicos). Oro 1h FVG +0,10 R ± 0,07, pero el mismo
  patrón en el oro de Binance (12 meses) da −0,09 R.

Conclusión: las reglas ICT no tienen ventaja medible antes de costes en ningún mercado ni escala probados.

## 12. Índices de EE. UU. y oro con micro futuros del CME (14-12-2026) — `research/indices.py`

Coste de un micro futuro en Interactive Brokers ≈ 0,0075 % por operación completa (20 veces menos que en cripto).
Se descuenta además la financiación implícita del futuro (tipo a corto − dividendo) por día natural.

| Estrategia | Resultado |
|---|---|
| **Deriva nocturna** (16:00 → 9:30 NY) | QQQ +10,5 %/año neto (t = 4,0) frente a +10,3 % comprando y manteniendo, con peor caída −36 % frente a −83 %. IWM +9,7 % (t = 3,9), GLD +8,2 % (t = 3,1), SPY +5,4 % (t = 3,2). La sesión de día, neta, pierde en los cuatro |
| Cartera nocturna QQQ+IWM+GLD (2005-2026) | **+8,8 %/año, Sharpe 0,90, peor caída −20 %** (mantener: +11,9 %, Sharpe 0,77, −39 %). Por periodos: 2005-12 +8,9 %, 2013-19 +6,1 %, 2020-26 +11,6 %. Año malo: 2022 |
| Cambio de mes (últ. día → 3.er día) | SPY +4,0 %/año invertido solo el 14 % del tiempo (t = 3,5), pero por subperiodos t = 1,4 y 2,0: débil |
| Momentum intradía (Gao et al. 2018), 2024-26 | Pierde: SPY −4 %/año, QQQ −3,8 %, aciertos 48 % |

La deriva nocturna es la ventaja mejor documentada encontrada en todo el proyecto (25 años, cuatro mercados,
estable por décadas). No es una máquina de hacer dinero: rinde algo menos que mantener, pero con la mitad de
caída; con apalancamiento moderado (los futuros lo permiten) el riesgo se puede subir de forma controlada.

## 13. Rejilla con escalones de 0,1 % a 2 % (14-12-2026) — `research/grid_spacing.py`

BTC, ETH y SOL, velas de 5 min 2021-2026, rango ±20 %, rehecha tras 1 h fuera de rango.

- **Cuanto más finos los escalones, peor**: con 0,1-0,2 % (microtransacciones) pierde en los tres mercados
  (BTC −4 %/año, ETH −22 %, SOL −13 % en perpetuo; −27 a −51 % en contado). Las comisiones y los cruces en contra
  se comen el margen de cada ciclo.
- Con escalones de 1-2 % el resultado sigue de cerca al mercado (BTC +14/+20 %/año, ETH +5/+9 %, SOL +53/+57 %
  frente a mantener +13 %, +15 % y +93 %), con caídas del −46 al −87 %: es sobre todo exposición a la moneda, no
  una ventaja propia. En perpetuo faltaría restar el funding de la parte comprada (~5-10 %/año en mercados alcistas).

## 14. Venta de opciones sobre el S&P 500 (14-12-2026) — `research/options_vrp.py`

Índices de estrategia de Cboe (gratuitos), con 0,5-1,5 %/año de costes estimados:

| Desde 2007 | Anual | Sharpe | Peor caída |
|---|---|---|---|
| PUT (vender put mensual, sin apalancar) | +6,5 % | 0,41 | −37 % |
| WPUT (semanal) | +2,6 % | 0,14 | −29 % |
| BXM (covered call) | +5,2 % | 0,32 | −41 % |
| CNDR (cóndor, riesgo limitado) | −0,2 % | −0,18 | −28 % |
| SPY (mantener) | +10,4 % | 0,52 | −55 % |

Desde 2016: PUT +7,5 % (Sharpe 0,45) frente a SPY +14,0 % (0,70). La prima existe, pero tras costes rinde menos
que mantener el índice y no mejora el Sharpe; las versiones con riesgo limitado (cóndor, mariposa) pierden.
Crisis: PUT −35 % en 2008 y −29 % en 2020.

## 15. Rotación entre criptomonedas (momentum transversal) — `research/crypto_rotation.py`

16 monedas (incluidas LUNA, FTT y MATIC), semanal, ventanas 7-60 días, top 3/5, solo largo o largo-corto.
Diseño 2019-2022: +93 a +228 %/año (mercado alcista). **Validación 2023-2026: de −20 a +13 %/año**, frente a
BTC +39 %/año; largo-corto negativo en casi todas. No se sostiene.

## 16. Basis con futuros trimestrales — `research/basis.py`

Comprar contado y vender el futuro trimestral de Binance (2021-2026), con 0,27 % de costes por trimestre:
BTC +6,2 %/año de media neta (0 trimestres negativos de 23), ETH +5,8 % (2 negativos, −0,9 y −2 %). Muy variable:
+16 a +23 % anualizado en los trimestres de euforia (2021 T2, 2024 T1-T2), +1-4 % en 2025-2026, por debajo de
las Letras del Tesoro. Útil solo de forma oportunista (entrar cuando el basis anualizado supere claramente a las
Letras) y con riesgo de contraparte del exchange.

## 17. Sentimiento: índice de miedo y codicia (alternative.me) — `research/sentiment_fng.py`

Rentabilidad media de BTC a 30 días según el índice del día:

| Tramo | 2018-2022 | 2023-2026 |
|---|---|---|
| Miedo extremo (< 20) | +5,4 % | +2,9 % |
| Miedo (20-40) | −0,9 % | +2,3 % |
| Neutral | +2,9 % | +4,5 % |
| Codicia (60-80) | +5,2 % | +4,1 % |
| Codicia extrema (> 80) | +27,5 % | +0,9 % |
| Todos los días | +3,8 % | +3,6 % |

Ningún tramo se repite de un periodo al otro. "Comprar con miedo" (< 25, mantener 30 días): −21 %/año y −9 %/año
frente a BTC +13 % y +39 %. El sentimiento diario agregado ya está en el precio.

## 18. Funding en Hyperliquid (14-12-2026) — `research/hl_fetch.py`, `hl_funding.py`, `hl_funding_long.py`

Datos: 112 mercados de Hyperliquid (86 del dex xyz: acciones, índices, materias primas; 20 cripto), funding
horario desde 2025-07 (xyz desde su lanzamiento, oct-2025) y velas diarias. Diseño hasta 2026-06-30,
validación desde 2026-07-01. Costes: 0,09-0,10 % por lado en xyz y 0,045-0,06 % en cripto.

- El funding es grande y bastante persistente (correlación día a día ~0,3 en xyz, ~0,7 en cripto): hay
  mercados con −45 % a −70 % anual (INIT, xyz:UNITREE) o +40-80 %.
- **Carry direccional** (ponerse cada día del lado que cobra en los mercados más extremos, sin cubrir):
  con el universo de HOY (mercados que hoy tienen volumen) salían cifras enormes (+100-800 %/año en
  validación), pero eso es **sesgo de supervivencia**. Con el filtro de liquidez del propio día y costes
  realistas (`hl_funding_long.py`):
  - todo el universo: diseño +49 %/año, validación −4 % (umbral 50 %, ≥ 1 M$);
  - cripto: positivo en diseño, −60 a −96 % en validación;
  - xyz: débil en diseño, muy positivo en validación (los listados nuevos de julio-diciembre de 2026);
  - **depende de 3 mercados** (VVV, ZEC, PURRDAT): sin ellos, −45 % y −35 %.
- El precio de las 24 h siguientes sube algo tras funding muy negativo (decil inferior +34/+51 pb en diseño
  y validación), pero lo explican los mismos pocos mercados.
- **Veredicto: descartado por ahora.** El signo cambia entre periodos y depende de unos pocos mercados.
  El radar sigue grabando: con más meses de datos se repite el análisis (ROADMAP).

## 19. Deriva nocturna con los perpetuos de Hyperliquid (14-12-2026) — `research/hl_overnight.py`

Idea: hacer la deriva nocturna (sección 12) con 100 € en vez de los 3.000-5.000 $ de los micro futuros.
143 noches (may-dic 2026), perpetuo comparado con el ETF noche a noche:

| Perpetuo | ETF (media/noche) | Perpetuo | Funding pagado | Neto tras comisiones |
|---|---|---|---|---|
| xyz:XYZ100 vs QQQ | +5,7 pb | −2,4 pb | 1,0 pb | −21 pb |
| xyz:SP500 vs SPY | +7,2 pb | +3,4 pb | 0,0 pb | −15 pb |
| xyz:GOLD vs GLD | −3,3 pb | −3,5 pb | 1,7 pb | −23 pb |

El perpetuo sigue bien al ETF (correlación 0,90-0,96) pero **no recoge la deriva**: como cotiza 24/7, el
precio ya se mueve de noche y la diferencia de apertura no existe igual. Además, las comisiones de ida y
vuelta (~18 pb) son 25 veces las del CME. **Descartado**: la deriva nocturna solo vale con futuros del CME.

## 20. Escáner universal (14-12-2026) — `research/scanner/` (`data.py`, `strategies.py`, `run.py`)

95 mercados (36 de Yahoo: índices de EE. UU., Europa y Asia, sectores, bonos, materias primas y divisas;
14 cripto de Binance; 45 de Hyperliquid) × 7 familias de estrategias diarias (media móvil, momentum
temporal, ruptura Donchian, RSI(2), reversión de 1 día, cambio de mes, deriva nocturna).

Protocolo fijado antes de ver resultados:
- Cada mercado se parte en diseño (60 % inicial) y validación (40 % final).
- Por par (mercado, familia) se elige una sola variante en diseño y solo esa se mide en validación (t de las
  rentabilidades mensuales netas).
- Corrección por pruebas múltiples con Benjamini-Hochberg al 10 %, sobre los pares con ≥ 3 años de
  validación. Hyperliquid (~1 año) queda como exploratorio: no tiene potencia estadística.
- Aprobado = significativo tras la corrección + diseño > 0 + Sharpe de validación mayor que mantener.

Costes por lado: micro futuros de índices 0,003 %, ETFs 0,01 %, micro futuros de materias primas 0,015 %,
divisas 0,01 %, cripto 0,10 %, Hyperliquid 0,09 %.

Primera pasada con costes de ETF para todo (0,02 %/lado) y Hyperliquid en la prueba: 0 aprobados; 32 p<0,05
de 593 (30 esperados por azar). Con los costes del instrumento real y la prueba restringida a los mercados
con potencia (299 pares, 46 mercados): 44 con p<0,05 (15 esperados por azar), 12 significativos, **7 aprobados**:

| Mercado | Estrategia | Sharpe diseño | Sharpe validación | Anual validación | Caída | Mantener (Sharpe) |
|---|---|---|---|---|---|---|
| Nikkei 225 | deriva nocturna | 0,82 | 0,83 | +9,7 % | −34 % | 0,43 |
| IBEX 35 | deriva nocturna | 0,36 | 0,87 | +9,3 % | −17 % | 0,40 |
| Hang Seng | deriva nocturna | 0,48 | 0,85 | +11,3 % | −29 % | 0,09 |
| DAX | deriva nocturna | 0,88 | 0,67 | +7,7 % | −20 % | 0,51 |
| Russell 2000 (IWM) | deriva nocturna | 0,69 | 0,97 | +13,6 % | −29 % | 0,47 |
| S&P 500 (SPY) | RSI(2) < 10 con filtro de media de 200 | 0,90 | 0,72 | +4,9 % (19 % del tiempo) | −10 % | 0,71 |
| Bonos high yield (HYG) | RSI(2) < 10 con filtro | 0,22 | 0,80 | +1,6 % (14 % del tiempo) | −4 % | −0,10 |

- La deriva nocturna de los índices no estadounidenses es positiva en los tres subperiodos (antes de 2010,
  2010-17 y 2018+): DAX +4,5/+4,8/+3,7 pb por noche, Nikkei +4,2/+6,0/+4,5, Hang Seng +3,9/+7,7/+3,3,
  IBEX +1,8/+4,9/+3,3. El Euro Stoxx 50 solo +1 pb.
- El FTSE de Yahoo tiene la apertura igual al cierre previo casi siempre (dato roto): no es fiable.
- Por familia: lo más consistente fuera de muestra es RSI(2) (positivo en el 85 % de los mercados) y las
  tendencias (70 %). Pero rara vez superan a mantener el activo ajustado por riesgo. Cripto: ningún par pasa.
- **Pendiente antes de dinero real:** los índices de Yahoo no son operables a su precio de apertura. Se
  operaría con micro futuros (Eurex FDXS/FSXE, OSE/CME Nikkei, HKEX), cuya ejecución se valida en papel.

## 21. Escáner universal, ronda 2 (14-12-2026) — mismos scripts

Ampliación: +13 índices (CAC, AEX, SMI, FTSE MIB, OMX, KOSPI, Taiwán, ASX, Nifty, Bovespa, IPC, TSX,
Singapur), +8 sectores (XLI, XLP, XLY, XLB, SMH, IBB, KRE, GDX), +4 bonos (LQD, EMB, SHY, ZN), +11 materias
primas y +5 divisas; +6 familias (IBS, Bollinger, volatilidad objetivo, sesión de día, hueco de apertura en
contra, día de la semana). Índices nuevos con coste de 0,01 %/lado.

**La corrección por pruebas múltiples se hace sobre TODO (ronda 1 + 2)**, no solo sobre lo nuevo: cuantas
más pruebas, más exigente es. 867 pares confirmatorios (77 mercados × 13 familias): 150 con p<0,05 (43
esperados por azar), 33 significativos, **19 aprobados**. De la ronda 1 se cae uno: la deriva nocturna del
IBEX deja de pasar con la corrección más estricta (sigue en papel: sus reglas se fijaron antes).

**Trampa de datos descubierta y corregida:** la primera pasada daba IBS en todas las divisas con Sharpe 5-7
(+23-51 % anual con caídas del −1 %). Todo el efecto estaba en el hueco entre el "cierre" de Yahoo y la
apertura siguiente (EUR/USD: +30 pb de hueco tras IBS < 0,3, +0,4 pb en la sesión siguiente). En un mercado
de 24 h ese hueco debería ser ~0, y en Yahoo es de 10-30 pb de mediana: el cierre es una foto desfasada.
Regla añadida: se excluye un mercado de 24 h si el hueco mediano supera 5 pb (todas las divisas). Y el IBS
no se prueba en materias primas (el cierre de Yahoo es la liquidación, horas antes del fin de sesión).

Aprobados nuevos (tercios = Sharpe en tres subperiodos de toda la historia; coste ×3 = Sharpe de
validación triplicando costes):

| Mercado | Estrategia | Sharpe validación | Anual | Caída | Mantener | Tercios | Coste ×3 |
|---|---|---|---|---|---|---|---|
| Semiconductores (SMH) | IBS < 0,3 | 1,33 | +29 % (49 % del tiempo) | −20 % | 0,94 | 0,41 / 0,77 / 1,31 | 1,23 |
| Nasdaq-100 (QQQ) | IBS < 0,3 | 1,30 | +18 % (46 %) | −15 % | 0,80 | 0,85 / 0,95 / 1,26 | 1,25 |
| Mineras de oro (GDX) | IBS < 0,2 con filtro | 1,12 | +15 % (23 %) | −12 % | 0,63 | 0,48 / 0,92 / 1,13 | 1,04 |
| Corea (EWY) | IBS < 0,3 | 1,02 | +18 % | −19 % | 0,45 | 1,52 / 0,62 / 1,02 | 0,90 |
| Bovespa | IBS < 0,2 | 0,85 | +8 % | −21 % | 0,53 | −0,22 / 0,65 / 0,99 | 0,67 |
| KOSPI | deriva nocturna | 1,22 | +18 % | −21 % | 0,46 | 0,74 / 0,95 / 1,22 | 0,53 |
| Nifty 50 | deriva nocturna | 1,80 | +21 % | −27 % | 0,68 | 1,24 / 2,45 / 2,11 | 0,91 |
| Taiwán | deriva nocturna | 1,14 | +10 % | −14 % | 0,71 | 2,43 / 1,57 / 1,22 | **0,02** |
| Consumo discrecional (XLY) | RSI(2) < 10 con filtro | 0,91 | +7,5 % (19 %) | −14 % | 0,57 | 0,69 / 1,00 / 0,81 | 0,87 |
| SMH | volatilidad objetivo 10 % | 1,04 | +11 % | −15 % | 0,94 | −0,24 / 0,93 / 0,89 | 1,03 |
| XLK | volatilidad objetivo 10 % | 1,02 | +11 % | −12 % | 0,86 | 0,13 / 0,75 / 0,96 | 1,01 |
| SMH | media de 200 | 1,01 | +26 % | −33 % | 0,94 | −0,14 / 0,68 / 0,91 | 1,01 |
| Cacao | reversión 1 día | 0,69 | +7,5 % (12 %) | −14 % | 0,33 | 0,37 / 0,43 / 0,63 | 0,61 |

Lectura:
- **Lo más sólido es el IBS en índices y ETFs de EE. UU. (QQQ, SMH)**: anomalía publicada (Pagonidis,
  2013), positiva en los tres tercios y aguanta triplicar costes. El efecto está en la sesión siguiente, no
  en un hueco de datos (QQQ tras IBS < 0,3: +9,5 pb de hueco y +13,5 pb de sesión). Es de la misma familia
  que el RSI(2): reversión a corto en bolsa de EE. UU.; no suman diversificación entre ellos.
- **Deriva nocturna asiática (KOSPI, Nifty)**: refuerza que la deriva nocturna es global. Taiwán desaparece
  con costes ×3: frágil. Nifty tiene un Sharpe de diseño 2,2, sospechosamente alto (aperturas de Yahoo).
- **Volatilidad objetivo y media de 200 en semiconductores**: negativas en el primer tercio (2000-08); es
  sobre todo la gran racha alcista de los semiconductores. Más débil de lo que parece.
- Cacao: poco capital y mercado de futuros caro; exploratorio.
- **Sin aprobados en cripto, bonos (salvo HYG de la ronda 1) ni divisas (excluidas por datos).**
- Por familia (validación, media de 77 mercados): volatilidad objetivo 0,34, media móvil 0,25, momentum
  0,23, RSI(2) 0,22. La sesión de día (−0,37) y el hueco en contra (−0,90) pierden casi siempre: confirma que
  la ganancia de la bolsa está de noche.

## 22. IBS y RSI(2) con los perpetuos de Hyperliquid (14-12-2026) — `research/hl_ibs.py`

Pregunta: ¿se pueden operar con 100 € las estrategias de índices de EE. UU. aprobadas (que requieren ETFs no
comprables desde España o futuros de miles de euros) usando los perpetuos xyz:XYZ100 (Nasdaq-100) y xyz:SP500?
Señal calculada con el índice (Yahoo) y ejecución en el perpetuo al cierre de Nueva York (vela horaria de las
16:00), con el funding horario real. 142 días de bolsa (21-05 a 11-12-2026).

Primera pasada errónea, corregida: el perpetuo cotiza 24/7 y su serie incluía fines de semana; el lunes se
comparaba domingo→lunes con viernes→lunes (correlación 0,98, −6,6 pb/día). Alineando solo cierres de días de
bolsa: **correlación 0,999 (XYZ100) y 0,998 (SP500), error de seguimiento 6-8 pb/día, diferencia media
−0,1 a −0,2 pb/día**. El perpetuo replica el rendimiento de cierre a cierre.

Costes: funding medio +7,1 % anual en XYZ100 y +2,0 % en SP500 (solo se paga los días comprado). Comisiones de
xyz: 0,09 %/lado en modo normal; con el "modo crecimiento", activo en ambos mercados según la API (−90 %),
≤ 0,009 %. Diferencial medido: ~0,4 pb.

| | Índice (coste ETF) | Perpetuo, modo normal (0,09 %) | Perpetuo, actual (0,011 % con diferencial) |
|---|---|---|---|
| IBS Nasdaq-100, validación histórica | +17,0 %, Sharpe 1,24, caída −15 % | +6,5 %, Sharpe 0,54, −21 % | **+15,3 %, Sharpe 1,14, −16 %** |
| IBS, en el periodo con perpetuo (bruto índice +20,1 %) | — | +12,8 % | +17,6 % |
| RSI(2) S&P 500, validación histórica | +4,8 %, Sharpe 0,70 | +3,1 %, Sharpe 0,47 | +4,5 %, Sharpe 0,66 |

Lectura:
- **Con las comisiones actuales, el IBS del Nasdaq-100 conserva casi toda su ventaja en el perpetuo y es
  operable con 100 €.** El RSI(2) también, pero rinde poco (invertido el 16 % del tiempo).
- El IBS cambia de posición ~100 veces al año: es muy sensible a la comisión. Si xyz desactiva el modo
  crecimiento, la ventaja cae a la mitad. Es un riesgo a vigilar (el cambio se ve en la API).
- El funding del XYZ100 (+7 % anual) es el mayor coste; varía con el mercado y se mide en vivo.
- Semiconductores (SMH) no tiene perpetuo equivalente en xyz (solo SOXL/SOXS, apalancados ×3).
- Pendiente: validar en papel la ejecución real al cierre (diferencial y precio del perpetuo a las 16:00).

## 23. Qué más de lo aprobado se puede operar con perpetuos de Hyperliquid (14-12-2026) — `research/hl_ibs.py`

Cruce de los 19 pares aprobados (§21) con los perpetuos de xyz:
- Sin perpetuo equivalente: deriva nocturna (y en todo caso no funciona en perpetuos 24/7, §19), SMH (solo
  SOXL/SOXS ×3), GDX, XLY, XLK, HYG, cacao.
- Bovespa IBS: el perpetuo xyz:EWZ sigue al ETF EWZ, no al índice, y el IBS de EWZ no está aprobado (Sharpe
  0,52, p 0,054). No se usa.
- KR200 (KOSPI 200): 1 M$ de volumen diario y 7 pb de diferencial: poco líquido. Y el IBS del índice coreano
  no está aprobado (0,35); el que sí lo está es el del ETF EWY, que cotiza en Nueva York.
- **Corea (EWY) IBS < 0,3 → xyz:EWY**: 240 M$ de volumen diario, diferencial 0,8 pb, modo crecimiento activo.

Resultado EWY (142 días, 21-05 a 11-12-2026): correlación diaria 0,999, error de seguimiento 16,8 pb/día,
diferencia media −0,4 pb/día, funding medio +8,2 % anual. En el periodo: índice +50,1 %, perpetuo con costes
actuales +46,3 %. Validación histórica con costes del perpetuo: **+15,5 % anual, Sharpe 0,91, caída −21 %**
(índice: +17,9 %, 1,02, −19 %); con la comisión normal (0,09 %) solo +6,2 %.

Diversificación con el IBS del Nasdaq-100 (2016-2026, coste 0,011 %/lado): correlación diaria 0,48; mitad y
mitad: Sharpe 1,29, +17,7 % anual, caída −12 % (cada uno por separado: 1,24 / −15 % y 1,01 / −19 %).

Aviso: el 14-12-2026 el perpetuo xyz:EWY cotizaba un 5 % por debajo de su oráculo (funding −0,31 %/hora), un
episodio extremo ligado a la caída de la bolsa coreana. Puede pasar; el freno de precio del módulo de dinero
real (desvío > 1 % frente al oráculo) impide operar en esos momentos.

## 24. Escáner universal, ronda 3 (14-12-2026) — `research/scanner/` + `robust.py`

**Qué se añadió:** 20 acciones de EE. UU. que tienen perpetuo en Hyperliquid (NVDA, MU, GOOGL, META, TSLA, AAPL,
INTC, ORCL, AMD, MSFT, AMZN, MSTR, MRVL, TSM, AVGO, COIN, PLTR, HOOD, DELL, NET; coste 0,04 % por lado, MSTR 0,10 %)
y 5 familias nuevas: días bajistas seguidos, cierre bajo mínimos de n días, víspera de festivo, cerca de máximos
anuales y VIX alto (solo EE. UU.). Mismo protocolo: 60 % diseño / 40 % validación, Benjamini-Hochberg al 10 %
sobre todos los pares confirmatorios.

**Resultado bruto:** 1.410 pares confirmatorios; 330 con p < 0,05 (unos 70 esperables por azar); 129 superan la
corrección; **56 aprobados** (7 de la ronda 1, 21 de la 2, 28 de la 3).

**Por qué no basta:** las acciones añadidas son las que hoy cotizan en Hyperliquid, es decir, las ganadoras de
los últimos años (sesgo de supervivencia). Cualquier regla que esté comprada mucho tiempo parece buena en ellas.
Por eso, antes de mirar los resultados, se fijaron tres pruebas extra (`robust.py`):

1. **Momento, no solo estar dentro:** en validación, la rentabilidad media del activo los días en que la
   estrategia está comprada debe superar a la media de todos los días (t de Welch > 2). Descuenta la subida
   general. La volatilidad objetivo (siempre comprada, solo cambia el tamaño) se marca como «tamaño, no
   momento»: es gestión de riesgo, no ventaja, y no se lleva al laboratorio.
2. **Costes ×3:** el Sharpe de validación sigue por encima de mantener y de 0.
3. **Estable:** Sharpe > 0 en cada tercio de toda la historia.

**Resultado: 19 de 56 son robustos.**

| Mercado | Estrategia | Sharpe valid. (mantener) | t momento | Costes ×3 | ¿Operable con 100 €? |
|---|---|---|---|---|---|
| Nifty 50 | deriva nocturna | 1,81 (0,68) | — | 0,91 | No (ya en papel con índice) |
| SMH | IBS < 0,3 | 1,33 (0,93) | 2,84 | 1,23 | No hay perpetuo (ya en papel con ETF) |
| QQQ | IBS < 0,3 | 1,30 (0,80) | 2,99 | 1,25 | **Sí, xyz:XYZ100 (ya en papel)** |
| KOSPI | deriva nocturna | 1,22 (0,46) | — | 0,53 | No (ya en papel) |
| GDX | IBS < 0,2 con filtro | 1,12 (0,63) | 2,51 | 1,04 | No hay perpetuo |
| **TSLA** | **reversión 1 día (caída > 1,5 σ)** | 1,05 (0,78) | 2,37 | 0,88 | **Sí, xyz:TSLA** |
| VNQ | víspera de festivo (2 días) | 1,04 (0,20) | 2,95 | 0,97 | No |
| EWY | IBS < 0,3 | 1,02 (0,45) | 2,53 | 0,90 | **Sí, xyz:EWY (ya en papel)** |
| IWM | deriva nocturna | 0,97 (0,46) | — | 0,76 | No (ya en papel) |
| GDX | víspera de festivo | 0,93 (0,63) | 2,06 | 0,89 | No |
| SMI | 4 días bajistas con filtro | 0,91 (0,51) | 3,61 | 0,84 | No (exposición 3 %) |
| XLY | RSI(2) < 10 con filtro | 0,91 (0,57) | 2,22 | 0,87 | No |
| QQQ | 3 días bajistas | 0,90 (0,80) | 2,36 | 0,88 | Sí, pero es la misma idea que el IBS de QQQ |
| **INTC** | **IBS < 0,1** | 0,86 (0,32) | 3,78 | 0,60 | **Sí, xyz:INTC** |
| Hang Seng, Nikkei | deriva nocturna | 0,85 / 0,83 | — | 0,63 / 0,59 | No (ya en papel) |
| HYG | RSI(2) < 10 con filtro | 0,80 (−0,10) | 2,30 | 0,68 | No |
| Algodón, cacao | días bajistas / reversión | 0,77 / 0,69 | 2,41 / 2,13 | 0,70 / 0,61 | No |

**Caen en las pruebas extra (lo más relevante):** las 14 de volatilidad objetivo (NVDA, AAPL, MSFT, AVGO…:
tamaño, no ventaja); medias móviles, Donchian y momentum en acciones (t de momento < 1: su ganancia es la subida de
la acción); IBS de AVGO y TSM y deriva nocturna de Taiwán y del DAX (no aguantan costes ×3; **la del DAX ya está
en papel**: su revisión de marzo debe tener esto en cuenta); IBS de MRVL y Bovespa (momento débil o un tercio
negativo).

**Notas:** INTC es una perdedora de los últimos años, así que su resultado no viene del sesgo de supervivencia.
TSLA sí es ganadora, pero la prueba de momento (t 2,37) descuenta su subida. La reversión de TSLA está comprada
solo un 11 % de los días; el IBS de INTC, un 22 %.

## 25. Las 4 estrategias de Hyperliquid juntas (14-12-2026) — `research/hl_portfolio.py`

IBS Nasdaq-100, IBS Corea, IBS Intel y reversión Tesla, con datos diarios desde 2010 (cuando existen las cuatro),
costes de Hyperliquid (0,009 % de comisión + 0,02 % de medio diferencial por lado) y funding del 7 % anual los días
comprados. Validación: desde mayo de 2020.

**Se complementan bien:** correlación entre 0,08 y 0,49; el 60 % de los días no hay ninguna dentro y solo el 1,4 %
están las cuatro a la vez.

| Reparto | Validación (2020-05 a 2026-12) | Sin 2026 (2020-05 a 2025) |
|---|---|---|
| Fijo 25 % cada una | +16,1 % anual · Sharpe 1,35 · caída −14 % | +7,8 % · Sharpe 0,85 · caída −14 % |
| Compartido (todo el capital entre las que están dentro) | +22,3 % · 1,05 · −33 % | +10,5 % · 0,67 · −33 % |
| **Compartido con tope del 50 % por estrategia** | **+25,1 % · 1,34 · −22 %** | **+11,7 % · 0,84 · −22 %** |
| Referencia: comprar y mantener QQQ | — | +20,1 % · Sharpe 0,92 · caída −36 % (siempre invertido) |

**2026 fue un año excepcional** (EWY ×2,7 e INTC ×2,5, con días de ±10-28 %): solo ese año la cartera habría
ganado un +135 %. No es repetible; las cifras sin 2026 son las que hay que tomar como expectativa.

**Por estrategia, sin 2026:** reversión Tesla +12,6 % (Sharpe 1,04); IBS Nasdaq-100 +8,3 % (0,66); IBS Corea
+5,2 % (0,45); **IBS Intel −1,6 % (0,00)**. Intel fue plana entre 2020 y 2025 y todo su resultado reciente es de
2026. Su aprobación en el escáner (§24) se apoya en una validación más larga (desde ~2008); el papel dirá.

**Conclusiones:**
1. Para el dinero real, repartir **compartido con tope del 50 %**: misma calidad (Sharpe) que el reparto fijo, más
   rentabilidad, y ninguna estrategia arrastra más de la mitad de la cuenta. Con 100 $ la orden más pequeña sería
   de 25 $, por encima del mínimo de Hyperliquid (10 $).
2. Expectativa realista: **~10-12 % anual con caídas de hasta −22 %**, estando invertido solo el 40 % del tiempo.
   Con 100 € son ~10-12 € al año: sirve para validar con dinero real, no para vivir de ello. El salario depende de
   añadir capital cuando el papel y el dinero real lo confirmen, y de sumar más estrategias independientes.

## 26. Pruebas de robustez de todo lo que está en papel (15-12-2026) — `research/robust_paper.py`

Las tres pruebas de la §24 (momento frente a la subida general, costes ×3, Sharpe positivo en cada tercio),
aplicadas al backtest original de cada estrategia en papel y con **toda su historia**. Son un **indicio con
incertidumbre, no un veredicto**: no cambian ninguna regla ni paran nada; se valoran caso a caso en cada revisión.
El panel muestra la nota en el detalle de cada tarjeta (`web/robustez.json`).

| Estrategia | Nota | Detalle |
|---|---|---|
| 🌙 Hora mágica | dudosa | Acierta el momento (t 2,9 BTC, 3,2 ETH), pero con costes ×3 pierde, y en BTC el último tercio (2025-2026) ya es negativo: coincide con lo visto en la §4 |
| ⚡ Ruptura | mixta | ETH sólida; BTC no aguanta costes ×3 (0,34 frente a mantener 0,59) |
| 📈 Tendencia | sólida | t 2,35; con costes ×3 Sharpe 0,98 frente a 0,74 de mantener BTC; el último tercio es el más flojo (0,48) |
| 🌃 Deriva nocturna CME | sólida | QQQ e IWM (el oro no está en los datos del escáner) |
| 🌏 Deriva internacional | mixta | DAX, Nikkei y Hang Seng sólidas; IBEX no aguanta costes ×3 (0,28 frente a 0,37) |
| 🌏 Deriva de Asia | sólida | KOSPI y Nifty, con margen amplio |
| 📉 RSI(2) S&P 500 | sólida | t 3,55 en toda la historia |
| 📊 IBS EE. UU. | sólida | QQQ y SMH |
| 📊 IBS Nasdaq-100 en Hyperliquid | dudosa por poco | Con los costes del perpetuo ×3, Sharpe 0,44 frente a 0,47 de mantener |
| 📊 IBS Corea en Hyperliquid | sólida | |
| 📊 IBS Intel en Hyperliquid | sólida | El primer tercio es flojo (0,18) |
| ↩️ Reversión Tesla en Hyperliquid | dudosa | t 1,8 y, con costes ×3, Sharpe 0,49 frente a 0,86 de mantener Tesla |
| Microtransacciones, rejilla, arbitraje, liquidez | no aplica | Son experimentos o mediciones, no ventajas aprobadas por un backtest |

**Toda la historia frente a solo el periodo reciente (§24) no siempre coinciden, y eso también es información:**
la deriva del DAX y el RSI(2) pasan con toda la historia pero eran más débiles en el 40 % reciente; la reversión de
Tesla pasa en el periodo reciente pero no en toda la historia (Tesla subió tanto que mantenerla es una vara muy
alta). Cuando las dos lecturas discrepan, la conclusión honesta es «incierta», y el papel es el que decide.

## 27. El fin de semana en los perpetuos de Hyperliquid (15-12-2026) — `research/hl_weekend.py`

Los perpetuos de xyz cotizan el fin de semana aunque su mercado de referencia esté cerrado. Hipótesis fijada antes
de mirar: el movimiento del fin de semana se exagera y el lunes, al abrir la bolsa, se corrige.

Datos: velas de 4 h de 122 perpetuos de xyz (acciones, índices/ETF, materias primas, divisas), **61 fines de
semana** desde octubre de 2025, 3.871 observaciones. Prueba principal: movimiento del viernes 20:00 UTC al lunes
12:00 UTC (antes de la apertura de Nueva York) y operación en contra de 12:00 a 16:00 UTC, con costes de 0,029 %
por lado. La t se calcula con la media de cada fin de semana, porque todos los mercados se mueven juntos.

| Prueba | Resultado por operación | t (por fines de semana) |
|---|---|---|
| **Corregir (principal), todos** | −0,22 % | −1,1 |
| Corregir, solo acciones / índices | −0,23 % / −0,17 % | −0,6 / −1,0 |
| Corregir con entrada el domingo 20:00 o el lunes 0:00 / 8:00 | +0,19 % / +0,04 % / −0,11 % | +0,7 / +0,1 / −0,3 |
| Al revés: seguir el movimiento, con \|W\| > 0 / 1 / 2 % | +0,10 % / +0,22 % / +0,36 % | +0,2 / +0,6 / +0,5 |

**Conclusión: no hay ventaja.** El lunes el precio no corrige el fin de semana; si acaso continúa un poco
(pendiente +0,11), pero medido fin de semana a fin de semana no se distingue del azar y cambia de signo entre la
primera y la segunda mitad de los datos. Las ganancias medias del «seguir» vienen de pocas semanas con movimientos
grandes. Se puede repetir con más fines de semana (el script descarga y analiza en unos minutos), pero no se
lleva al laboratorio.

## 28. La v4 con un stop intermedio (17-12-2026, investigador) — `research/mm_stop_v4.py`

Idea `mm-v4-stop-intermedio`, regla fijada antes en `research/ideas.json`. La auditoría del 17-12 atribuye a los stops
al −10 % entre el 93 % y el 100 % de lo perdido por v4, v7 y v10. Simulación con velas de 1 min de OKX sobre las 110
entradas reales únicas de v4 y v7 (15-12 18:04 → 17-12 04:15 UTC), con la salida de la v4 y el método conservador de
`mm2_diagnose`. Calibración: el 1000 pb simulado da −0,516 de suma frente a −0,413 real (un stop más que en la realidad).

| Stop | Suma (×1) | Mitad 1 | Mitad 2 | Suma (×2) | Stops | Diferencia con 1000 (t) |
|---|---|---|---|---|---|---|
| 50 pb | −0,066 | −0,013 | −0,053 | −0,116 | 21 | +0,450 (1,94) |
| 100 pb | −0,158 | −0,040 | −0,118 | −0,208 | 20 | +0,358 (1,60) |
| 200 pb | −0,289 | −0,087 | −0,202 | −0,338 | 17 | +0,227 (1,08) |
| 300 pb | −0,261 | −0,081 | −0,181 | −0,309 | 11 | +0,254 (1,37) |
| 500 pb | −0,323 | −0,161 | −0,162 | −0,369 | 8 | +0,193 (1,35) |
| 1000 pb (v4) | −0,516 | −0,258 | −0,258 | −0,561 | 6 | — |

**Conclusión:** no pasa la regla (ninguno llega a t ≥ 2). Indicio de que cualquier stop más ajustado pierde menos que
el 10 %, pero ninguno convierte la v4 en ganadora. La prueba de verdad ya está en papel: v5 (stop 0) y v6 (20 pb),
revisión del 14-01-2027.

## 29. Microtransacciones sin monedas nuevas o de poco volumen (17-12-2026) — `research/mm_coin_filter.py`

Idea `mm-filtro-monedas-nuevas` (propuesta del investigador el 17-12), regla fijada antes en `research/ideas.json`
(commit e66a890). Operaciones reales cerradas de v2-v10 y adaptativa (1.792, 10 monedas, copia del 17-12 04:20 UTC), sin
simular salidas: se quitan las que cumple el filtro.

| Filtro | Quita | Pérdidas < −5 % quitadas | Ganancia quitada | v4 (todas −0,415) | Veredicto |
|---|---|---|---|---|---|
| listado < 7 / 14 / 30 días | 8 (0,4 %) | 0 de 14 | 0,4 % | −0,415 | no pasa |
| volumen 24 h < 10 M$ | 807 (45 %) | 0 de 14 | 47 % | −0,473 | no pasa |
| volumen 24 h < 20 M$ | 1.289 (72 %) | 5 de 14 | 75 % | −0,289 | no pasa (c) |
| volumen 24 h < 50 M$ | 1.426 (80 %) | 8 de 14 | 83 % | −0,198 | no pasa (c) |

**Conclusión:** no pasa. Las pérdidas grandes (5 sucesos distintos) caen en monedas con 139-630 días de listado y
11-78 M$ de volumen: ni nuevas ni pequeñas. Filtrar por volumen es casi dejar de operar.

**Hallazgo aparte (importante):** en el conjunto, los cierres maker ganan +1,21 (1.232) y los taker-stop pierden −4,34
(556). Con stop ancho (v4, v7, v10) la pérdida se concentra en pocas operaciones del −10 % (la v4 sin ellas: +0,095);
con stop ajustado (v2, v3, v5, v8, v9) se reparte en muchas pequeñas y tampoco llega a positivo. Es la misma selección
adversa vista de dos maneras: ninguna regla de salida ni de moneda la quita. Lo que falta es decidir **cuándo** cotizar
(el cerebro, revisión de la sombra el 14-01-2027, y la grabadora ampliada el 06-01).

## 30. ¿Se ve en las velas qué entradas acabarán en stop? (17-12-2026) — `research/mm_entry_timing.py`

Idea `mm-cuando-cotizar-velas`, regla fijada antes (commit 7cfff22). 729 entradas reales únicas de v2-v10 y adaptativa;
155 «tóxicas» (acabaron en stop en la mayoría de las versiones que las tomaron). Variables de `features.py` (velas de
1 min de OKX y BTC antes de la entrada, con signo). Entrenar en una mitad y probar en la otra, en los dos sentidos; no
tomar el 20 % más tóxico.

| Sentido | Modelo | AUC | Tóxicas quitadas | Suma todas → con filtro | Ganancia quitada |
|---|---|---|---|---|---|
| 1→2 | logística | 0,49 | 17 de 62 quitadas | −2,85 → −2,65 | 16 % |
| 1→2 | LightGBM | 0,56 | 22 de 79 | −2,85 → −2,63 | 22 % |
| 1→2 | sola (b_maxbar_15) | 0,50 | 8 de 30 | −2,85 → −2,74 | 12 % |
| 2→1 | logística | 0,49 | 6 de 47 | −0,31 → −0,28 | 12 % |
| 2→1 | LightGBM | 0,49 | 9 de 69 | −0,31 → −0,27 | 19 % |
| 2→1 | sola (b_range_5) | 0,42 | 2 de 7 | −0,31 → −0,28 | 1 % |

**Conclusión:** no pasa (AUC < 0,58 en todos). La proporción de tóxicas entre las quitadas es la misma que en el total
(≈ 21-29 %): el filtro quita al azar. La suma mejora un poco solo porque la entrada media pierde. Con §29 y `brain-bars`,
tres pruebas dicen lo mismo: **la selección adversa no se ve en las velas**. Si se ve en algún sitio, es en el libro y el
flujo de operaciones de los segundos de antes (grabadora): revisión del 22-12 (indicio) y 06-01 (prueba).

## 31. Seguir las ráfagas de operaciones (17-12-2026) — `research/flow_follow.py`

Idea `seguir-rafagas` (primera exploración del mapa), regla fijada antes (commit af61b22). 25 monedas grabadas del 15-12
al 17-12; señal rush_10 ≥ R y |flow_10| ≥ Q de `features.py`; entrada y salida taker con el libro real, 1 s de retraso.

| | Mitad 1 | Mitad 2 |
|---|---|---|
| Rango de las 24 configuraciones (pb netos ×1) | −12 a −18 | −10 a −17 |
| Elegida en la otra mitad, probada aquí | −14,1 pb (n 105, t −4,2) | −17,1 pb (n 336, t −12,1) |
| Monedas positivas | 0 de 3 | 0 de 7 |

**Conclusión:** no pasa, sin ninguna configuración cerca. Antes de comisiones la operación media ya pierde unos 2-8 pb
(el spread que se cruza), y la ráfaga no continúa lo bastante después de 1 s para pagarlo.

**Revelación:** junto con §29-30, el terreno de los segundos es de los más rápidos. Cuando una ráfaga nos llena como
maker, el precio se mueve en ese mismo segundo (perdemos); si la seguimos como taker, llegamos tarde (perdemos también).
Con comisiones de cliente minorista (≥ 10 pb ida y vuelta) la ventaja tiene que estar en movimientos mucho mayores que
los costes: horas o días, sucesos (anuncios, listados, desbloqueos, funding extremo) o mercados a los que los rápidos no
van.

## 32. Funding extremo como señal en OKX (17-12-2026) — `research/funding_extreme.py`

Idea `funding-extremo`, regla fijada antes (commit 6d38ce9). 117 perpetuos USDT de OKX con ≥ 5 M$ de volumen hoy, funding
liquidado y velas de 1 h del 15-09 al 17-12-2026 (corte 15-11). Costes ×1 = 20 pb ida y vuelta.

| Funding ≥ | Horas | Mitad 1: n · media neta · t diario | Mitad 2: n · media neta · t diario |
|---|---|---|---|
| 0,05 % | 8 / 24 / 72 | 684 · −0,39 % · −1,5 / 488 · +0,40 % · −0,4 / 335 · +1,25 % · +0,1 | 682 · +0,01 % / 427 · +0,01 % / 246 · +0,10 % |
| 0,1 % | 8 / 24 / 72 | 303 · −0,38 % / 214 · +0,09 % / 162 · +2,35 % · +1,7 | 398 · −0,30 % / 234 · +1,39 % / 140 · −1,71 % |
| **0,2 %** | **72** | **65 · +3,13 % · +1,9** | **77 · +3,66 % · +0,5** |

**Conclusión:** no pasa (t < 2, < 100 sucesos, 5 de 10 monedas positivas), pero la misma configuración (≥ 0,2 % por 8 h,
corto 72 h) gana en las dos mitades: mitad por el funding cobrado y mitad porque el precio se da la vuelta. Es el primer
indicio de la familia «sucesos» y el más fuerte hasta ahora. Se confirma sin tocar en Hyperliquid antes del 15-09-2026
(`funding-extremo-hl`).
**Confirmación en Hyperliquid (`funding_extreme_hl.py`, regla fijada antes, commit dd46715): no confirma.** Del 30-05 al
08-09-2026 solo hay 30 sucesos en 24 perpetuos (Hyperliquid sirve ~5.000 velas por moneda y el funding extremo es raro
allí): −0,28 % de media neta (t diario −0,75), mitades +0,36 % y −0,92 %, cortos +0,37 % (n 22) y largos −2,06 % (n 8).
Con tan pocos sucesos no confirma ni descarta. La única prueba limpia que queda es hacia delante en OKX.


## 33. Listados de Binance como señal en OKX (17-12-2026) — `research/listing_binance.py`

Idea `listado-binance`, regla fijada antes (commit a462272). Anuncios de Binance del catálogo 48 («Binance Will List» y
«Binance Futures Will Launch»): 414 anuncios y 509 monedas desde 2018. Solo **75** tenían perpetuo en OKX que ya cotizaba
10 min antes (desde 10-2020). Largo a la apertura del minuto que empieza 2 min después del anuncio; costes ×1 = 20 pb.
Corte de mitades: 12-01-2026.

| H | Mitad 1 (2020 → 01-2026): media neta · mediana · t diario | Mitad 2 (2026): media neta · mediana · t diario |
|---|---|---|
| 15 min | +2,29 % · +1,53 % · +1,7 | −0,16 % · −0,27 % · −0,3 |
| 1 h | +5,25 % · +1,44 % · +2,3 | −0,33 % · −0,41 % · −0,5 |
| 4 h | +5,87 % · +1,55 % · +1,5 | −2,80 % · −2,06 % · −2,4 |
| 24 h | +3,14 % · −5,71 % · +0,7 | −4,02 % · −0,28 % · −1,8 |

1→2: elegida 4 h → −2,80 % (t −2,38). 2→1: elegida 15 min → +2,29 % (t 1,72, n 38 < 40). **No pasa.** Contado mejor
que perpetuo (1 h +4,40 % frente a +0,83 %). Deriva de los 60 min previos: media +0,50 %, mediana −0,03 % (sin fuga clara).

**Conclusión:** la ventaja existió hasta 2025 y desapareció en 2026: ahora el precio ya ha reaccionado antes de que
podamos entrar a los 2 min, y lo que sigue es devolución. Límites: solo monedas que hoy tienen perpetuo en OKX (las
retiradas no están), ~38 sucesos por mitad, deslizamiento real tras un anuncio probablemente mayor de lo supuesto.

## 34. Desbloqueos de tokens (17-12-2026) — `research/token_unlocks.py`

Idea `desbloqueos`, regla fijada antes (commit dccca2d). Cliffs de los calendarios públicos de DefiLlama (367
protocolos), con tamaño ≥ 1 % del suministro máximo y perpetuo en OKX: 489 sucesos en 95 monedas (10-2020 → 12-2026,
corte 10-11-2025). Corto en la moneda + largo en BTC del mismo importe, costes ×1 = 30 pb.

| D−k → D+m | Mitad 1: media · mediana · t | Mitad 2: media · mediana · t |
|---|---|---|
| 7 → +2 | **+5,06 % · +5,85 % · +5,2** | **+0,75 % · +3,77 % · +0,7** |
| 7 → 0 | +4,30 % · +4,67 % · +5,0 | +0,61 % · +2,37 % · +0,8 |
| 3 → 0 | +2,38 % · +3,00 % · +3,7 | +0,49 % · +1,73 % · +1,3 |
| 1 → 0 | +1,49 % · +1,76 % · +3,2 | −0,32 % · +0,33 % · +0,4 |

D−7 → D+2 sale elegida en los dos sentidos; en la mitad 2 la media es positiva también con ×2 (+0,45 %) y la mediana
alta, pero t = 0,66: **no pasa**. Cuanto antes se entra, mejor (k = 7 > 3 > 1): el efecto empieza días antes.
**Control (informativo, `token_unlocks_control.py`):** la misma ventana en días al azar de las mismas monedas (±180 d,
sin desbloqueos a menos de 15 d) también gana, porque las altcoins caen frente a BTC; el desbloqueo añade +3,7 pp en la
mitad 1 y +0,9 pp en la mitad 2 (7 → 0: +3,1 y +1,2). Sin cubrir con BTC: 7 → +2 +3,42 % en todo el periodo.

**Conclusión:** el efecto existe y no lo explica solo la caída general de las altcoins, pero se ha estrechado mucho en
el último año y la mitad reciente tiene colas grandes (unas pocas subidas fuertes hunden la media). Es el mejor indicio
de la familia «sucesos». Límites: DefiLlama puede haber documentado calendarios a posteriori; solo monedas con perpetuo
en OKX hoy; sin el funding de los cortos; hora del desbloqueo redondeada al día.

## 35. Desbloqueos por tipo y tamaño relativo (17-12-2026) — `research/token_unlocks_type.py`

Idea `desbloqueos-tipo`, regla fijada antes (commit a1c8f93), **mismos datos que §34**: solo puede dar un indicio.
Configuración fija D−7 → D+2 (corto moneda + largo BTC, 30 pb), mismo corte (10-11-2025).

| Grupo | Mitad 1: n · media · mediana · t | Mitad 2: n · media · mediana · t |
|---|---|---|
| A: inversores y equipo ≥ 1 % del máximo | 128 · +5,44 % · +6,65 % · +4,4 | 163 · +1,00 % · +4,43 % · +0,4 |
| B: inversores y equipo ≥ 5 % de lo desbloqueado | 88 · +4,77 % · +6,08 % · +2,8 | 43 · +2,84 % · +5,38 % · +0,4 |
| Otros tipos ≥ 1 % del máximo | 62 · +5,26 % · +5,69 % · +2,3 | 74 · +4,32 % · +3,04 % · +1,7 |

**Conclusión:** no pasa, y la hipótesis sale al revés: los desbloqueos de inversores y equipo no pesan más que el
resto. Lo que se repite en todos los grupos es que en la mitad reciente la mediana es de +3 a +5 % y la media mucho
menor: unas pocas subidas fuertes de la moneda atrapan al corto y se comen la ganancia. El problema está en la cola, no
en el tipo de desbloqueo. Idea nueva `desbloqueos-stop` (pendiente, solo hacia delante: estos datos ya se han mirado tres
veces).

## 36. Adelanto entre OKX y Hyperliquid (17-12-2026) — `research/lead_lag.py`

Idea `adelanto-exchanges`, regla fijada antes (commit 4729760). 20 monedas de más volumen en Hyperliquid con perpetuo
en OKX, ~3,5 días de velas de 1 min (lo que sirve Hyperliquid), corte el 15-12 21:43 UTC.

- En el mismo minuto los dos exchanges se mueven casi igual: correlación de 0,84 a 0,99.
- OKX va ligeramente delante: la correlación de OKX con el minuto siguiente de Hyperliquid es de +0,02 a +0,09; al revés,
  casi 0.
- Pero operar el que va detrás pierde en **las 36 configuraciones**, entre −6 y −27 pb netos por operación y en las dos
  mitades: lo que queda para el minuto siguiente es mucho menor que los 13-14 pb de costes. **No pasa.**

**Conclusión:** con velas de 1 min y costes de minorista no hay nada. Lo poco que adelanta OKX se absorbe en segundos:
confirma la revelación de §31 (los segundos son de los rápidos). Como mucho, OKX sirve de referencia de precio para lo
que se opere en Hyperliquid.

## 37. Momento y reversión en tramos de 6 h (17-12-2026) — `research/momentum_6h.py`

Idea `momento-6h` (mejora 6 del plan), regla fijada antes (commit 06779b1). 30 perpetuos de OKX con más volumen, velas
de 1 h del 13-06 al 17-12-2026 (corte 15-09). Cada 6 h, a favor (momento) o en contra (reversión) del movimiento de las
últimas 6, 24 o 72 h, mantenido 6 o 24 h; 20 pb por operación.

- **Las 24 configuraciones pierden** después de costes, entre −5 y −35 pb por operación. **No pasa.**
- En bruto hay algo, pero pequeño (±5 a ±15 pb) y **cambia de signo con el periodo**: de junio a septiembre ganaba la
  reversión (24 h → 24 h: +15 pb), de septiembre a diciembre el momento (+9 pb). Elegir en una mitad y aplicar en la
  otra pierde en los dos sentidos (−29 y −35 pb).
- Informativo: tras el 10 % de peores 24 h del mercado (−6,7 % de media), las 24 h siguientes van **+0,11 %**, frente a
  −0,36 % el resto de horas. Las caídas no continúan: salirse después de una caída no evita pérdidas.

**Conclusión:** el patrón de horas existe, pero es más pequeño que los costes de minorista y se da la vuelta según el
régimen, así que no se puede operar por sí solo. Coincide con la literatura (momento en unos estudios, reversión en
otros). Detalle y siguientes pasos en `docs/flujo_corto_plazo.md`.

## 38. Listados ampliados: Binance + Bybit con precios de Binance/Bybit (17-12-2026) — `research/listing_wide.py`

Idea `listados-ampliado`, regla fijada antes (commit 81c4ca0). Primer anuncio de cada moneda en cada exchange: Binance
(catálogo 48, 460) y Bybit (historial recogido por el VPS, 943). Precio del perpetuo de Binance (data.binance.vision)
o, si no había, de Bybit (public.bybit.com), solo si ya cotizaba 10 min antes. **362 medidos** (304 Binance, 58 Bybit),
2021-2026; corte 30-09-2025. Entrada 2 min después del anuncio; costes ×1 20 pb.

| Config | Mitad 1: media neta · mediana · t | Mitad 2: media neta · mediana · t |
|---|---|---|
| largo 15 min | −0,01 % · −0,20 % · −0,2 | +0,08 % · −0,19 % · +0,7 |
| largo 1 h | +0,31 % · −0,11 % · +0,4 | +0,18 % · −0,21 % · +0,9 |
| largo 4 h | −1,02 % · −1,34 % · −1,3 | −0,62 % · −0,53 % · −0,2 |
| corto 4 h | +0,62 % · +0,94 % · +0,9 | +0,22 % · +0,13 % · −0,2 |
| corto 24 h | +0,82 % · +2,94 % · +0,4 | −0,58 % · +0,31 % · −0,4 |

1→2: elegida corto 24 h → −0,58 % (t −0,42). 2→1: elegida corto 4 h → +0,62 % (t +0,86). **No pasa.**

- Casi todo (326) son **listados de perpetuos de Bybit de monedas que ya se negociaban en Binance**: no mueven nada
  (largo 15 min +0,02 %, 1 h +0,07 %). Sin fuga previa (60 min antes: +0,09 %).
- Solo 16 anuncios de Binance tenían ya perpetuo en Binance (las monedas que anuncia Binance son nuevas allí): para
  Binance, §33 con precios de OKX sigue siendo la prueba buena.
- Indicio: **contado** (n=36) largo 1 h +1,84 %, 24 h +3,84 %; en §33 el contado también iba mejor. Idea nueva
  `listado-contado-grande`.

**Conclusión:** que un exchange añada otro perpetuo de una moneda que ya cotiza no es noticia. Lo que podría mover el
precio es abrir el **contado** a clientes nuevos; hacen falta más casos para saberlo.

## 39. Altas de contado en exchanges grandes (17-12-2026) — `research/listing_spot.py`

Idea `listado-contado-grande`, regla fijada antes (commit a806d0e). Primer aviso de alta de contado de cada moneda:
Binance 231, Bybit 389, OKX 47 (su API solo da desde 06-2025), Upbit 48 (lo recogido hasta hoy). **182 medidos** con
perpetuo que ya cotizaba (precios de Binance 139, OKX 24, Bybit 19), 2020-2026; corte 26-10-2025. Solo largo.

| H | Mitad 1: media neta · mediana · t | Mitad 2: media neta · mediana · t |
|---|---|---|
| 15 min | +1,44 % · +0,08 % · +1,9 | +0,68 % · −0,20 % · +1,2 |
| **1 h** | **+3,27 % · +0,26 % · +2,9** | **+1,03 % · +0,13 % · +1,0** |
| 4 h | +2,64 % · +0,13 % · +1,5 | −0,33 % · −0,92 % · −0,3 |
| 24 h | +0,92 % · −1,09 % · +0,8 | −0,87 % · −3,85 % · −0,1 |

1→2: elegida 1 h → +1,03 % (×2 +0,83 %, mediana +0,13 %, t 1,04): **no cumple** (t < 2). 2→1: elegida 1 h → +3,27 %
(t 2,94, mayor suceso 12 %): cumple. **No pasa**, pero la misma H gana en las dos mitades, con costes dobles y mediana
positiva: el mejor indicio del laboratorio hasta hoy.

- Por exchange (1 h): **Binance +4,94 %** (n=56), **Upbit +3,35 %** (n=36; con KRW +2,56 %, sin KRW +3,85 %), OKX
  +0,33 %, Bybit −0,32 %. Lo que mueve el precio es el contado en Binance y Upbit.
- 2026 (n=83): 1 h +1,69 %. A 24 h se devuelve (Upbit −5,5 %).
- Poca fuga previa: 60 min antes +0,63 % de media, +0,13 % de mediana.

**Siguiente paso fijado:** la confirmación con el resto del historial de Upbit (H = 1 h) cuando el recolector lo
complete, y una variante en papel hacia delante (Binance y Upbit, largo 1 h, en Hyperliquid).

## 40. IBS de semiconductores en el perpetuo xyz:SMH (17-12-2026) — `research/hl_ibs.py`

Idea `ibs-smh-hl`, regla fijada antes (commit f3a5621). Palanca 4a: en §24 el IBS < 0,3 de SMH fue el 2.º más
robusto del escáner, pero no había perpetuo; Hyperliquid lista xyz:SMH desde el 15-06-2026 (4,6 M$/día, modo
crecimiento activo, solo margen aislado).

- **Réplica** (129 días de bolsa, 16-06 → 17-12-2026): correlación 0,999, error 18 pb/día, diferencia media −0,3 pb/día.
  Funding medio +4,85 pb/día (+17,7 % anual): alto, pero solo se paga los días comprado (28 %).
- **En el periodo** (31 entradas): índice +17,8 %, perpetuo neto +13,8 % con el coste actual, +8,9 % sin modo crecimiento.
- **Validación histórica (40 % final, 26 años del ETF)** con los costes del perpetuo (comisión + medio diferencial +
  funding medio − deriva): Sharpe **1,17** (anual +24,9 %, caída −21 %, t 4,32) frente a **0,97** manteniendo
  SMH (+31,3 %, caída −45 %). Sin modo crecimiento (0,09 %/lado): Sharpe 0,77 (> 0).
- Diferencial: 7 pb con el mercado cerrado (22:13 UTC); al cierre de Nueva York se espera menos.

**Veredicto: pasa** las tres condiciones. En papel como `ibs_hl_smh` (misma lógica que Nasdaq-100, Corea e Intel).
Revisión con 30 operaciones el 17-06-2027. Riesgo apuntado: si el funding sube o quitan el modo crecimiento, la ventaja
frente a mantener se estrecha (con 0,09 %/lado ya queda por debajo de mantener en Sharpe).

## 41. Escáner universal, ronda 4: mercados nuevos de Hyperliquid (17-12-2026) — `research/scanner/` + `hl_ibs.py`

Idea `escaner-ronda4-xyz`, regla fijada antes (commit c607a63). 26 subyacentes nuevos con perpetuo xyz de ≥ 1 M$/día
(MRNA, PANW, BE, WDC, BABA, BB, LITE, LLY, AAOI, NFLX, CRWD, GME, IBM, COST, IREN, RKLB, HIMS, ARM, SOXL, SOXS, TQQQ,
KORU, SK Hynix, Samsung, Hyundai, SoftBank). Coste 0,04 %/lado. Benjamini-Hochberg sobre las rondas 1-4 juntas.

- Ronda 4: 432 pares (363 confirmatorios), 38 significativos, **16 aprobados, 4 robustos**. Las 19 robustas de
  antes siguen siéndolo (23 en total).
- Caen en las pruebas extra: TQQQ IBS (t de momento 1,92), AAOI IBS y KORU VIX (un tercio negativo), volatilidad
  objetivo (COST, SK Hynix, Samsung, LLY: tamaño, no ventaja), medias y momentum de NFLX/WDC (t < 1).
- Exploratorio (< 3 años de validación, no cuenta): ARM con VIX alto, Sharpe 1,43.

| Mercado | Estrategia | Sharpe valid. (mantener) | t momento | Costes ×3 | Réplica xyz | Sharpe con costes del perpetuo |
|---|---|---|---|---|---|---|
| SOXL | IBS < 0,1 | 1,12 (0,84) | 2,39 | 1,04 | 0,999 · +0,3 pb/día · 93 días | 1,14 (sin modo crecimiento 1,05) |
| LITE | VIX alto (k 0,2) | 1,09 (1,01) | 2,17 | 1,03 | 1,000 · −0,4 pb/día · 143 días | 1,09 (1,03) |
| SOXL | VIX alto (k 0,1) | 1,08 (0,84) | 2,19 | 1,04 | igual que arriba | 1,08 (1,04) |
| BABA | IBS < 0,2 con media de 200 | 0,86 (0,07) | 2,04 | 0,64 | 0,999 · +0,1 pb/día · 143 días | 0,88 (0,66) |

**Las cuatro pasan** y entran en papel: `ibs_hl_soxl`, `vix_hl_soxl`, `vix_hl_lite`, `ibs_hl_baba`.
Funding de estos perpetuos: +12 a +15 % anual, incluido (solo se paga los días comprado: 4-13 %).

**Cautelas:**
- SOXL es SMH ×3: `ibs_hl_soxl` repite en buena parte la señal de `ibs_hl_smh` (§40), con el triple de riesgo
  (caída histórica −43 %, −54 % la de VIX). Las dos de VIX usan la misma señal: suelen comprar los mismos días.
  Para el director cuentan como una apuesta correlacionada, no como cuatro.
- «VIX alto» es nueva en el laboratorio: 2 de 26 mercados la pasan en esta ronda y ninguno en la 3. Es la idea
  más débil de las cuatro aunque los números sean buenos.
- Comprobado que el código en vivo da la misma señal que el escáner (VIX: 39 de 40 días; el día distinto es por
  datos locales viejos; BABA: 60 de 60).
- Revelación: los ETF apalancados (SOXL, TQQQ, KORU) no aportan una idea nueva, solo más tamaño sobre la misma.

## 42. Deriva nocturna de Asia en los perpetuos xyz:JP225 y xyz:KR200 (17-12-2026) — `research/hl_overnight_asia.py`

Idea `deriva-nocturna-asia-hl`, regla fijada antes (commit 2a1f2c7). 139 noches (05-2026 → 12-2026), compra a las
07:00 UTC y venta a las 00:00 UTC, funding real, coste medido (comisión de modo crecimiento + medio diferencial).

| Perpetuo | Índice (pb/noche) | Perpetuo bruto | Funding | Neto | Mitades |
|---|---|---|---|---|---|
| xyz:JP225 (Nikkei) | +0,6 | −6,5 | +0,5 | −15,5 (t −1,1) | −1,5 / −29,3 |
| xyz:KR200 (KOSPI) | +6,3 | +9,0 | +10,7 | −3,6 (t −0,1) | +13,9 / −20,8 |

**No pasa ninguno.** Como en §19 con EE. UU.: el perpetuo cotiza toda la noche y no recoge el salto de apertura
como el índice, y en el KOSPI el funding nocturno (+10,7 pb) se come lo que había. **Puerta cerrada:** la deriva
nocturna solo vale con futuros (CME, OSE, KRX), no con perpetuos de 24 h.

## 43. Escáner universal, ronda 5: divisas con datos de Dukascopy (18-12-2026) — `research/scanner/` + `recolectar.py dukascopy-fx`

Idea `divisas-hl`, regla fijada antes (commit 812b8d9). EUR/USD, USD/JPY y GBP/USD: velas horarias de Dukascopy de
2004 a 11-2026, recogidas por el VPS (las tres completas: 275 meses cada una, sin huecos de más de 4 días),
convertidas en velas diarias con corte a las 21:00 UTC. **Control de datos superado:** el hueco mediano entre la
apertura y el cierre anterior es de 0,26-0,28 pb (Yahoo daba 10-30 pb). Coste del perpetuo de Hyperliquid: 2,2-3,8 pb por lado.

**Resultado: nada.** 39 pares, **ninguno con p < 0,05** (por azar se esperarían ~2), 0 significativos y 0 aprobados.
El mejor, volatilidad objetivo en USD/JPY: Sharpe de validación 0,46 frente a 0,48 manteniendo.

**Revelación:** las «ventajas» de Sharpe 5-7 en divisas de la ronda 2 eran el cierre desfasado de Yahoo, y con datos
limpios no queda ninguna reversión ni tendencia diaria aprovechable en las tres divisas grandes después de costes.
**Puerta cerrada:** divisas diarias con las familias del escáner. Si se vuelve a ellas, que sea con otra idea (por ejemplo
el carry: cobrar la diferencia de tipos con el funding del perpetuo), no con más parámetros.

## 44. Carry en divisas con el funding de Hyperliquid (18-12-2026) — `research/fx_carry.py`

Idea `carry-divisas-hl`, regla fijada antes (commit d685b86): pasa a papel solo si pasan A y B.

**A) Carry clásico 2004-2026** (Dukascopy diario + tipos interbancarios a 3 meses de FRED, con un mes de retraso):
| Par | Diferencial medio | Anual | Sharpe |
|---|---|---|---|
| EUR/USD | 1,20 % | +0,65 % | 0,08 |
| USD/JPY | 1,79 % | +1,08 % | 0,11 |
| GBP/USD | 0,79 % | −2,67 % | −0,30 |
Cartera: validación (09-2017 →) +1,7 % al año, Sharpe 0,30, t mensual 0,96, tercios 0,03 / −0,44 / 0,23 → **no pasa**.
En las tres divisas grandes el diferencial es pequeño y el movimiento del cambio se lo come.

**B) Perpetuos xyz** (360 días EUR y JPY, 214 GBP; cada día al lado que cobró funding la semana anterior):
- El funding **sí paga un carry, y más grande que el diferencial**: xyz:JPY −5,65 % al año (cobran los largos de
  USD/JPY; el diferencial es +2,4 %), xyz:EUR +3,30 % (cobran los cortos de EUR/USD; diferencial −1,7 %). Mismo
  signo que el carry clásico, el doble de tamaño. GBP sin relación clara (−3,05 %).
- Cartera: +10,4 % al año, t 2,66, +10,4 % en las dos mitades; funding cobrado 3,3 % frente a 0,95 % de costes → **pasa**.
  Pero la mayor parte de la ganancia es el movimiento del cambio en un solo año (la pata de EUR gana +16 %, casi todo
  por estar corta mientras el euro bajaba), no el funding: es un año, no una prima demostrada.

**Veredicto: no va a papel** (A no pasa). **Revelación:** el funding de los perpetuos de divisas de Hyperliquid paga
un carry de 3-6 % al año, el doble del diferencial de tipos. Cobrarlo sin el riesgo del cambio exigiría cubrir el par en
otro sitio (futuros del CME o un bróker): queda apuntado para cuando haya Interactive Brokers (ROADMAP).

## 45. Escáner universal, ronda 6: las X-Perps de OKX Europe (18-12-2026) — `research/scanner/` (`data.py --xperps`) + `research/xperp_check.py`

Idea `escaner-ronda6-xperps`, regla fijada antes (commit 15ad881). Las X-Perps son la vía regulada desde España
(OKX Europe Markets, MiFID II). Universo: las X-Perps de acciones, ETF y materias primas de la API (96 + 7), con su
subyacente en Yahoo; quedan **90 mercados** (sin historia: empresas privadas como ANTHROPIC u OPENAI; con < 250 días:
BSP, CBRS, DRAM, SKDD, SNXX, SPCX). Coste por lado = taker 0,05 % + medio diferencial de la foto de las 02:23 UTC del
18-12 (bolsa cerrada: prudente), mediana 15,5 pb (`research/scanner/xperp_costs.json`).

- **1.461 pares nuevos**; Benjamini-Hochberg sobre los 2.858 confirmatorios de las rondas 1-6 juntas: 119 significativos
  y **38 aprobados** en la ronda 6 (25 de ellos de «volatilidad objetivo», que es tamaño y no momento: no se llevan).
- **5 robustos:**

| Par | Sharpe valid. (mantener) | Anual valid. | Peor caída | t momento | Costes ×3 | Tercios |
|---|---|---|---|---|---|---|
| SOXL · IBS < 0,1 | 1,09 (0,84) | +51 % | −44 % | 2,39 | 0,93 | 0,20 / 1,32 / 1,01 |
| SOXL · VIX alto (k 0,1) | 1,06 (0,84) | +55 % | −54 % | 2,19 | 0,99 | 0,86 / 0,09 / 1,08 |
| TTWO · Bollinger (20, 2) | 0,94 (0,65) | +15 % | −26 % | 2,29 | 0,84 | 0,31 / 0,16 / 0,90 |
| TTWO · RSI(2) < 5 | 0,89 (0,65) | +13 % | −18 % | 2,63 | 0,75 | 0,28 / 0,15 / 0,85 |
| NOW · VIX alto (k 0,2) | 0,88 (0,11) | +11 % | −11 % | 2,54 | 0,54 | 0,33 / 0,48 / 1,05 |

- **Réplica y funding** (`xperp_check.py`, velas de 1 h de la X-Perp al cierre de Nueva York frente a Yahoo):
  - SOXL: 124 días, correlación 0,998, funding +14,6 %/año → neto +48 % (IBS) y +52 % (VIX) → **pasan**.
  - TTWO (22 días) y NOW (36 días): correlación 0,997-0,998 y funding ~0, pero **faltan días** (≥ 60) → se repite
    el 01-03-2027. Además mueven muy poco (TTWO 0,03 M$/día, NOW 0,1 M$/día).
- **Aviso para `ibs_xp_qqq`:** el IBS de QQQ en X-Perp sale aprobado (Sharpe 0,84 frente a 0,80) pero **no robusto**:
  con costes ×3 cae a −0,12. Opera mucho (exposición 46 %) y el margen sobre mantener es estrecho: es la de X-Perps
  más sensible al coste. Sigue en papel como comparación con Hyperliquid (palanca 1d), sin ilusiones.
- INTC (IBS) y AVGO (RSI(2)) también aprueban y caen solo por el coste o el momento: candidatos de una ronda 6b con el
  diferencial medido en sesión por la grabadora.

**Ronda 6b (21-12-2026, 18:25-18:31 UTC, bolsa abierta):** 12 fotos del libro de las 103 X-Perps en 6 minutos
(`research/scanner/xperp_costs_sesion.json`). **El diferencial en sesión casi no baja:** mediana 18,5 pb frente a 21,1 pb
de la foto nocturna del 18-12. INTC 5,2 pb (de noche 5,3), AVGO 12,4 (16,0), QQQ 4,0 (2,7), SOXL 4,7 (4,8), SPY 8,7 (11,8),
TTWO 16,5 (6,3), NOW 17,7 (17,8); bajan mucho AAPL (5,9 frente a 14,9), AMD (7,1 frente a 13,8) y ORCL (8,2 frente a 17,0).
Conclusión: la foto nocturna no era demasiado prudente; **INTC y AVGO no se salvan por el coste** (cambia ≤ 0,02 pp por
lado), así que la ronda 6 se queda como está y no hace falta repetir el escáner. Las X-Perps siguen siendo caras para todo
lo que no sea SOXL, NVDA, QQQ, MU, INTC o TSLA (≤ 6 pb). TTWO, que esperaba el 01-03-2027, empeora en sesión (16,5 pb):
apuntado para esa revisión.

**Veredicto:** a papel **`vix_xp_soxl`** (VIX alto → SOXL en la X-Perp). El IBS de SOXL en X-Perp ya estaba en papel
desde la mañana (`ibs_xp_soxl`, palanca 1d): la ronda lo confirma. **Revelación:** SOXL es el mercado donde mejor
viajan nuestras ventajas de bolsa a la vía regulada (diferencial 2-5 pb, 7 M$/día); las acciones sueltas tienen
diferenciales de 10-40 pb en X-Perps y se comen las estrategias que operan mucho. SOXL ya está en cuatro estrategias
(dos en Hyperliquid y dos en X-Perps), todas sobre los semiconductores ×3: el director debe tratarlas como una sola
apuesta (se mueven juntas).

## 46. Estacionalidad intradía en cripto (18-12-2026) — `research/estacionalidad.py`

Idea `estacionalidad-intradia-cripto` (investigador, territorio ⬜ del mapa), regla fijada en `ideas.json` antes de
ejecutar. Velas de 1 h de los perpetuos de Binance 2020-01 → 2026-11 y su funding real. Estar largo o corto cada día en
una ventana fija (entrada a la hora h, salida L = 1-8 h después): 288 combinaciones por mercado. Coste 13 pb ida y vuelta
(taker de Hyperliquid + 2 pb por lado) y ×2. Diseño hasta el 31-05-2023, validación desde el 01-06-2023.

| Mercado | Elegida en diseño | Diseño neto ×1 | Validación neto ×1 | Últimos 12 m | Combinaciones > 0 en las dos mitades |
|---|---|---|---|---|---|
| BTC | 19 h +4 h largo | −0,5 pb (t −0,1) | −7,1 pb (t −2,8) | −7,3 pb | 0 de 288 |
| ETH | 15 h +8 h largo | +10,4 pb (t 1,4) | −6,6 pb (t −1,1) | −9,0 pb | 0 de 288 |
| Cesta de 8 | 04 h +4 h largo | +6,3 pb (t 1,2) | −12,5 pb (t −3,7) | −19,1 pb | 0 de 288 |

Cada mitad tiene ~1.250 días por combinación. Al revés (elegida en validación, medida en diseño) también pierde en los
tres. **No pasa.**

**Lo único que se repite:** las horas de 21 a 23 UTC (el cierre de la bolsa de EE. UU.) son las mejores en los tres
mercados. Largo de 21 h a 23 h, en bruto: BTC +8,0 pb (t 2,9) y +6,0 pb (t 3,2) en las dos mitades; ETH +8,0 y +9,1; cesta
+8,6 y +7,8. Es real, pero (a) está por debajo de los 13 pb de costes de taker y (b) **se ha apagado**: en los últimos 12
meses, +0,6 pb en BTC, +1,7 en ETH y +0,7 en la cesta (t < 0,4). La hora de 14 h UTC (apertura de EE. UU.) es la peor
(−1,3 a −3,2 pb) y la de 23 h también (−1,4 a −2,6 pb).

**Revelación:** la estacionalidad horaria de cripto existe en bruto (unos pocos pb) pero no da para operar como taker, y
la más conocida (la de las 21-23 h) ha desaparecido en el último año, igual que los listados de Binance (§33): lo
publicado caduca. Como mucho sirve como **momento de ejecución** dentro de otra estrategia (no comprar a las 14 h, no
vender a las 21 h), con un efecto de pocos pb.
## 47. Deriva previa a la Fed (18-12-2026) — `research/fomc.py`

Idea `fomc-deriva`, regla fijada antes (commit ebc5f0d; la fuente de BTC se cambió a Coinbase en 2f8bb25 antes de
ver resultados, porque Binance no llega a 80 reuniones). (§46 queda para el PR del investigador del 18-12.)
96 reuniones programadas de la Fed (2015-2026, federalreserve.gov, sin las de urgencia; `research/fomc_fechas.csv`).
Costes 13 pb ida y vuelta.

| Ventana | Día de la Fed (bruto) | Resto | t | 2015-2020 neta | 2021-2026 neta | Veredicto |
|---|---|---|---|---|---|---|
| SPY, cierre → cierre | +0,01 % | +0,05 % | −0,34 | −0,14 % | −0,11 % | no pasa |
| QQQ, cierre → cierre | +0,18 % | +0,07 % | +0,75 | −0,02 % | +0,11 % | no pasa |
| BTC, 24 h antes (14:00 → 14:00 NY) | **+0,67 %** | +0,17 % | **+1,64** | **+0,61 %** | **+0,46 %** | no pasa (t < 2) |
| BTC, 24 h después | −0,06 % | +0,17 % | −0,53 | +0,49 % | −0,88 % | no pasa |

**Revelación:** la deriva previa a la Fed **ya no está en la bolsa** (SPY: nada desde 2015, como se vio publicada en
1994-2011 y luego desaparecer), pero **aparece en BTC**: las 24 h antes de cada reunión suben +0,67 % de media, unas
cuatro veces lo normal, y gana neta en las dos mitades. Con 8 reuniones al año, t = 1,64 no llega al listón: es un
**indicio**. Una prueba hacia delante tardaría años (≥ 40 reuniones). Puerta: lo mismo con otros datos macro que se
saben de antemano y son más frecuentes (IPC y empleo de EE. UU., ~24 al año), y con más criptos (ETH, SOL) para tener
más casos. Después de la reunión, desde 2021, BTC tiende a bajar (−0,75 % bruto): «comprar el rumor, vender la noticia».

## 48. Pares entre perpetuos (18-12-2026, tarde) — `research/pares.py`

Idea `pares-perpetuos` (investigador, territorio ⬜ del mapa), regla fijada en `ideas.json` antes de descargar datos.
Velas de 1 h de 24 perpetuos USDT de Binance con historia desde 2021-01 (276 pares) y su funding real, 2021-01 → 2026-11.
Diferencial log A − β·log B con β, media y desviación de las 720 h anteriores; entrada |z| ≥ 2, salida |z| ≤ 0,5 (o si
cruza el cero en una hora), stop |z| ≥ 4 o 168 h; mismo importe en cada pata; coste 13 pb por pata ida y vuelta y ×2.
Diseño hasta el 30-09-2023, validación desde el 01-10-2023.

| Conjunto | Operaciones | Bruto | Neto ×1 | Neto ×2 |
|---|---|---|---|---|
| Los 276 pares · diseño | 31.338 | −33,1 pb | −46,0 pb (t −14,7) | −59,0 pb |
| Los 276 pares · validación | 36.745 | −18,8 pb | −31,6 pb (t −15,6) | −44,6 pb |
| Los 276 pares · desde 2025-12 | 10.562 | −3,7 pb | −16,0 pb (t −4,9) | −29,0 pb |
| 10 elegidos en diseño · en muestra | 1.100 | +69,5 pb | +56,9 pb (t 4,5) | +43,9 pb |
| 10 elegidos en diseño · **validación** | 1.159 | +8,2 pb | **−4,1 pb (t −0,3)** | −17,1 pb |
| 10 elegidos en diseño · desde 2025-12 | 294 | −11,1 pb | −22,7 pb | −35,7 pb |
| 10 elegidos en validación · medidos en diseño | 1.095 | −17,6 pb | −30,2 pb (t −2,0) | −43,2 pb |

Elegidos en diseño: LTC/TRX, DOT/XTZ, ATOM/XTZ, LINK/EOS, ATOM/NEAR, ETH/EOS, DOT/NEAR, AAVE/EOS, UNI/VET, DOT/TRX. Solo
14 de 276 pares ganan netos en las dos mitades. **No pasa.**

**Lo llamativo:** la reversión pierde **antes de costes** en todos los años (bruto 2021 −89 pb, 2022 −5, 2023 −11,
2024 −33, 2025 −12, 2026 −5) y casi igual en pares con BTC/ETH que sin ellos. Cuando dos criptos se separan 2
desviaciones, lo más habitual es que sigan separándose: el 44 % de las operaciones vuelve (+277 pb de media) y el resto
acaba en stop o a las 168 h (−225 a −278 pb). Darle la vuelta (seguir la separación) daría +19 pb en bruto en validación,
pero en el último año solo +3,7 pb, por debajo de los 13 pb de costes: tampoco sirve como taker.

**Revelación:** entre criptos, una separación de precios no es ruido que se corrige, sino casi siempre una noticia de
una de las dos monedas (un cambio de valoración que se queda). La correlación no es un ancla. Los pares solo tendrían
sentido donde haya un **ancla mecánica** que obligue a volver (el mismo activo envuelto o en otro exchange, un token de
staking frente a su base, un índice frente a sus componentes): eso es arbitraje, no estadística.

## 49. Macro antes de los datos: IPC y empleo de EE. UU. (18-12-2026) — `research/macro_previa.py`

(Numerada 49 porque el PR 3 del investigador, aún sin fusionar, usa la 48.) Regla fijada antes en `ideas.json`
(`macro-previa-cripto`). Fechas oficiales de FRED (release 10 = IPC, 50 = empleo; `recolectar.py fred-fechas` desde el VPS,
porque bls.gov da 403 también allí). Ventana de 24 h que acaba a las 8:00 de Nueva York, media hora antes del dato
(velas de 1 h de Coinbase). Base: las mismas ventanas en 2.418 días laborables sin dato ni Fed. Coste 0,16 % ida y vuelta.

| BTC, 24 h antes | n | bruta | base | neta | 2016-2020 neta | 2021-hoy neta | t frente a base | ETH |
|---|---|---|---|---|---|---|---|---|
| IPC | 138 | +0,50 % | +0,18 % | +0,34 % | +0,19 % | +0,47 % | +1,11 | +0,75 % (base +0,20 %) |
| Empleo | 133 | −0,17 % | +0,18 % | −0,33 % | −0,04 % | −0,58 % | −1,13 | −0,49 % |
| Los dos | 271 | +0,17 % | +0,18 % | +0,01 % | +0,08 % | −0,05 % | −0,02 | +0,14 % |

**No pasa ninguna.** El IPC cumple todo menos el listón estadístico: gana neta en las dos mitades, supera a la base en las
dos y ETH va igual (+0,75 %), pero t = 1,11 y no sobrevive a la corrección por pruebas múltiples: **indicio**, como la Fed
(§47). Antes del empleo pasa lo contrario: baja, sobre todo desde 2021. Juntos se anulan. Informativo: SOL antes de los
datos −0,49 %; BTC 24 h después del dato −0,13 % (t −0,5); IPC, empleo y Fed juntos +0,24 % (t +0,3).

**Revelación:** no hay una «subida antes de cualquier dato»: depende de qué dato. Antes del IPC y de la Fed (los dos sobre
la inflación y los tipos) BTC tiende a subir; antes del empleo, a bajar. Si es real, es algo propio de lo que el mercado
espera de la inflación, no un efecto general de «evento conocido». Con ~12 IPC y 8 Fed al año, confirmarlo hacia delante
tardaría años. Puerta: los dos indicios apuntan a la inflación; mirarlo con otros datos de inflación (PCE, IPP) o con la
sorpresa del dato (lo publicado frente a lo esperado), que haría falta conseguir.

## 50. Altas de contado de Upbit y Binance en el contado de OKX Europe (18-12-2026) — `research/listing_spot_eea.py`

Idea `listado-contado-okx-eea`, regla fijada antes (commit b77372b). Salió del repaso de descartes con las cuatro
preguntas: el contado de OKX Europe es caro para microtransacciones, pero es legal en España (MiCA) y está en la cuenta
del usuario. Sucesos de §39 (Upbit 269 con todo lo recogido, Binance 231); precio del par en USDT del contado de OKX que
ya cotizaba 10 min antes y existe hoy. **132 medidos** (Upbit 95, Binance 37), 2019-2026. Largo 1 h, coste 0,70 %
(taker los dos lados, comisiones Lv1 de la cuenta).

| | n | Media neta | Mediana | t diario |
|---|---|---|---|---|
| Mitad 1 (hasta 06-02-2025) | 67 | +4,83 % | +0,76 % | +2,72 |
| Mitad 2 | 65 | +1,12 % | +0,26 % | +0,98 |
| **Total** | **132** | **+3,00 %** | **+0,47 %** | **+2,81** |

**Pasa la regla fijada** (las dos mitades > 0, mediana > 0, t ≥ 2). El mayor suceso es el 11 % de las ganancias; sin las
5 mejores la media sigue en +1,4 %; gana el 52 % de las veces.

Matices que no deciden pero pesan:
- **Se debilita:** desde 2025 (n=67) media +0,96 % y mediana −0,01 %; 2025 −1,55 %, 2026 +2,76 %.
- **Binance mueve más que Upbit:** Binance +7,47 % (mediana +2,25 %), Upbit +1,26 % (mediana −0,25 %).
- **Supervivencia:** solo cuentan los pares que existen hoy; los retirados (a menudo los que se hundieron) no están.
- **USDT no se puede operar** en OKX Europe desde el 1-7-2026 (MiCA). 127 de las 132 monedas tienen hoy par en USDC o
  EUR, pero son mucho más estrechos de liquidez: spread mediano USDT 12 pb, **USDC 44 pb, EUR 79 pb**. Cruzar el spread
  del par en USDC dos veces cuesta ~0,4 % más: la media quedaría en torno a +2,3 % y la mediana alrededor de 0. Y en un
  alta, con el precio disparándose, el spread de un par poco líquido puede abrirse más.

**Lectura:** el indicio de §39 aguanta con precios y comisiones de OKX Europe, pero lo que de verdad se podría operar
(pares en USDC) no está medido: las velas en USDT no dicen cuánto se abre el par en USDC en esos minutos.
**Siguiente paso:** prueba hacia delante en papel en el contado de OKX Europe con el libro en vivo del par en USDC (el
spread real de cada suceso), y antes, que el usuario confirme en la app que no puede operar pares en USDT.


## 51. Tono de las noticias de GDELT y BTC (22-12-2026) — `research/tono_noticias.py`

Regla fijada el 18-12 en `ideas.json` (`tono-noticias-btc`). Se usa el tono medio diario de GDELT para «bitcoin OR
cryptocurrency» en inglés. Un día es suceso si su tono se aleja 2 desviaciones o más de la media de los 60 días anteriores:
por debajo es «miedo» y por encima «euforia». Se mide BTC del cierre de ese día al del siguiente, con un coste de 13 pb. El
sentido (seguir o ir en contra) se elige en la mitad de diseño (2017-2021) y se prueba sin tocar en la de validación
(2022-2026). Datos del VPS (`recolectar.py gdelt-tono`, copia del 22-12): **2.724 de 3.470 días** (79 %). Faltan días
sueltos, sobre todo en 2021 (179), 2023 (154) y 2025 (199), porque GDELT corta a menudo.

| BTC 1 día | diseño: n, sentido, neta, t | validación: n | neta | t |
|---|---|---|---|---|
| Miedo (z ≤ −2) | 81, comprar, +0,19 %, 0,42 | 75 | −0,51 % | −1,48 |
| Euforia (z ≥ +2) | 9, vender, +1,99 %, 1,83 | 11 | −0,01 % | −0,01 |

**NO PASA ninguno de los dos lados.** En validación, el miedo va en contra de lo elegido (t −1,48), y la euforia tiene 11
casos con resultado 0. Informativo: a 3 días tampoco (miedo −0,06 %, t −0,10), ni el volumen de noticias. Los días que
faltan (21 %) no pueden cambiar el veredicto: para pasar haría falta que la t del miedo pasara de −1,48 a +2.

Cuatro preguntas antes de descartar:
1. ¿Otra estrategia? El tono diario es demasiado lento para las microtransacciones. Queda la familia «noticias» del cerebro
   (titulares etiquetados al minuto, revisión del 15-01-2027), que es otra cosa.
2. ¿Dato o señal? Puede servir de contexto para el vigilante, pero sin ventaja demostrada no aporta más que el precio.
3. ¿Poco de verdad? En validación, cero o negativo: no es una cuestión de escala.
4. ¿Cambia con el tiempo? Solo con otra fuente o un sentimiento mejor medido (FinBERT, punto 8 de la lista única).

## 52. Régimen de volatilidad: ¿tendencia o reversión según el mercado esté nervioso? (19-12-2026) — `research/regimen.py`

Ideas `regimen-volatilidad` y `tendencia-en-calma` (investigador, territorio ⬜ del mapa), reglas fijadas en `ideas.json`
antes de ejecutar cada una. Velas diarias y funding real de perpetuos USDT de Binance. Régimen: volatilidad de 30 días de
BTC frente a su mediana de los 365 días anteriores. Señal: signo del rendimiento de 7 días. Cartera igual por moneda,
reajuste diario, 6,5 pb por unidad de rotación (×1) y 13 pb (×2). Medias en pb por día de la cartera entera.

**1) Interruptor (nervioso → tendencia, tranquilo → reversión), cesta de §48 (24 monedas):**

| Periodo | Días | Interruptor neto ×1 | Tendencia pura | Reversión pura | Tendencia en nervioso (bruto) | Tendencia en tranquilo (bruto) |
|---|---|---|---|---|---|---|
| 2022-02 → 2023-09 | 607 | −21,7 (t −1,8) | +5,2 | −10,0 | −18,7 (n=185) | +19,2 (n=422) |
| 2023-10 → 2026-11 | 1.157 | −5,7 (t −0,7) | +4,5 | −8,9 | +3,3 (n=610) | +10,5 (n=547) |
| 2025-12 → 2026-11 | 365 | −15,1 (t −1,3) | +8,3 | −12,8 | −2,0 (n=189) | +24,0 (n=176) |

No pasa: pierde en todo. Sale lo contrario de lo esperado: la tendencia gana en días **tranquilos** y no en los nerviosos.

**2) Tendencia solo en calma, en una cesta distinta fijada antes** (30 perpetuos que no estaban en §48, cada uno mientras
cotiza; idea nueva porque nació de mirar la primera):

| Periodo | Días | Calma neto ×1 | ×2 | Tendencia pura | Calma sin los 10 mejores días |
|---|---|---|---|---|---|
| 2022-01 → 2023-09 | 607 | +17,4 (t +1,6) | +15,7 | +6,1 | +0,2 |
| 2023-10 → 2026-11 | 1.157 | +2,1 (t +0,4) | +0,9 | +4,8 | −6,3 |
| 2025-12 → 2026-11 | 365 | +9,0 (t +1,2) | +7,8 | +7,7 | −6,0 |
| Todo | 1.764 | +7,4 (t +1,4) | | | |

No pasa: t < 2 en todo el periodo, en la segunda mitad queda por debajo de la tendencia pura y 10 días explican toda la
ganancia (cola pesada: indicio). Por años: +17,5 / +14,1 / +6,3 / −10,1 / +10,1 (2022-2026). Ambas **descartadas**.

## 53. Avisos malos de Upbit → corto (19-12-2026, tarde) — `research/upbit_retiradas.py`

Idea `upbit-retiradas` (investigador, lado «retiradas» del territorio de listados), regla fijada antes (commit b594a7a).
Upbit avisa en tres pasos: «유의 촉구» (llamada a la cautela), «거래 유의 종목 지정» (moneda de riesgo) y «거래지원 종료»
(retirada, casi siempre un mes después de la etiqueta). Primer aviso malo de cada moneda sin otro en los 90 días previos:
130 episodios 2020-2026, **73 medidos** con perpetuo que ya cotizaba (Binance 71, Bybit 2). Corto, entrada aviso + 2 min,
coste 0,20 % ida y vuelta. Corte de mitades: 10-02-2026.

| H | Mitad 1 (hasta 02-2026): media neta · mediana · t | Mitad 2: media neta · mediana · t · sin los 5 mejores |
|---|---|---|
| 15 min | −0,14 % · +0,19 % · 0,0 | +0,94 % · −0,11 % · +1,75 · −0,10 % |
| 1 h | −0,80 % · −0,07 % · −0,7 | +1,72 % · −0,06 % · +1,72 · −0,32 % |
| 4 h | −0,40 % · −0,20 % · −0,2 | +2,93 % · +1,20 % · +2,36 · +0,54 % |
| 24 h | −3,08 % · −0,20 % · −1,0 | **+4,95 % · +2,96 % · +3,01 · +2,07 %** |

1→2: elegida 15 min → +0,94 % (t 1,75, mediana −0,11 %): **no cumple**. 2→1: elegida 24 h → −3,08 %: **no cumple**.
Últimos 12 meses (15 min, n=40): +0,90 %. **No pasa.**

- Por tipo (24 h): «moneda de riesgo» +4,27 % (n=35, t 2,1, sin los 5 mejores +1,13 %); «cautela» −2,00 % (n=37).
- Antes del aviso no hay fuga: 60 min antes −0,44 % de media, 0,00 % de mediana.
- Largo tras quitar la etiqueta («지정 해제», n=12): 1 h −1,37 %, 24 h +1,80 % con mediana −1,94 %: nada.

**Revelación:** el aviso de riesgo de Upbit no movía el precio fuera de Corea hasta 2025 y en 2026 sí (todos los
horizontes cambian de signo en la mitad 2). En 2026 Upbit pone la etiqueta a monedas grandes (DOT, SAND, INJ, APE, EGLD)
y los minoristas coreanos pesan más: es la misma fuerza que §39 (dinero minorista que entra o sale), pero aún sin
pruebas de que dure. Puerta: prueba hacia delante del corto 24 h tras «moneda de riesgo» (`upbit-riesgo-papel`, necesita
un tipo nuevo en la fuente `upbit`) y usar la etiqueta como filtro de largos.

## 52b. Régimen de volatilidad, segunda prueba (20-12-2026) — `research/regimen_b.py`

_Nota de la fusión: la tanda del 20-12 no vio el PR del 19-12 (§52) y repitió la idea con otra configuración. Se deja como segunda prueba: mismo veredicto, más casos en contra del interruptor. Como se han probado dos configuraciones, cualquier variante futura cuenta como tercera._

Idea `regimen-volatilidad` (territorio ⬜ del mapa), regla fijada antes (commit 6e4f1dc). 24 perpetuos de Binance (los de
§48), velas diarias y funding real, 2021-2026. «Nervioso» = volatilidad de 20 días por encima de su mediana de los 365 días
anteriores. Tendencia = signo de 20 días; reversión = contra el signo de 3 días. Posición ±1 al día siguiente, cartera de
igual peso, 6,5 pb por unidad de cambio (×1). Mitades: hasta 09-2023 (617 días con ventana completa) y desde 10-2023 (1.157).

| Táctica (×1, pb al día) | Diseño | Validación | Desde 2025-12 |
|---|---|---|---|
| **Interruptor** (tendencia en nervioso, reversión en tranquilo) | −14,0 (t −1,32) | −2,1 (t −0,32) | +3,9 |
| Contrario (reversión en nervioso, tendencia en tranquilo) | +2,8 (t 0,27) | +8,5 (t 1,28) | +11,8 |
| Tendencia siempre | −2,2 | +9,2 (t 1,18) | +13,2 |
| Reversión siempre | −8,6 | −2,4 | +3,0 |

Por régimen (pb por moneda-día, 24.000-28.000 casos por celda): la reversión gana en días nerviosos (+15,0 y +3,1) y
pierde en tranquilos (−18,3 y −8,4); la tendencia da −3,1/+4,5 en nerviosos y −3,0/+14,2 en tranquilos.

**No pasa** (pierde en las dos mitades, ×2 también, y queda por debajo de tendencia siempre). La hipótesis de los libros
(tendencia cuando hay movimiento) va al revés en cripto diaria: tras días nerviosos los precios **revierten**. Lo contrario
gana en las dos mitades pero con t < 2 y elegido a la vista: idea nueva `regimen-contrario` (indicio), pendiente de datos
nuevos. Límites: ejecución al cierre diario sin spread aparte (favorece a todas por igual); una sola configuración
(20/365/20/3); las monedas son las 24 que sobrevivieron desde 2021 (sesgo de supervivencia a favor de la tendencia).

## 53b. Corto tras los avisos de Upbit: prudencia, vigilancia y retirada (20-12-2026, tarde) — `research/upbit_retiradas_corto.py`

_Nota de la fusión: segunda prueba sobre los avisos de Upbit; la del 19-12 (§53) miraba el primer aviso malo por moneda y entraba a los 2 min; esta, cada tipo de aviso desde la vela de 1 h siguiente. Ninguna pasa; juntas dicen lo mismo: el golpe es de minutos._ Idea `upbit-retiradas-corto`, regla fijada antes (commit
f0dc87d). 220 avisos de Upbit desde 2020 (`edge-lab-backup/externos/upbit_avisos.jsonl`): «유의 촉구» (llamada a la prudencia,
48), «유의 종목 지정» (valor en vigilancia, 92) y «거래지원 종료» (retirada, 80); 122 con perpetuo de Binance. Corto a la
apertura de la primera vela de 1 h que empieza después del aviso, con funding real; 20 pb ida y vuelta (×2: 40 pb).
Corte por la mediana: 26-02-2026 (88 de los 122 casos son de 2025-2026).

| Grupo · plazo (×1) | 1.ª mitad: media · mediana · t · n | 2.ª mitad |
|---|---|---|
| Todos · 1 h | −0,27 % · −0,20 · −1,04 · 61 | −0,22 % · −0,01 · −1,10 · 61 |
| Todos · 24 h | −1,81 % · −0,17 · −0,97 · 60 | −0,28 % · −0,20 · −0,13 · 61 |
| Todos · 72 h | −1,04 % · −0,02 · −0,47 · 60 | +0,59 % · +1,14 · +0,44 · 59 |
| Aviso · 72 h | −5,82 % · +0,06 · −1,05 · 27 | +5,29 % · +3,18 · +1,24 · 12 |
| Vigilancia · 72 h | +4,05 % · +2,17 · +1,82 · 20 | −1,44 % · −0,10 · −0,41 · 30 |
| Retirada · 72 h | +1,07 % · −0,11 · +0,79 · 13 | +0,85 % · +3,99 · +0,14 · 17 |

Elegida en la 1.ª mitad (vigilancia 72 h) → en la 2.ª −1,44 % ×1, −1,64 % ×2, t −0,41. Elegida en la 2.ª (aviso 72 h) → en la
1.ª −5,82 %, t −1,05. **No pasa.** Cubierto con BTC: 1 h −0,12 %, 24 h −0,90 %, 72 h +0,07 %. Colas: el corto en SRM
(14-11-2022, FTX) pierde −138 % y otros cuatro −46 a −54 % (INIT, DRIFT, DENT a la baja sí ganan; KAVA, APE, RESOLV, HIFI suben
+20 a +41 % después del aviso).

**Calibración que es revelación:** una primera ejecución entraba, por un fallo del script, en la vela que abre a la misma hora
en punto del aviso (Upbit publica muchos a las 05:00-07:00 UTC exactas). Así salía +1,81 % a 1 h en la 2.ª mitad (t 2,96).
Entrando en la vela siguiente, −0,22 %. **Todo el movimiento ocurre en la primera hora**, probablemente en minutos; después
no queda nada, y a 24 h lo que hay es más bien un rebote.

**Revelación:** los avisos de Upbit sí golpean el precio fuera de Corea, pero el golpe se lo lleva quien llega en minutos.
Puertas: (1) medirlo con velas de 1 min entrando a los 2-5 min, que es lo que tarda el vigilante (`upbit-retiradas-minutos`);
(2) el lado contrario, el rebote tras el pánico, a 24-72 h (`upbit-avisos-rebote`, indicio débil visto después de los datos);
(3) como **filtro de riesgo**: no abrir microtransacciones en una moneda con aviso reciente de Upbit.

## 54. Tope de pérdida para la v10: stop más cerca o menos tiempo (20-12-2026) — `research/mm_tope.py`

Idea `mm-v10-tope`, regla fijada antes (commit 8868d47). Contrafactual sobre 2.133 operaciones cerradas reales de las
versiones con la salida de la v10 (v4, v7, v10, v11; stop de catástrofe 10 %, 4 h, empate a los 30 min) en los perpetuos
de OKX, copia del 20-12. Velas de 1 min desde el minuto siguiente a la entrada; stop a −S − 5 pb − comisiones.

| Stop · máx. | Mitad 1 (suma %) | Mitad 2 (suma %) | v10 en € (toda la copia) |
|---|---|---|---|
| Real | −26,5 | −134,9 | — |
| 10 % · 4 h (la actual, con el modelo) | −46,8 | −148,3 | −5,87 |
| **1 % · 1 h** (la mejor en las dos mitades) | **−7,8** | **−103,8** | −4,14 |
| 3 % · 4 h | −39,5 | −145,5 | −6,94 |
| 5 % · 4 h | −38,2 | −166,9 | −7,84 |

**No pasa** por el criterio (b): la peor operación de la mitad 2 sigue en −12,10 % con cualquier stop. El stop del 1 %
mejora la suma en las dos mitades (≈ 100 operaciones cambian en cada una: evidencia sobre la suma), pero en la v10 son
+1,7 € en cinco días frente a la salida actual: no arregla el problema.

**Revelación: la cola que hunde la familia es instantánea.** JELLYJELLY cayó un 30 % en la vela de las 19:37 del 19-12 y
un 40 % en diez minutos: siete de las 14 peores operaciones (−10 a −12 %) duraron menos de un minuto, y la v7 (sin pausa)
volvió a entrar cinco veces en siete minutos en plena caída. Ningún stop corta eso: el precio salta por encima. Antes del
desplome hubo media hora de velas con rangos del 3-5 % por minuto. Puerta: **no cotizar mientras la moneda está
desbocada** (freno de volatilidad, `mm-freno-volatilidad`), y el filtro de avisos de Upbit (ROADMAP 2c).

Límites: el modelo con la salida actual sale peor que la realidad (seis operaciones: mechas de vela que el laboratorio no
vio); por eso las filas se comparan también entre sí. Cinco días de datos y monedas que se repiten entre versiones
(no son operaciones independientes).

## 55. Freno de volatilidad para las microtransacciones (20-12-2026) — `research/mm_freno.py`

Idea `mm-freno-volatilidad` (de la revelación de §54), regla fijada antes (commit 6fae157). Mismas 2.133 operaciones: si en
los N minutos anteriores a la entrada alguna vela de 1 min tuvo un rango ≥ R, la operación no se hace.

| Rango · ventana | Mitad 1 (suma %) | evita | Mitad 2 (suma %) | evita |
|---|---|---|---|---|
| Real | −26,5 | — | −134,9 | — |
| 2 % · 15 min | +13,2 | 543 | −16,8 | 633 |
| **3 % · 15 min** (elegida en la 1.ª) | **+32,5** | 346 | **−36,8** | 446 |
| **3 % · 30 min** (elegida en la 2.ª) | +27,6 | 402 | +1,6 | 484 |
| 5 % · 30 min | −45,8 | 204 | −37,2 | 328 |

**No pasa** por el criterio (b): para mejorar hay que saltarse el 38-42 % de las operaciones (límite fijado: 30 %). Pero el
efecto es grande y en las dos mitades: las operaciones hechas con la moneda agitada (algún minuto con rango ≥ 3 % en el
último cuarto de hora) suman −98 % y −54 %; las hechas en calma, +33 % y −37 %. **Evidencia sobre la suma** (cientos de
operaciones evitadas por mitad), indicio como regla.

**En la v10 no ayuda:** −1,48 € real frente a −2,52 € con el freno (y −3,14 € con el freno y el stop del 1 %). Sus dos
peores operaciones del 19-12 (WOO −6,87 €, 69 min; AXIS −5,39 €, 4 h) fueron derivas lentas en monedas tranquilas, no
desplomes; el freno le quita en cambio parte de lo ganado el 17-12.

**Revelación: las pérdidas de la familia y las de la v10 son de dos tipos.** (1) Desplomes de segundos en monedas que ya
venían agitadas (JELLYJELLY): los evita un freno de volatilidad, no un stop. (2) Derivas lentas contra la posición durante
una o varias horas (WOO, AXIS): ni el freno ni el stop del 1 % las arreglan sin quitar ganancias, porque muchas
operaciones buenas también pasan por −1 % antes de volver. Con cinco días de datos no se puede separar más. Puertas:
medir hacia delante en papel (freno y stop como versiones nuevas) y, para las derivas, el tamaño: la v10 pone hasta el
90 % del capital en una sola moneda.


## 56. Corto en los minutos siguientes a un aviso de Upbit (21-12-2026) — `research/upbit_minutos.py`

Idea `upbit-retiradas-minutos` (puerta de §53b), regla fijada antes (commit «Investigador: regla fijada para
upbit-retiradas-minutos»). Los mismos avisos de §53b (prudencia, vigilancia, retirada), 123 con velas de 1 min del
perpetuo de Binance; corte 26-02-2026 (61 y 62 sucesos). Corto a la apertura de la primera vela de 1 min que empieza
≥ 5 min después de la publicación en Upbit; salida a 15, 60 o 240 min; 20 pb (×2: 40 pb). 12 configuraciones.

**No pasa.** Elegida en la 1.ª mitad: vigilancia 240 min (+1,87 %, n 20) → en la 2.ª +1,06 % ×1, +0,86 % ×2, mediana
+0,23 %, t 1,43 (n 30), y el 56 % de la ganancia la pone una moneda. Elegida en la 2.ª: aviso 240 min (+2,85 %, n 12) → en
la 1.ª −1,66 %, t −1,11 (n 28). Todos juntos a +5 min: −0,42 / −0,10 % a 15 min, −0,40 / +0,02 % a 60 min (bruto: −0,05 %,
+0,01 %, mediana 0,00 %, n 123).

**Llegar tarde (informativo, todos, ×1, mitad 1 | mitad 2):**

| Entrada | 15 min | 60 min | 240 min |
|---|---|---|---|
| +0 min (primer minuto) | +0,38 % (t 0,3) · **+1,85 % (t 3,7)** | +0,52 % · +2,30 % (t 3,0) | +1,00 % · +2,03 % (t 2,1) |
| +2 min | +0,09 % · +0,19 % | +0,04 % · +0,59 % | +0,61 % · +0,40 % |
| +5 min (la regla) | −0,42 % · −0,10 % | −0,40 % · +0,02 % | +0,09 % · +0,13 % |
| +10 min | −0,29 % · −0,27 % | +0,27 % · +0,06 % | +0,40 % · +0,02 % |
| +30 min | −0,30 % · +0,11 % | −0,06 % · +0,17 % | +0,32 % · −0,20 % |

En bruto, entrando en el primer minuto: +1,32 % a 15 min (mediana +0,54 %, n 123); a +5 min, nada. Deriva de los 60 min
previos: −0,70 % de media (mediana 0,00 %): algo de fuga en unos pocos casos. Colas: UXLINK (−42 %, 09-2025, hackeo) y STMX
(−26 %) en un lado; AERGO, KERNEL, RVN y KAVA (+11 a +17 % en contra del corto) en el otro.

**Revelación: el golpe de un aviso de Upbit dura uno o dos minutos.** Todo lo que se puede ganar está en el primer
minuto (y solo en 2026: la mitad 1 no da t ≥ 1 ni entrando en el minuto 0); a los 2 min queda una cuarta parte y a los 5
no queda nada. El vigilante mira Upbit cada 2 min: llega tarde por construcción. Hay servicios de pago que venden la
detección en ≤ 1 s: es una carrera de latencia que perderíamos con un VPS pequeño y sondeo HTTP.

## 57. Funding extremo con stop de catástrofe (21-12-2026) — `research/funding_stop.py`

Regla fijada antes (ideas.json `funding-extremo-stop`, commit 2387481). La regla de `funding_extreme` (§32: funding ≥ 0,2 %
por 8 h, en contra del lado que paga, 72 h) con un stop S del 10, 20 o 30 % mirado con el máximo y el mínimo de cada vela de
1 h, saliendo a −S − 0,5 % (o a la apertura si ya abre peor). 102 perpetuos USDT de OKX con ≥ 5 M$, 15-09 a 21-12-2026:
**132 sucesos en 63 días** (2,1 por día con suceso; hasta 10 el mismo día: van en ráfagas). Dentro de la posición, el peor
movimiento en contra tiene mediana 7,7 %, p90 34,8 % y máximo 85,5 % (O, 03-12).

| Mitad | Sin stop | S = 10 % | S = 20 % | S = 30 % |
|---|---|---|---|---|
| 1 (n = 73) | +2,48 %, peor −57,8 % | +0,88 %, peor −10,7 % (27 saltos) | +0,26 %, −20,7 % | +1,49 %, −30,6 % |
| 2 (n = 59) | +2,41 %, peor −56,8 % | +0,12 %, −10,9 % | +4,83 %, −20,9 % | +3,85 %, −30,7 % |
| Todo (132) | +2,45 % (t diario +0,51) | +0,54 % | +2,30 % | +2,55 % (t +0,30) |

- 1 → 2: elegida S = 30 %; en la mitad 2 mejora la media (+2,41 → +3,85 %), la peor (−56,8 → −30,7 %) y sigue mejorando sin
  el mejor suceso (+1,01 %): cumple.
- 2 → 1: elegida S = 20 %; en la mitad 1 la media cae (+2,48 → +0,26 %) y sin el mejor suceso empeora (−2,79 %): no cumple.

**NO PASA.** El stop corta la cola (la peor pasa de −58 % a −21/−31 %), pero muchas posiciones que lo tocan se dan la vuelta
después (es una estrategia de reversión: lo que va en contra a mitad de camino suele volver), y en una mitad eso se come
toda la mejora. La estrategia base tampoco es firme: t diario +0,51.

Revelación: **en las estrategias de reversión el stop de precio cuesta casi lo mismo que salva**; la cola se controla
mejor con el tamaño (posición más pequeña en monedas que ya se movieron mucho o con funding más extremo) o con el filtro de
flujo de s004-s006 (no entrar si la moneda ya va lanzada). Las cuatro preguntas:
1. ¿Otra estrategia? El stop del 30 % no estropea la media en el total (+2,55 frente a +2,45 %) y reduce la peor a la
   mitad: para **dinero real**, donde una pérdida del 58 % en una posición duele más que unas décimas de media, puede
   compensar aunque no pase la regla. Se apunta para cuando funding_extreme opte al director, no antes.
2. ¿Dato o señal? El movimiento en contra dentro de la posición (p90 35 %) dice que estas monedas siguen lanzadas: el
   filtro de flujo (s004-s006, ya en el torneo) es la vía para no entrar en ellas.
3. ¿Poco de verdad? Con 10 posiciones de 10 $ el peor suceso es −5,8 $ sobre 100: el riesgo está acotado por el tamaño.
4. ¿Cambia con el tiempo? 132 sucesos en 3 meses (OKX solo sirve ~90 días de funding): repetir con más historia cuando la
   copia lo acumule (las ráfagas hacen que haya pocos días independientes).

## 58. ¿Avisa Binance antes que OKX en las monedas de las microtransacciones? (21-12-2026) — `research/binance_aviso.py`

Regla fijada antes (ideas.json `binance-aviso-mm`, commit 9014238). 11 monedas operadas por las microtransacciones que
también tienen perpetuo en Binance (JELLYJELLY, O, TRUTH, CAP, RESOLV, WOO, GRVT, NOT, WLD, ZIL, ARX), 14 a 20-12-2026.
Operaciones de OKX (archivo público diario) y de Binance USDT-M (aggTrades), último precio de cada segundo.

| Días | Golpes en OKX (≥ 1 % en 10 s) | Avisados por Binance (≥ 1 s antes) | Órdenes retiradas | Veredicto |
|---|---|---|---|---|
| 14-17 | 1.257 | 40 % | 4,7 % del tiempo | no cumple (< 50 %) |
| 18-20 | 1.036 | 42 % | 4,9 % del tiempo | no cumple |

**NO PASA.** El adelanto mediano de Binance es **0 segundos** (cuartiles 0 y 0; cruzan el 0,5 % en el mismo segundo) y
Binance acompaña el 100 % de los golpes (+1,1 % de mediana en los mismos 10 s). Los «avisados» son golpes que se
fraguan en varios segundos: el aviso salta durante el propio golpe, no antes.

Revelación: **en estas monedas los dos mercados se mueven a la vez**: el golpe es de toda la moneda, no de un sitio que
tira del otro. Con un detector de 1 s no hay hueco para retirar las órdenes. Las cuatro preguntas:
1. ¿Otra estrategia? Sí: como el golpe es común, Binance sirve para *confirmar* que un movimiento de OKX es real (no un
   barrido de un solo libro); y una diferencia de precio que dure varios segundos entre los dos sería otra idea (pares
   entre mercados), apuntada.
2. ¿Dato o señal? Por debajo del segundo puede haber adelanto (los archivos traen milisegundos). Probarlo pide medir en
   ms y, para usarlo, una latencia del VPS a los dos sitios de decenas de ms: apuntado en la lista única, sin prisa.
3. ¿Poco en euros o de verdad? El 4-5 % del tiempo retirado sería barato, pero sin adelanto no salva nada.
4. ¿Cambia con el tiempo? Si una moneda pequeña tiene casi todo su volumen en Binance, el líder sería Binance: se puede
   repetir moneda a moneda cuando la v10 opere otras.
Limitación: faltan las operaciones de OKX del 20-12 de 16:00 a 24:00 UTC (archivo del día siguiente en hora de Pekín aún no
publicado); solo quita golpes de los días 18-20.

## 59. ¿Aguantan las IBS la comisión del contado de OKX Europe? (21-12-2026) — `research/contado_ibs.py`

Regla fijada antes (ideas.json `ibs-contado-okx`, commit 6bb495f). OKX Europe (MiCA) tiene **245 acciones y ETF tokenizados**
en su contado (instCategory 3, grupo de comisiones 12: 0,10 % maker y 0,20 % taker). Foto del 21-12 a las 16:00 UTC (lunes,
bolsa abierta), volumen en 24 h y diferencial: XSOXL 8,1 M$ (4,7 pb), XNVDA 7,1 M$ (0,7 pb), XGOOGL 3,5 M$, XCRCL 2,7 M$,
XQQQ 1,8 M$ (0,1 pb), XMU 1,3 M$, XTSLA 1,1 M$ (1,8 pb), XINTC 0,9 M$ (3,5 pb), XSPY 0,75 M$ (0,5 pb), XEWY 0,44 M$ (3,2 pb).
El token sigue a la acción: XSOXL 42,39 frente a 42,31 en Yahoo; XQQQ 676,7 frente a 676,4 (desvío ≤ 0,2 %).

Las 6 reglas en marcha, Yahoo 2016-2026, de cierre a cierre, sin funding:

| Estrategia | Op./año | 0,01 % (ETF) | 0,05 % (Kraken, sin funding) | 0,10 % (maker contado) | 0,20 % (taker contado) | ¿Pasa? | Comisión que conserva 2/3 |
|---|---|---|---|---|---|---|---|
| IBS QQQ < 0,3 | 50 | +17,4 % (S 1,27) | +12,8 % | +7,3 % | −2,8 % | no | 0,07 % |
| IBS EWY < 0,3 | 54 | +16,3 % (S 0,93) | +11,4 % | +5,6 % | −5,1 % | no | 0,06 % |
| IBS INTC < 0,1 | 27 | +14,2 % (S 0,82) | +11,7 % | +8,7 % | +3,0 % | no | 0,09 % |
| **IBS SOXL < 0,1** | 25 | +54,9 % (S 1,22) | +51,9 % | +48,2 % | **+41,0 % (S 1,00)** | **sí (las dos mitades)** | 0,27 % |
| Reversión TSLA | 14 | +13,1 % (S 0,87) | +11,8 % | +10,3 % | +7,2 % (S 0,53) | no (Sharpe) | 0,15 % |
| VIX alto → SOXL | 15 | +27,5 % (S 0,72) | +26,1 % | +24,2 % | +20,7 % (S 0,62) | no (2016-2020 pierde con todo coste) | 0,27 % |

Lectura:
- **Solo la IBS de SOXL pasa**: gana tanto por operación que la comisión del contado apenas la toca. Se lanza su gemelo en
  papel `ibs_sp_soxl` (XSOXL-USDT, taker 0,20 %, sin funding, freno si el token se separa > 1 % de la acción).
- Las IBS frecuentes (QQQ, EWY) mueren con el taker del contado: necesitan ≤ 0,06-0,07 % por lado. Con órdenes maker
  (0,10 %) quedan a la mitad: no pasan, pero **la comisión baja con el volumen** (cuatro preguntas, n.º 4): apuntado
  revisar si OKX Europe baja el grupo 12 o si se llega a un nivel VIP.
- Ventaja del contado que no sale en la tabla: **no hay funding** (en Hyperliquid el QQQ costaba +7 % anual los días
  comprado, §22), no hay vencimiento ni riesgo de liquidación, y es MiCA (no le afecta que la CNMV trate los perpetuos como
  CFD). Y cotiza 24/7: el precio del fin de semana del token es un **dato** (¿anticipa el hueco del lunes?), apuntado.
- Las de 14-15 operaciones al año (TSLA, VIX) aguantan en euros pero su Sharpe ya era justo: la tabla no las descarta para
  dinero real, solo dice que en el contado rinden menos que en un perpetuo barato.

## 60. Filtro de avisos de Upbit para las microtransacciones (21-12-2026) — `research/mm_upbit.py`

Regla fijada antes (ideas.json `mm-filtro-upbit`, commit 2c9d6d7). 8.643 operaciones cerradas de toda la familia de
microtransacciones (todas las versiones y gemelos), 14-12 a 21-12-2026, 82 monedas. Una moneda está «tocada» mientras Upbit
la tiene en vigilancia o en las 24 h siguientes a un aviso malo.

**NO PASA, por falta de casos: solo 1 operación de 8.643 cayó en una moneda tocada** (INIT, +0,01 €). En esa semana Upbit
tenía avisos sobre 13 monedas (0G, AHT, APE, CVC, CYBER, EGLD, INIT, KAVA, PLA, REI, SKY, T, USDS) y las microtransacciones
apenas tocaron dos (EGLD solo después de que le quitaran la etiqueta, el 17-12). Las pérdidas grandes de la familia
(JELLYJELLY, O, WOO, AXIS) son de monedas que **no cotizan en Upbit**.

(Primera pasada con un fallo de lectura, corregido: las retiradas de 2019 se escriben «거래 지원 종료», con espacio, y XMR y
ZEC salían como «en vigilancia» hasta hoy.)

Revelación: **las colas de las microtransacciones no vienen de Corea.** El escáner elige monedas pequeñas, nuevas y muy
volátiles de OKX que Upbit no lista; el filtro no tendría a quién filtrar. Las cuatro preguntas:
1. ¿Otra estrategia? El corto tras «moneda de riesgo» (`upbit-riesgo-papel`) sigue siendo su propia idea; esto no lo toca.
2. ¿Dato o señal? Sí, como **aviso al vigilante**: es barato que vea qué monedas operadas tienen etiqueta de Upbit o Bithumb
   (apuntado en el ROADMAP); y Bithumb lista monedas más pequeñas que Upbit: si se guardan sus avisos, repetir con ellos.
3. ¿Poco de verdad? Hoy es nada: 1 operación en una semana.
4. ¿Cambia con el tiempo? Si el escáner empieza a elegir monedas que cotizan en Corea, sí: se repite la medida en cada
   revisión de las microtransacciones (13-14-01) con el mismo script, sin lanzar nada a ciegas.

## 61. Pares OKX-Binance: ¿vuelve OKX al precio de Binance cuando se separan? (21-12-2026) — `research/pares_okx_binance.py`

Regla fijada antes (ideas.json `pares-okx-binance`, commit 3d38ca4). Mismos datos que §58 (11 monedas, 14-20/12, último precio
de cada segundo, solo segundos con operación reciente en los dos sitios). Entrada en OKX cuando la diferencia con Binance se
aparta de su nivel normal (mediana de la hora previa) ≥ D durante 3 s; salida al cerrarse o a los 60 s. Coste ×1 0,20 %.

| D | 14-17: n · bruto · neto ×1 | 18-20: n · bruto · neto ×1 |
|---|---|---|
| 0,3 % | 291 · +0,027 % · −0,173 % | 472 · +0,034 % · −0,166 % |
| 0,5 % | 150 · −0,033 % · −0,233 % | 140 · +0,039 % · −0,161 % |
| 1 % | 74 · −0,162 % · −0,362 % | 43 · +0,231 % · +0,031 % |

**NO PASA**: elegida en una mitad, pierde en la otra en los dos sentidos (−0,17 % y −0,36 % por operación). El bruto es
casi cero: cuando OKX se separa, **no vuelve en el minuto siguiente** (la mayoría salen por tiempo, ~60 s). Solo 4 de las 11
monedas dan casos a 0,5 % (JELLYJELLY, NOT, O, TRUTH).

Revelación: junto con §58, **OKX y Binance van juntos y, cuando se separan, la separación se queda**: no hay un líder que
arrastre al otro en segundos (lo que se aparta es el nivel, p. ej. por funding distinto). Las cuatro preguntas:
1. ¿Otra estrategia? Con órdenes maker el coste baja a ~0,04 % ida y vuelta (0,02 % por lado en OKX), pero el bruto
   (+0,03 %) no llega ni a eso. Nada.
2. ¿Dato o señal? La separación persistente es diferencia de nivel: encaja con el funding distinto entre exchanges, que
   es otra idea (arbitraje de funding entre sitios, ya probado en el arranque del laboratorio con OKX solo).
3. ¿Poco de verdad? El bruto ronda cero: no es poco, es nada.
4. ¿Cambia con el tiempo? Con libro y milisegundos podría haber algo por debajo del segundo, pero eso es la tarea ya
   apuntada de medir en ms (§58), no esta.

## 62. Acciones tokenizadas el fin de semana: ¿sigue o corrige la bolsa el lunes? (21-12-2026) — `research/tokens_finde.py`

Regla fijada antes (ideas.json `tokens-fin-de-semana`, commit b089b34). 18 tokens del contado de OKX Europe con ≥ 0,5 M$,
velas de 1 h desde el 16-07-2026: **23 fines de semana, 384 casos, 231 con el token movido ≥ 1 %** entre el cierre del
viernes (16:00 NY) y las 09:00 NY del lunes. Operación del token de 09:00 a 11:00 NY (abarca la apertura), coste 0,40 %.

| Mitad | n | «Seguir» (bruto · neto) | «Corregir» (bruto · neto) |
|---|---|---|---|
| 1 (hasta 19-10) | 111 | +0,02 % · −0,39 % (t −0,05) | −0,02 % · −0,42 % |
| 2 (desde 19-10) | 120 | **+1,11 % · +0,71 %** (t +1,17) | −1,11 % · −1,51 % (t −2,60) |

**NO PASA.** Elegido en cada mitad, «seguir» gana en la segunda (+0,71 %, t 1,17, 13 de 17 tokens) pero no en la primera
(−0,39 %): en julio-octubre el lunes no hacía nada tras el fin de semana; en octubre-diciembre lo continuó. Correlación del
movimiento del fin de semana con el de 09:00-11:00: +0,17 (pendiente +0,11).

Lo que sí deja claro: **el token se mueve mucho con la bolsa cerrada** (|W| medio del 2 % en QQQ y SPY, 4-5 % en NVDA, MU,
INTC, SK Hynix, 8 % en SOXL y SOXS) y **la apertura nunca lo corrige**: «corregir» pierde en las dos mitades, a veces mucho.
Las cuatro preguntas:
1. ¿Otra estrategia? Sí: para las IBS en marcha, el precio del token el fin de semana dice hacia dónde abrirá el lunes; no
   cambia su regla (deciden al cierre), pero sirve para avisar antes. Apuntado sin prisa.
2. ¿Dato o señal? El movimiento del fin de semana es información que la bolsa recoge el lunes: dato útil para el vigilante y
   para las estrategias de cripto del fin de semana (¿se mueven junto con los tokens?). Apuntado.
3. ¿Poco de verdad? +1,1 % bruto en dos horas en la segunda mitad no es poco: por eso se repite.
4. ¿Cambia con el tiempo? Solo hay 23 fines de semana; el volumen de los tokens crece y el efecto apareció en otoño.
   **Repetir con la misma regla, sin tocarla, cuando haya 20 fines de semana nuevos (hacia mayo de 2027).**

## 63. Confirmación de §39 con el historial completo de Upbit (21-12-2026) — `research/listing_upbit_confirma.py`

**Regla fijada antes de mirar** (`listado-contado-upbit-confirma`, commit c0e8cc7). Es el mismo método que §39: primer aviso
de alta de cada moneda en Upbit, sin monedas estables, y precio del perpetuo que ya cotizaba 10 minutos antes. Se entra a los
2 minutos y se mantiene el largo 1 hora fija. El coste es de 0,20 % por ida y vuelta (0,40 % en el caso ×2). Solo cuentan los
casos que §39 **no** vio: las altas de Upbit desde enero de 2022 hasta julio de 2026. Para confirmar, todo esto tenía que ser
positivo, con un t diario de 2 o más y al menos 30 casos.

| Casos nuevos (H = 1 h) | n | media neta ×1 | ×2 | mediana | t diario |
|---|---|---|---|---|---|
| todos | 137 | +0,03 % | −0,17 % | −0,46 % | 0,23 |
| mitad antigua / reciente | 68 / 69 | +0,04 / +0,02 % | — | −0,98 / −0,09 % | 0,25 / 0,07 |
| con KRW / sin KRW | 97 / 40 | −0,02 / +0,14 % | — | −0,83 / +0,05 % | 0,13 / 0,55 |

**NO CONFIRMA.** El +3,35 % de §39 eran 36 casos de la segunda mitad de 2026, un momento de mercado concreto. Con cuatro años
y medio de historial, el largo de 1 hora tras un alta en Upbit no da nada después de costes. Se midieron 205 altas nuevas;
137 tenían perpetuo previo (128 en Binance, 7 en Bybit y 2 en OKX). Por años, 2023 (+1,16 %, n = 11) y 2026 (+0,52 %, n = 28)
salen en positivo, y 2024 y 2025 en negativo. Es un efecto que va y viene, no una ventaja fija.

**Hallazgo informativo, no comprobado:** a 24 horas, la media es de −3,67 % y la mediana de −7,25 %, con un t de −2,07. A 4
horas, la media es de −0,45 %. Es decir, la subida del alta se deshace y va más allá. No es una conclusión: se ha visto en
estos mismos datos y se han mirado cuatro plazos. Queda apuntado como idea nueva, «corto 24 h tras alta en Upbit», con su
regla, para probarla en datos que no se han usado aquí (las altas de Bithumb y las de Upbit desde hoy).

Qué cambia en lo que está en marcha: nada se toca. s002 (Hyperliquid) y s008 (contado de OKX Europe) siguen en papel, y el
torneo las juzga con sus reglas fijas. Pero ya no son «el mejor indicio del laboratorio». La lista única lo anota para la
revisión del torneo.

Cuatro preguntas antes de descartar el largo de 1 hora:
1. ¿Otra estrategia? Sí: el lado contrario a 24 horas (idea nueva). También s009 (corto tras una etiqueta de riesgo de Upbit),
   que es otro suceso distinto.
2. ¿Dato o señal? Sí. Un alta en Upbit mueve el precio en los primeros minutos; sirve de aviso para las microtransacciones
   (evitar o ensanchar en esa moneda). Ya lo cubre en parte el bloque «ETIQUETAS DE COREA» del vigilante.
3. ¿Poco de verdad? +0,03 % por operación con costes de 0,20 % es cero, a cualquier escala.
4. ¿Cambia con el tiempo? Puede: 2026 sale positivo. Por eso s002 y s008 siguen en papel hacia delante. Si el torneo las
   aprueba con datos nuevos, contará eso y no este historial.

## 64. Corto 24 h tras un alta en Bithumb (21-12-2026) — `research/bithumb_altas.py`

**Regla fijada antes de mirar** (`upbit-alta-corto-24h`, commits 5721c43 y 782ace9). La API de avisos de Bithumb solo da los
5 últimos, así que el suceso es el primer minuto con operaciones de cada mercado KRW-XXX en Bithumb (velas de 1 minuto). Solo
cuentan las altas desde 2022 que Upbit no tenía antes, es decir, datos que §63 no usó. Se mide con el precio del perpetuo y
se entra en corto en la hora 1 tras el alta, para salir en la hora 24. El coste es de 0,20 % por ida y vuelta. Para pasar,
la media ×1 y ×2 y la mediana tenían que ser positivas, con un t diario de 2 o más, al menos 30 casos y ninguna operación
peor que −60 %.

| Altas de Bithumb (262; 195 con perpetuo previo) | n | media neta ×1 | ×2 | mediana | t diario | peor |
|---|---|---|---|---|---|---|
| corto hora 1 → 24 (la regla) | 195 | +1,56 % | +1,36 % | +1,98 % | 1,57 | −106,5 % |
| mitad antigua / reciente | 97 / 98 | +1,09 / +2,03 % | — | +0,28 / +2,87 % | 1,57 / 0,99 | −34,8 / −106,5 % |
| corto hora 1 → 4 | 195 | +0,20 % | 0,00 % | +0,51 % | 0,55 | −30,3 % |
| corto minuto 2 → 24 h | 195 | +1,90 % | +1,70 % | +2,45 % | 1,94 | −84,4 % |
| largo minuto 2 → 1 h | 195 | −0,52 % | −0,72 % | −0,41 % | −1,62 | −23,1 % |

**NO PASA**, por dos motivos. El t es de 1,57 y la regla pide 2. Y la peor operación pierde el 106 %, porque la moneda
más que dobló su precio: un corto en monedas recién dadas de alta puede perder más de lo que se juega.

**Pero la dirección se repite** en datos que no se habían usado: el precio cae tras el alta, en Bithumb igual que en Upbit
(§63, −3,67 % a 24 horas). La media y la mediana salen positivas en las dos mitades y en 4 de los 5 años. Además, el largo de
1 hora vuelve a salir negativo. Es un indicio serio, aunque no una prueba.

Siguiente paso, dentro de la parte (b) de la regla fijada (papel hacia delante con las altas de Upbit): la variante **s010**
del genoma. Hace un corto de la hora 1 a la 24 tras un alta en Upbit, en Hyperliquid, con un **stop de catástrofe del 30 %**.
El stop se pone por el riesgo visto (−106 %), como en §57, y no para mejorar la media. Ese 30 % no se ha probado en estos
datos y no se optimiza. El torneo la juzga con sus reglas fijas. Además, `edge_lab/korea.py` ya graba cada 10 minutos las
altas de mercados de Upbit y Bithumb y los avisos de Bithumb. Con unos 15 casos al mes, hacia marzo de 2027 habrá 30 casos
nuevos para repetir este estudio con la misma regla.

Cuatro preguntas (no es un descarte, queda en papel):
1. ¿Otra estrategia? El mismo suceso sirve para las microtransacciones: no ponerse largo en una moneda recién dada de alta en
   Corea durante el primer día.
2. ¿Dato o señal? Sí: los mercados nuevos de Corea ya se graban y el vigilante puede verlos.
3. ¿Poco de verdad? +1,5 % en un día por operación es mucho si se confirma. Con 10 $ por suceso y unas 15 altas al mes es poco
   en euros, pero escala con el capital.
4. ¿Cambia con el tiempo? Sí: 2026 es el mejor año (+2,39 %). Por eso se repite hacia delante.

## 65. Antes de los datos de inflación PCE e IPP (21-12-2026) — `research/macro_inflacion.py`

**Regla fijada antes de bajar ninguna fecha** (`inflacion-previa-cripto`, commit 77e2758). El método es el de §49: BTC en
las 24 h que acaban a las 8:00 de Nueva York del día del dato, frente a la base de días laborables sin ningún dato (IPC,
empleo, PCE, IPP) ni Fed. El coste es de 0,16 % por ida y vuelta. Las fechas son las oficiales de FRED (release 54 para el
PCE y 46 para el IPP; `recolectar.py fred-fechas` desde el VPS, 21-12).

| BTC, 24 h antes | n | bruta | base | neta | 2016-2020 bruta | 2021-hoy bruta | t frente a base | ETH |
|---|---|---|---|---|---|---|---|---|
| PCE | 130 | −0,11 % | +0,22 % | −0,27 % | −0,09 % | −0,12 % | −0,91 | −0,41 % |
| IPP | 138 | −0,39 % | +0,22 % | −0,55 % | −0,58 % | −0,22 % | −1,82 | −0,16 % |
| PCE + IPP | 268 | −0,25 % | +0,22 % | −0,41 % | −0,34 % | −0,17 % | −1,88 | −0,28 % |

**NO PASA ninguna, y además va al revés:** antes del PCE y del IPP, BTC **baja** frente a la base, en las dos mitades y
también en ETH. Informativo: SOL +0,24 % (base +0,06 %); BTC 24 h después del dato +0,18 % (t +0,8); IPC, PCE, IPP y Fed
juntos +0,10 % (t −0,64 frente a la base).

**Revelación:** la explicación de §49 («antes de los datos de inflación sube») no se sostiene. Con los otros dos datos de
inflación pasa lo contrario. Entre los cinco tipos de dato (Fed +, IPC +, empleo −, PCE −, IPP −), el signo cambia sin un
patrón claro, y ninguno sobrevive a la corrección por pruebas múltiples. Lo más probable es que todo sea ruido. La familia
«subida antes de un dato conocido» queda **descartada** como ventaja por sí sola.

Cuatro preguntas antes de descartar:
1. ¿Otra estrategia? Un corto antes del PCE y del IPP (t −1,88, negativo en las dos mitades) sería una idea nueva sacada de
   estos mismos datos, después de mirar cinco tipos de dato: no se puede dar por buena. Queda apuntada solo como posible
   prueba hacia delante, con unos 24 datos al año, y sin prisa.
2. ¿Dato o señal? Sí, como **calendario de riesgo**: los días de dato son días de más movimiento. Puede servir para que las
   microtransacciones y las IBS sean más prudentes esas mañanas. Apuntado.
3. ¿Poco de verdad? −0,4 % de diferencia en 24 h no es poco, pero sin un signo estable no se puede operar.
4. ¿Cambia con el tiempo? La segunda mitad es más débil que la primera en los tres casos (el efecto se diluye). La puerta que
   queda es la **sorpresa del dato** (lo publicado frente a lo esperado), que necesita una fuente de consenso que no tenemos.

## 66. v4 frente a v10: ¿cuánto pesa el tamaño? (22-12-2026, revisión del calendario)

Es una comparación pedida en el calendario, no un estudio con regla. Se usan las operaciones cerradas de las dos versiones
desde que arrancó la v10 (16-12 13:30 → copia del 22-12 a las 04:20).

| | n | % medio por operación | mediana | tamaño medio (máx.) | total | sin las 5 peores |
|---|---|---|---|---|---|---|
| v4 | 668 | −0,032 % | +0,097 % | 17,8 $ (30) | −2,41 $ | +8,79 $ |
| v10 | 639 | −0,038 % | +0,097 % | 30,3 $ (96,7) | −2,13 $ | +16,58 $ |

**Lo que se ve:** por operación son **iguales** (misma mediana y casi la misma media). La v10 solo se diferencia en que
apuesta más dinero en cada operación: gana el doble cuando gana y pierde el doble cuando pierde. Sus dos peores operaciones
(WOO −6,87 $ con 66,9 $ y AXIS −5,39 $ con 96,7 $) pesan más del doble que en la v4 (−3,08 $ y −1,67 $).

**Tamaño máximo por moneda, simulado sobre las mismas operaciones de la v10:**

| Tope | total | mitad 1 | mitad 2 |
|---|---|---|---|
| sin tope | −2,13 $ | +6,79 $ | −8,93 $ |
| 30 $ | −3,28 $ | +1,90 $ | −5,18 $ |
| 50 $ | −2,46 $ | +4,17 $ | −6,63 $ |

**Conclusión:** el tamaño **no cambia la expectativa**, porque la ventaja por operación es ≈ 0, solo agranda las cifras en
los dos sentidos. Un tope por moneda no es una mejora de rentabilidad, así que **no se lanza como versión nueva**. Para el
dinero real sí sirve como **regla de riesgo**: limita la peor pérdida posible (con 30 $, WOO habría costado −3,08 $ en vez de
−6,87 $). El problema de fondo sigue siendo la ventaja por operación (−0,03 % neto desde el 16-12), que es lo que decide la
revisión del 14-01.

## 67. Pieza C con una semana de libro grabado (22-12-2026, revisión del calendario)

Se lanzó en el VPS: `mm_book.py --cada 30`, `mm_features.py`, `brain_build.py grabadora`, `brain_train.py --fuente grabadora` y
`mm_entry_book.py`. La grabadora cubre del 15-12 a las 12:23 al 22-12 a las 12:05.

- **mm_entry_book (entradas reales con libro):** **2.012 entradas** únicas, 412 de ellas tóxicas. Ya se alcanza el tamaño que
  pedía el 15-01. Ningún modelo pasa en ninguno de los dos sentidos: AUC 0,49-0,52 (0,5 es azar). La mejora que se ve
  (+0,1 a +0,7) queda por debajo del percentil 95 del azar (+1,3 a +1,7).
- **mm_features (variables del libro, por terciles):** todas con AUC entre 0,49 y 0,51. Ninguna anuncia las entradas malas.
- **Modelo hacia delante:** dice «mejora en 4 de 4 partes», pero **es engañoso**: con una AUC media de 0,485, lo que hace es
  saltarse el 96-100 % de las entradas. Mejora solo porque, en la simulación, casi todas las entradas pierden. No elige entre
  ellas.
- **Cerebro con la grabadora:** 8.158 oportunidades, de las que se ejecutan 5.147 y 151 son grandes. El modelo sale «NO
  válido» y no se usa.

**Conclusión:** con una semana y unas 2.000 entradas, **el libro de órdenes no anticipa qué entradas de las microtransacciones
van a salir mal**. Coincide con §7.7 y con la revisión del cerebro a la sombra (14-01): si allí tampoco pasa, se deja de
invertir tiempo en anticipar las pérdidas. La revisión del 15-01 se mantiene, porque la regla está fijada y no se adelanta,
pero llega con este indicio en contra. Que la simulación pierda en casi todas las entradas es coherente con la ventaja de
≈ 0 por operación de §66.

## 68. Tokens de bolsa y BTC el fin de semana: ¿quién se adelanta? (22-12-2026) — `research/tokens_cripto.py`

Regla fijada antes (`ideas.json`, `tokens-finde-cripto`, commit dd20b7a). Se usan 23 fines de semana (del 17-07 al 21-12-2026),
con 1.496 horas en las que la bolsa estaba cerrada. La señal de cada hora es la media de XQQQ y XSPY en el contado de OKX
Europe. Se opera BTC en la hora siguiente, con un coste de 0,12 %.

| | Correlación |
|---|---|
| Misma hora (tokens y BTC) | **+0,59** |
| Tokens en h → BTC en h+1 | −0,07 |
| BTC en h → tokens en h+1 | +0,03 |

Sucesos (|señal| ≥ 0,5 %): solo **16**. En la mitad de diseño gana «en contra» (+0,08 %) y en validación da +0,32 %
(t 0,85, n 8). **NO PASA:** hacen falta 30 sucesos en validación y aquí hay 8.

**Lo que sí queda claro:** con la bolsa cerrada, los tokens y BTC **se mueven a la vez** (+0,59 en la misma hora), pero
**ninguno se adelanta al otro** (las dos correlaciones con retraso son ≈ 0). Lo que mueve a los dos el fin de semana es el
mismo ánimo de riesgo, y se reparte en la misma hora: no hay una hora de ventaja que aprovechar.

Cuatro preguntas:
1. ¿Otra estrategia? Como mueven juntos, el movimiento del token el fin de semana es en parte «cripto». Para la línea del
   vigilante (tokens frente al cierre del viernes) conviene leerlo con BTC al lado: si los dos se mueven lo mismo, es ánimo
   general y no una noticia de la empresa.
2. ¿Dato o señal? Ya lo es: la línea del vigilante del fin de semana.
3. ¿Poco de verdad? Con 16 sucesos no se puede saber. La correlación con retraso es ≈ 0 con 1.496 horas, y eso sí es firme.
4. ¿Cambia con el tiempo? El volumen de los tokens crece. Se repite junto con §62 hacia mayo de 2027 (~20 fines de semana
   nuevos), con la misma regla.

## 69. Régimen contrario con datos nuevos (22-12-2026) — `research/regimen_c.py`

Regla fijada antes (`ideas.json`, `regimen-contrario`, commit 5d72127). Es la misma prueba de §52b, cambiando solo el universo:
**61 perpetuos de Binance** con dato en enero de 2021 que no estaban entre los 24 (1INCH, AXS, COMP, CRV, LUNA, MATIC, SAND,
SUSHI, XMR…). Incluye los que dejaron de cotizar, que cuentan mientras tienen dato (entre 35 y 55 monedas al día).

| ×1, pb/día | diseño (2021-01 → 2023-09) | validación (2023-10 → 2026-11) | desde 2025-12 |
|---|---|---|---|
| **Contrario** | +7,6 (t 0,70) | +1,6 (t 0,27) | +11,8 (t 1,67) |
| Tendencia siempre | −3,8 | +5,8 | +16,4 |
| Reversión siempre | −4,8 | −1,5 | −1,7 |
| Interruptor (§52) | −16,5 | +2,3 | +2,6 |

**NO PASA.** Igual que con los 24 de §52b, el contrario sale **positivo en las dos mitades, pero muy lejos de t 2**. A ×2 se
vuelve negativo en validación (−0,7) y en validación pierde frente a la tendencia siempre. Por años: +3,6, +11,3, −16,1, +9,2
y +11,2 pb/día; 2024 se lo come.

**Conclusión:** con dos universos distintos (24 + 61 monedas) el efecto apunta en la misma dirección, pero es de unos pocos pb
al día y se confunde con el ruido. No da para una estrategia propia.

Cuatro preguntas:
1. ¿Otra estrategia? Queda la versión «filtro» del MAPA: no cambiar de táctica, sino frenar la tendencia en días nerviosos.
   Ya lo hace en parte la tendencia en papel con su control de volatilidad. No se abre nada nuevo.
2. ¿Dato o señal? El régimen (nervioso o tranquilo) sigue siendo un dato útil para describir el mercado en el cerebro, pero
   no como orden.
3. ¿Poco de verdad? +2 a +8 pb/día serían un 7-30 % al año si fueran firmes, pero con t < 1 no se pueden distinguir de cero.
4. ¿Cambia con el tiempo? Desde 2025-12 está en +11,8 (t 1,67). Se puede mirar de nuevo con 2027 (ya apuntado en la lista
   única: «revisar tendencia y contrario con los meses de 2027»), sin tocar la regla.

## 70. ¿Se adelanta Binance a OKX en milisegundos? (22-12-2026) — `research/adelanto_ms.py`

Regla fijada antes (`ideas.json`, `adelanto-binance-ms`, commit df5d473). Son las mismas 11 monedas y los mismos días que §58,
pero con la hora de cada operación en milisegundos y una rejilla de 50 ms. Hay **5.976 golpes** en OKX (≥ 0,5 % en 2 s); en
5.107 de ellos Binance también se mueve.

| Días | Acompañados | Adelanto (cuartiles) | Binance ≥ 100 ms antes | OKX ≥ 100 ms antes |
|---|---|---|---|---|
| 14-17 | 2.832 | −100 / **0** / 0 ms | 16 % | 28 % |
| 18-20 | 2.275 | −150 / **0** / 0 ms | 14 % | 29 % |

En las 11 monedas, el adelanto mediano es **0 ms**: los dos cruzan el 0,5 % en la misma casilla de 50 ms.

**NO PASA.** Ni siquiera en milisegundos hay un sitio que tire del otro. En los golpes, OKX va antes más veces que Binance,
aunque esto está sesgado: el golpe se define con el precio de OKX. La correlación de rendimientos de 100 ms es de +0,72 a la
vez y se cae enseguida. Hay una asimetría pequeña a favor de Binance (+0,10 con 100 ms de retraso, frente a +0,05 en el otro
sentido), pero dura una o dos décimas de segundo.

**Consecuencia práctica:** la grabadora en vivo (`edge_lab/leadlag.py`) **no se conecta**. Habría servido para medir si desde el
VPS se ve el adelanto a tiempo, pero no hay adelanto que ver. El código y sus tests se quedan en el repositorio, sin uso, por
si la pregunta 4 cambia. Le ahorra al VPS dos conexiones y unos 10 MB de disco al día.

Cuatro preguntas:
1. ¿Otra estrategia? Que los dos se muevan juntos confirma §58: un golpe en OKX es de toda la moneda, no un barrido de un solo
   libro. Para las microtransacciones no hay forma de retirarse antes.
2. ¿Dato o señal? La pequeña asimetría de 100-300 ms solo la puede aprovechar alguien con latencia de pocos milisegundos a
   los dos sitios. No es nuestro terreno (como ya dijo §31).
3. ¿Poco de verdad? Sí: es de décimas de segundo y con una correlación de 0,1.
4. ¿Cambia con el tiempo? Solo con un servidor junto a los dos exchanges (colocación), que no tiene sentido con este capital.
   Si alguna vez la v10 opera monedas cuyo volumen esté casi todo en Binance, se repite moneda a moneda (§58, pregunta 4).

## 71. Desbloqueos con stop de catástrofe, en monedas nuevas (22-12-2026) — `research/desbloqueos_stop.py`

Regla fijada antes (`ideas.json`, `desbloqueos-stop`, commit 0ed4dc4). Son cliffs ≥ 1 % del suministro en **monedas de Binance
sin perpetuo en OKX**, que no entraron en §34 ni en §35: 399 sucesos en 40 monedas, de los que se miden **290 en 32 monedas**
(2021-01 → 2026-11). La operación es la de §34: corto en la moneda + largo en BTC, de D−7 a D+2, con velas de 1 h.

| ×1 | mitad 1 (2021-01 → 2025-10) | mitad 2 (2025-10 → 2026-11) |
|---|---|---|
| Sin stop | **+3,36 %** · mediana +5,15 % · t 1,31 | +0,21 % · mediana +1,96 % · t 0,22 |
| Stop 10 % | +2,78 % · t 1,91 | −0,86 % |
| **Stop 15 %** | +2,75 % · t 1,79 | **−1,49 %** |
| Stop 25 % | +2,70 % · t 1,53 | −0,22 % |

El stop del 15 % salta en el 30 % de los sucesos.

**NO PASA, y va al revés:** el stop **empeora** el resultado en las dos mitades y con todos los niveles. Las monedas que suben
un 10-25 % contra el corto suelen volver a bajar antes del D+2, y el stop deja fija la pérdida justo en lo peor. La cola no se
corta con un stop: se aguanta o se evita con el tamaño.

**Lo que confirma, con monedas que no se habían mirado:** el efecto de base se repite. En la mitad antigua, +3,4 % de media y
+5,2 % de mediana, como en §34 (+5,1 %). En el último año se apaga: +0,2 % de media, aunque la mediana sigue en +2 %. Es la
misma imagen de §34 con otros datos: el desbloqueo pesaba y cada vez pesa menos (las ventajas de sucesos públicos caducan, §33).

Cuatro preguntas:
1. ¿Otra estrategia? Las variantes en papel (s003, s004) y `token_unlocks` **no llevan stop**: bien hecho, se dejan así. Si
   alguna vez se propone ponérselo, este resultado dice que no. Para la cola, mejor un tamaño menor en monedas muy volátiles
   (idea apuntada, no probada).
2. ¿Dato o señal? Que la moneda suba fuerte antes del desbloqueo no es señal de que la venta no vaya a llegar; suele llegar
   igual.
3. ¿Poco de verdad? En la mitad reciente la mediana (+2 %) sigue lejos de la media (+0,2 %): la cola manda.
4. ¿Cambia con el tiempo? La revisión del 17-02 (≥ 40 sucesos en papel, regla sin tocar) dirá si el efecto vive hacia
   delante. Sumar estas 32 monedas al papel solo serviría si llegaran a tener perpetuo donde operamos.

## 72. Desbloqueos con tamaño según la volatilidad (22-12-2026) — `research/desbloqueos_tamano.py`

Regla fijada antes (`ideas.json`, `desbloqueos-tamano`, commit 51aaac0). **Solo podía dar un indicio**, porque todos los
datos ya se habían mirado (§34, §35, §71). La operación es la de §34, D−7 → D+2. El tamaño es min(1, 4 % / volatilidad
diaria de 30 días): las monedas más nerviosas entran con menos dinero. La volatilidad mediana es del 5 %, así que **tres de
cada cuatro entran con menos**, con un tamaño medio de 0,7-0,8.

| Grupo · mitad | n | Media sin → con tamaño | Media/desv. sin → con | Peor 5 % sin → con |
|---|---|---|---|---|
| A (OKX) · 1 | 239 | +4,28 → +3,06 % | 0,269 → **0,278** | −42,0 → **−28,8 %** |
| A (OKX) · 2 | 240 | +1,77 → +1,05 % | 0,096 → 0,093 ❌ | −50,2 → **−31,7 %** |
| B (Binance) · 1 | 137 | +2,36 → +1,52 % | 0,094 → **0,118** | −69,7 → **−35,5 %** |
| B (Binance) · 2 | 139 | −0,11 → **+0,24 %** | −0,004 → **+0,016** | −80,8 → **−49,0 %** |

**NO PASA**, por muy poco: cumple 11 de las 12 condiciones. Falla en A, mitad 2, donde la calidad por operación queda en 0,093
frente a 0,096. En las cuatro casillas, el tamaño **reduce mucho las peores pérdidas** (el peor 5 % baja entre un 30 y un
50 %), y la media/desviación mejora en tres de las cuatro.

**Conclusión:** no es una mejora de rentabilidad (se gana algo menos en media porque se apuesta menos), así que **no se lanza
variante**: la regla pedía las 4 casillas. Pero como **regla de riesgo** es casi gratis: con dinero real, el tamaño de los
desbloqueos debe bajar en las monedas muy volátiles, igual que el tope de 30 $ por moneda de las microtransacciones (§66).
Queda apuntado así en la lista única.

Cuatro preguntas:
1. ¿Otra estrategia? La misma lógica de tamaño vale para cualquier estrategia de sucesos con colas grandes (Corea, funding
   extremo). Se apunta como regla general de riesgo para el dinero real, no como estrategia.
2. ¿Dato o señal? La volatilidad previa no dice si el corto va a ganar; solo cuánto puede doler.
3. ¿Poco de verdad? Reducir a la mitad el peor 5 % es mucho para sobrevivir con poco capital.
4. ¿Cambia con el tiempo? Se puede comprobar hacia delante en el papel de s003 sin tocar nada: basta con recalcular sus
   operaciones con el tamaño (en la revisión del 17-02).

## 73. Subidones de la prima coreana (22-12-2026) — `research/prima_corea.py`

Regla fijada antes (`ideas.json`, `prima-corea-subidon`, commit b3dee42). Hay 367 monedas en won de Bithumb que también tienen
perpetuo en Binance (2022-01 → 2026-11). Cada día, a las 15:00 UTC, se calcula la prima de la moneda en Bithumb frente a la
de BTC, de modo que el cambio del won se cancela. Hay suceso si la prima salta a ≥ +10 % desde < +5 % el día anterior.

**Corrección de medida, hecha tras la primera pasada y anotada:** el 17 % de los subidones (y el 80 % de los «descuentos»)
eran falsos. Eran perpetuos que Binance ya no negociaba (PONKE, XCN, SNT, WAVES…): su precio se quedaba congelado y fingía
una prima. Ahora solo cuentan las horas con volumen en Binance. El veredicto no cambia con la corrección.

| Subidón | n | Media | Mediana | t |
|---|---|---|---|---|
| Diseño (2022-01 → 2024-06), seguir 24 h | 34 | +5,66 % | +1,43 % | 2,03 |
| **Validación (2024-07 → 2026-11), seguir 24 h** | 52 | **−0,72 %** | +0,56 % | −0,76 |
| Informativo: validación a 72 h | 52 | **−3,90 %** | −1,60 % | **−2,25** |

**NO PASA.** En el diseño, seguir al subidón ganaba; en la validación no. La prima se cierra casi del todo en 24 h (mediana
de +17,7 % a +1,1 %) y no porque el precio mundial suba: **es el precio coreano el que baja**. A 72 h, en la mitad reciente,
el precio mundial **cae** un 3,9 % (t −2,25). Los descuentos (prima ≤ −10 %) son solo 6: no dicen nada.

**Revelación (tercera vez que sale lo mismo):** la euforia coreana no arrastra al resto del mundo; al contrario, el precio
mundial se desinfla en los días siguientes. Es la misma imagen que el corto a 24 h tras un alta en Upbit (§63, −3,7 %,
t −2,07) y el corto tras un alta en Bithumb (§64, en papel). Tres sucesos coreanos distintos apuntan a lo mismo: **cuando
Corea se calienta, días después la moneda baja.**

Cuatro preguntas:
1. ¿Otra estrategia? Sí: corto de 72 h tras un subidón de la prima. Como se ha visto a la vista de los datos, es idea nueva
   (`prima-corea-corto`) y solo vale probarla hacia delante. Encaja con s010 y s011 (corto tras altas en Corea).
2. ¿Dato o señal? La prima coreana por moneda es un buen termómetro para el vigilante: una moneda con +15 % en Corea es
   euforia minorista, mala para entrar largo (también vale para las microtransacciones).
3. ¿Poco de verdad? −3,9 % en 3 días con 52 casos en 2 años y medio no es poco; falta saber si sigue.
4. ¿Cambia con el tiempo? Corea pesa cada vez más (§53). Se repite hacia delante con la misma regla.

**Nota del 23-12 (calidad de datos):** 18 de los 86 subidones tenían primas de más del 50 %, algunas absurdas (CRV +575 %,
EDU +564 %, EGLD +308 %). Son monedas distintas con el mismo nombre o unidades distintas, no euforia. Sin ellas, la
conclusión se mantiene: el corto 72 h en validación da +3,67 % (t 1,99, n 42), frente a +3,64 % (t 2,14, n 52) con todas.
En vivo se descartan las primas de más de ±50 % (`korea.PRIMA_MAX`).

## 74. Filtro coreano en las microtransacciones (22-12-2026) — `research/mm_filtro_corea.py`

Regla fijada antes (`ideas.json`, `mm-filtro-corea`, commit ff3c002), con el método y la aprobación de `mm_coin_filter.py`.
Son las operaciones reales cerradas de 12 versiones (copia del 22-12 04:44 UTC): 6.792 operaciones en 32 monedas, del 14-12
al 22-12, con 45 pérdidas de más del 5 %. 17 de las 32 monedas cotizan en won.

| Filtro | Quita | Suma quitada | Total (todas → filtro) | Grandes quitadas | Ganancia quitada | Veredicto |
|---|---|---|---|---|---|---|
| Cotiza en won (Upbit o Bithumb) | 61 % | −3,41 | −6,63 → −3,22 | 22/45 | 60 % | no pasa (c) |
| Prima ≥ +5 % / ≥ +10 % / largos ≥ +5 % | 0 | — | — | 0 | — | no pasa |
| \|prima\| ≥ 5 % | 1 | — | — | 0 | — | no pasa |

**NO PASA.** En estos días, **ninguna** de las monedas que eligen las microtransacciones tuvo prima coreana alta: la mayor fue
+2,6 % (BTW). La euforia coreana y las microtransacciones no se cruzan. El filtro «cotiza en won» parece mejorar el total,
pero solo porque **quita el 61 % de la actividad** de una estrategia que pierde. Por operación, las monedas sin won
pierden **más** (−3,22 en 2.663 operaciones, −0,12 % cada una) que las coreanas (−3,41 en 4.129, −0,08 % cada una). Además
quita el 60 % de lo que se gana. No es una ventaja.

Las cuatro preguntas:
1. ¿Otra estrategia? La prima sigue sirviendo para s012 (corto tras un subidón) y como aviso del vigilante.
2. ¿Dato o señal? Que las monedas coreanas pierdan menos por operación es un dato curioso, pero con 8 días no da para una regla.
3. ¿Poco de verdad? Con cero cruces no hay nada que medir.
4. ¿Cambia con el tiempo? Si el escáner empieza a elegir monedas con euforia coreana, el vigilante lo verá («EUFORIA
   COREANA») y se puede repetir con la misma regla.

## 75. Subidones de la prima de Coinbase (23-12-2026) — `research/prima_coinbase.py`

Regla fijada antes (`ideas.json`, `prima-coinbase-subidon`, commit d11b1b3). Es la gemela de §73 con Coinbase (USD) en lugar
de Bithumb. Son 274 monedas con perpetuo en Binance, 2022-01 → 2026-11. Cada día, a las 00:00 UTC, se calcula la prima
frente a la de BTC. Hay suceso si salta a ≥ +5 % desde < +2 % el día anterior; solo cuentan las horas con volumen en las
dos plazas.

| Subidón | n | Media | Mediana | t (por días) |
|---|---|---|---|---|
| Diseño (2022-01 → 2024-06): seguir 24 h (elegido) | 16 | +4,84 % | −2,91 % | 0,68 |
| **Validación (2024-07 → 2026-11), seguir 24 h** | 138 | **−2,58 %** | −2,23 % | **−2,70** |

**NO PASA.** En el diseño casi no había sucesos (16): Coinbase listaba pocas monedas pequeñas antes de 2024. Con eso se
eligió «seguir», y en la validación seguir pierde con claridad. Es decir, **el lado contrario gana**:

| Informativo, visto después (corto) | n | Media | Mediana | t (por días) | Ganadoras |
|---|---|---|---|---|---|
| Validación, 24 h | 138 | +2,32 % | +1,97 % | 2,50 | 64 % |
| Validación sin el 11-10-2025, 24 h | 98 | **+3,33 %** | +2,97 % | **2,50** | 68 % |
| Validación sin el 11-10-2025, 72 h | 98 | **+4,33 %** | +4,76 % | 2,24 | 69 % |

El 11-10-2025 concentra 40 sucesos en un solo día: es el día después del gran desplome, con los precios de Binance
descolocados (la «prima» de ese día es un artefacto, y a 72 h todo rebotó). Por años, el corto a 24 h ganó en 2024 (5
casos), en 2025 (+1,3 %, 68 casos) y en 2026 (+3,5 %, 65 casos). La prima se cierra en un día (mediana de +7,3 % a +0,2 %).

**Revelación (cuarta vez):** igual que en Corea (§63, §64 y §73), **cuando el minorista de una plaza se calienta con una
moneda, días después la moneda baja**, y en Coinbase con más casos que en Corea. Ya no es una casualidad coreana: es
euforia minorista que se deshace.

Cuatro preguntas:
1. ¿Otra estrategia? Sí: corto de 24 h tras un subidón de la prima de Coinbase. Visto después, así que va hacia delante
   (`prima-coinbase-corto`), con la misma maquinaria que s012.
2. ¿Dato o señal? La prima de Coinbase por moneda sirve de termómetro de euforia, igual que la coreana: el vigilante
   puede verla.
3. ¿Poco de verdad? +3 % por suceso, con unos 40 sucesos al año, no es poco. Falta que se confirme hacia delante.
4. ¿Cambia con el tiempo? Coinbase lista cada vez más monedas pequeñas, así que habrá más sucesos. Hay que vigilar que la
   ventaja no se gaste al hacerse conocida (§33).

## 76. Subidones de la prima de BtcTurk (23-12-2026) — `research/prima_turquia.py`

Regla fijada antes (`ideas.json`, `prima-turquia-subidon`, commit bdb0cc8). Es la tercera plaza minorista. **Esta vez el
CORTO estaba fijado de antemano**, porque es lo que apuntaron Corea y Coinbase: es una prueba limpia de la idea de la
euforia. Son 178 monedas en liras con perpetuo en Binance, 2022-01 → 2026-11, con la misma prima frente a BTC (+5 % desde
< +2 %).

Comprobación de medida: en las monedas grandes (ETH, SOL, XRP, AVAX) la prima tiene mediana 0,0 % y el 95 % de los días
queda por debajo del 0,3 %, así que la hora de las velas cuadra. Los 5.287 días-moneda de más del ±50 % descartados son
contratos de 1.000 unidades en Binance (1000SHIB, 1000PEPE, 1000FLOKI, 1000BONK) y monedas abandonadas o con otro nombre
(GLMR, RAD, RAY, OMG…): el filtro hizo su trabajo.

| Corto 24 h | n | Media | Mediana | t (por días) |
|---|---|---|---|---|
| Diseño (2022-01 → 2024-06) | 9 | −8,32 % | −3,54 % | −1,56 |
| Validación (2024-07 → 2026-11) | 44 | +1,01 % | +0,17 % | 0,90 |
| Informativo: validación, corto 72 h | 44 | −0,76 % | +1,00 % | −0,02 |

**NO PASA.** El corto pierde en la primera mitad (con pocos casos) y en la segunda gana poco y sin fuerza. Por años: 2022
−29 % (2 casos), 2023 −2,9 %, 2024 −2,3 %, 2025 −0,8 % y 2026 **+3,4 %** (21 casos). La prima se cierra en un día (+6,8 % →
+1,2 %), como en las otras plazas, pero el precio mundial no baja de forma fiable después.

**Matiz a la revelación del 23-12:** la «euforia minorista que se deshace» se ve en Corea (§73) y en Coinbase (§75), pero
**Turquía no la confirma** con la regla fijada de antemano. Puede que dependa de cuánto pese la plaza en el precio mundial
(Upbit, Bithumb y Coinbase mueven mucho volumen en monedas pequeñas; BtcTurk mucho menos) o que en las dos primeras haya
algo de suerte. Las dos variantes en papel (s012, s015) son justo la manera de saberlo: no se les cambia nada.

Cuatro preguntas:
1. ¿Otra estrategia? No con estos datos. Si 2026 sigue así (+3,4 %), se repite en 12-2027 con la misma regla.
2. ¿Dato o señal? La prima turca no se graba: con s012 y s015 ya se mide la misma idea donde sí apuntó.
3. ¿Poco de verdad? +1 % por suceso con t 0,9 es ruido.
4. ¿Cambia con el tiempo? El año más reciente es el mejor en las tres plazas: es lo que hay que vigilar hacia delante.

## 77. ¿Va por detrás el EUR de OKX en los saltos? (23-12-2026) — `research/okx_eur_retraso.py`

Regla fijada antes (`ideas.json`, `okx-eur-retraso`, commit 3e17142). Sale de la revisión del arbitraje en papel, cuyas
«oportunidades» venían todas de saltos bruscos. Pregunta: operando **solo en OKX Europe**, ¿se puede comprar el par en
EUR cuando el USDT ya ha saltado y el EUR no? Se usaron los archivos públicos de operaciones de OKX (BTC, ETH y SOL en
EUR y en USDT), del 2026-09-01 al 2026-12-21. Señal: el USDT se mueve ≥ 0,4 % en ≤ 10 s y el EUR se queda ≥ 0,4 % por
detrás. Entrada a los 1-15 s y salida a los 5 min. Coste 0,40 % ida y vuelta.

- **Solo 48 señales en 112 días.** En 40 no se llegó a entrar: cuando íbamos a hacerlo, el EUR ya se había puesto al día.
- **Las 8 entradas perdieron todas:** bruto −0,96 %, neto −1,36 %, t −5,2. El EUR que «iba por detrás» tenía razón: era
  el salto del USDT el que se pasaba y volvía.
- Mirando un caso al milisegundo (20-12, 13:09:21), los pares en EUR se barren **en 200 ms** en cuanto se mueve el USDT. A
  las 14:00:02 el EUR bajó incluso **antes** que el USDT. Los bots profesionales no dejan vivo un precio viejo ni un
  segundo.

**NO PASA.** Y aclara de paso el arbitraje en papel: sus oportunidades de ≥ 2 s eran **retraso nuestro**. Los precios se
fechan al llegar, y en los saltos el laboratorio va segundos por detrás. Arreglado el 23-12 (solo cuenta con < 0,5 s de
retraso en los dos exchanges; medición reiniciada) y añadido un vigilante de atascos del bucle (`edge_lab/loopwatch.py`).

Cuatro preguntas:
1. ¿Otra estrategia? Ninguna que dependa de ganar en velocidad a los bots desde un VPS compartido.
2. ¿Dato o señal? Sí, de calidad: el retraso de nuestros datos se mide ahora en cada exchange y en el bucle.
3. ¿Poco de verdad? −1,4 % por operación con t −5: es una pérdida clara, no algo pequeño.
4. ¿Cambia con el tiempo? Solo con infraestructura de baja latencia (servidor junto al exchange), que no es este proyecto.

## 78. Altas de contado en Coinbase (23-12-2026) — `research/altas_coinbase.py`

Regla fijada antes (`ideas.json`, `altas-coinbase`, commit 678d303). El suceso es la primera vela horaria de un producto en
USD de Coinbase Exchange. Hay 223 altas entre 2022-01 y 2026-11, de las que se miden 109: las otras 114 no tenían todavía
perpetuo en Binance. La operación, fijada de antemano, es un corto en el perpetuo de Binance de la hora +1 a la +24.
Costes 13/26 pb.

| | n | Media | Mediana | t (por días) |
|---|---|---|---|---|
| Diseño (< 2024-07), corto h1→h24 | 30 | −2,32 % | −0,27 % | −0,80 |
| Validación, corto h1→h24 | 79 | +1,16 % | +0,92 % | 1,36 |
| Informativo: validación, largo h0→h1 | 79 | +1,14 % | +1,11 % | 1,67 |

**NO PASA.** El corto pierde en el diseño y en la validación no tiene fuerza. Por años: 2022 −1,1 %, 2023 −10,2 %, 2024
−0,3 %, 2025 **+4,0 %** (49 casos) y 2026 **−4,1 %**. La peor operación es −107 %. En los dos periodos hay un poco de subida
en la primera hora, pero tampoco tiene fuerza. Ojo a un sesgo: solo están los productos que siguen hoy en Coinbase, y eso
juega en contra del corto.

**Para el MAPA:** con §76 (Turquía), es la segunda prueba en el mismo día que **no confirma** «la euforia que se deshace»
fuera de Corea. Que salga solo en Corea y en la prima de Coinbase (§75, visto después) huele cada vez más a casualidad o a
algo propio de Corea. s012 y s015 lo juzgarán hacia delante.

Cuatro preguntas:
1. ¿Otra estrategia? La primera hora (+1,1 %, t 1,7 en validación) no llega a indicio: no se monta.
2. ¿Dato o señal? Las altas de Coinbase no se graban: no aportan señal propia.
3. ¿Poco de verdad? Con la peor operación en −107 %, ni con más capital.
4. ¿Cambia con el tiempo? 2025 fue bueno y 2026 malo: no hay tendencia que vigilar.

## 79. Efecto cambio de mes en SPY y QQQ (23-12-2026) — `research/cambio_de_mes.py`

Regla fijada antes (`ideas.json`, `cambio-de-mes`, commit f143f2c). Se compra al cierre del penúltimo día hábil y se vende
al cierre del tercer día hábil del mes siguiente. Coste 0,20 % ida y vuelta. Datos diarios de Yahoo. La validación
(2010-2026) es **posterior** a la publicación de McConnell y Xu (2008).

| | n | Bruto | Neto | t | 4 sesiones del resto |
|---|---|---|---|---|---|
| SPY, diseño 1993-2009 | 202 | +0,33 % | +0,13 % | 0,80 | +0,07 % |
| SPY, validación 2010-2026 | 203 | +0,29 % | +0,09 % | 0,69 | +0,18 % |
| QQQ, diseño 1999-2009 | 129 | +0,43 % | +0,23 % | 0,61 | −0,01 % |
| QQQ, validación 2010-2026 | 203 | +0,40 % | +0,20 % | 1,23 | +0,26 % |

**NO PASA.** El cambio de mes sí rinde algo más que cuatro sesiones normales, pero la diferencia se ha encogido desde
2010 (+0,11 y +0,14 puntos) y no llega a t 2 ni antes de comisiones. Lo único que se repite en los dos índices y en los
dos periodos es **el primer día hábil del mes**: +0,14 a +0,29 %, frente a +0,03-0,07 % de un día cualquiera (2 a 5
veces más). El último día del mes no aporta nada.

Cuatro preguntas:
1. ¿Otra estrategia? Como **dato para las IBS y la deriva nocturna** que ya están en papel: no cerrar un largo la víspera
   del primer día hábil. Se apunta en la lista única, para mirarlo con sus datos y no a ojo.
2. ¿Dato o señal? El primer día hábil es una variable de calendario gratuita: candidata para el cerebro (`features.py`) si
   algún día hay estrategias de bolsa con suficientes operaciones.
3. ¿Poco de verdad? +0,2 % por mes son unos +2,4 % al año antes de costes, con el riesgo de un índice durante 4 días.
   Con comisión de perpetuo no compensa; con acciones o ETF sin comisión, casi.
4. ¿Cambia con el tiempo? Se ha ido diluyendo desde que se publicó, como se espera de una anomalía conocida.

## 80. IBS aguantando hasta el primer día hábil del mes (23-12-2026) — `research/ibs_primer_dia.py`

Regla fijada antes (`ideas.json`, `ibs-primer-dia`, commit ccc6f91), a partir de §79. Si la IBS tocaba vender el último día
hábil del mes, se aguanta un día más.

| Validación (40 % final) | Días añadidos | Media | Base (0,01 %) | Variante (0,01 %) |
|---|---|---|---|---|
| QQQ (desde 2015-10) | 23 | +0,24 % | +478 %, Sharpe 1,26 | +509 %, Sharpe 1,27 |
| SMH (desde 2016-04) | 28 | −0,27 % | +1.343 %, Sharpe 1,31 | +1.227 %, Sharpe 1,25 |

En el diseño mejora en los dos (días añadidos +0,58 % y +0,83 %). **NO PASA:** en la validación de SMH empeora. Con unos
25 días añadidos por periodo, todo esto es ruido. Las IBS en papel no se tocan.

Cuatro preguntas: (1) no hay otra estrategia aquí; (2) el primer día hábil queda como variable de calendario para
`features.py`; (3) son unas 2-3 operaciones al año, poco de verdad; (4) repetir si las IBS acumulan años de datos en vivo.

## 81. Un año de historia del proveedor de liquidez de Base (23-12-2026) — `research/lp_historia.py`

Pregunta: lp_wide va +1,3 % sobre HODL en 9 días, con comisiones al ~79 % anual. ¿Es lo normal o una racha? Regla fijada antes
de bajar datos (idea `lp-historia-base`). Datos: el fondo WETH/USDC 0,05 % de Base leído de la blockchain cada hora del
20-12-2025 al 20-12-2026 (8.760 lecturas: precio y contadores de comisiones `feeGrowthGlobal`). Simulación con las mismas cuentas
que la estrategia en vivo. **Comprobación:** con los contadores de la blockchain, las comisiones de lp_wide desde su apertura dan
1,634 $ y el vivo apuntó 1,605 $. La simulación cuadra con el vivo.

El ETH bajó de 2.978 a 1.562 USDC (−48 %). HODL de la mezcla: −23,8 %.

| Rango | LP − HODL (año) | 1.ª mitad | 2.ª mitad | Comisiones anuales | Recolocaciones |
|---|---|---|---|---|---|
| ±10 % | −18,0 pp | −14,4 | −17,2 | 59 % | 29 |
| **±20 % (lp_wide)** | **−12,1 pp** | −5,2 | −6,5 | 36 % | 10 |
| ±30 % | −0,5 pp | +0,3 | +0,1 | 28 % | 4 |

**NO PASA.** Con ±20 % el LP pierde frente a HODL en las dos mitades y en el año entero. Las comisiones (36 % anual) no tapan
la pérdida impermanente y, sobre todo, cada recolocación **fija** esa pérdida: vendes el ETH barato y lo vuelves a meter en un
rango nuevo, que te lo vuelve a vender si sigue bajando. Cuanto más estrecho el rango, más recolocaciones y peor (±10 %: −18 pp).
Con ±30 % casi no se recoloca y queda en tablas con HODL.

La versión cubierta (lp_hedged) se aproxima por LP − HODL, sin los costes del corto: con ±10 % sale −18 pp al año, así que
la cobertura no salva lo que pierde el LP.

Los 9 días en vivo son una racha de lateral: ETH se movió poco y dentro del rango. Las dos estrategias siguen en papel hasta el
12-02 como estaba previsto, pero **no son candidatas a dinero real**.

Cuatro preguntas: (1) **sí, otra estrategia:** el LP solo gana cuando el precio se queda en el rango. Un LP que no recoloca
(rango muy ancho) o que solo entra cuando la volatilidad está baja podría ganar. Se apunta en la lista única: «LP ±30 % sin
recolocar» y «LP solo con volatilidad baja», que se prueban con este mismo historial. (2) **Dato:** `feeGrowthGlobal` es
el volumen real del fondo, hora a hora, y sirve de variable para el cerebro. (3) Es un porcentaje, y en porcentaje no
mejora a escala. (4) Este año el ETH bajó un 48 %. En un año lateral el resultado sería otro: repetir con cada año nuevo de datos.

## 82. LP ancho sin recolocar y LP solo en calma (23-12-2026) — `research/lp_historia.py`

Regla fijada antes de mirar (idea `lp-ancho-sin-recolocar`), con el mismo año de historia que §81.

| Variante | LP − HODL (año) | 1.ª mitad | 2.ª mitad | Notas |
|---|---|---|---|---|
| A) ±30 % sin recolocar | −13,8 pp | −13,3 | +9,7 | en rango el 39 % del tiempo |
| B) ±50 % sin recolocar | −9,7 pp | −8,5 | +9,2 | en rango el 63 % |
| C) ±20 % solo en calma | −29,9 pp | −13,4 | −21,9 | 42 entradas y salidas, 25,6 $ de costes |

**NO PASA ninguna.** Sin recolocar, el precio se sale del rango y el LP se queda con todo en ETH justo mientras baja (la
2.ª mitad, que acaba en el rango, sale a favor). Entrar y salir según la calma cuesta más que lo que cobra: cada vuelta son
6 transacciones y un cambio de monedas, y la calma no avisa de antemano de las caídas.

Conclusión de la familia LP (§81-§82): en ETH/USDC, con un año en que el ETH baja un 48 %, ninguna forma sencilla de poner
liquidez supera a guardar las monedas. Lo que gana un LP es, de verdad, **vender volatilidad**: gana en lateral y pierde en
tendencia, y aquí no hay forma de saber de antemano cuál toca.

Cuatro preguntas: (1) un fondo de dos monedas que se muevan juntas (por ejemplo, stETH/ETH o USDC/USDT) no tiene ese problema;
queda apuntado como idea. (2) `feeGrowthGlobal` sigue sirviendo de dato de volumen. (3) No mejora a escala. (4) Repetir cuando
haya un año lateral en el historial.

## 83. Monedas que estrenan perpetuo: ¿se desangran frente a BTC? (23-12-2026, tarde) — `research/monedas_nuevas.py`

Regla fijada antes de bajar precios (idea `monedas-nuevas-desangre`). Corto en la moneda y largo en BTC por el mismo importe,
desde la apertura del día 8 tras el estreno del perpetuo en Binance, sin stop, con funding real. 641 estrenos de 2020-02 a
2026-04, incluidas las monedas retiradas. Dos hipótesis: 30 días (A) y 90 días (B). Costes ×1 de 30 pb ida y vuelta en total.

| | n | A: media ×1 | A: mediana | A: gana | B: media ×1 | B: mediana | B: gana |
|---|---|---|---|---|---|---|---|
| Entradas hasta 2023 | 246 | +6,8 % (t 1,31) | +17,2 % | 78 % | +2,0 % (t −0,32) | +31,9 % | 76 % |
| Entradas desde 2024 | 395 | −18,8 % (t −0,86) | +19,9 % | 73 % | −65,0 % (t −1,00) | +40,4 % | 76 % |
| Desde 2025-05 | 199 | −48,4 % (t −1,31) | +17,1 % | 70 % | −160,7 % (t −1,61) | +26,2 % | 70 % |
| **Total** | 641 | **−9,0 %** (t 0,00) | +18,8 % | 75 % | **−39,3 %** (t −0,95) | +36,3 % | 76 % |

El t va por meses de entrada (cada mes pesa igual), y por eso puede llevar otro signo que la media por suceso.

**NO PASA ninguna.** Tampoco gana al control, la misma posición en monedas con un año o más: diferencia de +3,6 puntos en A
(t 0,63) y −18,3 en B (t −1,04), con 572 sucesos con control.

**Todo está en la cola.** Sin los 10 peores casos de 641, A daría +11,7 % y B +20,3 %. Los dos mayores:
- COAI (10-2025): de 0,25 a 19 $ en dos semanas. El corto a 30 días pierde 100 veces lo puesto: 5 por el precio
  (que había bajado ya a 6 veces el de entrada) y 95 por funding, que se cobra sobre el precio disparado (hasta −2 % por liquidación).
- MYX (06-2025): de 0,09 a 16,8 $ en doce semanas. El corto a 90 días pierde 218 veces lo puesto
  (103 por el precio y 115 por funding).

**Diagnóstico hecho después de ver el resultado (no es la regla).** Nadie pierde 100 veces lo puesto: con margen aislado, el corto
se liquida antes. Dando por perdido el 100 % cuando la subida más el funding pagado llegan al 95 %:

| | Media | t | Cortos liquidados | Desde 2025-05 |
|---|---|---|---|---|
| A, 30 días | +4,7 % | 0,73 | 17 % | −4,4 % |
| B, 90 días | +8,3 % | 0,36 | 30 % | −16,2 % |

Así deja de ser una ruina, pero no se distingue de cero y pierde en el último año. No se propone.

Límites: el control no lleva funding; 10 pb por lado es poco en monedas nuevas (favorece a la idea); una liquidación real en un
salto puede costar más. Quedan fuera los estrenos desde 2026-05, donde casi todo son acciones. La edad es la del perpetuo en
Binance, no la de la moneda: alguna ya era vieja (CHZ, ANKR).

Cuatro preguntas: (1) solo serviría con la pérdida limitada de antemano (una opción de venta), que no existe para estas monedas;
la vuelta, el largo, vive de esas mismas pocas monedas y sin las 10 mejores pierde. (2) **Sí, como aviso:** un perpetuo joven es
donde un corto puede liquidarse; idea `edad-filtro-cortos` para s010, s011, s012 y s015. (3) No es poco: la caída típica es enorme,
lo que falla es la cola. (4) El último año es el peor; repetir en 12-2027.

## 84. Funding extremo con todo el historial de Binance, y su vuelta (22-12-2026) — `research/funding_binance.py`

Idea `funding-extremo-binance`, regla fijada antes de bajar datos (commit 7126ce7). La configuración de §32 sin tocar (funding
≥ 0,2 % por 8 h, 72 h, una posición por moneda) sobre los 935 perpetuos USDT de Binance con archivo, **incluidos los
retirados**, de 2020-01 al 14-09-2026, con ≥ 5 M$ movidos en las 24 h anteriores. 10.108 sucesos en 1.675 días y 735 monedas.

| Hipótesis | n | Neta ×1 | ×2 | Mediana | t diario | Mitades | Desde 15-09-2025 | Peor |
|---|---|---|---|---|---|---|---|---|
| A · en contra, dos lados (la de papel) | 10.108 | −0,60 % | −0,80 % | −1,87 % | +0,01 | +0,12 / −1,32 % | −0,94 % | −1.640 % |
| B · corto tras funding positivo | 2.734 | −2,36 % | −2,56 % | +1,37 % | −1,06 | −1,96 / −2,76 % | −1,77 % | −1.640 % |
| C · corto tras funding negativo (la vuelta) | 7.374 | −0,45 % | −0,65 % | +2,57 % | −1,10 | −1,51 / +0,62 % | +0,36 % | −674 % |

**NO PASA ninguna de las tres.** Las tres fallan en ×1 y ×2, t, mitades y sin los 10 mejores sucesos.

**Revelación: el funding extremo es un precio justo, no un regalo.** Quien compra tras un funding muy negativo cobra de media
+2,07 % en 72 h y el precio cae 1,82 %: tras costes queda +0,05 %. La moneda **sí** suele caer después, con funding de
cualquier signo (la mediana del corto es positiva en B y en C), pero unas pocas subidas brutales (MYX ×17 y ×11, LSK ×7,7,
TNSR ×6,6) se comen todo. Las pérdidas de papel de estos días (BTW, O, STRN) son lo normal de la estrategia, no mala suerte:
el largo tras funding negativo solo gana el 39 % de las veces.

Calibración (informativa, después del veredicto): en la ventana de §32 y §57 (15-09 → 27-11-2026), Binance da −0,20 % (n 702,
t diario 0,58) frente a +2,45 % en OKX (n 132, t 0,51, solo monedas vivas hoy). El indicio de §32 no se repite en el exchange
con más monedas. Límites: 10 pb de deslizamiento es poco para monedas así (favorece a las tres hipótesis); un corto que
pierde más del 100 % se habría liquidado antes (con margen aislado la cola sería menor, y la media de B y C mejor); Binance
no es OKX, aunque el funding extremo suele ser de la moneda y no del exchange. Las cuatro preguntas, en `ideas.json`.

## 85. Euforia coreana medida por volumen (22-12-2026, tarde) — `research/corea_volumen.py`

Regla fijada antes de bajar datos (`ideas.json`, `corea-volumen-euforia`, commit 37d6e59). Hay 249 monedas que se negocian en won
en Upbit y tienen perpetuo en Binance (2022-01 → 2026-11). **Suceso:** la moneda sube ≥ 10 % en un día UTC, Upbit negocia
≥ 10.000 M KRW y su cuota frente a Binance es ≥ 3 veces la mediana de los 30 días anteriores. **Operación:** corto de 72 h
desde las 01:00 UTC siguientes, con el funding real. **Control:** la misma subida, pero con la cuota de Upbit normal (< 1,5 veces).

| Corto 72 h, neto ×1 | n | Media | ×2 | Mediana | t por días |
|---|---|---|---|---|---|
| **Suceso, total** | 367 | +0,84 % | +0,71 % | +2,86 % | **1,29** |
| Control, total | 1.156 | +0,86 % | +0,73 % | +2,70 % | 1,50 |
| Suceso, mitad 1 (→ 2024-06) | 95 | +0,60 % | +0,47 % | +3,91 % | 0,50 |
| Control, mitad 1 | 415 | +0,98 % | +0,85 % | +2,43 % | 0,29 |
| Suceso, mitad 2 (2024-07 →) | 272 | +0,92 % | +0,79 % | +2,75 % | 1,20 |
| Control, mitad 2 | 741 | +0,79 % | +0,66 % | +2,85 % | 1,59 |

**NO PASA**, por dos motivos: t 1,29 (pedía 2) y en la primera mitad no gana al control. Sin los 10 mejores sucesos queda en
+0,20 %. El peor suceso pierde un 52 % y el peor control, un 168 %.

**Lo importante es el control.** Que Corea se caliente no cambia nada: tras una subida de ≥ 10 % en un día, la moneda típica
baja casi un 3 % en tres días, con Corea o sin ella, y unas pocas subidas enormes se comen casi toda la ganancia. Las pruebas de §63,
§64 y §73 no tenían control. Puede que parte de su «cuando Corea se calienta, la moneda baja» sea solo esto. No está probado:
aquellos sucesos son otros (altas y prima) y su caída fue mayor. Sale la idea `corea-control-subida`.

Límites: solo monedas que Upbit lista hoy (faltan las retiradas, que suelen haber caído: va en contra del corto). Las ventanas
de 72 h se solapan entre días seguidos, así que el t real es aún menor. El deslizamiento es el fijo de 13 pb.

## 86. Microtransacciones y funding extremo (22-12-2026, tarde) — `research/mm_funding.py`

Regla `mm-filtro-funding`, escrita por la mañana en el PR 10; precisiones añadidas antes de ejecutar (commit 37d6e59). Son las
operaciones de papel de v2-v12 y gemelos sin repetir moneda, lado y tramo de 5 minutos: 2.207, del 14 al 22-12. «Marcada» es la
que se abre con el último funding de OKX en ≥ 0,2 % por 8 h en valor absoluto.

| Media neta por operación | Todas | No marcadas | Marcadas (n) |
|---|---|---|---|
| Mitad 1 | −0,105 % | −0,117 % | −0,080 % (352) |
| Mitad 2 | −0,180 % | −0,134 % | −0,421 % (179) |
| Total | −0,143 % | −0,126 % | −0,195 % (531) |
| Total sin las 3 peores marcadas | −0,127 % | −0,126 % | — |

**NO PASA.** En la primera mitad, el filtro habría quitado las operaciones menos malas. La mejora total la explican tres
operaciones. De las 33 pérdidas de −5 % o peores, 22 ocurren con funding normal. Con el filtro perfecto de esta prueba, la familia
seguiría perdiendo un 0,126 % por operación. Indicio, no más: las marcadas acaban en una pérdida grande un poco más a menudo
(2,07 % frente a 1,31 %; 11 y 22 casos).

Límites: siete días de operaciones y 12 monedas marcadas (AXIS sola son 213 de 531). Quedan fuera 135 operaciones de monedas sin
perpetuo en OKX. Las pausas del vigilante ya habían quitado parte de las peores monedas, lo que va en contra del filtro.

## 87. Grandes contra minoristas: ¿quién está a cada lado? (23-12-2026) — `research/posicion_minorista.py`

Regla fijada antes (`ideas.json`, `posicion-minorista`). Binance publica qué parte de **todas las cuentas** va larga y cómo están
las **posiciones de los grandes**. Cada lunes, los 60 perpetuos con más volumen (con los retirados; 434 monedas en total) se
ordenan por la diferencia entre los dos: largo el 20 % donde los grandes están más largos que la gente, corto el 20 % contrario
(12 y 12 monedas), una semana, con funding real. A = nivel; B = cambio respecto al domingo anterior.

| Neto ×1 por semana | 2022-01 → 2024-06 | 2024-07 → 2026-11 | Total (t) | Últ. 52 sem. | Sin las 10 mejores |
|---|---|---|---|---|---|
| **A, nivel** | +1,38 % (n 89) | −0,73 % (n 126) | +0,14 % (0,21) | −1,62 % | −0,92 % |
| **B, cambio** | +1,17 % (n 85) | +0,56 % (n 126) | +0,81 % (1,11) | +0,70 % | −0,75 % |
| A limpia de la subida previa | +0,55 % | −0,19 % | +0,12 % (0,20) | −1,43 % | −0,89 % |
| B limpia de la subida previa | +0,91 % | +0,38 % | +0,59 % (0,86) | +0,43 % | −0,87 % |

**NO PASA ninguna** (se pedía t ≥ 2,3). A ganaba hasta 2024 (t 2,27) y desde entonces pierde. B es positiva en las dos mitades,
también a ×2 (+0,81 y +0,20 %), y en los cinco años, pero la semana típica se mueve ±10 % y todo sale de unas pocas semanas.

- Por quintos no hay escalera: en la mitad 2 los cinco grupos bajan de media (−0,3 a −1,6 % por semana). La posición no ordena a las monedas.
- En la mitad 2, el funding pone +0,48 % por semana en las dos: parte de lo que se gana es cobro, no acierto.

**Límites.** Binance dejó vacío el dato de los grandes en gran parte de 2022 (faltan unas 40 de 256 semanas, todas en la mitad 1).
Fuera lo listado desde el 01-09-2025. Sin deslizamiento propio de cada moneda: 10 pb por lado es poco en las pequeñas y favorece a la
idea. Con 100 € no caben 24 posiciones de 10 $ a 1×: aunque pasara, habría que reducir la cesta.

Cuatro preguntas: en `ideas.json`. Queda la puerta `posicion-filtro-euforia` y repetir B en 12-2027 con la misma regla.

## 88. LP en pares que se mueven juntos: wstETH/WETH y cbETH/WETH (23-12-2026) — `research/lp_pares.py`

Regla fijada antes de bajar datos (idea `lp-par-correlado`). Fondos de Uniswap v3 en Base al 0,01 %, un año hora a hora
(20-12-2025 a 20-12-2026), con las mismas cuentas que §81. El valor se mide en la moneda 1 del fondo (ETH), y el gas, como el
0,1 % del capital por transacción. PASA un fondo si con ±1 % supera a HODL en el año y en las dos mitades.

| Fondo | ±0,5 % | **±1 % (regla)** | ±2 % | Comisiones con ±1 % |
|---|---|---|---|---|
| wstETH/WETH | −0,4 pp (no) | **+1,0 pp al año; +0,4 y +0,4 en cada mitad: PASA** | +0,6 pp (pasa) | 2,4 % anual |
| cbETH/WETH | +1,5 pp (pasa) | **+0,5 pp; −0,05 en la 1.ª mitad: no pasa** | −0,1 pp (no) | 2,0 % anual |

*(Corrección del 23-12, §89: con rangos estrechos el contador global sobrestima las comisiones; este +1 % puede estar inflado y no cuenta como «pasa».)* **PASA wstETH/WETH, pero gana poco:** alrededor de un +1 % al año sobre HODL, medido en ETH. Con 100 € es menos de 1 € al año, y
el capital sigue expuesto al precio del ETH, que este año bajó un 48 %. cbETH/WETH no pasa por muy poco. El mínimo de cbETH (0,913 ETH,
frente a ~1,11) es **una sola lectura** (04-12-2026 23:00 UTC): un golpe de precio en el fondo que el arbitraje deshizo antes
de la hora siguiente, no un desenganche.

Conclusión: con monedas que se mueven juntas desaparece la pérdida impermanente, pero también casi toda la comisión. Es un
rendimiento pequeño para quien ya tenga ETH, no una fuente de dinero.

Cuatro preguntas: (1) **otra estrategia:** el mismo truco con dos dólares (USDC/USDT) daría el rendimiento en dólares, sin
riesgo de precio. Se apunta como idea `lp-dolares`. (2) Un golpe así (cbETH a 0,913 durante un bloque) es una
ocasión de arbitraje de segundos, fuera de nuestro alcance; para la tensión ya está la señal de stETH de korea.py. (3) Un 1 % es poco de verdad con 100 €,
pero con capital que se tenga en ETH de todos modos, es un 1 % extra. (4) Las comisiones dependen del volumen: repetir con cada
año nuevo.

## 89. LP de dos dólares: USDC/USDT y DAI/USDC (23-12-2026) — `research/lp_pares.py --juego dolares`

Regla fijada antes de bajar el año (idea `lp-dolares`): con ±0,5 %, ganar más que prestar USDC al 4 % anual en el año y en las
dos mitades. Fondos de Uniswap v3 en Base al 0,01 %.

**La simulación decía que pasaba de largo:** USDC/USDT +16,6 % en el año y DAI/USDC +59,7 %. Demasiado bueno, así que se
comprobó el método, y estaba mal para rangos estrechos.

**El fallo.** La simulación (§81) cobra con el contador global del fondo (`feeGrowthGlobal`), que sube por cada unidad de
liquidez **que esté activa en ese momento**. Cuando una compraventa grande arrastra el precio fuera de nuestro rango, por zonas
con poca liquidez, ese contador se dispara aunque nuestra posición no cobre nada. Leyendo una vez por hora, la simulación lo
cuenta como nuestro si el precio vuelve al rango antes de la hora siguiente. Lo correcto es el contador **de dentro del rango**
(global menos lo acumulado por debajo y por encima, con `ticks()` de los dos extremos), que es lo que paga Uniswap de verdad.

**Con el contador de dentro**, para 100 $ con ±0,5 % (extremos reales del fondo más cercanos, ±0,5-0,6 %):

| Fondo | 1.ª mitad | 2.ª mitad | Año | Con el contador global |
|---|---|---|---|---|
| USDC/USDT | 0,83 $ | 2,36 $ | **3,2 %** | 18,3 % |
| DAI/USDC | 0,44 $ | 3,19 $ | **3,6 %** | 43,9 % |

**NO PASA ninguno:** quedan por debajo del 4 % de prestar USDC (y antes de restar el gas). En la 1.ª mitad, ni el 2 %.

**Qué afecta a lo anterior.** El contador global solo coincide con el de dentro cuando casi todas las compraventas caen dentro
del rango:
- **§81 (±10-30 %), §82 (±30-50 %) y lp_wide y lp_hedged en papel (±20 % y ±10 %):** rangos anchos; el error es pequeño (el vivo
  cuadró con la blockchain), y sus conclusiones (pierden frente a HODL) solo pueden empeorar.
- **§88 (±0,5-2 % en wstETH y cbETH):** el +1 % al año de wstETH/WETH puede estar inflado. Su conclusión («no es fuente de
  dinero») no cambia; deja de contar como «pasa».
- **Para cualquier rango estrecho**, `research/lp_historia.py` sobrestima las comisiones. No usarlo así sin el contador de dentro.

Cuatro preguntas: (1) ¿otra estrategia? Ser LP de verdad en rangos estrechos es una carrera contra bots que ponen y quitan
liquidez justo alrededor de cada compraventa; no es terreno nuestro. El préstamo de USDC (palanca 5) sigue siendo lo mejor sin
riesgo de precio. (2) **Dato:** los saltos de precio de un fondo de dólares (USDC/USDT a 1,024 un momento) son golpes de
liquidez, no desenganches. (3) Un 3 % es poco de verdad; a escala, la liquidez del fondo es pequeña. (4) Las comisiones de la
2.ª mitad triplican las de la 1.ª: si el volumen de Base sigue creciendo, repetir en 12-2027 **con el contador de dentro**.

## 90. Edad del perpetuo como filtro de los cortos tras euforia, con la historia de §73 y §75 (23-12-2026) — `research/edad_filtro.py`

Regla fijada antes de cruzar los datos (idea `edad-filtro-historia`). Es una prueba aparte de `edad-filtro-cortos`, que sigue
esperando sucesos en papel. Sucesos de subidón de prima de §73 (Corea, corto 72 h) y §75 (Coinbase, corto 24 h); edad = días desde
la primera vela del perpetuo USDT en el archivo de Binance. Sin costes, que son iguales para los dos grupos.

| | n | Media del corto | Gana | Peor |
|---|---|---|---|---|
| Corea, perpetuo < 90 días | 6 | +2,1 % | 50 % | −13 % |
| Corea, perpetuo ≥ 90 días | 80 | +1,5 % | 52 % | −73 % |
| Coinbase, perpetuo < 90 días | 9 | +10,4 % | 67 % | −8 % |
| Coinbase, perpetuo ≥ 90 días | 145 | +1,1 % | 64 % | −102 % |

**NO PASA, y sale al revés:** en los perpetuos jóvenes los cortos van mejor, aunque con muy pocos casos (6 y 9). Todas las monedas
tenían perpetuo en Binance. La cola que arruina estos cortos viene de **monedas antiguas** que se disparan (no son pequeñas: lo corrige §93): ALICE
(05-2024, −73 % a 72 h), ZRX (−30 %), UMA (01-2024, −102 % a 24 h) y DIA (07-2025, −62 %), con perpetuos de 8 meses a casi 4 años.

Lo que sí protege es lo que ya llevan s012 y s015: el stop de catástrofe del 30 %. Con él, UMA y DIA habrían costado −30 %
en vez de −102 % y −62 %.

Cuatro preguntas: (1) la edad no sirve de filtro; si acaso, sería un indicio para **entrar** en las jóvenes, con muy pocos
casos y visto después: no se propone. (2) Las monedas pequeñas y antiguas con subidón son el riesgo: medir el tamaño de mercado
como filtro cuando s012 y s015 tengan sucesos (se apunta). (3) No aplica. (4) `edad-filtro-cortos` sigue en pie con los sucesos
en papel, con su regla.

## 91. ¿El empujón del cambio de mes llega de noche? (23-12-2026) — `research/cambio_de_mes_noche.py`

Regla fijada antes de mirar las noches (idea `cambio-de-mes-noche`). Noche = apertura del primer día hábil del mes frente al
cierre del último día del mes anterior, comparada con el resto de noches. SPY y QQQ (Yahoo, los de §79).

| | Noche del cambio de mes | Noche normal | t de la diferencia | Tramo de día del primer día (normal) |
|---|---|---|---|---|
| SPY, diseño 1993-2009 | +0,073 % | +0,035 % | 0,84 | +0,214 % (−0,019 %) |
| SPY, validación 2010-2026 | +0,134 % | +0,025 % | **2,16** | +0,014 % (+0,020 %) |
| QQQ, diseño | +0,225 % | +0,053 % | 1,95 | +0,039 % (−0,045 %) |
| QQQ, validación | +0,149 % | +0,043 % | **1,86** | +0,038 % (+0,023 %) |

**NO PASA por poco:** QQQ se queda en t 1,86 en la validación (se pedía 2). Pero el dibujo es el mismo en los cuatro casos: la
noche del cambio de mes rinde de 2 a 5 veces una noche normal y, **desde 2010, el empujón del primer día llega entero de noche**
(el tramo de día es como cualquier otro). Antes de 2010, en SPY estaba de día. El mercado lo ha adelantado.

Cuatro preguntas: (1) encaja con la deriva nocturna en papel (world_overnight, asia_overnight): en sus revisiones, mirar aparte
las noches de cambio de mes (se apunta); (2) **variable de calendario** «noche de cambio de mes» para `features.py`, ya candidata
desde §79; (3) son 12 noches al año a +0,1 % de más: poco por sí solo, útil como refuerzo; (4) repetir con 2027.

## 92. Efecto cambio de mes en BTC y ETH (23-12-2026) — `research/cambio_de_mes_cripto.py`

Regla fijada antes de bajar datos (idea `cambio-de-mes-cripto`). Velas diarias UTC del contado de OKX; ventana = último día
del mes y los dos primeros del siguiente; se compara con el resto de días.

| | Ventana (por día) | Día normal | t |
|---|---|---|---|
| BTC, diseño 2018-2021 | +0,53 % | +0,13 % | 1,26 |
| BTC, validación 2022-2026 | −0,05 % | +0,06 % | −0,51 |
| ETH, diseño 2018-2021 | +1,04 % | +0,13 % | 2,30 |
| ETH, validación 2022-2026 | −0,06 % | +0,03 % | −0,36 |

**NO PASA.** Hubo efecto hasta 2021, sobre todo los días 1 y 2 (ETH +1,4 % y +1,1 % de media), y desde 2022 no queda nada:
igual que en otros sitios, en cripto lo conocido se ha arbitrado.

Cuatro preguntas: (1) no hay otra estrategia aquí; (2) no sirve de variable, porque ya no se mueve; (3) no aplica; (4) repetir
con 2027 por si vuelve.

## 93. Tamaño de la moneda como filtro de los cortos tras euforia (23-12-2026) — `research/tamano_filtro.py`

Regla fijada antes de cruzar (idea `tamano-filtro-historia`). Sucesos de §73 (Corea, corto 72 h) y §75 (Coinbase, corto 24 h);
tamaño = volumen medio diario del perpetuo de Binance en los 30 días previos; mitades por la mediana.

| | n | Media del corto | Gana | Peor | Con tope del 30 % |
|---|---|---|---|---|---|
| Corea, mitad pequeña (< 14,8 M$/día) | 41 | −0,07 % | 44 % | −20 % (ZORA) | −0,07 % |
| Corea, mitad grande | 42 | **+3,06 %** | 60 % | −73 % (ALICE) | +4,09 % |
| Coinbase, mitad pequeña (< 10,5 M$/día) | 75 | +1,50 % | 63 % | −62 % (DIA) | +1,93 % |
| Coinbase, mitad grande | 76 | +1,77 % | 64 % | −102 % (UMA) | +2,73 % |

**NO PASA:** la mitad grande gana más en los dos juegos, pero su peor operación también es peor. **Corrige §90:** ALICE y UMA no eran
monedas pequeñas por volumen; las colas no se explican ni por la edad ni por el tamaño, y pueden tocar a cualquier moneda. Lo que las
limita es el stop del 30 % de s012 y s015 (el tope de la tabla es optimista: con solo el precio final no se ve si el stop saltó antes).

Cuatro preguntas: (1) si acaso, en Corea las monedas pequeñas no rinden (−0,07 %): un indicio, visto después, para mirar con los
sucesos en papel de s012, no para cambiarla; (2) el volumen ya es variable del cerebro; (3) no aplica; (4) repetir con los sucesos en papel.

## 94. Posición de los minoristas como filtro de los cortos tras euforia (23-12-2026) — `research/posicion_filtro.py`

Regla fijada antes de bajar las posiciones (idea `posicion-filtro-historia`, versión con historia de `posicion-filtro-euforia`).
Dato: parte de todas las cuentas de Binance que va larga frente a la corta (`count_long_short_ratio`) el día antes del suceso,
dividida por su mediana de los 30 días previos. Grupos por la mediana en cada juego.

| | n | Media del corto | Gana | Peor | Con tope del 30 % |
|---|---|---|---|---|---|
| Corea, cuentas muy largas | 42 | **+2,90 %** | 55 % | −73 % | +3,93 % |
| Corea, poco largas | 41 | −0,25 % | 49 % | −30 % | −0,25 % |
| Coinbase, cuentas muy largas | 77 | **+4,09 %** | 66 % | −11 % | +4,09 % |
| Coinbase, poco largas | 76 | −0,80 % | 62 % | −102 % | +0,57 % |
| Juntos | 119 / 117 | +3,67 % / −0,61 % | | t **2,29** | |

**PASA la regla.** El cociente no mide el tamaño del subidón (correlación con la prima 0,02 y 0,09), y quitando las 3 operaciones
extremas de cada lado se mantiene (+2,8 % frente a −0,05 % en Corea; +3,4 % frente a +0,9 % en Coinbase).

**Pero no es robusto en el tiempo** (información, fuera de la regla): por mitades de fecha, en Corea 2022-06/2025 sale al revés (muy
largas −2,90 %, poco largas +0,69 %) y en 2025-2026 a favor (+8,70 % frente a −1,06 %); en Coinbase, a favor en las dos (+1,12 % frente
a −2,54 %; +5,28 % frente a +3,45 %). Son pocos sucesos por mitad (19-55) y casi todo viene de 2025-2026.

Cuatro preguntas: (1) es el mejor candidato a filtro de s012 y s015 hasta hoy: se propone una **variante nueva en papel** con el
filtro (las que están en marcha no se tocan), con el dato en vivo de OKX (rubik) que ya fijó `posicion-filtro-euforia`; (2) el
cociente es buena variable para el cerebro; (3) con 236 sucesos en 5 años son ~50 al año, de los que la mitad pasaría el filtro;
(4) `posicion-filtro-euforia` sigue siendo el juez con los sucesos en papel.

## 95. Señales de las otras estrategias y de Binance cada 5 min como aviso para las microtransacciones (23-12-2026) — `research/mm_senales/`

Regla fijada antes de mirar (al principio de `research/mm_senales/INFORME.md`, idea `mm-senales-otras`). 10.155 operaciones
reales de 15 versiones, agrupadas en 5.186 entradas únicas (misma moneda y lado en ±5 s); 1.098 tóxicas (pérdida > 2 % o stop).
Mitades por fecha (19-12 12:00 UTC): −112,3 $ y −114,5 $. Una señal sirve con AUC ≥ 0,62 en las dos mitades y si quitar lo
marcado mejora la suma en las dos quitando < 40 %.

**NO PASA ninguna de las 25 pruebas** (14 variables de Binance «metrics»: interés abierto 1 h y 6 h, flujo taker 5 y 30 min,
cuentas y grandes frente a 7 días, con y sin el lado; 9 de sucesos de otras estrategias en las 24 h previas; 2 combinaciones).
La mejor, cuentas frente a 7 días (AUC 0,70 en la mitad 1), cae a 0,53 en la 2: mide **qué moneda** es, no el momento (dentro
de cada moneda, 0,43-0,61). El filtro de §94 no vale para las microtransacciones.

**Revelación:** «tóxica» no es «pierde dinero». Por operación, las monedas tranquilas (< 10 % de tóxicas) pierden −0,022 y
−0,016 $, y las que dan stops (> 30 %) −0,017 y −0,009 $: **las ganadoras pequeñas tampoco cubren la comisión ni los resbalones**.
Por eso falla cualquier filtro de entrada: aunque se quitaran todas las tóxicas, el resto también pierde. Un filtro perfecto
dejaría +40 $ y +57 $, pero ninguna señal previa las anticipa dentro de cada moneda.

Cuatro preguntas: (1) sí: apunta a mirar el **coste por operación** (diferencial cobrado frente a la comisión maker real en cada
moneda) y la **gestión tras el llenado** (cortar según los primeros segundos), que se prueban con el simulador sobre la
grabadora; (2) el interés abierto de OKX no se graba: haría falta para AXIS, OL, PI y PROS (sin perpetuo en Binance); (3) son
−226 $ en papel en 8 días entre 15 versiones; (4) repetir con más días de grabadora. 25 pruebas dentro de la regla y 10
exploratorias: como no pasó ninguna, no hay nada que descontar.

## 96. Los reinicios del laboratorio explican buena parte de las pérdidas de las microtransacciones (23-12-2026)

Medido en la copia del 23-12 04:32 (`bk2`), con los 108 arranques que apunta la tabla `events`. Exploratorio: lo encontré mirando
la auditoría (agente A), sin regla previa; es un fallo de la simulación, no una estrategia.

- Solo el **2,9 %** de las operaciones (300 de 10.237) atraviesan un arranque, pero ahí está el **24,8 %** de las pérdidas
  grandes (52 de 210). Media por operación: **−1,07 %** atravesando un arranque frente a −0,09 % el resto.
- Por versión (total · en reinicios · sin reinicios): v10 −8,21 \$ · **−6,90** (14 operaciones) · −1,30 \$ (−0,030 % por
  operación); **v10_xp −7,69 · −12,40 · +4,71 \$** (positiva sin reinicios); v10_kr −16,21 · −11,15 · −5,06; v4 −12,32 · −6,32 ·
  −6,00. Las de stop cercano casi no se ven afectadas (v5 −0,20, v6 −0,42). Todas juntas: −49,6 \$ de −228,5 \$.

**Por qué es un fallo:** con dinero real, la orden límite de cierre y el stop siguen puestos en OKX aunque el laboratorio se
reinicie; en papel no existían durante el reinicio, y al volver se cerraba tarde, a lo que hubiera. Muchos reinicios eran
despliegues.

**Arreglo (23-12):** al arrancar, `reconcile_mm_gap` (app.py) recorre las velas de 1 min desde la última vez que la versión
estaba viva (`<versión>.alive`) y aplica lo que habrían hecho esas órdenes en el exchange (objetivo atravesado → cierre maker;
stop tocado → taker al stop o a la apertura si abrió más allá; en el mismo minuto, el stop; también empate y tiempo máximo).
Kraken queda fuera (otra API de velas). No arregla lo de fondo: sin reinicios la v10 sigue en −0,03 % por operación (§95: las
operaciones normales tampoco cubren costes); pero pone la familia v10 cerca del empate y la v10_xp en positivo.

Cuatro preguntas: (1) cualquier estrategia con posiciones abiertas durante un reinicio tiene el mismo sesgo (sucesos, IBS,
grid): revisar (se apunta); (2) no aplica; (3) es una quinta parte de toda la pérdida de las microtransacciones; (4) cuantos
menos despliegues, menos sesgo: agruparlos.

## 97. Por qué cayó la v10 y dónde está la pérdida de las microtransacciones (23-12-2026) — `research/mm_caida_v10/`, `research/mm_auditoria/`

Dos informes completos (agentes B y A) con la copia del 23-12 04:32. Lo esencial:

- **No es un cambio nuestro.** Ninguno en la v10 desde el 16-12 (solo la caída del laboratorio del 18-12). La v4, con las mismas
  reglas y 30 $ fijos, hace lo mismo. Las operaciones sin pérdida grande suman lo mismo antes y después del máximo (+11,3 $ y
  +11,2 $, ~+10,6 pb por operación); lo que cambió fueron los sustos (3 en 344 operaciones, luego 9 en 374). Empata con un 1,2 %
  de sustos; tuvo un 1,7 % (intervalo por azar 0,9-2,9 %). El «+18 % / −20 %» de la web es la rentabilidad **sobre el capital
  usado**, no la de la cuenta (máximo real +7,3 %).
- **Tamaño:** size_by_active ayudó en conjunto (con 30 $ fijos, −12,5 $ en vez de −8,2 $), pero los dos peores golpes fueron por
  tamaño (AXIS 96,7 $ y WOO 66,9 $).
- **Markout (8.545 entradas):** no hay deriva en contra general (a 1 min, mediana −1 pb; a 5 min, +8 pb). El problema son las
  colas, y las entradas que acaban en susto van mal **desde el primer minuto** (−73 pb a 1 min, −323 pb a 5 min).
- **Por duración, sin las operaciones que atraviesan un reinicio (§96):**

| | < 5 min | 5-30 min | > 30 min |
|---|---|---|---|
| v10 | +17,2 $ (628) | −7,2 $ (52) | −11,3 $ (24) |
| v10_xp | +12,2 $ (511) | +0,3 $ (200) | −7,8 $ (102) |
| v10_kr | +8,2 $ (431) | +3,7 $ (200) | −17,0 $ (125) |
| v4 | +10,9 $ (712) | −6,2 $ (56) | −10,7 $ (26) |

  Visto a posteriori (la duración se sabe al final). Cortar a los 5 o 15 min si va un 1-5 % en contra no mejora de forma estable.
  **Ojo (lo señaló el usuario):** la duración la producen las reglas de salida. La v4 y la v10 no cortan una operación en contra:
  esperan, bajan el objetivo al empate a los 30 min y solo salen con el stop del 10 % o a las 4 h. «Larga» quiere decir «se puso
  en contra y siguió». Comparando la **misma entrada** (misma moneda, lado y precio, ±2 s) en varias versiones, sin reinicios, la
  regla de esperar de la v4 gana a todas las de cortar: −0,004 % frente a −0,076 % (v6, 402 entradas), −0,030 % frente a −0,100 %
  (v5, 323), −0,010 % frente a −0,044 % (v3, 655), +0,032 % frente a −0,064 % (v2, 310). En las que se pusieron en contra, cortar
  pierde menos (v5 −0,22 % frente a −0,44 %), pero corta también las que se habrían recuperado. **La palanca no es la salida: es la
  entrada.**
- **Contexto (regla fijada, 40 variables):** ninguna pasa (AUC ≥ 0,62 en las dos mitades). Lo único con signo constante es lo
  nerviosa que estaba **la propia moneda** en las 1-24 h previas (rango de 4 h: AUC 0,66 y 0,58). Exploratorio: no abrir con
  rango de 4 h > ~16-18 % quita 8 de los 12 sustos de la v10, pero la deja negativa en la 2.ª mitad.
- **Auditoría (31 pruebas):** el hueco principal es que siempre se intentó predecir el stop y nunca el markout de 5-60 s, y que
  ninguna versión ha cotizado lejos ni de un solo lado. 10 hipótesis ordenadas en `research/mm_auditoria/INFORME.md`; 7 se prueban
  con el simulador sobre la grabadora.

Cuatro preguntas: (1) sí: freno por moneda nerviosa (como la v12, la única en positivo con 74 operaciones) y tamaño con tope;
(2) el rango de 4 h es variable del cerebro; (3) el margen es fino: +10 pb por operación contra sustos de −1.000 pb; (4) se
repite con la grabadora y el simulador, con reglas fijadas antes.

## 98. Simulador fuera de línea de las microtransacciones y rejilla de 46 formas de entrar (23-12-2026) — `research/mm_replay/`

Informe completo en `research/mm_replay/INFORME.md` (agente C). `mm_replay.py` reproduce la lógica de `market_maker_v2.py` con la
configuración de la v10 (escáner, un tick por dentro, llenado de `on_trade` con parciales, objetivo, empate a 30 min, stop 10 %,
4 h, pausas, size_by_active); la política es un objeto `Policy`. 8 días y 77 monedas en ~10 s. 10 tests.

**Datos nuevos:** OKX publica gratis y se descarga desde aquí, al día siguiente, **cada operación y el libro L2 de 400 niveles de
todos los perpetuos** (`okx_hist.py`: static.okx.com, ~15 MB por moneda y día). Con eso el llenado es exacto (cada cambio del
libro, no cada segundo) y se pueden probar **meses** de historia, no solo los días de la grabadora.

**Validación contra la v10 real** (sin operaciones que atraviesan un reinicio): con el historial de OKX (17 monedas), 737
operaciones simuladas frente a 662 reales; media sin sustos +0,106 % frente a +0,108 %; sustos 1,4 % frente a 1,2 %. Operación a
operación casa solo el 5-12 % (dependencia de trayectoria y fase del escáner, que cambia con cada arranque): **sirve para comparar
políticas por agregados**, no para reproducir operaciones.

**Rejilla (regla fijada antes en el informe; K = 46): no pasa ninguna.** La v10 simulada: −0,032 % y −0,073 % por operación. La
única palanca con signo bueno en las dos mitades: **exigir más spread cuando la volatilidad reciente es alta** (spread ≥ 12 pb +
2·σ de 60 s: +0,132 % y +0,023 %, t 0,99). Los filtros de un lado (libro, flujo, deriva) empeoran en los dos sentidos: el susto es
un salto que no se anuncia en 10-60 s. Cotizar más dentro cobra menos y no baja los sustos; detrás de la cola sube la ganancia
normal pero entran más sustos. El tamaño no cambia el % por operación.

Cuatro preguntas: (1) las tres candidatas se prueban con dos meses de historia de OKX que nadie ha mirado (regla en
`mm-sim-historia`); (2) que el escáner grabe lo que mira cada minuto (`scanner_1m`), porque es lo único que no se descarga
después; (3) el margen: +0,10 % por operación normal frente a −8,3 % por susto, se empata con 1,25 % de sustos; (4) sí: con más meses.

## 102. Cestas: cortos repartidos entre muchas monedas (24-12-2026, tarde) — `research/cestas.py`

Reglas fijadas antes (`ideas.json`). §83 enseñó que el corto de una moneda suelta lo arruina la cola; aquí se reparte. Cada lunes, los 60
perpetuos de Binance con más volumen (440 en total, con los retirados), 321 semanas (10-2020 a 11-2026), peso ∝ 1/volatilidad, funding real.
- **A, `cesta-baja-volatilidad`:** largo el 20 % más tranquilo, corto el 20 % más nervioso, betas con BTC igualadas.
- **B, `cesta-corta-alts`:** corto de toda la cesta contra BTC, solo si la cesta/BTC está bajo su media de 8 semanas.
- **C, `cesta-nerviosas-baratas`:** como A, con el corto solo donde el funding de la semana anterior no era negativo. Fijada tras ver A.

| Por semana | Precio | Funding | Neto ×1 (t) | Hasta 2023 | Desde 2024 | Neto ×2 | Últ. 52 | Sin las 10 mejores | Peor semana |
|---|---|---|---|---|---|---|---|---|---|
| **A** | +0,96 % | −0,48 % | +0,39 % (0,78) | +0,08 % | +0,73 % | +0,29 % | +0,29 % | −0,29 % | −59 % |
| **B** | +0,22 % | −0,11 % | +0,06 % (0,21) | −0,06 % | +0,20 % | +0,01 % | −0,27 % | −0,44 % | −24 % |
| **C** | +0,47 % | −0,02 % | +0,35 % (0,55) | +0,38 % | +0,31 % | +0,24 % | −0,71 % | −0,46 % | −125 % |
| B sin tendencia (control) | +0,33 % | −0,11 % | +0,18 % (0,47) | −0,32 % | +0,74 % | +0,15 % | +0,05 % | −0,38 % | −24 % |

**NO PASA ninguna** (se pedía t ≥ 2,3 en A y B y 2,4 en C). La tendencia de B no aporta: dentro +0,15 % (196 semanas), fuera +0,23 % (125).

**Diagnóstico hecho después de ver el resultado (no es la regla).** Las monedas nerviosas que A vende (3.845 monedas-semana):
- La mediana baja un 3,5 % y el 60 % baja, pero la media es +0,16 %: el corto no gana en precio.
- 45 (el 1,2 %) se doblan o más, y restan 4,75 veces el capital de una pata; A ganó 1,56 en total en los seis años.
- Con funding previo negativo (1.394), la mediana cae más (−4,4 %) y el corto paga un 1,8 % por semana; con funding ≥ 0 (2.428), cae un 2,9 %.
- La peor: AIN, de 0,038 a 0,29 $ en la semana del 26-10-2026, comprobada en las velas. No venía de funding raro.

**Límites.** A favor de la idea: 10 pb por lado es poco en monedas nerviosas, y no se simula la liquidación (C habría perdido la cuenta entera).
En contra: revisar solo los lunes deja correr las subidas toda la semana. Fuera lo listado desde el 01-09-2025. §83 y §87 ya
habían enseñado parte de 2022-2026. Con 100 € no caben 24 posiciones de 10 $ a 1×.

Cuatro preguntas: en `ideas.json`.

## 99. Las tres candidatas del simulador con octubre y noviembre de 2026 (regla fijada antes; 24-12-2026) — `research/mm_replay/HISTORIA.md`

Idea `mm-sim-historia`, regla escrita y subida antes de bajar ningún dato. Historial completo de OKX (cada operación y el libro
L2, llenado exacto), salida de la v10, comisiones 0,02/0,05 %, 81 perpetuos, 4 fases del escáner, días encadenados.

| política | oct ops/fase | oct neto/op | nov ops/fase | nov neto/op | t media diaria | falla |
|---|---|---|---|---|---|---|
| v10 (control) | 820 | −0,120 % | 1.618 | −0,008 % | −2,22 | neto, ×1,5, t |
| **(a) ≥ 12 pb + 2·σ60s** | 72 | **+0,243 %** | 322 | **+0,151 %** | **6,29** | solo ≥ 300 ops/mes |
| (b) ≥ 16 pb + freno 30 min ≥ 10 % | 108 | +0,046 % | 398 | +0,145 % | −0,86 | t y ops |
| (c) las dos | 37 | +0,197 % | 227 | +0,176 % | 5,32 | solo ops |

**No pasa ninguna** (la regla no se cambia), pero (a) y (c) cumplen todo menos el mínimo de operaciones: positivas en los 2 meses ×
4 fases, también con comisiones ×1,5, mejores que la v10 y con la mitad de sustos (0,8-1,0 % frente a 2,1 %). **La v10 pierde
también en octubre y noviembre:** lo de diciembre no fue mala suerte, la v10 no tiene ventaja.

Avisos: AKE es la moneda que más opera y gana +0,28-0,30 % por operación; sin ella siguen positivas, pero noviembre baja a
+0,06-0,07 %. BTC y ETH fuera del universo (su spread no llega a 12 pb). En esos meses los ticks eran 10-100 veces mayores en 20
monedas: corregido (la primera corrida, errónea, se descartó). Sesgos que quedan: universo elegido con información de diciembre;
llenado de papel optimista en ticks gruesos; sin funding.

**Decisión:** la v13 (= (a)) en papel desde el 24-12, con regla fijada para medirla hacia delante (`mm-v13-papel`). Cuatro
preguntas: (1) la σ de 1 s puede servir de freno a otras estrategias de entrada rápida; (2) es una variable para el cerebro; (3)
opera poco: con más monedas o más exchanges (Kraken, X-Perps) se multiplica; (4) los ticks y spreads cambian: medirlo cada mes.

## 103. La v13 y cuatro ampliaciones con todos los perpetuos de OKX en agosto-septiembre de 2026 (regla fijada antes; 24-12-2026) — `research/mm_replay/AMPLIAR.md`

**Pregunta:** ¿la v13 aguanta en un tercer periodo que no se ha mirado, y operar con más monedas (volumen ≥ 2 M$ o ≥ 1 M$) o con una base más estrecha (8 pb + 2σ60) da más dinero? Regla fijada antes en `mm-v13-ampliar` (K = 5).

**Datos:** historial público de OKX: libro L2 de 400 niveles y todas las operaciones. Universo: 696 perpetuos USDT sin BTC ni ETH, contando también los ya retirados; cada día había entre 419 y 477 activos. En total, 16.567 moneda-días y 502 GB de libro procesados, sin que faltara ningún archivo. Ticks corregidos por moneda y día en 2.772 casos.

| política | ops por fase (ago · sep) | neto (ago · sep) | con comisiones ×1,5 | $ por fase | t diaria |
|---|---|---|---|---|---|
| A0 = v13 (≥ 5 M$, 12 pb + 2σ60) | 348 · 567 | +0,046 % · −0,001 % | +0,025 % · −0,021 % | +3,1 · −8,2 | −0,92 |
| A1 (≥ 2 M$) | 1.790 · 1.892 | −0,005 % · −0,011 % | −0,025 % · −0,031 % | +3,0 · −15,5 | −1,43 |
| A2 (≥ 1 M$) | 4.304 · 4.466 | −0,020 % · −0,021 % | −0,041 % · −0,042 % | −14,5 · −12,4 | −1,83 |
| A3 (8 pb + 2σ60) | 1.061 · 2.014 | −0,034 % · −0,015 % | −0,054 % · −0,035 % | −10,7 · −8,8 | −2,36 |
| A4 (8 pb, ≥ 1 M$) | 8.272 · 9.771 | −0,029 % · −0,042 % | −0,049 % · −0,062 % | −28,5 · −27,4 | −7,72 |

**Veredicto: no pasa ninguna.** Todas cumplen el mínimo de ≥ 300 operaciones. Todas fallan neto > 0 en los dos meses, comisiones ×1,5 > 0 y t ≥ 2,6. Sin la moneda que más opera (UP en las cinco) sigue sin pasar ninguna. Así, A0 da +0,042 % · +0,017 %, pero −0,003 % con comisiones ×1,5 en septiembre y t −0,77.

**Revelaciones:**
1. **Más monedas o un spread más estrecho = peor.** Cuanto más se abre el filtro, más se pierde, y lo hace de forma regular de A0 a A4. La ventaja, si existe, está solo en los huecos anchos de las monedas con volumen.
2. **El problema no es la ganancia normal, es la cola.** Las operaciones normales de A0 ganan +0,113 %, casi lo mismo que la v10 real (+0,107 %). Pero el 1,7 % de las operaciones pierde más de un 2 % (−5,5 % de media) y se come la ganancia. Es el mismo patrón que en §97: la palanca es evitar las entradas que acaban en golpe, no la salida.
3. **El periodo importa más que la elección de monedas.** Las 79 monedas de octubre-noviembre dan aquí −0,14 % y −0,03 %. El +0,24 % / +0,15 % de octubre-noviembre (§99) puede ser un buen periodo y no una ventaja estable.

**Decisión:** la regla no prevé nada para la v13 si A0 falla. La v13 sigue en papel hasta su revisión fijada (23-01, `mm-v13-papel`), que es la prueba que manda. Lo de agosto-septiembre baja la confianza previa, pero no cambia esa regla. No se propone ninguna versión ampliada.

**Cuatro preguntas antes de descartar la ampliación:**
1. ¿Otra estrategia? Los golpes de la cola (más del 2 % en contra en minutos) son justo lo que buscan las estrategias de sucesos: estudiar qué los precede y usarlos como señal (apuntado en la lista única).
2. ¿Dato o señal? El simulador y los 7,4 GB de agosto-septiembre sirven para entrenar un filtro de golpes, porque ahora hay miles de casos.
3. ¿Poco en euros o poco de verdad? La diferencia por operación es pequeña, pero el signo es negativo y sistemático. Con más capital sería peor.
4. ¿Cambia con el tiempo? Con comisiones maker más bajas (nivel VIP o reembolsos), la ganancia normal crece sin tocar la cola. Hay que volver a medirlo si cambian las comisiones (palancas).

## 104. Filtro de golpes para la v13 (regla fijada antes; 24-12-2026) — `research/mm_replay/GOLPES.md`

**Pregunta:** ¿se pueden evitar las entradas que acaban en un golpe (pérdida de más del 2 %) con una regresión logística sobre diez variables del momento de entrar? El modelo se entrena con agosto-septiembre y se prueba una sola vez con octubre-noviembre (`mm-golpes-filtro`, K = 1). El filtro está simulado de verdad: no se pone la orden del lado que el filtro descarta.

| (a) en oct-nov | ops por fase (oct · nov) | neto (oct · nov) | comisiones ×1,5 | $ por fase | t diaria |
|---|---|---|---|---|---|
| sin filtro | 72 · 322 | +0,243 % · +0,151 % | +0,223 % · +0,130 % | +6,44 · +22,91 | 6,29 |
| con filtro | 123 · 204 | +0,045 % · +0,036 % | +0,025 % · +0,016 % | +2,16 · +1,78 | 3,51 |

**Veredicto: no pasa.** Con el filtro se ganan menos $ en los dos meses, y quita el 54 % de las operaciones normales, por encima del límite de < 50 %.

| periodo | golpe filtrado | golpe que pasa | normal filtrada | normal que pasa |
|---|---|---|---|---|
| ago-sep (entrenamiento) | 30 | 33 | 935 | 2.661 |
| oct-nov (prueba) | 3 | 12 | 840 | 720 |

**Revelaciones:**
1. **Hay muy pocos golpes para aprender de ellos.** Son 63 golpes en 3.659 entradas, y en realidad unos 16 sucesos distintos repetidos en las cuatro fases. Con tan pocos casos, un modelo de diez variables solo aprende ruido.
2. **La única señal real es el desequilibrio del libro en 5 niveles** (coeficiente −0,30 ± 0,13): con el libro en contra, hay más golpes. Las otras nueve variables no se separan del cero. Como señal sola ya se ha visto en octubre-noviembre, así que solo puede valer hacia delante.
3. **Los periodos son distintos.** En octubre-noviembre las entradas tenían el volumen 2,3 desviaciones por encima y más σ y más spread. El filtro aprendido en verano quitó el 98 % de AKE, que era la que ganaba. Un filtro entrenado en un periodo no sirve para otro con otro tipo de mercado.

**Decisión:** no se añade ningún filtro. La v13 sigue en papel sin cambios hasta el 23-01. El desequilibrio de 5 niveles se apunta como variable para grabar en vivo, para el cerebro y para comprobarlo hacia delante, no para usarlo ya.

**Cuatro preguntas:**
1. ¿Otra estrategia? Los golpes son demasiado pocos para filtrarlos, pero como sucesos (caídas de más del 2 % en minutos en monedas con volumen) pueden ser señal para las estrategias de sucesos.
2. ¿Dato o señal? El desequilibrio en 5 niveles es la primera variable de libro con un efecto medible. Hay que grabarlo en vivo (`features.py`).
3. ¿Poco en euros o poco de verdad? Poco de verdad: con 16 sucesos no se puede decidir nada.
4. ¿Cambia con el tiempo? Con meses de grabación propia habrá cientos de golpes. Volver a probarlo con la grabadora en marzo de 2027.
## 100. Interés abierto en los días de golpe (24-12-2026) — `research/interes_abierto.py`

Regla fijada antes (`ideas.json`, `interes-abierto-golpe`). Perpetuos USDT de Binance con los retirados, 2022-01 → 2026-11, volumen
≥ 10 M$/día: 13.906 días en que una moneda cae ≥ 10 % o sube ≥ 15 % más que BTC, el 99,7 % con dato de contratos abiertos.
A: caída con ≥ 15 % menos de contratos (ventas forzadas) → largo. B: subida con ≥ 30 % más de contratos (euforia apalancada) → corto.
72 h desde la apertura siguiente, cubierto con BTC, funding real, 0,40 % de coste por suceso, y media por día de suceso.

| 72 h, neto ×1 por día | Sucesos / días | Mitad 1 | Mitad 2 | Total (t) | Mediana | Últ. 12 m | Sin los 10 mejores días |
|---|---|---|---|---|---|---|---|
| **A, venta forzada → largo** | 1.332 / 571 | −0,28 % | +0,70 % | +0,39 % (0,38) | −2,81 % | +0,46 % | −1,73 % |
| control A (contratos ≥ 0) | 2.889 / 837 | −1,91 % | +0,05 % | −0,42 % (−0,70) | −1,64 % | −0,14 % | −1,41 % |
| **B, euforia apalancada → corto** | 1.472 / 965 | −0,70 % | −1,46 % | −1,12 % (−1,49) | +3,60 % | +0,35 % | −1,66 % |
| control B (contratos ≤ +10 %) | 2.126 / 742 | +0,10 % | −2,18 % | −1,63 % (−2,03) | +2,91 % | −2,05 % | −2,23 % |

**NO PASA ninguna.** A falla en la mitad 1, la t, la mediana, el coste ×2 y sin los 10 mejores días. B pierde en las dos mitades y no supera a su
control en la primera.

- **Los contratos no separan los golpes buenos de los malos.** Tras una subida, el corto típico gana un 4,3 % si entró dinero apalancado y un 3,8 %
  si no (medianas por suceso). Es lo mismo que salió con el volumen coreano (§85): lo que baja después es «lo que ha subido», no la señal añadida.
- **Y ese corto pierde de media**, otra vez por la cola: acierta el 62 % de las veces, pero 46 de 1.472 se liquidan (la moneda casi se dobla en
  tres días) y el funding le cuesta un 0,76 % de media. Es la forma de §83, ahora en monedas de cualquier edad.
- **Las ventas forzadas no han terminado al cierre del día.** El largo pierde un 1,8 % por suceso a 24 h y gana un 1,8 % a 72 h. Visto después de
  los datos y con mucho peso de unos pocos casos (ALPACA +591 % en 04-2025): queda como `venta-forzada-segundo-dia`, solo con datos nuevos.

**Límites.** El interés abierto se lee hasta las 23:00 y se entra a las 00:00 exactas: algo optimista. Un coste de 10 pb por lado es poco en monedas
que acaban de moverse un 15 %, y no se cobra el funding de BTC (pequeño). Todo eso favorece a la idea, y aun así no pasa. La liquidación se
mira con el máximo diario de Binance, que incluye mechas: perjudica algo al corto. En los liquidados no se suma el funding ya pagado.

Cuatro preguntas: en `ideas.json`.

## 101. Spreads de Hyperliquid para microtransacciones (24-12-2026, revisión del calendario) — `research/hl_mm_spreads.py`

Regla del 17-12 (`mm-hyperliquid`): ≥ 3 monedas con ≥ 1 M$/día y spread ≥ 9 pb en ≥ 30 % de las fotos, con ≥ 5 días. Medido con la grabadora de
la copia (17 al 22-12; el 17 solo desde las 18 h, así que son 5 días enteros), 80 monedas, sin usar el VPS.

**PASA:** 14 monedas (EIGEN, NOT, GALA, MEME, XTEN, GRIFFAIN, PURR, MNT, RESOLV, CASHCAT, CHIP, FOGO, KAS, STBL). Muchas solo superan el
millón de dólares al día a ratos: con ≥ 300 fotos de unas 757 quedan cuatro (EIGEN 100 %, XTEN 89 %, PURR 81 %, CASHCAT 52 %).

**Qué dice y qué no.** Dice que hay spread, no que se gane. En OKX y Kraken el spread también está y la v10 pierde (§99). De esas 14, las
microtransacciones en papel solo han operado tres en otros exchanges (RESOLV, NOT y EIGEN): 254 operaciones, −0,05 % de media y 5 pérdidas de
más del 2 %. Por eso la propuesta es construirla, si se construye, con el filtro de volatilidad de la v13 (§99). Decide el usuario.

## 105. Ponerse del lado de la cola: comprar rupturas en todas las monedas (25-12-2026) — `research/cola_a_favor.py`

Reglas fijadas antes de bajar datos (`ideas.json`). Es la vuelta de §83, §100 y §102: allí el corto acierta a menudo y lo arruinan unas pocas
monedas que se multiplican. Aquí se compra cada máximo de 20 días, con stop a 2 ATR y salida en el mínimo de 10 días, arriesgando el 0,5 % de la
cuenta por moneda y sin pasar del 100 % invertido. 544 perpetuos de Binance con los retirados (158 de media con ≥ 10 M$/día), 322 semanas
(10-2020 a 11-2026), funding real. Control: entradas al azar en monedas que no rompen, con las mismas salidas (20 sorteos).

| Por semana, sobre la cuenta | Neto ×1 (t) | Hasta 2023 | Desde 2024 | Neto ×2 | Últ. 52 | Sin las 10 mejores op. | Control | Peor caída |
|---|---|---|---|---|---|---|---|---|
| **`cola-a-favor`** | +0,50 % (1,06) | +1,13 % | −0,20 % | +0,25 % | −1,04 % | −0,15 % | +0,22 % | −80 % |
| **`cola-a-favor-cubierta`** (corto igual en BTC) | +0,15 % (0,39) | +0,86 % | −0,63 % | −0,13 % | −1,29 % | −0,53 % | −0,21 % | −86 % |

**NO PASA ninguna** (se pedía t ≥ 2,3, las dos mitades y el último año en positivo). Las dos superan a su control en las dos mitades, pero la
diferencia no se distingue de cero (t 1,13 y 1,36).

**La cola existe, pero no paga las pérdidas pequeñas.** De 2.590 compras gana el 24 %, la mediana es −11,7 % y 155 suben ≥ 50 %. Las 30 mejores suman
casi 4 veces la cuenta; las demás restan 2,3. La mejor, TRB (28-08 a 09-11-2023): el precio subió un 557 %, y el funding que pagaban los cortos
añadió casi otro tanto. Comprobada a mano con las velas.

**Diagnóstico hecho después de ver el resultado (no es la regla).** No son solo los costes: desde 2024 la primera, sin costes, se
queda en cero (+0,04 % por semana), y sin costes ni funding pierde un 0,51 %. Las compras que suben ≥ 50 % bajan del 7,7 % (1.104 operaciones hasta 2023) al 4,7 % (1.486 desde 2024).

**Límites.** A favor de la idea: 10 pb por lado y 0,5 % en el stop es poco en monedas que se desploman. En contra: velas de un día y fuera lo listado
desde el 01-09-2025 (COAI, por ejemplo), que pesa en el último año. El tope del 100 % deja fuera muchas señales, y cuando no caben todas entran antes las de
más volumen. Los años ya se habían usado en §83-§102. El universo no es el que se podría operar: Hyperliquid tiene 19 perpetuos cripto con ≥ 5 M$/día.

Cuatro preguntas: en `ideas.json`.

## 106. Resultados trimestrales de grandes empresas: antes, durante y después (25-12-2026, tarde) — `research/resultados_empresas.py`

Territorio nuevo. Reglas fijadas antes de bajar datos (`ideas.json`). 98 empresas grandes de EE. UU., fechas y horas de los 8-K de la SEC (punto 2.02) y
cierres de Yahoo, 09-2004 a 12-2026. Siempre la acción contra SPY, mismo importe, con 0,30 % de coste ida y vuelta de las dos patas. t agrupada por semanas.
Control: la misma empresa en ventanas iguales sin anuncio cerca.

| Media por operación | Casos | Bruto | Neto ×1 (t) | Hasta 2015 | Desde 2016 | Desde 2016, ×2 | Desde 2024 | Sin el 1 % mejor | Sobre control (t) |
|---|---|---|---|---|---|---|---|---|---|
| **A `resultados-previa`**: largo 5 sesiones antes | 8.350 | +0,19 % | −0,11 % (−2,28) | −0,05 % | −0,17 % | −0,47 % | −0,18 % | −0,26 % | +0,06 % (1,27) |
| **B `resultados-anuncio`**: largo durante el anuncio | 8.350 | +0,14 % | −0,16 % (−2,90) | −0,08 % | −0,24 % | −0,54 % | −0,35 % | −0,37 % | +0,11 % (2,00) |
| **C `resultados-deriva`**: seguir una reacción ≥ 5 %, 20 sesiones | 2.020 | +0,70 % | +0,40 % (2,11) | +0,55 % | +0,29 % | −0,01 % | +0,10 % | +0,04 % | +0,59 % (3,18) |

**NO PASA ninguna** (se pedía t ≥ 2,4 y todas las columnas en positivo). A y B no cubren los costes. C se queda cerca: falla la t y el coste doble desde 2016.

- **La prima por aguantar el anuncio ha caducado:** sobre el control, +0,18 % hasta 2015 (t 2,2) y +0,05 % desde 2016 (t 0,7).
- **En C, el control cambia la lectura.** Los largos ganan +0,88 % neto (1.053 casos, t 3,6), pero esas empresas suben casi lo mismo frente a SPY sin anuncio:
  sobre el control quedan +0,17 % (t 0,7). Los cortos pierden 0,13 % neto (967 casos), aunque caen 1,05 % más de lo que les tocaría (t 3,5).
- **Con perpetuo en Hyperliquid, desde 2016:** A da +0,38 % neto (1.045 casos, 24 empresas, t 2,6; sobre el control +0,31 %, t 2,2) y C +0,67 % (454, t 1,5).
  Es un subgrupo, y son las empresas famosas de hoy: AMAT, MU y WDC suman dos tercios de lo ganado por las 24. Era una condición de la regla, no una vía para aprobar.

**Calibración.** El día del anuncio la acción se mueve de media un 3,7 % frente a SPY; un día cualquiera, un 1,1 %: las fechas son buenas.

**Límites.** A favor de las ideas: solo empresas que han sobrevivido (la lista se hizo de memoria y XOM quedó fuera porque su identificador no coincidía), no se
cuenta el funding y se usa la fecha real del anuncio, que en vivo se conoce con días de antelación pero puede moverse. En contra: algunas empresas envían el
8-K horas o un día después de publicar, lo que emborrona B y C; y cierres sin dividendos.

Cuatro preguntas: en `ideas.json`. Abre `resultados-empresas-nuevas` (regla fijada): A y C en las empresas de Hyperliquid que aquí no se miraron.

## 107. ¿Se quedan cortas las pausas de 24 h tras un golpe? (vigilante a087, a120 y a128; 25-12-2026) — medida con la copia del ledger

**Pregunta:** después de un golpe (operación de microtransacciones con un −5 % o más) en una moneda, ¿las siguientes operaciones de esa misma estrategia en esa moneda acaban peor? Si es así, la pausa de 24 h se queda corta.

**Datos:** las 13.011 operaciones cerradas de todas las market_maker en la copia hasta el 25-12, con 137 golpes en 72 parejas de estrategia y moneda.

| tiempo desde el último golpe (misma estrategia y moneda) | ops | media | golpes |
|---|---|---|---|
| ningún golpe antes | 10.052 | −0,105 % | 0,7 % |
| 0-24 h | 2.206 | −0,121 % | 2,2 % |
| 24-72 h | 639 | −0,142 % | 2,2 % |
| 72 h-7 d | 114 | −0,241 % | 2,6 % |

**Juntándolo todo parece que sí:** tras un golpe, hay tres veces más golpes durante al menos 72 h. **Por estrategias, no se sostiene.** El efecto solo aparece claro en la v7 (7,6 % frente a 1,1 %), un poco en la v10_kr (1,8 % frente a 1,3 %) y en la v4 (1,9 % frente a 1,5 %). En la v10, la v10_xp, la v11, la v12 y la v13 los golpes después de un golpe son iguales o menos que en el resto. La subida del total sale de juntarlas: las versiones con más golpes son también las que tienen más operaciones después de un golpe. Tampoco avisa de una estrategia a otra: si una estrategia tuvo un golpe en una moneda, las demás no tienen más golpes en esa moneda durante los 7 días siguientes (0,3 %).

**Veredicto:** no hay pruebas de que las pausas más largas ayuden en general. BTW y HOME son casos reales, pero son dos monedas en una sola versión (v10_xp, donde en conjunto no se ve el efecto). No se cambia la pausa de 24 h. Si se quiere probar, que sea una versión nueva con la regla fijada antes de mirar, y solo en la familia v7, que es donde sí aparece.

**Lo que se dejaría de ganar:** nada. Las operaciones de los 7 días después de un golpe suman −66,7 $ en total, igual que el resto: todas las versiones pierden en conjunto, salvo la v13, que en esos 7 días tiene 52 operaciones y +0,56 $.

## 108. Microtransacciones y euforia en Coinbase o Corea (vigilante a125; 25-12-2026) — `research/mm_euforia.py`

**Pregunta:** ¿las market_maker pierden más en monedas que el día anterior tenían una prima ≥ +5 % en Coinbase o ≥ +15 % en Bithumb? (regla fijada antes en `mm-euforia`).

**Datos:** 13.011 operaciones cerradas en la copia del ledger, del 10-12 al 25-12 a las 04:10 UTC, en 112 monedas. 101 tienen perpetuo en OKX, 56 están en Coinbase y 69 en Bithumb. La prima es la del cierre diario anterior a la entrada, relativa a BTC y frente al cierre horario de OKX a esa hora.

**Resultado: ninguna operación se abrió con euforia.** En esos 16 días solo cruzaron el umbral O y UP en Coinbase (+5 %) y CFX, STRN, UP y EGLD en Bithumb, y en esos días las microtransacciones no operaron esas monedas. El caso de UP que vio el vigilante (25-12 a las 09:10) es posterior a la copia. Hay además 5.851 operaciones (45 %) en monedas sin prima medible, porque no cotizan en Coinbase ni en Bithumb.

**Veredicto:** no pasa (falla el mínimo de ≥ 30 operaciones con euforia). Un filtro así casi nunca actuaría: el escáner elige monedas con spread ancho, y esas rara vez son las que se calientan en Coinbase o Corea. No se propone ninguna versión.

**Cuatro preguntas:** (1) ¿Otra estrategia? La euforia sigue siendo señal para s012 y s015, que ya están en papel. (2) ¿Dato o señal? La prima de las dos fuentes ya se graba en vivo, así que la medida se puede repetir con más meses sin bajar nada. (3) ¿Poco de verdad? Sí: cero casos en 13.011. (4) ¿Cambia con el tiempo? Repetirla en la revisión de la v13 (23-01) con la copia de entonces, que ya incluirá el caso de UP.

## 109. ¿Las microtransacciones pierden por el lado comprador? (regla fijada el 23-12; medido el 25-12) — `research/mm_lados.py`

**Pregunta** (`mm-solo-cortos`): las monedas pequeñas caen de golpe más que suben, así que, ¿viene la pérdida de los largos? Si fuera así, convendría cotizar solo el lado vendedor. Se miden las operaciones reales de la copia del 23-12, sin simular, en 11 versiones (todas salvo la v10, que ya estaba vista) y en dos mitades separadas por el 19-12 a las 12:00 UTC.

**Resultado: no pasa.** Solo en 3 de 11 versiones (v3, v5 y v6) los cortos suman más que los largos en las dos mitades, y hacían falta 8. Los cortos solos, juntando todas las versiones, pierden −49,57 $ en la primera mitad y −25,12 $ en la segunda. En la segunda mitad los largos pierden más en casi todas (v4, v7, v10_xp y v11), pero en la primera es al revés (v4, v7). Depende de hacia dónde se mueva el mercado esa semana, no de un lado fijo.

**Revelación:** la pérdida no tiene lado. Viene de quedarse con la posición cuando el precio se va, sea hacia arriba o hacia abajo, que es la misma cola de §97 y §104. Quitar un lado solo la cambia de sitio.

**Cuatro preguntas:** (1) ¿Otra estrategia? Para los sucesos de euforia (cortos de días) el lado sí importa; aquí no. (2) ¿Dato o señal? El lado de la pérdida de cada semana sigue a la tendencia de esa semana: puede servir como variable de régimen para el cerebro. (3) Poco de verdad: las dos mitades se contradicen. (4) ¿Cambia con el tiempo? Repetirlo con la copia del 23-01, en la revisión de la v13.

## 110. Spread que crece con la volatilidad (mm-dynamic-spread, regla fijada el 25-12) — `research/mm_replay/sim_spread.py`

**Pregunta:** ¿la v13 mejora si su spread mínimo crece más con la volatilidad, al estilo Avellaneda-Stoikov? Se usa el mismo simulador, los mismos datos (todos los perpetuos de OKX en agosto y septiembre de 2026, 4 fases) y los mismos 5 criterios de §103. La base es A0 = v13.

| política | ops/fase | media ago | media sep | ×1,5 ago / sep | golpes ago / sep | $/fase ago / sep | t por días |
|---|---|---|---|---|---|---|---|
| A0 (k = 2, 60 s) | 915 | +0,046 % | −0,001 % | +0,025 / −0,021 % | 1,4 / 1,9 % | +3,13 / −8,20 | −0,92 |
| D1 (k = 4, 60 s) | 609 | +0,041 % | −0,010 % | +0,021 / −0,030 % | 1,2 / 2,3 % | +8,97 / −6,72 | −1,12 |
| D2 (k = 6, 60 s) | 488 | +0,050 % | +0,016 % | +0,029 / −0,004 % | 1,3 / 1,6 % | +6,12 / +0,39 | −0,79 |
| D3 (k = 4, 300 s) | 305 | +0,107 % | +0,073 % | +0,087 / +0,053 % | 0,8 / 1,6 % | +6,76 / +2,45 | −0,66 |
| D4 (k = 2, 300 s) | 678 | +0,101 % | −0,005 % | +0,081 / −0,025 % | 1,0 / 2,0 % | +11,19 / −0,57 | −0,06 |

**Resultado: no pasa ninguna.** D3 cumple 4 de los 5 criterios: es positiva en los dos meses, aguanta comisiones ×1,5 y gana más $ que A0 en los dos meses. Falla en el que más pesa: la t por días es −0,66. La media por operación sale positiva gracias a unos pocos días buenos, mientras que la mayoría de los días con operaciones pierden.

**Revelación:** medir la volatilidad en una ventana más larga (300 s en vez de 60 s) ayuda más que ensanchar con más fuerza. D3 y D4 duplican la media por operación de agosto y reducen los golpes, de 1,4 a 0,8-1,0 %. Esto apunta a que el peligro llega con la agitación de varios minutos, no con la del último minuto. Es la misma pista que el «golpe precedido de nervios» de §104.

**Cuatro preguntas:** (1) ¿Otra estrategia? La σ de 300 s puede servir de variable de entrada para el cerebro (features.py) y como freno de la v13. (2) ¿Dato o señal? Sí: es una medida de riesgo por moneda. (3) Con 305 operaciones por fase, todavía es poco de verdad. (4) ¿Cambia con el tiempo? Repetirlo con octubre y noviembre cuando estén bajados (pendiente en el ROADMAP), y con la v13 en vivo en la revisión del 23-01.

## 111. Entrada y salida dinámicas, fase A: ¿se ve venir el desplome? (26-12-2026) — `research/mm_dinamica/fase_a.py`

Regla fijada antes (`mm-salida-dinamica`, commit 4ecad41). Muestras cada 20 s de las monedas candidatas (spread interior
≥ 12 pb y volumen de 24 h ≥ 5 M$), 419 monedas de OKX, entrenamiento con agosto y validación con septiembre. Golpe: en los
600 s siguientes el bid cae ≥ 2 % (compra) o el ask sube ≥ 2 % (venta). Hay **8.462 golpes para aprender** (frente a los 63 de
§104), porque se cuentan todos los momentos y no solo las entradas.

| Septiembre (validación) | Valor |
|---|---|
| Filas · golpes | 155.000 · 12.117 (7,8 %) |
| AUC | **0,807** (umbral de la regla: 0,65) |
| Golpes en el 10 % de más riesgo | 31,3 % (**4,0 veces** la media; umbral: 3) |
| AUC sin el carácter de la moneda | 0,809 |
| AUC sin el termómetro (m_big) | 0,807 |
| AUC solo con nerviosismo, sin dirección | **0,804** |
| Lado correcto cuando el golpe es de un solo lado (10.937 casos) | **52,2 %** |

Importancia por escala: **300 s el 42 %**, 60 s el 12 %, 1 h el 10 %, 24 h el 5 %, 4 h el 5 % y **10 s el 3 %**. La variable
principal es la σ de 300 s (34 %).

**Veredicto: la fase A pasa, con una advertencia.** El modelo ve **cuándo** una moneda está peligrosa, pero **no hacia dónde** va
el golpe: lo mismo acierta sin la dirección, y elige el lado bueno como una moneda al aire. Sirve para la puerta de entrada
(«ahora esta moneda no se toca», o con menos tamaño) y para la salida (salir si el peligro sube estando dentro). No sirve para
cotizar de un solo lado: **`mm-un-lado-libro` queda muy debilitada** (con el mejor nivel del libro; el de 5 niveles no está en hist3).
El carácter de la moneda y el termómetro no añaden nada sobre las variables de la propia moneda en estas pruebas.

**Escalas (pregunta del usuario):** lo que más avisa son los **minutos (5 min)**, no las horas ni los segundos sueltos. Los 10 s
casi no aportan; los 60 s algo. Coincide con §110 (la σ de 300 s redujo los golpes).

**Cuatro preguntas:** (1) ¿otra estrategia? Un detector de peligro por moneda vale para todas las familias que abren
posiciones cortas en monedas pequeñas. (2) ¿Dato o señal? Señal de nerviosismo, no de dirección. (3) ¿Poco en euros? Se mide en
la fase B (simulador, contra A0). (4) ¿Cambia con el tiempo? La prueba final es octubre-noviembre.

## 112. Entrada y salida dinámicas, fase B: el detector de peligro dentro del simulador (26-12-2026) — `research/mm_dinamica/fase_b.py`

Regla fijada antes (`mm-salida-dinamica`). Modelo de la fase A entrenado con agosto; umbrales elegidos con septiembre
(cuantiles del peligro en los momentos candidatos: q60 = 0,039 · q80 = 0,116 · q90 = 0,230 · q95 = 0,375 · q98 = 0,584).
Septiembre partido en dos quincenas (1-15 y 16-30), 4 fases de escáner, $ por fase.

| Variante | $ total | 1.ª quincena | 2.ª quincena | golpes (1.ª · 2.ª) | t por días |
|---|---|---|---|---|---|
| A0 = v13 | **−8,11** | −4,18 | −3,93 | 4,2 · 6,8 | −1,22 |
| B1 puerta q95 | −8,80 | −4,63 | −4,18 | 4,2 · 6,8 | −1,34 |
| B1 puerta q90 | −9,24 | −4,73 | −4,51 | 4,2 · 6,8 | −1,41 |
| B1 puerta q80 | −10,69 | −5,26 | −5,43 | 4,2 · 7,0 | −1,68 |
| B2 (q95) + tamaño ½ desde q60 | −9,57 | −5,19 | −4,38 | 4,2 · 6,8 | −1,62 |
| B2 (q95) + tamaño ½ desde q70 | −10,03 | −5,05 | −4,97 | 4,2 · 6,8 | −1,54 |
| B3 salida por peligro q98 | −9,16 | −5,79 | −3,38 | 3,8 · 7,5 | −1,46 |
| B3 salida por peligro q95 | −11,10 | −3,44 | −7,66 | 5,8 · 11,8 | −1,70 |
| B3 salida por peligro q90 | −12,82 | −4,22 | −8,60 | 4,2 · 10,5 | −2,11 |
| B4 = B3 q98 + freno por moneda | −7,65 | −6,51 | −1,14 | 3,8 · 7,5 | −1,37 |

**Veredicto: no pasa en la elección de umbrales.** Ninguna variante gana a A0 en las dos quincenas (B4 gana en el total, pero
pierde más en la 1.ª). Por la regla, la mejor (B4) se probará igualmente una vez con octubre-noviembre cuando estén los datos,
pero se espera que no pase.

**Por qué (la revelación importante):**
1. **La v13 no pierde por desplomes rápidos.** El peligro al entrar es el mismo en sus golpes (mediana 0,016) que en el resto
   (0,018). Ya entra en momentos tranquilos porque ensancha el spread con la volatilidad.
2. **Los momentos algo peligrosos son los que le dan de comer**: bloquearlos o bajar el tamaño allí resta ganancias.
3. **Toda la pérdida de A0 en septiembre está en 14 operaciones por fase que cierran por tiempo a las 4 h:** −21,05 $, frente a
   +17,00 $ de las 502 que cierran con su orden normal (y +0,25 $ las de empate; −4,31 $ los 1,25 stops). De 44 golpes, 39 son
   por tiempo. **El problema es la deriva lenta en contra durante horas**, no el golpe de minutos.
4. Alargar a 24 h con stop al 30 % (B3) hace las pérdidas más grandes, no más pequeñas.

**Cuatro preguntas:** (1) ¿otra estrategia? El detector de peligro de 10 min no sirve a la v13, pero puede servir a quien entra
en momentos agitados (sucesos). (2) ¿Dato o señal? Señal de nerviosismo; la v13 ya la usa a su manera. (3) ¿Poco en euros? Es
poco de verdad para la v13. (4) Lo siguiente: un detector de **deriva lenta** (fase C, `mm-salida-deriva`), que es la salida
dinámica del usuario dirigida al problema real.

## 113. Detector de deriva lenta, fase C-A: ¿se ve hacia dónde irá la próxima hora? (26-12-2026) — `research/mm_dinamica/fase_c.py`

Regla fijada antes (`mm-salida-deriva`, commit 5e27c5f). Mismas muestras y variables que §111; etiqueta: el medio a 1 h se mueve
≥ 1,5 % en contra del lado (19,3 % de los casos en septiembre).

| Septiembre (validación) | Valor | Umbral de la regla |
|---|---|---|
| AUC | 0,631 | ≥ 0,60 ✔ |
| AUC sin dirección (solo nerviosismo) | 0,638 | — |
| Lado correcto cuando la deriva va a un solo lado (29.851 casos) | **52,3 %** | ≥ 55 % ✘ |

**Veredicto: no pasa; la fase C-B (simulador) no se hace.** Como en §111, las variables dicen **cuánto** se va a mover la moneda,
pero no **hacia dónde**. Para salir antes de una posición que va a derivar en contra hace falta la dirección, y con 30 variables a
seis escalas (incluido el carácter de cada moneda y el termómetro del mercado) se acierta como a cara o cruz.

**Lo que queda claro tras §111-§113:** las pérdidas de la v13 son 14 cierres por tiempo por fase en contra (§112), y ni la puerta, ni
el tamaño, ni salir por peligro, ni aguantar 24 h con stop al 30 %, ni prever la deriva lo arreglan con estos datos. Lo que se
puede medir es el **nerviosismo**, y la v13 ya lo usa al ensanchar el spread.

**Cuatro preguntas:** (1) ¿otra estrategia? Un predictor fiable de «cuánto se moverá» es justo lo que necesita una estrategia de
volatilidad (vender o comprar movimiento), no una de dirección: queda apuntado. (2) ¿Dato o señal? Puede haber dirección en datos
que hist3 no tiene: el libro en 5 niveles (se graba en vivo desde el 25-12) y el flujo por tamaño de operación. (3) ¿Poco en
euros? Sin dirección no hay euros que sacar de la salida. (4) Repetirlo con la grabadora propia (5 niveles) en marzo de 2027.

## 114. ¿Con qué comisión ganaría la v13? (26-12-2026) — `research/mm_dinamica/fase_b.py` con `MM_MAKER_FEE`

Idea `mm-comision-equilibrio` (medida, sin criterio de aprobado). A0 = v13 en el simulador, agosto y septiembre (hist3), 4 fases,
$ por fase; solo cambia la comisión maker (la taker sigue en 0,05 %).

| Comisión maker | $ total | agosto | septiembre | t por días |
|---|---|---|---|---|
| 0,02 % (la actual de OKX) | −5,06 | +3,13 | −8,20 | −0,44 |
| 0,01 % | +0,47 | +5,57 | −5,10 | +0,04 |
| 0 % | +5,32 | +7,65 | −2,33 | +0,43 |
| −0,005 % (reembolso) | +5,44 | +7,11 | −1,68 | +0,46 |

Desglose con la comisión actual: las 805 operaciones por fase que cierran con su orden suman **+32,27 $**; los 21,8 cierres por
tiempo, **−26,25 $**, y los 2,8 stops, **−11,56 $**. Con comisión 0 el lado bueno sube a +42,79 $, pero los cierres por tiempo
y los stops siguen igual (−37,7 $).

**Veredicto:** la comisión **no es la pieza que falta**. Bajarla a cero (o cobrar reembolso) mejora unos 10 $ en dos meses, pero
septiembre sigue en negativo y la t no se acerca a 2,6. Además, esos niveles de comisión piden volúmenes mensuales muy por
encima de los que mueve el laboratorio. El problema sigue siendo el mismo de §112: unos pocos cierres por tiempo y stops por
fase se comen el beneficio de cientos de operaciones buenas.

**Cuatro preguntas:** (1) ¿otra estrategia? Ninguna nueva. (2) ¿Dato o señal? Dato: el coste de comisiones es unos 5 $ al mes con
100 $. (3) ¿Poco en euros? Sí. (4) Si algún día el volumen da acceso a comisión 0, la v13 pasaría a rondar el empate, no a ganar.

## 115. Esperar o cortar: el tiempo máximo dentro de la v13 (26-12-2026) — `research/mm_dinamica/fase_b.py` (`MM_MAX_HOLD`, `MM_CUT`)

Regla fijada antes (`mm-esperar-empate` y `mm-cortar-pronto`, commit 4137b6a). A0 = v13 en el simulador, agosto-septiembre
(hist3), 4 fases, $ por fase; solo cambia la salida.

| Salida | $ total | agosto | septiembre | golpes (ago · sep) | t por días |
|---|---|---|---|---|---|
| **H24: máximo 24 h** (esperar) | **+5,27** | +6,92 | −1,65 | 2,8 · 4,0 | +0,43 |
| H8: máximo 8 h | −4,98 | +6,63 | −11,61 | 3,2 · 9,0 | −0,40 |
| A0: máximo 4 h (la v13) | −5,06 | +3,13 | −8,20 | 4,8 · 11,0 | −0,44 |
| H2: máximo 2 h | −6,98 | +0,81 | −7,78 | 6,8 · 13,5 | −0,60 |
| H1: máximo 1 h | −7,60 | +5,08 | −12,68 | 7,8 · 19,2 | −0,69 |
| K40: corte a 60 s si pierde ≥ 40 pb | −7,78 | +7,26 | −15,05 | 3,8 · 10,5 | −0,93 |
| K20: corte a 60 s si pierde ≥ 20 pb | −12,78 | +0,75 | −13,53 | 2,5 · 7,2 | −1,81 |

Desglose por fase: en A0 los cierres por tiempo son 21,8 (−26,25 $) y los stops 2,8 (−11,56 $). En H24 los cierres por tiempo
bajan a 1,8 (−4,20 $); los stops suben a 5,0 (−22,12 $). En K20, los 151,5 cortes suman −29,74 $: cortar pronto convierte en
pérdida muchas operaciones que se habrían recuperado.

**Veredicto:** H24 es la mejor y mejora a A0 en los dos meses (+3,8 $ en agosto y +6,6 $ en septiembre), pero no cumple los
criterios de §103: septiembre sigue en negativo y la t está lejos de 2,6. Por la regla, H24 se prueba una sola vez en
octubre-noviembre cuando estén los datos.

**Lo que dice:** la idea del usuario de **esperar a que se recupere** va en la buena dirección: cortar antes (H1, H2, K20, K40) es
peor en todo, y esperar más reduce los golpes. El precio de esperar son stops más grandes (el 10 % se alcanza más veces). La
pieza que queda es esa: qué hacer con las pocas que no vuelven.

**Cuatro preguntas:** (1) ¿otra estrategia? Ninguna nueva. (2) ¿Dato o señal? Señal en la misma dirección que la medida rápida de
los stops reales (`research/mm_stops_recuperan.py`, 26-12: 41 de 61 vuelven en 7 días). (3) ¿Poco en euros? Unos +5 $ por fase en dos meses con 100 $. (4)
Probar fuera de muestra (octubre-noviembre) y, si aguanta, una versión nueva en papel con máximo de 24 h.

## 116. Esperar 24 h con un stop más lejano (26-12-2026) — ampliación de `mm-esperar-empate` fijada antes (commit 6964795)

Misma prueba que §115 (A0 = v13, simulador, agosto-septiembre, 4 fases, $ por fase), con máximo de 24 h y el stop en otro sitio.

| Salida | $ total | agosto | septiembre | golpes (ago · sep) | t por días | $ por fase (0 · 15 · 30 · 45 s) |
|---|---|---|---|---|---|---|
| **S20: 24 h, stop 20 %** | **+25,20** | **+14,33** | **+10,87** | 1,8 · 1,2 | **+3,06** | 24,8 · 18,3 · 26,2 · 31,4 |
| S30: 24 h, stop 30 % | +25,20 | +14,33 | +10,87 | 1,8 · 1,2 | +3,06 | igual que S20 |
| S15: 24 h, stop 15 % | +11,04 | +14,32 | −3,28 | 1,8 · 2,2 | +0,73 | |
| H72: 3 días, stop 10 % | +6,84 | +7,14 | −0,29 | 2,0 · 3,8 | +0,62 | 20,7 · −8,2 · 5,6 · 9,3 |
| H24: 24 h, stop 10 % (§115) | +5,27 | +6,92 | −1,65 | 2,8 · 4,0 | +0,43 | |
| S5: 24 h, stop 5 % | −7,74 | +11,33 | −19,07 | 3,5 · 17,2 | −0,64 | |
| A0 = v13 (4 h, stop 10 %) | −5,06 | +3,13 | −8,20 | 4,8 · 11,0 | −0,44 | |

En S20, por fase: 707 cierres con su orden (+31,21 $), 88,8 de empate (+0,49 $) y 3,0 cierres por tiempo a las 24 h (−6,50 $);
**ningún stop**. La peor operación fue de −14,6 %: por eso S20 y S30 dan lo mismo. Duración mediana: 2 minutos.

**Veredicto (dentro de muestra):** S20 cumple los cinco criterios de §103 en agosto-septiembre: los dos meses en positivo, t ≥ 2,6,
≥ 300 operaciones y más $ que A0 en los dos meses y, con comisiones ×1,5, +0,076 % y +0,078 % por operación. **No vale nada hasta que pase la prueba
única de octubre-noviembre**: se ha elegido entre 12 salidas con los mismos datos.

**Por qué puede ser real:** las posiciones de la v13 que caen un 10-15 % suelen volver en horas. El stop al 10 % las cerraba justo
antes, y el máximo de 4 h, demasiado pronto. Coincide con la medida de los stops reales de diciembre
(`research/mm_stops_recuperan.py`: 41 de 61 vuelven al precio de entrada en 7 días) y con la idea del usuario.

**El riesgo que no se ve aquí:** en agosto-septiembre no hubo desplomes extremos, y en diciembre sí (JELLYJELLY −107 %, O −88 %).
Con stop al 20 %, esos se cortan en −20 %: con unos 30 $ por posición son unos −6 $ cada uno. Hay que medirlo con octubre-noviembre
y con la grabadora de diciembre.

**Cuatro preguntas:** (1) ¿otra estrategia? La misma salida puede probarse en las demás versiones de microtransacciones. (2) ¿Dato o
señal? Pendiente de la prueba fuera de muestra. (3) ¿Poco en euros? +25 $ en dos meses con 100 $, si aguanta. (4) Comprobar en
octubre-noviembre (hist4) y en diciembre (grabadora propia, con los desplomes reales).

## 117. S20 con la grabadora de diciembre: la prueba de riesgo (26-12-2026) — `research/mm_dinamica/diciembre.py`

Regla fijada antes (commit bd24169). Grabadora propia del 14 al 22-12 (30 perpetuos de OKX, con los días de los desplomes de
JELLYJELLY y O), simulador en modo agregado como §97 (volumen mínimo 0, escáner cada segundo), una sola pasada.

| | A0 = v13 | S20 (24 h, stop 20 %) |
|---|---|---|
| Operaciones | 467 | 309 |
| $ | **−10,99** | **−2,07** |
| Cierres con su orden | 435 · +15,29 $ | 292 · +9,76 $ |
| Cierres por tiempo | 6 · −8,85 $ | 2 · −2,23 $ |
| Stops | 3 · −17,50 $ | 1 · −9,64 $ |
| Peor operación | −10,2 % (MRNA, stop) | −20,4 % (XDP, stop a las 8,2 h) |
| Caída máxima de la cuenta | 16,1 % | 11,3 % |

**Veredicto: pasa** (S20 pierde menos que A0 y su peor operación no pasa de −21 %). En nueve días de diciembre, que fueron malos
para las microtransacciones, esperar con el stop al 20 % recorta la pérdida a una quinta parte. No gana: con 9 días no se puede
hablar de rentabilidad, solo de riesgo. El stop al 20 % sí salta una vez (XDP), así que la cola existe y cuesta lo esperado (unos
10 $ con el tamaño de la v13).

**Cuatro preguntas:** (1) ¿otra estrategia? La misma salida para las demás versiones de microtransacciones. (2) ¿Dato o señal?
Va en la misma dirección en agosto, septiembre y diciembre. (3) ¿Poco en euros? Diferencia de +9 $ en 9 días con 100 $. (4) Falta la
prueba única de octubre-noviembre (hist4).

## 118. Fondos de Hyperliquid: ser socio de la casa o seguir a quien gana (26-12-2026) — `research/fondos_hl.py`

Territorio nuevo. Reglas fijadas antes de calcular ningún rendimiento (`ideas.json`, commit 8c045c8). Un fondo («vault») es una cuenta pública de Hyperliquid
en la que cualquiera deposita USDC y comparte lo que gana o pierde. La API da la historia de todos, también de los cerrados.

**A. `hlp-deposito`: el fondo de la casa (HLP).** Hace de creador de mercado, se queda con las liquidaciones y cobra parte de las comisiones. No cobra
comisión y el depósito se bloquea 4 días. Un dato cada 14 días.

| | Anual | t del exceso sobre el 4 % | Peor tramo | Sin el 5 % de mejores tramos | Correlación con BTC |
|---|---|---|---|---|---|
| Últimos 24 meses (55 tramos) | **+13,5 %** | **1,65** | −0,91 % | +4,5 % | −0,09 |
| Primer año (28) | +17,0 % | 1,39 | −0,91 % | +5,9 % | +0,08 |
| Segundo año (27) | +10,0 % | 0,87 | −0,53 % | +2,0 % | −0,30 |

**NO PASA**, por una sola condición: t 1,65 (se pedía 2,3). Las otras se cumplen (≥ 6 % cada año, caída máxima 0,9 %).
- **Dos quincenas lo son casi todo:** la del 10-2025 (+8,8 %) y la de finales de 01-2026 (+6,7 %) suman 60 de los 92 M$ ganados en dos años. Sin ellas,
  +5,5 % anual en total y **+3,2 % en el último año**: menos que el 4 % de Simple Earn en OKX y casi lo mismo que prestar USDC en Hyperliquid (2,9 % hoy).
- **No es un colchón para los desplomes** (mirado después): en las dos quincenas con los peores días de BTC (−14 %) ganó un 0,06 % y un 0,15 %.
- El saldo ha bajado de 604 M$ (09-2025) a 139 M$.

**B. `fondos-hl-seguir`: depositar cada mes en los 10 fondos con mejor historial.** De 9.482 fondos (6.472 cerrados), 152 cumplieron el filtro algún mes
(≥ 20.000 $ ganados, ≥ 90 días, ≥ 50.000 $ de saldo). 29 meses, 275 depósitos, descontando el 10 % que cobra el gestor.

| Media al mes, neta | Los 10 mejores (t del exceso) | Todos los elegibles |
|---|---|---|
| Todo (29 meses) | **−1,03 %** (−0,87) | −1,27 % |
| Hasta 08-2025 (14) | +2,78 % (1,14) | +1,34 % |
| Desde 09-2025 (15) | **−4,58 %** (−2,67) | −3,70 % |
| Últimos 12 | −4,96 % (−2,38) | −2,30 % |

**NO PASA** ninguna condición salvo la primera mitad. Caída máxima, −52,5 %; alfa frente a BTC, −1,79 % al mes (t −1,5).
- **El historial no dice nada del futuro:** ordenar los fondos por lo bien que iban y ver cómo quedan un mes después da una correlación de +0,004 (t 0,1).
- **La misma cola de siempre:** 10 de los 275 depósitos perdieron más de la mitad en un mes, y uno lo perdió todo. Recortando cada caso a ±50 %, la media sigue en −1,1 %.
- Los fondos van largos de media (beta con BTC +0,38, t 4,4): lo ganado hasta 08-2025 fue en parte un mercado que subía.

**Comprobación:** con datos inventados, el mismo programa encuentra a los buenos cuando los hay (diferencia +0,95 % al mes, t 4,2) y cuenta como −100 % los que quiebran.

**Límites.** A favor de las ideas: se supone que todos los fondos aceptan depósitos (muchos no) y que se retira sin deslizamiento. En contra: ninguno claro. Hay un
dato cada 7-14 días, así que no se ven las caídas entre medias, y el rendimiento de un tramo con muchas entradas es aproximado. El riesgo de que falle la
plataforma no sale en ninguna cifra.

Cuatro preguntas: en `ideas.json`.

## 119. Resultados trimestrales en empresas que §106 no miró (26-12-2026) — `research/resultados_empresas.py` con `EMPRESAS=nuevas`

Regla fijada el 25-12, antes de bajar ningún dato de estas empresas (`resultados-empresas-nuevas`). 43 empresas de EE. UU. con perpetuo en Hyperliquid que
no estaban en §106; mismas fechas de la SEC, mismos costes (0,30 %) y mismo control. Mitades partidas por la mediana de fechas (28-07-2021).

| Media por operación | Casos | Neto ×1 (t) | 1.ª mitad ×1 / ×2 | 2.ª mitad ×1 / ×2 | Desde 2024 | Sin el 1 % mejor | Sobre control (t) |
|---|---|---|---|---|---|---|---|
| **A previa**: largo 5 sesiones antes | 1.606 | +0,45 % (1,24) | +0,23 / −0,07 % | +0,67 / +0,37 % | +1,58 % | −0,11 % | +0,34 % (0,93) |
| **C deriva**: seguir una reacción ≥ 5 %, 20 sesiones | 887 | −0,25 % (−0,39) | +0,52 / +0,22 % | −0,80 / −1,10 % | −0,03 % | −0,93 % | −0,18 % (−0,28) |

**NO PASA ninguna** (se pedía t ≥ 2,3 y todas las columnas en positivo). Lo que asomaba en §106 no se repite en empresas nuevas.

- **A la decide un solo caso:** BIRD en abril de 2026 subió un 332 % frente a la bolsa en esos cinco días. Las 16 mejores de 1.606 suman más que toda la ganancia.
- **C pierde por los cortos:** −3,85 % de media (428 casos). Seis de ellos perdieron más de un 80 % (MRNA en julio de 2026, −149 %; GME en 2020, −114 %).
  La mediana es buena (+0,9 %) y la media no: la misma cola de los cortos en cripto (§83, §100 y §102), ahora en acciones.
- Los largos tras una buena reacción dan +3,12 % (459 casos, t 3,3), pero sobre el control quedan +1,59 % (t 1,7). Es un trozo visto después: no cuenta.

**Límites.** A favor de las ideas: son empresas elegidas por ser famosas hoy y no se cuenta el funding. En contra: ninguno claro. Los símbolos
extranjeros (sin 8-K) y las empresas sin cotizar quedan fuera.

Cuatro preguntas: en `ideas.json`. El territorio de los resultados trimestrales queda cerrado como apuesta de dirección.

## 120. Volatilidad de 5 min fuera de muestra (26-12-2026) — `mm-vol300-fuera`, `research/mm_replay/sim_spread.py`

Regla fijada antes (commit 133c90d). D3 y D4 de §110 contra A0, una sola vez con octubre-noviembre (hist4: 542 monedas, 17.451
días de libro), criterios de §103.

| Política | octubre $ (media) | noviembre $ (media) | t por días | ops por fase | criterios |
|---|---|---|---|---|---|
| A0 = v13 | +5,48 (+0,119 %) | +18,09 (+0,097 %) | 2,18 | 747 | t ✘ |
| D3 (k = 4, σ 300 s) | +5,06 (+0,296 %) | +4,31 (+0,077 %) | 1,39 | 185 | t ✘, ≥ 300 ✘, $ > A0 ✘ |
| D4 (k = 2, σ 300 s) | +7,25 (+0,180 %) | +25,28 (+0,114 %) | **2,54** | 595 | **t ✘ (por 0,06)** |

**Veredicto: no pasa ninguna.** D4 mejora a A0 en los dos meses y con comisiones ×1,5, pero se queda en t 2,54, por debajo de 2,6.
La σ de 300 s queda como variable del cerebro, como decía la regla. **Dato importante:** en octubre-noviembre la propia v13 gana
(+23,6 $ por fase en dos meses, t 2,18), igual que en §104. Septiembre y diciembre fueron los meses malos.

## 121. S20 (24 h, stop 20 %) fuera de muestra: octubre-noviembre (26-12-2026) — `research/mm_dinamica/fase_b.py`

Regla fijada antes (`mm-esperar-empate`, commits 4137b6a y 6964795): S20 y H24 contra A0, una sola vez con octubre-noviembre
(hist4), con los criterios de §103 (`sim_ampliar.evaluate`).

| Salida | octubre $ (media) | noviembre $ (media) | total $ | t por días | ops por fase | criterios |
|---|---|---|---|---|---|---|
| A0 = v13 | **+5,48** (+0,119 %) | +18,09 (+0,097 %) | +23,57 | 2,18 | 747 | — |
| **S20** | +3,45 (+0,115 %) | **+24,61** (+0,153 %) | **+28,05** | **5,13** | 690 | 1 ✔ 2 ✔ 3 ✔ 4 ✔ **5 ✘** |
| H24 | +3,41 (+0,114 %) | +21,58 (+0,109 %) | +24,99 | 2,13 | 691 | 3 ✘ 5 ✘ |

En S20, por fase: 633,8 cierres con su orden (+36,40 $), 3,2 por tiempo a las 24 h (−7,42 $) y 0,2 stops (−1,18 $); peor operación
−8,9 %; las 4 fases entre +24,3 y +33,3 $. Con comisiones ×1,5: +0,095 % y +0,133 %. Sin AKE (la moneda que más opera) cumple lo
mismo.

**Veredicto por la regla: no pasa.** Falla un criterio, el 5 (más $ que A0 en cada mes): en octubre gana 2,03 $ menos, porque
al aguantar más tiempo hace menos operaciones (198 frente a 222 por fase). Cumple los otros cuatro con holgura (t 5,13).

**Resumen de S20 en los cuatro periodos (A0 → S20):** agosto +3,13 → +14,33 $ · septiembre −8,20 → +10,87 $ · octubre +5,48 → +3,45 $ ·
noviembre +18,09 → +24,61 $ · diciembre (grabadora, 9 días) −10,99 → −2,07 $. Gana a A0 en cuatro de cinco tramos, y en el que
pierde (octubre) lo hace por 2 $ y sigue en positivo. En ningún periodo ha empeorado la cola.

**Cuatro preguntas:** (1) ¿otra estrategia? Probar la misma salida en las otras versiones. (2) ¿Dato o señal? Señal consistente en
cinco tramos, aunque no cumple la regla al pie de la letra. (3) ¿Poco en euros? +4,5 $ por fase en dos meses frente a A0 fuera de
muestra; +28 $ en total. (4) Una versión en papel daría la prueba en vivo; decisión del usuario, porque la regla no la aprueba.

## 122. ¿Hay dirección mirando segundo a segundo? (26-12-2026) — `research/mm_dinamica/direccion_horizonte.py`

Pregunta del usuario: «puede que haya que mirarlo a cada segundo». Mismas muestras y variables que §111 (agosto para entrenar,
septiembre para medir). Para cada horizonte, entre los momentos en que el medio se mueve al menos el umbral, ¿se acierta el signo?

| Horizonte (umbral) | casos en septiembre | modelo (30 variables) | solo el desequilibrio del mejor nivel | solo el flujo de 10 s | seguir el último minuto |
|---|---|---|---|---|---|
| 10 s (≥ 0,10 %) | 18.189 | **55,0 %** | **55,3 %** | 51,7 % | 49,1 % |
| 30 s (≥ 0,15 %) | 23.045 | 53,7 % | 53,6 % | 51,0 % | 48,4 % |
| 60 s (≥ 0,20 %) | 26.246 | 53,5 % | 53,2 % | 50,6 % | 48,1 % |
| 5 min (≥ 0,5 %) | 26.024 | 51,3 % | 52,0 % | 50,3 % | 48,2 % |
| 10 min (≥ 0,8 %) | 22.633 | 51,6 % | 51,4 % | 50,3 % | 48,6 % |

**Lo que dice:**
1. **El usuario tenía parte de razón:** hay dirección en los segundos (55 % a 10 s) y se apaga con el horizonte (51-52 % a 5-10 min).
   Corrige §111: allí solo se miró a 10 min.
2. **Casi toda viene del libro** (desequilibrio del mejor nivel); el modelo con 30 variables no añade nada. Con el libro en 5
   niveles (§104 ya lo señalaba) debería haber más.
3. **A corto plazo el precio tiende a darse la vuelta**: seguir el último minuto acierta menos del 50 %.
4. **Por qué no salva a la v13/v14:** la pérdida está en las posiciones que se quedan horas (§112). A esa distancia la señal ya no
   existe. En §98, cotizar de un solo lado con el mejor nivel del libro empeoró la v10. Y como estrategia propia, un 55 % sobre
   movimientos del 0,1 % no paga una comisión taker del 0,05 % por lado.

**Cuatro preguntas:** (1) ¿otra estrategia? Sirve para **cuándo poner o quitar las órdenes** en los primeros segundos (llenados
tóxicos), no para cuándo salir. (2) ¿Dato o señal? Señal de libro, de segundos. (3) ¿Poco en euros? Con comisión maker y el libro en
5 niveles puede valer algo; hay que medirlo. (4) Repetir con el libro de 5 niveles de la grabadora (desde el 25-12) en cuanto haya
unas semanas: `mm-libro5-segundos`.

## 123. Salida dinámica encima de la v14: ¿se ve qué caídas vuelven? (26-12-2026) — `research/mm_dinamica/fase_d.py`

Idea `mm-v14-dinamica` (regla fijada antes de mirar, commit 525b07c). Pregunta: cuando una operación va perdiendo, ¿se puede saber
con el estado de esa moneda si va a volver, para cortar solo las que no vuelven?

**Fase D-A (pasa).** 267.256 caídas de ≥ 3 % frente al máximo de 2 h (o subidas, en el lado corto), 255 monedas, agosto-septiembre.
«Vuelve» = recupera un 3 % antes de irse otro 17 % en 24 h.
- Vuelven el **66 %** (las dos direcciones igual). Confirma §115-§116: esperar suele salir bien.
- Modelo entrenado en agosto, medido en septiembre: **AUC 0,644**. En el 20 % con menos probabilidad, vuelven el **49,7 %**
  (16,5 puntos menos que la media). Pasa los dos umbrales (0,60 y 15 puntos).
- Lo que más pesa: el **rango de las últimas 24 h** (31 %) y el **carácter de la moneda** (sus golpes recientes, 12 %; su rebote,
  5 %). El termómetro del mercado, 11 %. La idea del usuario de que cada moneda tiene su forma de comportarse sí aporta aquí.

**Fase D-B (no pasa).** D1 = S20 (v14) + cortar a mercado si se pierde ≥ 3 % y la probabilidad de volver está por debajo del cuantil
u. Simulador en septiembre (mes de elegir u):

| Variante | total | mes 1 | mes 2 | t |
|---|---|---|---|---|
| S20 (= v14) | **+10,77 $** | +4,60 $ | +6,17 $ | 2,27 |
| D1, u = q10 | +7,89 $ | +4,59 $ | +3,30 $ | 1,43 |
| D1, u = q20 | +8,79 $ | +4,59 $ | +4,20 $ | 1,78 |
| D1, u = q30 | −2,78 $ | −3,29 $ | +0,51 $ | −0,37 |

Ninguna mejora a S20, así que por la regla no se prueba en octubre-noviembre.

**Por qué (revelación):** acertar «cuáles vuelven» no basta. Incluso en el peor 20 % vuelven la mitad, y cortar a −3 % convierte
cada una de esas en una pérdida segura, más la comisión taker. Para que cortar compense, la probabilidad de volver tendría que estar
muy por debajo del 50 %, y el modelo no llega ahí. El 20 % de stop casi nunca salta (§116), así que no hay mucha pérdida grande que
evitar: la pérdida de S20 ya es pequeña.

**Cuatro preguntas:** (1) ¿Otra estrategia? Sí: la probabilidad de volver puede servir **para entrar** (comprar caídas de monedas que
suelen volver, que es una estrategia de reversión distinta) o para **el tamaño** (menos capital en monedas con poca vuelta).
(2) ¿Dato o señal? El rango de 24 h y el carácter de la moneda son señal real (AUC 0,64 fuera de muestra). (3) ¿Poco en euros? La
diferencia es de 2-3 $ al mes. (4) ¿Cambia con el tiempo? Repetir cuando la v14 tenga operaciones reales (26-01) y con el libro de
5 niveles. Ideas nuevas: `reversion-caidas-vuelta` y `mm-tamano-vuelta`.

## 124. Comprar caídas que suelen volver (26-12-2026) — `research/mm_dinamica/rev_caidas.py`

Idea `reversion-caidas-vuelta` (regla fijada antes de mirar, commit 3c07c03), salida de §123. Caídas de ≥ 3 % frente al
máximo de 2 h (espejo en corto). Entrada a mercado, objetivo +3 % con orden límite, stop −17 %, máximo 24 h. Una abierta por moneda.
Filtro: probabilidad de volver del modelo de §123, entrenado solo con agosto. Septiembre (mes para elegir el umbral):

| Filtro | operaciones | media por operación | mes 1 / mes 2 | t por días | objetivo / stop / tiempo |
|---|---|---|---|---|---|
| sin filtro | 7.780 | −0,231 % | −0,165 / −0,284 | −1,60 | 60 / 5 / 35 % |
| ≥ cuantil 50 | 4.110 | −0,158 % | −0,285 / −0,069 | −1,04 | 72 / 8 / 20 % |
| ≥ cuantil 70 | 2.934 | −0,135 % | −0,071 / −0,183 | −0,77 | 76 / 10 / 13 % |
| ≥ cuantil 90 | 1.539 | −0,098 % | −0,051 / −0,135 | −0,47 | 82 / 13 / 5 % |

**No pasa:** todas pierden ya en el mes de elegir, incluso con las comisiones normales. Por la regla, no hay prueba en
octubre-noviembre.

**Por qué (revelación):** el filtro funciona (cuanto más exigente, más llegan al objetivo: del 60 % al 82 %), pero **sube también
el stop** (del 5 % al 13 %). Las que más vuelven son las que más se mueven, y cuando no vuelven, se van hasta el −17 %. Con un
objetivo de +3 % y un stop de −17 %, hace falta acertar más del 85 % para cubrir comisiones. Es la misma asimetría que en las
microtransacciones: muchas ganancias pequeñas y pocas pérdidas grandes.

**Cuatro preguntas:** (1) ¿Otra estrategia? La probabilidad de volver va mejor como **freno o tamaño** que como entrada
(`mm-tamano-vuelta` sigue pendiente). (2) ¿Dato o señal? La señal existe (82 % de objetivo en el 10 % mejor), pero no paga sola.
(3) ¿Poco en euros? Es negativo, no poco. (4) ¿Cambia con el tiempo? Con comisión maker en la entrada (orden límite en la caída)
cambiaría la cuenta en ~0,03 %, que no basta. No se prueba más con estos datos: mirar umbrales más altos ahora sería elegir a la
vista del resultado.

## 125. Prueba única de B4 en octubre-noviembre (26-12-2026) — `research/mm_dinamica/b4_oct_nov.txt`

La regla de `mm-salida-dinamica` (§112) pedía probar una vez la mejor variante de la fase B, aunque no pasó en septiembre. B4 = puerta
por peligro (q95), tamaño a la mitad desde q60, salida a mercado con peligro ≥ q98, stop al 30 % y máximo 24 h, más freno por
moneda. Mismos umbrales que en septiembre (valores absolutos), modelo de peligro reentrenado con agosto y septiembre, 200 monedas.

| Variante | total | octubre | noviembre |
|---|---|---|---|
| A0 (= v13) | +23,57 $ | +5,48 $ (222 ops) | +18,09 $ (524 ops) |
| S20 (= v14) | **+28,05 $** | +3,45 $ (198) | +24,61 $ (492) |
| B4 | +16,13 $ | +1,02 $ (176) | +15,11 $ (542) |

**No pasa:** B4 queda por debajo de A0 en los dos meses (falla el criterio 1 de §103), como se esperaba. Además, la salida por peligro
cerró 4 operaciones a mercado y el resultado empeoró. Es la misma revelación de §111-§113: el modelo ve cuánto se va a mover una
moneda, pero no hacia dónde, y salir por nerviosismo corta tanto las que iban a volver como las que no.

**Queda cerrada la fase B** de `mm-salida-dinamica`. Lo único que mejora a la v13 en los tres tramos de datos es aguantar más (S20,
la v14 en papel). Las señales de dirección que quedan por probar son de segundos y del libro en 5 niveles (§122,
`mm-libro5-segundos`, mediados de enero).

## 126. ¿Cambia el funding los resultados de la v14? (26-12-2026) — `research/mm_dinamica/funding_efecto.py`

A raíz del vigilante (a130): el simulador de las microtransacciones no cuenta el funding, y S20 (la v14) aguanta hasta 24 h. Funding
real de OKX (`research/mm_dinamica/funding_okx.py`, API pública) de las 55 monedas que operan A0 y S20 en octubre-noviembre (54 con
datos; SOPH sin historial, 5 operaciones por fase). A cada operación se le suma el funding de los cobros que caen dentro.

| Variante | sin funding | con funding | octubre | noviembre | operaciones de más de 4 h |
|---|---|---|---|---|---|
| A0 (= v13) | +23,57 $ | +23,47 $ | +5,48 → +5,42 | +18,09 → +18,05 | 15 por fase |
| S20 (= v14) | +28,05 $ | **+27,89 $** | +3,45 → +3,37 | +24,61 → +24,52 | 12 por fase |

**Resultado: el funding es despreciable** (−0,10 $ y −0,16 $ en dos meses; la peor operación, −0,11 $). La razón: casi todas las
operaciones de S20 duran minutos, y solo ~12 por fase pasan de 4 h. Las conclusiones de §116-§121 no cambian. La v14 en vivo paga el
funding real (`FundingSettler`), así que su revisión del 26-01 lo incluye igualmente.

**Queda pendiente:** la v13 de Hyperliquid sí que no simula funding en vivo, y allí se cobra cada hora (en INIT llegó a −0,5 % por
hora). Hay que añadírselo para que sus resultados sean fiables.

## 127. Flujos obligados de calendario en la bolsa: reequilibrio de fin de mes y vencimientos (26-12-2026, tarde) — `research/flujos_obligados.py`

Territorio nuevo. Reglas fijadas antes de bajar datos (`ideas.json`, commit 30394d0). Los fondos de reparto fijo (60 % bolsa, 40 % bonos) tienen que
vender bolsa a fin de mes si ha ganado a los bonos, y comprarla si ha perdido (Harvey, Mazzoleni y Melone, 2025). x = bolsa menos TLT desde el fin del
mes anterior hasta seis sesiones antes del final; solo meses con |x| ≥ 2 puntos. Agosto de 2002 a noviembre de 2026, con dividendos. Coste 0,15 % ida y vuelta.

- **A (`reequilibrio-previa`):** contra x, del cierre de −5 al de −1 (último día del mes).
- **B (`reequilibrio-vuelta`):** a favor de x, del cierre de −1 al del tercer día hábil siguiente.
- **C (`semana-vencimiento`):** largo la semana del tercer viernes.

| | n | Neto | t | 2002-06/2014 | 07/2014-2026 | Desde 2020 | Sin el 2 % mejor | Falla |
|---|---|---|---|---|---|---|---|---|
| A, SPY | 207 | **+0,49 %** | 2,95 | +0,55 % | +0,43 % | +0,42 % | +0,25 % | nada |
| A, QQQ | 218 | +0,36 % | **1,98** | +0,35 % | +0,37 % | +0,32 % | +0,16 % | t ≥ 2,4 |
| B, SPY | 207 | +0,14 % | 1,03 | +0,25 % | +0,04 % | +0,52 % | +0,02 % | coste ×2, t |
| B, QQQ | 218 | +0,17 % | 0,99 | +0,04 % | +0,29 % | +0,64 % | +0,01 % | coste ×2, t |
| C, SPY | 292 | −0,01 % | −0,07 | +0,12 % | −0,13 % | −0,46 % | −0,13 % | todo |
| C, QQQ | 292 | +0,05 % | 0,28 | +0,14 % | −0,04 % | −0,38 % | −0,10 % | todo |

**NO PASA ninguna.** A se queda a una condición: la regla pedía los dos índices, y en QQQ la t no llega. En su control (lo mismo diez sesiones antes)
el bruto es +0,23 / −0,07 % en SPY y +0,02 / −0,15 % en QQQ, frente a +0,70 / +0,58 % y +0,50 / +0,52 % de la idea.

**Visto después del resultado (no cuenta como prueba):**

| A, por lado | SPY | QQQ |
|---|---|---|
| Vender cuando la bolsa va ganando | −0,03 % (134, t −0,2) | −0,10 % (143, t −0,6) |
| **Comprar cuando va perdiendo** | **+1,45 %** (73, t 3,9) | **+1,23 %** (75, t 3,1) |
| … por mitades | +1,72 / +1,15 % | +1,12 / +1,36 % |
| … desde 2020 | +1,02 % (18) | +1,44 % (19) |
| … sin los 5 mejores | +0,86 % | +0,69 % |
| … aciertos y peor caso | 71 %, −4,1 % | 64 %, −5,8 % |
| Lo mismo a mitad de mes (11 fechas distintas) | de −0,52 a +0,71 % | de −0,44 a +1,08 % |

No es solo comprar tras una caída: hecho a mitad de mes rinde menos en las 11 fechas probadas, aunque en QQQ una se acerca (+1,08 %). Octubre y noviembre de
2008 (+15,2 y +13,1 %) son algo más de la cuarta parte de lo ganado en SPY. Son unas tres compras al año.

**Límites.** A favor: SPY y QQQ se mueven casi igual, así que son poco más de una prueba; el lado comprador se eligió a la vista del resultado; TLT solo existe
desde 2002. En contra: el coste es mayor que el de hoy en xyz:SP500 (spread < 0,1 pb). No se cuenta el funding.

**Siguiente:** `reequilibrio-comprar`, con la regla ya fijada, en 1986-2002, que nadie ha mirado aquí. Cuatro preguntas: en `ideas.json`.

## 128. Microtransacciones en monedas de tick grande (26-12-2026) — `research/mm_dinamica/tick_grande.py`

Idea `mm-tick-grande` (hipótesis 8 de la auditoría; regla fijada antes de mirar, commit b2f6d32): donde el salto mínimo de precio es
grande (≥ 10 pb), el spread queda ancho por obligación y quizá compense la selección adversa.

**No se puede probar en OKX: no hay monedas así.** En las operaciones de S20 (= v14), el tick mediano es de 1,1 pb y el máximo de 8,4 pb
(NES, UP, ARX, SHELL). En todo el historial de perpetuos de OKX de octubre-noviembre, **ninguna** moneda llega a 10 pb. OKX ajusta el
tick al precio. El grupo de tick grande tiene 0 operaciones, y la regla pedía ≥ 100: no pasa.

**Cuatro preguntas:** (1) ¿Otra estrategia u otro exchange? Sí: en los exchanges de Corea el tick en wones es muy grueso (un won en
monedas de 100-1.000 ₩ son 10-100 pb), y en el contado de algunos exchanges europeos también. Allí no se puede operar desde aquí, pero
es donde la idea tendría sentido. (2) ¿Dato o señal? El tick de Corea explica parte de por qué sus precios saltan a escalones.
(3) ¿Poco en euros? No aplica. (4) ¿Cambia con el tiempo? Si OKX o Hyperliquid cambian su política de ticks. Se queda «probada».

## 129. Operar la volatilidad prevista, a favor y en contra (26-12-2026) — `research/mm_dinamica/vol_prevista.py`

El modelo de §111 prevé bien **cuánto** se va a mover una moneda en 10 min (AUC 0,80), pero no hacia dónde. ¿Se puede ganar sin saber
la dirección? Aviso = probabilidad de golpe ≥ 0,375 (q95). Tras el aviso, se espera al primer movimiento de ±0,5 % en 600 s.

**`volatilidad-prevista` (a favor, regla fijada antes, commit 9cba31c):** entrar en la dirección del movimiento; objetivo +1,5 %,
stop −0,75 %, 600 s. Septiembre: 35.382 operaciones, **−0,214 %** por operación (×1,5: −0,260 %), t por días −9,53. Objetivo 9.754,
stop 22.448. **No pasa.**

**`volatilidad-contra` (en contra; vista en septiembre, así que solo cuenta octubre-noviembre):** objetivo +0,75 %, stop −1,5 %.

| Mes | operaciones | media | ×1,5 | t por días | objetivo / stop / tiempo |
|---|---|---|---|---|---|
| octubre | 32.089 | −0,281 % | −0,322 % | −5,76 | 18.644 / 11.569 / 1.876 |
| noviembre | 41.153 | −0,267 % | −0,308 % | −11,53 | 24.137 / 14.763 / 2.253 |

**No pasa.**

**Revelación:** tras un primer 0,5 %, el precio se da la vuelta más a menudo de lo que sigue (58 % de objetivos yendo en contra), pero
ni a favor ni en contra paga. Entrar a mercado en una moneda agitada cuesta el spread (ancho justo en ese momento) más dos comisiones
taker, alrededor de 0,2 % por operación. La ventaja de dirección que hay es de unas décimas y no lo cubre. Es la misma conclusión de
§122: la señal de los segundos solo puede servir a quien **no paga el spread**, es decir, a quien pone órdenes límite (las micro).

**Cuatro preguntas:** (1) ¿Otra estrategia? Sí, solo como freno o tamaño en las micro (ya probado como freno en §112, sin éxito) o en
un exchange con comisión 0 para quien toma. (2) ¿Dato o señal? Señal real de volatilidad (AUC 0,80) que no se monetiza tomando.
(3) ¿Poco en euros? Pérdida de verdad. (4) ¿Cambia con el tiempo? Con comisiones taker mucho más bajas; no se espera.

## 130. Tamaño según la probabilidad de vuelta, sobre la v14 (26-12-2026) — variante T1 de `research/mm_dinamica/fase_b.py`

Idea `mm-tamano-vuelta` (regla fijada antes de simular, commit f6b8844): en vez de cortar las caídas que no suelen volver (§123, que
empeoraba), **entrar con media posición** cuando el modelo de vuelta de §123 da una probabilidad baja en el lado más débil.

| | septiembre (elección del umbral) | octubre | noviembre | total oct-nov |
|---|---|---|---|---|
| S20 (= v14) | +10,77 $ | +3,45 $ | +24,61 $ | +28,05 $ |
| T1 q10 / q20 / q30 | +10,65 / **+11,64** / +11,24 $ | | | |
| T1 q20 (prueba única) | | +3,43 $ | +23,87 $ | **+27,30 $** |

**No pasa:** en octubre y noviembre queda por debajo de S20 en los dos meses (criterio 1). La mejora de septiembre (+0,87 $) era ruido
de la elección. Con esta, son cuatro las maneras de usar la probabilidad de vuelta que no mejoran la v14 (§123 corte, §124 comprar
caídas, §125 B4, y ahora tamaño).

**Revelación:** la probabilidad de vuelta, a nivel de moneda y hora, es real (AUC 0,64) pero **ya está dentro** de lo que hace la v14
al aguantar hasta 24 h: lo que el modelo sabe (que una caída suele volver) es justo lo que la espera ya aprovecha, y los casos en que
no vuelve son pocos y no se reconocen antes. La siguiente palanca no es «cuándo salir» sino **dónde y cuánto cotizar** (5 niveles del
libro, mediados de enero) y **qué monedas** (la lista corta de 6-8 que sostiene casi todo el resultado).

## 131. ¿De cuántas monedas sale lo que gana la v14? (26-12-2026, diagnóstico) — `research/mm_dinamica/concentracion.py`

No es una prueba: es una mirada a las operaciones simuladas de S20 (= v14) de §116 y §121 para entender la fiabilidad
(preferencia del usuario, 26-12). Salida completa en `research/mm_dinamica/concentracion_s20.txt`.

| tramo | total | sin la mejor moneda | sin las 3 mejores | la mejor |
|---|---|---|---|---|
| agosto-septiembre | +25,20 $ | +16,59 $ | +7,55 $ | UP, +8,60 $ (239 operaciones en 16 días) |
| octubre-noviembre | +28,05 $ | **+8,53 $** | **+2,73 $** | **AKE, +19,53 $ en un solo día** (124 operaciones, +0,30 % cada una, 6 s de espera mediana) |

**Lo que dice:**
1. **La ganancia está muy concentrada.** En octubre-noviembre, el 70 % sale de una moneda en un solo día. Sin ella, la v14 sigue
   ganando (+8,53 $), pero mucho menos y con menos fiabilidad. Por eso la t por días de octubre-noviembre es solo 1,36.
2. **Las monedas buenas cambian cada mes.** En noviembre, 19,28 de los 24,61 $ son de monedas que no se operaron en octubre. Una
   «memoria por moneda» (seguir con las que ganaron el mes anterior) no las habría encontrado: no se prueba.
3. **Los días buenos se parecen:** spread muy ancho, operaciones que se llenan en segundos (AKE 6 s, APR 5 s, frente a 50-260 s
   del resto) y casi ningún golpe. Es un día de frenesí (el estreno de una moneda o una noticia), no un goteo.
4. **Las pérdidas también se concentran:** BB −4,88 $ (espera mediana de 1 h, 27 % de golpes) y PURR −1,27 $.

**Consecuencias:**
- En la revisión de la v14 (26-01) se da el resultado **con y sin la moneda que más gana** (solo informa; la regla `mm-v14-papel`
  no cambia).
- Idea nueva `mm-dias-frenesi`: reconocer esos días en el momento (spread ancho y llenado en segundos en ambos lados) y operarlos más.
  Con 3-5 casos en cuatro meses es un indicio: necesita más días de historial antes de fijar una regla.

**Cuatro preguntas** (no se descarta nada, pero sí se apunta): (1) ¿Otra estrategia? Los días de frenesí pueden ser un suceso para la
familia de sucesos (estrenos de perpetuo, §83). (2) ¿Dato o señal? El tiempo hasta llenarse es una variable que el cerebro no tiene:
candidata para `features.py`. (3) ¿Poco en euros? Un día así son 20 $ con 100 $: con más capital, el libro de ese día limita.
(4) ¿Cambia con el tiempo? Depende de que sigan saliendo estrenos con frenesí; contarlos cada mes.

## 132. Tercera prueba de la v14 en el simulador: diciembre (1-25) — `mm-v14-diciembre`, regla fijada antes de bajar los datos (commit 302063e)

**Datos:** historial público de OKX del 1 al 25 de diciembre (velas, operaciones y libro de 7.072 monedas-día), el mismo
simulador y la misma S20 sin tocar nada. Salidas en `research/mm_dinamica/dic/`.

| variante | $ | t por días | días ganadores | peor día | caída máxima | peor operación | ops (4 fases) |
|---|---|---|---|---|---|---|---|
| **S20 (v14)** | **−5,31** | −0,47 | 74 % | −6,18 | −11,39 | −18,17 $ (−21,2 %) | 901 |
| A0 (v13), para comparar | −3,01 | −0,34 | 70 % | −4,20 | −8,93 | −9,89 $ (−10,3 %) | 1.109 |

**Veredicto: no pasa.** Falla 4 de las 5 condiciones: total < 0, t < 2, sin la mejor moneda −9,81 $, peor operación −21,2 %
(el límite era −21 %). Solo cumple el número de operaciones (225 por fase).

**Por qué:** las ganadoras pequeñas suman +24,31 $, pero 9 golpes por fase (pérdidas de más del 2 %) se llevan −29,62 $. Los
peores son NES (5-12, corto, stop al 20 % tras 15 h), RLS (9-12, largo, 24 h y −13,7 %), CYPH y CRML (23 y 24-12, cortos, stop al
20 %) y DGAI (23-12, largo, −11,2 % a las 24 h). Es lo mismo que veíamos en la v10: subidas bruscas que pillan al corto y caídas
que pillan al largo. **Aguantar hasta 24 h con el stop al 20 % hace los golpes más grandes cuando la moneda no vuelve.** En
diciembre la v13 (cierra antes) pierde menos que la v14.

**Las tres pruebas juntas:**

| tramo | S20 (v14) | A0 (v13) |
|---|---|---|
| agosto-septiembre | +25,20 $ | negativo |
| octubre-noviembre | +28,05 $ (70 % de AKE en un día) | +23,57 $ |
| diciembre 1-25 | **−5,31 $** | −3,01 $ |

La v14 gana en dos de tres tramos, pero lo que gana depende de unos pocos días de frenesí (§131). Cuando no los hay, como en
diciembre, los golpes se comen el goteo.

**Aviso sobre el simulador (24 y 25-12, los dos días que coinciden con la v13 real en papel):** el simulador da a la v13
**+3,72 $** y la real hizo **−7,99 $** (66 y 72 operaciones reales frente a 116 y 152 simuladas). Casi todo viene de CRML el 24-12:
la real tuvo un golpe de −8,32 $ (corto de unos 88 $, −9,4 %) y el simulado, de 8 $ (−0,81 $). Con dos días no se puede saber si
el simulador es optimista en general, pero **el tamaño de la posición acumulada en el golpe** es donde más se separa.

**Consecuencias:**
- La v14 sigue en papel hasta el 26-01, como dice su regla (`mm-v14-papel`). Esta prueba no la cambia, pero rebaja lo que se
  espera de ella. Para el dinero real hará falta que gane en papel **sin** un día de frenesí.
- La pieza que falta sigue siendo la misma: **evitar los golpes en la entrada**. La puntuación de peligro de la fase A (AUC 0,81)
  los ve venir, pero como puerta (B1-B4) no mejoró el total. La siguiente idea es medir el simulador contra la v13 real día a día
  (calibración, `mm-sim-calibrar`) antes de fiarse de más pruebas.

**Cuatro preguntas:** (1) ¿Otra estrategia? Los golpes de los cortos son subidas bruscas: lo mismo que busca la familia de sucesos
(§83, estrenos). (2) ¿Dato o señal? Falta calibrar el simulador. (3) ¿Poco en euros? No: aquí se pierde. (4) ¿Cambia con el
tiempo? Sí, mucho: depende de que haya días de frenesí.

## 133. ¿Qué tienen en común los golpes de la v14? Exploración y `mm-no-perseguir` (26-12-2026) — `research/mm_golpes/`

**Pregunta:** antes de que entremos, ¿hay algo en la moneda que avise de un golpe (operación < −2 %)? Las operaciones simuladas de S20
(v14) de los tres tramos: agosto-septiembre, octubre-noviembre y diciembre 1-25. Hay unos 30 golpes por fase en cuatro meses: con tan
pocos, cualquier filtro corre el riesgo de ajustarse al ruido. Por eso solo cuenta lo que se repite en los tres tramos.

**Lo que NO los separa** (tasa de golpes parecida en todos los grupos, o un orden distinto en cada tramo; `rasgos.py`):
- el rango de las velas de 30 min y de 4 h, el volumen de 24 h, la edad del perpetuo, la hora UTC, el día de la semana;
- los golpes previos de la misma moneda (memoria) y las operaciones de las 24 h anteriores;
- cuántas otras posiciones había abiertas hacia el mismo lado (diciembre: 0,17 con golpe frente a 0,22 sin él): los golpes van sueltos,
  no en racha de mercado;
- la puntuación de peligro de la fase A en la entrada (octubre-noviembre, con B4 y T1): hay golpes en los grupos de menos peligro;
- la rapidez de las vueltas anteriores de la misma moneda: va bien en octubre-noviembre y en diciembre, pero no en agosto-septiembre.

**`mm-no-perseguir` (regla fijada con diciembre antes de mirar los otros dos tramos, commit 15a8bd2): NO PASA.** En diciembre, entrar a
favor del movimiento de 24 h (lado × rendimiento de 24 h > +10 %) tenía 1,7 % de golpes y −10,4 $, frente a 0,3 % y +4,2 $ en contra. En los
otros tramos se da la vuelta (`contexto.py`, S20 vuelta a simular guardando el lado):

| tramo | quitadas | golpes | $ | resto | golpes | $ |
|---|---|---|---|---|---|---|
| agosto-septiembre | 202 | 0,00 % | +8,03 | 518 | 0,58 % | +11,83 |
| octubre-noviembre | 212 | 0,35 % | +12,45 | 474 | 0,58 % | +15,47 |

En las operaciones reales en papel (10.042 de todas las market_maker, 14-25 de diciembre) tampoco se ve la dirección: los dos extremos
pierden igual (> +10 %: 1,5 % de golpes; < −10 %: 1,6 %).

**Lo que sí se aprende de diciembre:**
- **Calibración:** en la v13 real, los golpes son las posiciones más grandes (73 $ de mediana frente a 19 $ de la operación típica). Cuando
  el escáner elige solo una o dos monedas, el tamaño «activo» mete casi todo el capital en una (`mm-tope-tamano`, en marcha).
- **Salida:** en diciembre, H24 (máximo 24 h, stop del 10 %) gana +1,44 $, frente a −5,31 $ de S20 (stop del 20 %). Con los tres tramos
  juntos, S20 sigue siendo la más fiable (`tres_tramos.py`):

| variante | $ | t por días | días ganadores | peor día | caída máxima | por tramo |
|---|---|---|---|---|---|---|
| S20 (v14) | +47,94 | **+1,92** | 89 % | −6,18 | −11,85 | +25,20 · +28,05 · −5,31 |
| H24 | +31,69 | +1,22 | 85 % | −6,65 | −9,90 | +5,27 · +24,99 · +1,44 |
| A0 (v13) | +15,49 | +0,61 | 78 % | −6,21 | −12,08 | −5,06 · +23,57 · −3,01 |

**Cuatro preguntas** (sobre `mm-no-perseguir`): (1) ¿Otra estrategia? No: ni para las microtransacciones ni al revés (seguir la
tendencia), porque el signo cambia de un tramo a otro. (2) ¿Dato o señal? El tamaño del movimiento de 24 h (sin dirección) se queda como
variable candidata del cerebro. (3) ¿Poco en euros? No aplica. (4) ¿Cambia con el tiempo? Se ha visto en un solo mes: era ruido.

## 134. Tope de tamaño por moneda (`mm-tope-tamano`) y stops por moneda (26-12-2026) — `fase_b.py` (MM_SIZING=cap), `research/mm_golpes/camino.py`

### Tope de tamaño: PASA (regla fijada antes de simular, commit 0f70dbc)

La v14 (S20) reparte el capital entre las monedas activas: si el escáner elige solo una, mete casi todo en ella (hasta 90 $ con
100 $). En la v13 real, los golpes son justo esas posiciones (§133). Variante CAP: lo mismo, pero con un tope de 1/3 del capital
por moneda (`sizing="cap"` del simulador). Los tres tramos, 4 fases, $ por fase (`research/mm_golpes/salidas/tope_tamano.txt`):

| variante | $ | t por días | días ganadores | peor día | caída máxima | por tramo |
|---|---|---|---|---|---|---|
| S20 (v14) | +47,94 | +1,92 | 89 % | −6,18 | −11,85 | +25,20 · +28,05 · −5,31 |
| **CAP** | +29,46 | **+2,06** | 88 % | **−4,54** | **−7,57** | +15,09 · +17,52 · −3,15 |

Por tramo, el peor día y la caída máxima de CAP frente a S20: agosto-septiembre −1,02 frente a −2,49 (los dos); octubre-noviembre
−2,68 frente a −4,61 (los dos); diciembre −4,54 frente a −6,18, y −7,51 frente a −11,39.

**Criterios:** (1) t de los tres juntos 2,06 > 1,92 ✔; (2) peor día y caída máxima mejores en los tres tramos ✔; (3) gana en 2 de 3 ✔.
**Pasa.** Gana un 39 % menos (los días de frenesí también tienen tope), pero es más fiable: es la preferencia del usuario. Propuesta:
**v15 = v14 con tope de 1/3 por moneda**, en papel (decide el usuario).

### Stops por moneda: no sirven (exploración sin volver a simular, `camino.py`)

Con el camino del precio minuto a minuto (velas de 1 min) de cada operación de S20, se prueba qué habría pasado con un stop más
cercano. Puede ser fijo, o depender de la propia moneda: k × su rango de 24 h, k × su rango de 4 h o k × su desviación de 1 min,
entre el 3 y el 20 %. **Todos empeoran a S20 en los tres tramos.** Por ejemplo, con el stop fijo al 10 %: −1,99 / +23,70 / −9,85 $, frente a
+19,86 / +27,91 / −5,31 $. Muchas operaciones que caen se recuperan; cortarlas antes convierte en pérdida lo que habría acabado bien.
Es lo mismo que en §115, pero ahora también para un stop que cambia con cada moneda.

**Los golpes, si se espera más:** de los 16 golpes de una fase (las tres juntas), esperando 7 días, 9 de 12 vuelven al precio de entrada,
con un final medio cercano a 0, pero por el camino llegan hasta −40 %. De ahí `mm-aparcar` (7 días, stop del 40 % y tope de 1/3), en marcha.

**Cuatro preguntas** (sobre los stops por moneda): (1) ¿Otra estrategia? Para las que buscan movimientos grandes, un stop por
volatilidad sí puede servir. (2) ¿Dato o señal? La recuperación de los golpes en 7 días es una señal: se mide con `mm-aparcar`. (3) ¿Poco
en euros? Empeora en todo. (4) ¿Cambia con el tiempo? Se repite en los tres tramos.

## 135. Aparcar el golpe (`mm-aparcar`): hasta 7 días, stop de catástrofe del 40 % y tope de 1/3 (26-12-2026) — `fase_b.py`

Regla fijada antes de simular (commit 27e9bd6). La idea sale de los mismos tres tramos (§134: los golpes de S20, esperando 7 días,
vuelven a la entrada 9 de 12 veces): **la simulación comprueba el mecanismo, no es la prueba de verdad**. Variante: S20 con
MM_MAX_HOLD = 7 días, MM_STOP_BP = 4000 y MM_SIZING = cap. Cuatro fases, $ por fase (`research/mm_golpes/salidas/aparcar.txt`).
**El capital final cuenta las posiciones abiertas al acabar el tramo**, valoradas a su precio (con salidas de 7 días importa:
en diciembre las operaciones cerradas dan +11,64 $ y el capital final, +4,25 $).

| variante | $ (cerradas) | t por días | días ganadores | peor día | caída máxima | capital final por tramo | suma |
|---|---|---|---|---|---|---|---|
| S20 (v14) | +47,94 | +1,92 | 89 % | −6,18 | −11,85 | +25,20 · +28,05 · −6,55 | +46,70 |
| CAP (v15) | +29,46 | +2,06 | 88 % | −4,54 | −7,57 | +15,09 · +17,52 · −4,38 | +28,23 |
| **APARCAR** | +49,23 | **+3,95** | **98 %** | **−2,54** | **−2,54** | **+18,26 · +17,70 · +4,25** | +40,21 |

Por tramo (operaciones cerradas): agosto-septiembre t 4,38 y peor día −0,21 $ (S20: 3,06 y −2,49); octubre-noviembre t 1,77 y
−2,52 $ (S20: 1,36 y −4,61); diciembre t 2,54 y −2,54 $ (S20: −0,47 y −6,18).

**Criterios:** (1) t de los tres juntos 3,95 > 1,92 ✔; (2) gana en los tres tramos, también con el capital final ✔; (3) caída máxima no
peor que S20 en ninguno ✔. **Pasa el control del mecanismo.** Es la primera variante de las microtransacciones que gana en los tres
tramos, diciembre incluido.

**Por qué funciona:** los golpes de las monedas pequeñas suelen ser movimientos bruscos que se deshacen en unos días. Cerrar a las 24 h,
o en el stop del 20 %, hace real una pérdida que en la mayoría de los casos habría desaparecido. El tope de 1/3 hace que esperar sea
soportable: el peor caso (−40 % de 30 $) son −12 $.

**Pegas (para no engañarnos):**
- La idea se sacó mirando estos tramos. La prueba de verdad es el mes siguiente (historial del 26-12 al 25-01) y el papel.
- La t por días cuenta las operaciones cerradas: los días con una posición aparcada perdiendo no restan hasta que se cierra. El
  capital final sí las cuenta, y por eso es la cifra justa: +40,21 $, algo menos que S20 (+46,70 $), pero sin tramos en negativo.
- Una operación puede perder hasta un −40 % (en agosto-septiembre la peor fue −18,6 %; en octubre-noviembre, −28,5 %).
- El simulador fue optimista el 24-25-12 (§132, `mm-sim-calibrar`).
- Con posiciones de varios días, el funding del perpetuo empieza a contar, y el simulador no lo cobra. Se medirá en papel (el ledger sí lo registra).

**Además:** la puerta del spread estable con tope (`mm-spread-estable` + cap) opera muy poco (70-90 operaciones por fase y tramo) y en
diciembre pierde (−3,72 $): no es la solución de los golpes (su prueba de verdad de enero sigue fijada).

**Propuesta:** v16 en papel = v15 (tope de 1/3) + aparcar (7 días, stop del 40 %). Decide el usuario.

**Sensibilidad (diciembre, el tramo difícil; solo informa):** el resultado no depende de un ajuste exacto. Con el capital final:
7 días y stop del 40 % +4,25 $ · 3 días +1,11 $ (t 1,77) · 14 días +4,25 $ (igual que 7: ninguna operación pasó de 7 días) · stop del 30 %
+4,71 $ (t 1,63; la peor operación, −30,8 %). En todos los casos gana; S20 pierde −6,55 $. Con la comisión maker del 0,03 % (×1,5): +2,19 $ (t 2,20).

## 136. El cerebro decide si una posición aparcada va a volver (`mm-cerebro-aparcado`, petición del usuario; 27-12-2026)

Regla fijada antes de mirar los episodios (commit 31bc0d0). Con las velas de 1 min de todas las monedas (≥ 5 M$ de volumen de 24 h)
se fabrican posiciones hipotéticas: un largo y un corto cada 60 min. Cuando pierden un 3, un 6 o un 10 %, se pregunta si es mejor
aguantar con las reglas de la v16 (hasta 7 días, stop del 40 %; si toca el precio de entrada, sale a 0) o salir ya. Salen 1,27 M de
episodios (`research/mm_golpes/episodios.py`). Un LightGBM con 12 variables del estado de la moneda (rendimientos de 5 min a 24 h, rango,
posición en el rango, volumen, hora, lado) se entrena con las entradas del 01-08 al 31-10 y se prueba una vez con las del 01-11 al 19-12
(`cerebro_aparcado.py`, salida en `research/mm_golpes/salidas/cerebro_aparcado.txt`).

**Paso 1: NO PASA.** Siguiendo al modelo (sale en el 43 % de los episodios), cada episodio pierde −0,188 % frente a aguantar siempre (t por días
−1,10): −0,092 % en noviembre y −0,310 % en diciembre. Además, el modelo se equivoca al revés: las posiciones de las que sale habrían ido
mejor aguantando (al 6 %, +0,58 % de media) que las que aguanta (−0,05 %). Con solo las velas, el cerebro no distingue qué caídas vuelven.

**Lo que dice sobre aparcar (importante para la v16):** en estos episodios generales, aguantar o salir da casi lo mismo:

| entradas | al perder 3 % | 6 % | 10 % | vuelven (al 6 %) | stop del 40 % (al 6 %) |
|---|---|---|---|---|---|
| agosto-septiembre | −0,45 % | −0,45 % | −0,47 % | 58 % | 5,9 % |
| octubre-noviembre | +0,10 % | +0,52 % | +1,11 % (t 2,63) | 61 % | 2,7 % |
| diciembre | +0,20 % (t 2,77) | +0,43 % (t 2,98) | +0,46 % (t 2,44) | 62 % | 4,4 % |

(aguantar − salir, por episodio). **No hay una ley general de que «las caídas vuelven»:** la mayoría vuelve, pero las que no vuelven pierden
mucho, y lo uno compensa lo otro. La ventaja de la v16 en el simulador (§135) tiene que venir de algo propio de nuestras operaciones (el
objetivo de salida está por encima de la entrada, y entramos en monedas con spread ancho), o de la suerte de pocos golpes. **El papel de la
v16 lo dirá; no conviene contar con ella antes del 27-01.** Lo bueno: en octubre-diciembre, aguantar sí sale algo mejor, de forma repetida.

**Cuatro preguntas:** (1) ¿Otra estrategia? Comprar tras una caída del 10 % y esperar a que vuelva NO es una estrategia: en general da
lo mismo que salir. (2) ¿Dato o señal? Las velas no bastan. El cerebro necesita lo que solo tiene la grabadora (libro de 5 niveles, flujo,
liquidaciones, funding) y nuestras propias operaciones: se reintenta con las posiciones aparcadas reales de la v16 y el libro grabado,
cuando haya ≥ 100 (`mm-cerebro-aparcado`, ~febrero). (3) ¿Poco en euros? No aplica. (4) ¿Cambia con el tiempo? Agosto-septiembre va al
revés que octubre-diciembre: depende del mercado.

## 137. Calibrar el simulador con el papel (`mm-sim-calibrar`, primera parte; 27-12-2026) — `research/mm_dinamica/calibrar.py`

**1. La v13 real frente al simulador (A0), 24-26 de diciembre** (historial de OKX del 26-12 ya publicado):

| día | real: ops · $ · golpes | simulador: ops · $ · golpes | la moneda que más se separa |
|---|---|---|---|
| 24-12 | 66 · −7,47 · 2 | 116 · +0,32 · 1,8 | CRML (+7,68 $ en el simulador) |
| 25-12 | 72 · −0,52 · 1 | 152 · +3,40 · 3,5 | UP (+5,80 $) |
| 26-12 | 0 | ~2 | (día tranquilo: casi nada cumple la regla) |

**2. El simulador cotiza unas 3 veces más tiempo.** Segundos con órdenes puestas (24-12 a 26-12): simulador ~4.000 (CRML 2.600, UP 1.100,
DGAI 300); v13 real 1.344 (CRML 1.093, UP 205, DGAI 0). La real pasa 8.472 s elegida pero frenada por «spread-vol» (spread < 12 pb + 2σ).

**3. Una causa medida: el libro del historial se ve más ancho que el de la grabadora en vivo.** Mismo día (22-12) y mismas monedas,
segundo a segundo. En XDP, la más operada: spread ≥ 12 pb el 40,1 % del tiempo en el historial frente al 32,8 % en vivo; la regla de la v13 se
cumple el 18,9 % frente al 14,9 %; y la σ de 1 s sale más alta en el historial (2,02 frente a 1,61 pb). En el resto de monedas, igual de
pequeña o nula. Esto explica una parte (~1,3 veces), no las 3 veces. El resto debe estar en el escáner (cada cuánto elige y con qué datos).

**Qué significa:** el simulador es optimista en cuánto opera. Si las operaciones de más son las peores, también lo es en el resultado. Todas
las comparaciones entre variantes (v14, v15, v16) usan el mismo simulador, así que el orden entre ellas puede valer aunque las cifras
absolutas no. La prueba que manda es el papel.

**Siguiente:** (a) con más días de grabadora (la copia de seguridad llega al 22-12), repetir la comparación con la v13 y la v14; (b) apuntar
en vivo los segundos «elegida», «frenada» y «cotizando» de cada moneda (ya existen como contadores) por día, para compararlos con el
simulador día a día.

## 138. Compradores obligados, segunda parte: fin de mes en 1986-2002 y ETF apalancados al cierre (27-12-2026) — `research/reequilibrio_comprar.py`, `research/etf_apalancados.py`

Reglas fijadas antes de bajar datos (`ideas.json`; la de fin de mes, el 26-12; las de los ETF, commit c26e68c). Coste 0,15 % ida y vuelta.

**1. `reequilibrio-comprar`: lo visto en §127, con datos no mirados.** Comprar en las últimas cuatro sesiones del mes si la bolsa va ≥ 2 puntos por
detrás de los bonos (VUSTX en lugar de TLT). Junio de 1986 a julio de 2002.

| | n | Neto | t | 1986-06/1994 | 07/1994-2002 | Sin el 5 % mejor | Bruto frente a control | Falla |
|---|---|---|---|---|---|---|---|---|
| S&P 500 | 46 | +0,50 % | 1,05 | +0,73 % | +0,30 % | −0,01 % | +0,65 / −0,04 % | t ≥ 1,7, sin 5 % |
| Nasdaq 100 | 58 | +0,15 % | 0,24 | +0,89 % | −0,59 % | −0,50 % | +0,30 / −0,04 % | mitades, sin 5 % |

**No pasa.** El signo es el esperado, pero lo explican pocos meses: octubre de 1987 (+10,4 y +16,7 %) y julio de 2002 (+8,5 y +7,4 %).

**2. ETF apalancados de una acción.** Un ETF ×2 tiene que comprar antes del cierre si su acción sube y vender si baja. Siete acciones (TSLA, NVDA,
COIN, AMD, MSTR, PLTR, SMCI), cada una desde que su ETF es grande, en días de |movimiento| ≥ 5 %. Varias el mismo día cuentan como un solo caso.

| | Casos / días | Bruto (t) | Neto (t) | Mitades, neto | Control, bruto |
|---|---|---|---|---|---|
| `etf-apalancados-cierre`: a favor, 15:30 → cierre | 784 / 409 | **+0,130 % (3,1)** | −0,020 % (−0,5) | +0,036 / −0,076 % | +0,029 % (una hora antes) |
| `etf-apalancados-noche`: en contra, cierre → apertura | 883 / 477 | +0,086 % (0,7) | −0,064 % (−0,5) | −0,289 / +0,161 % | −0,282 % (antes de los ETF) |

**No pasa ninguna.** En el cierre hay un empujón, pero no paga el coste supuesto.

**Visto después del resultado (no cuenta como prueba):**
- El empujón del cierre está en los días en que se mueve una sola de las siete: +0,215 % en bruto (212 días, t 3,3). Con varias a la vez, +0,039 % (197, t 0,7).
- Baja cada año: +0,19 % en 2024, +0,16 % en 2025 y +0,07 % en 2026. Contando cada caso por igual, sin agrupar por día, es solo +0,049 %.
- Frente a su control, la diferencia del cierre es +0,101 % (t 1,4): no se distingue bien de seguir el movimiento a otra hora.
- Antes de los ETF, un día de ≥ 5 % seguía por la noche en la misma dirección (0,28 %, t 2,9, 1.078 días). Desde entonces, no (diferencia 0,37 %, t 2,4).
  Puede ser por los ETF o por la época: esta prueba no lo separa.

**Límites.** A favor: las siete acciones se eligieron hoy, sabiendo cuáles acabaron teniendo ETF grandes; el precio de las 15:30 y el de apertura se suponen
alcanzables. En contra: el coste supuesto quizá es alto para Hyperliquid (foto de un domingo: spread de 0,3 a 1,5 pb, salvo SMCI con 33 pb; volumen
de casi 0 a 20 M$ al día). No se cuenta el funding.

**Siguiente:** `etf-apalancados-solitaria`, con regla fijada, en 16 acciones no miradas y con el spread medido con la bolsa abierta. Cuatro preguntas: en `ideas.json`.

## 139. Calibración, segunda parte: corrijo §137 (27-12-2026)

Con la copia de la grabadora del 24 al 26-12 (subida por el usuario), §137 tenía dos errores:

1. **Comparé ventanas distintas.** La v13 real empezó el 24-12 a las 11:35 UTC (despliegue) y el simulador, a las 00:00. Una parte de las
   operaciones «de más» del simulador eran de antes de que existiera la real.
2. **El libro del historial no es más ancho en esos días.** Segundo a segundo, en CRML, UP, DGAI, CYPH, GALA y CORE, el historial y la
   grabadora coinciden casi del todo (CRML 24-12: la regla se cumple 19.795 s en el historial y 19.711 s en vivo; UP 25-12: 7.489 frente a
   7.456). Lo de XDP (22-12) fue un caso suelto.

**En la misma ventana** (24-12 11:35 a 25-12 ~16:00):

| | operaciones | $ | golpes (< −2 %) | peor operación |
|---|---|---|---|---|
| v13 real (papel) | 138 | −7,99 | 3 | −8,32 |
| simulador, fase 0 | 219 | +7,57 | 4 | −1,48 |
| simulador, fase 15 | 219 | +6,30 | 5 | −1,25 |
| simulador, fase 30 | 212 | +4,22 | 5 | −1,91 |
| simulador, fase 45 | 250 | −2,14 | 5 | −9,44 |

(la «fase» es el segundo del minuto en que pasa el escáner).

**Qué significa, en llano:** los golpes llegan en el simulador igual que en la real, y en las mismas monedas. Lo que cambia es **el tamaño
con el que te pilla cada golpe**, y eso depende de detalles mínimos (en qué segundo pasa el escáner, cuánto se llenó la orden). La real cogió
el golpe de CRML con una orden de 88 $; tres fases del simulador lo cogieron con 3 a 8 $; la fase 45 lo cogió con más de 90 $ y acaba
parecida a la real. **El simulador no está sesgado hacia ganar: en dos días manda la suerte de un solo golpe.** Eso confirma por qué el tope de
tamaño (v15) y aparcar (v16) son el camino: quitan importancia a esa lotería. Queda 1,6 veces más operaciones en el simulador, en parte por
los 10 reinicios de la real; se vigila con más días.

Para comparar con el papel hay que mirar semanas y todas las fases, nunca un día suelto.

## 140. Tope de tamaño más pequeño en la v16 (`mm-tope-fino`, regla fijada en 4add67c; 27-12-2026) — NO PASA

La v16 con el tope de cada moneda en 1/6 del capital, en vez de 1/3 (media de las 4 fases):

| tramo | v16 (1/3): t · peor día · caída · capital final | 1/6: t · peor día · caída · capital final |
|---|---|---|
| agosto-septiembre | 4,32 · −0,21 · −0,21 · +18,26 | 4,06 · −0,39 · −0,39 · +11,15 |
| octubre-noviembre | 1,76 · −2,52 · −2,52 · +17,70 | 1,87 · −1,50 · −1,50 · +10,92 |
| diciembre 1-25 | 2,52 · −2,54 · −2,54 · +4,25 | 1,74 · −2,91 · −2,91 · +1,69 |

Gana un 40 % menos y **no es más fiable**: en diciembre y en agosto-septiembre el peor día empeora. Con lotes más pequeños se reparte el dinero
entre más monedas a la vez, así que entran más golpes, aunque cada uno pese menos. El 1/3 de la v15 y la v16 se queda como está.

## 141. Spread estable en los tres tramos (`mm-spread-estable`, control del mecanismo; 27-12-2026)

Solo comprueba que la puerta funciona (los tres tramos ya se habían mirado; la prueba de verdad es enero). Capital final, media de las 4 fases:

| | agosto-septiembre | octubre-noviembre | diciembre 1-25 | operaciones por fase y mes |
|---|---|---|---|---|
| S20 (v14) | +25,20 | +28,05 | −6,55 | ~400 |
| SE (spread estable) | +2,41 | +10,61 | −6,89 | ~35 |
| SE + tope | +1,70 | +5,69 | −3,72 | ~35 |
| **v16 (aparcar)** | **+18,26** | **+17,70** | **+4,25** | ~400 |

La puerta cumple lo que prometía (opera una décima parte y en agosto-noviembre no tiene días perdedores), pero **en diciembre pierde igual que
la v14** y su tasa de golpes no baja (1,4 % de las operaciones frente al 1,0 %). Es decir, esquivar los spreads que cambian no esquiva los
golpes de diciembre. La v16 es mejor en todo. La prueba de enero sigue fijada tal cual; no se prepara una versión en papel con esta puerta.

## 142. X-Perps de OKX Europe: revisión de los spreads (`mm-xperps`, regla del 18-12) y precio separado del global (27-12-2026)

**Revisión fijada** (`research/xperp_spreads.py`, 9 días completos, 18 a 26-12; salida en `research/salidas_xperps_2026-12-27.txt`):
**PASA.** Sirven 10 monedas (≥ 0,5 M$/día y spread ≥ 12 pb en ≥ 30 % de las fotos): BTW, HOME, ONDO, WLD, PIEVERSE, FET, VVV, O, ADA y ARB. El
spread de la X-Perp es de 1,5 a 28 veces el del perpetuo global de la misma moneda.

**Pero la versión en papel ya existe (v10_xp) y pierde:** −20 % en 8 días, sobre todo por HOME y BTW (investigador, 27-12). Un spread
ancho no basta: en una X-Perp el precio «de verdad» lo pone el perpetuo global, que se mueve antes.

**Exploración (75 operaciones de la v10_xp del 24 al 26-12 con el precio global grabado en el mismo segundo; mirado antes de fijar la regla):**

| precio de entrada frente al global | operaciones | golpes | neto medio | el global en 60 s |
|---|---|---|---|---|
| más de 20 pb en contra | 8 | 12 % | −0,26 % | +73,6 pb a favor |
| 0-20 pb en contra | 28 | 0 % | +0,05 % | +14,6 pb |
| 0-20 pb a favor | 33 | 0 % | +0,12 % | +10,7 pb |
| más de 20 pb a favor | 6 | 17 % | −1,70 % | −22,3 pb en contra |

Las entradas «gangas» (más de 20 pb mejor que el global) son las peores: si la X-Perp está muy por debajo del global, es que el global se va.
Son pocas, porque la grabadora solo tenía el global de 2 a 3 monedas por día. **Cambio en la grabadora (hoy, falta desplegar):** graba cada
segundo el perpetuo global de todas las X-Perps que mira la v10_xp. Regla de `mm-precio-separado` fijada en `ideas.json`.

**Cuatro preguntas (no se descarta nada):** las X-Perps sirven como gemelo regulado si el día de mañana hace falta (riesgo regulatorio,
ROADMAP); y su separación del global es un dato que puede servir de aviso también para los perpetuos globales.

## 143. ¿Se había ido ya Binance cuando nos llenaron en OKX? (`mm-binance-adelanta`, regla fijada en a82c44b; 27-12-2026) — NO PASA

Operaciones de la v14 simulada (S20, con lado) y operaciones públicas de los perpetuos de Binance (data.binance.vision, por segundo).
`gap` = lo que Binance se ha movido en contra de nuestro lado de t−11 a t−1, menos lo que se ha movido OKX (`research/mm_binance/adelanta.py`,
salida en `salidas/adelanta.txt`). «Marcada» = gap ≥ 10 pb.

| tramo | operaciones con Binance | marcadas: ops · neto medio · golpes | no marcadas: ops · neto medio · golpes |
|---|---|---|---|
| agosto-septiembre (exploración) | 1.196 | 106 · +0,203 % · 0 % | 1.090 · +0,064 % · 0,6 % |
| octubre-noviembre | 1.585 | 227 · +0,229 % · 0 % | 1.358 · +0,177 % · 0,4 % |
| diciembre | 1.100 | 124 · +0,170 % · 0 % | 976 · +0,021 % · 0,6 % |

**Sale al revés de lo esperado:** cuando Binance ya se había ido en contra, la operación sale *mejor*. Los golpes están donde Binance y OKX se
movían igual (gap cercano a 0): son movimientos de toda la moneda, no cotizaciones viejas.

**Dos cosas importantes que deja:**
1. **Más de la mitad de nuestras operaciones son en monedas que no tienen perpetuo en Binance** (diciembre: 622 de 900 por fase). Ahí no
   puede haber señal de Binance. Y en esas monedas no se ve un patrón estable: en agosto-septiembre ganan más que las de Binance y en
   octubre-diciembre, menos.
2. **El segundo es demasiado lento para ver el adelanto.** El estudio de Binance habla de adelantos de milisegundos. Con precios por segundo
   (los únicos que tenemos en el simulador, el papel y la grabadora), lo que vemos es otra cosa. Para medirlo de verdad haría falta grabar
   Binance y OKX en milisegundos en el VPS. **Y eso enlaza con la latencia (punto 2 de las mejoras):** si la pérdida está en los milisegundos,
   el simulador por segundo no la ve, y el dinero real sí. Es más urgente meter latencia en el simulador que grabar Binance por segundo.

**Cuatro preguntas:** (1) ¿Otra estrategia? Que la operación salga mejor cuando Binance se ha ido es una pista de que OKX **vuelve** hacia
el precio de antes, no hacia Binance; no se convierte en regla porque se vio mirando. (2) ¿Dato o señal? Binance sigue siendo útil, pero en
milisegundos y solo para las monedas que tiene. (3) ¿Poco en euros? No aplica. (4) ¿Cambia con el tiempo? Con grabación en milisegundos en
el VPS se podría repetir: queda apuntado.

## 144. La v16 con latencia (`mm-latencia`, regla fijada en dea9858; 27-12-2026) — SIGUE EN PIE

Simulador con latencia (`MM_LATENCY`, modo «tick»): una orden nueva vale a partir de *ahora + latencia*, y la que se retira o se mueve
sigue en el libro hasta *ahora + latencia*. Si en ese rato la llenan, no quedan más órdenes ese segundo. Es lo que pasa con dinero real
mientras la cancelación viaja al exchange. Media de las 4 fases:

| v16 | $ (cerradas) | t por días | peor día | caída | capital final: ago-sep · oct-nov · dic | llenados con la orden vieja (por fase y tramo) |
|---|---|---|---|---|---|---|
| sin latencia | +49,23 | 3,95 | −2,54 | −2,54 | +18,26 · +17,70 · +4,25 | — |
| **0,3 s** | +49,83 | **3,50** | −2,56 | −2,56 | **+17,33 · +21,27 · +0,07** | 25-52 |
| 1,0 s (informativo) | +42,36 | 3,58 | −2,89 | −2,89 | +15,80 · +18,06 · −3,15 | — |

**Pasa la regla:** con 0,3 s, el capital final es > 0 en los tres tramos y la t es ≥ 2. Las órdenes viejas se llenan pocas veces (una de
cada 30 operaciones, más o menos), y no destrozan el resultado. **Pero diciembre queda casi a cero** (+0,07 $), y con 1 s pasa a −3,15 $.
Lo que más pesa en diciembre son las posiciones aparcadas que siguen abiertas al acabar el mes.

**Qué significa:** la v16 no depende de cancelar al instante, que era el miedo. Con dinero real hará falta una latencia baja (VPS cerca
del exchange; medir el ping a OKX) y los meses malos quedarán en tablas, no en ganancia. La cifra realista es la de 0,3 s, no la de 0.
A partir de ahora las comparaciones de las micro se hacen con `MM_LATENCY=0.3`.

**Latencia real medida desde el VPS (27-12, usuario):** conexión 7 ms (el servidor de entrada de OKX está cerca), respuesta completa
0,29-0,33 s con una conexión nueva cada vez (incluye el saludo cifrado y viajar hasta el motor de OKX, que está en Asia). Con la conexión
abierta todo el rato, como haría el dinero real por WebSocket, una orden o una cancelación tardaría del orden de 0,1-0,15 s. **0,3 s es una
cifra prudente y 1 s es el peor caso**: la v16 con 0,3 s es la referencia buena.

## 145. Binance en milisegundos (`mm-ms-adelanto`, regla fijada en 6d0b1f3; 27-12-2026) — pasa en diciembre, no en octubre-noviembre

Petición del usuario («si hace falta, milisegundos»; «no me des un no por respuesta»). Operaciones de OKX (historial, en ms) y de Binance
(aggTrades, en ms). Para cada entrada de la v14 simulada: `mov` = lo que Binance se ha ido en contra de nuestro lado en los 500 ms anteriores
a que nos llenen, menos lo que se ha movido OKX (`research/mm_binance/ms_adelanto.py`, salida en `salidas/ms_adelanto.txt`).

| tramo | marcadas (mov ≥ 5 pb): ops · neto medio · golpes | resto: ops · neto medio · golpes |
|---|---|---|
| agosto-septiembre (exploración) | 224 · +0,101 % · 0,4 % | 962 · +0,070 % · 0,6 % |
| octubre-noviembre | 318 · +0,227 % · 0 % | 1.256 · +0,176 % · 0,5 % |
| **diciembre** | **223 · −0,211 % · 1,8 %** | **880 · +0,102 % · 0,2 %** |

**En diciembre aparece el mecanismo del estudio:** cuando Binance se ha movido en contra en el último medio segundo y OKX todavía no, la
entrada pierde de media (−0,21 %) y tiene 9 veces más golpes. Pasa igual con 200 ms y con 1 s. **En octubre-noviembre no:** allí esas entradas
salen bien. La regla pedía los dos meses, así que **no pasa todavía**, pero es la primera señal que separa los golpes de diciembre, el mes
en que pierden todas las versiones salvo la v16.

**Qué se saca y qué se hace (sin descartar):**
1. **Desempate con la bóveda:** la misma regla, tal cual, en junio-julio (cuando acabe la descarga, con las operaciones de Binance de
   esas monedas). Si pasa allí, son 2 de 3 meses y se construye la puerta.
2. **Grabar Binance en tiempo real en el VPS** (operaciones en ms de las monedas del escáner que tiene Binance), para poder usar la puerta
   en vivo y medirla en papel. Es barato y sirve pase lo que pase.
3. Una cuarta parte de las entradas tienen |mov| ≥ 5 pb: no es un caso raro, es algo de todos los días.

## 146. Monedas que Binance retira: vendedores obligados con fecha (27-12-2026, tarde) — `research/retiradas_binance.py`

Reglas fijadas antes de bajar precios (`ideas.json`, commit 03b9d20). Avisos de Binance con su hora (2022-2026) y precio del perpetuo de **Bybit**: tras
el aviso, el perpetuo de Binance solo deja reducir. Entrada 60 min después, cubierto con BTC, 26 pb en total y el funding de Binance como sustituto del de
Bybit. Las monedas de un mismo aviso cuentan como un solo caso para la t.

| | Monedas / avisos | Neto por aviso (t) | Mitades | Mediana | Aciertos | Peor | Falla |
|---|---|---|---|---|---|---|---|
| `retirada-contado-corto`: corto 72 h | 58 / 25 | −3,42 % (−0,2) | −18,8 / +10,8 % | +10,8 % | 76 % | −364 % | ≥ 30 avisos, mitades, t, sin el 5 % mejor |
| `retirada-perpetuo-cierre`, 1.ª mitad (elige corto) | 29 / 15 | +0,27 % (0,0) | — | +2,2 % | 62 % | −75 % | — |
| `retirada-perpetuo-cierre`, 2.ª mitad (la prueba) | 26 / 16 | +13,65 % (2,3) | +10,4 / +16,9 % | +5,5 % | 69 % | −20 % | ≥ 30 monedas |

**No pasa ninguna.** La del contado, por la cola: ALPACA (+377 % en contra), UNFI (+349 %), HFT (+173 %) y VIDT (+122 %) se comen el resto. La del perpetuo
se queda en indicio por casos (26 de 30), y lo que sigue lo rebaja.

**Informativo (no cuenta como prueba):**
- **Con un corto real a 1×, la segunda prueba pierde fuerza.** RLS subió un 121 % y PUFFER un 99 % antes de caer: contando esos cortos como liquidados
  (precio +90 %, se pierde todo) queda +10,5 % (t 1,6), y sin el 5 % mejor, +0,4 %. LYN sola aporta +91 %.
- **Control** (misma moneda, movimientos parecidos en otras fechas, sin costes): en el perpetuo, −3,8 % de diferencia en la primera mitad (t −0,4) y +9,6 %
  en la segunda (t 1,8). En el contado, +10,9 % (t 1,9; 42 monedas). La retirada sí parece pesar más que una caída cualquiera, sin llegar a distinguirse bien.
- **Contado, 24 h en vez de 72:** +5,96 % por aviso (t 1,75), mitades +3,5 y +8,2 %, mediana +6,5 %, peor −43 %. Es el mejor resultado de los mirados, pero
  no era la regla.
- **El golpe del contado es de segundos:** de lo que pasa en la primera hora (mediana −13 %), −9 % ya ha ocurrido en el primer minuto y −12 % a los 5.

**Límites.** Solo 58 de 169 monedas retiradas del contado y 55 de 86 perpetuos tenían perpetuo en Bybit. Se supone el último precio de cada segundo, sin
spread, en monedas moribundas (favorece). A 14 de las 113 les falta el funding y cuentan con cero (favorece al corto: el medio del contado es −2,8 %). El umbral
de liquidación del 90 % es una suposición.

**Dónde se operaría:** casi en ningún sitio. De las 58 del contado, 7 han estado alguna vez en Hyperliquid y solo una sigue hoy (XMR); en OKX, una. De los 55
perpetuos, 9 y 5. La lista de OKX es la de hoy: puede haber tenido más en su momento. Cuatro preguntas: en `ideas.json`.

## 147. La bóveda de junio-julio (10-06 a 31-07): la v16 no pasa; el gap de Binance sí (27-12-2026)

Reglas fijadas antes de bajar los datos (b63e238 y 6d0b1f3). Simulador `fase_b`, media de las 4 fases. **Fallo del simulador encontrado
aquí y arreglado (a59c0bf):** cuando OKX cambia el contrato de una moneda (MUU el 15-07: de ~760 a ~28 en un segundo), el simulador lo
tomaba por un desplome y cerraba con pérdidas del −95 %. Ahora cierra al último precio bueno. Se ha buscado en los cinco tramos:
junio-julio ANTHROPIC, OPENAI, KORU y MUU; ago-sep XIAOMI, ICX y KIOXIA; oct-nov SNDK y AT; dic SNXX. Solo afectaba a la v16 de
junio-julio (MUU, −9,72 $); los resultados de los otros tramos no cambian.

**mm-junio-julio, junio-julio solo:**

| Variante | $ cerrado | t días | días + | peor día | caída | capital final |
|---|---|---|---|---|---|---|
| v13 (A0) | +13,51 | +0,70 | 74 % | −2,46 | −8,41 | **+13,43** |
| v14 (S20) | −18,21 | −1,50 | 81 % | −8,23 | −20,69 | −20,00 |
| v15 (CAP) | −6,34 | −1,14 | 79 % | −4,64 | −7,88 | −8,13 |
| v16 (AP) | −6,22 | −0,86 | 86 % | −6,66 | −9,34 | −13,12 |
| v16 con 0,3 s | +0,14 | +0,04 | 85 % | −2,59 | −5,12 | −5,92 |

**La v16 NO PASA** (capital final < 0 y t < 2). Los golpes de junio-julio: LAB el 13-07 (−11 % en dos minutos) y RE el 18-06; aguantar
más con un stop del 20-40 % los convierte en pérdidas del 20-40 %, mientras que la v13 cierra antes y luego vuelve a comprar barato (LAB
le da +16,65 $). Al final la v16 tiene además posiciones abiertas en pérdida (por eso el capital final es peor que lo cerrado).

**Los cuatro tramos juntos** (ago-sep, oct-nov, dic 1-25, jun-jul):

| Variante | t días | días + | peor día | caída | capital final por tramo | suma |
|---|---|---|---|---|---|---|
| v13 | +0,85 | 77 % | −4,67 | −12,08 | −8,11 · +23,57 · −3,01 · +13,43 | +25,88 |
| v14 | +1,06 | 87 % | −8,23 | −20,69 | +25,20 · +28,05 · −6,55 · −20,00 | +26,70 |
| v15 | +1,50 | 86 % | −4,64 | −7,98 | +15,09 · +17,52 · −4,38 · −8,13 | +20,10 |
| v16 con 0,3 s | **+3,37** | **95 %** | **−2,59** | **−5,12** | +17,33 · +21,27 · +0,07 · −5,92 | **+32,74** |

Sumando todo, la v16 sigue siendo la más fiable, pero la ventaja que se veía en los tres tramos mirados **no se repite** en el que no se
había mirado: es la misma historia de siempre (cada tramo tiene sus golpes y no sabemos cuáles vendrán).

**mm-solo-binance — NO PASA.** v16 con 0,3 s en junio-julio: monedas con Binance, 501 operaciones por fase, neto +0,082 %, golpes
0,55 %, peor día −0,0052 $ por operación; sin Binance, 214 operaciones, +0,097 %, 0,47 %, −0,0035 $. Las monedas de Binance no son
mejores (LAB y RE están en Binance).

**mm-ms-adelanto (desempate) — NO PASA.** Entradas de la v14 en junio-julio, ventana de 500 ms: marcadas (mov ≥ 5 pb) 339, neto +0,133 %,
golpes 0,9 %; resto 1452, +0,014 %, 1,0 %. Las marcadas salen *mejor*, como en oct-nov; solo diciembre iba en contra. En dos de tres
tramos va al revés de la regla.

**mm-gap-tamano — PASA.** v16 con 0,3 s, junio-julio: entradas con gap de 10 s ≥ 10 pb: 171 (≥ 30), **0 golpes**, neto +0,176 % frente a
+0,071 % del resto. Junto con los tres tramos anteriores: 628 entradas marcadas, **ningún golpe en ninguno de los cuatro tramos**, neto de
+0,17 % a +0,23 %. Las marcadas ganan +1,39 · +4,98 · +1,06 · +1,23 $; el doble de lote en ellas sumaría unos +8,7 $ en los cuatro
tramos (cuenta aproximada: falta la simulación de verdad, que es el siguiente paso, `mm-gap-lote-doble`). Necesita el precio de Binance
en vivo: la grabadora Binance-OKX (ac6316b) ya lo trae al bot.

Scripts: `research/mm_dinamica/fase_b.py` (`breaks`), `research/mm_binance/adelanta.py`, `research/mm_binance/ms_adelanto.py`.

## 148. Doble lote cuando Binance ya se ha ido en contra (mm-gap-lote-doble) — NO PASA (27-12-2026)

Regla fijada en c1864e7. Simulador `fase_b` con el último precio de Binance por segundo (`MM_BN_SEC`) y lote ×2 en el lado con gap
a 10 s ≥ 10 pb (`MM_GAP_DOUBLE=10`), la v16 con 0,3 s, en los cuatro tramos. La base se ha vuelto a simular con el arreglo de los
cambios de contrato (casi igual que antes: suma de capital final +32,57 $ frente a +32,74 $).

| | t días | días + | peor día | caída | capital final ago-sep · oct-nov · dic · jun-jul | suma |
|---|---|---|---|---|---|---|
| v16 con 0,3 s | +3,36 | 95 % | −2,59 | −5,12 | +17,33 · +21,12 · +0,04 · −5,92 | +32,57 |
| ídem con doble lote por gap | +3,24 | 95 % | −2,59 | −5,12 | +17,60 · +22,67 · −2,77 · −5,49 | +32,02 |

El capital final sube en tres de los cuatro tramos y el peor día no cambia, pero **la t baja** y diciembre empeora 2,8 $: no pasa. La
cuenta aproximada de §147 (+8,7 $) era demasiado optimista: con el lote doble cambia el reparto del capital entre monedas y algunas
entradas dobles caen en días malos de diciembre. Las entradas con gap siguen sin golpes, pero son pocas (unas 40 por fase y tramo) y
ganan poco por operación: doblarlas apenas mueve el total.

**Revisado el mismo día con el usuario: es un EMPATE, no una derrota** (la t de 3,36 a 3,24 es ruido; el capital final, +32,0 frente a +32,6 \$). Los empates van a papel: **v17** (`market_maker_v17`, regla mm-v17-papel, revisión 28-01).

Otros usos que quedan abiertos (regla del usuario: no dar nada por descartado): el gap como aviso para *no cerrar* con pérdida una
posición que Binance ya está devolviendo, y volver a mirarlo con la grabadora Binance-OKX en vivo (ac6316b), con el precio real en ms.

## 149. Todos los desplomes del mercado, no solo los nuestros (`mm-desplomes-mercado`, regla fijada en f082197; 27-12-2026) — PASA el aviso; en la v16, la puerta empata

**Por qué:** en 24.613 operaciones simuladas solo hay 113 golpes (~4 por fase y tramo): con eso no se aprende nada. En el historial de OKX
descargado (libro por segundo y operaciones de unas 250 monedas al día, 199 días) hay **miles** de desplomes: 1.300-2.500 episodios por tramo.
Script: `research/mm_golpes/desplomes.py`.

**Aviso (la regla fijada).** Desplome = el precio baja ≥ 5 % en los 60 s siguientes (subida, aparte). Modelo entrenado con ago-sep + oct-nov
y probado en diciembre y junio-julio. «A tiempo» = cuando avisa, el precio aún no ha caído más del 1 % desde su máximo de 60 s. Marcando
el 0,5 % de los segundos con más nota:

| | dic: a tiempo · precisión | jun-jul: a tiempo · precisión |
|---|---|---|
| Caídas, modelo 1 | 59,3 % · 124 × la base | 60,5 % · 134 × |
| Caídas, modelo 2 (+ mercado entero, ventanas de 15 min y 1 h, libro que se vacía, operaciones grandes) | **62,9 %** · 127 × | **64,8 %** · 139 × |
| Subidas, modelo 1 | 55,2 % · 128 × | 58,9 % · 125 × |
| Subidas, modelo 2 | 53,9 % · 130 × | 59,3 % · 129 × |

**PASA** (≥ 30 % y ≥ 10 × en los dos tramos). Lo que más pesa es la volatilidad de la propia moneda (60 s, 5 min, 15 min); el mercado
entero y BTC apenas añaden. Marcando el 2 % de los segundos avisa a tiempo en el 80-86 %. **Límite:** la precisión es de ~1 % (de cada
100 avisos, uno es un desplome de verdad). Un fallo encontrado por el camino: con peso 300 en los negativos LightGBM salía casi plano (AUC
0,64 en el propio entreno, precisión *peor* que el azar); se entrena sin pesos y los pesos solo sirven para medir.

**En la v16 (con 0,3 s de espera).** Cada tramo se puntúa con un modelo que no lo ha visto (ago-sep con el de oct-nov, oct-nov con el
de ago-sep, dic y jun-jul con el de los dos):

| | t días | días + | peor día | caída | capital final ago-sep · oct-nov · dic · jun-jul | suma |
|---|---|---|---|---|---|---|
| v16 | +3,36 | 95 % | −2,59 | −5,12 | +17,33 · +21,12 · +0,04 · −5,92 | +32,57 |
| **puerta** (no cotizar el lado en peligro) | **+3,75** | 95 % | −2,58 | **−4,87** | +15,95 · +16,32 · −0,72 · −5,80 | +25,74 |
| salir en cada aviso | −0,35 | 56 % | −2,47 | −14,16 | −7,37 · +4,41 · −9,32 · +5,07 | −7,22 |
| salir solo con aviso fuerte (3 × el umbral) | +0,59 | 67 % | −4,42 | −13,96 | −5,55 · +10,08 · −3,71 · +10,87 | +11,70 |

- **Salir al avisar pierde:** con un acierto de cada 100, se paga la salida (comisión y spread) 99 veces para nada; las salidas fuertes
  salen de media a −2,4 %, cuando la caída ya ha empezado. Funciona como un seguro: gana en junio-julio (los golpes de LAB y RE: +16,8 $),
  pero cuesta en los tramos tranquilos.
- **La puerta es un empate a favor de la fiabilidad:** la t sube de 3,36 a 3,75 y la caída baja un poco, pero gana 6,8 $ menos en total.
  Casi no cambia los golpes porque **nuestros golpes llegan horas después de entrar**, no en el minuto de la entrada (mediana de 24 h
  hasta el cierre del golpe).
- **El techo está en los datos:** del 35-40 % de desplomes sin aviso, el precio estaba tranquilo justo antes (noticias, listados,
  liquidaciones en cadena). Lo que podría avisar de esos son datos que no tenemos en el historial: liquidaciones, los 5 niveles del libro
  y Binance en vivo. La grabadora los está recogiendo desde el 14-12 (y Binance-OKX desde el despliegue de hoy).

**Lecturas con la lista «Antes de contar un resultado»:** gana el aviso; empata la puerta (fiabilidad por dinero); pierden las salidas.
Escéptico: «avisa en momentos agitados, no de desplomes»; la respuesta es la precisión de 125-140 veces el azar, pero sí es verdad que
para salir hace falta mucha más precisión.

## 150. VPIN como cortacircuitos (mm-vpin, 28-12)

**Pregunta.** ¿Ayuda no poner la orden del lado contra el que va el flujo cuando el flujo de una moneda es tóxico (VPIN alto)?
Regla fijada antes de simular (ideas.json `mm-vpin`). VPIN con las operaciones de OKX, paquetes de volumen del día anterior de cada
moneda, ventana de 50 paquetes y umbral en el percentil 95 de esa moneda el día anterior, siempre con datos pasados. Sobre la v16 con
0,3 s, en los cuatro tramos. Se probaron **dos** variantes: la de la regla (50 paquetes al día) y una rápida (1000 paquetes al día),
añadida antes de simular tras ver que la primera es casi constante.

**Verificador (research/verificar.py), variante rápida:**
```
Verificador: vpin1000 frente a v16
1. Capital final: diferencia total +6.12 $; la variante gana en 1 de 4 tramos, y en 5 de 16 fases
  tramo 1: v16 +17.33 · vpin1000 +15.92 · diferencia -1.42 (fases: -2.0 -2.1 +0.1 -1.6)
  tramo 2: v16 +21.12 · vpin1000 +20.86 · diferencia -0.26 (fases: -0.3 -0.2 -0.1 -0.4)
  tramo 3: v16 +0.04 · vpin1000 +8.57 · diferencia +8.53 (fases: +9.9 +8.9 +5.9 +9.4)
  tramo 4: v16 -5.92 · vpin1000 -6.67 · diferencia -0.74 (fases: -0.7 -0.1 -0.7 -1.4)
2. Ruido: la diferencia cambia de un tramo a otro ±4.69 $; t de la diferencia por tramos +0.65 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (CP-USDT-SWAP, +4.01 $): queda -1.91 $ en operaciones cerradas → CAMBIA DE SIGNO
4. Sin el día que más aporta (2026-12-03, +3.90 $): queda -1.80 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 342 solo en v16 (7 con pérdida) y 486 solo en vpin1000 (3 con pérdida)
6. Por días: t 3.36 → 3.55 · peor día -2.59 → -2.63 · caída -5.12 → -5.41
7. Diferencia día a día: 199 días, t +0.49 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia depende de una sola moneda (CP-USDT-SWAP); la diferencia depende de un solo día (2026-12-03); la diferencia viene de 10 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.65, día a día +0.49).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Variante de la regla (50 paquetes al día):**
```
Verificador: vpin50 frente a v16
1. Capital final: diferencia total -0.02 $; la variante gana en 0 de 4 tramos, y en 0 de 16 fases
  tramo 1: v16 +17.33 · vpin50 +17.32 · diferencia -0.02 (fases: -0.0 -0.0 -0.0 -0.0)
  tramo 2: v16 +21.12 · vpin50 +21.12 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 3: v16 +0.04 · vpin50 +0.04 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 4: v16 -5.92 · vpin50 -5.92 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
2. Ruido: la diferencia cambia de un tramo a otro ±0.01 $; t de la diferencia por tramos -1.00 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (YB-USDT-SWAP, -0.01 $): queda -0.00 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-08-23, -0.01 $): queda -0.00 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 11 solo en v16 (0 con pérdida) y 4 solo en vpin50 (0 con pérdida)
6. Por días: t 3.36 → 3.36 · peor día -2.59 → -2.59 · caída -5.12 → -5.12
7. Diferencia día a día: 199 días, t -1.05 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: SIN EFECTO (casi no cambia ninguna operación)
Escéptico: solo cambian 15 operaciones: con menos de 30 no se distingue del azar.
A papel: no (no hace nada distinto: en papel no daría ningún dato).
```

**Antes de contar el resultado:**
1. ¿Gana, empata o pierde? La rápida **empata** (+6,12 $, t por días 3,36 → 3,55, caída algo peor). La de la regla **no tiene
   efecto**: solo cambian 15 operaciones. El verificador la llamaba «empate» y no lo es, así que se le ha añadido el veredicto
   SIN EFECTO.
2. ¿Sentido común? Sí. Un VPIN de un día entero no puede avisar de nada a escala de segundos.
3. ¿Cuántos casos? Toda la ventaja de la rápida es **un golpe esquivado**: el stop de CP del 3-12 (+4,0 $). Sin él, pierde un poco
   en tres de los cuatro tramos.
4. Escéptico: «esquivó un golpe por suerte y a cambio deja de ganar un poco cada día».
5. ¿Qué haría falta? Más golpes con los que medirlo, que dará el papel. Y combinarlo con la puerta de desplomes (v18), que no esquiva
   ese golpe de CP: pueden ser complementarios.

**Veredicto:** la rápida es un empate y va a papel (como v19) si el usuario lo confirma; la de la regla no tiene efecto. Probadas dos variantes.

## 151. Las dos puertas juntas, y la puerta con el umbral el doble (mm-puerta-y-vpin, mm-puerta-umbral-2; noche del 28-12)

Reglas fijadas antes de simular (ideas.json). Sobre la v16 con 0,3 s, en los cuatro tramos, con los mismos modelos de desplomes
fuera de muestra que §149 (sep con el de oct-nov, oct-nov con el de sep, dic y jun-jul con el de sep+oct-nov).

**A. Puerta de desplomes + VPIN rápido (manda el mayor de los dos peligros), frente a la v16:**
```
Verificador: PV frente a v16
1. Capital final: diferencia total -0.45 $; la variante gana en 1 de 4 tramos, y en 6 de 16 fases
  tramo 1: v16 +17.33 · PV +14.73 · diferencia -2.60 (fases: -3.6 -4.0 -0.2 -2.5)
  tramo 2: v16 +21.12 · PV +16.08 · diferencia -5.04 (fases: -5.1 -5.0 -4.9 -5.2)
  tramo 3: v16 +0.04 · PV +7.68 · diferencia +7.64 (fases: +8.8 +8.2 +4.9 +8.6)
  tramo 4: v16 -5.92 · PV -6.38 · diferencia -0.45 (fases: -0.9 +0.6 +0.3 -1.8)
2. Ruido: la diferencia cambia de un tramo a otro ±5.50 $; t de la diferencia por tramos -0.04 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, -3.90 $): queda -0.70 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, -3.90 $): queda -0.70 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 616 solo en v16 (9 con pérdida) y 683 solo en PV (3 con pérdida)
6. Por días: t 3.36 → 4.08 · peor día -2.59 → -2.62 · caída -5.12 → -4.99
7. Diferencia día a día: 199 días, t -0.79 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (a favor de la fiabilidad)
Escéptico: la diferencia viene de 12 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos -0.04, día a día -0.79).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```
Frente a la puerta sola: Capital final: diferencia total +6.38 $; la variante gana en 1 de 4 tramos, y en 6 de 16 fases · Por días: t 3.75 → 4.08 · peor día -2.58 → -2.62 · caída -4.87 → -4.99 · VEREDICTO: EMPATA (a favor de la fiabilidad)

**B. Puerta de desplomes con umbral 2 (bloquea con peligro ≥ 2 en vez de ≥ 1), frente a la puerta de umbral 1:**
```
Verificador: U2 frente a puerta
1. Capital final: diferencia total +4.14 $; la variante gana en 4 de 4 tramos, y en 16 de 16 fases
  tramo 1: puerta +15.95 · U2 +17.03 · diferencia +1.08 (fases: +1.8 +1.6 +0.0 +0.9)
  tramo 2: puerta +16.32 · U2 +17.79 · diferencia +1.47 (fases: +1.4 +1.5 +1.4 +1.5)
  tramo 3: puerta -0.72 · U2 +0.57 · diferencia +1.29 (fases: +1.5 +1.7 +0.6 +1.3)
  tramo 4: puerta -5.80 · U2 -5.50 · diferencia +0.31 (fases: +0.4 +0.4 +0.3 +0.1)
2. Ruido: la diferencia cambia de un tramo a otro ±0.51 $; t de la diferencia por tramos +4.05 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, +1.50 $): queda +2.70 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, +1.50 $): queda +2.70 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 182 solo en puerta (0 con pérdida) y 284 solo en U2 (0 con pérdida)
6. Por días: t 3.75 → 3.69 · peor día -2.58 → -2.59 · caída -4.87 → -4.66
7. Diferencia día a día: 199 días, t +2.23 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: GANA
Escéptico: ninguna objeción de las pruebas fijas.
```
Frente a la v16: Capital final: diferencia total -2.68 $; la variante gana en 2 de 4 tramos, y en 6 de 16 fases · Por días: t 3.36 → 3.69 · peor día -2.59 → -2.59 · caída -5.12 → -4.66 · VEREDICTO: EMPATA (a favor de la fiabilidad)

**Antes de contar el resultado:**
1. ¿Gana, empata o pierde? A empata con la v16 a favor de la fiabilidad: el mismo dinero (−0,45 $) con la t por días más alta
   vista (4,08). B gana a la puerta de umbral 1 en los 4 tramos y las 16 fases (+4,14 $) sin perder fiabilidad (t 3,75 → 3,69,
   dentro de la tolerancia; caída −4,87 → −4,66), y frente a la v16 empata a favor de la fiabilidad.
2. ¿Sentido común? Sí. B: bloquear menos segundos deja ganar más y la puerta sigue parando lo peor. A: las dos puertas esquivan
   golpes distintos (CP el 3-12 lo esquiva el VPIN y no la puerta).
3. ¿Cuántos casos? A descansa en 12 operaciones con pérdida que cambian: pocas. B es más sólida: la mejora es pequeña pero sale
   en las 16 fases.
4. Escéptico: «A gana en t porque bloquea mucho y deja menos días con operaciones; el dinero es el mismo».
5. ¿Qué haría falta? Más golpes reales: el papel.

**Veredicto:** según sus reglas, A va a papel (v20) y B se propone como versión nueva (v21), sin tocar la v18 en marcha.

**Nota del segundo par de ojos (investigador, 28-12; Claude está de acuerdo):** B «gana» a la puerta de umbral 1, no a la v16
(con la v16 empata, −2,68 \$): estorbar menos la acerca a la v16, y eso no demuestra que la puerta ayude. La t de 4,08 de A es la
mejor de varias variantes probadas sobre los mismos cuatro tramos, así que está inflada (pruebas múltiples). Las dos siguen siendo
empates para el papel; ninguna es todavía una mejora probada. Probadas
dos variantes esta noche (más las dos de §150).

## 152. ¿Aguantan las puertas con comisiones un 50 % más caras? (mm-puertas-comision, noche del 28-12)

Regla fijada antes de simular (ideas.json). v16, v20 (las dos puertas) y v21 (puerta umbral 2) con la comisión maker ×1,5 (0,03 %),
en los cuatro tramos.

```
variante         $ t días  días+ peor día   caída  por tramo
v16         +49.79  +3.36    95%    -2.59   -5.12  +17.60 · +22.50 · +9.55 · +0.14  · capital final +17.33 · +21.12 · +0.04 · -5.92 (suma +32.57)
v16x15      +41.81  +3.02    95%    -2.71   -5.43  +14.89 · +20.33 · +7.96 · -1.37  · capital final +14.59 · +18.96 · -1.46 · -7.41 (suma +24.68)
v20x15      +37.52  +3.62    95%    -2.62   -5.29  +11.91 · +15.68 · +11.64 · -1.71  · capital final +11.60 · +14.37 · +6.23 · -7.74 (suma +24.46)
v21x15      +39.32  +3.29    95%    -2.71   -4.90  +14.63 · +17.24 · +8.39 · -0.94  · capital final +14.33 · +15.90 · -1.05 · -6.98 (suma +22.20)
```

Verificador frente a la v16 ×1,5. v20: VEREDICTO: EMPATA (a favor de la fiabilidad) (Por días: t 3.02 → 3.62 · peor día -2.71 → -2.62 · caída -5.43 → -5.29). v21: VEREDICTO: EMPATA (a favor de la fiabilidad) (Por días: t 3.02 → 3.29 · peor día -2.71 → -2.71 · caída -5.43 → -4.90).

**Antes de contar el resultado.** (1) Empatan a favor de la fiabilidad, igual que con la comisión normal (§151): **son robustas a la
comisión**. (2) Sentido común: las puertas quitan operaciones y no cambian el precio de cada una, así que la comisión las afecta igual
que a la v16. (3) Siguen descansando en pocos golpes (15 y 2 operaciones con pérdida distintas). (4) Escéptico: «robusta a la
comisión no quiere decir que gane más; solo que no es un espejismo de la comisión». (5) Lo que falta, el papel.

## 153. ¿El dinero que entra anticipa a BTC? Stablecoins y prima de Coinbase (28-12-2026) — `research/dinero_nuevo.py`

Reglas fijadas antes de cruzar las señales con precios (commit eaa9fe4). Cada lunes a las 00:00 UTC, largo en el perpetuo de BTC de Binance
si la señal supera su mediana de las 52 semanas anteriores, corto si no. Coste 13 pb por lado y funding real. Medias por semana:

| | semanas | neta ×1 | t | mitades | neta ×2 | últimas 52 | siempre largo | señales desplazadas que supera |
|---|---|---|---|---|---|---|---|---|
| **A. Stablecoins** (USDT + USDC creados en 7 días) | 363 | +0,41 % | 0,98 | +0,11 / +0,71 % | +0,32 % | +0,95 % | +0,61 % | 87 % |
| **B. Prima de BTC en Coinbase** (media de 7 días) | 236 | +0,57 % | 1,28 | +0,21 / +0,92 % | +0,48 % | +1,97 % | +0,34 % | 97,5 % |

| BTC la semana siguiente (sin costes) | señal alta | señal baja |
|---|---|---|
| A | +1,54 % (164) | +0,25 % (199) |
| B | +1,22 % (109) | −0,18 % (127) |

**NO PASAN** (t ≥ 2,25). Como las dos mitades son positivas, quedan como **indicio**. A tampoco gana a estar siempre largo.
En ETH, el mismo signo: +0,80 % (t 1,44) y +0,57 % (t 0,98). Con una semana de retraso extra, A aguanta (+0,58 %, t 1,39) y B casi
desaparece (+0,16 %, t 0,36).

**Antes de contar el resultado.** (1) Ni gana ni pierde: positivo, pero no se distingue del azar. (2) Tiene sentido: más dinero entrando, más
subida; lo que falla es el lado corto (tras señal baja, BTC no cae en A y apenas en B). (3) Hay cientos de semanas, pero lo explican pocas:
sin las 5 mejores queda en +0,07 % en las dos (quitar solo las mejores siempre empeora la media). (4) Escéptico: «las stablecoins se crean porque
BTC ya está subiendo; es la tendencia con otro nombre». No se ha medido. (5) Qué haría falta: años. Con lo que se mueve BTC en una semana,
una ventaja de +0,5 % necesita unas 1.000 semanas o más para llegar a t 2,25.

**Límites.** DefiLlama puede haber corregido datos antiguos: favorece a A. El funding de diciembre aún no está publicado y cuenta como cero
(2 semanas). ETH se mueve con BTC: no es una confirmación independiente.


## 154. ETF apalancados, segunda parte: el cierre en acciones nuevas y el funding de sus perpetuos (28-12-2026, tarde) — `research/etf_solitaria.py`, `research/funding_etf_apalancados.py`

Reglas fijadas antes (`ideas.json`; la primera el 27-12, la segunda el 28-12 tras ver una foto del funding de ese momento, sin historial).

**0. Lo que cuesta operar acciones en Hyperliquid, con la bolsa abierta** (`research/hl_acciones_spread.py`, lunes 28-12, 17:47-17:50 UTC, 90 lecturas de
15 acciones; IONQ no está). Spread mediano 0,87 pb; el mayor, BABA con 3,5. Cruzar 1.000 $ cuesta casi lo mismo que 100 $. Con la comisión (1,8 pb
ida y vuelta) salen **unos 2,7 pb**, muy por debajo de los 15 supuestos en §138.

**1. `etf-apalancados-solitaria`.** A favor del movimiento de las 15:30 al cierre, solo si se mueve ≥ 5 % exactamente una de 16 acciones no miradas. Coste 0,08 %.

| Días | Bruto (t) | Neto (t) | Mitades, neto | Últimos 12 meses | Una hora antes, bruto |
|---|---|---|---|---|---|
| 186 | −0,071 % (−1,0) | −0,151 % (−2,2) | −0,171 / −0,131 % | −0,123 % (42) | +0,170 % (t 2,2) |

**NO PASA**, y con el signo contrario. Lo visto en §138 después del resultado (+0,215 %, t 3,3) no se repite en acciones nuevas.

**2. `funding-etf-apalancados`.** 1 $ en el ETF apalancado y −L $ en su subyacente, rehecho cada cierre; el lado lo da el funding de los 7 días anteriores.
Por sesión y por 1 $ de ETF:

| Pareja | Sesiones | Precio | Funding | Neto (t) |
|---|---|---|---|---|
| SOXL − 3 SMH | 91 | +0,098 % | +0,118 % | +0,206 % (0,9) |
| SOXS + 3 SMH | 17 | +0,565 % | +0,132 % | +0,691 % (1,3) |
| KORU − 3 EWY | 92 | −0,463 % | +0,211 % | −0,259 % (−1,4) |
| MUU − 2 MU | 25 | −0,209 % | +0,020 % | −0,199 % (−1,2) |
| SNXX − 2 SNDK | 62 | +0,000 % | +0,024 % | +0,006 % (0,1) |
| **Cartera** | **92** | **−0,071 %** | **+0,103 % (t 3,4)** | **+0,021 % (0,25)** |

Mitades +0,044 / −0,002 %; a costes ×2, +0,010 %. **NO PASA** (mitades, t y sin el 2 % mejor).

**Visto después (no cuenta como prueba):**
- La foto que dio la idea era una excepción: SOXS a −416 % anual y KORU a −1.773 % en una hora suelta. La media de todo su historial es −4 y −6 %.
- KORU perdió un 17,2 % el 15-12. No es un dato roto: EWY repartió 16,08 $ por acción (11,5 %). El perpetuo cayó con el dividendo y el funding pagó a los
  largos un 5,6 %. La víspera ya cotizaba un 5 % por debajo de la acción. Sin esos dos días, la cartera daría +0,061 % (t 0,8): tampoco pasa.
- La IBS de EWY en papel se salvó ese día por su regla de no operar si el perpetuo se separa más de un 1 % de su referencia.

**Antes de contar el resultado.** (1) La primera pierde; la segunda empata con cero. (2) Tiene sentido: tener un ETF apalancado cuesta (financiación y
gastos), y buena parte del funding solo paga eso. (3) Casos: 186 días en la primera; 92 sesiones y cinco parejas en la segunda, con dos muy cortas.
(4) Escéptico: «en la segunda no podías ver una ventaja pequeña aunque existiera». Es verdad: SMH no es el índice de SOXL y deja un ruido del 2 % al día.
(5) Qué haría falta: una cobertura mejor (`funding-soxl-soxs`).

**Límites.** El spread se midió a mediodía de Nueva York, no al cierre. El precio es el último de la vela de 1 h, no uno comprado de verdad. Se quitaron dos sesiones de
SNXX por cambios de escala (SNDK el 19-11 y SNXX el 7-12). La cobertura usa 3-4 $ de posición por cada $ de ETF: por $ movido, las cifras son menores.

## 155. La v16 con spread ≥ 10 pb (mm-v16-spread-10, 28-12-2026): empate → papel como v22

**Pregunta.** La v11 (la v10 con spread ≥ 0,10 %) murió por los golpes, igual que la v10. Con las reglas de la v13 (sin aparcar), bajar el
umbral perdía en todos los tramos (tabla A0-A4). ¿Cambia cuando los golpes se aparcan (v16)? Salió de las cuatro preguntas al archivar la
v11 (decisión del usuario, 28-12). Regla fijada antes de simular en ideas.json.

**Prueba.** Simulador fijo (`fase_b.py sim`, A0 con MM_LATENCY=0.3 MM_MAX_HOLD=604800 MM_STOP_BP=4000 MM_SIZING=cap) con
`MM_MIN_INNER_BP=10`, en los tramos sep (01-08 a 30-09), on (01-10 a 30-11) y dic (01 a 25-12), contra la misma v16 (din_lat2).

| tramo | v16 (12 pb) | v16 con 10 pb | t por días |
|---|---|---|---|
| sep | +17,60 $ · 797 oper. · 0,2 golpes | +23,85 $ · 1.299 oper. · 0,5 golpes | 4,19 → 4,72 |
| on | +22,50 $ · 748 oper. · 1,0 golpes | +29,41 $ · 1.284 oper. · 3,0 golpes | 1,73 → 2,37 |
| dic | +9,55 $ · 783 oper. · 1,0 golpes | +9,29 $ · 1.029 oper. · 3,0 golpes | 2,38 → 2,18 |

(La tabla es el resumen del simulador con lo que queda abierto valorado al final; el verificador cuenta por tramo solo lo cerrado y por eso
da otras cifras: en diciembre, −5,05 $ para la variante.)

(Nota del investigador, 29-12: es al revés. La tabla es solo lo cerrado y el verificador usa el capital final, con lo abierto valorado, como
explica §156. Con lo abierto, la v22 pierde 5 $ en diciembre. Tampoco se simuló junio-julio, donde la v21 con 10 pb sale peor, §163. El veredicto, empate, no cambia.)

Verificador (`research/verificar.py`):

```
Verificador: VARIANTE frente a BASE
1. Capital final: diferencia total +7.23 $; la variante gana en 2 de 3 tramos, y en 9 de 12 fases
  tramo 1: BASE +17.33 · VARIANTE +23.06 · diferencia +5.72 (fases: +3.0 +3.6 +9.0 +7.3)
  tramo 2: BASE +21.12 · VARIANTE +27.67 · diferencia +6.55 (fases: +14.9 +2.1 +4.4 +4.7)
  tramo 3: BASE +0.04 · VARIANTE -5.01 · diferencia -5.05 (fases: -15.6 -7.9 +6.5 -3.2)
2. Ruido: la diferencia cambia de un tramo a otro ±6.47 $; t de la diferencia por tramos +0.64 (con 3 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (UP-USDT-SWAP, +2.45 $): queda +10.45 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-12-03, +2.32 $): queda +10.58 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 2387 solo en BASE (4 con pérdida) y 5576 solo en VARIANTE (20 con pérdida)
6. Por días: t 3.49 → 4.45 · peor día -2.56 → -2.90 · caída -2.56 → -2.90
7. Diferencia día a día: 147 días, t +2.26 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia viene de 24 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.64, día a día +2.26).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Empata: gana en 2 de 3 tramos y en 9 de 12 fases (+7,23 $ en total), pero la diferencia cambia ±6,47 $
   de un tramo a otro (t por tramos +0,64) y en diciembre pierde.
2. **¿Sentido común?** Sí: más ocasiones con menos margen; con los golpes aparcados, el margen menor sigue cubriendo las comisiones
   (10 pb = 2,5 veces las maker de ida y vuelta). Se comparan los mismos días, el mismo simulador y los mismos parámetros salvo el umbral.
3. **¿Cuántos casos?** Miles de operaciones, pero la diferencia la deciden 24 operaciones con pérdida (20 solo en la variante): pocas.
4. **Escéptico:** «más operaciones = más golpes; dos tramos buenos y uno malo no distinguen nada del azar». Por eso no es un «gana».
5. **¿Qué haría falta?** Papel en vivo (v22) junto a la v16, mismas monedas y días; y el tramo de enero cuando haya historial.

**Decisión:** a papel como **v22** (los empates van a papel, decisión del usuario del 27-12; así lo fijaba la regla). Revisión el 28-01-2027
frente a la v16 (t por días, caída, capital). Tiene su propio escáner de 10 pb, que sigue al principal sin llamar más a OKX.

## 156. ¿Por qué la v16 pierde en junio-julio? (28-12-2026, a petición del usuario)

**Lo que se sabía (§147):** la v16 (con 0,3 s) acaba junio-julio en −5,92 $ de capital final, y ninguna puerta lo arregla (puerta
de desplomes −5,80 $, umbral 2 −5,50 $, puerta + VPIN −6,38 $). Aquí se desmonta la simulación, con el simulador apuntando ahora qué
posiciones siguen abiertas al cortar el tramo (`fase_b.py`, línea «abiertas al final»).

**1. Casi toda la pérdida de junio-julio está en lo que queda abierto al cortar.** Lo cerrado suma +0,14 $ (media de las 4 fases);
lo abierto el 31-07, −6,1 $, igual en las cuatro fases. Mismo patrón en diciembre (cerrado +9,55 $, abierto al final −8 a −12 $);
en ago-sep y oct-nov pesa poco (−0,3 y −1,4 $):

| tramo | cerrado | abierto al cortar | capital final |
|---|---|---|---|
| ago-sep | +17,60 | −0,27 | +17,33 |
| oct-nov | +22,50 | −1,38 | +21,12 |
| dic | +9,55 | −9,52 | +0,04 |
| jun-jul | +0,14 | −6,07 | −5,92 |

**2. No es un artefacto del corte: las aparcadas no se recuperan después.**
- Junio-julio: lo abierto es **una sola posición, LITE en corto** (Lumentum, acción como perpetuo), abierta el 29-07 a 585 en mitad de
  una caída del −12 % en el día, justo antes de un rebote: 715 el 30-07, 707 el 31-07 y **849 el 04-08** (+45 %). Pasado el corte, el
  stop de catástrofe del 40 % habría saltado: unos −13 $, no −6. El corte **disimula** la pérdida.
- Diciembre: seis aparcadas a la vez (CYPH en corto −4,3 a −5,5 $; UP, GALA, DGAI, XDP y CRML). Con las velas públicas de OKX del
  26 y 27-12, solo XDP vuelve al precio de entrada; las demás siguen en contra (−8,9 a −11,8 $ al final del 27-12).

**3. Lo cerrado de junio-julio:** 3,8 golpes por fase (en los otros tramos, 0,2-1,0): RE en corto el 18-06 (−42 % en 20 min, solo en
la fase 0, −13 $), LAB en largo el 13-07 (−17 a −40 %, las cuatro fases), WDC en largo (7 días y cierre por tiempo a −12 %, tres
fases), OFC y TRUTH. Lo que ganan las maker (+14,1 $) se lo comen los stops (−9,3 $) y los cierres por tiempo (−4,1 $).

**4. ¿Acciones frente a cripto?** No: por categoría de OKX (instCategory 1 = cripto, 3 = acciones), los golpes de la cripto pesan
tanto o más (jun-jul: cripto 2,0 golpes por fase y −9,9 $; acciones 1,8 y −4,2 $; dic: todos en cripto). Descartado como explicación.

**Lectura (con «Antes de contar un resultado»):**
1. ¿Qué es? Un tramo con más sucesos (casi 4 golpes por fase frente a ≤ 1) y aparcadas que siguen yendo en contra. La v16 no tiene un
   fallo propio de junio-julio: tiene el riesgo de siempre (aparcar = cargar con pérdidas sin cerrar), que este tramo saca a la luz.
2. ¿Sentido común? Sí: aparcar gana cuando el precio vuelve (41 de 61 en §mm-esperar-empate) y pierde cuando no; las puertas no lo
   evitan porque los golpes llegan horas después de entrar (§149), y saber hacia dónde va el precio sigue sin poder hacerse (52 %).
3. ¿Cuántos casos? Pocos: una decena de golpes y siete aparcadas en total. Orientativo.
4. Escéptico: «el capital final de un tramo corto depende de lo que pille el corte». Cierto en parte, pero lo que pilla no se recupera.
5. ¿Qué haría falta? Limitar cuánto se aparca **a la vez** en toda la cuenta (el tope de 1/3 es por moneda): idea `mm-tope-aparcado`
   (§157). Y medir siempre el capital final junto a lo cerrado: el verificador ya lo hace.


## 157. Tope de lo aparcado para toda la cuenta (mm-tope-aparcado, 28-12-2026) — empate en contra de la fiabilidad: no va a papel

**Pregunta (de §156):** el tope de 1/3 es por moneda; en diciembre la v16 llegó a tener seis aparcadas a la vez. ¿Ayuda no abrir nada
nuevo mientras haya **2 o más posiciones a un 2 % o más en contra**? Una sola variante, fijada antes de simular (ideas.json). Simulador
fijo (`fase_b.py sim`, A0 con MM_LATENCY=0.3 MM_MAX_HOLD=604800 MM_STOP_BP=4000 MM_SIZING=cap) con `MM_MAX_PARKED=2 MM_PARKED_BP=200`,
en los cuatro tramos (tramo 1 = jun-jul, 2 = ago-sep, 3 = oct-nov, 4 = dic), contra la misma v16.

```
Verificador: tope frente a v16
1. Capital final: diferencia total +0.85 $; la variante gana en 1 de 4 tramos, y en 4 de 16 fases
  tramo 1: v16 -5.92 · tope -6.39 · diferencia -0.47 (fases: +0.1 -1.0 -0.7 -0.3)
  tramo 2: v16 +17.33 · tope +16.65 · diferencia -0.69 (fases: -2.6 -0.0 +1.0 -1.1)
  tramo 3: v16 +21.12 · tope +20.76 · diferencia -0.36 (fases: -0.1 -0.9 -0.2 -0.2)
  tramo 4: v16 +0.04 · tope +2.40 · diferencia +2.36 (fases: -1.6 -2.6 +8.9 +4.7)
2. Ruido: la diferencia cambia de un tramo a otro ±1.44 $; t de la diferencia por tramos +0.29 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (RLS-USDT-SWAP, +0.62 $): queda -4.81 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-09-22, +0.51 $): queda -4.70 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 561 solo en v16 (2 con pérdida) y 126 solo en tope (1 con pérdida)
6. Por días: t 3.36 → 3.12 · peor día -2.59 → -2.59 · caída -5.12 → -5.55
7. Diferencia día a día: 199 días, t -2.47 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia viene de 3 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.29, día a día -2.47).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Empata, en contra de la fiabilidad: +0,85 $ en total, pero solo por diciembre (+2,36 $); pierde algo en
   los otros tres, la t por días baja de 3,36 a 3,12 y la caída máxima empeora (−5,12 → −5,55 $).
2. **¿Sentido común?** Sí: el tope deja de cotizar justo cuando hay varias aparcadas, que es también cuando el mercado está movido y
   el spread paga más; y no toca la pérdida grande de junio-julio (LITE es **una** posición: el tope empieza en dos).
3. **¿Cuántos casos?** Cambia 3 operaciones con pérdida: con eso no se distingue nada del azar.
4. **Escéptico:** «diciembre mejora porque se dejan de abrir CYPH-UP-GALA, que el tope frena por casualidad de orden». Sin réplica.
5. **¿Qué haría falta?** Ver abajo.

**Cuatro preguntas (no se da por descartada, se apunta la salida):**
1. **¿Otra estrategia?** Para una cuenta con dinero real y varias estrategias a la vez, un tope de lo aparcado **entre todas** limita
   la peor caída conjunta: es una regla de riesgo de la cartera, no de una estrategia (apuntado para `edge_lab/portfolio.py`).
2. **¿Dato o señal?** El número de aparcadas a la vez es un buen termómetro del mercado (diciembre: seis a la vez): se puede enseñar
   en el panel como aviso.
3. **¿Poco de verdad?** Con 100 $ la diferencia es de céntimos por día; lo que importa es que no mejora la fiabilidad.
4. **¿Cambia con el tiempo?** Con un tramo de enero y la grabadora en vivo (libro de 5 niveles), repetir con una variante que pare solo
   el **lado** de las aparcadas (no abrir más cortos si hay cortos aparcados).


## 158. ¿Hacia dónde va el precio tras un sacudón? (mm-rebote-direccion y mm-rebote-ganancia, 28-12-2026, petición del usuario)

**Por qué:** la v16 pierde cuando lo aparcado no vuelve (§156), y hasta ahora la dirección se acertaba el 52 %. Tres investigaciones en
internet (`docs/direccion_aparcadas.md`) coinciden en que no todos los sacudones son iguales. En vez de nuestros pocos golpes, se usan
todos los sacudones del mercado: el precio medio se mueve ≥ 5 % en 60 s (`research/mm_golpes/rebote.py`). Son 4.607 episodios con 72 h
de datos limpios detrás: jun-jul 1.099, ago-sep 1.449, oct-nov 1.208 y dic 851. Se decide 5 minutos después, con lo que se sabe en ese
momento. Cada tramo se prueba con un modelo entrenado en los otros tres.

**A. ¿Vuelve al precio de antes en 72 h? (mm-rebote-direccion)** La regla fijada dice PASA, pero **no se sostiene**:
```
episodios por tramo: {'jj': (1099, '85% vuelven'), 'sep': (1449, '76% vuelven'), 'on': (1208, '79% vuelven'), 'dic': (851, '80% vuelven')}
  precio al azar con la misma volatilidad: AUC 0.685
  r1h: media hacia la vuelta, 20 % más alto +0.84 % · 20 % más bajo +0.17 % · todos +0.33 % (mediana +0.46 %)
  r24: media hacia la vuelta, 20 % más alto +5.56 % · 20 % más bajo -1.03 % · todos +0.57 % (mediana +0.00 %)
  r72: media hacia la vuelta, 20 % más alto +9.75 % · 20 % más bajo -2.46 % · todos +0.54 % (mediana -0.37 %)
prueba jj: AUC 0.743 · vuelven: 20 % más alto 98%, 20 % más bajo 68% (diferencia +30 puntos) · pasa · lo que más pesa: rebound, size, vol24h, trend24h, trend6h, mkt5
  precio al azar con la misma volatilidad: AUC 0.800
  r1h: media hacia la vuelta, 20 % más alto +0.64 % · 20 % más bajo -0.69 % · todos +0.19 % (mediana +0.19 %)
  r24: media hacia la vuelta, 20 % más alto -0.82 % · 20 % más bajo +0.23 % · todos -0.16 % (mediana -0.57 %)
  r72: media hacia la vuelta, 20 % más alto -2.78 % · 20 % más bajo -4.10 % · todos -1.70 % (mediana +0.01 %)
prueba sep: AUC 0.796 · vuelven: 20 % más alto 96%, 20 % más bajo 43% (diferencia +53 puntos) · pasa · lo que más pesa: rebound, size, surge, vol24h, vol1h, trend24h
  precio al azar con la misma volatilidad: AUC 0.749
  r1h: media hacia la vuelta, 20 % más alto +0.37 % · 20 % más bajo +0.01 % · todos +0.13 % (mediana +0.15 %)
  r24: media hacia la vuelta, 20 % más alto -4.31 % · 20 % más bajo +0.16 % · todos -0.82 % (mediana -0.45 %)
  r72: media hacia la vuelta, 20 % más alto -3.28 % · 20 % más bajo +0.57 % · todos -0.82 % (mediana -1.10 %)
prueba on: AUC 0.778 · vuelven: 20 % más alto 98%, 20 % más bajo 52% (diferencia +46 puntos) · pasa · lo que más pesa: rebound, size, vol24h, spread_x, mkt24, trend24h
  precio al azar con la misma volatilidad: AUC 0.720
  r1h: media hacia la vuelta, 20 % más alto +2.51 % · 20 % más bajo -1.99 % · todos +0.18 % (mediana -0.15 %)
  r24: media hacia la vuelta, 20 % más alto +4.38 % · 20 % más bajo -2.40 % · todos +0.35 % (mediana +0.50 %)
  r72: media hacia la vuelta, 20 % más alto +4.54 % · 20 % más bajo -3.27 % · todos +0.19 % (mediana +0.62 %)
prueba dic: AUC 0.722 · vuelven: 20 % más alto 96%, 20 % más bajo 60% (diferencia +36 puntos) · pasa · lo que más pesa: rebound, size, vol24h, mkt24, trend24h, trend6h
VEREDICTO: PASA

Reglas sencillas (tasa de vuelta en 72 h por tramo, entre paréntesis cuántos):
```
Un precio que se moviera al azar con la misma volatilidad da casi el mismo AUC: el modelo aprendió sobre todo que lo que ya está cerca
de su precio de antes lo toca más. Y lo que gana quien aguanta no se ordena igual en los cuatro tramos. La regla estaba mal elegida:
medía «toca el precio», no «cuánto se gana». En general, el 80 % de los sacudones vuelve en 72 h, pero eso no dice nada de si compensa
aguantar.

**B. ¿Cuánto gana quien aguanta 72 h? (mm-rebote-ganancia, regla nueva fijada antes de mirar)** — **PASA**:
```
prueba jj: r24: 20 % más alto +9.66 % · 20 % más bajo -7.99 % · r72: 20 % más alto +17.17 % · 20 % más bajo -17.63 % · bien · lo que más pesa: dir, vol24h, trend24h, liq, mkt24
prueba sep: r24: 20 % más alto +3.31 % · 20 % más bajo -3.73 % · r72: 20 % más alto +6.03 % · 20 % más bajo -9.45 % · bien · lo que más pesa: dir, vol24h, mkt24, top5, liq
prueba on: r24: 20 % más alto +4.89 % · 20 % más bajo -2.13 % · r72: 20 % más alto +8.69 % · 20 % más bajo -8.17 % · bien · lo que más pesa: dir, vol24h, liq, mkt24, top5
prueba dic: r24: 20 % más alto +3.14 % · 20 % más bajo -2.17 % · r72: 20 % más alto +4.53 % · 20 % más bajo -7.12 % · bien · lo que más pesa: dir, vol24h, mkt24, trend24h, liq
VEREDICTO: PASA

Reglas sencillas: lo que gana quien aguanta 72 h (media por tramo; cuenta si el signo es el mismo en los 4 y t ≥ 3 con todo junto):
  todos: jj +0.5 % · sep -1.7 % · on -0.8 % · dic +0.2 % · todo junto -0.59 % (t -0.9, 4607)
  bajadas: jj -8.8 % · sep -3.2 % · on -4.8 % · dic -4.3 % · todo junto -5.19 % (t -6.3, 2417)  ← cuenta
  subidas: jj +11.2 % · sep +0.1 % · on +3.3 % · dic +5.1 % · todo junto +4.50 % (t +4.6, 2190)  ← cuenta
  acciones: jj -1.2 % · sep +0.4 % · on +0.5 % · dic -3.1 % · todo junto -0.19 % (t -0.2, 232)
  cripto: jj +0.6 % · sep -1.8 % · on -0.9 % · dic +0.3 % · todo junto -0.61 % (t -0.9, 4375)
  todo el mercado a la vez (mkt5 ≥ 0,5 %): jj +6.5 % · sep +0.8 % · on +2.5 % · dic +6.0 % · todo junto +3.34 % (t +2.4, 315)
  solo la moneda (|mkt5| < 0,2 %): jj +0.3 % · sep -1.9 % · on -2.0 % · dic -0.2 % · todo junto -1.06 % (t -1.4, 3624)
  ya rebotó ≥ 50 %: jj +2.0 % · sep -0.1 % · on -2.1 % · dic +2.8 % · todo junto +0.35 % (t +0.3, 1534)
  no rebotó (< 10 %): jj +1.6 % · sep -2.2 % · on -3.6 % · dic -2.9 % · todo junto -1.91 % (t -1.0, 640)
  volumen ≥ 20 × lo normal: jj +0.7 % · sep -0.5 % · on -2.9 % · dic +0.3 % · todo junto -0.87 % (t -1.0, 1589)
  volumen < 3 × lo normal: jj -1.3 % · sep +6.2 % · on +5.9 % · dic -0.0 % · todo junto +2.55 % (t +1.2, 680)
  moneda de poco volumen (liq < mediana): jj +0.4 % · sep -2.7 % · on -1.1 % · dic +0.4 % · todo junto -1.07 % (t -1.0, 2299)
  moneda de mucho volumen (liq ≥ mediana): jj +0.8 % · sep -0.7 % · on -0.4 % · dic -0.1 % · todo junto -0.08 % (t -0.1, 2299)
  solo la moneda y poco volumen: jj +0.3 % · sep -3.6 % · on -3.1 % · dic +0.1 % · todo junto -2.08 % (t -1.6, 1700)
  ya venía en ese sentido 24 h (≥ 10 %): jj -4.9 % · sep -6.5 % · on +3.4 % · dic +6.0 % · todo junto -1.15 % (t -0.8, 1168)
  venía al revés 24 h (≥ 10 %): jj +4.9 % · sep +0.7 % · on +0.2 % · dic -5.4 % · todo junto +0.50 % (t +0.4, 1465)
  sacudón grande (≥ 15 %): jj +3.7 % · sep +2.5 % · on +1.0 % · dic +3.2 % · todo junto +2.52 % (t +1.4, 460)
  otro sacudón en 24 h (prev24 ≥ 1): jj +0.6 % · sep -1.7 % · on -0.2 % · dic -1.3 % · todo junto -0.68 % (t -0.8, 3242)
  muchas monedas a la vez (crowd ≥ 5): jj +22.2 % · sep -0.1 % · on -1.3 % · dic +1.9 % · todo junto +0.48 % (t +0.8, 478)
```
r24 y r72 = cambio del precio desde la decisión, en el sentido de la vuelta (> 0 = gana quien aguanta la posición que pilló el sacudón).

**Comprobación de sentido común: ¿es solo que estas monedas bajan siempre?** No. Deriva normal de 72 h de las mismas monedas en un
momento cualquiera (el precio a las 12:00 frente al de tres días después): jun-jul −0,73 %, ago-sep +2,01 %, oct-nov −2,60 %, dic −0,80 %.
Tras una bajada el precio cae más que eso en los cuatro tramos (−8,8 / −3,2 / −4,8 / −4,3 %: de −2,2 a −8,1 puntos de más). Tras una
subida, se desinfla más que eso en los cuatro (de −0,7 a −10,5 puntos; en oct-nov, poco).

**¿Aporta el modelo algo dentro de cada sentido?** Sí, en 7 de 8 casos (r72, modelo entrenado solo con ese sentido):
```
bajadas (aparcado comprado)
  jj: 20 % más alto -7.3 % (mediana -7.8) · 20 % más bajo -22.2 % (mediana -24.8) · todos -8.8 % · peor 20 % en el más alto -26.5 %
  sep: 20 % más alto +1.3 % (mediana +0.5) · 20 % más bajo -12.1 % (mediana -19.0) · todos -3.2 % · peor 20 % en el más alto -12.0 %
  on: 20 % más alto -2.1 % (mediana -5.2) · 20 % más bajo -15.7 % (mediana -20.4) · todos -4.8 % · peor 20 % en el más alto -19.9 %
  dic: 20 % más alto -2.6 % (mediana -2.4) · 20 % más bajo -4.4 % (mediana -8.7) · todos -4.3 % · peor 20 % en el más alto -23.2 %
subidas (aparcado en corto)
  jj: 20 % más alto +23.1 % (mediana +24.3) · 20 % más bajo +3.9 % (mediana +7.7) · todos +11.2 % · peor 20 % en el más alto -0.3 %
  sep: 20 % más alto +10.3 % (mediana +18.6) · 20 % más bajo -11.0 % (mediana -0.2) · todos +0.1 % · peor 20 % en el más alto -1.2 %
  on: 20 % más alto +11.5 % (mediana +14.9) · 20 % más bajo -4.9 % (mediana +2.9) · todos +3.3 % · peor 20 % en el más alto -8.9 %
  dic: 20 % más alto +5.9 % (mediana +9.4) · 20 % más bajo +6.9 % (mediana +4.6) · todos +5.1 % · peor 20 % en el más alto -27.2 %
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Gana la regla nueva, en los cuatro tramos. La parte A no cuenta (fallo de la regla, no del mercado).
2. **¿Sentido común?** Sí, y coincide con la literatura: las subidas bruscas de monedas pequeñas se desinflan (pump), y las bajadas
   bruscas siguen (Springer 2024: el salto sigue el mismo día; Lee y Wang 2024). Lo que no sale es la regla «solo la moneda y poco
   volumen revierte» (Bianchi 2022), medida a 1 día en carteras: con estos sacudones de 60 s da lo contrario o nada.
3. **¿Cuántos casos?** Miles (2.417 bajadas y 2.190 subidas). Pero las medias las mueven las colas (las peores bajadas, −20 a −25 %).
4. **Escéptico:** «son sacudones del mercado, no nuestras posiciones: nuestro golpe medio llega horas después de entrar, no en 60 s».
   Es la duda principal. Se responde simulando la regla en la v16 (mm-cortar-largos-sacudon).
5. **¿Qué haría falta?** Ver si en la v16 cerrar los largos tras una bajada brusca mejora el resultado y la fiabilidad con el verificador.
   Si pasa, usar el modelo (no solo el sentido) para decidir qué largos cerrar y qué cortos aguantar.


**Nota del investigador (29-12, §165):** las t de este apartado cuentan cada sacudón como independiente y salen infladas. En Binance, el año anterior la moneda
**subió** de media tras los dos tipos de sacudón; solo la mediana sigue bajando.


## 159. La v16 cerrando lo comprado tras una bajada brusca (mm-cortar-largos-sacudon, 28-12-2026) — empate en contra de la fiabilidad: es un seguro

Regla fijada antes de simular (de §158): comprado y el precio medio cae ≥ 5 % desde el máximo de 60 s → cierre a mercado a los 300 s;
los cortos se aguantan como en la v16. Simulador fijo con `MM_SHOCK_CUT_LONG=1`, cuatro tramos (1 = jun-jul, 2 = ago-sep, 3 = oct-nov,
4 = dic), contra la misma v16.

```
Verificador: corte frente a v16
1. Capital final: diferencia total +21.02 $; la variante gana en 2 de 4 tramos, y en 9 de 16 fases
  tramo 1: v16 -5.92 · corte +15.88 · diferencia +21.80 (fases: +19.1 +21.2 +22.6 +24.3)
  tramo 2: v16 +17.33 · corte +16.75 · diferencia -0.59 (fases: -0.9 -0.8 +0.0 -0.7)
  tramo 3: v16 +21.12 · corte +19.99 · diferencia -1.13 (fases: +0.2 -1.6 -1.5 -1.5)
  tramo 4: v16 +0.04 · corte +0.98 · diferencia +0.94 (fases: +1.0 +0.9 +0.9 +1.0)
2. Ruido: la diferencia cambia de un tramo a otro ±11.07 $; t de la diferencia por tramos +0.95 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (LAB-USDT-SWAP, +21.65 $): queda -0.82 $ en operaciones cerradas → CAMBIA DE SIGNO
4. Sin el día que más aporta (2026-07-13, +21.65 $): queda -0.82 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 11 solo en v16 (10 con pérdida) y 494 solo en corte (21 con pérdida)
6. Por días: t 3.36 → 2.72 · peor día -2.59 → -2.60 · caída -5.12 → -5.11
7. Diferencia día a día: 199 días, t +0.96 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia depende de una sola moneda (LAB-USDT-SWAP); la diferencia depende de un solo día (2026-07-13); la diferencia no se repite con claridad (t por tramos +0.95, día a día +0.96).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Empata, en contra de la fiabilidad: +21,02 $ en total, pero +21,80 $ salen de junio-julio, y de ellos
   +21,65 $ de un solo suceso (LAB el 13-07, que la v16 aguantaba hasta el stop del 40 %). En los otros tramos cuesta −0,6 y −1,1 $
   (ago-sep y oct-nov) o gana +0,9 $ (dic). La t por días baja de 3,36 a 2,72.
2. **¿Sentido común?** Sí: es un **seguro**. Paga mucho en la catástrofe (junio-julio pasa de −5,92 $ a +15,88 $: al salir a tiempo
   la cuenta conserva el capital y sigue operando, 1.122 operaciones maker frente a 678) y cuesta poco el resto del tiempo (cada corte
   vende con pérdida algo que a veces habría vuelto).
3. **¿Cuántos casos?** Pocos: 1-2 cortes por fase y tramo. La ganancia descansa en un suceso.
4. **Escéptico:** «un seguro que solo se ha cobrado una vez en 200 días». Cierto; pero los desplomes como LAB son justo el riesgo que
   mató a la v10 y a la v11 (−20 %), y §158 dice con miles de casos que tras una bajada brusca el precio sigue cayendo de media.
5. **¿Qué haría falta?** Abaratar el seguro: cerrar solo los largos que el modelo de §158 ve peor (el 20-40 % con menos nota), y aguantar
   el resto. Es el siguiente paso (`mm-cortar-largos-modelo`), con una regla fijada antes.

**Decisión:** no va a papel por sí solo (el verificador dice «empate en contra de la fiabilidad»); se le enseñan las cifras al usuario.


## 160. El seguro más barato: cerrar solo las bajadas que el modelo ve peor (mm-cortar-largos-modelo, 28/29-12-2026) — sale igual que el entero

Pedido por el usuario («Prueba seguro barato»). Regla fijada antes: para cada tramo, el modelo de §158 entrenado solo con las bajadas de
los otros tres tramos; se cierra si su predicción queda en el 40 % peor (umbral sacado del entreno); el resto se aguanta como la v16; un
sacudón sin episodio emparejado (≤ 90 s, misma moneda) se cierra como en §159. Fuera de muestra el modelo separa bien los sacudones del
mercado (r72 de los que cerraría −7,5 a −12,3 %; de los que aguantaría −6,2 a +1,4 %).

Frente a la v16:
```
Verificador: barato frente a v16
1. Capital final: diferencia total +20.31 $; la variante gana en 2 de 4 tramos, y en 6 de 16 fases
  tramo 1: v16 -5.92 · barato +15.88 · diferencia +21.80 (fases: +19.1 +21.2 +22.6 +24.3)
  tramo 2: v16 +17.33 · barato +16.75 · diferencia -0.59 (fases: -0.9 -0.8 +0.0 -0.7)
  tramo 3: v16 +21.12 · barato +19.99 · diferencia -1.13 (fases: +0.2 -1.6 -1.5 -1.5)
  tramo 4: v16 +0.04 · barato +0.27 · diferencia +0.23 (fases: +0.0 +0.0 +0.9 +0.0)
2. Ruido: la diferencia cambia de un tramo a otro ±11.16 $; t de la diferencia por tramos +0.91 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (LAB-USDT-SWAP, +21.65 $): queda -1.57 $ en operaciones cerradas → CAMBIA DE SIGNO
4. Sin el día que más aporta (2026-07-13, +21.65 $): queda -1.57 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 8 solo en v16 (6 con pérdida) y 490 solo en barato (15 con pérdida)
6. Por días: t 3.36 → 2.69 · peor día -2.59 → -2.60 · caída -5.12 → -5.11
7. Diferencia día a día: 199 días, t +0.93 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia depende de una sola moneda (LAB-USDT-SWAP); la diferencia depende de un solo día (2026-07-13); la diferencia viene de 21 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.91, día a día +0.93).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.
```
Frente al seguro entero (§159):
```
Verificador: barato frente a entero
1. Capital final: diferencia total -0.71 $; la variante gana en 0 de 4 tramos, y en 0 de 16 fases
  tramo 1: entero +15.88 · barato +15.88 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 2: entero +16.75 · barato +16.75 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 3: entero +19.99 · barato +19.99 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 4: entero +0.98 · barato +0.27 · diferencia -0.71 (fases: -1.0 -0.9 -0.0 -1.0)
2. Ruido: la diferencia cambia de un tramo a otro ±0.35 $; t de la diferencia por tramos -1.00 (con 4 tramos, hace falta ≥ 2 para no ser empate)
```

**Por qué sale igual:** el simulador solo corta ~10 sucesos distintos en 200 días. En junio-julio el modelo habría cerrado todos (LAB,
TRUTH y RE: acierta). Lo que cuesta el seguro en ago-sep y oct-nov son dos sucesos (KII el 28-09 y SECZ el 11-11) que el modelo no puede
juzgar: no tienen 72 h de datos detrás o caen cerca del corte del tramo, y la regla los cierra por defecto. En diciembre el modelo habría
aguantado CP (ya a −32 % a los 5 minutos) y eso cuesta −0,71 $ (falla).

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Frente a la v16, el mismo empate en contra de la fiabilidad que §159; frente al seguro entero, igual en
   tres tramos y −0,71 $ en diciembre.
2. **¿Sentido común?** Sí: el modelo se entrena con miles de sacudones del mercado, pero aquí decide sobre ~10 nuestros.
3. **¿Cuántos casos?** ~10 sucesos: no se distingue nada del azar. El modelo no puede demostrar que abarata el seguro.
4. **Escéptico:** «para un seguro que salta 10 veces en 200 días, sobra el modelo». De acuerdo: el seguro entero es más sencillo.
5. **¿Qué haría falta?** Más sucesos: con papel en vivo y el tramo de enero. Y, para el coste, mirar los casos que se cierran por
   defecto (KII, SECZ): es lo que de verdad cuesta.

**Decisión:** el seguro entero (§159) es igual de bueno y más sencillo. Va al usuario con las cifras: ¿a papel como v23?


## 161. ¿Ayuda el interés abierto (OI) de Binance a prever qué pasa tras un sacudón? (mm-oi-sacudon, 29-12-2026) — no pasa

Regla fijada antes de bajar los datos: los mismos 4.607 sacudones y el mismo modelo de §158, con y sin cuatro variables del OI de Binance
(`research/mm_golpes/oi.py`: cambio del OI en la hora antes, cambio entre antes del sacudón y la decisión, ratio de los takers y ratio de
los grandes traders; solo filas publicadas antes de decidir). Pasa si mejora la diferencia entre el 20 % con más nota y el 20 % con menos
en ≥ 3 de 4 tramos y en la media. Hay datos de Binance para el 84-87 % de los sacudones (3.938 archivos diarios).

```
jj: 1099 sacudones · con datos de Binance 922 (84 %) · oi_post mediana -0.31 %
sep: 1449 sacudones · con datos de Binance 1243 (86 %) · oi_post mediana -0.35 %
on: 1208 sacudones · con datos de Binance 1033 (86 %) · oi_post mediana -0.03 %
dic: 851 sacudones · con datos de Binance 737 (87 %) · oi_post mediana -0.16 %
jj: diferencia r72 (20 % alto − 20 % bajo) sin OI +32.69 pt · con OI +29.34 pt
sep: diferencia r72 (20 % alto − 20 % bajo) sin OI +15.68 pt · con OI +16.50 pt
on: diferencia r72 (20 % alto − 20 % bajo) sin OI +18.23 pt · con OI +13.71 pt
dic: diferencia r72 (20 % alto − 20 % bajo) sin OI +11.65 pt · con OI +12.93 pt
media: sin OI +19.56 pt · con OI +18.12 pt
VEREDICTO: NO PASA (mejora en 2 de 4 tramos)
  OI baja en el sacudón (oi_post ≤ −2 %), bajadas: 390 casos · r72 por tramo -11.6 / +3.8 / -10.0 / -6.6
  OI baja en el sacudón (oi_post ≤ −2 %), subidas: 244 casos · r72 por tramo +16.6 / -2.2 / +20.5 / +7.8
  OI sube en el sacudón (oi_post ≥ +2 %), bajadas: 233 casos · r72 por tramo -7.8 / -7.1 / -13.5 / -6.8
  OI sube en el sacudón (oi_post ≥ +2 %), subidas: 310 casos · r72 por tramo +11.3 / -1.9 / -4.6 / +3.0
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Empata o pierde: mejora en 2 de 4 tramos y la media baja (+19,56 → +18,12 puntos). El modelo ya sabe casi
   todo lo que dice el OI (con el volumen, la tendencia y el mercado).
2. **¿Sentido común?** Las reglas sencillas sí van en el sentido de la literatura: **una bajada brusca con el OI subiendo (posiciones
   nuevas en corto) sigue cayendo en los cuatro tramos** (−7,8 / −7,1 / −13,5 / −6,8 %, 233 casos), más que la media de las bajadas
   (−5,2 %). Una subida con el OI cayendo (cortos liquidados) se desinfla en 3 de 4. Pero esto se ha visto después de mirar: es una
   hipótesis, no un resultado.
3. **¿Cuántos casos?** 233 y 244: suficientes para la hipótesis, no para dar por bueno un filtro mirado a posteriori.
4. **Escéptico:** «con 8 cortes mirados a la vez, que uno salga 4 de 4 es fácil». Cierto: por eso se apunta como hipótesis.
5. **¿Qué haría falta?** Comprobarla con datos nuevos (el tramo de enero, con la regla ya fijada: bajada con oi_post ≥ +2 % → r72 < 0 en
   enero). Y para el seguro de la v23: saltaría menos veces si solo saltara con el OI subiendo, pero con ~10 casos en 200 días no se
   puede probar; queda para cuando haya más. El OI en vivo lo tendría la grabadora (tarea apuntada).


## 162. Cerrar lo aparcado con una orden límite que baja poco a poco (mm-salida-limite-baja, 29-12-2026) — empata, sin mejorar

Lo que hacen los profesionales según `docs/direccion_aparcadas.md`: no esperar al empate, sino aceptar una pérdida pequeña si el
mercado la ofrece. Regla fijada antes, dos variantes: **L1** = desde las 24 h hasta los 7 días el precio de cierre baja en línea recta
del empate al stop (−40 %); **L2** = de las 24 h a las 72 h baja del empate a −10 % y se queda ahí. Sigue siendo una orden límite (maker).

L1:
```
Verificador: L1 frente a v16
1. Capital final: diferencia total -5.65 $; la variante gana en 2 de 4 tramos, y en 5 de 16 fases
  tramo 1: v16 -5.92 · L1 -5.52 · diferencia +0.41 (fases: -2.4 +1.3 +1.2 +1.6)
  tramo 2: v16 +17.33 · L1 +15.80 · diferencia -1.54 (fases: -1.7 -0.8 -0.8 -2.9)
  tramo 3: v16 +21.12 · L1 +21.45 · diferencia +0.34 (fases: +1.2 -0.5 +1.2 -0.5)
  tramo 4: v16 +0.04 · L1 -4.81 · diferencia -4.85 (fases: -2.9 -9.1 -4.0 -3.5)
2. Ruido: la diferencia cambia de un tramo a otro ±2.46 $; t de la diferencia por tramos -1.15 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (BB-USDT-SWAP, -1.81 $): queda -5.45 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-20, -1.81 $): queda -5.46 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 20 solo en v16 (14 con pérdida) y 47 solo en L1 (26 con pérdida)
6. Por días: t 3.36 → 2.86 · peor día -2.59 → -2.56 · caída -5.12 → -3.72
7. Diferencia día a día: 199 días, t -1.93 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos -1.15, día a día -1.93).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```
L2:
```
Verificador: L2 frente a v16
1. Capital final: diferencia total -2.27 $; la variante gana en 2 de 4 tramos, y en 5 de 16 fases
  tramo 1: v16 -5.92 · L2 -4.61 · diferencia +1.32 (fases: -0.9 +2.2 +1.9 +2.1)
  tramo 2: v16 +17.33 · L2 +16.12 · diferencia -1.22 (fases: -1.3 -1.3 -0.1 -2.2)
  tramo 3: v16 +21.12 · L2 +21.49 · diferencia +0.37 (fases: +1.2 -0.4 +1.2 -0.5)
  tramo 4: v16 +0.04 · L2 -2.70 · diferencia -2.73 (fases: -1.1 -6.0 -2.1 -1.8)
2. Ruido: la diferencia cambia de un tramo a otro ±1.78 $; t de la diferencia por tramos -0.64 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (BB-USDT-SWAP, -1.81 $): queda -1.88 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-20, -1.81 $): queda -1.88 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 22 solo en v16 (14 con pérdida) y 43 solo en L2 (26 con pérdida)
6. Por días: t 3.36 → 3.12 · peor día -2.59 → -2.56 · caída -5.12 → -3.08
7. Diferencia día a día: 199 días, t -1.14 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos -0.64, día a día -1.14).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Empatan las dos, pero hacia abajo: −5,65 $ y −2,27 $ en total; la t por días baja (3,36 → 2,86 y
   3,12). Lo único mejor es la caída máxima (−5,12 → −3,72 y −3,08 $).
2. **¿Sentido común?** Sí: el 80 % de lo aparcado acaba volviendo (§158); vender antes con pérdida cuesta en esos casos más de lo que
   ahorra en los pocos que no vuelven. En junio-julio (LAB) ayuda poco porque LAB cayó de golpe, no poco a poco.
3. **¿Cuántos casos?** Cambian 43-47 operaciones; descansa en pocas.
4. **Escéptico:** «es pagar para tener una caída algo menor». Sí.
5. **¿Qué haría falta?** Que la orden baje solo en las posiciones que no van a volver: es la misma pregunta que §158-§160, y con el
   seguro de la v23 lo peor (las caídas bruscas) ya está cubierto. Combinarlo con la v23 queda apuntado como idea, no como prueba de hoy.

**Decisión:** el verificador dice EMPATA y los empates van a papel, pero ganan menos que la v16 y bajan la fiabilidad por días; se le
pregunta al usuario antes de ponerlas (L2 sería la elegida por la regla: mejor t).


## 163. La puerta de la v21 con el spread de 10 pb de la v22 (mm-v21-v22-juntas, 29-12-2026) — empata, con el doble de caída

Regla fijada antes: simulador como la v21 de §151 (X1, puerta con umbral 2) más `MM_MIN_INNER_BP=10`, cuatro tramos, contra la v21
y contra la v16.

Frente a la v21:
```
Verificador: v24 frente a v21
1. Capital final: diferencia total +1.41 $; la variante gana en 2 de 4 tramos, y en 10 de 16 fases
  tramo 1: v21 -5.50 · v24 -10.74 · diferencia -5.24 (fases: +2.1 -6.2 -10.7 -6.1)
  tramo 2: v21 +17.03 · v24 +22.77 · diferencia +5.74 (fases: +3.1 +3.7 +9.1 +7.0)
  tramo 3: v21 +17.79 · v24 +24.15 · diferencia +6.37 (fases: +14.3 +1.3 +6.3 +3.6)
  tramo 4: v21 +0.57 · v24 -4.89 · diferencia -5.45 (fases: -16.1 -7.1 +5.4 -4.1)
2. Ruido: la diferencia cambia de un tramo a otro ±6.59 $; t de la diferencia por tramos +0.11 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (BREV-USDT-SWAP, +2.33 $): queda +2.62 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-12-03, +2.32 $): queda +2.63 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 3176 solo en v21 (15 con pérdida) y 6836 solo en v24 (45 con pérdida)
6. Por días: t 3.69 → 3.73 · peor día -2.59 → -5.01 · caída -4.66 → -10.07
7. Diferencia día a día: 199 días, t +0.53 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos +0.11, día a día +0.53).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```
Frente a la v16:
```
Verificador: v24 frente a v16
1. Capital final: diferencia total -1.27 $; la variante gana en 2 de 4 tramos, y en 9 de 16 fases
  tramo 1: v16 -5.92 · v24 -10.74 · diferencia -4.82 (fases: +2.1 -5.3 -9.6 -6.5)
  tramo 2: v16 +17.33 · v24 +22.77 · diferencia +5.44 (fases: +2.9 +3.2 +8.7 +7.0)
  tramo 3: v16 +21.12 · v24 +24.15 · diferencia +3.04 (fases: +11.0 -2.1 +3.0 +0.3)
  tramo 4: v16 +0.04 · v24 -4.89 · diferencia -4.93 (fases: -15.6 -6.3 +5.8 -3.5)
2. Ruido: la diferencia cambia de un tramo a otro ±5.35 $; t de la diferencia por tramos -0.12 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (UB-USDT-SWAP, -4.89 $): queda +7.14 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-06-16, -5.01 $): queda +7.26 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 3199 solo en v16 (17 con pérdida) y 6873 solo en v24 (45 con pérdida)
6. Por días: t 3.36 → 3.73 · peor día -2.59 → -5.01 · caída -5.12 → -10.07
7. Diferencia día a día: 199 días, t +0.23 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos -0.12, día a día +0.23).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** Empata con las dos (±1,4 $ en total), pero **la caída máxima se duplica** (−4,66/−5,12 → −10,07 $) y el
   peor día pasa de −2,59 a −5,01 $. La t por días sube un poco (3,69 → 3,73).
2. **¿Sentido común?** Sí: con 10 pb entra el doble de veces (6.800 operaciones más) y la puerta no compensa los golpes de más:
   junio-julio y diciembre salen peor; ago-sep y oct-nov, mejor.
3. **¿Cuántos casos?** Muchas operaciones, pero la diferencia la marcan ~45 golpes.
4. **Escéptico:** «mismo dinero con el doble de susto». Sí.
5. **¿Qué haría falta?** Que la puerta fuera más exigente con 10 pb, o sumar el seguro de la v23 (los golpes de jun-jul y dic son
   caídas bruscas). No se prueba hoy para no multiplicar variantes.

**Decisión:** el verificador dice EMPATA, pero la fiabilidad (caída y peor día) empeora claramente, y el usuario prefiere la fiabilidad.
La v22 sola ya está en papel. **Propuesta: no ponerla en papel**; se le pregunta al usuario.


## 164. Sensibilidad del seguro de la v23 (29-12-2026): el resultado no depende de los números exactos

Para saber si §159 es un golpe de suerte con «5 % y 300 s», no para elegir otros números (la v23 ya está en papel con 5 %/300 s):
el mismo simulador con caída del 4 % y del 7 % (espera 300 s), y con espera de 60 s y de 900 s (caída 5 %). Frente a la misma v16:

```
p4:
1. Capital final: diferencia total +12.91 $; la variante gana en 1 de 4 tramos, y en 5 de 16 fases
  tramo 1: v16 -5.92 · p4 +14.05 · diferencia +19.97 (fases: +17.2 +19.3 +20.6 +22.7)
  tramo 2: v16 +17.33 · p4 +15.30 · diferencia -2.04 (fases: -1.2 -3.9 -1.9 -1.2)
  tramo 3: v16 +21.12 · p4 +19.97 · diferencia -1.15 (fases: +0.2 -1.6 -1.6 -1.5)
  tramo 4: v16 +0.04 · p4 -3.84 · diferencia -3.88 (fases: -1.5 -10.1 -0.5 -3.5)
6. Por días: t 3.36 → 2.66 · peor día -2.59 → -2.61 · caída -5.12 → -5.11
p7:
1. Capital final: diferencia total +22.98 $; la variante gana en 2 de 4 tramos, y en 8 de 16 fases
  tramo 1: v16 -5.92 · p7 +16.33 · diferencia +22.26 (fases: +19.1 +22.1 +23.4 +24.4)
  tramo 2: v16 +17.33 · p7 +17.33 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 3: v16 +21.12 · p7 +21.12 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 4: v16 +0.04 · p7 +0.76 · diferencia +0.73 (fases: +1.0 +0.9 +0.0 +1.0)
6. Por días: t 3.36 → 2.81 · peor día -2.59 → -2.60 · caída -5.12 → -4.72
w60:
1. Capital final: diferencia total +20.59 $; la variante gana en 2 de 4 tramos, y en 9 de 16 fases
  tramo 1: v16 -5.92 · w60 +15.92 · diferencia +21.84 (fases: +18.7 +21.7 +23.1 +23.9)
  tramo 2: v16 +17.33 · w60 +16.45 · diferencia -0.88 (fases: -1.3 -1.1 +0.0 -1.1)
  tramo 3: v16 +21.12 · w60 +19.85 · diferencia -1.27 (fases: +0.2 -1.8 -1.7 -1.7)
  tramo 4: v16 +0.04 · w60 +0.93 · diferencia +0.89 (fases: +1.0 +0.9 +0.7 +1.0)
6. Por días: t 3.36 → 2.75 · peor día -2.59 → -2.61 · caída -5.12 → -4.65
w900:
1. Capital final: diferencia total +21.25 $; la variante gana en 2 de 4 tramos, y en 10 de 16 fases
  tramo 1: v16 -5.92 · w900 +15.31 · diferencia +21.24 (fases: +18.4 +20.9 +22.3 +23.4)
  tramo 2: v16 +17.33 · w900 +17.29 · diferencia -0.04 (fases: -0.2 -0.0 +0.0 +0.0)
  tramo 3: v16 +21.12 · w900 +20.05 · diferencia -1.07 (fases: +0.2 -1.5 -1.5 -1.4)
  tramo 4: v16 +0.04 · w900 +1.17 · diferencia +1.13 (fases: +1.2 +1.2 +0.9 +1.2)
6. Por días: t 3.36 → 2.81 · peor día -2.59 → -2.60 · caída -5.12 → -4.89
```
Con 5 %/300 s (§159): +21,02 $ en total, t por días 2,72, caída −5,11 $.

**Lectura:** las cinco versiones salvan junio-julio (+20 a +22 $: salen todas a tiempo de LAB) y cuestan poco en el resto. El seguro
**no es frágil**: el beneficio no depende del número exacto. Lo que cambia es el coste: con 4 % salta más y cuesta −2 a −4 $ en
ago-sep y diciembre; con 7 % no salta nunca en ago-sep ni oct-nov (coste 0) y sigue salvando junio-julio y diciembre. Es tentador
pasar al 7 %, pero sería elegir mirando los mismos datos: queda como regla fijada para comprobar con el tramo de enero
(7 % frente a 5 %; si el 7 % no pierde en enero, se cambia la v23).

**Antes de contar el resultado:** (1) no es una prueba de ganar o perder sino de solidez: sólido. (2) Sentido común: sí; un seguro
que salta antes cuesta más. (3) Pocos sucesos (~10), lo mismo que en §159. (4) Escéptico: «sigue siendo un solo suceso (LAB)».
Cierto: lo que cambia es que ya no depende de afinar los números. (5) Para saber más hacen falta más sucesos (enero, papel).


## 165. Corto de 72 h tras un sacudón: la revelación de §158, como operación y en otros meses (29-12-2026) — `research/sacudon_corto.py`

Regla fijada antes de bajar datos (commit 940886a, idea `sacudon-corto-72h`). 150 perpetuos de Binance al azar, retirados incluidos, de junio de 2025
a mayo de 2026 (§158 empieza el 10-06-2026). Suceso: una vela de 1 minuto cierra a ≥ 5 % de la anterior. Entrada 5 minutos después, salida a las 72 h,
corto en la moneda y largo en BTC. 52 pb de costes en total y funding real. t agrupada por semanas.

| | sucesos | moneda a 72 h: media / mediana | liquidados | neta ×1 (t) | mitades | control | diferencia (t) |
|---|---|---|---|---|---|---|---|
| **A. Tras bajada** (seguirla) | 658 | +15,76 % / −0,32 % | 72 | **−11,32 % (−1,4)** | −18,26 / −1,90 % | +0,36 % | −11,80 % (−1,4) |
| **B. Tras subida** (devolución) | 472 | +3,70 % / −5,01 % | 32 | **−2,79 % (−1,6)** | −3,22 / −2,41 % | +0,55 % | −2,71 % (−1,6) |
| A sin el 10 y el 11-10-2025 (visto después) | 559 | +1,17 % / −2,10 % | 18 | −1,90 % (−1,7) | −1,89 / −1,90 % | +0,35 % | −2,29 % (−2,2) |

**NO PASAN**, ni A ni B: pierden en las dos mitades y van peor que entrar en un momento cualquiera.

**¿Y §158?** Medido como allí (todos los sacudones, sin costes), movimiento medio de la moneda en 72 h:

| | tras bajada | tras subida |
|---|---|---|
| §158: OKX, 10-06 a 25-12-2026 | −5,2 % (2.417) | −4,5 % (2.190) |
| Esta prueba, Binance, 10-06 a 27-11-2026 (diagnóstico) | −0,8 % (730; t −0,3; mediana −3,9 %) | −2,3 % (592; t −0,6; mediana −8,5 %) |
| Esta prueba, Binance, jun 2025 a may 2026 | **+9,2 %** (1.514; t +1,3; mediana −2,1 %) | **+2,8 %** (1.154; t +0,7; mediana −6,0 %) |

- Las t de §158 (−6,3 y +4,6) cuentan cada sacudón como independiente (`rebote.py`, línea 306). Muchos caen el mismo día y sus 72 h se pisan. Agrupando
  por semanas, en casi los mismos meses, mi muestra da −0,3 y −0,6.
- Lo que sí se repite es la **mediana**: la moneda típica acaba más abajo, en los dos sentidos y en los dos periodos. La media la deciden unas pocas que se disparan.
- No es una réplica exacta: otro exchange, 150 monedas y velas de 1 minuto en vez de segundos. Desmiente la seguridad de §158, no demuestra lo contrario.

**Lo que importa para la v23 (el seguro).** El 10-10-2025 cayó todo el mercado a la vez. De las 99 bajadas bruscas de ese día en la muestra, 91 acabaron más arriba
a las 72 h (mediana +97 %). El seguro de la v23 vende a los 5 minutos: en un día así vendería en el suelo. Los cuatro tramos del simulador no tienen un
día como ese. El seguro sigue sostenido por un solo suceso (LAB, §159), y el apoyo «con miles de casos» de §158 es más débil de lo escrito.

**Antes de contar el resultado.** (1) Pierde, aunque no con claridad (t −1,4 y −1,6). (2) Tiene sentido: es la forma de siempre, el corto acierta a menudo
(61 % en B) y unas pocas subidas se lo comen (§83, §100, §102). (3) Hay 1.130 sucesos, pero solo 53 semanas, y un día trae 99 de los 658 de A. (4) Escéptico: «un solo
día hunde A». Cierto, pero sin él también pierde. (5) Qué haría falta: separar la caída de una moneda sola de la de todo el mercado (`seguro-caida-general`).

**Cuatro preguntas.** (1) ¿Otra estrategia? Comprar tras una caída general es otra apuesta, y descansa en un día: no se propone. (2) ¿Señal? Sí: cuántas monedas
caen a la vez, como permiso del seguro de la v23. (3) No es poco: es negativo. (4) ¿Cambia? §158 salió mejor en 2026 que mi muestra en 2025; el tramo de enero lo dirá.

**Límites.** Favorece a la idea: 13 pb por lado es poco cinco minutos después de un sacudón. La perjudica: liquidar en cuanto el máximo sube un 95 % (los 72 y
32 casos cuentan −100 %). La muestra de 150 se sacó de 698 perpetuos.


## 166. ¿Paga aguantar cuando el miedo está caro? BTC y S&P 500 (29-12-2026) — `research/prima_miedo.py`

Reglas fijadas antes de cruzar señal y precios (commit 940886a). Señal: lo que cobran las opciones (DVOL de Deribit o VIX) menos la volatilidad real
reciente. Dentro la semana siguiente si supera su mediana de 52 semanas; si no, fuera.

| | semanas | señal alta | señal baja | diferencia (t) | mitades | Sharpe neto frente a siempre largo | señales desplazadas que supera |
|---|---|---|---|---|---|---|---|
| **BTC** (`prima-miedo-btc`) | 247 | +0,16 % | +0,06 % | +0,10 % (0,1) | +0,59 / −0,33 % | 0,04 frente a 0,11 | 55 % |
| **S&P 500** (`prima-miedo-bolsa`), 1991-2026 | 1.877 | +0,22 % | +0,17 % | +0,05 % (0,5) | +0,04 / +0,06 % | 0,50 frente a 0,61 | 70 % |
| ETH (informativo) | 247 | +0,23 % | −0,22 % | +0,46 % (0,4) | +0,42 / +0,52 % | 0,08 frente a −0,01 | 64 % |

**NO PASAN.** Con una semana de retraso el signo se da la vuelta en BTC (−0,31 %) y en el S&P 500 (−0,12 %).

**Antes de contar el resultado.** (1) Empate con cero. (2) Tiene sentido: el artículo original lo ve a tres meses, no a una semana. (3) 1.877 semanas en bolsa:
suficientes para ver un efecto grande, y no está. En BTC son 247: ahí solo se vería algo enorme. (4) Escéptico: «a tres meses sería otra cosa». Puede,
pero con 36 años son unos 140 trimestres sin solaparse, y elegir el plazo ahora sería elegir a la vista del resultado. (5) Qué haría falta: nada barato.

**Cuatro preguntas.** (1) ¿Otra estrategia? El VIX alto ya se usa en SOXL y LITE (§41), con otra señal (el VIX frente a su media). (2) ¿Dato? El DVOL se lee
gratis y desde 2021: puede servir para el tamaño de las posiciones. (3) Es poco también en porcentaje. (4) ¿Cambia? En BTC, repetir solo con años de datos.

**Límites.** En bolsa se decide y se compra al mismo cierre, y no hay dividendos ni interés del dinero parado: afecta poco a la diferencia. El funding de
diciembre de 2026 cuenta como cero (2 semanas).


**Decisión del usuario (29-12):** §162 (L1, L2) y §163 (v21 con 10 pb) se quedan fuera de papel: empatan pero empeoran la fiabilidad.


## 167. ¿Debe callarse el seguro de la v23 cuando cae todo el mercado? (seguro-caida-general, 29-12-2026) — no pasa la regla, pero apunta en el mismo sentido en los dos periodos

Idea del investigador (§165): el 10-10-2025 cayó todo a la vez y casi todo rebotó; el seguro habría vendido en el suelo. El historial
con libro de OKX solo llega al 10-06-2026, así que octubre de 2025 no cabe en el simulador: se mide como suceso con las velas de 1 min
de Binance (la misma muestra de 150 monedas de §165; `research/mm_golpes/seguro_general.py`). Regla fijada antes de mirar: caída
general = BTC a ≤ −1 % de su máximo de los 5 min anteriores; valor de no vender = lo que se mueve la moneda de 6 min después a 72 h.
PASA si en jun 2025–may 2026 las bajadas con caída general suben > +0,13 % con t por días ≥ 2 y en las dos mitades, y en jun-nov 2026
la media no es < −1 %.

Jun 2025 – may 2026:
```
bajadas bruscas: 1820 en 325 días · con caída general (BTC ≤ −1 % en 5 min): 255 en 13 días
  caída general: 255 · 72 h media +43.75% (t por días +1.47) · mediana +17.57% · suben 73 % · 24 h media +27.47% · mitades +53.33% (206) / +3.45% (49)
  solo la moneda: 1565 · 72 h media +1.42% (t por días -0.65) · mediana -4.96% · suben 39 % · 24 h media +1.31% · mitades +7.64% (789) / -4.91% (776)
  días con caída general (bajadas, media 72 h): 2025-08-14 +11.1% (13) · 2025-09-22 +0.3% (19) · 2025-10-10 +86.7% (126) · 2025-10-16 -24.2% (2) · 2025-11-03 -1.2% (33) · 2025-11-21 -0.4% (13) · 2026-01-19 +6.5% (4) · 2026-01-31 -0.5% (32) · 2026-02-05 +22.4% (2) · 2026-02-06 +18.0% (5) · 2026-04-16 +7.8% (1) · 2026-05-17 +3.1% (4) · 2026-05-23 +5.4% (1)
  caída general sin el 10/11-10-2025: 129 · media +1.76% (t por días +1.20) · mediana -0.36%
```
Jun – nov 2026 (diagnóstico de la segunda condición):
```
bajadas bruscas: 887 en 165 días · con caída general (BTC ≤ −1 % en 5 min): 74 en 6 días
  caída general: 74 · 72 h media +2.26% (t por días +2.12) · mediana +1.26% · suben 54 % · 24 h media -3.75% · mitades +1.67% (65) / +6.45% (9)
  solo la moneda: 813 · 72 h media -1.98% (t por días -0.27) · mediana -5.58% · suben 37 % · 24 h media -1.98% · mitades -3.07% (386) / -1.00% (427)
  días con caída general (bajadas, media 72 h): 2026-06-25 +22.6% (2) · 2026-08-22 +1.0% (63) · 2026-09-04 +4.0% (4) · 2026-10-07 +19.2% (2) · 2026-10-15 -1.0% (2) · 2026-11-08 +5.6% (1)
  caída general sin el 10/11-10-2025: 74 · media +2.26% (t por días +2.12) · mediana +1.26%
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** **No pasa** la regla: la t por días es +1,47 (pide ≥ 2). Se cumplen las otras condiciones: sube en las dos
   mitades (+53 % y +3,5 %) y en 2026 sube +2,26 % (t +2,12).
2. **¿Sentido común?** Sí, y en el mismo sentido en los dos periodos: tras una bajada brusca **con todo el mercado cayendo**, la moneda
   sube de media en 72 h (+43,8 % con el 10-10; +1,8 % sin él; +2,3 % en 2026). Tras una bajada **de la moneda sola**, la mediana se queda
   en −5 % en los dos periodos: ahí el seguro acierta.
3. **¿Cuántos casos?** Pocos días: 13 y 6 (329 bajadas, pero caen a la vez). Uno solo, el 10-10-2025, pesa la mitad.
4. **Escéptico:** «es un día». Sin él la media sigue a favor (+1,8 %), pero la mediana es −0,4 %: a favor de callarse, aunque por poco.
5. **¿Qué haría falta?** Más días de caída general (hay ~1 al mes).

**Comprobación en el simulador (hecha después, corrige lo que había escrito antes de mirar):** de los cortes del seguro en los cuatro
tramos, los de junio-julio (LAB, TRUTH y RE), ago-sep (KII), oct-nov (SECZ) y dos de diciembre (TRUTH, UP) llegan con BTC quieto
(−0,0 a −0,15 %). Pero **CP, el 04-12-2026 a las 23:07, llega con BTC a −6,4 %: una caída general**. Ahí el seguro acertó (CP ya iba a
−32 % y siguió): con la excepción, la v23 lo habría aguantado como la v16. Es lo mismo que pasó con el seguro barato de §160: −0,71 $ en
diciembre. Así que, de dos caídas generales que conocemos bien, en una (10-10-2025) callarse habría sido mucho mejor y en otra
(04-12-2026, CP) peor.

**Lectura práctica:** callar el seguro cuando BTC cae ≥ 1 % en 5 min casi nunca se activa (~1 día al mes). De media, esos días vender
sale peor que aguantar, pero no siempre (CP, 04-12-2026), y la regla fijada no lo da por demostrado. Se le pregunta al usuario si
cambiar la v23 (es su estrategia en papel) o esperar a más datos.


## 168. Un escáner que elige más monedas o por margen (mm-escaner-mejor, 29-12-2026) — casi no cambia nada: el cuello de botella es el filtro

Pedido por el usuario («ampliar y mejorar el escáner»). Regla fijada antes, tres variantes sobre la v16: E6 = 6 monedas por volumen;
EM = 3 monedas por margen (spread − 2σ); E6M = 6 por margen. Mismo filtro (≥ 12 pb, ≥ 5 M$).

```
Verificador: E6 frente a v16
1. Capital final: diferencia total -0.14 $; la variante gana en 3 de 4 tramos, y en 5 de 16 fases
  tramo 1: v16 -5.92 · E6 -6.12 · diferencia -0.20 (fases: -0.8 +0.0 +0.0 +0.0)
  tramo 2: v16 +17.33 · E6 +17.36 · diferencia +0.03 (fases: +0.2 -0.0 -0.1 +0.1)
  tramo 3: v16 +21.12 · E6 +21.14 · diferencia +0.02 (fases: +0.0 +0.1 +0.0 +0.0)
  tramo 4: v16 +0.04 · E6 +0.05 · diferencia +0.01 (fases: +0.0 +0.0 -0.0 +0.0)
2. Ruido: la diferencia cambia de un tramo a otro ±0.11 $; t de la diferencia por tramos -0.63 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (WLFI-USDT-SWAP, -0.03 $): queda +0.09 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-08-06, -0.03 $): queda +0.09 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 3 solo en v16 (0 con pérdida) y 14 solo en E6 (0 con pérdida)
6. Por días: t 3.36 → 3.36 · peor día -2.59 → -2.59 · caída -5.12 → -5.12
7. Diferencia día a día: 199 días, t +1.07 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: SIN EFECTO (casi no cambia ninguna operación)
Escéptico: solo cambian 17 operaciones: con menos de 30 no se distingue del azar.
A papel: no (no hace nada distinto: en papel no daría ningún dato).

Verificador: EM frente a v16
1. Capital final: diferencia total +0.39 $; la variante gana en 3 de 4 tramos, y en 8 de 16 fases
  tramo 1: v16 -5.92 · EM -6.14 · diferencia -0.22 (fases: -0.9 +0.0 +0.0 +0.0)
  tramo 2: v16 +17.33 · EM +17.90 · diferencia +0.56 (fases: +0.5 +0.4 +0.4 +0.9)
  tramo 3: v16 +21.12 · EM +21.14 · diferencia +0.02 (fases: +0.0 +0.1 +0.0 +0.0)
  tramo 4: v16 +0.04 · EM +0.06 · diferencia +0.02 (fases: +0.0 +0.0 +0.0 +0.0)
2. Ruido: la diferencia cambia de un tramo a otro ±0.33 $; t de la diferencia por tramos +0.59 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (GAS-USDT-SWAP, +0.17 $): queda +0.44 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-08-22, +0.55 $): queda +0.06 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 6 solo en v16 (0 con pérdida) y 50 solo en EM (0 con pérdida)
6. Por días: t 3.36 → 3.39 · peor día -2.59 → -2.59 · caída -5.12 → -5.12
7. Diferencia día a día: 199 días, t +1.10 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos +0.59, día a día +1.10).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).

Verificador: E6M frente a v16
1. Capital final: diferencia total -0.21 $; la variante gana en 2 de 4 tramos, y en 5 de 16 fases
  tramo 1: v16 -5.92 · E6M -6.12 · diferencia -0.20 (fases: -0.8 +0.0 +0.0 +0.0)
  tramo 2: v16 +17.33 · E6M +17.29 · diferencia -0.04 (fases: -0.5 +0.2 -0.6 +0.7)
  tramo 3: v16 +21.12 · E6M +21.14 · diferencia +0.02 (fases: +0.0 +0.1 +0.0 +0.0)
  tramo 4: v16 +0.04 · E6M +0.05 · diferencia +0.01 (fases: +0.0 +0.0 -0.0 +0.0)
2. Ruido: la diferencia cambia de un tramo a otro ±0.10 $; t de la diferencia por tramos -1.02 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (VVV-USDT-SWAP, -0.42 $): queda +0.42 $ en operaciones cerradas → CAMBIA DE SIGNO
4. Sin el día que más aporta (2026-08-06, -0.03 $): queda +0.02 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 5 solo en v16 (0 con pérdida) y 58 solo en E6M (2 con pérdida)
6. Por días: t 3.36 → 3.36 · peor día -2.59 → -2.59 · caída -5.12 → -5.12
7. Diferencia día a día: 199 días, t -0.12 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia depende de una sola moneda (VVV-USDT-SWAP); la diferencia depende de un solo día (2026-08-06); la diferencia viene de 2 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos -1.02, día a día -0.12).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Por qué casi no cambia:** en vivo el escáner de la v16 encuentra de media **0,31 monedas** que cumplen el filtro en cada pasada, y en
el 72 % de los minutos ninguna (21.194 pasadas; dato de `state.json`). El tope de 3 casi nunca llega a usarse y el orden casi nunca
decide nada. Las mismas pocas monedas (AXIS, CRML, XDP, UP…) se repiten porque son las únicas que pasan, no porque el escáner las prefiera.

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** E6: sin efecto (17 operaciones distintas). EM: empata (+0,39 $; 50 operaciones de más, ninguna con pérdida;
   t por días 3,36 → 3,39). E6M: empata (−0,21 $).
2. **¿Sentido común?** Sí: si casi nunca hay más de una candidata, ni el número ni el orden importan.
3. **¿Cuántos casos?** 17-63 operaciones distintas: nada que distinguir del azar.
4. **Escéptico:** «se ha probado una palanca que no estaba conectada». Sí, y es lo que se aprende.
5. **¿Qué haría falta para tener más monedas?** Que pasen más monedas el filtro, y abrirlo ya salió mal (§103; la v22 con 10 pb, empate
   con más caída en §163). Las salidas que quedan: **más mercados con el mismo filtro** (Hyperliquid ya está con la v16_hl; Kraken y las
   X-Perps de OKX Europe tienen gemelos de la v10), o **un filtro por moneda** en vez de uno igual para todas (cada moneda es única: un
   umbral de spread según lo que esa moneda suele dar y cómo le fue).

**Decisión propuesta:** EM empata pero opera casi igual que la v16 (50 operaciones más en 200 días); en papel no daría información nueva.
No se pone. Lo que sí se apunta es el filtro por moneda como siguiente idea del escáner.


## 169. Un umbral de spread propio de cada moneda (mm-escaner-por-moneda, 29-12-2026) — F2 empata a favor de la fiabilidad → v24 en papel

Sigue a §168 (el cuello de botella es el filtro, igual para todas). Regla fijada antes (el usuario: «haz lo que veas mejor»): cada moneda
mira SUS operaciones cerradas de los 7 días anteriores. «Cumple» = ≥ 5 operaciones, ninguna aguantada > 1 h ni con pérdida → 10 pb.
F1 además sube a 16 pb las que dan golpes (alguna > 6 h o con pérdida > 1 %); F2 solo baja. El resto, 12 pb como la v16; más 2σ de 60 s.

```
Verificador: F1 frente a v16
1. Capital final: diferencia total -0.84 $; la variante gana en 2 de 4 tramos, y en 6 de 16 fases
  tramo 1: v16 -5.92 · F1 -2.36 · diferencia +3.56 (fases: +13.4 -1.5 -1.6 +3.9)
  tramo 2: v16 +17.33 · F1 +12.65 · diferencia -4.68 (fases: -8.9 -2.4 -6.0 -1.5)
  tramo 3: v16 +21.12 · F1 +22.54 · diferencia +1.43 (fases: +3.7 -1.0 +1.9 +1.2)
  tramo 4: v16 +0.04 · F1 -1.11 · diferencia -1.15 (fases: -2.3 -0.7 +2.2 -3.8)
2. Ruido: la diferencia cambia de un tramo a otro ±3.55 $; t de la diferencia por tramos -0.12 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (RLS-USDT-SWAP, -2.02 $): queda +1.85 $ en operaciones cerradas → CAMBIA DE SIGNO
4. Sin el día que más aporta (2026-09-22, -2.20 $): queda +2.03 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 1769 solo en v16 (8 con pérdida) y 2118 solo en F1 (11 con pérdida)
6. Por días: t 3.36 → 3.45 · peor día -2.59 → -2.56 · caída -5.12 → -2.75
7. Diferencia día a día: 199 días, t -0.04 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia depende de una sola moneda (RLS-USDT-SWAP); la diferencia depende de un solo día (2026-09-22); la diferencia viene de 19 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos -0.12, día a día -0.04).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).

Verificador: F2 frente a v16
1. Capital final: diferencia total +3.26 $; la variante gana en 2 de 4 tramos, y en 11 de 16 fases
  tramo 1: v16 -5.92 · F2 -2.10 · diferencia +3.82 (fases: +13.9 -1.2 -1.4 +4.1)
  tramo 2: v16 +17.33 · F2 +16.84 · diferencia -0.49 (fases: -4.5 +1.1 +0.6 +0.8)
  tramo 3: v16 +21.12 · F2 +22.83 · diferencia +1.71 (fases: +3.5 +0.5 +1.8 +1.1)
  tramo 4: v16 +0.04 · F2 -1.74 · diferencia -1.78 (fases: -13.5 +4.7 +4.4 -2.7)
2. Ruido: la diferencia cambia de un tramo a otro ±2.47 $; t de la diferencia por tramos +0.66 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (RE-USDT-SWAP, +1.41 $): queda +1.46 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-06-18, +1.71 $): queda +1.15 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 829 solo en v16 (8 con pérdida) y 1797 solo en F2 (12 con pérdida)
6. Por días: t 3.36 → 3.58 · peor día -2.59 → -2.72 · caída -5.12 → -2.75
7. Diferencia día a día: 199 días, t +0.63 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (a favor de la fiabilidad)
Escéptico: la diferencia viene de 20 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.66, día a día +0.63).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** F1 empata con la diferencia colgando de una moneda (RLS) y un día: no. **F2 empata a favor de la
   fiabilidad:** +3,26 $ en total, gana en 11 de 16 fases, t por días 3,36 → 3,58, caída máxima −5,12 → −2,75 $; el peor día empeora un
   poco (−2,59 → −2,72). Sin la moneda o el día que más aportan sigue a favor. Pero el tramo 4 (diciembre) pierde −1,78 $ y el 2, −0,49 $.
2. **¿Sentido común?** Sí: exigir menos solo a las monedas que ya demostraron que vuelven rápido es «cada moneda es única». Que F1 (subir
   el listón a las que dan golpes) salga peor también encaja: una moneda que dio un golpe no tiene por qué dar el siguiente, y el listón
   alto le quita las operaciones buenas.
3. **¿Cuántos casos?** ~2.600 operaciones distintas, pero la diferencia de dinero viene de 20 golpes: no se distingue del azar.
4. **Escéptico:** «es la v22 (10 pb) con un filtro; en papel podría salir como ella». Puede; la v22 lleva pocos días y se comparan juntas.
5. **¿Qué haría falta?** Más días con la v24 en papel; si se confirma, probar el umbral por moneda también en la v23 (seguro).

**Decisión:** a papel como **v24** (los empates van a papel; este además mejora la caída). Calendario: 29-01-2027.


## 170. H4 de las noticias con el historial: retirada de Binance → cae en la hora siguiente (news-h4-historia, 29-12-2026) — pasa por monedas, no por avisos

Regla de `news_study.py` (16-12) adaptada al historial y fijada antes de calcular (`ideas.json`). Avisos de retirada de Binance desde 2022 (contado y
perpetuos, con su hora exacta) y precio del perpetuo de **Bybit** (como §146). Corto desde la primera operación a ≥ 2 min del aviso, 60 min, 0,10 %.
Cada moneda es un caso. `python research/news_h4_historia.py`.

```
Avisos de retirada: 270 monedas (89 avisos) · con precio en Bybit: 117 (60 avisos)
Mitades por fecha: hasta 26-06-2025 58 casos · desde entonces 59 casos
REGLA (entrada a 2 min, corto 60 min, 0,10 %):
  1.ª mitad  n= 58 media +1.47% · t +0.55 · mediana +0.64% · aciertos 55% · peor -125.1%
  2.ª mitad  n= 59 media +5.09% · t +3.08 · mediana +3.98% · aciertos 66% · peor -27.5%
  todo       n=117 media +3.29% · t +2.11 · mediana +2.22% · aciertos 61% · peor -125.1%
  → PASA (≥ 20 casos en la 2.ª mitad, media > 0 con t ≥ 2.0, y > 0 en la 1.ª)
Informativo (no decide):
  por aviso: 60 avisos, media +1.75%, t +0.70
  entrada a 1 min: media +3.80% · t +2.21 · mediana +2.37%
  entrada a 5 min: media +2.20% · t +1.48 · mediana +0.23%
  sin la mejor (PROS +46.3%): media +2.92% · t +1.91
  movimiento ya hecho al entrar (aviso → 2 min): mediana -6.0%
  contado: n=56 media +1.66% t +0.56
  perpetuo: n=61 media +4.79% t +3.80
Por aviso y mitad:  1.ª: 27 avisos −2,63 % (t −0,53) · 2.ª: 33 avisos +5,34 % (t +2,77)
  2.ª mitad, perpetuos: 20 avisos +8,84 % (t +3,72) · contado: 13 avisos −0,06 %
```

**Antes de contar el resultado:**
1. **¿Gana, empata o pierde?** La regla, tal como se fijó (por monedas), **pasa**. Pero las monedas de un mismo aviso se mueven juntas (de 1 a 7 por
   aviso), y **por avisos la 1.ª mitad es negativa** (−2,63 %): no se repite en las dos mitades. Lo que sí se sostiene es una parte: **la retirada de
   perpetuos en 2025-2026** (20 avisos, +8,84 %, t 3,72), la misma que en §146 salía en la 2.ª mitad (+13,65 % hasta el cierre). El contado, nada.
   Veredicto: **indicio**, no prueba.
2. **¿Sentido común?** Sí: cuando Binance cierra un perpetuo, los que tienen largos allí tienen que salir a la fuerza (solo se puede reducir) y el
   precio se hunde unos minutos. Que la ventaja se esfume entre el minuto 2 y el 5 (de +5 % a +2 %, mediana de +2,4 % a +0,2 %) también encaja: es la
   cola de la caída, y llega primero quien lee antes.
3. **¿Cuántos casos?** 20 avisos de perpetuos en la mitad buena: menos de 30.
4. **Escéptico:** «el precio es el último de cada segundo en Bybit, sin spread, en monedas que se están desplomando: entrar en corto a los 2 minutos
   con ese libro cuesta bastante más de 0,10 %». Sin respuesta con estos datos.
5. **¿Qué haría falta?** Leer el aviso en segundos, no en 2 min (el lector de Binance sondea cada 2 min), y una moneda que se pueda vender en corto
   donde operamos: según §146 solo 5 de 55 perpetuos retirados estaban en OKX y 9 en Hyperliquid. El medidor de noticias del laboratorio lo mide
   hacia delante en OKX (revisión del 15-01).

**Añadido el mismo día: ¿y donde podríamos operar?** (`research/news_h4_okx.py`, informativo). Con las velas de 1 min del historial de OKX, solo 17 de las
117 monedas tenían perpetuo en OKX el día del aviso (15 avisos). Ahí el corto de 1 h da **+0,14 %** (t 0,05); en las 10 retiradas de perpetuos, **−3,64 %**
(las mismas en Bybit, +0,54 %). La caída se concentra en las monedas pequeñas que solo estaban en Binance y Bybit: donde hay más mercado, no se ve. Son solo
10 casos, pero apuntan en contra.

**Decisión propuesta (para el usuario):** no montar `retirada-perpetuo-1h`: donde podríamos operar no se ve la ventaja. Queda como dato: la H4 del medidor de
noticias (OKX, revisión del 15-01) dirá lo mismo hacia delante.


## 171. Nuestro simulador frente a hftbacktest en los mismos días (29-12-2026) — no sale más optimista, pero la prueba sirve poco con libro por segundo

Herramienta de fuera apuntada en `docs/mejoras_2026-12.md`. `research/mm_replay/hft_cruce.py`: una estrategia sencilla e idéntica en los dos motores (sin
posición y con spread interior ≥ 12 pb, un tick por dentro a cada lado; con posición, solo la orden que cierra a entrada ± 12 pb; 30 $, latencia 0,3 s, sin
stops), en los 10 moneda-días de diciembre en que más operó la v16. A = regla de llenado de mm_replay; B y C = hftbacktest 2.4.4 con dos modelos de cola.

```
moneda-día                                      A mm_replay           B risk_adverse             C power_prob   (llenados / vueltas / $)
2026-12-25 UP-USDT-SWAP               327    111     +0.97    424    206     +5.42    424    206     +5.42
2026-12-11 AXIS-USDT-SWAP               4      1     -0.12      3      1     -5.84      3      1     -5.84
2026-12-10 AXIS-USDT-SWAP              91     32     -0.82     83     36     +0.26     83     36     +0.26
2026-12-18 AXIS-USDT-SWAP               3      1     -0.47      7      3     -4.71      7      3     -4.71
2026-12-09 AXIS-USDT-SWAP               1      0     -2.84     11      5     -1.78     11      5     -1.78
2026-12-24 CRML-USDT-SWAP              87     35     -2.91    201     98     -5.28    201     98     -5.28
2026-12-21 XDP-USDT-SWAP              176     68     -1.08    549    258     +1.49    550    258     +1.53
2026-12-15 TRUTH-USDT-SWAP              5      1     -4.75      9      3     -4.58      9      3     -4.58
2026-12-03 CP-USDT-SWAP               110     34     -0.70     45     18     +0.06     45     18     +0.06
2026-12-09 CP-USDT-SWAP               203     64     +0.93      2      0     +0.00      2      0     +0.00
TOTAL                                1007    347    -11.79   1334    628    -14.95   1335    628    -14.92

```

**Qué se ve:**
- **Los dos modelos de cola de hftbacktest dan lo mismo** (B = C). Es lo esperado: al cotizar un tick por dentro estamos solos en un precio nuevo y no hay
  cola delante. Para nuestra forma de cotizar, la cola no es el riesgo.
- **En total, hftbacktest llena un 33 % más (1.334 frente a 1.007) y gana algo menos (−14,95 frente a −11,79 $)**: nuestro simulador no sale más optimista.
  hftbacktest también da por llenada la orden cuando el libro llega a su precio sin operación (quien puso ese precio nos habría vendido a nosotros); el
  nuestro exige una operación real. Es razonable que el nuestro sea el prudente.
- **Pero día a día no se parecen** (CP del 09-12: 203 llenados frente a 2). La diferencia sale de la mecánica de órdenes y no de la regla de llenado: en
  hftbacktest cancelar también tarda 0,3 s y un cierre parcial deja un resto pequeño que bloquea la moneda el resto del día. La réplica sencilla de A tampoco
  es mm_replay (no tiene las órdenes «fantasma» durante la latencia ni el resto de reglas de la v16).

**Antes de contarlo:** 1) No es gana/pierde: es una comprobación del simulador, y no encuentra que sea optimista. 2) Sentido común: sí (estar solos en un precio
nuevo → la cola no importa). 3) 10 moneda-días, un mes. 4) Escéptico: «con el libro por segundo, ningún motor puede ver lo que pasa dentro del segundo, que es
donde se decide si te llenan». Cierto: para una comparación fina haría falta el libro tick a tick (OKX lo publica con 400 niveles; nosotros lo reducimos a un dato
por segundo al montar). 5) La prueba de verdad del simulador sigue siendo compararlo con lo que hacen las versiones en papel (`mm-sim-calibrar`).

**Decisión:** no se cambia nada. hftbacktest queda instalable (`pip install hftbacktest`) y el script, para repetirlo si algún día montamos el libro tick a tick.
NautilusTrader (motor común simulación-vivo) y Tardis.dev (de pago) siguen como notas en el ROADMAP, sin prisa.


## 172. Inventario de toda la cartera, al estilo Avellaneda-Stoikov (mm-avellaneda, 29-12-2026) — no: frena entradas buenas

Lo clásico de Avellaneda-Stoikov ya estaba probado (spread que crece con la volatilidad, §110 y §120; cierre que se acerca con el tiempo, §162; y la v16 ya no
cotiza el lado que agranda una posición abierta). Faltaba el inventario de **toda la cartera**: si la suma de posiciones abiertas (largos − cortos, a precio
actual) pasa de una fracción del capital, no abrir nuevas en el mismo sentido. Regla fijada antes (ideas.json). Sobre la v16 (fase_b A0, latencia 0,3 s),
cuatro tramos. S1: 0,30 del capital (≈ un lote); S2: 0,60 (≈ dos lotes). `MM_INV_NET` en fase_b.py.

```
Verificador: S1 frente a v16
1. Capital final: diferencia total -4.71 $; la variante gana en 1 de 4 tramos, y en 1 de 16 fases
  tramo 1: v16 -5.92 · S1 -7.51 · diferencia -1.58 (fases: -2.4 -1.8 -1.5 -0.7)
  tramo 2: v16 +17.33 · S1 +14.65 · diferencia -2.68 (fases: -0.4 -0.7 -4.2 -5.4)
  tramo 3: v16 +21.12 · S1 +20.65 · diferencia -0.47 (fases: -0.4 -0.8 -0.3 -0.3)
  tramo 4: v16 +0.04 · S1 +0.06 · diferencia +0.02 (fases: -0.1 +0.8 -0.2 -0.4)
2. Ruido: la diferencia cambia de un tramo a otro ±1.21 $; t de la diferencia por tramos -1.95 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (RLS-USDT-SWAP, -2.18 $): queda -2.82 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-09-22, -2.12 $): queda -2.88 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 174 solo en v16 (0 con pérdida) y 297 solo en S1 (1 con pérdida)
6. Por días: t 3.36 → 2.99 · peor día -2.59 → -2.59 · caída -5.12 → -5.55
7. Diferencia día a día: 199 días, t -2.22 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia viene de 1 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos -1.95, día a día -2.22).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.
```

```
Verificador: S2 frente a v16
1. Capital final: diferencia total -0.52 $; la variante gana en 0 de 4 tramos, y en 1 de 16 fases
  tramo 1: v16 -5.92 · S2 -6.09 · diferencia -0.17 (fases: +0.1 -0.4 -0.0 -0.3)
  tramo 2: v16 +17.33 · S2 +16.98 · diferencia -0.35 (fases: +0.0 -0.0 -1.4 +0.0)
  tramo 3: v16 +21.12 · S2 +21.12 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 4: v16 +0.04 · S2 +0.04 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
2. Ruido: la diferencia cambia de un tramo a otro ±0.17 $; t de la diferencia por tramos -1.55 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (RLS-USDT-SWAP, -0.34 $): queda -0.18 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-09-22, -0.34 $): queda -0.18 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 19 solo en v16 (0 con pérdida) y 20 solo en S2 (0 con pérdida)
6. Por días: t 3.36 → 3.32 · peor día -2.59 → -2.59 · caída -5.12 → -5.15
7. Diferencia día a día: 199 días, t -1.41 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos -1.55, día a día -1.41).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Antes de contarlo:**
1. **¿Gana, empata o pierde?** S1 **pierde** en la práctica (−4,71 $, gana en 1 de 16 fases, t por días 3,36 → 2,99, caída peor); el verificador lo llama empate
   en contra de la fiabilidad. S2 casi no cambia nada (39 operaciones distintas, −0,52 $, t 3,32): empate sin efecto, y empeora un poco la t y la caída, así
   que la regla fijada dice que no.
2. **¿Sentido común?** Sí: con el lote ya topado a un tercio, tener otra moneda abierta en el mismo sentido no hace peor a la siguiente entrada. Las 174
   operaciones que S1 quita tenían 0 pérdidas: frena lo que gana.
3. **Casos:** cientos de operaciones distintas en S1; la conclusión no depende de los golpes.
4. **Escéptico:** «en un desplome general todas las posiciones van en el mismo sentido; el freno debería ayudar ahí». Puede ser, pero eso es justo lo que mide
   el seguro de caída general (v23, §164-165), que se repite con más días de caída general.
5. **¿Qué haría falta?** Un freno que distinga si las posiciones abiertas están **perdiendo** (aparcadas) y no solo abiertas: es el tope de aparcadas por lado
   de §156-157, ya apuntado para el tramo de enero.

**Decisión:** descartada. Nada a papel.


## 173. Funding en acciones normales de Hyperliquid, en cesta, y recuento de dividendos (29-12-2026, tarde) — `research/funding_acciones_cesta.py`

Regla detallada y fijada tras contar semanas y acciones, antes de bajar precios o funding (`funding-acciones-cesta`). Cada lunes tras el cierre, 1 $ comprado en el quinto
de acciones con menor funding de los 7 días anteriores y 1 $ vendido en el quinto con mayor, una semana. 43 semanas (02-03 a 28-12-2026), de 10 a 35 acciones.

Por semana y 1 $ por lado:

| | Media | t | Mitades | Peor semana |
|---|---|---|---|---|
| Precio | +0,629 % | 0,6 | +1,110 / +0,170 % | −13,6 % |
| Funding cobrado | +0,253 % | 8,3 | +0,306 / +0,203 % | −0,1 % |
| Coste | −0,043 % | | | |
| **Neto ×1** | **+0,839 %** | **0,84** | +1,378 / +0,324 % | −13,7 % |
| Neto ×2 | +0,795 % | 0,8 | +1,341 / +0,275 % | −13,7 % |
| Neto sin la parte del mercado (beta −0,28) | +0,958 % | 1,0 | +1,682 / +0,266 % | −14,8 % |

**NO PASA:** cumple todo menos la t (pedía 2). Se quitó una acción-semana por cambio de escala (SNDK, división 8:1 del 20-11).

**Lo que enseña.** El funding se cobra casi todas las semanas (93 %) y paga casi seis veces el coste: unos +0,21 % netos por semana. En esta muestra el precio no lo devuelve,
al contrario que en cripto (§84) y en los ETF apalancados (§154), aunque con este ruido no se puede asegurar. Lo que falla es la cobertura: comprar unas acciones y vender otras deja
un vaivén de unos 6,5 puntos por semana, 30 veces lo que se cobra. MU sola restó un 51 % vendida y SNDK sumó un 50 % entre los dos lados.

**Antes de contar el resultado.** (1) Empata, con la media a favor. (2) Tiene sentido: hay mucha gente larga y apalancada en acciones de moda, y paga por ello. (3) 43 semanas; al
principio solo dos acciones por lado. (4) Escéptico: «el 75 % de la ganancia es precio, o sea, suerte con unas pocas acciones de chips». Cierto. (5) Qué haría falta: cubrir cada acción
**consigo misma** en otro sitio (`funding-acciones-misma`). Para confirmar la cesta tal cual harían falta unas 240 semanas: en papel no se aprendería nada, por eso no la propongo.

**Dividendos (`dividendo-perpetuo`).** En 2026, los dividendos ≥ 1 % en mercados de `xyz:` con ≥ 1 M$ al día la semana anterior fueron 6 sin contar EWY: EWT 9,2 %, MUU 3,7 %, EWZ 3,2 %, COST 2,7 %,
SKHX 1,9 % y SMSN 1,7 %. La regla pedía 15: **no se prueba**. Queda como regla de riesgo en el ROADMAP (apartado 4).

**Límites.** El spread se midió hoy con la bolsa abierta y se entra a las 00:00 UTC, con ella cerrada: el coste real será algo mayor. El precio es el último de la vela diaria, no uno
ejecutado. Yahoo no da datos de CXMT, UNITREE, JIO ni SSI: algún dividendo puede faltar.


## 174. Las acciones que suben de noche, ¿siguen subiendo de noche? (noche-persistente y noche-persistente-volatiles, 29-12-2026, tarde) — `research/noche_persistente.py`

Idea de Lou, Polk y Skouras (2019). Cada cierre de Nueva York, 1 $ comprado en el quinto de acciones con mejor media de cierre → apertura de las 21 noches
anteriores y 1 $ vendido en el quinto peor; todo fuera en la apertura. Coste 2,7 pb ida y vuelta por pata (medido en Hyperliquid a mediodía, §154). Velas de Yahoo,
2010 a 24-12-2026, 4.271 noches. Dos reglas fijadas con su commit: la primera antes de bajar precios; la segunda tras ver la primera, en 122 acciones no miradas.

Por noche y 1 $ por lado:

| Acciones | Bruto (t) | Neto ×1 (t) | Neto ×2 | Mitades ×1 | Neto desde 2024 (t) | Veredicto |
|---|---|---|---|---|---|---|
| 100 grandes | +3,0 pb (3,5) | −2,4 pb (−2,7) | −7,8 pb | −2,4 / −2,3 | −0,2 pb (−0,1) | **NO PASA** |
| 122 volátiles no miradas | +15,5 pb (9,3) | +10,1 pb (6,0) | +4,7 pb | +12,7 / +7,5 | −1,3 pb (−0,3) | **NO PASA** (solo falla «desde 2024») |

Bruto por año en las volátiles: 2020 +37,6 · 2021 +11,2 · 2022 +14,3 · 2023 +17,9 · 2024 +14,2 · **2025 +0,3 · 2026 −2,5**.

**Visto después (no cuenta como prueba):** en las acciones de EE. UU. con perpetuo en Hyperliquid, +9,0 pb en bruto en 2010-2023 (t 6,3) y +7,7 pb netos desde
2024 (749 noches, t 1,3; por años, brutos: 2024 +7,9, 2025 +22,5, 2026 +8,9). Pero esa lista se eligió por ser las acciones populares de hoy, y tres cuartas partes vienen de lo
comprado (las que más suman: USAR, MSTR, IREN, SNDK). Sin las 15 mejores noches de 749, el bruto baja de +13,1 a +3,6 pb, menos que el coste.

**Antes de contar el resultado.** (1) Las grandes pierden tras costes. Las volátiles ganaban con claridad y desde 2025 empatan con cero. (2) Tiene sentido: el efecto
se publicó en 2019 y crece con lo nerviosa que es la acción; de día la misma cesta hace lo contrario (−15,9 pb). (3) Casos: 4.271 noches; el tramo que decide, 749.
(4) Escéptico: «en los primeros años hay acciones de céntimos que no se podían operar». Cierto: QUBT, BLNK o MARA se movían más de un 100 % en un día; los años buenos
están inflados. Y las listas son de hoy: faltan las que desaparecieron. (5) Qué haría falta: que vuelva en las volátiles, o que en Hyperliquid se confirme con noches nuevas.

**Cuatro preguntas.** Otra estrategia: sí, como momento de ejecutar (comprar al cierre y vender en la apertura lo que suele subir de noche). Dato: la media de las 21 noches
es gratis y sirve de variable. Poco o poco de verdad: antes era mucho; desde 2025, nada. Cambia con el tiempo: sí, ha caducado; repetir en 12-2027.

**Límites.** La apertura es la oficial de la bolsa, no un precio del perpetuo; no se resta el funding de la noche; el spread a la apertura será mayor que a mediodía. Todo
empuja a favor de la idea, y aun así no pasa. Para verla en papel harían falta unas 1.600 noches (el ruido es de 160 pb por noche): no compensa montarla ahora.

## 175. Las mejoras empatadas, juntas (`mm-empates-juntos`, regla fijada en 5420841; 29-12-2026) — no pasa: juntas no suman

**Pregunta.** La v22 (spread ≥ 10 pb), la v23 (seguro contra desplomes) y la v24 (umbral por moneda) empataron cada una con la v16. ¿Juntas
dan algo más? Regla fijada antes: pasa a papel si GANA a la v16, o si EMPATA con mejor t por días **y** menor caída que la v16 y que su
versión sola. Simulador fijo (A0, `MM_LATENCY=0.3 MM_MAX_HOLD=604800 MM_STOP_BP=4000 MM_SIZING=cap`), cuatro tramos (jun-jul, ago-sep,
oct-nov, dic):
- C1 = `MM_COIN_BP=relax` + `MM_SHOCK_CUT_LONG=1` (v24 + v23)
- C2 = `MM_MIN_INNER_BP=10` + `MM_SHOCK_CUT_LONG=1` (v22 + v23)

| frente a la v16 | $ total | tramos que gana | t por días | peor día | caída | veredicto |
|---|---|---|---|---|---|---|
| v16 | — | — | 3,36 | −2,59 | −5,12 | — |
| C1 | +22,19 | 2 de 4 (13 de 16 fases) | 2,69 | −2,75 | −4,26 | EMPATA |
| C2 | +30,32 | 3 de 4 (14 de 16 fases) | 2,99 | −3,06 | −5,66 | EMPATA (en contra de la fiabilidad) |

Informativo, frente a cada versión sola:
- C1 frente a la v23: +1,17 $, t 2,72 → 2,69, caída −5,11 → −4,26: EMPATA. **C1 es la v23**: lo de la v24 no añade nada encima.
- C1 frente a la v24: +18,93 $, pero t 3,58 → 2,69 y caída −2,75 → −4,26: EMPATA en contra de la fiabilidad.
- C2 frente a la v23: +9,30 $, t 2,72 → 2,99, peor día −2,60 → −3,06, caída −5,11 → −5,66: EMPATA.

**Las cinco preguntas:**
1. **¿Gana, empata o pierde?** Las dos empatan con la v16. Ninguna cumple la regla: las dos bajan la t por días (3,36 → 2,69 y 2,99), y C2
   además empeora el peor día y la caída. C1 baja la caída, pero no la t.
2. **¿Sentido común?** Sí: el dinero de más sale casi entero del seguro (la v23) en LAB el 13-07, el golpe que la v16 se come en jun-jul
   (tramo 1: −5,92 $ la v16, +16-17 $ las dos). Sin LAB, C1 cambia de signo (−0,70 $). C2 conserva +9,61 $ sin LAB, porque bajar a 10 pb
   da más operaciones (7.139 que solo tiene C2), pero con más pérdidas (62 frente a 17) y peores días.
3. **¿Cuántos casos?** Lo que separa C1 de la v16 es un solo suceso (LAB, 13-07). Con eso no se distingue nada del azar.
4. **Escéptico:** «C1 es la v23 con otro nombre, y C2 es la v22 con el seguro: compra más dinero con más riesgo, justo lo que no quieres».
5. **¿Qué haría falta?** Que la parte de la v24 o de la v22 mejorara la fiabilidad encima del seguro, y no lo hace. Las tres siguen en
   papel por separado (v22, v23, v24); su revisión del 28-29-01 dirá con datos reales cuál aporta. Si la v22 y la v23 pasan las dos, se
   repite esta prueba con días nuevos.

**Veredicto: no pasa.** Ninguna combinación va a papel. Salida del verificador (C1 y C2 frente a la v16):

```
Verificador: C1 frente a v16
1. Capital final: diferencia total +22.19 $; la variante gana en 2 de 4 tramos, y en 13 de 16 fases
  tramo 1: v16 -5.92 · C1 +17.01 · diferencia +22.94 (fases: +21.5 +20.9 +21.4 +27.9)
  tramo 2: v16 +17.33 · C1 +15.92 · diferencia -1.42 (fases: -6.7 +0.4 +0.6 +0.1)
  tramo 3: v16 +21.12 · C1 +22.87 · diferencia +1.75 (fases: +3.6 +0.5 +1.8 +1.1)
  tramo 4: v16 +0.04 · C1 -1.04 · diferencia -1.08 (fases: -12.7 +4.7 +5.5 -1.8)
2. Ruido: la diferencia cambia de un tramo a otro ±11.68 $; t de la diferencia por tramos +0.95 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (LAB-USDT-SWAP, +22.50 $): queda -0.70 $ en operaciones cerradas → CAMBIA DE SIGNO
4. Sin el día que más aporta (2026-07-13, +22.50 $): queda -0.70 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 692 solo en v16 (15 con pérdida) y 2268 solo en C1 (32 con pérdida)
6. Por días: t 3.36 → 2.69 · peor día -2.59 → -2.75 · caída -5.12 → -4.26
7. Diferencia día a día: 199 días, t +0.95 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia depende de una sola moneda (LAB-USDT-SWAP); la diferencia depende de un solo día (2026-07-13); la diferencia no se repite con claridad (t por tramos +0.95, día a día +0.95).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).

Verificador: C2 frente a v16
1. Capital final: diferencia total +30.32 $; la variante gana en 3 de 4 tramos, y en 14 de 16 fases
  tramo 1: v16 -5.92 · C2 +16.21 · diferencia +22.14 (fases: +29.7 +20.2 +16.9 +21.8)
  tramo 2: v16 +17.33 · C2 +22.51 · diferencia +5.17 (fases: +1.1 +3.4 +9.1 +7.1)
  tramo 3: v16 +21.12 · C2 +27.66 · diferencia +6.54 (fases: +14.9 +2.1 +4.4 +4.7)
  tramo 4: v16 +0.04 · C2 -3.49 · diferencia -3.53 (fases: -15.4 -7.8 +8.3 +0.7)
2. Ruido: la diferencia cambia de un tramo a otro ±10.68 $; t de la diferencia por tramos +1.42 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (LAB-USDT-SWAP, +23.68 $): queda +9.61 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-07-13, +23.65 $): queda +9.65 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 3102 solo en v16 (17 con pérdida) y 7139 solo en C2 (62 con pérdida)
6. Por días: t 3.36 → 2.99 · peor día -2.59 → -3.06 · caída -5.12 → -5.66
7. Diferencia día a día: 199 días, t +1.33 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia no se repite con claridad (t por tramos +1.42, día a día +1.33).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.
```

## 176. La v16 con todo el capital y con apalancamiento (`mm-apalancamiento`, petición del usuario; 29-12-2026) — no pasa: las ganancias suben poco y las pérdidas se multiplican

**Pregunta del usuario.** ¿Qué pasaría si la v16 usara todo el capital por moneda (sin el tope de 1/3) y con apalancamiento 2× o 3×?
Simulador fijo (A0, `MM_LATENCY=0.3`, aparcar 7 días, stop 40 %), cuatro tramos. Apalancamiento = lote sobre capital × L, margen aislado:
el cierre forzoso hace de stop a 1/L − 1 % (2×: 49 %, después del stop; 3×: 32 %). Freno de la cuenta al −20 %. Capital 100 $: los $ son %.

| | tope por moneda | apal. | $ total frente a la v16 | jun-jul · ago-sep · oct-nov · dic | t por días | peor día | caída máxima |
|---|---|---|---|---|---|---|---|
| **v16** | 1/3 | 1× | — | −5,92 · +17,33 · +21,12 · +0,04 | **3,36** | **−2,59** | **−5,12** |
| T1 | todo | 1× | +4,89 | −21,04 · +27,55 · +28,53 · +2,42 | 2,36 | −7,34 | −21,32 |
| P2 | 1/3 | 2× | +7,89 | −18,09 · +25,55 · +33,58 · −0,58 | 2,64 | −8,22 | −17,75 |
| P3 | 1/3 | 3× | +16,64 | −19,63 · +29,55 · +42,03 · −2,73 | 2,57 | −7,61 | −20,22 |
| T2 | todo | 2× | +12,17 | −34,05 · +34,09 · +43,74 · +0,96 | 1,92 | −16,87 | −35,75 |
| T3 | todo | 3× | +23,05 | −29,85 · +34,96 · +50,86 · −0,36 | 2,11 | −20,63 | −32,93 |

El verificador da las cinco como EMPATA (en contra de la fiabilidad).

**Lo importante: no es simétrico.** Con 2× la ganancia de los meses buenos sube solo un ~50 % (ago-sep +17 → +26; oct-nov +21 → +34),
pero la pérdida del mes malo se triplica (jun-jul −6 → −18) y la caída máxima pasa de −5 a −18 %. Las ganancias vienen de muchas
órdenes pequeñas que solo se llenan con lo que pasa por ese precio: una orden el doble de grande no se llena el doble. Las pérdidas vienen
de pocas posiciones aparcadas que van enteras en contra: esas sí crecen con el tamaño. Por eso T1 (todo el capital, sin apalancar) ya es
peor que la v16: el tope de 1/3 es lo que la hace fiable.

**Las cinco preguntas:**
1. **¿Gana, empata o pierde?** Empatan en dinero (+5 a +23 $ en 7 meses, sin repetirse en todos los tramos) y pierden claramente en
   fiabilidad: t por días de 3,36 a 1,9-2,6, peor día de −2,6 a −7/−21 %, caída de −5 a −18/−36 %.
2. **¿Sentido común?** Sí: más tamaño no puede crear más oportunidades (la v16 usa el 6,7 % del capital de media en papel); solo agranda
   las que hay, y lo que más agranda son los golpes.
3. **¿Cuántos casos?** Lo que separa a todas de la v16 son unos pocos golpes (jun-jul, sobre todo LAB el 13-07, y AKE): pocos sucesos,
   pero van en la misma dirección en las cinco variantes, y la mecánica (pérdidas que escalan, ganancias que no) es estructural.
4. **Escéptico:** «Con 3× ganas 23 $ más en 7 meses a cambio de poder perder un tercio de la cuenta en un mes. Es la v14 otra vez».
5. **¿Qué haría falta?** Que las ganancias escalaran con el tamaño: más monedas que cumplan la regla a la vez (mejorar el escáner) o
   más flujo por moneda (más volumen en las X-Perps con el tiempo). Mientras el capital en uso esté lejos del 100 %, apalancar no tiene
   sentido. Se repite si el capital en uso sube de ~50 % (apuntado en el ROADMAP, «algún día»).

**Veredicto: no pasa.** La v16 se queda con su tope de 1/3 y 1×. Verificador (resumen de cada variante frente a la v16):

```
Verificador: T1 frente a v16
1. Capital final: diferencia total +4.89 $; la variante gana en 3 de 4 tramos, y en 12 de 16 fases
  tramo 1: v16 -5.92 · T1 -21.04 · diferencia -15.12 (fases: -29.1 -8.4 -13.4 -9.6)
  tramo 2: v16 +17.33 · T1 +27.55 · diferencia +10.21 (fases: +8.1 +12.2 +12.3 +8.1)
  tramo 3: v16 +21.12 · T1 +28.53 · diferencia +7.41 (fases: +3.1 +12.9 +6.5 +7.2)
  tramo 4: v16 +0.04 · T1 +2.42 · diferencia +2.38 (fases: +3.2 +2.8 +2.8 +0.7)
2. Ruido: la diferencia cambia de un tramo a otro ±11.36 $; t de la diferencia por tramos +0.22 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, +6.06 $): queda +1.54 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, +6.06 $): queda +1.54 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 148 solo en v16 (1 con pérdida) y 137 solo en T1 (0 con pérdida)
6. Por días: t 3.36 → 2.36 · peor día -2.59 → -7.34 · caída -5.12 → -21.32
7. Diferencia día a día: 199 días, t +0.65 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia viene de 1 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.22, día a día +0.65).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.

Verificador: P2 frente a v16
1. Capital final: diferencia total +7.89 $; la variante gana en 2 de 4 tramos, y en 10 de 16 fases
  tramo 1: v16 -5.92 · P2 -18.09 · diferencia -12.17 (fases: -18.5 -9.8 -10.4 -9.9)
  tramo 2: v16 +17.33 · P2 +25.55 · diferencia +8.21 (fases: +9.2 +9.6 +5.3 +8.8)
  tramo 3: v16 +21.12 · P2 +33.58 · diferencia +12.46 (fases: +10.2 +12.3 +10.2 +17.2)
  tramo 4: v16 +0.04 · P2 -0.58 · diferencia -0.62 (fases: +2.4 +0.8 -5.1 -0.6)
2. Ruido: la diferencia cambia de un tramo a otro ±10.89 $; t de la diferencia por tramos +0.36 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, +7.40 $): queda +8.91 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, +7.40 $): queda +8.91 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 137 solo en v16 (1 con pérdida) y 115 solo en P2 (1 con pérdida)
6. Por días: t 3.36 → 2.64 · peor día -2.59 → -8.22 · caída -5.12 → -17.75
7. Diferencia día a día: 199 días, t +1.31 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia viene de 2 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.36, día a día +1.31).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.

Verificador: T2 frente a v16
1. Capital final: diferencia total +12.17 $; la variante gana en 3 de 4 tramos, y en 10 de 16 fases
  tramo 1: v16 -5.92 · T2 -34.05 · diferencia -28.13 (fases: -66.2 -20.3 -7.8 -18.2)
  tramo 2: v16 +17.33 · T2 +34.09 · diferencia +16.76 (fases: +15.7 +18.2 +18.7 +14.4)
  tramo 3: v16 +21.12 · T2 +43.74 · diferencia +22.62 (fases: +18.3 +29.6 +19.2 +23.4)
  tramo 4: v16 +0.04 · T2 +0.96 · diferencia +0.92 (fases: +6.1 +2.3 -2.3 -2.4)
2. Ruido: la diferencia cambia de un tramo a otro ±22.71 $; t de la diferencia por tramos +0.27 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, +16.55 $): queda +7.72 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, +16.55 $): queda +7.72 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 254 solo en v16 (0 con pérdida) y 263 solo en T2 (1 con pérdida)
6. Por días: t 3.36 → 1.92 · peor día -2.59 → -16.87 · caída -5.12 → -35.75
7. Diferencia día a día: 199 días, t +0.92 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia viene de 1 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.27, día a día +0.92).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.

Verificador: P3 frente a v16
1. Capital final: diferencia total +16.64 $; la variante gana en 2 de 4 tramos, y en 9 de 16 fases
  tramo 1: v16 -5.92 · P3 -19.63 · diferencia -13.71 (fases: -25.9 -11.3 -7.0 -10.6)
  tramo 2: v16 +17.33 · P3 +29.55 · diferencia +12.21 (fases: +14.2 +14.6 +6.5 +13.4)
  tramo 3: v16 +21.12 · P3 +42.03 · diferencia +20.91 (fases: +18.4 +21.2 +17.9 +26.1)
  tramo 4: v16 +0.04 · P3 -2.73 · diferencia -2.77 (fases: +6.0 -0.4 -7.1 -9.5)
2. Ruido: la diferencia cambia de un tramo a otro ±15.41 $; t de la diferencia por tramos +0.54 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, +14.90 $): queda +19.19 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, +14.90 $): queda +19.19 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 205 solo en v16 (4 con pérdida) y 147 solo en P3 (4 con pérdida)
6. Por días: t 3.36 → 2.57 · peor día -2.59 → -7.61 · caída -5.12 → -20.22
7. Diferencia día a día: 199 días, t +1.79 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia viene de 8 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.54, día a día +1.79).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.

Verificador: T3 frente a v16
1. Capital final: diferencia total +23.05 $; la variante gana en 2 de 4 tramos, y en 11 de 16 fases
  tramo 1: v16 -5.92 · T3 -29.85 · diferencia -23.92 (fases: -78.3 -11.5 +2.3 -8.2)
  tramo 2: v16 +17.33 · T3 +34.96 · diferencia +17.63 (fases: +18.5 +21.9 +13.2 +16.8)
  tramo 3: v16 +21.12 · T3 +50.86 · diferencia +29.75 (fases: +22.9 +40.7 +25.7 +29.7)
  tramo 4: v16 +0.04 · T3 -0.36 · diferencia -0.40 (fases: +9.7 +0.8 -4.6 -7.5)
2. Ruido: la diferencia cambia de un tramo a otro ±23.35 $; t de la diferencia por tramos +0.49 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, +20.88 $): queda +20.61 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, +20.88 $): queda +20.61 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 272 solo en v16 (3 con pérdida) y 294 solo en T3 (4 con pérdida)
6. Por días: t 3.36 → 2.11 · peor día -2.59 → -20.63 · caída -5.12 → -32.93
7. Diferencia día a día: 199 días, t +1.35 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia viene de 7 operaciones con pérdida (los golpes): muy pocas para fiarse; la diferencia no se repite con claridad (t por tramos +0.49, día a día +1.35).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.

```

## 177. Latencia de punta a punta medida desde el VPS en OKX Europe (`research/okx_latencia.py`; 29-12-2026, decisión del usuario)

Petición del usuario: «en papel meteremos lo que nos den los datos reales de latencia». Medido desde el VPS con la clave de OKX Europe
(operar sí, retirar no), con órdenes «post_only» de compra de 1 contrato de NOT (0,03 $), un 2 % por debajo del mejor precio,
canceladas nada más confirmarse. Las 20 quedaron «Cancelado», con 0 ejecutado y 0 de comisión (capturas del usuario); limpieza: nada abierto.

| tramo | mínimo | mediana | p90 | casos |
|---|---|---|---|---|
| Reloj del VPS frente a OKX | | +3 ms | | 8 |
| Ida y vuelta pública con eea.okx.com | 30-35 ms | | | 8 × 5 pasadas |
| **La vuelta**: precio de una X-Perp hasta el VPS (bbo-tbt) | 81-96 ms | **85-99 ms** | 92-109 ms | ~1.300-1.900 × 5 pasadas |
| La ida, orden confirmada (REST, conexión abierta) | 166 ms | 172 ms | 202 ms | 10 |
| La ida, cancelación confirmada (REST) | 166 ms | 168 ms | 186 ms | 10 |
| La ida, orden confirmada (WebSocket privado) | 166 ms | 171 ms | 220 ms | 10 |
| La ida, cancelación confirmada (WebSocket) | 166 ms | 166 ms | 196 ms | 10 |
| Dentro de OKX (inTime → outTime, WebSocket) | 137 ms | 137 ms | 142 ms | 10 |

**Qué significa:** la entrada de OKX Europe está cerca (30 ms de ida y vuelta), pero 137 de los ~170 ms de una confirmación pasan
dentro de OKX: el motor que casa las órdenes está lejos (casi seguro en Asia, como el de OKX global). Una orden tarda en llegar al motor
~85 ms de mediana y ~110 ms en el p90 (la mitad de la confirmación). De punta a punta, ver un cambio y que nuestra cancelación surta
efecto: ~100 ms (vuelta) + espera hasta el siguiente segundo del bot (0-1 s) + ~85-110 ms (ida).

**Lo que se cambia:**
- **El papel en vivo** ya recibe los precios con su retraso real (la vuelta), así que solo le faltaba la ida: desde el 30-12, 0,11 s
  (p90) en todas las micro (`MarketMakerV2.ORDER_LATENCY`). Una orden nueva vale desde ahora + 0,11 s y una entrada retirada puede
  llenarse hasta entonces (contador `ghost_fills`). Apuntado en `registry.py`.
- **El simulador** usa 0,3 s y no tiene el retraso de la vuelta: medido, serían ~0,1 + 0,11 ≈ 0,21 s. Los 0,3 s siguen siendo prudentes
  y no se cambian.
- Hyperliquid y OKX global no se han medido con órdenes; se les aplica lo mismo (el motor de OKX global es probablemente el mismo).

## 178. Lectura de la documentación de la API de OKX y de OKX Europe (29-12-2026, petición del usuario)

Leídas la documentación global (www.okx.com/docs-v5) y la de OKX Europe (my.okx.com/docs-v5, la que da eea.okx.com), comparando con lo
que usamos. Lo que cambia cosas, de más a menos importante:

**1. Órdenes RPI («Retail Price Improvement»): en las X-Perps el mejor precio es casi todo liquidez oculta.** Son órdenes de market maker
que solo se cruzan con clientes de la app y la web (o con quien las pide con `rpiTakerAccess` y acepta un retraso a propósito, el
«speedbump»). No salen en `bbo-tbt` ni en `books5`, que es lo que miramos; sí en el libro `books-rpi` (cada nivel: precio, total,
orgánico, órdenes). Medido ahora con el libro REST de las 40 X-Perps con más volumen de OKX Europe y los 40 perpetuos de OKX global:

| | X-Perps (OKX Europe) | Perpetuos (OKX global) |
|---|---|---|
| Monedas con RPI en el mejor nivel | 23 de 40 | 14 de 40 |
| RPI en el mejor nivel, donde lo hay | 66-100 % (BTC 86 %, HYPE 95 %, DOGE 97 %) | 4-100 % (la mayoría 25-65 %) |
| Un lado del mejor nivel es solo RPI | 11 | 1 |
| RPI a mejor precio que el orgánico | ZEC, LIT, VVV, DRAM, PENGU, ETH-27-03 (y BTW, ANTHROPIC) | WLD, NEAR, LIT, VVV |

En 150 s de operaciones de 12 X-Perps, solo el 1-4 % se hizo a un precio dentro del spread orgánico. Es poco tiempo para sacar nada.

**Qué significa:**
- **Para el papel (posible optimismo):** la v16_xp y el simulador ven el spread orgánico y suponen que somos los primeros a nuestro
  precio. Un cliente de la app que vende se cruza antes con las RPI, que a veces están a mejor precio; y cuando están al mismo precio, la
  documentación no dice quién va primero. Si a la misma altura las RPI van antes que nosotros, el papel se apunta ejecuciones que el real
  no tendría, sobre todo en las X-Perps. Además, el flujo de la app (el menos «tóxico», el que más le conviene a un market maker) se lo
  quedan las RPI, y a nosotros nos llegaría más el de los bots. **Hay que medirlo antes de fiarse de la v16_xp** (ROADMAP, grupo 1).
- **Oportunidad:** si nuestra cuenta pudiera poner órdenes RPI (`ordType: rpi`), nos cruzaríamos solo con clientes de la app. Eso es
  justo lo que busca un market maker: menos golpes de gente informada. Hace falta permiso: el campo `rpi` de account/instruments
  dice si lo tenemos, y account/trade-fee da la comisión RPI (`rpiMaker`). Se mira con `research/okx_cuenta.py`.

**2. Programas para market makers:**
- «X-Perps & Spot Booster» y «TradFi Booster» (solo en la documentación de OKX Europe): un presupuesto mensual en USDT que se reparte
  entre las cuentas inscritas. No dice cómo se reparte ni quién entra. Hay que preguntarlo (lo dirá account/liquidity-booster-budget si ya
  estamos inscritos, cosa improbable).
- Global Liquidity Program (GLP-A, B y C): VIP 6-9 en comisiones para market makers con cuota de mercado, con requisitos de patrimonio
  y de nivel VIP. Hoy no es para nosotros. Con capital y volumen, sí (cuarta pregunta: ¿cambia con el tiempo?). GLP-C da comisiones de VIP
  6-9 por hora según la cuota de cotización a dos lados en algunas monedas.

**3. Herramientas de órdenes para el módulo real:**
- `cancel-all-after` (de 10 a 120 s): si el bot se cae, OKX cancela todo solo. Imprescindible.
- `amend-order` / `amend multiple`: cambiar precio o tamaño en un mensaje; `cxlOnFail` cancela si no se puede; como mucho 3 cambios en
  vuelo por orden. La documentación no dice si un cambio de precio conserva el sitio en la cola (casi seguro que no; bajar el tamaño,
  probablemente sí).
- `expTime` en cada orden: OKX la descarta si llega tarde (p. ej. 300 ms). Evita que una orden vieja se ejecute a un precio que ya no
  queremos.
- Lotes: 20 órdenes por mensaje; 60 peticiones/2 s por moneda para poner, cambiar o cancelar; 1.000 órdenes/2 s por cuenta. Sobra.
- `stpMode` (anti-autoejecución): por defecto cancela la orden que estaba esperando. Nuestras órdenes no se cruzan entre sí, pero sí
  entre estrategias si algún día hay dos en la misma cuenta y la misma moneda.

**4. Datos:**
- `bbo-tbt` (10 ms) es el mejor canal sin nivel VIP; `books-l2-tbt` y `books50-l2-tbt` (el libro entero cada 10 ms) piden VIP4.
- SBE (binario): más rápido de leer, pero de los canales que nos sirven sin VIP solo da `bbo-tbt`, y pide iniciar sesión. Ganaría unos
  ms al leer, nada en la red: no compensa hoy.
- `trades` agrupa por orden del que toma; `trades-all` da cada cruce. Para saber cuánto nos habría tocado en la cola, `trades-all`
  es más fiel. Pendiente de mirar en la grabadora.
- `system/status`: mantenimientos anunciados. No lo usamos. El módulo real debería dejar de cotizar antes de uno.

**5. Modo de prueba de OKX Europe (`wseeapap.okx.com`, cabecera `x-simulated-trading: 1`):** para probar el módulo real sin dinero.
Su libro es aparte y más pobre, así que sirve para la mecánica (órdenes, cambios, cancelaciones, `cancel-all-after`), no para medir
ejecuciones.

**Añadido el 30-12 a las 00:00 UTC: lo que dice la cuenta del usuario (`research/okx_cuenta.py`, solo lectura).**
- Nivel Lv1, modo de cuenta 2 (un solo margen), posición neta, liquidación en USDC, anti-autoejecución `cancel_maker`.
  La clave tiene permisos de lectura y de operar, sin retiro.
- **X-Perps:** maker 0,02 % y taker 0,05 % (las del papel, bien puestas). **RPI maker: 0,02 %, lo mismo que una orden normal.**
- **La cuenta puede poner órdenes RPI en las 274 X-Perps (rpi = 2).** Sin pedir nada y sin pagar más.
- Apalancamiento máximo de las X-Perps: 10× (133), 20× (124) o 50× (17).
- **Contado de OKX Europe:** los pares en USDT y USDC pagan maker 0,08 % y taker 0,10 %, y en algunos pares es 0 %. El papel de la v10_spot usa
  0,10 % y 0,20 %: es más pesimista que la realidad.
- La tabla pública de OKX Europe («Spot fees if you have opened a derivatives (X-Perps) account», captura del usuario, 30-12) confirma lo mismo: el nivel normal paga 0,08/0,10 % en el contado solo por tener abierta la cuenta de X-Perps. VIP1 (0,0675/0,08 %) pide más de 100.000 € de patrimonio o más de 1 M€ negociados en 30 días. El 0,20/0,35 % que sale en un grupo de la cuenta es el de quien no tiene X-Perps: lo confirma la página de ayuda «eea-xperp-spot-trading-fees-comparison» (publicada el 18-05-2026, retocada el 19-10-2026), donde sin X-Perps el nivel normal paga 0,200/0,350 %. Con X-Perps, el maker llega a 0 % en VIP6 (más de 50 M€ de patrimonio o más de 200 M€ al mes) y cobra a partir de VIP7. Los pares sin comisión no cuentan para el volumen. El nivel se recalcula cada día entre las 20:00 y las 22:00 UTC.
- Límite: 1.000 órdenes cada 2 s.
- Booster: la consulta da «Not Found», sin documentar para nuestra cuenta (no estamos inscritos o no se ofrece). Mantenimientos: ninguno anunciado.

**Añadido el 30-12: respuesta del soporte de OKX Europe (pregunta del usuario) y reglas de las RPI.**
- **Prioridad:** al mismo precio, las órdenes normales van antes que las RPI. Un cliente de la app solo se cruza con las RPI de ese precio
  cuando ya se han llenado las normales. **Así que las RPI no nos quitan las ejecuciones a nuestro precio:** el papel no es optimista por eso.
  Lo que sí hacen las RPI que están a mejor precio es quedarse con parte del flujo de la app, pero esas operaciones salen a su precio y el
  papel ya no se las apunta. La preocupación del punto 1 baja mucho. La grabación de `rpi-grabar-1` sigue en marcha para medir cuánto
  flujo de la app hay y a qué precios: sirve para la oportunidad de abajo.
- **Regla de separación** (campos `rpiMinLevel` y `rpiMinPxBand` de public/instruments, iguales en las 274 X-Perps: 2 niveles y 20 pb).
  Una orden RPI vale si cumple una de dos: hay al menos 2 niveles de precio orgánicos entre ella y la primera RPI visible del otro lado,
  o está a más de 20 pb del mejor precio orgánico del otro lado.
- **Qué quiere decir para nosotros:** podríamos poner una RPI en monedas con spread de más de ~20 pb (o con hueco de 2 niveles), detrás de
  las órdenes normales de su precio, y se cruzaría solo con clientes de la app. Se puede probar en papel con la grabación: las operaciones
  hechas a un precio donde solo había liquidez RPI son flujo de la app, y se puede ver si después el precio se vuelve en contra.
- **Booster (`x_perps_spot`):** el soporte no conoce las reglas de reparto. Hace falta el aviso o la página de la campaña.

## 179. La misma acción en dos sitios: cobrar la diferencia de funding (funding-acciones-misma y funding-acciones-misma-kraken, 30-12-2026) — `research/funding_acciones_misma.py`

Sale de §173: el funding de las acciones en Hyperliquid se cobra de verdad, pero comprar unas y vender otras se mueve demasiado. Aquí cada acción se cubre consigo misma. Cada lunes tras el cierre, si la
diferencia de funding de los 7 días anteriores pasa del coste de entrar y salir, 1 $ vendido donde más se paga y 1 $ comprado donde menos. Se cierra cuando la diferencia cambia de signo o a las 4 semanas.
Las dos reglas y su detalle se fijaron con un commit antes de bajar el historial. Órdenes a mercado y funding real en las dos patas.

Por semana y 1 $ por pata:

| | OKX Europe (X-Perps) | Kraken |
|---|---|---|
| Semanas · parejas · acciones | 13 · 29 · 16 | 44 · 139 · 19 |
| Coste mediano de ida y vuelta, las dos patas | 0,26 % | 0,19 % |
| Semanas en que la diferencia supera el coste | 10 % | 62 % |
| Precio | −0,019 % (t −0,6) | +0,009 % (t 0,1) |
| Funding cobrado | +0,057 % (t 2,7) | +0,210 % (t 3,9) |
| Coste | −0,100 % | −0,090 % |
| **Neto ×1** | **−0,063 % (t −1,3)** | **+0,130 % (t 1,25)** |
| Mitades ×1 | −0,043 / −0,080 % | +0,133 / +0,127 % |
| Neto ×2 | −0,163 % | +0,041 % (mitades +0,033 / +0,048 %) |
| Peor semana | −0,53 % | −1,76 % |
| Sin la acción que más aporta | −0,079 % (MU) | +0,098 % (NVDA) |
| Veredicto | **NO PASA** | **NO PASA**: solo falla la t (pedía 2,3) |

Quitadas por la regla: en Kraken, CRCL y ANT (el cociente de precios se mueve más del 2 %) y QNT (es otra cosa: una criptomoneda). En los dos sitios, una semana de SNDK (división de acciones).

**Lo que enseña.**
- **OKX Europe:** sus X-Perps pagan un funding parecido al de Hyperliquid (0,07 % de diferencia media por semana). No hay nada que cobrar que cubra el coste.
- **Kraken:** quien compra acciones allí paga más que en Hyperliquid: 0,18 % más por semana de media. En 99 de las 139 parejas se vende en Kraken. Es dinero que se cobra casi todas las semanas (77 %).
- **Pero es poco.** +0,130 % por semana sobre 1 $ por pata es un 6,8 % al año, y hacen falta 2 $: un **3,4 % al año**, lo mismo que prestar USDC sin hacer nada (palanca 5). Solo sería interesante con
  comisiones de orden límite (0,02 % en Kraken) o con apalancamiento, que trae riesgo de liquidación en una de las patas.

**Visto después (no cuenta como prueba).** Hasta agosto el último precio de Kraken iba a saltos: se separaba del precio de referencia del propio Kraken entre un 0,7 y un 1,8 % (desviación típica) en NVDA, TSLA y GOOGL; desde
agosto, un 0,13 %. Ese ruido es lo que baja la t. Con el precio de referencia, sin CRCL, el neto sería +0,133 % (t 2,3). Con el último precio y solo desde agosto, +0,127 % (22 semanas, t 2,5), pero va a menos:
+0,190 % en la primera mitad y +0,063 % en la segunda, y las cuatro últimas semanas sueltas dan −0,07 %.
CRCL, que la regla dejó fuera, habría cobrado hasta un 10 % en una sola semana de marzo; desde agosto, casi nada.

**Antes de contar el resultado.** (1) OKX Europe pierde. Kraken queda en positivo, pero sin distinguirse de cero. (2) Tiene sentido: los dos perpetuos siguen a la misma acción, así que el precio
se cancela (+0,009 %) y queda el funding. Las unidades están comprobadas: el funding de BTC en Kraken sale a un 7,5 % al año, lo normal. (3) 44 semanas; hasta julio, solo de tres a seis acciones. (4) Escéptico: «cobras lo mismo que
prestando dólares, con dos exchanges que pueden fallar». Cierto con los costes de hoy. (5) Qué haría falta: que aguante en semanas nuevas y supere el 3,5 % al año. Regla fijada en `funding-acciones-kraken-nuevas`.

**Límites.** El spread se midió a las 05:50 UTC con la bolsa cerrada, una sola vez, y se aplica a todo el año: en contra de la idea hoy, pero a favor en los primeros meses, cuando Kraken tenía menos negocio. Kraken negocia poco en algunas
(23.000 $ al día en AMD, 44.000 $ en INTC): con 100 € cabe, con mucho más no. El precio es el último de la vela diaria, no uno ejecutado. No se cuenta el dinero parado como garantía ni el riesgo
de que una pata se liquide.

## 180. Los dos stops del 40 % de la v16 en Hyperliquid con BANANA (29 y 30-12-2026, petición del usuario)

**Qué pasó** (registro y copia del 30-12):
1. **29-12:** corto de 11,83 BANANA a 2,5389 (30 $, el tope de 1/3) a las 06:21. A las 06:23 se cerraron 4,2 con ganancia. El resto
   (7,63) quedó aparcado 12,8 h mientras BANANA subía, y el stop del 40 % saltó a las 19:10 a 3,5557 (+40,05 %): **−7,74 $**. El registro
   da −25,8 % porque mezcla la parte cerrada con ganancia.
2. **30-12:** 8 h después, con BANANA ya un 50 % más cara que el día anterior, otro corto de 2,7 a 3,7573 (10 $) a las 03:15. BANANA
   subió un 43 % en media hora y el stop saltó a las 04:43 a 5,2757: **−40,5 %, −4,11 $**. El vigilante la pausó 24 h justo después (a164).
- Son los **dos primeros stops del 40 %** de la v16 de Hyperliquid (139 operaciones antes). La v16 de OKX, la v14 y la v15 no han tenido
  ninguna pérdida de más del 2 % en papel.
- **El stop funcionó como está diseñado**: aparcar el golpe hasta 7 días, con un stop de seguridad al 40 %. Con los dos, la v16 de
  Hyperliquid pasa de +0,34 $ a unos −4,6 $ en total.

**¿Es raro?** En el simulador (v16 en OKX, cuatro tramos, cuatro fases cada uno), el stop del 40 % salta pocas veces:
- jun-jul: RE (corto, −13,0 $), LAB (largo, −4,03 $) y OFC (corto, −3,28 $);
- ago-sep y oct-nov: ninguno;
- dic: CP (largo, −4,89 $).

Así que una o dos veces cada dos meses, de 3 a 13 $ cada una: los números de la v16 ya los incluyen. **Lo nuevo es volver a entrar
en la moneda después del stop.** En el simulador, tras los cinco stops solo hubo vuelta en RE: 8 operaciones en 24 h, con +0,44 $ y
ninguna mala. En BANANA, la vuelta perdió otro 40 %. Con un caso en vivo y cinco en el simulador no se puede distinguir nada del azar.

**Lo que se puede probar** (idea `mm-tras-stop-40`, regla fijada antes de mirar): en los cuatro tramos, frente a la v16,
- (A) tras un stop, nada en esa moneda durante 24 h (hoy son 5 min);
- (B) no abrir un corto si la moneda ha subido ≥ 30 % en 24 h, ni un largo si ha bajado ≥ 30 % (lo que propone el vigilante en a166).

Se pasa el verificador. GANA o EMPATA en fiabilidad → versión nueva a papel (los empates van a papel). Hyperliquid no está en el
simulador: la prueba se hace con los datos de OKX y se aplica igual a la gemela.

## 181. El cerebro sobre las entradas de la v16: ¿se sabe al entrar cuáles acabarán aparcadas? (30-12-2026, idea `cerebro-v16-aparcadas`, paso 1)

**Regla fijada antes de mirar** (ideas.json): MAL = la entrada no cierra con «maker». LightGBM con las variables oficiales del cerebro
(`F.ALL`, `features.py`), calculadas con el libro y las operaciones por segundo de los segundos ANTERIORES a cada entrada (sin BTC, liquidaciones ni
libro de 5 niveles: en el historial no están). Entrenado en los tramos anteriores y probado en el siguiente; el umbral sale solo del entrenamiento.
Pasa si AUC ≥ 0,60 en los tres tramos de prueba y saltarse las de encima del umbral mejora el capital en ≥ 2 de 3. Script: `research/cerebro_v16.py`.
Entradas: la v16 del simulador, fase 0 (jun-jul 717, ago-sep 812, oct-nov 682, dic 625).

```
31 variables; entradas por tramo [717, 812, 682, 625]; MAL [41, 94, 48, 48]
tramo sep: AUC 0.527 · umbral 1.010 · se salta 0 de 812 (0 MAL) · total +18.06 → +18.06 $ · peor día +0.00 → +0.00 · caída máx 0.00 → 0.00
tramo on: AUC 0.738 · umbral 1.010 · se salta 0 de 682 (0 MAL) · total +20.40 → +20.40 $ · peor día -2.24 → -2.24 · caída máx 2.24 → 2.24
tramo dic: AUC 0.601 · umbral 1.010 · se salta 0 de 625 (0 MAL) · total +6.85 → +6.85 $ · peor día -3.67 → -3.67 · caída máx 3.67 → 3.67
variables que más pesan (último modelo): ['b_maxbar_15', 'spread_bp', 'vsurge_60', 'ofi_60', 'hour', 'ofi_10', 'b_vsurge_5', 'b_range_60', 'ret_60', 'vol_60', 'bday_left', 'b_ret_5']
```

(Una primera pasada metía por error `_bid` y `_ask`, que son el precio en bruto y no variables del cerebro. Se repitió con la lista oficial;
apenas cambia: AUC 0,544 / 0,731 / 0,602.)

**Veredicto: NO PASA.** Ago-sep se queda en 0,53 y en ningún tramo saltarse entradas mejora el capital: el umbral que sale del
entrenamiento no se salta ninguna.

**Por qué** (lo que importa de verdad):

| Tramo | Entradas MAL | Cómo acaban | Suman | Las demás suman |
|---|---|---|---|---|
| jun-jul | 41 | 37 empates, 2 stops, 1 timeout, 1 cambio de contrato | −21,42 $ | +13,80 $ |
| ago-sep | 94 | 94 empates | +0,23 $ | +17,83 $ |
| oct-nov | 48 | 47 empates, 1 timeout | −2,24 $ | +22,63 $ |
| dic | 48 | 47 empates, 1 stop | −4,80 $ | +11,65 $ |

- Casi todas las aparcadas **acaban en empate y no cuestan nada**: aparcar funciona. Lo que cuesta son **2-3 stops o timeouts por tramo**
  (en jun-jul, 3 casos se llevan más de lo que gana todo lo demás).
- Así que «aparcada sí o no» es la pregunta equivocada. La buena es «¿esta entrada acabará en un stop?», y de eso hay **6 casos en
  cuatro tramos**: con eso no se aprende nada (CLAUDE.md, pregunta 3).

**Las cinco preguntas:**
1. Pierde frente a la regla. Oct-nov (0,74) y dic (0,60) muestran algo de señal, pero no se traduce en dinero.
2. Tiene sentido común: si las aparcadas no cuestan, saltárselas solo quita ganancias.
3. Se basa en 41-94 MAL por tramo, pero solo en 6 golpes caros.
4. El escéptico: «el cerebro aprende a predecir empates, que no importan».
5. Para que funcione:
   - (a) aprender los golpes caros con muchos más casos: más tramos (el repaso de lo montado), las 20 micro de papel juntas o la grabación en vivo (`vivo_v16`, ya apuntando);
   - (b) usar la puntuación para el tamaño (lote menor si la puntuación es alta) en vez de saltarse la entrada;
   - (c) las variables que faltan en el historial (Binance por delante, liquidaciones, libro de 5 niveles), que sí están en vivo.

**Revelación:** la v16 pierde dinero en los golpes, no en las aparcadas. El cerebro tiene que mirar los golpes, y para eso hacen falta muchos más casos.

### 180 (cont.). Resultado de `mm-tras-stop-40` en el simulador (30-12-2026)

**A, 24 h sin la moneda tras un stop:** verificador →
```
Verificador: A frente a v16
1. Capital final: diferencia total -0.11 $; la variante gana en 0 de 4 tramos, y en 0 de 16 fases
  tramo 1: v16 -5.92 · A -6.03 · diferencia -0.11 (fases: -0.4 +0.0 +0.0 +0.0)
  tramo 2: v16 +17.33 · A +17.33 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 3: v16 +21.12 · A +21.12 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
  tramo 4: v16 +0.04 · A +0.04 · diferencia +0.00 (fases: +0.0 +0.0 +0.0 +0.0)
2. Ruido: la diferencia cambia de un tramo a otro ±0.05 $; t de la diferencia por tramos -1.00 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (RE-USDT-SWAP, -0.11 $): queda -0.00 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-06-18, -0.11 $): queda -0.00 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 0 solo en v16 (0 con pérdida) y 0 solo en A (0 con pérdida)
6. Por días: t 3.36 → 3.35 · peor día -2.59 → -2.59 · caída -5.12 → -5.22
7. Diferencia día a día: 199 días, t -1.03 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: SIN EFECTO (casi no cambia ninguna operación)
Escéptico: solo cambian 0 operaciones: con menos de 30 no se distingue del azar.
A papel: no (no hace nada distinto: en papel no daría ningún dato).
```
En los cuatro tramos de OKX, la v16 casi nunca vuelve a una moneda en las 24 h siguientes a un stop. Solo cambia una fase de jun-jul (RE, −0,11 $).
Habría evitado la segunda pérdida de BANANA en Hyperliquid (−4,11 $), pero también las 9 operaciones ganadoras de entre medias.
Es una protección que en OKX casi nunca se activa: **sin efecto**.

**B, no ir contra un movimiento de ≥ 30 % en 24 h:** verificador →
```
Verificador: B frente a v16
1. Capital final: diferencia total -13.76 $; la variante gana en 1 de 4 tramos, y en 4 de 16 fases
  tramo 1: v16 -5.92 · B -6.24 · diferencia -0.31 (fases: -0.2 -0.2 -0.4 -0.4)
  tramo 2: v16 +17.33 · B +17.59 · diferencia +0.25 (fases: +0.3 -0.2 +0.5 +0.4)
  tramo 3: v16 +21.12 · B +8.56 · diferencia -12.56 (fases: -12.5 -12.8 -12.4 -12.5)
  tramo 4: v16 +0.04 · B -1.11 · diferencia -1.14 (fases: -2.1 -1.4 +0.9 -2.0)
2. Ruido: la diferencia cambia de un tramo a otro ±6.10 $; t de la diferencia por tramos -1.13 (con 4 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, -12.35 $): queda -2.18 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, -12.35 $): queda -2.18 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 307 solo en v16 (0 con pérdida) y 377 solo en B (0 con pérdida)
6. Por días: t 3.36 → 4.65 · peor día -2.59 → -2.59 · caída -5.12 → -5.15
7. Diferencia día a día: 199 días, t -1.16 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (a favor de la fiabilidad)
Escéptico: la diferencia no se repite con claridad (t por tramos -1.13, día a día -1.16).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```
El verificador dice EMPATA, pero mirado de cerca **no protege de nada**:
- de las 307 operaciones que B se salta, **ninguna era una pérdida**;
- la diferencia es casi toda AKE (oct-nov): mientras subía, la v16 ganó +12,75 $ con sus cortos, y B, al bloquearlos, gana +0,46 $;
- la t por días sube (3,36 → 4,65) porque desaparece ese día de ganancia grande, no porque haya menos días malos;
- el peor día no cambia (−2,59 $) y la caída empeora un poco (−5,12 → −5,15 $). En capital, −13,76 $ en total; sin AKE, −2,18 $.

**Las cinco preguntas:**
1. A: sin efecto. B: empata según el verificador, pero solo quita ganancias.
2. Sentido común: sí. Ir contra una subida fuerte es justo lo que da dinero a la v16 en OKX: el precio vuelve.
3. Casos: los stops del 40 % son 5 en el simulador y 2 en vivo; no se distingue nada del azar.
4. El escéptico: «BANANA es un solo caso en Hyperliquid, y B se lo cobra con una ganancia de 12 $ en OKX».
5. Para que funcione: separar las subidas que vuelven de las que siguen (`docs/direccion_aparcadas.md`: vuelve si es solo de la moneda,
   sin noticia y con poco volumen). Es el mismo objetivo que el cerebro (§181): los golpes caros. Hacen falta más casos, sobre todo de Hyperliquid.

## 182. El cerebro del escáner, paso 1: ¿la moneda buena una hora lo sigue siendo la siguiente? (30-12-2026, idea `cerebro-escaner`)

**Montaje.** El simulador en modo «todas» (`MM_TODAS=1`): la v16 cotiza **a la vez todas las monedas** con spread ≥ 4 pb (la v16 pide 12)
y volumen ≥ 5 M$, con un lote fijo de 10 $ y capital sin límite, de modo que ninguna moneda le quita sitio a otra. El resultado de una
moneda-hora es lo que dan las operaciones abiertas esa hora. Script: `research/cerebro_escaner.py persistencia`.

```
jj: 3002 moneda-horas cotizadas, 140 monedas, total -12.85 $ (el 10 % mejor +18.38 $) · pares seguidos 1563 · Spearman +0.369 · tras una hora positiva -0.0091 $/h (n 1072) · tras una no positiva +0.0025 $/h (n 491)
sep: 7409 moneda-horas cotizadas, 222 monedas, total -28.22 $ (el 10 % mejor +32.90 $) · pares seguidos 4439 · Spearman +0.421 · tras una hora positiva -0.0031 $/h (n 2930) · tras una no positiva -0.0056 $/h (n 1509)
on: 5670 moneda-horas cotizadas, 208 monedas, total -27.02 $ (el 10 % mejor +28.79 $) · pares seguidos 3353 · Spearman +0.452 · tras una hora positiva -0.0068 $/h (n 2321) · tras una no positiva -0.0074 $/h (n 1032)
dic: 2514 moneda-horas cotizadas, 130 monedas, total +11.22 $ (el 10 % mejor +16.83 $) · pares seguidos 1573 · Spearman +0.505 · tras una hora positiva +0.0043 $/h (n 1161) · tras una no positiva +0.0030 $/h (n 412)
```

**Por la regla fijada, pasa:** la correlación de Spearman es de +0,37 a +0,51, con el mismo signo en los cuatro tramos. Se sigue con el paso 2.

**Pero el dinero cuenta otra cosa:**

| Tramo | Moneda-horas | Positivas | Suman | Moneda-horas con < −0,5 $ (más de un 5 % del lote) | Suman | Resto de negativas |
|---|---|---|---|---|---|---|
| jun-jul | 3.002 | 66 % | +25,04 $ | 19 | −36,46 $ | −1,43 $ |
| ago-sep | 7.409 | 62 % | +48,28 $ | 40 | −73,77 $ | −2,73 $ |
| oct-nov | 5.670 | 63 % | +42,38 $ | 28 | −67,81 $ | −1,59 $ |
| dic | 2.514 | 70 % | +27,75 $ | 7 | −15,42 $ | −1,11 $ |

- Ampliar a todas las monedas **daría dinero de sobra** si no fuera por unas pocas horas desastrosas: **94 en cuatro tramos**, frente a
  más de 18.000 moneda-horas.
- Lo que se repite de una hora a la siguiente es sobre todo la **actividad** (la correlación). En dinero, una hora positiva no anuncia
  otra mejor, porque la media la deciden las horas desastrosas.
- El trabajo del cerebro del escáner es, por tanto, **evitar las horas desastrosas**: es la misma pregunta que el cerebro del peligro (B).
  Ahora con 94 casos en vez de 6, y con la recompensa a la vista: +143 $ en las horas positivas de los cuatro tramos.

**Escéptico:** «94 casos siguen siendo pocos, y el lote fijo de 10 $ con capital sin límite no es la v16». Se contesta en el paso 2: si el
modelo las evita fuera de muestra en ≥ 2 de 3 tramos, se pasa al simulador normal con el verificador.

### 182 (cont.). Paso 2: el modelo frente al filtro de 12 pb — NO PASA

LightGBM (regresión) con las 33 variables al empezar cada hora (`features.py`, más el resultado y las veces cotizada de la hora anterior), entrenado
con los tramos anteriores. Cotiza si predice > 0. Todo en el modo «todas», con lote de 10 $.

```
33 variables; moneda-horas por tramo [2994, 7390, 5657, 2499]
tramo f_sep: todas: 7390 h, -28.35 $, peor día -7.34, caída 35.06, desastrosas 40 · filtro 12 pb: 417 h, +5.18 $, peor día -3.65, caída 5.59, desastrosas 3 · cerebro: 3556 h, -16.37 $, peor día -5.00, caída 20.13, desastrosas 17
tramo f_on: todas: 5657 h, -27.06 $, peor día -6.59, caída 34.41, desastrosas 28 · filtro 12 pb: 555 h, +1.69 $, peor día -3.37, caída 6.98, desastrosas 5 · cerebro: 2623 h, -10.70 $, peor día -5.37, caída 16.77, desastrosas 13
tramo f_dic: todas: 2499 h, +11.09 $, peor día -4.50, caída 8.56, desastrosas 7 · filtro 12 pb: 322 h, +6.24 $, peor día -2.84, caída 2.84, desastrosas 1 · cerebro: 1031 h, +4.70 $, peor día -5.17, caída 5.86, desastrosas 3
variables que más pesan (último modelo): ['prev_y', 'spread_bp', 'b_ret_15', 'vol_60', 'ret_60', 'prev2_y', 'ret_300', 'flow_10', 'vol_300', 'b_ret_60', 'b_vsurge_5', 'b_pos_60']
```

**Veredicto: NO PASA.** El cerebro pierde frente al filtro de 12 pb en los tres tramos de prueba (−16,37 frente a +5,18 $; −10,70 frente a +1,69 $;
+4,70 frente a +6,24 $). Evita la mitad de las horas desastrosas, pero el filtro de 12 pb evita casi todas (3 de 40, 5 de 28 y 1 de 7 dentro).

**Por qué: el spread ya es el cerebro.** Resultado por spread al empezar la hora:
```
spread al empezar la hora (pb) → moneda-horas · $ · desastrosas, por tramo
jj 4-6: 752 · +1.67 · 2 | 6-8: 387 · +1.26 · 1 | 8-10: 225 · -0.94 · 3 | 10-12: 135 · -2.21 · 2 | 12-16: 74 · +0.04 · 1 | 16-25: 29 · +7.24 · 0 | 25-∞: 4 · -5.44 · 2 | <4: 1388 · -14.48 · 8
sep 4-6: 1821 · -5.72 · 8 | 6-8: 1098 · -11.42 · 7 | 8-10: 612 · -3.34 · 5 | 10-12: 286 · -1.68 · 2 | 12-16: 291 · -2.06 · 3 | 16-25: 113 · +4.75 · 0 | 25-∞: 13 · +2.49 · 0 | <4: 3156 · -11.36 · 15
on 4-6: 1177 · -10.21 · 6 | 6-8: 926 · -7.54 · 4 | 8-10: 552 · -14.19 · 7 | 10-12: 307 · +3.71 · 0 | 12-16: 362 · -3.38 · 3 | 16-25: 180 · -1.68 · 2 | 25-∞: 13 · +6.74 · 0 | <4: 2140 · -0.53 · 6
dic 4-6: 471 · +1.27 · 1 | 6-8: 419 · +1.45 · 1 | 8-10: 313 · +3.61 · 0 | 10-12: 225 · -1.43 · 2 | 12-16: 228 · +6.03 · 0 | 16-25: 90 · +0.01 · 1 | 25-∞: 4 · +0.21 · 0 | <4: 749 · -0.06 · 2
```
- Por debajo de 12 pb, ningún tramo de spread da dinero de forma constante, y ahí están casi todas las horas desastrosas: el spread estrecho es
  donde el flujo informado se come al creador de mercado.
- Por encima de 16 pb, casi siempre positivo. El filtro de 12 pb de la v16 está bien puesto; la v24 (umbral por moneda) lo afina.
- Lo que no pasa el filtro **no tiene dinero escondido** que un modelo con estas variables sepa encontrar.

**Las cinco preguntas:**
1. Pierde, en los tres tramos.
2. Tiene sentido común: es lo que dice la literatura de selección adversa (`docs/cerebro.md` §3.3).
3. Hay 94 horas desastrosas, suficientes para ver que el filtro ya las separa.
4. El escéptico: «faltan las variables que solo hay en vivo (Binance por delante, liquidaciones, OI, libro de 5 niveles), que son justo las que
   anuncian el flujo informado». Es cierto, y es la salida.
5. Para que funcione:
   - (a) las variables en vivo: la prueba del 06-01 y `vivo_v16`;
   - (b) en vez de bajar el filtro, **más mercados donde haya spreads de ≥ 12 pb** (Hyperliquid y X-Perps ya en papel, y otros exchanges que el VPS
     alcanza). Es la vía que ya apuntaba la §168.

**Revelación:** el dinero de las microtransacciones está en los spreads anchos, y no hay más que exprimir por debajo con lo que se ve en el libro.
Para ganar más, hacen falta más spreads anchos (más mercados) o información de fuera del libro (Binance, liquidaciones).

## 183. ¿Dónde más hay spreads anchos? (30-12-2026, petición del usuario: «Busca más mercados») — hecho el 02-01-2027 (resultado al final)

**Por qué:** la §182 dice que el dinero de las micro está en los spreads de ≥ 12 pb, y que en OKX global casi nunca hay alguna
moneda que pase el filtro (0,31 por pasada, §168). Para ganar más hacen falta más sitios con spreads anchos.

**Primero, lo legal** (búsqueda del 30-12; fuentes secundarias, a confirmar en los registros de la CNMV y ESMA antes de abrir cuenta):
- Desde el 1-07-2026, en España solo pueden operar con clientes los exchanges autorizados por MiCA. Los perpetuos necesitan además una licencia
  MiFID, y España los trata como CFD (apalancamiento máximo 2:1 para minoristas; la v16 va a 1×).
- Con perpetuos para España: **OKX Europe** (X-Perps, ya en papel), **Kraken** (Payward Europe, Chipre, MiFID), Coinbase, Bitstamp,
  Backpack EU y Nexo. Hyperliquid es descentralizado (ya en papel).
- Bitget, MEXC, HTX y BingX: sin licencia o con avisos de la CNMV. Binance no da de alta a clientes españoles. **No se usan** (regla: no sortear
  bloqueos). Binance y Bybit solo se miden como referencia y como dato.
- **Kraken, comisiones de derivados en el EEE:** maker 0,02 % y taker 0,05 % (a partir de 2,5 M$ en 30 días: 0,015/0,045 %). Igual que OKX.

**Foto de un minuto (30-12, 11:20 UTC):**
```
2026-12-30 11:20 UTC
OKX global (referencia): 557 perpetuos · vol ≥ 5 M$ 98 · de esos con spread ≥ 12 pb 1 · vol ≥ 1 M$ y ≥ 12 pb 21 · maker 0,02 %
     [('COAI-USDT-SWAP', 27.4, 1.7), ('BAND-USDT-SWAP', 22.1, 1.1), ('AXIS-USDT-SWAP', 22.1, 4.3), ('KGEN-USDT-SWAP', 21.5, 2.0), ('THETA-USDT-SWAP', 19.1, 1.1), ('AIXBT-USDT-SWAP', 18.7, 1.9), ('SHELL-USDT-SWAP', 17.8, 1.1), ('METIS-USDT-SWAP', 16.8, 1.7)]
OKX Europe X-Perps: 278 perpetuos · vol ≥ 5 M$ 13 · de esos con spread ≥ 12 pb 2 · vol ≥ 1 M$ y ≥ 12 pb 7 · maker 0,02 %
     [('VVV-USD_UM_XPERP-310704', 32.6, 1.0), ('PIEVERSE-USD_UM_XPERP-310822', 23.7, 2.2), ('DRAM-USD_UM_XPERP-310627', 20.7, 1.5), ('LIT-USD_UM_XPERP-310704', 19.8, 2.8), ('BTW-USD_UM_XPERP-311024', 15.5, 8.4), ('ONDO-USD_UM_XPERP-310620', 13.7, 1.4), ('TAO-USD_UM_XPERP-310523', 12.7, 9.6)]
Kraken (UE): 188 perpetuos · vol ≥ 5 M$ 12 · de esos con spread ≥ 12 pb 2 · vol ≥ 1 M$ y ≥ 12 pb 3 · maker 0,02 %
     [('PF_RIVERUSD', 30.4, 7.1), ('PF_WIFUSD', 16.5, 1.1), ('PF_STRKUSD', 16.5, 7.6)]
Bitstamp: 24 perpetuos · vol ≥ 5 M$ 4 · de esos con spread ≥ 12 pb 0 · vol ≥ 1 M$ y ≥ 12 pb 1 · maker ?
     [('LIT/USD-PERP', 13.1, 1.5)]
Hyperliquid: 41 perpetuos · vol ≥ 5 M$ 15 · de esos con spread ≥ 12 pb 0 · vol ≥ 1 M$ y ≥ 12 pb 2 · maker 0,015 %
     [('MEME', 25.2, 1.1), ('INIT', 14.3, 1.7)]
```
- **Kraken** tiene tantas monedas que pasen el filtro como las X-Perps (RIVER y STRK, con 7-8 M$ y 16-30 pb). Las mismas comisiones y
  legal en España: es el candidato.
- Bitstamp tiene pocos perpetuos y ninguno pasa. Coinbase no ofrece perpetuos por su API pública desde aquí.

**Medida de verdad:** `research/mercados_spread.py` repite la foto cada minuto durante 48 h. Corre en el contenedor desde el 30-12 a las 11:30 y en la
cola del VPS (`mercados-1`, primera de la lista; con Binance y Bybit). **Regla fijada:** un exchange pasa a la lista de candidatos si de media
pasan el filtro de la v16 (≥ 12 pb y ≥ 5 M$) **≥ 0,3 monedas por minuto**, lo que hay hoy en OKX global. Si Kraken pasa: grabarlo y una gemela
de la v16 en papel (`v16_kr`).

**Resultado de las 48 h (cola `mercados-1`, 31-12 03:50 → 02-01 03:50; el resumen se hizo el 02-01, tarde: se había quedado sin hacer).** 2.880
minutos. Monedas que pasan el filtro de la v16 (≥ 12 pb y ≥ 5 M$) por minuto, de media:

| Exchange | Por minuto | Minutos con alguna | Las que más | ¿Pasa (≥ 0,3)? |
|---|---|---|---|---|
| OKX Europe X-Perps | 0,86 | 58 % | BTW, HOME, TAO | sí (ya en real y papel) |
| **Kraken** | **0,52** | 42 % | STRK, RIVER, TAO, MSTRX | **sí** |
| OKX global (referencia) | 0,89 | 57 % | CNPY, O, POPCAT | sí (ya en papel) |
| Hyperliquid | 0,06 | 6 % | BANANA | no |
| Bitstamp | 0,00 | 0 % | — | no |
| Binance (solo dato) | 4,17 | 100 % | GALA, SPELL, CETUS | no se puede operar (no da de alta a España) |
| Bybit (solo dato) | 6,23 | 100 % | TRUMP, KORU, BANK | no se puede operar (sin licencia en España) |

Kraken pasa la regla: la v16 ya está en papel allí (`v16_kr`, revisión 29-01). Operar de verdad pediría una cuenta de Kraken (cosa del usuario).
Cuatro preguntas para Binance y Bybit: (1) otra estrategia: no, es un problema legal; (2) dato: sí, tienen 5-7 veces más monedas anchas, señal de
que el negocio existe; (3) de verdad: mucho más sitio para la micro; (4) cambia con el tiempo: si alguno obtiene licencia MiCA + MiFID en España,
volver a mirarlo (ROADMAP).


## 184. El módulo real de las micro, ensayado en la cuenta de prueba de OKX Europe (30-12-2026)

Pedido por el usuario («Pasa al módulo real»). `edge_lab/mm_real.py`: la «Microtransacciones v16 en X-Perps (prueba)» decide con el mismo
código que la de papel; sus órdenes van a OKX y sus llenados y comisiones son los de OKX. Encendida en el VPS con la clave de prueba
(EDGE_MM_REAL_MODE=demo), del mismo tamaño que la de papel (decisión del usuario).

**Límite de la cuenta de prueba:** tiene X-Perps de 55 de las 275 monedas, casi todas grandes, y su propio libro (otros spreads y volumen).
Las que elige la v16 (LIT, PIEVERSE, VVV el 30-12) no están: la de prueba casi nunca podrá operar. Por eso, un ensayo aparte de la mecánica,
`research/okx_ensayo_mm.py`, con el mismo código en DOGE.

**Resultado (VPS, 30-12 13:15 UTC): 10 de 10 pasos bien.**
- Poner una orden «solo maker»: 207 ms; moverla un tick (amend, un mensaje): 246 ms; quitarla: ~240 ms (+0,5 s de espera del ensayo).
- Entrada llenada como maker a 0,04679 (10 DOGE), comisión 0,000094 $ = 0,02 % (la maker de X-Perps), apuntada con lo que dio OKX.
- La estrategia quita la otra entrada y pone su venta de cierre «solo maker», solo para reducir, al objetivo (0,047).
- Stop: cierre a mercado, solo para reducir, en 404 ms; viaje apuntado con las comisiones reales (0,000328 $ = 0,02 % + 0,05 %).
- Cuadre final: OKX y la estrategia a cero, nada puesto.

**Lo que no prueba:** la ganancia (otro libro y una sola operación) ni los llenados parciales.

**Cortes de conexión (`research/okx_ensayo_corte.py`, VPS, 30-12 13:22): 7 de 7 bien.** (A) «Cancelar todo si me caigo» a 10 s con la
etiqueta del ensayo, sin renovarlo: OKX quita la orden sola a los 11,0 s (cancelSource 20). (B) Corte del WebSocket con una orden puesta:
el bucle del bot reconecta en 3,6 s, quita la vieja y vuelve a poner la que quiere la estrategia: una sola puesta. (C) Nada puesto al final.
El cancel-all-after pasa a ser por etiqueta (documentación de OKX): solo quita las órdenes del bot.

**Visto por el usuario en la web de OKX: las órdenes salían «Aislado 3x»** (la cuenta venía a 3x). Mismo tamaño y misma pérdida, pero
con margen aislado a 3x OKX liquida con un −33 %, antes que el stop del 40 %. Arreglado: 1x en cada moneda antes de su primera orden, y
sin 1x no se pone la orden (test). **Siguiente:** ver la de prueba unos días por si opera alguna moneda; el dinero real solo con un sí
del usuario y la v16 en X-Perps aprobada (su revisión es el 30-01).

**Llenados a medias (tarde del 30-12, `research/okx_ensayo_parcial.py`, siete intentos lanzados por el usuario).**
- **La cuenta de prueba no simula llenados a medias de las «solo maker»:** llenó de una sola vez órdenes de 640, 5.400, 108.130, 323.900 y
  1.080.380 DOGE (hasta 50.000 $ de juguete). En OPENAI nadie vendió a nuestro precio en 5 min, ni estando los primeros de la cola.
- **Sí se vio con mensajes de verdad lo que había que comprobar:** al cerrar 1.080.380 DOGE a mercado, OKX mandó **718 llenados a trozos** y
  el módulo los sumó exactos. También: la confirmación de cada orden llega y se entiende, y una «solo maker» movida que al llegar ya cruzaría
  la quita OKX («canceled by system», cancelSource 0) y el módulo la vuelve a poner.
- **Dos fallos del módulo real, arreglados con test:** (1) al mover una orden ya llenada en parte se mandaba en `newSz` solo lo que quedaba,
  y OKX pide el tamaño total (habría encogido la orden; visto en la documentación); (2) OKX rechaza una orden a mercado de más de `maxMktSz`
  contratos (100.000 en DOGE) y el rechazo de un cierre no se apuntaba en ningún sitio: un stop podía fallar sin aviso. Ahora los cierres se
  parten en trozos ≤ maxMktSz y cada rechazo se cuenta (`rechazo_cierre.<código>`) y queda como último error.
- **Lo que costó (cuadre del usuario, saldo 100.000 → 95.535 USDC):** casi todo, el cierre de 50.000 $: compra a 0,04628 y venta a 0,04297
  (1.000.000) y 0,033 (80.380), −4.377 $ de precio y −33 $ de comisiones. Con las otras pruebas, ≈ −4.457 $ calculados frente a −4.465 $
  de la cuenta; los 8 $ de diferencia son el redondeo de los precios medios que enseña OKX.
- **Lección para el real:** una orden a mercado grande en un libro fino se come el precio (−7 % de media y −29 % en el último trozo). Con
  35 $ por orden y las monedas de la v16 no debería pasar, pero antes de subir el tamaño hay que mirar la profundidad del libro.
- **Tercer fallo, el más grave (visto en el panel a las 18:00):** el bot escucha todas las órdenes de la cuenta, y la «v16 en X-Perps (prueba)»
  se apuntó los 759 llenados de los ensayos y se paró por no cuadrar con OKX (bien parada: el cuadre hizo su trabajo). Con dinero real, una
  orden puesta a mano en la misma cuenta se habría apuntado igual. Arreglado: solo cuenta los llenados de sus órdenes (prefijo «mm»), con test;
  su registro se limpia una vez y empieza de cero.

## 185. ¿Se devuelve el movimiento corto de las acciones grandes? (hueco-noche-devuelve y perdedoras-de-la-semana, 30-12-2026, tarde) — `research/reversion_acciones.py`

Dos formas de ir contra lo que acaba de pasar, en acciones de EE. UU. y sin dirección (1 $ comprado y 1 $ vendido). Reglas fijadas en su commit (3e15439) antes de mirar.
- **A, el hueco de la noche:** en la apertura, comprar el quinto de acciones con peor noche y vender el quinto con mejor; fuera al cierre.
- **B, las perdedoras de la semana:** comprar el quinto que peor va en cinco sesiones y vender el que mejor, un cierre después, y aguantar cinco sesiones.

102 grandes, velas de Yahoo, 2010 a 29-12-2026 (4.273 sesiones). Coste 2,7 pb ida y vuelta por pata; ×2, el doble. Por día y 1 $ por lado:

| | Bruto (t) | Neto ×1 (t) | Neto ×2 | Mitades ×1 | Sin el 2 % mejor | Desde 2024 (t) | Hyperliquid desde 2024 | Veredicto |
|---|---|---|---|---|---|---|---|---|
| A | +9,8 pb (7,4) | +4,4 pb (3,3) | −1,0 pb | +8,3 / +0,5 | −1,6 pb | −0,3 pb (−0,1) | −5,8 pb | **NO PASA** |
| B | +1,8 pb (1,4) | +0,7 pb (0,5) | −0,4 pb | +0,6 / +0,8 | −5,2 pb | +1,6 pb (0,4) | +0,1 pb | **NO PASA** |

A, entrando a las 10:30 en vez de en la apertura (velas de 1 h, 728 sesiones desde 02-2024): −3,5 pb netos (t −1,2). De la apertura a las 10:30, +3,2 pb en bruto (t 1,1).
A, bruto por año: 2010 +26,5 · 2014 +19,7 · 2018 +12,3 · 2022 +7,1 · 2024 +6,4 · 2025 +9,2 · **2026 −0,4**.

**Antes de contar el resultado.** (1) A ganó durante años y desde 2024 empata con cero; B no se distingue de cero ni sin costes. (2) Tiene sentido: es dinero para quien da liquidez en la
apertura, y ese trabajo se paga cada vez menos. (3) 4.273 sesiones; el tramo que decide, 751. (4) Escéptico: «la señal usa el mismo precio de apertura al que se entra, y parte es rebote que no se cobra».
Cierto: los +9,8 pb son un techo. (5) Qué haría falta: costes por debajo de 1 pb por pata, o acciones menos vigiladas, donde el spread es mayor. Hoy no hay ninguna de las dos cosas.
A desde 2024 y B se recalcularon aparte, sin las funciones del script: A da lo mismo (+5,0 pb brutos) y B, +9,1 pb por cesta de cinco sesiones, que son 1,8 al día.

**Límites.** Las listas son de hoy: faltan las empresas que se hundieron, y eso favorece a comprar perdedoras (a favor de las dos ideas). El precio es el de la bolsa, no el del perpetuo, y no se resta
el funding. El spread mediano de las acciones de Hyperliquid medido hoy (3,8 pb, más comisión) se parece más al coste ×2 que al ×1. Todo empuja a favor, y aun así no pasan. Cuatro preguntas: en `ideas.json`.

**De paso, sobre §181 y §182 (segundo par de ojos).**
- §181 dice que lo que cuesta son «2-3 stops o timeouts por tramo». Su tabla da 4, 0, 1 y 1 (contando un cambio de contrato). El veredicto no cambia; refuerza que hay pocos casos.
- §182: sumando su tabla, las 955 moneda-horas de 12-16 pb dejan +0,63 $ (7 desastrosas) y las 446 de 16 pb o más, +14,32 $ (5 desastrosas). El filtro de 12 pb está bien para no perder, pero **lo que gana está por
  encima de 16**. Son pocas horas malas y se vio después: queda como idea con regla fijada (`mm-v16-spread-16`), solo con datos de enero.

## 186. ¿Cabe el lote de las micro en el libro? Profundidad de los 5 mejores niveles (30-12-2026, tarea del ROADMAP) — `research/profundidad_libro.py`

Sale del ensayo de §184: vender 1.000.000 DOGE a mercado en la cuenta de prueba bajó el precio un 7 %. Con la grabadora del 28 y el 29-12
(book5_1s y bbo_1s, cada segundo), en las 42 monedas de OKX que tenían libro de 5 niveles grabado (las que elegían las micro), el **lado más
fino** de los 5 mejores niveles en dólares (el que se comería un cierre a mercado):

| | |
|---|---|
| Segundos en que no llega a **30 $** (el lote de hoy) | mediana entre monedas **0,1 %** (CORE 29 %, GPRO 3 %, PIEVERSE 2 %) |
| … a **100 $** | 0,7 % (CORE 62 %, ZIL 23 %, CRML 19 %, PIEVERSE 18 %) |
| … a **300 $** | 6,8 % (CORE 95 %, ZIL 69 %, CRML 52 %, PIEVERSE 50 %, VVV 45 %) |
| … a **1.000 $** | **60,7 %** |
| Profundidad mediana de las monedas más usadas | 250-1.500 $ (AXIS 445, TRUST 483, PIEVERSE 303, BEAT 1.578, HOME 1.371) |
| El 10 % peor de los segundos agitados (≥ 2 % en el último minuto, cuando salta un stop) | baja mucho: HOME 63 $, USAR 75 $, GPRO 32 $, CRML 30 $, CORE 1 $ |

**Lo que dice.** Con 100 € (lotes de ~30 $) el lote cabe casi siempre en los 5 niveles: un stop a mercado se come poco. Con lotes de 100 $
(unos 330 € de capital) empieza a no caber en algunas monedas, y justo en los momentos agitados. Con 300 $ por moneda (~1.000 €) no cabe en
la mitad de las monedas finas, y con 1.000 $ (~3.300 €) no cabe la mayor parte del tiempo. **Escalar las micro no es solo cuestión de
capital: las monedas que eligen tienen libros de cientos de dólares.** Con más capital habría que repartirlo en más monedas, limitar el lote
a una fracción de la profundidad, o cerrar los stops a trozos.

**Antes de contar el resultado.** (1) Es una medida, no un veredicto. (2) Tiene sentido: la v16 elige monedas de spread ancho, que son las de
poco libro. (3) Dos días y 42 monedas; los segundos agitados son pocos en algunas (49-1.500). (4) Escéptico: «son los perpetuos de OKX
global; las X-Perps de OKX Europe, donde iría el dinero real, tienen libros más finos aún». Cierto: hay que repetirlo con las X-Perps (la
grabadora guarda `xperp_spread` con el mejor nivel, no 5). Y más allá del 5.º nivel no se sabe cuánto hay. (5) Siguiente: medir lo mismo en las
X-Perps de las monedas de la v16 y, antes de subir el lote, fijar una regla tipo «lote ≤ X % de la profundidad de 5 niveles».

## 187. Cerebro del peligro: ¿se pueden prever las horas de bandazos? (idea `cerebro-peligro`, 30-12-2026, noche) — `research/cerebro_peligro.py`

Petición del usuario (30-12): el cerebro B de `docs/cerebro_replanteo.md`. Regla fijada en ideas.json antes de mirar. Las 128 pausas del
vigilante (`watcher.done`) se quedan en 46 sucesos únicos (moneda y hora), 30 de ellos con grabadora (14-29/12). En la hora del daño (la que
llevó a pausar), el precio se movió de máximo a mínimo una mediana del **11,6 %** (p25 8,7 %, p75 16,5 %) → bandazo = **rango ≥ 11,5 % en una hora**.
Casos: cada hora de cada moneda no fija de la grabadora (las que eligieron los escáneres de las micro): 3.748 horas de 97 monedas, 161 de bandazo.

```
Pausas únicas con grabadora: 30 · rango en la hora del daño: mediana 11.57%, p25 8.67%, p75 16.50% → UMBRAL 11.5%
Horas-moneda: 3748 · monedas 97 · peligro 161 (4.3%)
¿Se repite? P(peligro | hora anterior peligro) = 41.9% (160 horas) frente a 2.6% si no; tasa base 4.3%
Entrenamiento 2424 horas (120 peligro) · prueba 1324 horas (41 peligro)

PRUEBA (25-29/12): AUC modelo 0.857 (solo el rango de la hora anterior: 0.858)
Saltarse el 10 % con más riesgo (132 horas) evita 43.9% de las horas de peligro · acierto por hora saltada 13.6%
Regla simple «la hora anterior fue peligro»: salta 37 horas (2.8%), evita 26.8% · acierto por hora saltada 29.7%

VEREDICTO (regla fijada): NO PASA · AUC≥0,70 True · evita≥30 % True · bate a la simple False
Lo que más usa el modelo: p1_vol 511, p2_rng 498, p1_spr 379, p24_rng 364, p1_n 352, abs_ret 344
  2026-12-26: 171 horas, 5 peligro, AUC 0.89
  2026-12-27: 192 horas, 5 peligro, AUC 0.77
  2026-12-28: 342 horas, 13 peligro, AUC 0.89
  2026-12-29: 385 horas, 16 peligro, AUC 0.82
```

Con el mismo número de horas saltadas, el modelo y la regla simple evitan casi lo mismo (37 horas: 9 frente a 11; 66: 14 frente a 15; 132: 18
frente a 21, de 41).

**Lo que dice.** (1) **Los bandazos se repiten:** después de una hora con un rango ≥ 11,5 %, la siguiente también lo es el 42 % de las veces,
frente al 2,6 % si no (16 veces más). Con un rango anterior ≥ 8 %, el 28 %. (2) **El modelo no añade nada** a esa regla simple: AUC 0,857
frente a 0,858 solo con el rango de la hora anterior; ni Binance ni liquidaciones (aquí no están) hacían falta para esto. **NO PASA** según la
regla fijada (el modelo no bate a la simple), pero deja una regla simple con mucha señal: lo que el vigilante hace a mano, sin IA.

**Antes de contar el resultado.** (1) El modelo empata con la regla simple; la regla simple gana a no hacer nada en predecir bandazos.
(2) Sentido común: sí, la volatilidad se agrupa (es lo más sabido de los mercados). (3) Casos: 41 horas de bandazo en la prueba (≥ 30, vale);
el umbral sale de solo 30 pausas. (4) Escéptico: «predecir un bandazo no es perder dinero: la v16 puede ganar en las horas movidas (más
llenados, spread más ancho) y ya tiene sus stops». Cierto: falta lo que importa, el simulador. (5) Siguiente: en el simulador, la v16 sin
cotizar (o con medio lote) la hora siguiente a una hora con rango ≥ 8 % / 11,5 % de esa moneda, cuatro tramos y verificador fijo.

### 187 (cont.). `mm-pausa-tras-bandazo` en el simulador (30-12-2026, noche)

La v16 sin abrir nada en una moneda durante la hora de reloj siguiente a una hora con rango ≥ X (`MM_BANDAZO_PCT`, solo datos pasados; lo
abierto se gestiona igual). **Solo el tramo jun-jul:** borré por error los historiales de ago-sep, oct-nov y dic de este contenedor al liberar
disco (30-12); jun-jul es justo el tramo en que la v16 pierde, donde una protección debería lucirse.

| | Capital final jun-jul | Fases que gana | Operaciones que se salta (con pérdida) | Caída máx. | Peor día |
|---|---|---|---|---|---|
| v16 | −5,92 $ | — | — | 5,12 $ | −2,59 $ |
| X = 8 % | −9,46 $ (−3,54) | 0 de 4 | 360 (0) | 6,45 $ | −2,55 $ |
| X = 11,5 % | −7,19 $ (−1,26) | 0 de 4 | 100 (0) | 5,49 $ | −2,57 $ |

Verificador: EMPATA en contra de la fiabilidad en los dos (día a día t −2,12 y −1,90).

**Lo que dice.** Pausar tras un bandazo **quita solo ganadoras**: de las operaciones que se salta, ninguna era una pérdida, y pierde en las
cuatro fases. Es lo mismo que §180 (B): las horas movidas son las que más le dan a la v16, porque el precio vuelve; las pérdidas caras no
vienen de las horas siguientes a un bandazo. **Prever el peligro (§187) no sirve si el «peligro» es donde gana.**

**Antes de contar el resultado.** (1) Pierde (empate en contra de la fiabilidad, sin ganar ninguna fase). (2) Sentido común: sí, encaja con
§180 y con que la v16 vive de la volatilidad. (3) Un tramo, pero 100-360 operaciones distintas, todas ganadoras. (4) Escéptico: «falta probarlo
en los otros tres tramos». Cierto, pero en el tramo malo debería ayudar y empeora. (5) Para que funcionara: no prever horas movidas, sino
**cuáles de ellas siguen en la misma dirección** (`docs/direccion_aparcadas.md`), con lo que solo hay en vivo (Binance, liquidaciones).
Medio lote, en vez de no cotizar, quitaría la mitad de las mismas ganadoras: no se prueba.

## 188. Regla del lote: ¿qué pasa con la v16 si sube el capital? (idea `mm-regla-lote`, 30-12-2026, noche) — simulador

Petición del usuario (30-12). Regla fijada antes de mirar (ideas.json). Simulador de la v16 en jun-jul (el único tramo que queda aquí, §187),
con dos cosas nuevas: **impacto** en los cierres a mercado (ley de la raíz cuadrada, Y = 1: el precio sale peor en σ_día·√(nocional/volumen
24 h)) y **tope del lote** en el 0,02 % del volumen de 24 h. Las órdenes «solo maker» ya se llenaban solo con lo que mide cada operación que
pasa por su precio (llenados a medias): eso no cambia.

| Capital | Rentab. final | Caída máx. | Ganado en cerradas | Perdido en cerradas | Resultado final |
|---|---|---|---|---|---|
| 100 $ sin impacto (v16) | −5,92 % | −5,12 % | +14,18 $ | −14,07 $ | −5,92 $ |
| 100 $ con impacto | −5,95 % | −5,14 % | +14,18 $ | −14,07 $ | −5,95 $ |
| 1.000 $ con impacto | −4,01 % | −4,36 % | +38,56 $ | −72,51 $ | −40,11 $ |
| 3.000 $ con impacto | −2,57 % | −3,00 % | +49,31 $ | −120,24 $ | −77,08 $ |
| 10.000 $ con impacto | −0,76 % | −0,90 % | +50,51 $ | −120,24 $ | −75,88 $ |
| 10.000 $ sin impacto | −0,75 % | −0,89 % | | | |
| … con el tope del 0,02 % (1.000, 3.000, 10.000 $) | igual que sin tope (±0,01 %) | | | | |

**Lo que dice.**
1. **El impacto de los cierres a mercado casi no cuesta:** la v16 cierra a mercado unas 4 veces por tramo (stops y tiempos). Con 10.000 $,
   0,01 %. Por eso el tope del lote no cambia nada: **la regla del lote, tal como estaba pensada, NO PASA (no hace nada).**
2. **El límite de verdad son los llenados, no el libro de salida.** Lo ganado deja de crecer: 14 $ con 100 $, 39 $ con 1.000 $, 49-50 $ con
   3.000 y 10.000 $. Las órdenes grandes solo se llenan con lo que pasa por su precio, y eso no crece con el capital.
3. **Y lo perdido crece más que lo ganado:** de −14 $ a −72 $ y −120 $. Cuando una orden grande sí se llena entera es porque el precio la
   atraviesa con fuerza, justo antes de seguir en contra (selección adversa). Con 100 $ las cerradas empatan (+0,11 $); con 1.000 $ pierden
   −34 $. La rentabilidad en % «mejora» con más capital solo porque la mayor parte del dinero se queda sin usar.

**Antes de contar el resultado.** (1) La regla del lote: sin efecto. El hallazgo: la v16 tiene **capacidad limitada**, de unos pocos miles de
dólares en este tramo, y la selección adversa crece con el tamaño. (2) Sentido común: sí, es lo que les pasa a todos los creadores de mercado
pequeños: más tamaño, peores llenados. (3) Un tramo (jun-jul, el malo: aquí la v16 pierde incluso con 100 $), 708-716 operaciones por variante.
(4) Escéptico: «en el tramo en que la v16 pierde, todo empeora con el tamaño; hay que verlo en ago-sep y oct-nov, donde gana». Cierto: es lo
primero que hay que repetir. (5) Siguiente: la misma tabla en los tres tramos que monta el VPS (100, 300, 1.000 y 3.000 $), para saber hasta
qué capital la v16 gana más en dólares, y con qué capital empieza a perder por selección adversa. Si la capacidad es de cientos de dólares,
escalar las micro pasa por **más monedas y más mercados**, no por más lote.

## 189. ¿Pierden más la IBS de Intel y la reversión de Tesla con resultados dentro de la posición? (idea `calendario-resultados`, 30-12-2026, noche) — `research/ibs_resultados.py`

Tarea de la lista (investigador, §106). Regla fijada antes de mirar (ideas.json). Reglas de papel tal cual, velas diarias de Yahoo; resultados con
los 8-K de la SEC (punto 2.02) y el primer cierre que ya los conoce. BABA (también en papel) no presenta 8-K: fuera.

```
INTC (IBS < 0,1) · 94 resultados · 617 operaciones · 4 con resultados dentro
  todo        con resultados   4 op, media -5.07% · sin  613 op, media +0.45% · t -0.68 · Sharpe 0.78 → sin ellas 0.94
  hasta 2015  con resultados   0 op, media +nan% · sin  320 op, media +0.36% · t +nan · Sharpe 0.95 → sin ellas 0.95
  desde 2016  con resultados   4 op, media -5.07% · sin  293 op, media +0.54% · t -0.70 · Sharpe 0.72 → sin ellas 0.95
  peor con resultados: [-0.262, -0.086, 0.039] · peor sin: [-0.064, -0.063, -0.058]

TSLA (reversión −1,5 σ) · 116 resultados · 225 operaciones · 8 con resultados dentro
  todo        con resultados   8 op, media +0.37% · sin  217 op, media +0.72% · t -0.10 · Sharpe 0.64 → sin ellas 0.70
  hasta 2015  con resultados   1 op, media +8.33% · sin   66 op, media +0.19% · t +nan · Sharpe 0.26 → sin ellas 0.16
  desde 2016  con resultados   7 op, media -0.77% · sin  151 op, media +0.95% · t -0.46 · Sharpe 0.82 → sin ellas 0.98
  peor con resultados: [-0.127, -0.076, -0.048] · peor sin: [-0.096, -0.089, -0.088]
```

Las operaciones con resultados dentro: Intel 27-10-2022 +10,6 %, **01-08-2024 −26,2 %**, 30-10-2024 +3,9 %, 24-07-2025 −8,6 %; Tesla, ocho, de
−12,7 % a +17,2 %.

**Veredicto: NO CONCLUYENTE** (4 y 8 operaciones; la regla pedía ≥ 30). Las posiciones duran uno o dos días, así que casi nunca cogen unos
resultados: el 0,6 % de las de Intel y el 3,6 % de las de Tesla.

**Lo que dice.** Con resultados dentro, la operación es una moneda al aire mucho más grande: en Intel están la peor operación de su historia
(−26,2 %, cuatro veces peor que la peor sin resultados, −6,4 %) y la tercera mejor. Desde 2016, quitarlas sube el Sharpe de Intel de 0,72 a 0,95
y el de Tesla de 0,82 a 0,98, pero con 4 y 7 casos eso es ruido.

**Antes de contar el resultado.** (1) No concluyente: no gana ni pierde con lo que hay. (2) Sentido común: sí, los resultados multiplican el
movimiento de un día (§106: 3,7 % frente a 1,1 %); la IBS apuesta a un rebote pequeño, y unos resultados lo tapan. (3) 4 y 8 casos: nada que
distinguir del azar. (4) Escéptico: «estás mirando una sola operación de Intel (agosto de 2024)». Exacto. (5) Para que sirviera: más casos
(todas las IBS de acciones sueltas de §22-24 juntas, no solo las dos en papel) o tomarlo como **seguro** y no como ventaja: saltarse 4 de 617
operaciones cuesta casi nada y quita la cola de −26 %. Eso es decisión del usuario; haría falta un calendario de resultados con fecha previa
(la SEC solo da la fecha cuando ya ha pasado).

## 190. Órdenes RPI en las X-Perps: primera mirada al flujo de la app (30-12-2026, avance)

**Pregunta** (ROADMAP, tarea b2 de §178): las RPI (órdenes que solo se cruzan con los clientes de la app de OKX) pagan la misma
comisión que las normales. ¿Ese flujo de la app es bueno para quien le vende, es decir, el precio no se le va en contra después?

**Datos:** `research/rpi_grabar.py`, 8,1 h (30-12, de 13:40 a 21:40 UTC con cortes por los reinicios del contenedor), libro con y sin RPI
cada 3 s y todas las operaciones de 24 X-Perps: las de la v16 y las grandes. `python research/rpi_resumen.py rpi_*.jsonl.gz`.
Desde hoy el resumen lee también los archivos con un trozo cortado a medias.

| Monedas | Operaciones del flujo de la app | A 60 s, a favor del que pone la orden (media ponderada) |
|---|---|---|
| De la v16 | 619 (433 de ACU) | **−12,5 pb** (sin ACU: −3,9 pb con 186) |
| Grandes | ~2.000 (BTW 597, ZEC 409, STRK 369, HOME 313) | **−1,7 pb** |

- **Cuánto se esconde:** en las monedas pequeñas, el mejor precio es solo de RPI en el 30-67 % de las fotos (ACU 67 %, DRAM 60 %,
  FET 50 %). En BTC, ETH, SOL, XRP y el oro, casi nunca.
- **El flujo de la app no es un regalo:** a 30 y 60 s el precio va de media en contra de quien le vendió, sobre todo en ACU (−16/−20 pb).
  Los casos a favor (LIT, BASED, PENGU) son de 4 a 20 operaciones: no cuentan.

**Antes de contarlo:**
1. ¿Gana, empata o pierde? Pierde: en contra en las dos medias, y más que la comisión de maker (2 pb).
2. ¿Sentido común? Sí: si la app manda a las RPI los clientes «con prisa», es normal que estos lleven algo de información.
3. ¿Cuántos casos? Muchos en total, pero ACU pesa el 70 % del grupo v16, una sola tarde y cortes por medio.
4. ¿Escéptico? «Fotos cada 3 s: el precio de referencia es aproximado, y una tarde no es una semana.» Cierto: es un avance.
5. ¿Qué haría falta? Varios días seguidos (mejor en el VPS cuando se libere la cola, o aquí si el contenedor aguanta) y separar las
   horas de EE. UU. y de Asia. Si con una semana sigue en contra, poner RPI no aporta y se descarta (con las cuatro preguntas).

**Veredicto (avance): de momento, NO hay ventaja en poner órdenes RPI.** No se cambia nada en papel ni en vivo.

## 191. Tres ideas dentro del día en el S&P 500 y el Nasdaq 100 (30-12-2026)

**Ideas** (reglas fijadas antes en ideas.json): `idx-impulso-ultima-media-hora`, `idx-rango-apertura` e `idx-vuelta-tarde`.
**Datos:** velas de 1 min de HistData (`research/indices_minuto.py`, comprobadas con Dukascopy), de 2011 a 11-2026, unas 4.085 sesiones
por índice. **Coste:** 3 pb ida y vuelta (taker de Hyperliquid en modo growth más ~1 pb de spread); esfuerzo a 6 pb.
`python research/indices_intradia.py <carpeta>`.

| Idea | Índice | Bruto | Neto 3 pb | t | 2011-18 | 2019-26 | 100 → |
|---|---|---|---|---|---|---|---|
| Impulso de la última media hora | S&P 500 | −0,50 pb | −3,50 pb | −8,3 | −2,6 | −4,6 | 28 |
| | Nasdaq 100 | −0,05 pb | −3,05 pb | −6,6 | −2,3 | −4,0 | 33 |
| Rango de apertura | S&P 500 | +1,67 pb | −1,33 pb | −1,5 | −2,4 | −0,1 | 58 |
| | Nasdaq 100 | +2,72 pb | −0,28 pb | −0,2 | −2,5 | +2,2 | 82 |
| Vuelta de la tarde (días de ±1 %) | S&P 500 | −5,17 pb | −8,17 pb | −4,4 | −11,1 | −5,8 | 67 |
| | Nasdaq 100 | −2,70 pb | −5,70 pb | −4,4 | −7,8 | −4,2 | 62 |

(n: 3.567-3.730 operaciones en las dos primeras y 487-843 en la tercera.)

**Antes de contarlo:**
1. ¿Gana, empata o pierde? **Pierden las tres**, en los dos índices y en las dos mitades. Ninguna llega a 3 pb en bruto.
2. ¿Sentido común? Sí. El impulso de la última media hora se publicó con datos de 1993-2013 y en bruto aquí sale ~0: cuadra con los
   estudios posteriores que dicen que se ha ido apagando. Que «la vuelta» salga negativa en bruto (−5 pb) quiere decir que en los días
   muy movidos la última media hora **sigue** el movimiento: es lo que cuentan Baltussen, Da, Lammers y Martens (2021) con las
   coberturas de gamma de las opciones.
3. ¿Cuántos casos? Muchos: de 487 a 3.730 operaciones por idea e índice.
4. ¿Escéptico? «Los precios son de un CFD, no del futuro.» Comparados con Dukascopy son el mismo dato, y en media hora el CFD sigue al
   índice. Con un coste de 0 pb, aun así, ninguna pasaría la regla.
5. ¿Qué haría falta para que funcionara? Un coste de ~1 pb (entrar con órdenes límite en lugar de a mercado) haría que el rango de
   apertura del Nasdaq quedara en ~+1,7 pb, aún con t baja. Y está el revés de «la vuelta» (seguir los días de ±1 %): **+5,2 pb en bruto en
   el S&P 500 (t ≈ +2,8) y +2,7 en el Nasdaq (t ≈ +2,1)**. Es mirar después de ver el dato, así que solo puede ser una idea nueva que
   se pruebe en otros mercados (abajo).

**Las cuatro preguntas antes de descartar:**
1. ¿Otra estrategia? El rango de apertura podría servir como filtro de dirección del día para otras (por ejemplo, la IBS), no como
   operación suelta.
2. ¿Dato o señal? Sí: «día de ±1 % a las 15:30» es un suceso que ya predice algo, la continuación de la última media hora.
3. ¿Poco en euros o poco de verdad? Poco de verdad: en bruto, de −5 a +3 pb por operación.
4. ¿Cambia con el tiempo? Con comisiones de maker más baratas en Hyperliquid, o si sube mucho el volumen de opciones de 0 días
   (que alimenta lo de la gamma).

**Veredicto: las tres, DESCARTADAS.** Nueva idea apuntada: `idx-gamma-ultima-media-hora` (seguir los días de ±1 % en la última media
hora), para probarla **en otros índices** (DAX, Nikkei, FTSE en HistData) y en el S&P 500 después de 11-2026, con la regla fija.

## 192. ¿Sigue la última media hora a los días muy movidos fuera de EE. UU.? (30-12-2026)

**Idea** `idx-gamma-ultima-media-hora`, con la regla fijada en ideas.json después de §191 y antes de mirar estos datos: si de la apertura a
30 min del cierre el índice se ha movido ≥ 1 %, a favor hasta 1 min antes del cierre. Se prueba en **otros mercados**, porque en el S&P 500
se vio después del dato. HistData, 2011 a 11-2026 (Euro Stoxx solo hasta 01-2019), hora local de cada bolsa; el Nikkei cierra a las 15:30 desde el 05-11-2024.
`python research/indices_intradia.py gamma <carpeta> dax ftse nikkei eurostoxx`.

| Índice | n | Bruto | Neto 3 pb | t | 2011-18 | 2019-26 |
|---|---|---|---|---|---|---|
| DAX | 811 | +1,27 pb | −1,73 pb | −1,6 | −0,97 | −2,80 |
| FTSE 100 | 509 | +0,35 pb | −2,65 pb | −2,1 | −2,30 | −3,06 |
| Nikkei 225 | 662 | −0,65 pb | −3,65 pb | −2,5 | −2,89 | −4,37 |
| Euro Stoxx 50 | 508 | +1,65 pb | −1,35 pb | −1,0 | −1,26 | (5 casos) |
| *(S&P 500, donde se vio)* | 487 | +5,17 pb | +2,17 pb | +1,2 | | |

**Antes de contarlo:**
1. ¿Gana, empata o pierde? **Pierde** en los cuatro mercados nuevos; en bruto, de −0,7 a +1,7 pb, por debajo del coste.
2. ¿Sentido común? Sí: lo de la gamma de las opciones de 0 días es sobre todo cosa del S&P 500, y fuera de EE. UU. hay mucha menos.
   Que solo aparezca en el S&P concuerda con la explicación, pero también con el azar (se eligió mirando).
3. ¿Cuántos casos? 500-800 por índice: suficientes.
4. ¿Escéptico? «Fuera de EE. UU. no hay ese efecto de gamma, así que no era la prueba justa.» Puede ser, pero entonces solo queda el S&P 500,
   que no pasa el coste (t 1,2 neto) y se vio después del dato. Lo justo es mirarlo en el S&P 500 desde 12-2026, con datos nuevos.
5. ¿Qué haría falta? Costes de ~1 pb (límite en vez de mercado) y confirmarlo en el S&P 500 con datos posteriores.

**Cuatro preguntas antes de descartar:** (1) ¿otra estrategia? Como filtro: no abrir en contra del día en la última media hora de los días de
±1 % del S&P. (2) ¿dato o señal? Solo en el S&P 500. (3) ¿poco de verdad? Sí, unos pocos pb. (4) ¿cambia con el tiempo? Si crecen las
opciones de 0 días (y su gamma), en el S&P 500: mirarlo cada año con los datos nuevos.

**Veredicto: DESCARTADA fuera de EE. UU.**; en el S&P 500 queda pendiente de datos nuevos (desde 12-2026), sin operarla.

## 193. Spread de las acciones con la bolsa abierta y cerrada: Hyperliquid, Kraken y X-Perps (30-12-2026, avance)

**Datos:** `research/spread_acciones.py grabar`, 9 fotos del libro de 30-12 (5 con la bolsa de Nueva York abierta y 4 cerrada; la grabación
se cortó dos veces por los reinicios del contenedor). 62 acciones en X-Perps, 14 en Kraken y 40 en Hyperliquid (xyz). Spread completo
(compra-venta) mediano, en pb. `python research/spread_acciones.py resumen <carpeta>`.

| Sitio | Mediana de las acciones (abierta) | Cerrada |
|---|---|---|
| Hyperliquid (xyz) | **1,6 pb** | 2,7 pb |
| Kraken | 5,5 pb | 5,5 pb |
| OKX Europe (X-Perps) | 17,4 pb | 17,0 pb |

**Las de nuestras IBS, con la bolsa abierta** (deciden a las 15:58 de Nueva York):

| Acción | Hyperliquid | Kraken | X-Perps |
|---|---|---|---|
| Nasdaq-100 (XYZ100 / QQQ) | 0,4 | 4,5 | 4,9 |
| SOXL | 0,6 | — | 2,8 |
| Intel | 1,1 | — | 7,1 |
| Corea (EWY) | 1,6 | — | **24,2** |
| Tesla | 0,5 | 4,4 | 8,3 |
| Semiconductores (SMH) | 1,1 | — | — |
| Alibaba | 2,7 | — | — |

(«—»: no está entre las que grabó ese sitio.)

**Qué cambia para las IBS:**
- **Hyperliquid sigue siendo el sitio más barato con diferencia**: 1 pb o menos en casi todas las nuestras. Con la bolsa abierta, más estrecho que cerrada.
- **X-Perps cuesta de 2 a 7 pb más por lado en QQQ, SOXL, Intel y Tesla.** Frente a lo que gana una operación media (Intel, unos +45 pb),
  es una parte pequeña pero real: hasta ~15 % de la ventaja de Intel en ida y vuelta.
- **Corea (EWY) en X-Perps: 24 pb.** Eso se come buena parte de la ventaja: con lo de hoy, la IBS de Corea no tiene sentido en X-Perps.
- **Kraken queda en medio** (4-5 pb) en las que tiene.
- En Kraken y X-Perps apenas cambia con la bolsa abierta o cerrada; en Hyperliquid se estrecha al abrir la bolsa.

**Antes de contarlo:**
1. ¿Gana, empata o pierde? Hyperliquid gana claramente en spread; X-Perps pierde; Kraken en medio. La diferencia (de 3 a 20 pb) es mucho
   mayor que lo que varía entre fotos.
2. ¿Sentido común? Sí: Hyperliquid tiene mucho más volumen en estas acciones. (Ojo: en Hyperliquid el resumen da el volumen a 0, es un
   fallo del campo que lee, no del spread.)
3. ¿Cuántos casos? Solo 9 fotos de un día, el 30-12, entre fiestas: es un avance. Cuadra con la primera foto de §179.
4. ¿Escéptico? «Un día entre Navidad y Año Nuevo no es un día normal.» Cierto: se repite con una semana de enero.
5. ¿Qué haría falta para cambiarlo? Que X-Perps gane volumen en estas acciones (o un programa de creadores de mercado); que Hyperliquid
   suba comisiones o deje el modo growth.

**Veredicto (avance): el spread confirma Hyperliquid como el sitio más barato para las IBS de acciones; X-Perps sale de 2 a 7 pb más caro
(y Corea, 24 pb).** Para el dinero real esto pesa a favor de Hyperliquid, pero Hyperliquid no tiene licencia MiCA: es una decisión del usuario,
que se toma en las revisiones (abril-septiembre de 2027) con los datos del papel de cada sitio. No se cambia nada ahora.

## 194. Rotura del rango de apertura entrando con orden límite (30-12-2026)

**Idea** `idx-rango-apertura-limite` (petición del usuario, regla fijada antes en ideas.json): igual que `idx-rango-apertura` (§191), pero
tras la rotura se pone una orden límite en el borde del rango y solo entra si el precio vuelve a cruzarlo. Se anula a las 15:30 o si rompe
por el otro lado. Coste 1,5 pb (entrada maker, salida a mercado); esfuerzo a 3 pb. `python research/indices_intradia.py limite <carpeta>`.

| Índice | Operaciones | Bruto | Neto 1,5 pb | t | 2011-18 | 2019-26 | 100 → |
|---|---|---|---|---|---|---|---|
| S&P 500 | 3.522 | **−1,11 pb** | −2,61 pb | −2,9 | −4,22 | −0,84 | 38 |
| Nasdaq 100 | 3.557 | **−0,77 pb** | −2,27 pb | −1,9 | −4,38 | +0,10 | 41 |
| *(a mercado, §191)* | ~3.700 | +1,67 / +2,72 pb | | | | | |

**Antes de contarlo:**
1. ¿Gana, empata o pierde? **Pierde**, y peor que a mercado: el bruto cae unos 3 pb por operación, más de lo que se ahorra en coste (1,5 pb).
2. ¿Sentido común? Sí, es lo esperable: la orden límite **solo se llena cuando el precio vuelve atrás**, que es lo que pasa en las
   roturas falsas. Las roturas buenas siguen de largo y se quedan sin llenar. Es la selección adversa de las órdenes límite (la misma
   que en las micro, §188).
3. ¿Cuántos casos? 3.500 por índice: suficientes.
4. ¿Escéptico? «Con velas de 1 minuto, el llenado es aproximado.» Pero se ha contado a favor de llenar (basta con que el precio cruce el
   borde), así que la realidad sería igual o peor.
5. ¿Qué haría falta? Una señal que diga qué roturas van a seguir. Sin ella, ni a mercado ni con límite queda margen.

**Cuatro preguntas antes de descartar:** (1) ¿otra estrategia? Lo aprendido vale para cualquier entrada con límite «a favor de la
rotura»: el llenado elige los casos malos. (2) ¿dato o señal? Que una rotura vuelva al borde en la primera hora es un aviso de rotura
falsa; podría servir como suceso para la dirección del día. (3) ¿poco de verdad? Sí. (4) ¿cambia con el tiempo? No por las comisiones:
lo que lo mata es la selección, no el coste.

**Veredicto: DESCARTADA.** Las ideas dentro del día en índices (§191-194) quedan cerradas, salvo la revisión anual de la gamma en el S&P 500.

## 195. La curva del miedo: ¿avisa el VIX cuando cotiza por encima del VIX a tres meses? (vix-curva-invertida y vix-curva-vuelta, 31-12-2026) — `research/vix_curva.py`

El VIX mide lo que cuesta protegerse un mes; el VIX3M, tres. Lo normal es que el de tres sea más caro. Cuando se invierte (VIX ≥ VIX3M), alguien paga por protegerse ya.
Reglas fijadas en su commit (31ee090) antes de bajar los datos. Yahoo, 17-07-2006 a 30-12-2026, 5.147 cierres; la curva está invertida el 11 % de los días.
- **A, invertida:** largo cada sesión que sigue a un cierre con la curva invertida. 565 días en 67 episodios.
- **B, la vuelta:** largo 10 sesiones desde el primer cierre normal tras dos o más invertidos. 58 sucesos.

Coste 0,05 % ida y vuelta y funding de 0,025 % por noche. El control de A son los días sin inversión con el VIX igual de alto (≥ 28, 285 días); el de B, comprar otro día con un VIX parecido.

| | Bruto | Neto ×1 (×2) | Lo normal | Exceso, t | Control | Neto ≤ 2016 / ≥ 2017 | Veredicto |
|---|---|---|---|---|---|---|---|
| A · SPY (por día) | +0,089 % | +0,050 % (+0,036 %) | +0,044 % | 0,7 | **+0,174 %** | +0,028 / +0,091 % | **NO PASA** |
| A · QQQ (por día) | +0,118 % | +0,079 % (+0,065 %) | +0,064 % | 0,7 | **+0,220 %** | −0,008 / +0,241 % | **NO PASA** |
| B · SPY (10 sesiones) | +0,66 % | +0,36 % (+0,31 %) | +0,45 % | 0,4 | **+0,89 %** | +0,66 / −0,13 % | **NO PASA** |
| B · QQQ (10 sesiones) | +1,03 % | +0,73 % (+0,68 %) | +0,65 % | 0,6 | **+1,20 %** | +1,42 / −0,41 % | **NO PASA** |

Entrando un día tarde, el exceso de A sube a t 1,2 y 1,0, y el de B baja a 0,2 y 0,4. El peor episodio de A pierde un 24 % en SPY y un 31 % en QQQ.

**Lo que dice.** Con el mismo miedo, la bolsa rinde más cuando la curva está tranquila que cuando está invertida: invertida quiere decir que la caída sigue en marcha. Tampoco esos días de VIX alto
y curva tranquila se distinguen del azar frente al resto (t 1,3 en SPY y 1,7 en QQQ, 19 episodios), y es una comparación que era el control, no la idea.

**Antes de contar el resultado.** (1) Empata con estar comprado cualquier día y queda por debajo del control. No va a papel: el «empate» es con tener el índice, no con una estrategia nuestra. (2) Tiene
sentido: el miedo caro ya se vio que no avisa (§166). (3) 67 y 58 casos; pocos para una diferencia tan pequeña. (4) Escéptico: «desde 2017 A gana bastante más». Cierto (+0,132 % y +0,282 % al día en bruto),
pero son 31 episodios, con rebotes muy fuertes tras caídas bruscas, y el control gana todavía más. (5) Qué haría falta: más episodios; hay tres o cuatro al año.

**Límites.** El VIX cierra 15 minutos después que la bolsa, así que el dato del cierre no se tendría del todo a las 15:58: favorece a la idea. El funding es una cifra fija, y en los pánicos podría ser menor.
Cuatro preguntas: en `ideas.json`.

## 196. Barrido de liquidez del máximo/mínimo de ayer (ICT/SMC) en el S&P 500 y el Nasdaq 100 — descartada (31-12-2026)

**De dónde viene:** vídeo de TikTok n.º 6 (keyzecom, un panel de patrones ICT/«smart money» hecho con Claude); el usuario pidió probarlo («ve haciendo todas»). Regla fijada antes en `ideas.json` (`idx-barrido-liquidez`): entre 9:30 y 11:30 de Nueva York, si el precio pasa el máximo (o mínimo) de la sesión anterior y en ≤ 15 min un minuto cierra de vuelta dentro, ir a la contra; stop en el extremo del barrido; salida a las 15:59. Coste 3 pb (esfuerzo 6). Control: la misma regla en 20 versiones de cada día con sus velas de un minuto barajadas. Código: `research/indices_barrido.py`, datos de minuto de HistData 2011-2026.

```

=== sp500: 4090 sesiones, 1308 operaciones · bruto +0.82 pb ===
   coste 3 pb  todo    n  1308 · media  -2.18 pb · t -2.15 · gana 14.6 % · peor  -0.74 % · caída  -28.8 % · 100 →    74.5
   coste 6 pb  todo    n  1308 · media  -5.18 pb · t -5.11 · gana 14.4 % · peor  -0.77 % · caída  -51.7 % · 100 →    50.3
   coste 3 pb  2011-18 n   592 · media  -1.95 pb · t -1.30 · gana 15.9 % · peor  -0.70 % · caída  -14.7 % · 100 →    88.7
   coste 3 pb  2019-26 n   716 · media  -2.37 pb · t -1.73 · gana 13.5 % · peor  -0.74 % · caída  -19.0 % · 100 →    84.0
   por año (pb, 3 pb): 2011:-5.9 2012:-4.6 2013:+1.0 2014:-2.7 2015:+0.4 2016:-2.6 2017:-2.9 2018:+0.1 2019:+0.6 2020:-1.7 2021:-3.2 2022:+5.4 2023:-10.6 2024:-4.1 2025:-3.6 2026:-3.5
   control barajado (20): bruto medio +1.54 pb · p95 +2.89 · máx +4.75 · operaciones ~1171 · la de verdad no supera del p95

=== nasdaq100: 4090 sesiones, 1736 operaciones · bruto +1.88 pb ===
   coste 3 pb  todo    n  1736 · media  -1.12 pb · t -0.92 · gana 15.8 % · peor  -1.33 % · caída  -23.3 % · 100 →    80.6
   coste 6 pb  todo    n  1736 · media  -4.12 pb · t -3.39 · gana 15.5 % · peor  -1.36 % · caída  -53.4 % · 100 →    47.9
   coste 3 pb  2011-18 n   926 · media  -1.65 pb · t -1.16 · gana 15.6 % · peor  -1.33 % · caída  -20.9 % · 100 →    85.1
   coste 3 pb  2019-26 n   810 · media  -0.50 pb · t -0.25 · gana 16.0 % · peor  -1.22 % · caída  -16.4 % · 100 →    94.8
   por año (pb, 3 pb): 2011:-0.3 2012:-0.2 2013:-4.0 2014:-1.8 2015:-2.1 2016:-3.7 2017:-0.0 2018:-0.9 2019:-3.3 2020:+0.3 2021:+4.8 2022:+5.5 2023:-8.2 2024:-7.7 2025:+6.2 2026:-6.8
   control barajado (20): bruto medio +1.08 pb · p95 +3.65 · máx +3.92 · operaciones ~1361 · la de verdad no supera del p95
```

**Veredicto: pierde.** Con 3 pb, −2,2 pb por operación en el S&P (t −2,2) y −1,1 en el Nasdaq; negativa en las dos mitades. Lo decisivo es que **el bruto (+0,8 y +1,9 pb) no supera al de los días barajados** (media +1,5 y +1,1, p95 +2,9 y +3,7): el «barrido y vuelta» no ve nada que no salga ya en un precio al azar con las mismas velas. Solo gana el 15 % de las veces (el stop en el extremo del barrido salta casi siempre) y vive de unos pocos días largos.

1. **¿Gana, empata o pierde?** Pierde: neto negativo en los dos índices y en los dos tramos; el bruto está dentro del ruido del control.
2. **¿Sentido común?** Sí: es la tercera idea de «la vuelta» dentro del día que sale igual (§191, §194). Los niveles de ayer son públicos y los mira todo el mundo.
3. **¿Cuántos casos?** 1.308 y 1.736 operaciones: de sobra.
4. **¿Escéptico?** «Con otro stop, otra hora u otro nivel (sesión asiática, máximos iguales) saldría.» Puede ser, pero probar variantes hasta que una salga es pescar; la versión fijada antes no ve nada distinto del azar.
5. **¿Qué haría falta?** Una variante con razón propia (no la del vídeo) fijada antes, p. ej. solo los días con noticia macro a las 8:30, o barridos de niveles con mucho interés abierto en opciones. Apuntado como revelación, no como tarea.

Cuatro preguntas antes de descartar: (1) ¿otra estrategia? no; (2) ¿dato o señal? el barrido podría ser una variable más del cerebro, pero no lleva señal propia; (3) ¿poco de verdad? sí: el bruto es del orden del coste; (4) ¿cambia con el tiempo? por años no hay tendencia (2021-22 positivos, 2023-26 negativos).

## 197. Las estrategias de acciones contra comprar y mantener, y un bote compartido — el bote, descartado (31-12-2026)

**De dónde viene:** el prompt del «AI hedge fund» del TikTok n.º 3 exige ganar a comprar y mantener con costes y con 2022 dentro. Lo aplico a las 7 estrategias de acciones en papel (las microtransacciones no llevan dirección y no aplica). Reglas tal cual las de `edge_lab/strategies/ibs_hl.py` (BABA con su filtro de la media de 200), datos diarios de Yahoo 2011-2026, coste 10 pb ida y vuelta (esfuerzo 20; en Hyperliquid se paga ~4 pb). Código: `research/contra_mantener.py`.

```

=== ibs_hl (QQQ, ibs 0.3) · 2011-01-03 → 2026-12-30 · 777 operaciones ===
  comprar y mantener      +16.9% al año · Sharpe  0.85 · caída  -35.6% · 2022  -33.1% · 100 →      1211
  estrategia 10 pb         +8.3% al año · Sharpe  0.71 · caída  -20.1% · 2022   -0.9% · 100 →       358
  estrategia 20 pb         +3.2% al año · Sharpe  0.32 · caída  -32.7% · 2022   -7.0% · 100 →       165
  dentro el 26% de los días · por día dentro +13.4 pb frente a +7.1 pb de un día cualquiera · años en que gana a mantener: 6 de 16

=== ibs_hl_ewy (EWY, ibs 0.3) · 2011-01-03 → 2026-12-30 · 839 operaciones ===
  comprar y mantener       +4.4% al año · Sharpe  0.30 · caída  -50.8% · 2022  -27.5% · 100 →       200
  estrategia 10 pb         +7.1% al año · Sharpe  0.50 · caída  -31.3% · 2022   -2.9% · 100 →       299
  estrategia 20 pb         +1.6% al año · Sharpe  0.18 · caída  -58.8% · 2022   -8.2% · 100 →       130
  dentro el 28% de los días · por día dentro +11.5 pb frente a +3.4 pb de un día cualquiera · años en que gana a mantener: 7 de 16

=== ibs_hl_smh (SMH, ibs 0.3) · 2011-01-03 → 2026-12-30 · 829 operaciones ===
  comprar y mantener      +22.9% al año · Sharpe  0.83 · caída  -45.3% · 2022  -34.3% · 100 →      2674
  estrategia 10 pb        +14.5% al año · Sharpe  0.83 · caída  -26.9% · 2022   +8.2% · 100 →       866
  estrategia 20 pb         +8.7% al año · Sharpe  0.55 · caída  -41.0% · 2022   +2.1% · 100 →       380
  dentro el 29% de los días · por día dentro +21.1 pb frente a +10.0 pb de un día cualquiera · años en que gana a mantener: 4 de 16

=== ibs_hl_intc (INTC, ibs 0.1) · 2011-01-03 → 2026-12-30 · 414 operaciones ===
  comprar y mantener       +6.5% al año · Sharpe  0.36 · caída  -73.5% · 2022  -48.7% · 100 →       271
  estrategia 10 pb         +8.8% al año · Sharpe  0.62 · caída  -37.3% · 2022  +13.8% · 100 →       384
  estrategia 20 pb         +6.0% al año · Sharpe  0.45 · caída  -41.4% · 2022   +9.9% · 100 →       254
  dentro el 12% de los días · por día dentro +33.1 pb frente a +5.8 pb de un día cualquiera · años en que gana a mantener: 8 de 16

=== ibs_hl_soxl (SOXL, ibs 0.1) · 2011-01-03 → 2026-12-30 · 401 operaciones ===
  comprar y mantener      +26.3% al año · Sharpe  0.73 · caída  -90.5% · 2022  -85.8% · 100 →      4158
  estrategia 10 pb        +30.9% al año · Sharpe  0.88 · caída  -52.6% · 2022   -1.2% · 100 →      7348
  estrategia 20 pb        +27.7% al año · Sharpe  0.82 · caída  -56.3% · 2022   -4.5% · 100 →      4951
  dentro el 11% de los días · por día dentro +122.8 pb frente a +27.5 pb de un día cualquiera · años en que gana a mantener: 7 de 16

=== ibs_hl_baba (BABA, ibs200 0.2) · 2014-09-19 → 2026-12-30 · 221 operaciones ===
  comprar y mantener       -1.1% al año · Sharpe  0.18 · caída  -80.1% · 2022  -25.8% · 100 →        87
  estrategia 10 pb         +4.5% al año · Sharpe  0.47 · caída  -21.7% · 2022   +0.0% · 100 →       172
  estrategia 20 pb         +2.7% al año · Sharpe  0.30 · caída  -22.9% · 2022   +0.0% · 100 →       138
  dentro el 8% de los días · por día dentro +23.4 pb frente a +3.0 pb de un día cualquiera · años en que gana a mantener: 6 de 13

=== rev_hl_tsla (TSLA, rev -1.5) · 2011-01-03 → 2026-12-30 · 225 operaciones ===
  comprar y mantener      +40.1% al año · Sharpe  0.88 · caída  -73.6% · 2022  -65.0% · 100 →     21837
  estrategia 10 pb         +9.2% al año · Sharpe  0.64 · caída  -33.7% · 2022  +23.4% · 100 →       405
  estrategia 20 pb         +7.7% al año · Sharpe  0.55 · caída  -36.7% · 2022  +20.8% · 100 →       324
  dentro el 6% de los días · por día dentro +65.8 pb frente a +19.7 pb de un día cualquiera · años en que gana a mantener: 4 de 16
```

**Lo que dice:**
- **En dinero total, mantener gana en QQQ, SMH y Tesla** (+17, +23 y +40 % al año frente a +8, +15 y +9). La estrategia gana en EWY, Intel, SOXL y BABA.
- **En riesgo, gana la estrategia casi siempre:** caída máxima de la mitad o menos (QQQ −20 % frente a −36; SOXL −53 frente a −91; Intel −37 frente a −74) y **2022 plano o positivo en todas** (de −1 a +23 %) cuando mantener perdía entre −26 y −86 %. Sharpe mejor o igual en 5 de 7; peor en QQQ (0,71 frente a 0,85) y Tesla (0,64 frente a 0,88).
- **Están dentro poco tiempo** (6-29 % de los días) y **cada día dentro rinde 2-6 veces lo que un día cualquiera**: la ventaja es de cuándo entrar, no de estar.
- **El coste importa mucho:** con 20 pb, QQQ y EWY se quedan casi a cero. Con los ~4 pb de Hyperliquid van holgadas; en un sitio caro, no.

**Idea `cartera-acciones-compartida` (regla fijada antes):** un solo bote repartido entre las que tienen señal cada día, para que el dinero no esté parado.

```

=== cartera de las 7 · 2011-01-03 → 2026-12-30 · coste 10 pb ida y vuelta ===
  bote compartido         +18.4% al año · Sharpe  0.79 · caída  -37.6% · 2022   +3.4% · 100 →      1476
  (a) 1/7 fijo cada una   +12.9% al año · Sharpe  1.04 · caída  -16.5% · 2022   +7.5% · 100 →       690
  (b) mantener las 7      +24.5% al año · Sharpe  0.80 · caída  -52.2% · 2022  -46.5% · 100 →      3324
  bote: invertido el 48% de los días · media de estrategias dentro cuando hay alguna 2.48 · vueltas de capital al año 101
  2011-18: bote 0.23 · 1/7 fijo 0.41 · mantener 0.83 (Sharpe)
  2019-26: bote 1.21 · 1/7 fijo 1.47 · mantener 0.81 (Sharpe)

=== cartera de las 7 · 2011-01-03 → 2026-12-30 · coste 20 pb ida y vuelta ===
  bote compartido          +7.0% al año · Sharpe  0.39 · caída  -59.6% · 2022   -6.1% · 100 →       296
  (a) 1/7 fijo cada una    +9.2% al año · Sharpe  0.77 · caída  -21.5% · 2022   +3.5% · 100 →       407
  (b) mantener las 7      +24.5% al año · Sharpe  0.80 · caída  -52.2% · 2022  -46.5% · 100 →      3324
  bote: invertido el 48% de los días · media de estrategias dentro cuando hay alguna 2.48 · vueltas de capital al año 101
  2011-18: bote -0.27 · 1/7 fijo 0.07 · mantener 0.83 (Sharpe)
  2019-26: bote 0.87 · 1/7 fijo 1.24 · mantener 0.81 (Sharpe)
```

**Veredicto del bote: pierde.** Rinde más que darles 1/7 fijo (+18,4 % frente a +12,9 % al año), pero con Sharpe 0,79 frente a 1,04 y caída −38 % frente a −17 %. Concentra el capital en una o dos (a menudo SOXL) justo en los días malos, y el ir y venir del reparto (101 vueltas de capital al año) se come el coste. No pasa: Sharpe peor que (a) en los dos tramos.

1. **¿Gana, empata o pierde?** El bote pierde contra (a). Las estrategias sueltas: pierden en dinero contra mantener en 3 de 7 y ganan en riesgo en casi todas.
2. **¿Sentido común?** Sí: comprar caídas fuertes rinde por día dentro, pero estar fuera el 75 % del tiempo deja pasar los años de subida (2013, 2019-21, 2023-24).
3. **¿Cuántos casos?** 225-839 operaciones por estrategia, 16 años: suficiente.
4. **¿Escéptico?** «Las 7 se eligieron mirando estos mismos datos.» Cierto: es sesgo de selección y el resultado de (a) está inflado. Por eso el papel en vivo es lo que manda.
5. **¿Qué haría falta?** Para ganar a mantener también en dinero, usar el capital parado: (a) con apalancamiento moderado (con 2× daría ~+25 % al año con una caída de ~−33 %, frente a +24,5 % y −52 % de mantener; cuenta de servilleta, no probada) o mantener un índice y usar la señal para añadir encima. Apuntado como idea pendiente.

**Conclusión para la lista:** las de acciones no son «más dinero que mantener», son **«casi lo mismo con la mitad de caída y sin el 2022»**. Hay que medirlas así, y no meterlas en un sitio con más de ~10 pb de coste.


## 198. ¿Qué hacer con el dinero parado de las 7 de acciones? (acciones-capital-parado, 31-12-2026)

Regla fijada antes de probar (ideas.json). Las estrategias están fuera del mercado el 71-94 % de los días; con 1/7 fijo cada una
gana en seguridad pero deja casi todo el dinero quieto. Tres formas de usarlo, frente a (a) 1/7 fijo y (b) mantener las 7:
(A) media parte siempre comprada y la otra media con la señal; (B) el doble de tamaño al entrar, pagando un 8 % al año por lo que pase
del 100 %; (C) 1/7 fijo con el efectivo parado al 3 % al año. `python research/contra_mantener.py parado`:

```
=== capital parado · 2011-01-03 → 2026-12-30 · coste 10 pb ida y vuelta ===
  (a) 1/7 fijo            +12.9% al año · Sharpe  1.04 · caída  -16.5% · 2022   +7.5% · 100 →       690
  (A) base + señal        +19.5% al año · Sharpe  0.93 · caída  -33.1% · 2022  -22.4% · 100 →      1706
  (B) 2/7 al entrar       +25.1% al año · Sharpe  1.02 · caída  -31.7% · 2022  +11.8% · 100 →      3574
  (C) 1/7 + parado 3 %    +15.7% al año · Sharpe  1.24 · caída  -14.5% · 2022  +10.0% · 100 →      1027
  (b) mantener las 7      +24.5% al año · Sharpe  0.80 · caída  -52.2% · 2022  -46.5% · 100 →      3324
  2011-18: (a) +3.5%/0.41 · (A) +11.5%/0.78 · (B) +5.8%/0.40 · (C) +6.1%/0.68 · (b) +20.7%/0.83
  2019-26: (a) +23.1%/1.47 · (A) +27.9%/1.07 · (B) +48.0%/1.46 · (C) +26.2%/1.64 · (b) +28.6%/0.81
  regla (A) base + señal: +3 puntos True · Sharpe False · caída ≤ 30 % False · mitades ≥ mantener False → no pasa
  regla (B) 2/7 al entrar: +3 puntos True · Sharpe True · caída ≤ 30 % False · mitades ≥ mantener False → no pasa
  regla (C) 1/7 + parado 3 %: +3 puntos False · Sharpe True · caída ≤ 30 % True · mitades ≥ mantener False → no pasa

=== capital parado · 2011-01-03 → 2026-12-30 · coste 20 pb ida y vuelta ===
  (a) 1/7 fijo             +9.2% al año · Sharpe  0.77 · caída  -21.5% · 2022   +3.5% · 100 →       407
  (A) base + señal        +17.5% al año · Sharpe  0.86 · caída  -34.1% · 2022  -23.9% · 100 →      1310
  (B) 2/7 al entrar       +17.1% al año · Sharpe  0.76 · caída  -40.6% · 2022   +3.5% · 100 →      1242
  (C) 1/7 + parado 3 %    +11.9% al año · Sharpe  0.97 · caída  -17.5% · 2022   +5.9% · 100 →       605
  (b) mantener las 7      +24.5% al año · Sharpe  0.80 · caída  -52.2% · 2022  -46.5% · 100 →      3324
  2011-18: (a) +0.3%/0.07 · (A) +9.8%/0.68 · (B) -0.6%/0.06 · (C) +2.8%/0.34 · (b) +20.7%/0.83
  2019-26: (a) +18.9%/1.24 · (A) +25.7%/1.01 · (B) +38.0%/1.23 · (C) +21.9%/1.41 · (b) +28.6%/0.81
  regla (A) base + señal: +3 puntos True · Sharpe True · caída ≤ 30 % False · mitades ≥ mantener False → no pasa
  regla (B) 2/7 al entrar: +3 puntos True · Sharpe True · caída ≤ 30 % False · mitades ≥ mantener False → no pasa
  regla (C) 1/7 + parado 3 %: +3 puntos False · Sharpe True · caída ≤ 30 % True · mitades ≥ mantener False → no pasa
```

**Veredicto: ninguna pasa la regla.** (A) y (B) rinden más, pero sus peores caídas (−32/−33 %) pasan del tope de −30 %, y (A) cae
−22 % en 2022: lo que gana viene de mantener, y con ello vuelven las caídas. (C) mejora en todo (Sharpe 1,04 → 1,24, caída −16,5 % → −14,5 %),
pero suma solo +2,8 puntos al año (la regla pedía 3): no es una estrategia, es cobrar interés por el efectivo.
1. *¿Gana, empata o pierde?* (A) y (B) pierden en caída; (C) empata por poco con la regla y gana a (a) en todo.
2. *¿Sentido común?* Sí: más tiempo dentro → más rendimiento y más caída; cobrar por el efectivo no tiene contra.
3. *¿Cuántos casos?* 16 años diarios, cientos de operaciones por valor: suficiente.
4. *¿Escéptico?* «Las 7 se eligieron mirando los últimos años»: en 2011-18 el 1/7 fijo apenas gana (+3,5 % al año, Sharpe 0,41)
   y en 2019-26 vuela (+23 %, 1,47). Ninguna variante bate a mantener en las dos mitades. Esa diferencia entre mitades es la mayor
   duda de las estrategias de acciones en sí, más que de cómo repartir el dinero.
5. *¿Qué haría falta?* (C) solo exige dejar el efectivo donde cobre: en Hyperliquid el USDC parado no cobra nada; en un bróker
   (fondo monetario o letras) o en un depósito de stablecoin, sí. Apuntado como palanca, no como estrategia.


## 199. Las 7 de acciones por mitades: ¿elegidas por los últimos años? (31-12-2026)

Duda del §198: con 1/7 fijo rinden +3,5 % al año en 2011-18 y +23 % en 2019-26. `python research/acciones_mitades.py` (cada una con su
umbral, marcado con *, y con los vecinos; 10 pb; Sh = Sharpe; mant = Sharpe de mantener ese tramo; n = operaciones) y, al final, el
rendimiento por operación según la volatilidad de los 20 días antes de entrar (terciles de toda la muestra, solo para describir):

```
ibs_hl (QQQ) umbral 0.3
    +0.1  2011-18:  +3.2% Sh  0.44 (mant 0.84) n=163 | 2019-26:  +7.1% Sh  0.76 (mant 0.88) n=181 | años >0: 13/16
    +0.2  2011-18:  +3.4% Sh  0.41 (mant 0.84) n=275 | 2019-26:  +9.7% Sh  0.81 (mant 0.88) n=300 | años >0: 11/16
  * +0.3  2011-18:  +4.1% Sh  0.45 (mant 0.84) n=370 | 2019-26: +12.7% Sh  0.92 (mant 0.88) n=407 | años >0: 13/16
    +0.4  2011-18:  +3.3% Sh  0.35 (mant 0.84) n=423 | 2019-26: +14.2% Sh  0.92 (mant 0.88) n=463 | años >0: 12/16

ibs_hl_ewy (EWY) umbral 0.3
    +0.1  2011-18:  +1.0% Sh  0.16 (mant 0.08) n=183 | 2019-26: +10.0% Sh  0.83 (mant 0.45) n=208 | años >0: 12/16
    +0.2  2011-18:  +2.9% Sh  0.32 (mant 0.08) n=319 | 2019-26: +15.1% Sh  0.90 (mant 0.45) n=339 | años >0: 12/16
  * +0.3  2011-18:  +0.0% Sh  0.07 (mant 0.08) n=410 | 2019-26: +14.7% Sh  0.79 (mant 0.45) n=429 | años >0: 11/16
    +0.4  2011-18:  -2.8% Sh -0.14 (mant 0.08) n=480 | 2019-26: +13.6% Sh  0.70 (mant 0.45) n=468 | años >0: 8/16

ibs_hl_smh (SMH) umbral 0.3
    +0.1  2011-18:  +0.1% Sh  0.05 (mant 0.68) n=187 | 2019-26: +20.4% Sh  1.26 (mant 0.96) n=211 | años >0: 11/16
    +0.2  2011-18:  -0.2% Sh  0.04 (mant 0.68) n=325 | 2019-26: +27.4% Sh  1.30 (mant 0.96) n=329 | años >0: 12/16
  * +0.3  2011-18:  +1.7% Sh  0.20 (mant 0.68) n=410 | 2019-26: +28.9% Sh  1.23 (mant 0.96) n=419 | años >0: 13/16
    +0.4  2011-18:  +6.6% Sh  0.53 (mant 0.68) n=453 | 2019-26: +33.6% Sh  1.31 (mant 0.96) n=488 | años >0: 13/16

ibs_hl_intc (INTC) umbral 0.1
  * +0.1  2011-18:  +5.3% Sh  0.65 (mant 0.54) n=185 | 2019-26: +12.4% Sh  0.67 (mant 0.31) n=229 | años >0: 12/16
    +0.2  2011-18:  +9.0% Sh  0.78 (mant 0.54) n=314 | 2019-26: +20.2% Sh  0.84 (mant 0.31) n=361 | años >0: 11/16
    +0.3  2011-18:  +9.0% Sh  0.69 (mant 0.54) n=410 | 2019-26:  +8.9% Sh  0.44 (mant 0.31) n=443 | años >0: 11/16
    +0.4  2011-18: +10.1% Sh  0.69 (mant 0.54) n=471 | 2019-26: +16.7% Sh  0.63 (mant 0.31) n=500 | años >0: 14/16

ibs_hl_soxl (SOXL) umbral 0.1
  * +0.1  2011-18:  +2.6% Sh  0.23 (mant 0.69) n=196 | 2019-26: +67.0% Sh  1.31 (mant 0.79) n=205 | años >0: 10/16
    +0.2  2011-18:  +3.9% Sh  0.28 (mant 0.69) n=321 | 2019-26: +83.4% Sh  1.34 (mant 0.79) n=330 | años >0: 10/16
    +0.3  2011-18: +12.2% Sh  0.49 (mant 0.69) n=410 | 2019-26: +103.1% Sh  1.38 (mant 0.79) n=418 | años >0: 11/16
    +0.4  2011-18:  +6.7% Sh  0.37 (mant 0.69) n=459 | 2019-26: +78.4% Sh  1.14 (mant 0.79) n=485 | años >0: 11/16

ibs_hl_baba (BABA) umbral 0.2
    +0.1  2011-18:  +0.9% Sh  0.19 (mant 0.43) n= 40 | 2019-26:  +3.8% Sh  0.47 (mant 0.09) n= 70 | años >0: 8/13
  * +0.2  2011-18:  +0.8% Sh  0.14 (mant 0.43) n= 82 | 2019-26:  +6.6% Sh  0.62 (mant 0.09) n=139 | años >0: 7/13
    +0.3  2011-18:  +1.4% Sh  0.18 (mant 0.43) n=120 | 2019-26:  -1.8% Sh -0.05 (mant 0.09) n=185 | años >0: 6/13

rev_hl_tsla (TSLA) umbral -1.5
    -1.0  2011-18:  +3.9% Sh  0.29 (mant 0.88) n=204 | 2019-26: +18.8% Sh  0.89 (mant 0.89) n=234 | años >0: 10/16
  * -1.5  2011-18:  +4.8% Sh  0.36 (mant 0.88) n=109 | 2019-26: +13.7% Sh  0.96 (mant 0.89) n=116 | años >0: 12/16
    -2.0  2011-18:  +2.0% Sh  0.22 (mant 0.88) n= 48 | 2019-26:  +7.9% Sh  0.79 (mant 0.89) n= 47 | años >0: 9/16
ibs_hl       por operación (pb) vol baja/media/alta:    +9 /    -2 /   +46 · corr año-rend vs año-vol +0.53 · vol diaria media 2011-18 1.08% vs 2019-26 1.53%
ibs_hl_ewy   por operación (pb) vol baja/media/alta:   -16 /    +1 /   +58 · corr año-rend vs año-vol +0.89 · vol diaria media 2011-18 1.40% vs 2019-26 2.14%
ibs_hl_smh   por operación (pb) vol baja/media/alta:    +4 /   +11 /   +71 · corr año-rend vs año-vol +0.57 · vol diaria media 2011-18 1.37% vs 2019-26 2.36%
ibs_hl_intc  por operación (pb) vol baja/media/alta:    +4 /   +29 /   +76 · corr año-rend vs año-vol +0.62 · vol diaria media 2011-18 1.52% vs 2019-26 3.30%
ibs_hl_soxl  por operación (pb) vol baja/media/alta:   -19 /  +107 /  +308 · corr año-rend vs año-vol +0.67 · vol diaria media 2011-18 4.34% vs 2019-26 7.28%
ibs_hl_baba  por operación (pb) vol baja/media/alta:   +22 /    -7 /   +67 · corr año-rend vs año-vol +0.12 · vol diaria media 2011-18 2.04% vs 2019-26 2.93%
rev_hl_tsla  por operación (pb) vol baja/media/alta:    -4 /   +51 /  +164 · corr año-rend vs año-vol +0.58 · vol diaria media 2011-18 3.16% vs 2019-26 3.94%
```

**Lo que dice:**
- **No es un umbral elegido a dedo:** los vecinos dan casi lo mismo en cada valor y en cada mitad (salvo BABA, con pocas operaciones).
- **Las 7 ganan en las dos mitades** (en 2011-18 poco: +0 a +5 % al año), pero **solo Intel bate a mantener en las dos** (Sharpe 0,65/0,67
  frente a 0,54/0,31); EWY empata en la primera (0,07 frente a 0,08). QQQ, SMH, SOXL, Tesla y BABA solo baten a mantener en 2019-26.
- **La diferencia la explica la volatilidad, no la elección:** en las 7 la ganancia por operación crece con la volatilidad previa
  (QQQ +9 / −2 / +46 pb; SOXL −19 / +107 / +308), el rendimiento de cada año va con la volatilidad de ese año (correlación +0,5 a +0,9,
  salvo BABA) y 2019-26 fue mucho más nervioso (QQQ 1,08 % → 1,53 % diario). Comprar caídas cortas paga cuando el mercado se mueve mucho.

1. *¿Gana, empata o pierde?* Las 7 se sostienen en las dos mitades (no pierden); frente a mantener, solo Intel gana en las dos.
2. *¿Sentido común?* Sí: la vuelta a la media de un día para otro es mayor cuando los movimientos son más grandes (más pánico que deshacer).
3. *¿Cuántos casos?* 40-500 operaciones por valor y mitad: suficiente salvo BABA.
4. *¿Escéptico?* «Si vuelve la calma de 2011-18, las 7 ganarán poco.» Es cierto: el riesgo no es que estén elegidas a dedo, es
   que dependen de que siga habiendo volatilidad.
5. *¿Qué haría falta?* Saber cuándo operar: idea nueva `acciones-solo-con-volatilidad` (regla fijada en ideas.json antes de probar).


## 200. Las 7 de acciones solo con el mercado nervioso (acciones-solo-con-volatilidad, 31-12-2026)

Regla fijada antes de probar (ideas.json). Cada estrategia descarta la entrada si la volatilidad de 20 días no supera su mediana del año
anterior (sin mirar el futuro; la salida no cambia). `python research/contra_mantener.py volatilidad`:

```
Valor a valor (10 pb), Sharpe base → con filtro:
  ibs_hl       operaciones  777 →  422 · 2011-18  0.45 →  0.45 · 2019-26  0.92 →  0.89 · mejora en las dos: False
  ibs_hl_ewy   operaciones  839 →  443 · 2011-18  0.07 →  0.38 · 2019-26  0.79 →  0.96 · mejora en las dos: True
  ibs_hl_smh   operaciones  829 →  443 · 2011-18  0.20 →  0.13 · 2019-26  1.23 →  1.19 · mejora en las dos: False
  ibs_hl_intc  operaciones  414 →  245 · 2011-18  0.65 →  0.72 · 2019-26  0.67 →  0.59 · mejora en las dos: False
  ibs_hl_soxl  operaciones  401 →  243 · 2011-18  0.23 →  0.48 · 2019-26  1.31 →  1.26 · mejora en las dos: False
  ibs_hl_baba  operaciones  221 →  114 · 2011-18  0.14 → -0.22 · 2019-26  0.62 →  0.65 · mejora en las dos: False
  rev_hl_tsla  operaciones  225 →   97 · 2011-18  0.36 →  0.37 · 2019-26  0.96 →  1.02 · mejora en las dos: True
  mejora en las dos mitades en 2 de 7 (la regla pide ≥ 5)

=== cartera 1/7 fijo · 2011-01-03 → 2026-12-30 · 10 pb ===
  (a) 1/7 fijo            +12.9% al año · Sharpe  1.04 · caída  -16.5% · 2022   +7.5% · 100 →       690
  con filtro de nervios   +11.9% al año · Sharpe  1.09 · caída  -12.7% · 2022   +2.4% · 100 →       598
  2011-2018: (a) +3.5% / Sh 0.41 · filtro +4.1% / Sh 0.55
  2019-2026: (a) +23.1% / Sh 1.47 · filtro +20.1% / Sh 1.46
  regla: Sharpe +0,10 False · rinde ≥ −2 puntos True · caída no peor True · mitades False · valores False → no pasa

=== cartera 1/7 fijo · 2011-01-03 → 2026-12-30 · 20 pb ===
  (a) 1/7 fijo             +9.2% al año · Sharpe  0.77 · caída  -21.5% · 2022   +3.5% · 100 →       407
  con filtro de nervios    +9.9% al año · Sharpe  0.92 · caída  -15.3% · 2022   -0.5% · 100 →       449
  2011-2018: (a) +0.3% / Sh 0.07 · filtro +2.4% / Sh 0.34
  2019-2026: (a) +18.9% / Sh 1.24 · filtro +17.9% / Sh 1.32
  regla: Sharpe +0,10 True · rinde ≥ −2 puntos True · caída no peor True · mitades True · valores False → no pasa
```

**Veredicto: no pasa la regla; es un empate que mejora la fiabilidad.** Con 10 pb la cartera sube el Sharpe solo +0,05 (pedía +0,10),
rinde 1 punto menos al año y cae menos (−16,5 % → −12,7 %). Con 20 pb pasa todo lo de la cartera (Sharpe 0,77 → 0,92, caída −21,5 % → −15,3 %,
más rendimiento) porque opera la mitad de veces. Pero valor a valor solo mejora en las dos mitades en EWY y Tesla (2 de 7; pedía 5):
no es una mejora general, en QQQ, SMH e Intel apenas cambia y en BABA empeora en 2011-18.
1. *¿Gana, empata o pierde?* Empata: las diferencias de Sharpe por valor (±0,05) son menores que lo que varía entre mitades.
2. *¿Sentido común?* Sí: quitar las entradas tranquilas, que ganan poco, baja la caída y las comisiones sin perder mucho.
3. *¿Cuántos casos?* 100-450 operaciones por valor con filtro: suficiente.
4. *¿Escéptico?* «Con la mitad de operaciones, lo que mejora es sobre todo el coste.» Cierto: con 20 pb sale mejor que con 10.
5. *¿Qué haría falta?* Saber el coste real de cada una en Hyperliquid: si está más cerca de 20 pb que de 10, el filtro vale la pena.
   Los empates van a papel (decisión del usuario, 27-12), pero este cambia la fiabilidad (menos caída): decide el usuario.


## 201. ¿Y si apalancamos las 7 de acciones? (idea `acciones-apalancamiento`, petición del usuario; 31-12-2026) — `research/apalancamiento_acciones.py`

**Pregunta del usuario.** Si a 1× funcionan con porcentajes pequeños, ¿no funcionarían igual con apalancamiento? Con las micro ya se probó (§176:
no, porque las ganancias no crecen con el tamaño y las pérdidas sí). Aquí, con las 7 de acciones, donde una orden de más tamaño se llena igual.
Regla fijada antes (ideas.json). Cartera 1/7 fijo, Yahoo diario 2011-2026, margen aislado por estrategia, liquidación si el mínimo del día cae
1/L − 0,5 % desde el cierre anterior (se pierde 1/7 del capital).

| Filtro de nervios | L | al año | caída máx. | peor año | mitades 2011-18 / 2019-26 | liquidaciones | regla |
|---|---|---|---|---|---|---|---|
| no | 1 | +11,0 % | −19,0 % | −11,8 % | +1,8 / +21,0 % | 0 | vale |
| no | 1,5 | +16,3 % | −27,6 % | −17,5 % | +2,3 / +32,1 % | 0 | vale |
| no | 2 | +21,4 % | −35,5 % | −23,0 % | +2,7 / +43,5 % | 0 | no |
| no | 3 | +29,8 % | −49,4 % | −33,3 % | +2,7 / +63,9 % | 1 (SOXL) | no |
| **sí** | 1 | +10,8 % | −14,2 % | −4,3 % | +3,2 / +19,0 % | 0 | vale |
| **sí** | **1,5** | **+16,2 %** | **−20,7 %** | **−6,6 %** | +4,6 / +29,1 % | 0 | **vale** |
| **sí** | 2 | +21,5 % | −26,9 % | −9,0 % | +5,9 / +39,4 % | 0 | vale |
| sí | 3 | +30,6 % | −38,2 % | −14,0 % | +8,0 / +58,0 % | 1 (SOXL) | no |
| sí | 4-5 | +40 / +50 % | −48 / −57 % | −19 / −25 % | | 3-6 | no |

(10 pb ida y vuelta, funding 10 %/año.) **Costes:** el funding real del perpetuo del Nasdaq en Hyperliquid fue de −0,6 % al año en diciembre
(a nuestro favor); con 0 % de funding, 2× da +23,7 % y −24,4 %. Con 20 pb, 1,5× da +13,1 % y −24,7 %, y 2× +17,2 % y −32,3 %. Con 30 pb,
1,5× da +10,1 % y −32,8 %, y **2× ya no vale** (−41,8 %). Kelly teórico (sin colas): 9,3×; media Kelly 4,7×. Con las colas de SOXL, a partir
de 3× aparecen liquidaciones.

**Lo que dice.** Aquí el apalancamiento sí escala, al contrario que en las micro: el Sharpe no cambia (≈ 1,0 con el filtro) y las ganancias
y las pérdidas crecen juntas. **No crea ventaja: la multiplica, y multiplica las caídas igual.** 1,5× con el filtro pasa la regla con todos
los costes probados; 2× la pasa con costes bajos (≤ 20 pb).

**Antes de contar el resultado.** (1) Pasa con 1,5× (y 2× con costes bajos), pero solo frente a la propia regla: no hay «ventaja nueva».
(2) Sentido común: sí; si una estrategia gana poco y seguro, pedir prestado barato para hacer más tamaño es lo de siempre, mientras el
préstamo cueste menos de lo que gana. (3) 15 años, miles de operaciones, pero **la primera mitad gana poco** (+3 a +6 % al año con 1-2×) y
2024-26 tira mucho (2026: +67 % a 1×). (4) Escéptico: «las 7 se eligieron mirando el pasado (§199) y en papel llevan 1-3 operaciones cada
una; apalancar algo que aún no se ha visto en vivo es apalancar la incertidumbre». (5) Siguiente: nada en papel (el papel apalancado es la
misma cuenta multiplicada). Se decide al pasar a real: **empezar a 1× y subir a 1,5× solo si el papel confirma el coste por operación.**

**Cuentas de sueldo** (1.500 €/mes = 18.000 €/año, retirando solo al llegar): con 100 € y nada más, ni con 2× se llega en menos de 35 años.
Aportando 200 €/mes: 21 años a 1×, 15 a 1,5×, 11 a 2×. Aportando 500 €/mes: 14, 10 y 8 años. **El cuello de botella es el capital, no el %.**


## 202. Plan maestro: por qué no 10× y cuánto falta para un sueldo (31-12-2026, petición del usuario) — `docs/plan_maestro.md`

**Apalancamiento de 1× a 10×** (cartera de las 7 con filtro, 20 pb, funding 5 %): capital final de 100 € en 15 años 418 (1×), 1.462 (2×),
9.666 (4×), 71.920 (8×), 56.205 (10×), con caídas de −16 % a −95 % y 0 a 48 liquidaciones. **Con la ventaja a la mitad:** 195, 320, 462,
164 y **28**; a un cuarto: 134, 149, 101, 8 y 1. Días de golpe desde 2011 (mínimo ≤ −10 % frente al cierre anterior): SOXL 309, TSLA 62,
INTC 26, BABA 15, EWY 9, SMH 7, QQQ 2. Apalancar mucho solo vale si la ventaja real es la que dice el pasado; si es menor, arruina.

**Micro v16 en días** (simulador, 4 tramos, cargando las aparcadas al final de cada tramo): 198 días, +0,164 %/día, sd 1,25 %, peor día
−7,5 %. Correlación diaria con la cartera de acciones a 1,5×: −0,13 (137 días comunes; semanal −0,13).

**Monte Carlo** (5.000 futuros, bloques de 20 días en acciones y 10 en micro; mitad en micro hasta su capacidad, resto en acciones a 1,5×):
ver la tabla de `docs/plan_maestro.md`. Prudente (ventaja a la mitad, micro hasta 1.000 €), 100 € + 500 €/mes: mediana 106.177 € a los
10 años (p10 75.448, p90 159.852; aportado 60.600 €), P(≥ 100.000 €) 59 %, P(caída ≥ 30 %) 10 %. Sin aportar, ningún escenario llega.

**Lectura.** (1) No es una estrategia nueva: es la suma de las que ya tienen evidencia, con frenos. (2) Sentido común: sí; el % alto de las
micro solo cabe con poco dinero y el que escala gana menos. (3) Micro: 198 días; acciones: 15 años. (4) Escéptico: «la mediana del
prudente se apoya en las aportaciones; el trading añade unos 45.000 € en 10 años». Cierto, y así se dice en el plan. (5) Siguiente: la
capacidad de las micro, que es lo que más mueve las cifras.


## 203. ¿Cuánto se puede ganar en 2 meses? (31-12-2026, petición del usuario: «busco a corto plazo, 1-2 meses») — ventanas de 42 sesiones

Cartera de las 7 con filtro (20 pb, funding 5 %), todas las ventanas de 2 meses desde 2011, **con la ventaja entera del pasado** (optimista):

| Apal. | Mediana | 1 de cada 10 mejores | Mejor | P(+50 %) | P(× 2) | P(−30 %) | Peor |
|---|---|---|---|---|---|---|---|
| 1× | +0,6 % | > +6 % | +37 % | 0 % | 0 % | 0 % | −10 % |
| 2× | +1,1 % | > +12 % | +84 % | 1,1 % | 0 % | 0 % | −20 % |
| 5× | +2,6 % | > +29 % | +309 % | 3,6 % | 1,6 % | 1,9 % | −45 % |
| 10× | +4,0 % | > +60 % | +726 % | 12,3 % | 4,2 % | 7,3 % | −81 % |

Micro v16 (simulador, tramos de ~2 meses sobre 100 $): −5,9 · +17,3 · +21,1 · 0,0 %.
**Lectura:** en 2 meses, lo más alto con evidencia es la micro con poco capital (0 a +20 %). Duplicar en 2 meses solo pasa 4 de cada 100
veces incluso a 10× y con la ventaja entera; con media ventaja, menos, y a cambio de 7 de cada 100 veces perder más de un 30 %. Es una
lotería, no un plan. Lo que más % da a corto plazo son los días de frenesí de las micro (AKE dio el 70 % de un tramo): idea `mm-dias-frenesi`.


## 204. Días de frenesí de las micro (`mm-dias-frenesi`, exploratorio; 31-12-2026) — `research/mm_frenesi.py`

Regla fijada antes (ideas.json): señal si las primeras 20 operaciones del día de una moneda tienen espera mediana ≤ 15 s y neto ≥ +0,15 %.
4 tramos de la v16 en el simulador. **NO PASA:** 6 moneda-días con señal (pedía 10): LAB 13-07, UP 23-08, APR 19-10, AKE 05-11, CP 23-11,
UP 25-12. Diseño (jun-sep): el resto del día con señal gana +0,095 % por operación frente a +0,132 % del resto (al revés). Prueba (oct-dic):
+0,284 % frente a −0,003 %; esos días dieron 12,38 de los 22,50 $ de oct-nov. LAB el 13-07 dio señal y fue el día del golpe que se aparcó:
**un frenesí puede ser el principio de un desplome.** Indicio; se repite con dic-ene del historial, sin tocar la regla.


## 205. Cazar mechas (`cazar-mechas`, otra manera de operar; 31-12-2026) — `research/cazar_mechas.py`

Compras «solo maker» a −k % del cierre del minuto anterior, renovadas cada minuto; venta a mercado M minutos después. Llenado solo si el
mínimo del minuto queda por debajo del límite. Costes 0,09 % por operación. Regla fijada antes (ideas.json).

**20 perpetuos grandes de Binance, jul-dic 2026** (diseño jul-sep, prueba oct-dic): **las 24 celdas (k 2/3/5/8 % × M 5/15/60 min, diseño
y prueba) tienen neto medio positivo.** k 2 %: +0,04 a +0,48 % por llenado (~200 llenados por mitad); k 3 %: +0,20 a +1,80 %; k 5 %: +2,5 a
+4,1 % (20-27 llenados en 4-7 días); k 8 %: +5 % (un solo día). Elegida en diseño (≥ 30 llenados, mejor media): k 3 %, M 60 min. **Prueba:
80 llenados en 14 días, +0,82 % de media, mediana +1,15 %, ganan el 79 %, t por días 1,85 (pedía 2); mitades +1,55 % (t 3,30) y +0,19 %;
PEPE da 13 de los 66 puntos.**

**Control, 421 perpetuos de OKX (jun-jul): PIERDE.** k 3 % M 60: −0,87 % (t −2,95); en casi todas las celdas la mediana es positiva y la
media negativa por desplomes de −90/−95 % que no vuelven.

**Antes de contar el resultado.** (1) No pasa (t 1,85 < 2) pero gana en todas las celdas: indicio fuerte, no prueba. (2) Sentido común: sí;
en una moneda grande, una caída de minutos suele ser una cascada de liquidaciones que se recupera; en una pequeña, a menudo es la moneda que
se hunde de verdad. (3) Pocos días: 14 en la prueba y 16 en el diseño; son unas pocas cascadas. (4) Escéptico: «has comprado en 3-4 días
de pánico que rebotaron; el día que no rebote (un FTX), te comes un −20 %». (5) Siguiente: la misma regla sin tocar en 2023-2026 (3,5 años
que no se han mirado), y si pasa, un stop y el tamaño por llenado.


## 206. Cazar mechas, confirmación en 3,5 años no mirados (31-12-2026) — `research/cazar_mechas.py confirmar | cuenta`

La elegida de §205 (20 perpetuos grandes, compra a −3 % del cierre del minuto anterior, venta a mercado 60 min después), **sin tocar nada**,
en 2023-01 → 2026-06 (Binance, solo como datos): **1.398 llenados en 309 días, +1,06 % por llenado, mediana +1,56 %, ganan el 71 %, t por
días 3,85.** Mitades: +1,05 % (t 4,67) y +1,08 % (t 2,13). Por años: 2023 +1,06 % (t 4,12) · 2024 +1,14 % (2,61) · 2025 +0,34 % (0,34) ·
2026 S1 +2,38 % (1,48). Total +1.488 puntos; sin el mejor día +1.369. Peor llenado −30 %, peor día −173 puntos (en un desplome se llenan
muchas monedas a la vez: hasta 19 en la misma hora). Las otras 11 celdas también son positivas (informativo; k 8 % M 60: +5,98 %, t 4,78).

**La cuenta** (cada llenado usa una fracción f del capital y el nocional abierto nunca pasa de 1× el capital; con interés compuesto):

| f por llenado | 3,5 años | al año | caída máx. | 2023 | 2024 | 2025 | 2026 S1 |
|---|---|---|---|---|---|---|---|
| 2 % | × 1,35 | +9 % | −5 % | +12 % | +13 % | +2 % | +5 % |
| 5 % | × 2,10 | +24 % | −11 % | +32 % | +36 % | +4 % | +12 % |
| **10 %** | **× 2,64** | **+32 %** | **−16 %** | +54 % | +42 % | +4 % | +16 % |
| 20 % | × 3,51 | +43 % | −17 % | +80 % | +59 % | +4 % | +18 % |

**Capacidad:** el minuto del llenado mueve una mediana de 10 M$ (p10 3 M$): con el 1 % de ese minuto caben ~100.000 $ por orden. **Es la
primera ventaja nuestra con un % alto que además escala.**

**Antes de contar el resultado.** (1) **Gana**, y en datos que no se habían mirado, con la regla fijada antes. (2) Sentido común: sí; las
cascadas de liquidaciones en monedas grandes empujan el precio por debajo de su valor unos minutos (vendedores obligados, compradores que se
retiran) y luego vuelve; en monedas pequeñas, no (§205). (3) 1.398 llenados en 309 días, 4 años. (4) Escéptico: «en 2025 casi no ganó; el día
que la caída sea de verdad (un FTX, un hackeo de un exchange) se llenan las 20 a la vez y no vuelven; y en plena cascada la API del exchange
puede no responder». (5) Lo que falta: repetirla con los datos del sitio donde se operaría (Hyperliquid u OKX: las mechas no son iguales en
cada exchange); medir el peor caso con un stop; comprobar que la orden se puede renovar cada minuto (20 órdenes por minuto) y luego a papel.


## 207. Cazar mechas con el historial de OKX (31-12-2026) — `research/cazar_mechas.py confirmar_okx`

La misma regla sin tocar (k 3 %, M 60, los 20 grandes como perpetuos USDT de OKX), 2023-01 → 2026-12 (velas de 1 min del archivo público
de OKX; faltan 798 de 29.200 días de monedas que aún no cotizaban). **1.392 llenados en 309 días, +0,99 % por llenado, mediana +1,42 %, ganan el
70 %, t por días 3,74.** Por años: 2023 +1,01 % (t 3,72) · 2024 +1,11 % (2,38) · 2025 +0,18 % (0,18) · 2026 +1,44 % (1,89). Mitades +1,12 %
(t 4,77) y +0,86 % (1,84). Sin el mejor día, +1.255 de +1.378 puntos. Peor llenado −30,6 %, peor día −152 puntos. Las otras celdas, como en
Binance: todas positivas.

**Lectura.** Se repite en el otro exchange casi igual que en Binance (§206: +1,06 %, t 3,85): no es una rareza de un sitio. 2025 vuelve a ser el
año flojo en los dos (el peor llenado, −30 %, es del mismo desplome). 2026 S2 ya se había usado para elegir la regla (§205): lo limpio de esta
prueba es 2023-01 → 2026-06. Siguiente: el papel en los tres sitios (desde el 31-12) y medir un stop para el peor caso.


## 208. Cazar mechas: ¿stop o freno para el peor caso? (`cazar-mechas-stop`, petición del usuario; 31-12-2026) — `research/cazar_mechas.py stop | stop_okx`

Regla fijada antes (ideas.json). Cuenta con el 10 % por compra y nocional ≤ 1×. Capital final (×), caída máxima y peor día:

| Variante | Binance 2023-01 → 2026-06 | OKX 2023-01 → 2026-12 | ¿Cumple? |
|---|---|---|---|
| **Base (sin stop)** | **× 2,64 · −15,5 % · −12,9 %** | **× 2,40 · −16,9 % · −9,1 %** | — |
| Stop 3 % | × 0,53 · −80,3 % · −44,7 % | × 0,36 · −81,7 % · −67,1 % | no |
| Stop 5 % | × 0,87 · −73,8 % · −38,6 % | × 0,59 · −74,4 % · −67,4 % | no |
| Stop 8 % | × 1,10 · −68,0 % · −44,9 % | × 0,88 · −70,5 % · −47,0 % | no |
| Stop 12 % | × 1,74 · −70,5 % · −25,4 % | × 1,21 · −70,4 % · −42,4 % | no |
| Freno 5 (no abrir si ya hay 5 compras en la última hora) | × 1,89 · −8,7 % · −8,2 % | × 1,87 · −10,5 % · −6,4 % | no (gana un 38-46 % menos; la regla permitía 20 %) |
| Freno 10 | igual que la base | igual que la base | no (sin efecto: con el 10 % por compra nunca hay más de 10 abiertas) |

**Lo que dice.** (1) **Un stop destroza la estrategia**, en los dos sitios y con cualquier distancia: la mecha ES la operación; el stop vende
justo en el fondo de la cascada (la del 10-10-2025 llevó a varias monedas grandes a −40/−80 % durante minutos) y se pierde el rebote. Con
stop, la 2.ª mitad cae un −70/−80 %. (2) **El freno de 5 compras por hora sí reduce el riesgo a la mitad** (caída −15,5 → −8,7 %, peor día
−12,9 → −8,2 % en Binance; igual en OKX y en las dos mitades), pero a costa de un 40 % de la ganancia; en riesgo y ganancia se parece a
bajar el tamaño de cada compra (5 % por compra: +24 %/año, caída −11 %, §206). No es gratis: es elegir menos riesgo a cambio de menos ganancia.

**Diagnóstico (informativo, Binance):** ¿el daño viene de volver a comprar justo después de saltar el stop? No: sin volver a entrar en esa moneda
hasta que habría acabado la hora, sale peor. Stop 8 %: +0,56 % por compra volviendo a entrar, +0,23 % sin volver; stop 12 %: +0,89 % y
+0,46 %; sin stop, +1,06 %. Salta el stop en el 9-20 % de las compras, y esas son justo las que más rebotan después.

**Antes de contar el resultado.** (1) Ninguna variante pasa la regla. El stop **pierde**; el freno **empata** (cambia riesgo por ganancia).
(2) Sentido común: sí; comprar pánico con stop es comprar y vender el mismo pánico. (3) El peor caso descansa en pocos días de desplome (el
10-10-2025 sobre todo): pocos casos. (4) Escéptico: «sin stop, el día que no rebote pierdes lo que haya dentro»; la respuesta es el tamaño:
con el 10 % por compra y ≤ 1× entre todas, el peor día medido fue −9/−13 %. (5) **El peor caso se controla con el tamaño, no con un stop.**
Para dinero real: empezar con menos del 10 % por compra (5 %) o con el freno 5, a elegir por el usuario.


## 209. Cazar mechas con las monedas grandes de cada momento (`mechas-lista-de-entonces` y `mechas-monedas-maduras`, investigador, 31-12-2026, tarde) — `research/mechas_lista.py`

**Por qué.** §205 a §208 usan una lista fija de 20 monedas elegida en 2026 y la prueban desde 2023: son las que han sobrevivido. Además, no son
«las 20 con más volumen»: WIF, OP, APT, AAVE, DOT y TRX no han estado entre las 20 primeras en ninguno de los últimos 13 meses. Aquí la lista se rehace
cada mes con el volumen del mes anterior (Binance, retiradas incluidas), sin tocar la regla (−3 %, 60 min) ni los costes. Las dos reglas se
fijaron antes de bajar los datos de cada una.

| Prueba | Llenados · días | Neto por llenado | t por días | Mitades | Peor llenado | Cuenta al 10 % |
|---|---|---|---|---|---|---|
| **Lista de entonces, 2023-01 → 2026-11** | 4.451 · 842 | **+0,47 %** | 3,40 | +0,87 / **+0,06 %** | −79 % | +50 %/año, **caída −43 %** |
| Lista fija, mismos meses | 1.503 · 337 | +1,06 % | 4,09 | +1,14 / +0,97 % | −30 % | +39 %/año, caída −16 % |
| **Lista de entonces, 2020-02 → 2022-12** | 2.101 · 474 | **+1,25 %** | 4,89 | +1,39 / +1,10 % | −47 % | +103 %/año, caída −19 % |
| Lista fija, mismos meses | 1.322 · 334 | +1,45 % | 5,13 | +1,80 / +1,11 % | −32 % | +82 %/año, caída −13 % |

Lista de entonces por años (neto por llenado): 2020 +0,93 · 2021 +1,66 · 2022 +0,87 · 2023 +0,87 · 2024 +0,93 · 2025 +0,52 · 2026 +0,11 % (t 0,51).
Los desplomes que preocupaban: marzo de 2020 −0,31 % (122 llenados), mayo de 2022 +2,59 % (68), noviembre de 2022 (FTX) +0,58 % (111).

**`mechas-lista-de-entonces`: NO PASA, por la caída.** Cumple (1) neto y mitades positivas y (2) 2020-2022 positivo; falla (3): la cuenta cae un
43 % y el tope era el 30 %. La ventaja por compra existe también sin elegir las monedas a posteriori, pero **mide la mitad (+0,47 % en vez de
+1,06 %) y en la segunda mitad es casi cero (+0,06 %, t 0,33)**.

**`mechas-monedas-maduras`: ¿es la edad?** Las peores monedas eran perpetuos recién nacidos y disparados (LAB −189 puntos, POWER −187). Prueba en monedas
no miradas, puestos 21 a 60 de cada mes, 2023-01 → 2026-11:

| Grupo | Llenados · días | Neto por llenado | t por días | Mitades | 2026 | Cuenta al 10 % |
|---|---|---|---|---|---|---|
| Maduras (≥ 12 meses cotizando) | 3.781 · 656 | +0,47 % | 2,36 | +0,68 / +0,25 % | +0,24 % | +30 %/año, caída −26 % |
| Nuevas (< 12 meses) | 5.463 · 901 | +0,20 % | 1,75 | +0,35 / +0,06 % | +0,08 % | +23 %/año, caída −31 % |

**NO PASA:** las maduras cumplen lo suyo (1, 2 y 3), pero su ventaja sobre las nuevas es de +0,26 % con t 1,50 (pedía 2). Indicio. En los puestos
1-20, que ya estaban vistos y no son prueba, se ve lo mismo: maduras +0,66 % (caída −22 %), nuevas +0,31 % (caída −46 %).

**Antes de contar el resultado.** (1) La ventaja **gana** por compra, pero menos de lo que decían §206-207, y no pasa el límite de caída. (2) Sentido común: sí.
En una moneda asentada una mecha suele ser gente liquidada; en una recién disparada puede ser el final de la subida. (3) Casos: miles de llenados,
pero se agrupan en días de pánico; solo el 10-10-2025 quita 308 puntos a las maduras de los puestos 21-60. (4) Escéptico: «el deslizamiento del 0,02 % es
optimista en pleno pánico y en monedas medianas; con +0,47 %, un 0,3 % más de coste se come la mayor parte». Es verdad y no está medido.
(5) Qué haría falta: el coste real de vender a los 60 minutos, que lo dará el papel, y elegir las monedas con una regla escrita.

**Lo que cambia.** Nada en marcha. Para el tamaño del dinero real (la decisión de §208): el −16 % de caída sale de una lista elegida sabiendo cuáles
sobrevivieron; sin saberlo fue el −43 % con las 20 más negociadas y el −26 % con las maduras de los puestos 21-60. El papel sí es una prueba limpia, porque su lista ya está fijada.

**Detalles de §206-208 (segundo par de ojos).** (a) `account` y `stop_study` ordenan las compras del mismo minuto de peor a mejor resultado: cuando no caben todas,
entran las peores. Sale una cuenta algo pesimista; ordenando por nombre, la lista fija pasa de × 2,90 a × 3,66 con la misma caída (−16 %). (b) En §208 el stop vuelve
a comprar en plena cascada; el diagnóstico añadido allí ya comprueba que sin volver a entrar sale aún peor, así que el veredicto se sostiene. (c) Y OKX (§207) no es una confirmación independiente: son las mismas monedas en los mismos días.


## 210. ¿Siguen ganando las mejores carteras de Hyperliquid? Primera puerta (`hl-mejores-carteras`, investigador, 31-12-2026, tarde) — `research/hl_carteras.py`

Copiar a los buenos solo tiene sentido si los buenos lo siguen siendo. 1.200 cuentas al azar de la clasificación pública (49.124 cuentas, incluidas las que ya están vacías;
41.935 con ≥ 10 M$ movidos en total). Cada 13 semanas, el 10 % con mejor media/desviación semanal de las 26 anteriores, a partes iguales. **Sin retraso ni costes de copia:
es el techo.** Regla fijada antes.

| Corte | Cuentas válidas | Mejores | Antes | Después, las mejores | Después, el resto | Orden que se mantiene (Spearman) |
|---|---|---|---|---|---|---|
| 01-12-2025 | 99 | 9 | +10,56 %/semana | +2,51 %/semana | −0,77 % | +0,24 |
| 01-06-2026 | 101 | 10 | +4,96 %/semana | +2,18 %/semana | −0,77 % | −0,03 |

Las mejores: **+2,34 % por semana, t 1,16** (26 semanas, la peor −12,1 %). Ventaja sobre el resto +3,12 %, t 1,54. Quitando a BTC, +2,76 %, t 1,41.

**NO PASA** (pedía t ≥ 2 en las tres), **pero tampoco dice que no: la muestra se quedó corta.** De 1.200 cuentas, solo unas 100 tenían a la vez ≥ 10.000 $ y 20 semanas de actividad,
así que solo dos fechas llegaron al mínimo de 100. Descansa en 19 elecciones de cartera.

**Antes de contar el resultado.** (1) Empate por falta de datos, con las cifras a favor. (2) Sentido común: lo que ganaban antes se queda en la cuarta parte o la mitad, que es
lo normal cuando buena parte era suerte. (3) Casos: 9 y 10 cuentas; muy pocos. (4) Escéptico: «con diez cuentas, una sola buena racha hace la media», y un ingreso a mitad
de semana infla el porcentaje de esa semana. (5) Qué haría falta: unas diez veces más cuentas. **No se baja el mínimo de 100 a la vista del resultado:** idea nueva
`hl-mejores-carteras-grande`, con 10.000 cuentas distintas y la misma regla.


## 209b. La escalera de mechas y la base en 2020-2022, años nunca mirados (`mechas-escalera`, petición del usuario; 31-12-2026) — `research/cazar_mechas.py escalera`
*(Numerada §209b el 01-01-2027: el investigador usó §209 la misma tarde para `mechas-lista-de-entonces`.)*


Binance 2020-01 → 2022-12 (Covid de marzo-2020, mayo-2021, LUNA, FTX), las 14 de la lista que ya cotizaban. Regla fijada antes (ideas.json).

**Por profundidad** (cada compra vendida a los 60 min): −3 %: 1.256 compras, ganan el 67 %, +1,54 % de media · −5 %: 353, ganan el 76 %,
+4,17 % · −8 %: 97, ganan el 80 %, +7,59 %. Peor compra de cada tramo −31/−34 %. **Lo visto en 2023-2026 se repite: cuanto más honda la mecha,
más veces gana y más gana.**

**La cuenta** (nocional ≤ 1×):

| | 2020-21 | 2022 | 2020 · 2021 · 2022 | caída máx. | peor día |
|---|---|---|---|---|---|
| **Base** (10 % a −3 %) | × 4,42 | × 1,22 | +51 % · +193 % · +22 % | −13,0 % | −12,7 % |
| **Escalera** (5 % a −3 %, 10 % a −5 %, 20 % a −8 %) | × 4,64 | × 1,41 | +76 % · +163 % · +41 % | −23,4 % (2020-21) / −4,2 % (2022) | −10,4 % |

**Veredicto de la regla: la escalera NO PASA** por la caída de 2020-21 (−23,4 % frente a −13,0 %: 10 puntos peor, la regla permitía 5). Gana más
capital en los dos periodos (× 6,54 frente a × 5,41 en total) y mejora 2022 y el peor día.

**Antes de contar el resultado.** (1) La escalera **empata en contra de la fiabilidad**: más ganancia y más caída. **La base gana de calle en años
nunca vistos**, y en los peores años de cripto: +51 %, +193 % y +22 % (LUNA y FTX incluidos), con caída máxima −13 %. Con §206-207 son ya 6,5
años. (2) Sentido común: sí; en 2021 hubo cascadas casi cada semana. (3) 1.256 compras en la base. (4) Escéptico: «en 2020-21 Binance se colgó en
varias cascadas (mayo de 2021): parte de esas compras quizá no se habrían podido hacer» — cierto; es una razón para medir el papel y el real con
cuidado, no para creerse ×5. (5) Siguiente: la escalera en papel como variante (los empates van a papel) y, aparte, una escalera más suave
(menos peso a −8 %) solo si el usuario la quiere.

**Solo lo reciente (2025-2026, Binance; petición del usuario: «el juego ha cambiado con la IA»).** Por profundidad: −3 % gana el 72 % (+0,90 %),
−5 % el 75 % (+1,58 %), −8 % el 80 % (+4,44 %): la escalera de aciertos sigue, pero cada compra gana menos que en 2020-22 (−3 %: +0,90 frente a
+1,54 %). Cuenta: base 2025 +4 %, 2026 +26 %, caída −15,5 %, peor día −12,9 %; escalera 2025 +4 %, 2026 +28 %, caída −14,4 %, peor día −8,6 %.
En lo reciente la escalera no cae más que la base (ojo: 2026 S2 se usó para elegir la regla, §205). Lo de 2020-21 (+193 %) no es la referencia:
lo es lo reciente, +4 a +26 % al año.


## 211. Cazar mechas: ¿pasan las mismas mechas en las X-Perps? Comprobación de riesgo para el dinero real (31-12-2026) — `research/mechas_riesgo.py`

Petición del usuario: «Prepara la comprobación de riesgo para el dinero real» (lista completa en `docs/mechas_real.md`). Sin historial
descargable de X-Perps, se tomaron los minutos en que OKX global cayó ≥ 2 % (11 monedas, desde que cada X-Perp cotiza: abril-agosto → diciembre 2026)
y se pidieron a X-Perps las velas de esa hora. Misma regla (k 3 %, M 60, costes 0,09 %) en las dos series:

| | Compras | Media | Mediana | Ganan | Peor | Suma × 10 % |
|---|---|---|---|---|---|---|
| OKX global | 59 | +1,03 % | +1,19 % | 76 % | −7,7 % | +6,1 % |
| **X-Perps** | **46** | **+0,51 %** | +0,96 % | 72 % | −8,2 % | **+2,3 %** |

44 compras en los dos sitios, 15 solo en OKX global, 2 solo en X-Perps. Por monedas, X-Perps gana menos en 7 de 10 (DOT −0,19 %, ARB −0,77 %;
libro de DOT hasta −1 %: 3.400 $). Órdenes mínimas en X-Perps: BTC 4,9 $, LINK 7,4 $, AVAX 5,5 $, NEAR 2,5 $ (las demás < 1,6 $).

**Antes de contar el resultado.** (1) X-Perps **pierde** frente a OKX global: menos mechas y la mitad de ganancia; sigue positiva. (2) Sentido
común: sí; X-Perps es pequeño y lo mueven bots que copian el precio de fuera, así que sus caídas son más suaves. (3) **46 casos: poco**; la
diferencia de medias (0,5 puntos) está dentro del ruido de estos tamaños, pero el número de mechas (46 frente a 59) no. (4) Escéptico: «solo se
buscaron mechas de X-Perps donde OKX cayó ≥ 2 %: se pierden las que fueran solo de X-Perps» — cierto; por las 2 encontradas, pocas. (5) Para que
funcionara en real: más monedas o un sitio con mechas más hondas (Hyperliquid, en papel), o más capital. **El dinero real en X-Perps sirve sobre
todo para comprobar la mecánica, no para ganar.** Capital mínimo para las 11 monedas: ~100 $ (10 % por compra).

## 212. Cazar mechas con apalancamiento (31-12-2026, idea `mechas-apalancadas`)

Petición del usuario: «un plan para usar apalancamiento con multiplicador… gran capital en corto plazo». Script:
`research/mechas_apalancadas.py` (fabricar → contexto → rejilla / calma / robustez / bote / temprana). Compras de cazar mechas (−3 %,
venta a 60 min, costes 0,09 %), cada una con margen aislado f × capital y L veces de nocional; liquidación si el mínimo desde el
llenado hasta la venta baja de entrada × (1 − 1/L + 0,5 %) → se pierde el margen. Ventanas de 60 y 365 días, una por día de inicio.
OKX 2023-26 (20 monedas, 1.392 compras), Binance 2023-26 (1.398) y Binance 2020-22 como estrés (1.256).

**1. Sin filtro, el apalancamiento rompe la cuenta.** Media +0,99 %, desviación 4,2 % → Kelly ≈ 5,6× de nocional, pero las
liquidaciones no son al azar: a 10× liquidan 182 compras en solo 34 días; a 5×, 39 en 10 días. El 10-10-2025 (desplome de los
aranceles) 15 monedas bajaron un 55-80 % en minutos: a 2× ya liquida. Toda configuración con L ≥ 2 sin filtro acaba en ×0,00.

**2. El filtro de calma** (fijado antes de medirlo: con velas cerradas, BTC no bajó > 1 % en los 15 min previos y ninguna otra
moneda se llenó en los 30 min previos; si no, la compra va a 1×). Las compras sin calma ganan MÁS a 1× (+1,33 % frente a +0,73 %)
pero tienen las colas: liquidan a 3× el 2,5 % frente al 0,0 % con calma. Vecinos −0,5 % y −2 %: igual (no es frágil).

| Capital final y caída máx. | Hoy en papel (10 % a 1×) | Todo el capital a 1× | Calma 33 % a 3× | Calma 50 % a 3× + trinquete | Calma 100 % a 5× + trinquete |
|---|---|---|---|---|---|
| OKX 2023-26 | ×2,91 · −17 % | ×136 · −37 % | ×205 · −41 % | ×111 · −33 % | ×8.926 · −61 % |
| OKX 2025-26 | ×1,29 · −17 % | ×3,15 · −17 % | ×3,84 · −20 % | ×4,22 · −24 % | ×18,7 · −37 % |
| OKX, ventaja a la mitad | ×1,64 · −19 % | ×12,6 · −46 % | ×10,2 · −58 % | ×9,6 · −52 % | ×12,1 · −62 % |
| Binance 2023-26 | ×3,20 · −17 % | ×42,9 · −37 % | ×112 · −46 % | ×72 · −38 % | **×0,72 · −83 %** |
| Binance 2020-22 (estrés) | ×5,47 · −13 % | ×169 · −72 % | ×101 · −78 % | ×43 · −71 % | **×0,60 · −79 %** |

Ventanas (mediana · P(×2) · P(perder ≥ 50 %)) de «calma 50 % a 3× + trinquete»: 60 días OKX 2023-26 ×1,25 · 10 % · 0 %;
OKX 2025-26 ×1,09 · 0 % · 0 %; 365 días OKX 2025-26 ×1,87 (p10 ×1,74) · 43 % · 0 %; ventaja a la mitad ×1,61 · 35 % · 0 %;
Binance 2020-22 ×5,87 · 81 % · 1 %. «Calma 100 % a 5× + trinquete» da en 60 días P(×2) 26-40 %, pero en Binance 2023-26 y 2020-22
una sola liquidación la hunde (P(perder ≥ 50 % en un año) 21 % y 35 %).

**3. Pirámide tras rebotar (pierde).** La compra que a los 5 min ya va en positivo acaba en +2,00 % (gana el 85 %); la que no,
en −1,49 %. Pero una 2.ª compra en el minuto 5 solo gana +0,16 % hasta el 60 (+0,07 % con calma): el rebote ya ha pasado.

**4. Venta temprana a 5 o 15 min (pierde).** En 2023-26 se gana +0,26 % / +0,48 % por compra frente a +0,99 %, y en 2025-26
+0,09 % / +0,07 % frente a +0,82 %: el rebote reciente es más lento. No reduce lo bastante las liquidaciones para compensar.

**5. Trinquete** (apartar la mitad de lo ganado cada vez que la cuenta se duplica): baja la caída (OKX 2023-26 −41 % → −33 %) y la
probabilidad de ruina del bote agresivo; resta en la mediana. Sirve para el bote agresivo, no cambia el veredicto del prudente.

Antes de contarlo (CLAUDE.md):
1. **¿Gana, empata o pierde?** «Calma 3×» GANA claramente a lo que hay en papel (10 % a 1×) en todos los tramos. Frente a «todo el
   capital a 1×» (sin liquidación posible) gana en 2025-26 (×4,22 frente a ×3,15) y en Binance 2023-26, pero con la ventaja a la mitad
   **empata** (×9,6-10,2 frente a ×12,6) con más caída. 5× y más: pierde (ruina en Binance).
2. **¿Sentido común?** Sí: las liquidaciones llegan en desplomes de todo el mercado (docs/direccion_aparcadas.md: «sigue si es de todo
   el mercado»), y BTC suele caer antes. No apalancar entonces es lo razonable.
3. **¿Cuántos casos?** 780 compras con calma; pero «cero liquidaciones a 3×» descansa en ~34 días de desplome en 4 años. En 2020-22
   hubo 2 liquidaciones con calma (manías de DOGE de enero de 2021 y XRP de febrero de 2021; y ADA 28-02-2020, −51 % en Binance, quizá dato
   raro): el riesgo no es cero.
4. **¿Escéptico?** «El filtro se eligió tras ver el 10-10-2025.» Umbrales fijados antes de medir, vecinos iguales y aguanta en
   Binance; aun así son los mismos años que se miraron: el papel es la prueba de verdad.
5. **¿Qué haría falta?** (a) Filtro de manías: no apalancar una moneda que subió mucho en 24 h (los fallos de 2020-22); (b) la
   liquidación real va por precio de marca (media de varios exchanges), que se mueve menos que el último precio: el cálculo es
   prudente; (c) en X-Perps la ventaja es la mitad (§211): la fila «ventaja a la mitad» es la realista; (d) comprobar margen aislado y
   el margen de mantenimiento real de cada X-Perp.

**Veredicto: el apalancamiento no es la llave para «mucho capital en 1-2 meses».** Con la ventaja que tenemos, lo que aguanta es ~3×
y solo en calma: 60 días medianos de +9 % a +25 %, P(doblar en 60 días) 0-10 %; un año ×1,6-×3. Lo que da P(×2 en 60 días) del 30-40 %
(5× con todo el capital) acaba en ruina en otros datos. **A papel: «calma 50 % a 3× + trinquete» en X-Perps** junto a las cuatro de
cazar mechas.

## 213. ¿Dónde crecer «a tope»? Bolsa, otros mercados y otras herramientas (31-12-2026)

Pregunta del usuario: «a lo mejor estoy equivocado con las micro y con las estrategias… a lo mejor es en la bolsa donde hay que mirar,
o en otros mercados u otras herramientas». Búsqueda en la web y comprobaciones con datos; ideas nuevas en `ideas.json`.

**Lo que dice la evidencia de fuera:**
- Trading diario de particulares: en Brasil, de 19.646 principiantes, ~0,5 % ganó más que un cajero de banco en 300 sesiones (Chague,
  De-Losso y Giovannetti); en Taiwán ~20 % gana algo tras comisiones (Barber, Lee, Liu y Odean). Vivir de esto es rarísimo.
- Huecos de apertura en acciones pequeñas: no hay un estudio serio que muestre ventaja; la literatura apunta a que se devuelven.
- Copiar las mejores carteras de Hyperliquid: varios análisis independientes (2025-26) ven poca persistencia; copiar las 100 mejores del
  mes perdió −13,6 % en 14 meses. Coincide con lo nuestro (`hl-mejores-carteras`).
- Listados: el anuncio de Coinbase/Binance da +22-33 % el primer día (Li, Luo, Wang y Wei, 2025), pero es una carrera de milisegundos.
  Ya probado por nosotros en varias formas (`listado-*`).
- Polymarket y Kalshi: bloqueados en España desde el 26-05-2026.
- Bono de OKX Europa: la ronda abierta (8 % sobre lo ingresado, pagado en 52 semanas, hasta el 11-01-2027) **no admite España**.

**La bolsa con nuestros datos:** IBS en las 7 acciones (§201) da +10,8 %/año a 1× y +21,4 % a 2× con filtro de nervios (Sharpe 1,00).
Con el coste de Lighter (3 pb en vez de 10): +12,2 % a 1× y +24,5 % a 2× (Sharpe 1,12; caída −23,7 %). Mejor, pero el mismo nivel:
la bolsa no da crecimiento rápido.

**Lo nuevo: Lighter, 0 % de comisión** (detalles en `docs/palancas.md` §1). Spreads el 31-12 (22:24 UTC, bolsa cerrada): SPY 0,28 pb,
QQQ 0,30, NVDA 0,67, SOXL 2,97, ETH 0,31, XRP 1,30, AVAX 3,78. De las ideas que mueren por costes, las que podrían cambiar:
`volatilidad-contra` (§129 dijo que solo cambiaría «con comisiones taker mucho más bajas»), las micro con taker 0 (§114 solo bajó la
maker) e IBS. Las de ETF apalancados al cierre no (su empujón se apaga: +0,07 % en 2026).

**Veredicto:** ni la bolsa ni otro mercado esconden un atajo; el atajo que sí existe es **pagar casi nada por operar**, porque más
de 40 de nuestras ideas murieron o se quedaron cortas por los costes. Siguiente paso: grabar el libro de Lighter 7 días y repetir esas
ideas con su coste real. Antes de contarlo: (1) empate en IBS (+3 pp/año), lo demás sin medir; (2) sentido común: sí, comisión 0 ayuda
más a lo que opera mucho; (3) casos: el spread es de una sola foto, por eso la grabadora; (4) escéptico: «0 % hoy no es 0 % siempre, y un
DEX tiene riesgos que OKX no»: cierto, se apunta; (5) qué haría falta: la grabadora y las pruebas.

**En papel desde el 01-01-2027 (petición del usuario 31-12):** las 7 de acciones en Lighter (`ibs_lt_qqq`, `_ewy`, `_intc`, `_soxl`,
`_baba`, `vix_lt_soxl`, `rev_lt_tsla`; Lighter no tiene SMH) y cazar mechas en Lighter (`cazar_mechas_lt`, 20 monedas, y
`cazar_mechas_lt_apal`, la de calma a 3×, con un margen de mantenimiento del 6 %). La regla no cambia; cambian el precio (WebSocket
`market_stats` de Lighter), el índice, el funding real y la comisión (0). Leído en su documentación: el REST admite **60 peticiones por
minuto y por IP**, así que las velas de las mechas se piden cada 3 min y se comparten. Funding de 24 h medido el 31-12 para un largo:
QQQ 0,0096 %, SOXL 0,040 %.

**La micro v16 en Lighter, también en papel (petición del usuario 31-12):** `market_maker_v16_lt`, la v16 sin tocar con los libros y las
operaciones de Lighter (canales `ticker` y `trade` de lo que elige; el escáner mira los ~68 perpetuos con ≥ 0,5 M$/día por
`market_stats`), comisión 0, **latencia de órdenes 0,41 s** en vez de 0,11 (la cuenta estándar retrasa 300 ms las cancelaciones y los
cambios), funding de cada hora con la estimación de Lighter y repaso del hueco tras un reinicio con sus velas. En vivo a las 22:55 UTC
del 31-12: eligió DRV (13,8 pb por dentro) y tuvo un llenado a los 2 min. De noche cumplen pocas monedas.

**Lo que haría falta para el dinero real en Lighter (no hecho):** (1) una cartera de Ethereum nueva y USDC ingresados; (2) una clave
de API ECDSA (las ECgFp5 dejan de valer el 15-01-2027) **limitada a una lista de mercados**: así no puede retirar (error 71003) y
cumple la regla de «claves sin permiso de retiro»; (3) un módulo de órdenes firmadas que aún no existe; (4) riesgos: sin regulador, un
«límite de trading de las cuentas estándar» (error 52002) sin cifra publicada y el filtro por IP de su proveedor de cumplimiento.

Fuentes: Chague et al. (FGV), Quantpedia «Retail Day Trading is an Uphill Battle», QuantumFlow y HyperDash (copiar en Hyperliquid),
Li et al. 2025 (listados), The Block 26-05-2026 (Polymarket en España), términos de OKX Europe (ronda 4), lighter.xyz/terms y
docs.lighter.xyz, paradex.trade/restricted-persons y docs.paradex.trade.

## 214. Repetir con coste casi cero lo que murió por comisiones (31-12-2026, petición del usuario)

**`volatilidad-contra-lighter` (regla fijada antes, commit 30cda4d).** Las 73.242 operaciones de §129 (octubre-noviembre en OKX), ahora
sin ninguna comisión. La rentabilidad de cada una ya lleva el spread de OKX de ese momento (entra al ask o al bid).

| Mes | operaciones | (a) sin comisión | t por días | sin la moneda que más opera | comisión que se quita |
|---|---|---|---|---|---|
| octubre | 32.089 | −0,198 % | −5,35 | −0,190 % (sin IRYS) | 0,083 % |
| noviembre | 41.153 | −0,184 % | −10,61 | −0,176 % (sin AKE) | 0,082 % |

**No pasa.** Las comisiones solo eran 0,08 de los 0,28 puntos perdidos. (b) y (c), con la mitad del spread o sin él, no se pudieron
calcular aquí: falta el precio de cada segundo de octubre-noviembre y los avisos del modelo de §111. Cota: para empatar el spread tendría
que costar ~0,19 % por operación, es decir, un spread de ~0,27 % en cada entrada (paga medio spread al entrar y otro medio en el 42 % que
sale a mercado). El de esas monedas hoy en OKX (58 de las 60 que más operan, 53.555 operaciones): mediana 5,3 pb, 6,7 pb ponderado por
operaciones, p90 13,4 pb, ninguna por encima de 27. Aun triplicado en los momentos agitados no llega. Lo que pierde es la dirección: los
stops salen de media a −1,7 % (más allá del −1,5 % fijado) y las salidas por tiempo a −0,32 %.

**Antes de contarlo:** (1) Pierde, no empata (t de −5 y −10). (2) Sentido común: sí; quitar 0,08 % no arregla −0,28 %. (3) Casos:
73.242. (4) Escéptico: «el spread de hoy de madrugada no es el de un momento agitado»: cierto, por eso se triplica en la cota y aun así no
llega; (b) y (c) quedan como estimación, no como cálculo. (5) Qué haría falta: una regla de salida que no deje correr el stop
(−1,7 % en vez de −1,5 %), y eso ya no tiene que ver con Lighter.
**Cuatro preguntas:** (1) ¿Otra estrategia? La reversión tras un primer 0,5 % existe (58 % de objetivos), pero la pagan los stops; solo
sirve a quien no toma (las micro). (2) ¿Dato o señal? Sí, como aviso de agitación (ya está en el freno de §112). (3) ¿Poco en euros? Pérdida
de verdad. (4) ¿Cambia con el tiempo? No por la comisión: ya se ha probado a cero.

**`mm-sim-comision-cero`** (la v16 en el simulador con comisión 0 y la latencia de Lighter): en la cola del VPS (`comision-cero-1`); se
apunta aquí cuando acabe.

## 215. Cazar mechas al revés: vender el pico de un minuto (`mechas-arriba`, investigador, 01-01-2027, mañana) — `research/mechas_arriba.py`

**Por qué.** Cazar mechas compra a quien liquidan en una caída. Si la ventaja fuera «todo movimiento brusco vuelve», vender una subida del 3 % en un
minuto y recomprar a la hora debería ganar igual. Espejo exacto, sin elegir parámetros, con la lista de cada momento (§209). Regla fijada antes.

| Corto en el pico (+3 %, 60 min, costes 0,09 %) | Llenados · días | Neto por llenado | Mediana | t por días | Cuenta al 10 % |
|---|---|---|---|---|---|
| 2020-02 → 2022-12 | 1.673 · 430 | **−1,74 %** | −0,77 % | −4,39 | × 0,17 |
| 2023-01 → 2026-11 | 3.523 · 843 | **−0,39 %** | +0,34 % | −1,69 | × 0,49, caída −67 % |
| · mitades | 1.761 / 1.762 | −0,89 / +0,11 % | +0,13 / +0,67 % | −2,21 / +0,49 | |
| · 2025-2026 | 2.477 · 497 | −0,25 % | +0,62 % | −0,84 | |

**NO PASA, falla las cuatro condiciones.** A 5 y 15 minutos también pierde en los dos periodos. En 2023-2026, 7 cortos se encontraron con una moneda que
casi se doblaba en la hora. Con monedas de un año o más, −0,61 %. El peor día es el 10-10-2025 (−587 puntos): el rebote del desplome, justo lo que
cobra cazar mechas por el otro lado. Quien **compra** en el pico gana +1,51 % en 2020-2022 (t 4,1), pero +0,20 % en 2023-2026 (t 0,8): no es una táctica.

**Antes de contar el resultado.** (1) **Pierde**; la segunda mitad sola es un empate. (2) Sentido común: sí; un corto liquidado compra, pero la subida trae además
compradores nuevos, y tras un desplome la subida es el rebote. (3) 5.196 llenados en 1.273 días. (4) Escéptico: «sin funding y con el pico del propio minuto
contado en contra»: el funding de una hora es casi nada, y solo 8 de 5.196 cuentan como liquidados. (5) Qué haría falta: una forma de separar la subida que se
desinfla (mediana positiva desde 2025) de la que sigue; van varias pruebas de eso sin éxito (§85, §100, §105).
**Cuatro preguntas.** (1) ¿Otra estrategia? No como corto. (2) ¿Dato o señal? Sí: la ventaja de cazar mechas es del lado de las caídas, no de cualquier golpe.
(3) ¿Poco en euros? Es pérdida de verdad. (4) ¿Cambia con el tiempo? Algo: de −1,74 a −0,39 % y +0,11 % en la última mitad. Repetir en 12-2027 sin tocar la regla.


## 216. El 3× en calma de cazar mechas, con las monedas de cada momento (`mechas-calma-lista-entonces`, investigador, 01-01-2027, mañana) — `research/mechas_calma_lista.py`

**Por qué.** §212 dice que el apalancamiento 3× aguanta si solo se usa en calma, con 0 liquidaciones en 2023-2026. Lo midió con las 20 monedas elegidas en 2026, el
mismo problema que §209 ya encontró en la base. Mismo código, mismos parámetros, lista rehecha cada mes. Regla fijada antes.

| 2023-01 → 2026-11, lista de entonces | Capital final | Caída máx. | 60 días: mediana · perder la mitad |
|---|---|---|---|
| 10 % a 1× (la base de papel) | × 4,59 | −44 % | × 1,07 · 0 % |
| Todo el capital a 1× | × 0,02 | −100 % | × 1,13 · 14 % |
| Calma 33 % a 3× | × 0,21 | **−100 %** | × 1,28 · 12 % |
| **Calma 50 % a 3× + trinquete** (la de papel) | × 120,61 (solo lo apartado) | **−54 %** | × 1,34 · **16 %** |

Con calma se liquidan **24 de 3.298 compras a 3× (0,7 %)**, no cero: LAB, SIREN, AKE, VELVET, AIA, LIGHT, BTW, TRB. Son perpetuos disparados que se hunden solos, con
BTC tranquilo, y el filtro solo mira el resto del mercado. En la cuenta con trinquete, la parte que opera se queda a cero el 08-07-2026; los × 120 son lo que se
había apartado antes. En 2020-2022 hay una sola liquidación (DASH, 14-04-2020, −100 %: parece un precio roto) y la caída es del −72 %.

**NO SE SOSTIENE con esta lista: fallan las tres condiciones** (0,7 % frente a ≤ 0,5 %; −54 % frente a −50 %; 16 % frente a ≤ 5 %). **El veredicto de §212 se rebaja:**
«aguanta 3×» solo vale para monedas grandes y asentadas, y aun ahí se midió con supervivientes.

**Informativo (visto después, no es prueba).** Partiendo las compras con calma: monedas con un año o más cotizando, 3 liquidadas de 1.300 (0,2 %); con menos de un
año, 21 de 1.998 (1,1 %). La edad parece proteger, como en §209.

**Antes de contar el resultado.** (1) La conclusión de §212 **pierde** fuerza; la versión en papel no se toca. (2) Sentido común: sí; una moneda puede caerse sola. (3) 24 liquidaciones
en 8 monedas: pocos casos, pero basta uno por cuenta. (4) Escéptico: «la lista en papel son 11 monedas grandes, no AKE ni SIREN»: cierto, por eso el papel sigue siendo una
prueba limpia; lo que no vale es extender el 3× a una lista que se renueve sola. (5) Qué haría falta: un año de vida mínimo y, además, menos del 50 % del capital por compra.


## 217. Cobrar la diferencia de funding entre Hyperliquid y Lighter (`funding-hl-lighter`, investigador, 01-01-2027, mañana) — `research/funding_hl_lighter.py`

**Por qué.** §1 y §179 murieron por los costes, y en Lighter una de las dos patas no paga comisión. Cada lunes, los 10 mercados con más diferencia de funding en los 7 días
previos (≥ 1 M$ al día en los dos sitios): corto donde más se paga, largo en el otro, una semana. Funding horario real de los dos. Regla fijada antes de bajar los datos.

| % por semana, sobre una pata | Semanas | Funding | Precio | Coste | **Neto** | t | Al año, sobre las dos patas |
|---|---|---|---|---|---|---|---|
| Todo (03-2025 → 12-2026) | 92 | +0,158 | −0,013 | 0,143 | **+0,002** | 0,07 | +0,1 % |
| 1.ª mitad | 46 | +0,209 | −0,021 | 0,144 | +0,044 | 0,78 | +1,1 % |
| 2.ª mitad | 46 | +0,107 | −0,005 | 0,141 | **−0,039** | −1,54 | −1,0 % |
| Costes ×2 | 92 | +0,158 | −0,013 | 0,285 | −0,140 | −4,44 | −3,6 % |
| Solo cripto (informativo) | 93 | +0,126 | −0,018 | 0,134 | −0,025 | −1,73 | −0,6 % |
| Solo acciones (informativo) | 46 | +0,194 | +0,020 | 0,108 | +0,107 | 1,29 | +2,8 % |

**NO PASA:** solo cumple la condición de la peor semana (−1,37 %, por COIN, TSLA, NVDA y PLTR). La cobertura funciona (el precio casi no quita nada), pero la diferencia se reparte entre los muchos que ya la cobran:
de +0,209 a +0,107 % por semana. **Ni con costes cero llegaría:** en la 2.ª mitad, +0,102 % por semana es un 2,7 % al año sobre las dos patas, menos que prestar USDC (4 %).

**Antes de contar el resultado.** (1) **Empate con cero y pierde frente a prestar.** (2) Sentido común: sí; es un dinero a la vista que se arbitra. (3) 92 semanas, 920 parejas-semana.
(4) Escéptico: «0,20 % por pareja es caro; en acciones de Hyperliquid la comisión es menor». Cierto, y por eso se da la cuenta a coste cero. Los mercados son los que siguen activos hoy y
faltan los retirados. (5) Qué haría falta: rotar mucho menos (se cambia el 71 % de la cartera cada semana) o apalancar las dos patas, que añade riesgo de liquidación por separado.
**Cuatro preguntas.** (1) ¿Otra estrategia? Sí: quien ya vaya a estar largo o corto puede elegir el sitio con mejor funding. (2) ¿Dato o señal? El funding «1d» de Lighter es el de una hora suelta, no la suma del día:
no usarlo. (3) ¿Poco en euros? Poco de verdad, también en porcentaje. (4) ¿Cambia con el tiempo? Va a menos; las acciones, con 46 semanas, son solo un indicio. Repetir en 12-2027.


## 218. ¿Aprobaría cazar mechas la prueba de una empresa de fondeo? (idea `prop-cazar-mechas`, petición del usuario; 01-01-2027) — `research/prop_mechas.py` — NO ES VIABLE

**Por qué.** El usuario pide bajar la probabilidad de perderlo todo al buscar mucho capital en poco tiempo. Una empresa de fondeo da una cuenta
grande a cambio de una tasa: si se rompen sus reglas, solo se pierde la tasa. Regla fijada antes (ideas.json): prueba de 1 fase, objetivo +10 %,
pérdida diaria máx. 5 %, pérdida total máx. 10 %, 90 días como mucho; cazar mechas a −3 % con f por compra a 1×; el peor momento del día
cuenta lo ya cerrado más el peor momento de las compras abiertas a la vez.

```
lev_okx_ctx     ventaja×1.0 f 2%: aprueba 0% (mediana nan días) · rompe diaria 20% · total 0% · tiempo 80% || fondeada: dura 6.0 meses, cobra 2.7% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×1.0 f 3%: aprueba 0% (mediana nan días) · rompe diaria 44% · total 0% · tiempo 56% || fondeada: dura 3.0 meses, cobra 2.0% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×1.0 f 5%: aprueba 6% (mediana 48 días) · rompe diaria 63% · total 0% · tiempo 31% || fondeada: dura 1.0 meses, cobra 1.0% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×0.5 f 2%: aprueba 0% (mediana nan días) · rompe diaria 27% · total 0% · tiempo 73% || fondeada: dura 5.0 meses, cobra 1.6% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×0.5 f 3%: aprueba 0% (mediana nan días) · rompe diaria 44% · total 0% · tiempo 56% || fondeada: dura 3.0 meses, cobra 1.1% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×0.5 f 5%: aprueba 2% (mediana 78 días) · rompe diaria 63% · total 0% · tiempo 35% || fondeada: dura 1.0 meses, cobra 0.3% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×1.0 f 2%: aprueba 0% (mediana nan días) · rompe diaria 24% · total 0% · tiempo 76% || fondeada: dura 6.0 meses, cobra 3.8% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×1.0 f 3%: aprueba 0% (mediana nan días) · rompe diaria 51% · total 0% · tiempo 49% || fondeada: dura 2.0 meses, cobra 1.5% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×1.0 f 5%: aprueba 7% (mediana 48 días) · rompe diaria 65% · total 0% · tiempo 27% || fondeada: dura 1.0 meses, cobra 1.7% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×0.5 f 2%: aprueba 0% (mediana nan días) · rompe diaria 24% · total 0% · tiempo 76% || fondeada: dura 6.0 meses, cobra 2.5% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×0.5 f 3%: aprueba 0% (mediana nan días) · rompe diaria 51% · total 0% · tiempo 49% || fondeada: dura 2.0 meses, cobra 1.0% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×0.5 f 5%: aprueba 1% (mediana 12 días) · rompe diaria 65% · total 0% · tiempo 34% || fondeada: dura 1.0 meses, cobra 0.9% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×1.0 f 2%: aprueba 12% (mediana 58 días) · rompe diaria 28% · total 0% · tiempo 60% || fondeada: dura 6.5 meses, cobra 2.9% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×1.0 f 3%: aprueba 14% (mediana 48 días) · rompe diaria 33% · total 0% · tiempo 53% || fondeada: dura 5.0 meses, cobra 4.0% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×1.0 f 5%: aprueba 18% (mediana 34 días) · rompe diaria 52% · total 0% · tiempo 30% || fondeada: dura 2.0 meses, cobra 1.2% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×0.5 f 2%: aprueba 4% (mediana 70 días) · rompe diaria 28% · total 0% · tiempo 67% || fondeada: dura 6.5 meses, cobra 1.3% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×0.5 f 3%: aprueba 10% (mediana 48 días) · rompe diaria 36% · total 0% · tiempo 55% || fondeada: dura 5.0 meses, cobra 1.8% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×0.5 f 5%: aprueba 14% (mediana 39 días) · rompe diaria 52% · total 0% · tiempo 34% || fondeada: dura 2.0 meses, cobra 0.4% de la cuenta (mediana, total)
```

Informativo (no es la regla): con el filtro de calma de §212 y compras más grandes:

```
lev_okx_ctx     ventaja×1.0 f 5%: aprueba 5% (mediana 76 días) · rompe diaria 19% · total 0% · tiempo 76% || fondeada: dura 10.7 meses, cobra 5.2% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×1.0 f 10%: aprueba 8% (mediana 54 días) · rompe diaria 30% · total 0% · tiempo 61% || fondeada: dura 5.0 meses, cobra 5.3% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×1.0 f 15%: aprueba 12% (mediana 47 días) · rompe diaria 42% · total 0% · tiempo 46% || fondeada: dura 3.0 meses, cobra 6.0% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×0.5 f 5%: aprueba 0% (mediana nan días) · rompe diaria 19% · total 0% · tiempo 81% || fondeada: dura 10.7 meses, cobra 3.1% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×0.5 f 10%: aprueba 8% (mediana 51 días) · rompe diaria 38% · total 0% · tiempo 54% || fondeada: dura 4.0 meses, cobra 3.3% de la cuenta (mediana, total)
lev_okx_ctx     ventaja×0.5 f 15%: aprueba 9% (mediana 47 días) · rompe diaria 43% · total 0% · tiempo 48% || fondeada: dura 3.0 meses, cobra 4.5% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×1.0 f 5%: aprueba 6% (mediana 61 días) · rompe diaria 22% · total 0% · tiempo 72% || fondeada: dura 7.6 meses, cobra 4.6% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×1.0 f 10%: aprueba 12% (mediana 54 días) · rompe diaria 42% · total 0% · tiempo 46% || fondeada: dura 3.0 meses, cobra 1.4% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×1.0 f 15%: aprueba 20% (mediana 52 días) · rompe diaria 52% · total 0% · tiempo 29% || fondeada: dura 2.0 meses, cobra 1.4% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×0.5 f 5%: aprueba 3% (mediana 82 días) · rompe diaria 22% · total 0% · tiempo 75% || fondeada: dura 7.6 meses, cobra 3.3% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×0.5 f 10%: aprueba 10% (mediana 52 días) · rompe diaria 51% · total 0% · tiempo 39% || fondeada: dura 2.0 meses, cobra 0.7% de la cuenta (mediana, total)
lev_bnhist_ctx  ventaja×0.5 f 15%: aprueba 16% (mediana 57 días) · rompe diaria 52% · total 0% · tiempo 32% || fondeada: dura 2.0 meses, cobra 0.8% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×1.0 f 5%: aprueba 8% (mediana 50 días) · rompe diaria 10% · total 0% · tiempo 82% || fondeada: dura 13.3 meses, cobra 1.4% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×1.0 f 10%: aprueba 11% (mediana 40 días) · rompe diaria 32% · total 0% · tiempo 57% || fondeada: dura 3.0 meses, cobra 0.8% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×1.0 f 15%: aprueba 23% (mediana 44 días) · rompe diaria 32% · total 0% · tiempo 45% || fondeada: dura 3.0 meses, cobra 1.2% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×0.5 f 5%: aprueba 7% (mediana 54 días) · rompe diaria 10% · total 0% · tiempo 83% || fondeada: dura 13.3 meses, cobra 0.5% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×0.5 f 10%: aprueba 11% (mediana 43 días) · rompe diaria 32% · total 0% · tiempo 57% || fondeada: dura 3.0 meses, cobra 0.5% de la cuenta (mediana, total)
lev_bn2020_ctx  ventaja×0.5 f 15%: aprueba 14% (mediana 45 días) · rompe diaria 32% · total 1% · tiempo 53% || fondeada: dura 3.0 meses, cobra 0.7% de la cuenta (mediana, total)
```

**Lo que dice.** Con compras pequeñas (2-3 %) no llega al +10 % en 90 días (crece ~0,03 % al día); con compras grandes, los días de desplome
(varias monedas −50 % o más a la vez) rompen la pérdida diaria del 5 %. Aprueba como mucho 1 de cada 5-8 pruebas, y la cuenta fondeada dura
de mediana 1-6 meses y cobra un 1-5 % de la cuenta en total. Con la calma mejora algo (hasta 20-23 %), pero nunca llega al 50 %.

**Antes de contar el resultado.** (1) Pierde frente a la regla en los tres datos. (2) Sentido común: sí; una estrategia que gana poco por día y tiene
días de desplome es lo contrario de lo que piden estas pruebas (ganar rápido sin ningún día malo). (3) Cientos de pruebas por datos, pero los
días que rompen son pocos (~10 desplomes en 4 años): el % de roturas depende de ellos. (4) Escéptico: «las reglas varían (algunas sin límite
de tiempo o con el 10 % total móvil)»: sin límite de tiempo las de f 2 % acabarían aprobando (~1 año), pero cobrarían poco. (5) Qué haría
falta: una estrategia que gane cada día sin días malos (como la micro), pero estas empresas prohíben el HFT y el «tick scalping», y sus
cuentas suelen ser simuladas: las órdenes «solo maker» de la micro no se llenarían como en OKX. Apuntado en `docs/riesgo_ruina.md`.


## 219. Cazar mechas apalancado con la pérdida con techo (idea `mechas-techo-diario`, línea 1 de `docs/riesgo_ruina.md`; 01-01-2027) — `research/mechas_techo.py` — NO PASA, pero quita la ruina

**Por qué.** En §212 las liquidaciones llegan todas el mismo día. Aquí cada compra lleva margen aislado f (la liquidación solo se lleva f), como
mucho N compras apalancadas abiertas a la vez, y un tope diario T = N·f: si lo perdido en el día llega a T, no compra más. Regla fijada antes.

```
=== lev_okx_ctx (1392 compras)
  base 10 % a 1×          final ×2.92 · caída -17% · liq   0 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 1 · T 3%  final ×1.56 · caída -4% · liq   1 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 2 · T 6%  final ×1.70 · caída -6% · liq   2 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 3 · T 9%  final ×1.83 · caída -9% · liq   3 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 1 · T 5%  final ×2.08 · caída -7% · liq   1 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 2 · T 10%  final ×2.39 · caída -10% · liq   2 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 3 · T 15%  final ×2.70 · caída -15% · liq   3 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 1 · T 3%  final ×2.17 · caída -4% · liq   1 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 2 · T 6%  final ×2.40 · caída -6% · liq   4 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 3 · T 9%  final ×2.64 · caída -9% · liq   7 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 1 · T 5%  final ×3.59 · caída -7% · liq   1 | 60 d: mediana ×1.05 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 2 · T 10%  final ×4.22 · caída -10% · liq   4 | 60 d: mediana ×1.06 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 3 · T 15%  final ×5.14 · caída -15% · liq   7 | 60 d: mediana ×1.07 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%

=== lev_bnhist_ctx (1398 compras)
  base 10 % a 1×          final ×3.20 · caída -17% · liq   0 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 1 · T 3%  final ×1.43 · caída -4% · liq   1 | 60 d: mediana ×1.01 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 2 · T 6%  final ×1.65 · caída -6% · liq   2 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 3 · T 9%  final ×1.82 · caída -9% · liq   3 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 1 · T 5%  final ×1.81 · caída -6% · liq   1 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 2 · T 10%  final ×2.29 · caída -10% · liq   2 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 3 · T 15%  final ×2.68 · caída -15% · liq   3 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 1 · T 3%  final ×1.61 · caída -7% · liq   5 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 2 · T 6%  final ×2.10 · caída -7% · liq   7 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 3 · T 9%  final ×2.50 · caída -9% · liq   9 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 1 · T 5%  final ×2.17 · caída -12% · liq   5 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 2 · T 10%  final ×3.54 · caída -12% · liq   7 | 60 d: mediana ×1.05 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 3 · T 15%  final ×4.45 · caída -15% · liq   9 | 60 d: mediana ×1.06 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%

=== lev_bn2020_ctx (1256 compras)
  base 10 % a 1×          final ×5.48 · caída -13% · liq   0 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 1 · T 3%  final ×1.67 · caída -11% · liq   3 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 2 · T 6%  final ×2.00 · caída -8% · liq   6 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 3% · N 3 · T 9%  final ×2.37 · caída -9% · liq   7 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 1 · T 5%  final ×2.31 · caída -18% · liq   3 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 2 · T 10%  final ×3.11 · caída -14% · liq   6 | 60 d: mediana ×1.03 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 3 · f 5% · N 3 · T 15%  final ×4.12 · caída -14% · liq   7 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 1 · T 3%  final ×1.53 · caída -20% · liq  19 | 60 d: mediana ×1.01 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 2 · T 6%  final ×2.36 · caída -13% · liq  29 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 3% · N 3 · T 9%  final ×2.76 · caída -19% · liq  34 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 1 · T 5%  final ×1.98 · caída -32% · liq  19 | 60 d: mediana ×1.02 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 2 · T 10%  final ×3.27 · caída -22% · liq  29 | 60 d: mediana ×1.04 · P(×2) 0% · P(×5) 0% · P(perder la mitad) 0.0%
  L 5 · f 5% · N 3 · T 15%  final ×5.03 · caída -31% · liq  34 | 60 d: mediana ×1.04 · P(×2) 3% · P(×5) 0% · P(perder la mitad) 0.0%
```

**Lo que dice.**
- **El techo quita la ruina.** En ninguna combinación se pierde la mitad en 60 días (0 % en los tres datos) y la caída máxima baja a −4/−15 %
  en 2023-26, frente a −17 % de la base, aunque haya liquidaciones (cada una cuesta solo f).
- **En 2023-26 gana más que la base con menos caída:** L 5, f 5 %, N 3 da ×5,14 en OKX (base ×2,92) y ×4,45 en Binance (×3,20), con caída
  −15 % (base −17 %).
- **Pero en 2020-2022 gana menos** (×5,03 frente a ×5,48, caída −31 %): al limitar a N compras a la vez se salta las rachas buenas, y a 5× liquida
  34 compras. Por eso **no pasa la regla** (pedía ganar más en los tres).
- **Y no da velocidad:** la mediana a 60 días es ×1,02-1,07 en todas; P(×2 en 60 días) es 0 % salvo un 3 %. El techo arregla el «perderlo todo»,
  no el «ganar mucho rápido».

**Antes de contar el resultado.** (1) Pierde frente a la regla por 2020-22; en 2023-26 gana con menos caída. (2) Sentido común: sí; limitar lo que
se arriesga a la vez baja la caída y también se salta ganancias. (3) 1.256-1.398 compras por datos; las liquidaciones son 1-34. (4) Escéptico: «la
lista de 2023-26 son las 20 monedas de hoy (supervivientes, §216)»: con la lista de cada momento las liquidaciones suben. (5) Qué haría falta: repetirlo
con la lista de cada momento (§216) y, para la velocidad, más ventaja por día (más sucesos o mercados) o más capital: el límite no es el riesgo, es la
ventaja por día.


## 220. Put spread a crédito semanal en BTC (idea `opciones-put-spread-btc`, línea 3 de `docs/riesgo_ruina.md`; 01-01-2027) — `research/opciones_put_spread.py` — NO PASA

**Por qué.** La cuenta real de OKX Europe enseña opciones en USDC (captura del usuario, 01-01): BTC y ETH con vencimientos hasta junio, SOL y HYPE
semanales. Un contrato de BTC es de 0,01 BTC (~490 $) y una opción de venta a 2 semanas cuesta ~9,5 $. El usuario busca «acertar mucho con el riesgo
acotado»: vender cada semana una opción de venta un a % por debajo y comprar otra un 5 % más abajo hace justo eso. Regla fijada antes (ideas.json).
Datos: DVOL y precio horario de BTC de Deribit, 04-2021 a 01-2027 (300 semanas).

```
a 5% por debajo, anchura 5%: 300 semanas · gana 83% · por 1 de riesgo: media +0.010 (2021-23 +0.012 · 2024-26 +0.009) · t 0.53 · peor semana -1.00 · semanas con pérdida máx. 7% · cobro medio 0.147 por 1 de riesgo
   f 5%: ×1.12 en 5.8 años (+2% al año) · caída máx. -20%
   f 10%: ×1.14 en 5.8 años (+2% al año) · caída máx. -38%
   f 20%: ×0.87 en 5.8 años (-2% al año) · caída máx. -65%

a 10% por debajo, anchura 5%: 300 semanas · gana 94% · por 1 de riesgo: media -0.001 (2021-23 +0.014 · 2024-26 -0.014) · t -0.06 · peor semana -1.00 · semanas con pérdida máx. 3% · cobro medio 0.046 por 1 de riesgo
   f 5%: ×0.97 en 5.8 años (-0% al año) · caída máx. -20%
   f 10%: ×0.91 en 5.8 años (-2% al año) · caída máx. -37%
   f 20%: ×0.71 en 5.8 años (-6% al año) · caída máx. -63%

Volatilidad implícita media 58% · la realizada (de los movimientos semanales) 48%
```

Informativo (no es la regla), para saber si falla la ventaja o los costes:

```
Informativo (no es la regla): órdenes «solo maker» llenadas al precio teórico, comisión maker 0,02 %
 a 5%: media +0.059 por 1 de riesgo · t 2.84 · gana 84% · por año {2021: 0.076, 2022: 0.111, 2023: 0.056, 2024: 0.103, 2025: 0.031, 2026: -0.019}
    f 5%: ×2.31 en 5.8 años (+16% al año) · caída máx. -16%
    f 10%: ×4.79 en 5.8 años (+31% al año) · caída máx. -30%
    f 20%: ×14.62 en 5.8 años (+59% al año) · caída máx. -56%
 a 10%: media +0.014 por 1 de riesgo · t 1.16 · gana 95% · por año {2021: 0.055, 2022: 0.039, 2023: 0.025, 2024: 0.042, 2025: -0.029, 2026: -0.037}
    f 5%: ×1.22 en 5.8 años (+3% al año) · caída máx. -19%
    f 10%: ×1.43 en 5.8 años (+6% al año) · caída máx. -36%
    f 20%: ×1.73 en 5.8 años (+10% al año) · caída máx. -61%
```

**Lo que dice.**
- **Gana 8-9 de cada 10 semanas, pero no gana dinero:** con los costes de la regla la media es ~0 (t 0,53 y −0,06). Las pocas semanas de pérdida
  máxima (7 % y 3 %) se comen todo lo cobrado. Es la trampa de «acertar mucho»: el acierto alto se paga con pérdidas raras y grandes.
- **La ventaja existe antes de costes:** la volatilidad que se paga (58 %) es mayor que la que luego hay (48 %); sin costes, a 5 % da +6,9 % por
  unidad de riesgo y semana (t 3,27). **Lo que la mata es pagar la horquilla:** comprar caro y vender barato se lleva el 85 % de la ventaja.
- **Con órdenes «solo maker» al precio justo (informativo) saldría bien en 2021-24,** pero **va a menos:** 2025 +0,031 y 2026 −0,019 por unidad de
  riesgo. Cuadra con lo que decía el usuario: el juego ha cambiado (más vendedores de opciones, menos prima).

**Antes de contar el resultado.** (1) Pierde frente a la regla; la versión maker gana en 2021-24 y pierde en 2026: como mucho un empate. (2) Sentido
común: sí; vender seguros cobra una prima que se queda quien no paga la horquilla. (3) 300 semanas, pero las semanas de pérdida máxima son ~9-21:
menos de 30, no se distingue bien del azar. (4) Escéptico: «la DVOL es la volatilidad a 30 días en el dinero, sin sesgo; las opciones de venta
lejanas cuestan más, y llenarse al precio justo es optimista». (5) Qué haría falta: **ver los precios reales de OKX**: grabar sus libros de
opciones (datos públicos) unas semanas para medir la horquilla de verdad y si una orden maker en el medio se llenaría. Si se llena, a papel.


## 221. Cazar mechas comprando a mercado al cerrar el minuto (`mechas-a-mercado`, investigador, 01-01-2027, tarde) — `research/mechas_mercado.py`

**Por qué.** Las compras puestas a −3 % apartan en OKX unos 72-104 $ todo el día y dejan a la micro real sin saldo. ¿Y si no se pone nada, y se compra a mercado cuando el minuto de la caída ya ha
cerrado? Mismas señales y misma salida (60 min). Coste 0,14 % en vez de 0,09 %. Binance, 2023-01 → 2026-11. Regla fijada antes.

| | Compras · días | Puesta a −3 % | A mercado al cierre | Mitades (a mercado) | Costes ×2 |
|---|---|---|---|---|---|
| 60 maduras de cada momento | 5.777 · 813 | +0,53 % (t 3,12) | **+0,41 % (t 2,39)** | +0,68 / +0,14 % | +0,27 % |
| Las 11 del bot | 726 · 197 | +1,19 % (t 4,26) | **+0,98 % (t 3,47)** | +1,18 / +0,79 % | +0,84 % |

**PASA su regla** (77 % y 83 % de la orden puesta; pedía 70 %). **Pero por compra no es lo mismo que en la cuenta** (informativo, 10 % por compra): con las 11 del bot, de +25 a +20 % al año y la misma
caída (−11 y −10 %); con las maduras, de +44 % al año a cero, y la caída de −25 a −40 %. No llevarlo a una lista ampliada.

**Antes de contar el resultado.** (1) Gana por poco, y solo es útil con las 11 del bot. (2) Sentido común: sí; se compra algo más caro (+0,17 % frente al límite) y se paga más comisión. (3) 197 días en las del
bot; 2025 apenas gana (+0,30 %, 29 días). (4) Escéptico: «las 11 del bot son supervivientes (§209), y en la muestra de 200 de §223 la proporción es del 67 %, no del 83 %»: cierto, está cerca del límite. (5) Qué haría
falta: papel. Y con dinero real, que quede saldo libre al llegar la mecha: si la micro lo tiene todo ocupado, no hay compra.

## 222. ¿Vuelven más las mechas en que el perpetuo cae más que su índice? (`mechas-descuento-indice`, investigador, 01-01-2027, tarde) — `research/mechas_mercado.py`

**Por qué.** Si el perpetuo cae y el contado no, son liquidaciones; si caen los dos, puede ser una mala noticia. D = prima sobre el índice al cierre del minuto menos la mediana de los 30 anteriores. Corte en −0,063 %, la
mediana de 2023-2024. Compra al cierre, 60 maduras.

| | Más descuento | Menos descuento | Diferencia |
|---|---|---|---|
| 2023-2024 | +1,02 % (1.405) | +0,36 % (1.404) | +0,67 % (t 1,75) |
| 2025-2026 | +0,56 % (1.493) | −0,28 % (1.464) | +0,84 % (t 1,52) |

**NO PASA.** La diferencia va en la dirección esperada las dos veces, pero la prueba pedía t ≥ 2. Y falla el control: con la caída del propio minuto en la misma regresión, el descuento no añade nada (t +0,81, signo contrario)
y la caída sí (t −4,54).

**Lo que sí se ve (después del resultado: no es prueba).** Comprando al cierre, lo que cuenta es dónde cierra el minuto:

| 60 maduras | Compras | Media | Solo 2025-2026 |
|---|---|---|---|
| Cierra por encima de −3 % (ya ha rebotado) | 3.580 | +0,03 % | −0,23 % |
| Cierra entre −3 y −5 % | 1.695 | +0,48 % | +0,11 % |
| Cierra a −5 % o más | 502 | +2,86 % | +3,08 % |

Idea nueva con regla fijada en años no mirados para esto: `mechas-cierre-hondo`.

**Antes de contar el resultado.** (1) Empate: a favor, sin certeza. (2) Sentido común: sí; descuento y caída honda van algo juntos. (3) Miles de compras en unos 800 días. (4) Escéptico: «una regresión lineal la mueven unas pocas
compras extremas»: posible, por eso no se dice que el descuento no sirva, sino que no está demostrado. (5) Qué haría falta: más días; repetir en diciembre de 2027.

## 223. Cazar mechas con órdenes con disparador de OKX (`mechas-disparador`, investigador, 01-01-2027, tarde) — `research/mechas_disparador.py`

**Por qué.** La documentación de OKX lo dice claro: «Trigger orders do not freeze assets when placed», y si al saltar falta saldo, compra con lo que haya. Sería la opción (c) del reparto de saldo. 200 señales al azar de las 11
del bot, con las operaciones una a una de Binance. Compra al precio más alto entre 0,3 y 0,8 s después de cruzar −3 %. Regla fijada antes.

| 200 señales, 100 días | Neto por compra | Frente a la puesta |
|---|---|---|
| Orden puesta a −3 % | +0,90 % (t 1,99) | — |
| **Disparador, 0,3 s** | **+0,26 % (t 0,57)**, mitades +0,43 / +0,09 % | **29 %** |
| Disparador, 1 s · 3 s | +0,39 % · +0,50 % | 43 % · 56 % |
| Informativo: 0,3 s con el primer precio, no el más alto | +0,48 % | 53 % |
| Informativo: disparador + límite a −3 % (llena 174) | +0,62 % por señal | 69 % |
| Informativo: a mercado al cierre del minuto (§221) | +0,60 % | 67 % |

**NO PASA.** El fondo dura décimas de segundo: a los 0,3 s el precio ya está un 0,59 % por encima del límite (0,55 % de mediana). Quien tiene la orden puesta se queda ese rebote; quien llega después lo paga. Las 26 que
el «disparador + límite» deja escapar son las mejores (+1,80 %).

**Antes de contar el resultado.** (1) Pierde; también con el supuesto más favorable. (2) Parece raro que comprar antes (0,3 s) salga peor que esperar al cierre, pero se explica: el rebote inmediato se deshace en parte en los segundos siguientes, y
además aquí se toma el precio más alto del medio segundo. (3) 200 señales en 100 días: bastan para el precio de compra, no para la ganancia. (4) Escéptico: «es Binance; en X-Perps hay menos gente y el rebote puede
ser más lento»: sin medir. (5) Qué haría falta: que el papel de X-Perps apunte el precio a los 0,3, 1 y 3 s de cada mecha.

## 224. Capital de la micro v16 en diciembre y octubre-noviembre (ideas `mm-regla-lote` y `mm-capital-monedas`, 01-01-2027, noche) — cola del VPS, `research/mm_dinamica/capital.sh`

**Por qué.** §188 (solo jun-jul, el tramo malo) dijo que lo ganado deja de crecer con el capital y lo perdido crece más. El escéptico pedía los
tramos donde la v16 gana. Simulador fijo (fase_b A0, v16 con impacto en los cierres a mercado, `MM_IMPACT=1`), capital 100, 300, 1.000 y
3.000 $, **siempre con 3 monedas a la vez** (lo que hace hoy la v16). Resultados en edge-lab-backup/investigacion/capital-dic-1 y capital-on-1.

```
tramo  capital  ganado $  perdido $   final $  final %  caída %  t días
on         100     23.77      -1.27     21.12    21.12    -0.90    1.73
on         300     45.55      -1.27     40.35    13.45    -0.24    1.70
on        1000     66.16      -1.27     58.22     5.82    -0.06    1.71
on        3000     92.35      -1.27     84.41     2.81    -0.02    1.64
dic        100     13.34      -3.79      0.04     0.04    -2.56    2.36
dic        300     23.77      -3.79     -2.63    -0.88    -0.57    3.29
dic       1000     30.32      -3.79     -5.40    -0.54    -0.11    3.96
dic       3000     34.26      -3.79     -1.46    -0.05    -0.04    3.91
```

Lo cerrado, por moneda (media de las 4 fases):

```
on  100: 22.50 $ · AKE 12.81 (un solo día, 05-11) · sin AKE  9.69 $
on  300: 44.28 $ · AKE 25.58                       · sin AKE 18.70 $
on 1000: 64.89 $ · AKE 36.91                       · sin AKE 27.97 $
on 3000: 91.08 $ · AKE 54.11                       · sin AKE 36.97 $
dic 100:  9.55 $ · AXIS 4.03 · sin AXIS  5.52 $
dic 300: 19.98 $ · sin AXIS 14.50 $ · dic 1000: 26.54 $ · sin AXIS 19.91 $ · dic 3000: 30.48 $ · sin AXIS 22.93 $
```

**El verificador fijo no sirve para esta pregunta:** compara el capital final en dólares, y cuenta como «ganancia» el capital de más con que
empieza la variante (con 3.000 $, +2.900 $). Sale «GANA» en las tres comparaciones por eso. Lo que sí vale de su salida: quitando la moneda o el
día que más aportan, la diferencia en cerradas sigue a favor del capital mayor (+19 $, +35 $ y +48 $).

**Lo que dice.**
- **Más capital da más dólares en cerradas, pero cada vez menos por dólar.** Por cada 100 $ de más, en octubre-noviembre: de 100 a 300 $,
  +10,9 $; de 300 a 1.000 $, +2,9 $; de 1.000 a 3.000 $, +1,3 $. En diciembre: +5,2 $, +0,9 $ y +0,2 $. En % del capital: de +21 % a +2,8 %
  en octubre-noviembre.
- **Lo perdido en cerradas no crece con el capital** en estos dos tramos (−1,27 y −3,79 $ con cualquier capital). En jun-jul (§188) sí crecía.
- **Diciembre acaba en ~0 con cualquier capital** contando lo que queda abierto al final: las posiciones aparcadas se comen lo cerrado.
- Octubre-noviembre depende mucho de **un día de una moneda** (AKE, 05-11: 57 % de lo cerrado con 100 $). Sin ella, el dibujo es el mismo.
- La causa es la de §188: las órdenes solo se llenan con lo que pasa por su precio en **3 monedas**, y eso no crece con el capital.

**Antes de contar el resultado.** (1) Gana en dólares y pierde en % al subir el capital, en los dos tramos: **no escala con 3 monedas**; con
300 $ ya se recoge la mitad de lo que daría 3.000 $. (2) Sentido común: sí, un creador de mercado pequeño en monedas con poco volumen llena
poco. (3) Unas 750 operaciones por fase y tramo, pero lo de octubre-noviembre descansa en un día; diciembre y el día quitado dicen lo mismo.
(4) Escéptico: «son 2 de 4 tramos y en jun-jul lo perdido crecía con el capital; y lo abierto al final (diciembre) se come todo». Cierto: falta
jj (montar-jj-c) y sep (no cabe en el VPS). (5) Salida: **más monedas a la vez con más capital** (`mm-capital-monedas`, capital-monedas-1 en la
cola, detrás de comision-on-1): si el límite son los llenados por moneda, repartir el capital en más monedas es lo que debería escalar.

## 225. Comisión cero y latencia de Lighter en la v16, con diciembre y octubre-noviembre (idea `mm-sim-comision-cero`, 01-01-2027, noche) — cola del VPS, `research/mm_dinamica/comision_cero.sh`

Regla fijada en ideas.json (§214): BASE (0,02/0,05 %, 0,3 s), CERO (sin comisiones, 0,3 s), LIGHTER (sin comisiones, 0,6 s) y LIGHTER8 (como
LIGHTER, con spread mínimo de 8 pb en vez de 12). Juez: `research/verificar.py` con los dos tramos juntos (comision-dic-1 y comision-on-1 en
edge-lab-backup/investigacion). **Son libros de OKX, no de Lighter.**

```
=== base frente a cero (dic + on)
  tramo 1: base +0.04 · cero +2.39 · diferencia +2.35 (fases: +2.9 +2.6 +2.8 +1.1)
  tramo 2: base +21.12 · cero +25.68 · diferencia +4.56 (fases: +4.3 +4.9 +4.3 +4.8)
  t de la diferencia por tramos +3.13 · 54 operaciones solo en base (0 con pérdida) y 60 solo en cero (0 con pérdida) · día a día t +3.93
VEREDICTO: GANA · Escéptico: ninguna objeción de las pruebas fijas.

=== base frente a lighter (dic + on)
  tramo 1: base +0.04 · lighter -0.01 · diferencia -0.05 (fases: +3.1 -2.1 +1.1 -2.4)
  tramo 2: base +21.12 · lighter +23.56 · diferencia +2.44 (fases: +2.1 +2.7 +2.4 +2.5)
  t por tramos +0.96 · 726 solo en base (0 con pérdida) y 606 solo en lighter (5 con pérdida) · día a día t +3.43
VEREDICTO: GANA · Escéptico: la diferencia viene de 5 operaciones con pérdida (los golpes): muy pocas para fiarse.

=== lighter frente a lighter8 (dic + on)
  tramo 1: lighter -0.01 · lighter8 -15.12 · diferencia -15.10 (fases: -22.9 -17.6 -7.2 -12.8)
  tramo 2: lighter +23.56 · lighter8 +36.52 · diferencia +12.96 (fases: +15.5 +14.5 +6.8 +15.0)
  sin la moneda que más aporta (JELLYJELLY, -8.67 $) queda +9.63 $ · peor día -2.66 → -8.40 · caída -2.66 → -10.12
VEREDICTO: EMPATA (en contra de la fiabilidad) · A papel: no por sí solo.
```

**Lo que dice.** Quitar la comisión (0,02 % maker) da ~+3,5 $ al mes con 100 $ y es lo único limpio (8 de 8 fases). Con la latencia de
Lighter (0,6 s) se pierde la mitad y en diciembre no gana. Bajar el spread pedido a 8 pb multiplica las operaciones (×3) pero trae los golpes:
octubre-noviembre +13 $, diciembre −15 $ (JELLYJELLY), y la caída pasa de −2,7 a −10 $.

**Antes de contar el resultado.** (1) CERO gana; LIGHTER gana por poco y con objeción; LIGHTER8 empata en contra. (2) Sentido común: sí; sin
comisión se gana más, más lento se gana menos, y con menos hueco se cuela la selección adversa (§182: por debajo de 12 pb están casi todas las
horas desastrosas). (3) CERO cambia 114 operaciones; la ventaja de LIGHTER descansa en 5 operaciones con pérdida. (4) Escéptico: «son los libros
de OKX; en Lighter el hueco y lo que se negocia son otros, y la v16_lt lleva quieta desde las 10:31 del 01-01 por falta de monedas». Cierto:
lo que decide es la grabación de libros de Lighter (`lighter-libro-1`, hasta el 08-01). (5) Salida: con esa grabación, contar cuántas monedas
de Lighter cumplen 12 pb y volumen; la comisión cero vale ~3 $ al mes por cada 100 $, menos que encontrar monedas (§224). Faltan jj y sep.

*Corrección (investigador, 02-01-2027):* las cifras «al mes» de arriba están altas. Los dos tramos suman 86 días (diciembre son 25 días y octubre-noviembre, 61), y quitar la comisión añade +2,35 y +4,56 $:
son **~2,4 $ al mes** por cada 100 $, no 3-3,5. El veredicto no cambia.

## 226. Cazar mechas comprando solo si el minuto cierra hundido, en 2021-2022 (`mechas-cierre-hondo`, investigador, 02-01-2027, mañana) — `research/mechas_cierre.py`

**Por qué.** En §222 se vio, después del resultado, que comprando a mercado al cierre casi todo lo ganado venía de las mechas que seguían hundidas al acabar el minuto. Prueba con la regla fijada ayer, en años no mirados para esta
pregunta. Las 60 con más volumen del mes anterior y ≥ 12 meses cotizando; el archivo empieza en 2020, así que las primeras salen en enero de 2021. Coste 0,14 %, salida a 60 min.

| 2021-01 → 2022-12 | Compras · días | Neto por compra | t por días | Mitades | Costes ×2 | Cuenta al 10 % |
|---|---|---|---|---|---|---|
| **Cierra a −3 % o menos** | 778 · 175 | **+1,14 %** | 2,16 | +1,55 / +0,73 % | +1,00 % | +50 %/año, caída −17 % |
| Cierra por encima de −3 % | 1.048 · 276 | +0,63 % | 1,98 | | | |
| Todas, al cierre (§221) | 1.826 · 316 | +0,85 % | 2,87 | | | +45 %/año, caída −19 % |
| Todas, orden puesta a −3 % | 1.826 · 316 | +0,98 % | 3,13 | | | +73 %/año, caída −20 % |

**NO PASA.** Cumple (1), (2) y (4), pero falla (3): las hundidas ganan +0,51 % más que las otras con t 0,85 (pedía 2). En 2023-2026 las que ya habían rebotado no daban nada (+0,03 %); en 2021-2022 dan +0,63 %. El filtro era en buena
parte casualidad.

**Lo que sí deja.** Comprar al cierre **sin filtro** conserva el 87 % de la orden puesta en estos dos años (77 % y 83 % en §221). Es una segunda muestra a favor de `mechas-a-mercado`, aunque en la cuenta se pierde más que por compra.

**Antes de contar el resultado.** (1) **Empate a favor:** gana lo mismo con menos de la mitad de las compras y una caída parecida. (2) Sentido común: sí. (3) 778 compras, pero en 175 días; los tres mejores días quitados, +0,80 % (t 1,57).
(4) Escéptico: «un 0,02 % de deslizamiento en pleno pánico es optimista, y el 19-05-2021 costó 184 puntos en 51 compras». Cierto. (5) Qué haría falta: más años. No hace falta otro bot: si `cazar_mechas_xp_cierre`
va a papel, que apunte dónde cierra el minuto y se comparan los dos grupos.
**Las cuatro preguntas.** (1) ¿Otra estrategia? Como filtro cuando falta saldo: si solo cabe una compra, la que siga hundida. (2) ¿Dato? Sí, apuntar el cierre de cada mecha. (3) ¿Poco? No, pero no más que comprarlas
todas. (4) ¿Cambia con el tiempo? Sí, ya ha cambiado entre los dos periodos: repetir en diciembre de 2027.

## 227. Comprar monedas con ancla cuando alguien las tira (`ancla-despegue`, investigador, 02-01-2027, mañana) — `research/ancla_despegue.py`

**Por qué.** Territorio nuevo. Lo que aguanta en cazar mechas es comprar a quien vende obligado. Un dólar digital o un bitcoin envuelto tiene además un precio al que volver. Compra puesta un 1 % por debajo de lo normal (mediana de 7
días) y venta al volver. 15 monedas del contado de Binance, minuto a minuto, 2020-01 → 2026-11, con las retiradas y con UST. Comisión 0,10 % por lado. Regla fijada antes de bajar los datos.

| Compra a −1 % | Compras · días | Neto por compra | t | Mitades | Cuenta al 20 % |
|---|---|---|---|---|---|
| **Todas (la regla)** | 187 · 110 | **+0,25 %** | 0,62 | **−0,18** / +0,68 % | **+1,2 %/año**, caída −15 % |
| Informativo: sin UST | 184 · 108 | +0,66 % | 34 | +0,64 / +0,68 % | +3,6 %/año, caída −0,3 % |
| Informativo: envueltas y de staking | 76 · 56 | +0,59 % | 13 | +0,54 / +0,64 % | +1,3 %/año, caída −0,3 % |
| Informativo: compra a −0,5 % · a −2 %, todas | 541 · 78 | +0,04 % · +0,63 % | 0,3 · 0,6 | | +0,4 % · +1,3 %/año |

**NO PASA:** falla (2), (3) y (4). Gana el 96 % de las veces y 179 de 187 vuelven, la mitad en menos de 20 minutos. Pero **una sola compra, UST el 09-05-2022, pierde un 75 %** y se come lo ganado por otras 110.

**Antes de contar el resultado.** (1) Pierde frente a prestar USDC (~4 % al año), **incluso quitando UST**: 27 ocasiones al año con un +0,7 % no llegan. (2) Sentido común: sí; es vender un seguro barato. (3) 187 compras, pero la conclusión sobre
la cola descansa en **un caso**. La de que gana poco, no. (4) Escéptico: «sin UST, t 34»: esa t no vale nada, porque casi todas las ganancias son iguales por construcción y el riesgo no está en la muestra. (5) Qué haría
falta: muchas más ocasiones, o que el dinero que espera en la orden cobrara interés a la vez.
**Las cuatro preguntas.** (1) ¿Otra estrategia? Solo con garantía que rinda mientras espera. (2) ¿Dato? Sí: UST cayó por debajo de −1 % antes de hundirse; un despegue que no vuelve en horas es un aviso para el vigilante (ya mira stETH). (3) ¿Poco o poco de
verdad? Poco de verdad, en porcentaje. (4) ¿Cambia con el tiempo? No hay señal: entre 16 y 30 compras al año desde 2022.

## 228. ¿Lo que pierde la micro cae cuando cae BTC? (idea `mm-exposicion-btc`, paso 1; 02-01-2027, petición del usuario)

Regla fijada antes de mirar (ideas.json): en los pkl de la v16 (base de comision-dic-1 y comision-on-1), qué parte de lo perdido en las
operaciones con pérdida corresponde a operaciones vivas durante una hora en que BTC bajó ≥ 2 % (vela de 1 h de BTC-USDT, OKX); si es
≥ 50 %, se pasa al paso 2. Media por fase.

| Tramo | Horas con BTC ≤ −2 % | Ganado | Perdido | Perdido con una caída de BTC dentro | Posiciones abiertas a la vez: en esas horas / en cualquiera |
|---|---|---|---|---|---|
| diciembre | 9 de 583 (1,5 %) | +13,34 $ | −3,78 $ | **−3,78 $ (100 %)** | 1,75 / 1,81 |
| octubre-noviembre | 7 de 1.418 (0,5 %) | +23,77 $ | −1,27 $ | **−1,27 $ (100 %)** | 1,11 / 0,73 |

De todas las operaciones, solo el ~1 % estaba viva durante una de esas horas; de las que duraron ≥ 6 h y pillaron una caída, casi todas
acabaron en pérdida (diciembre 4 de 9; octubre-noviembre 4 de 4).

Las pérdidas, una a una:
- **CP, diciembre:** compra el 03-12 a las 09:35, **en la misma hora en que BTC caía un 5,1 %**; stop el 05-12 a las 16:26, con BTC −22 % en
  ese tiempo. Es toda la pérdida de diciembre.
- **PURR, octubre:** compra el 29-10 a las 20:19, **en la misma hora en que BTC caía un 2,4 %**; cierre por tiempo a los 7 días (−2,38 $).
- GRVT, octubre: venta (corto) el 26-10, perdió −0,26 $ aunque BTC bajó: cuenta para la regla, pero no es el mismo caso.
- En el real, el 01-01: VVV (21:17) y LIT (21:37) se compraron en la hora en que BTC caía un 2,1 % (vela de las 21:00).

**Antes de contar el resultado.** (1) Pasa la regla del paso 1 (100 % ≥ 50 %). (2) Sentido común: sí; comprar en plena caída de todo el
mercado es comprar lo que sigue cayendo (docs/direccion_aparcadas.md). (3) **Casos: 2 sucesos de verdad (CP y PURR), muy lejos de ~30**; no se
distingue del azar. (4) Escéptico: «las operaciones largas pillan más horas, así que es normal que las que pierden, que son las largas,
coincidan con una caída; y con dos casos todo cuadra». Cierto a medias: la coincidencia no es durante la operación, sino **en la hora de la
compra**. (5) Salida: lo que apunta no es tanto el tope de exposición (en esas horas no había más posiciones abiertas de lo normal) como **no
comprar en la hora en que BTC va −2 %**. Se añade como variante C del paso 2, **sugerida por estos mismos datos**: se juzga solo con tramos que no
se han mirado (jj y sep) y con los días nuevos; en dic y on no cuenta.

**Junio-julio (02-01-2027, la v16 de base ya simulada en el contenedor el 01-01 con el mismo código).** Con el precio de BTC por horas de OKX
(`research/datos/btc_1h_okx.txt.gz`, ampliado hasta el 03-06-2026):

| Tramo | Horas con BTC ≤ −2 % | Ganado | Perdido | Perdido con una caída de BTC dentro | Posiciones a la vez: esas horas / cualquiera |
|---|---|---|---|---|---|
| junio-julio | 3 de 1.229 (0,2 %) | +14,18 $ | −14,04 $ | −4,07 $ (**29 %**) | 1,33 / 1,27 |

Las pérdidas grandes de junio-julio no tienen que ver con BTC: RE (corto, −13,0 $ en una fase, stop en 20 min con BTC −0,3 %), LAB (largo,
−4 a −6 $, stop), OFC (corto). Las que sí pillan una caída (WDC y TRUTH, aguantadas 7 días con BTC −6 %) no se compraron en la hora de la caída.
**Ninguna compra de junio-julio se hizo en una hora con BTC ≤ −2 %** (en dic, 3,5 por fase con −3,74 $; en on, 2,8 con −1,09 $).

**Con los tres tramos:** −9,12 $ de −19,09 $ perdidos = **48 %**, justo por debajo del 50 % de la regla; por tramo, 2 de 3 por encima. Veredicto del
paso 1: **empate en la raya**; la regla no decía si se juntaban los tramos, así que no se fuerza: el paso 2 sigue en el calendario (05-01), pero
rebajado. Y la variante C **no se puede juzgar con junio-julio** (no hay ninguna compra que quitar); queda para sep y los días nuevos.
Corrección: el 02-01 apunté en docs/datos.md que los tramos traen las velas de 1 min de BTC; **no es así** (el `candles_ext.pkl` de jj tiene
421 monedas sin BTC; el que sí lo tenía era otro archivo más antiguo). Para esta idea basta el precio por horas.

## 229. Comisión cero y latencia de Lighter con tres tramos: junio-julio se suma a dic y on (idea `mm-sim-comision-cero`, 02-01-2027) — contenedor de Claude (jj) + cola del VPS (dic, on)

Junio-julio simulado en el contenedor con el mismo código y las mismas cuatro configuraciones (`research/mm_dinamica/sim_tramo.sh`,
4 fases; la base es la del 01-01). Resultados guardados en `research/datos/comision_jj/` (pkl comprimidos). Agosto-septiembre sigue
en la cola del VPS (`comision-sep-1`, con 5 GB).

| Junio-julio | Capital final | Operaciones (mes 1 / mes 2) | t |
|---|---|---|---|
| BASE (0,02/0,05 %, 0,3 s) | +0,14 $ | 272 / 444 | +0,04 |
| CERO (sin comisión, 0,3 s) | +4,02 $ | 275 / 443 | +1,06 |
| LIGHTER (sin comisión, 0,6 s) | −5,40 $ | 113 / 478 | −0,69 |
| LIGHTER8 (como LIGHTER, spread ≥ 8 pb) | +3,82 $ | 533 / 1.052 | +0,59 |

Verificador fijo con los tres tramos (jj, on, dic), tal cual:

```
=================== cero
Verificador: cero frente a base
1. Capital final: diferencia total +10.76 $; la variante gana en 3 de 3 tramos, y en 12 de 12 fases
  tramo 1: base -5.92 · cero -2.08 · diferencia +3.84 (fases: +3.0 +3.2 +6.4 +2.7)
  tramo 2: base +21.12 · cero +25.68 · diferencia +4.56 (fases: +4.3 +4.9 +4.3 +4.8)
  tramo 3: base +0.04 · cero +2.39 · diferencia +2.35 (fases: +2.9 +2.6 +2.8 +1.1)
2. Ruido: la diferencia cambia de un tramo a otro ±1.13 $; t de la diferencia por tramos +5.51 (con 3 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (AKE-USDT-SWAP, +1.90 $): queda +10.05 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-11-05, +1.91 $): queda +10.05 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 56 solo en base (1 con pérdida) y 71 solo en cero (0 con pérdida)
6. Por días: t 2.26 → 2.72 · peor día -2.59 → -2.57 · caída -5.12 → -4.14
7. Diferencia día a día: 199 días, t +4.74 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: GANA
Escéptico: la diferencia viene de 1 operaciones con pérdida (los golpes): muy pocas para fiarse.
=================== lighter
Verificador: lighter frente a base
1. Capital final: diferencia total -3.20 $; la variante gana en 1 de 3 tramos, y en 7 de 12 fases
  tramo 1: base -5.92 · lighter -11.51 · diferencia -5.59 (fases: +1.9 -7.2 -9.4 -7.6)
  tramo 2: base +21.12 · lighter +23.56 · diferencia +2.44 (fases: +2.1 +2.7 +2.4 +2.5)
  tramo 3: base +0.04 · lighter -0.01 · diferencia -0.05 (fases: +3.1 -2.1 +1.1 -2.4)
2. Ruido: la diferencia cambia de un tramo a otro ±4.11 $; t de la diferencia por tramos -0.45 (con 3 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (LAB-USDT-SWAP, -6.97 $): queda +5.69 $ en operaciones cerradas → CAMBIA DE SIGNO
4. Sin el día que más aporta (2026-07-13, -6.95 $): queda +5.67 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 1362 solo en base (11 con pérdida) y 975 solo en lighter (22 con pérdida)
6. Por días: t 2.26 → 1.87 · peor día -2.59 → -6.99 · caída -5.12 → -8.63
7. Diferencia día a día: 199 días, t -0.16 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA (en contra de la fiabilidad)
Escéptico: la diferencia depende de una sola moneda (LAB-USDT-SWAP); la diferencia depende de un solo día (2026-07-13); la diferencia no se repite con claridad (t por tramos -0.45, día a día -0.16).
A papel: no por sí solo (empate en contra de la fiabilidad); decirlo al usuario con las cifras.
=================== lighter8
Verificador: lighter8 frente a base
1. Capital final: diferencia total +2.00 $; la variante gana en 2 de 3 tramos, y en 6 de 12 fases
  tramo 1: base -5.92 · lighter8 -4.16 · diferencia +1.76 (fases: +11.5 -0.3 -8.0 +3.8)
  tramo 2: base +21.12 · lighter8 +36.52 · diferencia +15.40 (fases: +17.6 +17.2 +9.3 +17.5)
  tramo 3: base +0.04 · lighter8 -15.12 · diferencia -15.16 (fases: -19.7 -19.6 -6.1 -15.2)
2. Ruido: la diferencia cambia de un tramo a otro ±15.31 $; t de la diferencia por tramos +0.08 (con 3 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (BREV-USDT-SWAP, +4.18 $): queda +4.71 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-06-18, +3.07 $): queda +5.82 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 3597 solo en base (17 con pérdida) y 11648 solo en lighter8 (172 con pérdida)
6. Por días: t 2.26 → 2.09 · peor día -2.59 → -8.40 · caída -5.12 → -10.12
7. Diferencia día a día: 199 días, t +0.63 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos +0.08, día a día +0.63).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
Verificador: lighter8 frente a lighter
1. Capital final: diferencia total +5.20 $; la variante gana en 2 de 3 tramos, y en 8 de 12 fases
  tramo 1: lighter -11.51 · lighter8 -4.16 · diferencia +7.35 (fases: +9.7 +6.9 +1.4 +11.4)
  tramo 2: lighter +23.56 · lighter8 +36.52 · diferencia +12.96 (fases: +15.5 +14.5 +6.8 +15.0)
  tramo 3: lighter -0.01 · lighter8 -15.12 · diferencia -15.10 (fases: -22.9 -17.6 -7.2 -12.8)
2. Ruido: la diferencia cambia de un tramo a otro ±14.85 $; t de la diferencia por tramos +0.20 (con 3 tramos, hace falta ≥ 2 para no ser empate)
3. Sin la moneda que más aporta (LAB-USDT-SWAP, +9.70 $): queda +0.47 $ en operaciones cerradas → mismo signo
4. Sin el día que más aporta (2026-07-13, +9.83 $): queda +0.35 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 3048 solo en lighter (43 con pérdida) y 11486 solo en lighter8 (170 con pérdida)
6. Por días: t 1.87 → 2.09 · peor día -6.99 → -8.40 · caída -8.63 → -10.12
7. Diferencia día a día: 199 días, t +0.62 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: EMPATA
Escéptico: la diferencia no se repite con claridad (t por tramos +0.20, día a día +0.62).
A papel: sí (los empates van a papel, decisión del usuario, 27-12).
```

**Las cinco preguntas.**
1. **¿Gana, empata o pierde?** CERO **GANA** con claridad: +10,76 $ en ~4 meses y medio, los 3 tramos y las 12 fases, t por tramos
   +5,51 y día a día +4,74. LIGHTER pasa de «gana» (§225, dos tramos) a **EMPATA en contra de la fiabilidad** (−3,20 $): en junio-julio,
   los 0,3 s de más le cuestan LAB (−6,97 $, el 13-07). LIGHTER8 frente a LIGHTER, **EMPATA** (+5,20 $, pero −15 $ en diciembre y
   caída −10,12 $).
2. **¿Sentido común?** Sí: pagar menos sale mejor (CERO) y llegar más tarde sale peor (LIGHTER). Lo que vale la comisión es ~2,4 $ al mes
   por cada 100 $, y la latencia de Lighter se puede comer todo eso en un mal día.
3. **¿Cuántos casos?** CERO cambia poco qué se opera (56 y 71 operaciones distintas): la ganancia es la comisión ahorrada en cada
   operación, no unos pocos golpes. La objeción del escéptico (1 operación con pérdida) aquí no aplica, porque no es de los golpes. LIGHTER
   sí descansa en una moneda y un día.
4. **Escéptico:** son libros y operaciones de OKX con la comisión y la latencia de Lighter, no los libros de Lighter: allí habrá otras
   monedas, otros spreads y otra cola.
5. **¿Qué haría falta?** Medir Lighter con sus propios libros (`lighter-libro-1`, hasta el 08-01) y su latencia real desde el VPS. Lo que
   sí queda claro es que **bajar la comisión en OKX** (niveles VIP o descuentos de creador de mercado) valdría ~2,4 $ al mes por cada
   100 $ sin cambiar de latencia.

## 230. Más capital en más monedas: en el simulador no cambia nada (idea `mm-capital-monedas`, 02-01-2027) — cola del VPS, `capital-monedas-1`

Dos variantes de la v16 con impacto en los cierres a mercado (`research/mm_dinamica/capital_monedas.sh`, dic y on): **M**, con monedas a la
vez proporcionales al capital (3·C/100: 9, 30 y 90), y **MV**, como M con el lote ≤ 0,02 % del volumen de 24 h de cada moneda. Terminó el
02-01 a las 00:04 (lectura.json no la enseñaba).

| Tramo | Capital | Ganado (cerradas) | Perdido | Final | ¿ESCALA? (ganado ≥ 0,5·C/100 × el de 100 $) |
|---|---|---|---|---|---|
| dic | 100 (base, 3 monedas) | 13,34 $ | −3,79 $ | +0,04 $ | — |
| dic | 300 | 23,78 $ | −3,79 $ | −2,63 $ | sí (≥ 20,0) |
| dic | 1.000 | 30,31 $ | −3,79 $ | −5,41 $ | no (≥ 66,7) |
| dic | 3.000 | 34,28 $ | −3,79 $ | −1,44 $ | no (≥ 200) |
| on | 100 (base, 3 monedas) | 23,77 $ | −1,27 $ | +21,12 $ | — |
| on | 300 | 45,57 $ | −1,27 $ | +40,37 $ | sí (≥ 35,7) |
| on | 1.000 | 66,18 $ | −1,27 $ | +58,23 $ | no (≥ 118,9) |
| on | 3.000 | 92,37 $ | −1,27 $ | +84,43 $ | no (≥ 356,6) |

**MV da exactamente lo mismo que M** (los archivos son idénticos byte a byte): con tantas monedas permitidas el lote es pequeño y el tope
del 0,02 % del volumen nunca llega a actuar. Y M casi no se distingue de la misma prueba con 3 monedas (§224): el verificador fijo, M frente a
3 monedas con el mismo capital,

```
=========== M c300 frente a 3 monedas c300
1. Capital final: diferencia total +0.02 $; la variante gana en 2 de 2 tramos, y en 2 de 8 fases
4. Sin el día que más aporta (2026-12-04, +0.02 $): queda +0.01 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 0 solo en tres (0 con pérdida) y 2 solo en M (0 con pérdida)
6. Por días: t 2.42 → 2.42 · peor día -1.72 → -1.72 · caída -1.72 → -1.72
7. Diferencia día a día: 85 días, t +1.02 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: SIN EFECTO (casi no cambia ninguna operación)
Escéptico: solo cambian 2 operaciones: con menos de 30 no se distingue del azar.
=========== M c1000 frente a 3 monedas c1000
1. Capital final: diferencia total +0.01 $; la variante gana en 1 de 2 tramos, y en 2 de 8 fases
4. Sin el día que más aporta (2026-12-04, +0.02 $): queda -0.01 $ en operaciones cerradas → CAMBIA DE SIGNO
5. Operaciones distintas: 0 solo en tres (0 con pérdida) y 2 solo en M (0 con pérdida)
6. Por días: t 2.39 → 2.39 · peor día -1.10 → -1.10 · caída -1.10 → -1.10
7. Diferencia día a día: 85 días, t +0.16 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: SIN EFECTO (casi no cambia ninguna operación)
Escéptico: la diferencia depende de una sola moneda (DELL-USDT-SWAP); la diferencia depende de un solo día (2026-12-04); solo cambian 2 operaciones: con menos de 30 no se distingue del azar.
=========== M c3000 frente a 3 monedas c3000
1. Capital final: diferencia total +0.04 $; la variante gana en 2 de 2 tramos, y en 3 de 8 fases
4. Sin el día que más aporta (2026-12-04, +0.02 $): queda +0.02 $ en operaciones cerradas → mismo signo
5. Operaciones distintas: 0 solo en tres (0 con pérdida) y 2 solo en M (0 con pérdida)
6. Por días: t 2.17 → 2.17 · peor día -1.10 → -1.10 · caída -1.10 → -1.10
7. Diferencia día a día: 85 días, t +1.66 (hace falta |t| ≥ 3 y el mismo sentido en casi todos los tramos)

VEREDICTO: SIN EFECTO (casi no cambia ninguna operación)
Escéptico: solo cambian 2 operaciones: con menos de 30 no se distingue del azar.
```

**Las cinco preguntas.**
1. **¿Gana, empata o pierde?** **SIN EFECTO**: solo cambian 2 operaciones. Escala hasta 300 $, como con 3 monedas; a partir de 1.000 $, no.
2. **¿Sentido común?** Sí, y explica por qué: en el mercado del simulador (OKX global, spread ≥ 12 pb y ≥ 5 M$/día) pasan el filtro
   0,31 monedas de media por pasada (§168). Dejar que opere en 90 monedas no sirve si casi nunca hay más de una que cumpla la regla.
3. **¿Cuántos casos?** 2 operaciones distintas: no se puede concluir nada sobre más monedas. La pregunta no se ha podido hacer de verdad.
4. **Escéptico:** «no se ha probado la idea, se ha probado un filtro que casi nunca deja pasar monedas».
5. **¿Qué haría falta?** Donde sí hay monedas que pasan es en las X-Perps (4,1 de media con ≥ 0,5 M$/día): allí corre en vivo la gemela
   con 6 monedas (`market_maker_v16_xp6`, revisión el 31-01). En el simulador haría falta rebajar el filtro de volumen al de las X-Perps, o
   tener historia de las X-Perps, para que la pregunta tenga sentido.

## 231. ¿Qué monedas y horas nos la cuelan en la micro real? (propuesta 4 de las flaquezas, 02-01-2027) — cola del VPS, `seleccion-real-2`

`research/mm_real_seleccion.py`: para cada entrada de la micro real desde el encendido (01-01, 12:29 UTC), cuánto se movió el precio medio
10 s, 1 min, 5 min y 30 min después, con signo (> 0 a favor). Con el registro del bot y la grabadora del VPS, solo leyendo. La primera
versión (`seleccion-real-1`) solo veía las operaciones cerradas y se dejaba fuera las 4 compras abiertas que pierden; la segunda las incluye.
(El espejo salió mal, con solo 34 entradas, por los restos decimales de sus llenados parciales; arreglado para la próxima vez.)

**Real, 108 entradas (104 cerradas, 4 abiertas):**

| Grupo | Entradas | a 10 s | a 1 min | a 5 min | a 30 min | En contra a 1 min |
|---|---|---|---|---|---|---|
| Todas | 108 | −4,0 pb (t −1,9) | −4,4 (t −1,1) | −5,2 (t −0,7) | −19,4 (t −0,9) | 56 % |
| Ganaron | 96 | −4,1 (t −1,8) | −3,5 (t −0,8) | −4,9 | −17,5 | 56 % |
| **Abiertas (pierden)** | 4 | −11,5 | **−25,9 (t −1,9)** | **−48,4** | **−97,1 (t −3,5)** | 75 % |
| BICO | 60 | −7,5 (t −2,5) | −6,2 | −12,0 | −15,4 | 60 % (y +1,57 $) |
| Ventas | 41 | −2,9 | +5,3 | +17,2 | +13,0 | 43 % |

Las 4 abiertas son compras: XPL (01, 13:50), PENGU (18:52), VVV (21:16) y LIT (21:37). VVV y LIT ya iban −48 pb al minuto.

**¿Se podían cortar en el primer minuto?** No con lo que hay: de las 99 que acabaron ganando, 16 también iban −40 pb o peor al minuto
(21 a −25 pb). Cortar a −40 pb al minuto habría salvado 2 de las 4 abiertas y matado 16 ganadoras.

**Las cinco preguntas.**
1. **¿Gana, empata o pierde?** No es una comparación, es una medida. Hay una selección adversa pequeña nada más entrar (−4 pb a 10 s,
   t −1,9, casi en la raya) y ninguna moneda ni hora se distingue con claridad, salvo BICO (−7,5 pb, t −2,5), que aun así gana (+1,57 $).
2. **¿Sentido común?** Sí: el daño no viene de que nos la cuelen al entrar, sino de lo que hace el mercado después (compras en un día de
   caída de BTC). Va en la línea de las gemelas 1-3 (tope por lado, pausa con BTC cayendo, aguantar solo lo propio).
3. **¿Cuántos casos?** 4 abiertas, muy pocas. Por hora, de 3 a 17 entradas: nada concluyente.
4. **Escéptico:** «un día de datos, y un día de caída».
5. **Qué falta:** repetir la medida con una semana de real (09-01, en el calendario) y con el espejo bien contado, para comparar si el real
   llena peor que el papel.

**Decisión:** no se quita ninguna moneda ni hora por ahora. La salida temprana por el primer minuto queda descartada con estos datos (mataría
más ganadoras que perdedoras); se vuelve a mirar el 09-01.

## 232. ¿Compensa cortar pronto las entradas que van mal? (usuario, 02-01-2027, tras §231) — cola del VPS, `seleccion-real-3` y `seleccion-papel-1`

El usuario: «16 de 99 … sería calculable». Regla medida: «si a H segundos de entrar, cerrar a mercado daría THR pb o peor, cerrar a
mercado» (con el precio de salida de verdad, bid o ask, y la comisión de mercado). Se compara con lo que pasó: las cerradas, su resultado; las
abiertas, lo que darían cerradas ahora. Solo cuentan las que seguían abiertas a los H segundos. Neto = lo que se ahorra en las malas menos lo
que se pierde en las ganadoras cortadas.

| Neto por regla (60 s) | −15 pb | −25 pb | −40 pb | −60 pb | −80 pb |
|---|---|---|---|---|---|
| Real (112 entradas, desde 01-01 12:29) | +1,36 $ | **+2,47 $** | −0,62 $ | +0,40 $ | −1,53 $ |
| Espejo (210, desde 29-12) | +0,89 $ | +1,97 $ | −1,00 $ | −0,58 $ | +0,12 $ |
| v16_xp (263, desde 29-12) | +0,46 $ | −0,82 $ | −0,98 $ | −2,13 $ | −1,62 $ |
| xp6 (127) | −0,58 $ | −0,02 $ | −0,59 $ | +0,00 $ | +0,31 $ |
| v23_xp (54) | −1,56 $ | −1,62 $ | −1,04 $ | −0,71 $ | −0,71 $ |

A los 10 s cortar sale peor casi siempre (muchas ganadoras van un poco en contra nada más entrar y luego vuelven). A los 300 s, mezclado.
Con −25 pb a 60 s, en el real se cortan 21 ganadoras (−3,41 $) y 5 malas (+5,88 $).

**Las cinco preguntas.**
1. **¿Gana, empata o pierde?** **EMPATE.** En el real y el espejo sale a favor; en las otras tres micros de papel, en contra. Y el neto salta de
   signo de un umbral al siguiente (−25 pb +2,47 $, −40 pb −0,62 $): es ruido alrededor de cero.
2. **¿Sentido común?** Sí: la ganancia depende de 5-7 entradas malas, casi todas del mismo día de caída de BTC.
3. **¿Cuántos casos?** 5-8 entradas malas por estrategia: pocas. Y las cinco estrategias operan las mismas monedas a la vez: no son cinco
   pruebas independientes.
4. **Escéptico:** «el −25 pb se eligió por ser el mejor en el real; las abiertas aún pueden volver (la v16 aguanta hasta 7 días)».
5. **¿Qué haría falta?** Días nuevos. Por la regla de los empates, a papel: `market_maker_v16_xp_corte` (60 s, −25 pb, mirando una sola vez),
   juzgada desde el 02-01 con las otras gemelas (vistazo el 16-01, revisión el 01-02).

**Sobre la selección adversa a 10 s (−4 pb):** cortar a los 10 s no la arregla (sale negativo en casi todo). Si tiene arreglo, está en la
entrada: mirar qué había en el libro y en las operaciones justo antes de cada llenado (ROADMAP, «Arreglar cómo entra la micro», punto b).

## 233. ¿Se ve venir la mala entrada de la micro antes de entrar? (usuario, 02-01-2027: «Mirar el libro antes») — cola `entrada-libro-1`

Regla fijada antes de mirar (idea `mm-entrada-libro`): 16 variables del libro y de las operaciones de antes de cada entrada, calculadas con
`features.py` (el único código de variables) y con el signo de la posición, frente a m60 (movimiento del precio medio a 60 s, pb). Pasa una
variable si |t| ≥ 3 con todas, mismo signo y |t| ≥ 1,5 en cada mitad en el tiempo, el quinto peor ≥ 10 pb peor que el resto y ≥ 100 entradas.
Entradas de las 9 micros de X-Perps (real y papel) del 29-12 al 02-01: 783, **418 únicas** (misma moneda, lado y 10 s = una).

| Variable | ρ con m60 | t | t 1.ª mitad | t 2.ª mitad | m60 quinto peor | m60 resto | ¿Pasa? |
|---|---|---|---|---|---|---|---|
| imb_l1 (desequilibrio del 1.er nivel) | +0,179 | +3,70 | +3,15 | +2,16 | −16,3 | −0,3 | **SÍ** |
| imb_l5 (5 niveles) | +0,179 | +3,71 | +2,61 | +2,67 | −12,4 | −1,3 | **SÍ** |
| imb_l5_60 | +0,126 | +2,60 | +3,05 | +0,59 | −7,7 | −2,5 | no |
| ofi_10 | +0,090 | +1,85 | +2,87 | −0,39 | −13,9 | −0,9 | no |
| spread, ret_60, ret_300, vol_60, vol_300, jump_300, ofi_60 | \|t\| < 1,3 | | | | | | no |
| flow_10, flow_60, rush_10, vsurge_60, liq_against_300 | **vacías** | | | | | | — |

**Qué quiere decir:** el quinto peor es imb_l1 ≤ −0,945, el primer nivel de nuestro lado casi vacío (al comprar, casi nadie más compra a ese
precio y hay mucha venta enfrente). Entonces nos llenan justo antes de que el precio pase a través: es la selección adversa de libro
(Cont, Kukanov y Stoikov 2014; Gould y Bonart 2016, «queue imbalance»). Se ve todos los días (30-12, 31-12, 01-01 y 02-01) y dentro de cada
moneda (BICO −9,8 frente a −1,5 pb; TRIA −38,2 frente a +3,5; LIT −20,1 frente a +3,1; ACU −19,0 frente a −7,5); no en VVV ni en XPL.

**En dinero, poco:** en ese quinto (84 entradas) las cerradas ganaron +0,49 $ (78 de 80 ganadoras: la micro sale después con su orden) y las 4
abiertas valen −1,48 $: quitarlas habría ahorrado ~1 $ entre todas las micros. **Las pérdidas grandes no están ahí:** las 17 abiertas del resto
valen −14,00 $. Esas vienen de lo que hace el mercado después (BTC), no de cómo se entra: es lo que prueban `_btc` y `_propio`.

**Fallo de datos encontrado:** flujo, prisas y liquidaciones salieron vacías porque la grabadora guardaba el libro de las X-Perps, pero no sus
operaciones. Arreglado (`MarketRecorder.add_extra`, registry 02-01-2027 10:45); se repite con ellas el 16-01.

**Las cinco preguntas.**
1. **¿Gana, empata o pierde?** Pasa la regla como señal (ver venir la entrada mala a 60 s). En dinero, **empate** pequeño a favor (~1 $).
2. **¿Sentido común?** Sí, y es de lo más sabido del creador de mercado: si tu lado del libro está vacío, te llenan los que saben.
3. **¿Cuántos casos?** 418 entradas únicas y 84 en el quinto peor; pero las 9 estrategias operan las mismas 7 monedas en los mismos 4 días,
   y los sucesos no son del todo independientes.
4. **Escéptico:** «el umbral −0,945 sale de estos datos; y en papel el libro no tiene nuestra orden, y en el real sí (mediana del real 0,0,
   papel −0,28): quitar la orden puede ser también quitar lo que llena el nivel». Respuesta: solo cuentan los días nuevos; real y papel tienen
   casi la misma fracción en el quinto peor (18 % y 21 %).
5. **¿Qué haría falta?** Días nuevos con la gemela `market_maker_v16_xp_libro` (no pone la compra si imb_l1 ≤ −0,945 ni la venta si ≥ +0,945);
   vistazo el 16-01 (con las variables de flujo, grabadas desde hoy) y revisión el 01-02. Diferencia papel/real: el real quita la orden con ~0,1 s
   de retraso (apuntado en `docs/papel_vs_real.md`).

## 234. Comisión cero con los cuatro tramos (jj, sep, on, dic) — cola `comision-sep-1` (02-01-2027) y §229

Completa §229 con agosto-septiembre (`comision-sep-1`, terminó el 02-01 a las 09:19). Mismo simulador y reglas que §229.
Tramos en orden: 1 = junio-julio (contenedor, `research/datos/comision_jj`), 2 = agosto-septiembre, 3 = octubre-noviembre, 4 = diciembre.

| | Tramo 1 jj | Tramo 2 sep | Tramo 3 on | Tramo 4 dic | Total | Veredicto |
|---|---|---|---|---|---|---|
| Base (0,02/0,05 %) | −5,92 | +16,45 | +21,12 | +0,04 | +31,69 $ | — |
| **Cero** frente a base | +3,84 | +4,50 | +4,56 | +2,35 | **+15,25 $** | **GANA** (4 de 4 tramos, 16 de 16 fases; t por tramos +7,43; día a día +6,30) |
| Lighter frente a base | −5,59 | +4,70 | +2,44 | −0,05 | +1,50 $ | EMPATA en contra de la fiabilidad (peor día −6,99 frente a −2,59; caída −8,63 frente a −5,12) |
| Lighter8 frente a lighter | +7,35 | +14,41 | +12,96 | −15,10 | +19,61 $ | EMPATA (t por tramos +0,72; diciembre pierde −15,10) |

Salida del verificador (`research/verificar.py`, cuatro tramos):
```
base → cero: 1. +15.25 $; gana en 4 de 4 tramos y 16 de 16 fases · 2. ±1.03 $, t por tramos +7.43 · 3. sin UP +13.80 $ · 4. sin el 05-11
  +14.54 $ · 5. 67 solo en BASE (1 con pérdida), 140 solo en VARIANTE (0 con pérdida) · 6. t 3.30 → 3.89, caída −5.12 → −4.14 ·
  7. 199 días, t +6.30 → VEREDICTO: GANA · Escéptico: la diferencia viene de 1 operación con pérdida (los golpes): muy pocas para fiarse.
base → lighter: +1.50 $; 2 de 4 tramos, 11 de 16 fases; t por tramos +0.17; día a día +0.45; peor día −2.59 → −6.99; caída −5.12 → −8.63
  → VEREDICTO: EMPATA (en contra de la fiabilidad) · A papel: no por sí solo.
lighter → lighter8: +19.61 $; 3 de 4 tramos, 12 de 16 fases; t por tramos +0.72; día a día +1.48; caída −8.63 → −10.12 → EMPATA.
```

**Las cinco preguntas.**
1. **¿Gana, empata o pierde?** Cero **gana** en los cuatro tramos, con más diferencia que el ruido entre tramos (±1,03 $). Lighter, empate en contra
   de la fiabilidad; lighter8, empate.
2. **¿Sentido común?** Sí: pagar menos comisión sale mejor y opera más (140 operaciones nuevas, ninguna con pérdida). El escéptico del verificador
   («viene de 1 operación con pérdida») no aplica aquí: la ventaja no viene de evitar golpes, viene de cobrar 0,02 % menos en cada operación.
3. **¿Cuántos casos?** 199 días y miles de operaciones: de sobra.
4. **Escéptico:** «nadie te da cero comisión». Cierto: es el techo de lo que vale bajar la comisión de creador de mercado (~3,8 $ al mes por cada
   100 $ con los cuatro tramos, +15,25 $ en ~4 meses). Sirve para decidir cuánto esfuerzo merece conseguir una comisión más baja.
5. **¿Qué haría falta?** La tarea ya apuntada: leer en la documentación de OKX Europe los niveles de comisión y el programa de creador de mercado
   (ROADMAP, «Bajar la comisión de creador de mercado en OKX»). Lighter no vale por sí solo (más caídas); lighter8 sigue solo como dato.

## 235. Oportunidades cuando cae BTC, paso 1 (usuario, 02-01-2027: «mirar más pronto que tarde») — `research/btc_caida.py`

Regla y precisiones fijadas antes de bajar los datos (idea `btc-caida-oportunidades`). Datos: velas de 1 h de los **947 perpetuos USDT de
Binance, también los retirados** (archivos públicos, 2020 → 2026; 934 con historia suficiente). Sucesos: 307 horas de BTC ≤ −2 % (caída
media −2,87 %) y 109 días ≤ −5 %, con 24 h entre sucesos. Una moneda cuenta si tiene beta de 720 h y ≥ 1 M$ de volumen en las 24 h previas.

Monedas con historia: 934 (de los perpetuos USDT de Binance, también retirados). Velas de 1 h, 2020 → 2026.


## Sucesos: hora de BTC ≤ −2 % (307 con monedas suficientes)

### Idea (1): ¿el tercio que más cayó de más vuelve frente a BTC? (tercio − resto, %; t entre sucesos)

| Periodo | Sucesos | Monedas por suceso | a 1 h | a 4 h | a 24 h | a 72 h | ¿Pasa a 24 h? |
|---|---|---|---|---|---|---|---|
| P1 2020-2021 | 140 | 79 | +0.29 (t +5.9, n 140) | +0.41 (t +5.0, n 140) | +0.84 (t +4.7, n 140) | +0.80 (t +2.9, n 140) | no |
| P2 2022-2023 | 84 | 140 | +0.08 (t +3.0, n 84) | +0.10 (t +1.8, n 84) | +0.09 (t +0.7, n 84) | +0.12 (t +0.6, n 84) | no |
| P3 2024-2026 | 83 | 344 | -0.04 (t -0.6, n 83) | -0.10 (t -1.1, n 83) | -0.09 (t -0.7, n 82) | +0.00 (t +0.0, n 82) | no |

**Idea (1), hora de BTC ≤ −2 %: no pasa** (0 de 3 periodos).

### Idea (2): ¿BTC sigue cayendo o rebota? (rentabilidad de BTC desde el cierre del suceso, %)

| Periodo | Sucesos | a 1 h | a 4 h | a 24 h | a 72 h | A 24 h |
|---|---|---|---|---|---|---|
| P1 2020-2021 | 140 | +0.19 (t +1.3) | +0.25 (t +1.1) | +0.12 (t +0.2) | +0.80 (t +1.1) | nada claro |
| P2 2022-2023 | 84 | -0.07 (t -0.6) | -0.29 (t -1.5) | +0.07 (t +0.2) | -0.49 (t -0.7) | nada claro |
| P3 2024-2026 | 83 | -0.03 (t -0.2) | -0.42 (t -2.0) | -0.08 (t -0.2) | +0.12 (t +0.2) | nada claro |

**Idea (2), hora de BTC ≤ −2 %: nada claro** (sigue en 0, rebota en 0 de 3 periodos).


## Sucesos: día de BTC ≤ −5 % (109 con monedas suficientes)

### Idea (1): ¿el tercio que más cayó de más vuelve frente a BTC? (tercio − resto, %; t entre sucesos)

| Periodo | Sucesos | Monedas por suceso | a 1 h | a 4 h | a 24 h | a 72 h | ¿Pasa a 24 h? |
|---|---|---|---|---|---|---|---|
| P1 2020-2021 | 52 | 96 | -0.09 (t -1.4, n 52) | +0.00 (t +0.0, n 52) | -0.54 (t -1.9, n 52) | -0.69 (t -1.7, n 52) | no |
| P2 2022-2023 | 30 | 138 | +0.08 (t +0.9, n 30) | -0.23 (t -1.4, n 30) | -0.14 (t -0.4, n 30) | +0.14 (t +0.3, n 30) | no |
| P3 2024-2026 | 27 | 356 | +0.12 (t +1.6, n 27) | +0.45 (t +2.4, n 27) | +0.21 (t +0.6, n 27) | +0.82 (t +1.4, n 27) | no |

**Idea (1), día de BTC ≤ −5 %: no pasa** (0 de 3 periodos).

### Idea (2): ¿BTC sigue cayendo o rebota? (rentabilidad de BTC desde el cierre del suceso, %)

| Periodo | Sucesos | a 1 h | a 4 h | a 24 h | a 72 h | A 24 h |
|---|---|---|---|---|---|---|
| P1 2020-2021 | 52 | +0.18 (t +0.9) | +0.84 (t +2.6) | +1.44 (t +2.1) | +2.29 (t +2.3) | rebota |
| P2 2022-2023 | 30 | +0.03 (t +0.1) | -0.29 (t -1.1) | -0.03 (t -0.0) | +0.06 (t +0.1) | nada claro |
| P3 2024-2026 | 27 | +0.18 (t +0.8) | -0.05 (t -0.2) | +0.29 (t +0.3) | +0.31 (t +0.2) | nada claro |

**Idea (2), día de BTC ≤ −5 %: nada claro** (sigue en 0, rebota en 1 de 3 periodos).


**Comprobación:** en 2020-2021 aguanta sin los 5 mejores sucesos (+0,66 %, t +4,0; mediana +0,73 %, gana en el 63 % de los sucesos). En
2022-2023 y 2024-2026, sin los 5 mejores, −0,04 % y −0,22 %. A 1 h: +0,29 % (gana el 73 %), +0,08 % (72 %) y −0,04 % (54 %).

**Las cinco preguntas.**
1. **¿Gana, empata o pierde?** **No pasa** ninguna de las dos ideas (0 de 3 periodos). Revelación: el rebote de las que caen de más **existió en
   2020-2021 y se ha apagado** (+0,84 → +0,09 → −0,09 % a 24 h), con tres o cuatro veces más monedas por suceso cada periodo.
2. **¿Sentido común?** Sí: es lo que hace un mercado que madura; con más bots de arbitraje, el exceso de caída se corrige antes de una hora.
   Cazar mechas es la versión rápida de esto (compra en el minuto de la mecha) y sí gana en papel.
3. **¿Cuántos casos?** 307 y 109 sucesos, 82-140 por periodo: suficientes.
4. **Escéptico:** «son velas de 1 h: lo que se corrige en minutos no se ve». Cierto, y es la salida de abajo.
5. **¿Qué haría falta?** Ver lo mismo en minutos (1 min), que es el terreno de cazar mechas.

**Para la micro real:** tras una hora de BTC ≤ −2 %, **BTC no sigue cayendo de media** (24 h: +0,12, +0,07 y −0,08 %, nada claro). Pausar las
compras *después* de la caída no tiene apoyo aquí; el daño del 01-01 vino de tener compras abiertas *antes* de la caída (§228). Lo prueba igual
la gemela `_btc` (ya en papel) y lo mide el paso 2 de `mm-exposicion-btc` (05-01).

**Antes de descartar (las cuatro preguntas de CLAUDE.md).**
1. **¿Otra estrategia?** Sí: el rebote rápido (minutos) es cazar mechas, que sigue en papel y en real; y «comprar lo que cae de más» con velas de
   1 min en las 24 monedas de cazar mechas (tarea nueva).
2. **¿Dato o señal?** La caída de BTC sirve como aviso para la micro (exposición, §228), no como señal de dirección.
3. **¿Poco en euros o de verdad?** De verdad: en 2024-2026 es cero o negativo.
4. **¿Cambia con el tiempo?** Volvió a aparecer a 4 h en los días ≤ −5 % de 2024-2026 (+0,45 %, t +2,4; solo 27 sucesos): volver a mirarlo con
   más sucesos en 2027. Las ideas (3) funding tras liquidaciones, (4) spreads y (5) prima de Coinbase siguen sin probar (faltan datos).

## 236. Caídas de BTC en minutos: ¿rebotan las que caen de más? (idea `btc-caida-minutos`, usuario 02-01-2027: «Mirarlo en minutos», «hazlo de 2024 hacia adelante») — `research/btc_caida_minutos.py`

**Por qué:** §235 dijo que, con velas de 1 h, el rebote de las monedas que caen más de lo que les toca por BTC se apagó tras 2021. Si
existe hoy, sería en minutos, que es donde trabaja cazar mechas.

**Cómo (regla fijada antes de mirar, en ideas.json):** velas de 1 min de los perpetuos de Binance, 2024-01 → 2026-12 (solo como datos).
Suceso: BTC cae ≥ 1,5 % en 15 min (primer minuto; luego 6 h sin sucesos): **227 sucesos**. Para cada una de las 19 monedas de cazar mechas:
beta de 720 h (velas de 1 h de §235, solo horas anteriores) y exceso = su caída − beta × la de BTC. Entrada a la apertura del minuto
siguiente; costes 0,09 %. A) las que caen de más (exceso ≤ −1 %) frente al resto; B) comprar todas; C) BTC. Veredicto a 60 min, con t ≥ 2 en
el conjunto y las dos mitades (M1 2024-01 → 2025-06, M2 2025-07 → 2026-12) del mismo signo.

```
Sucesos de BTC (≥ 1,5 % en 15 min, 6 h entre sucesos), 2024-2026: 227; con monedas: 227; filas moneda-suceso: 4304

== 19 monedas ==
 15 min · A (caen de más − resto): todo +0.39 % (t +2.96, 84 sucesos) · M1 +0.45 % (t +2.60, 45 sucesos) · M2 +0.31 % (t +1.56, 39 sucesos)
 15 min · B (comprar todas, neto):  todo -0.03 % (t -0.27, 227 sucesos) · M1 -0.05 % (t -0.27, 131 sucesos) · M2 -0.01 % (t -0.08, 96 sucesos)
 60 min · A (caen de más − resto): todo +0.60 % (t +2.15, 84 sucesos) · M1 +0.51 % (t +1.90, 45 sucesos) · M2 +0.69 % (t +1.35, 39 sucesos)
 60 min · B (comprar todas, neto):  todo -0.13 % (t -0.87, 227 sucesos) · M1 -0.01 % (t -0.06, 131 sucesos) · M2 -0.30 % (t -1.24, 96 sucesos)
   veredicto a 60 min: A: PASA · B: NO PASA
240 min · A (caen de más − resto): todo +0.80 % (t +2.74, 84 sucesos) · M1 +0.78 % (t +2.07, 45 sucesos) · M2 +0.83 % (t +1.79, 39 sucesos)
240 min · B (comprar todas, neto):  todo +0.03 % (t +0.14, 227 sucesos) · M1 +0.37 % (t +1.41, 131 sucesos) · M2 -0.43 % (t -1.32, 96 sucesos)
   filas que caen de más (e ≤ −1 %): 401 de 4304

== 10 de X-Perps ==
 15 min · A (caen de más − resto): todo +0.27 % (t +2.22, 61 sucesos) · M1 +0.41 % (t +2.62, 34 sucesos) · M2 +0.10 % (t +0.51, 27 sucesos)
 15 min · B (comprar todas, neto):  todo -0.04 % (t -0.35, 227 sucesos) · M1 -0.08 % (t -0.44, 131 sucesos) · M2 +0.01 % (t +0.05, 96 sucesos)
 60 min · A (caen de más − resto): todo +0.41 % (t +1.13, 61 sucesos) · M1 +0.35 % (t +0.99, 34 sucesos) · M2 +0.48 % (t +0.69, 27 sucesos)
 60 min · B (comprar todas, neto):  todo -0.13 % (t -0.88, 227 sucesos) · M1 -0.05 % (t -0.26, 131 sucesos) · M2 -0.24 % (t -1.05, 96 sucesos)
   veredicto a 60 min: A: NO PASA · B: NO PASA
240 min · A (caen de más − resto): todo +0.69 % (t +1.65, 61 sucesos) · M1 +0.73 % (t +1.34, 34 sucesos) · M2 +0.64 % (t +0.97, 27 sucesos)
240 min · B (comprar todas, neto):  todo +0.03 % (t +0.15, 227 sucesos) · M1 +0.35 % (t +1.33, 131 sucesos) · M2 -0.40 % (t -1.22, 96 sucesos)
   filas que caen de más (e ≤ −1 %): 207 de 2270

== BTC tras el suceso ==
 15 min · C (BTC): todo +0.05 % (t +0.76, 227 sucesos) · M1 +0.05 % (t +0.66, 131 sucesos) · M2 +0.03 % (t +0.38, 96 sucesos)
 60 min · C (BTC): todo -0.04 % (t -0.45, 227 sucesos) · M1 +0.06 % (t +0.47, 131 sucesos) · M2 -0.17 % (t -1.53, 96 sucesos)
240 min · C (BTC): todo -0.04 % (t -0.32, 227 sucesos) · M1 +0.17 % (t +1.03, 131 sucesos) · M2 -0.34 % (t -1.54, 96 sucesos)
   veredicto a 60 min: C: NO PASA
```

**Lo que dice el escéptico** (mismo guion, sobre `filas.json`):

| 19 monedas | 15 min | 60 min | 240 min |
|---|---|---|---|
| A, sin los 5 mejores sucesos | +0,16 % (t 1,8) | **+0,19 % (t 1,3)** | +0,36 % (t 1,7) |
| A, mediana por suceso | +0,20 % | +0,19 % | +0,43 % |
| Comprar **solo** las que caen de más, neto de costes | +0,33 % (t 1,5) | **+0,25 % (t 0,85)**; M1 +0,42, M2 +0,05 | +0,77 % (t 1,8); M1 +1,35, M2 +0,11 |
| Lo mismo sin los 5 mejores sucesos | +0,07 % | **−0,07 %** | +0,35 % |
| Sucesos en que gana | 60 % | 54 % | 64 % |

Con las 10 de X-Perps, A a 60 min: +0,41 % (t 1,1), y sin los 5 mejores −0,06 %. Ninguna moneda sola lo hace todo (todas menos TRX van a
favor), pero quitando AVAX, AAVE o TRX baja de t 2. Las que caen de más cayeron de media un −5,4 % en 15 min, −3,1 % más de lo que les tocaba.

**Veredicto:** A **PASA la regla** a 60 min (+0,60 %, t 2,15, las dos mitades a favor); B (comprar todas) y C (vender BTC) **NO PASAN**.
Pero las cinco preguntas lo rebajan:
1. **¿Gana, empata o pierde?** Como diferencia frente a las demás, gana. Como operación (comprarlas de verdad), **EMPATE**: +0,25 % neto a
   60 min con t 0,85, y la segunda mitad casi en cero (+0,05 %).
2. **¿Sentido común?** Sí: es lo que dice `docs/direccion_aparcadas.md`. La parte de la caída que es solo de la moneda vuelve; la que va con
   el mercado, no. También cuadra con §235 en horas, porque aquí el rebote se ve en minutos y en 4 h.
3. **¿Cuántos casos?** 84 sucesos con alguna moneda que cae de más (401 filas). Es suficiente para medir, pero la media depende de unos
   pocos sucesos grandes: sin los 5 mejores, A baja a +0,19 %.
4. **El escéptico:** «Es una diferencia relativa. Comprar solo las que caen de más no gana tras costes en 2025-2026, y en una caída fuerte
   la horquilla de las pequeñas es mayor que el 0,09 % supuesto.»
5. **¿Qué haría falta?** Probarlo en vivo con la horquilla real: en papel, en las monedas que tenga cada mercado. Y usarlo donde ya
   estamos: **la micro** (la gemela `_propio`, «aguantar solo lo propio», hace justo esto con sus compras aparcadas) y **cazar mechas**
   (cuando BTC cae, comprar antes la que cae de más).

**Salidas:** (a) en papel como estrategia nueva, si el usuario quiere (los empates van a papel): tras una caída de BTC de ≥ 1,5 % en
15 min, comprar las que caen ≥ 1 % más que su beta y vender a 60 o 240 min; (b) dato a favor de la gemela `_propio` de la micro (revisión
con las gemelas, 16-01 y 01-02); (c) repetir en 2027 con los sucesos nuevos.
