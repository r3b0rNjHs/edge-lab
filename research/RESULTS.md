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

## 5. Otras ideas revisadas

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
