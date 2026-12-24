# mm-v13-ampliar: agosto y septiembre de 2026, universo completo de OKX

**Veredicto: no pasa ninguna política, y la v13 (A0) NO queda confirmada en este tercer periodo.**

- A0 (la v13) gana +0,046 % por operación en agosto y −0,001 % en septiembre. Con comisiones ×1,5 da +0,025 % y −0,021 %. La t diaria es −0,92 y la cuenta acaba en −5 $ por fase.
- A1-A4 (bajar el volumen mínimo a 2 o 1 M$, o la base del spread a 8 pb) operan entre 4 y 20 veces más, pero son negativas en los dos meses y pierden más dinero que A0.
- Por la regla, nada se propone en papel. La v13 no se toca: la regla no dice qué hacer si A0 falla, así que esa decisión es del coordinador.

## Cómo se hizo (regla de ideas.json, sin cambios)

- **Simulador**: research/mm_replay, llenado 'tick' con las operaciones y el libro L2 de 400 niveles de OKX.
  - Salida de la v10, comisiones 0,02 / 0,05 %.
  - Días encadenados: posiciones, pausas y cuenta pasan de un día al siguiente.
  - Cuenta de 100 $, size_by_active, sin freno general (kill 1,0).
  - 4 fases del escáner (segundo 0, 15, 30 y 45), promediadas.
  - Corrección del tick por moneda y día: el tick inferido del libro se acepta si todos los precios del día son múltiplos de él; si no, se usa el de hoy. Se corrigió en 2772 moneda-días; como en octubre, los ticks eran a menudo 10 veces mayores que hoy.
- **Universo sin información posterior**:
  - Listado de la API de descargas de OKX, `GET https://www.okx.com/priapi/v5/broker/public/trade-data/instruments?instType=SWAP`: 769 familias, que incluyen 140 ya retiradas hoy.
  - De ahí salen las 698 familias `*-USDT`; quitando BTC y ETH quedan 696 perpetuos.
  - «Activo ese día» = OKX publica la vela de 1 min de ese día. Fueron 419-477 perpetuos por día (484 en el periodo).
  - Las retiradas sin especificación actual tienen el tamaño de contrato sacado de las velas (vol_ccy / vol) y el tick del libro o de las operaciones. Hubo 4 retiradas con datos (ICX, PNUT, RVN, SOPH) y ninguna llegó a operar.
  - En todas las monedas el tamaño de contrato de las velas coincide con el de hoy.
- **Escáner dentro del simulador**: volumen de 24 h con las velas de 1 min sin mirar al futuro, cada 60 s; spread interior ≥ min_inner_bp; las 3 primeras por volumen.
- **Prefiltro** (solo para no descargar lo imposible; es un superconjunto de lo que cualquiera de las 5 políticas puede elegir):
  - Moneda-día con volumen de 24 h ≥ 1 M$ en algún minuto, más el día siguiente de cada una para cerrar posiciones.
  - Resultado: 16 567 moneda-días de 419 monedas, 502 GB de libro L2 procesados.
  - De esos, 10 309 llegaron alguna vez a spread interior ≥ 8 pb y se guardaron enteros. El resto, solo las primeras 4,5 h, que es lo que hace falta para gestionar una posición que cruce la medianoche.
  - No faltó ningún archivo: falta-libro = 0, y solo 2 moneda-días tenían un único archivo de operaciones.
- **Políticas**:
  - A0 = 12 pb + 2·σ60s, volumen ≥ 5 M$ (la v13).
  - A1 = A0 con volumen ≥ 2 M$.
  - A2 = A0 con volumen ≥ 1 M$.
  - A3 = base 8 pb + 2·σ60s (min_inner_bp = vol_base_bp = 8), volumen ≥ 5 M$.
  - A4 = A3 con volumen ≥ 1 M$.

## Resultado

| política | ops/fase ago | ops/fase sep | neto ago | neto sep | ×1,5 ago | ×1,5 sep | sustos | $ ago | $ sep | t diaria (días) | PASA |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A0 | 348 | 567 | +0.046 % | -0.001 % | +0.025 % | -0.021 % | +1.722 % | +3.13 | -8.20 | -0.92 (56) | no |
| A1 | 1790 | 1892 | -0.005 % | -0.011 % | -0.025 % | -0.031 % | +2.247 % | +3.01 | -15.48 | -1.43 (61) | no |
| A2 | 4304 | 4466 | -0.020 % | -0.021 % | -0.041 % | -0.042 % | +2.554 % | -14.54 | -12.36 | -1.83 (61) | no |
| A3 | 1061 | 2014 | -0.034 % | -0.015 % | -0.054 % | -0.035 % | +1.845 % | -10.71 | -8.80 | -2.36 (61) | no |
| A4 | 8272 | 9771 | -0.029 % | -0.042 % | -0.049 % | -0.062 % | +2.178 % | -28.47 | -27.41 | -7.72 (61) | no |

Criterios:

- A0: 1_ago_y_sep>0 ✘ · 2_x1.5>0 ✘ · 3_t>=2.6 ✘ · 4_>=300_2meses ✔
- A1: 1_ago_y_sep>0 ✘ · 2_x1.5>0 ✘ · 3_t>=2.6 ✘ · 4_>=300_2meses ✔ · 5_$>A0_ago_y_sep ✘
- A2: 1_ago_y_sep>0 ✘ · 2_x1.5>0 ✘ · 3_t>=2.6 ✘ · 4_>=300_2meses ✔ · 5_$>A0_ago_y_sep ✘
- A3: 1_ago_y_sep>0 ✘ · 2_x1.5>0 ✘ · 3_t>=2.6 ✘ · 4_>=300_2meses ✔ · 5_$>A0_ago_y_sep ✘
- A4: 1_ago_y_sep>0 ✘ · 2_x1.5>0 ✘ · 3_t>=2.6 ✘ · 4_>=300_2meses ✔ · 5_$>A0_ago_y_sep ✘

Sin la moneda que más opera (filtrando sus operaciones, sin volver a simular):

| política | moneda quitada | ops/fase ago | ops/fase sep | neto ago | neto sep | ×1,5 ago | ×1,5 sep | $ ago | $ sep | t diaria | criterios |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A0 | UP-USDT-SWAP | 286 | 364 | +0.042 % | +0.017 % | +0.021 % | -0.003 % | +0.80 | -4.75 | -0.77 | ✔✘✘✔ |
| A1 | UP-USDT-SWAP | 1506 | 1161 | -0.007 % | -0.013 % | -0.028 % | -0.034 % | -2.40 | -8.60 | -1.03 | ✘✘✘✔✘ |
| A2 | UP-USDT-SWAP | 3903 | 3500 | -0.021 % | -0.021 % | -0.042 % | -0.042 % | -14.79 | -5.17 | -1.94 | ✘✘✘✔✘ |
| A3 | UP-USDT-SWAP | 976 | 1546 | -0.044 % | -0.016 % | -0.064 % | -0.037 % | -13.43 | -8.47 | -2.04 | ✘✘✘✔✘ |
| A4 | UP-USDT-SWAP | 7632 | 7970 | -0.031 % | -0.048 % | -0.051 % | -0.068 % | -28.22 | -23.45 | -7.83 | ✘✘✘✔✘ |

- Los neto son el neto medio por operación con las 4 fases juntas.
- ops/fase y $ son la media por fase; $ es en una cuenta de 100 $.
- La t diaria es de la media diaria, contando solo los días con operaciones.
- Sustos = operaciones con pérdida > 2 %.
- «Sin la moneda que más opera» se calcula quitando sus operaciones del resultado, sin volver a simular.

Por fase del escáner (cuenta final, ops y neto por mes):

| política | fase | ops ago | neto ago | ops sep | neto sep | cuenta final |
|---|---|---|---|---|---|---|
| A0 | 0 s | 360 | +0.034 % | 577 | +0.048 % | 112.47 |
| A0 | 15 s | 337 | +0.052 % | 558 | -0.029 % | 82.19 |
| A0 | 30 s | 378 | +0.058 % | 570 | -0.029 % | 90.77 |
| A0 | 45 s | 317 | +0.037 % | 562 | +0.007 % | 94.33 |
| A1 | 0 s | 1817 | -0.013 % | 1891 | -0.025 % | 75.81 |
| A1 | 15 s | 1739 | +0.000 % | 1880 | -0.005 % | 88.11 |
| A1 | 30 s | 1804 | -0.010 % | 1945 | +0.004 % | 85.53 |
| A1 | 45 s | 1801 | +0.004 % | 1853 | -0.018 % | 100.68 |
| A2 | 0 s | 4299 | -0.024 % | 4415 | -0.036 % | 57.98 |
| A2 | 15 s | 4237 | -0.006 % | 4403 | -0.026 % | 83.93 |
| A2 | 30 s | 4356 | -0.029 % | 4639 | -0.006 % | 78.68 |
| A2 | 45 s | 4322 | -0.020 % | 4409 | -0.019 % | 71.79 |
| A3 | 0 s | 1082 | -0.046 % | 2039 | -0.013 % | 89.25 |
| A3 | 15 s | 1093 | -0.003 % | 1993 | -0.015 % | 86.29 |
| A3 | 30 s | 1041 | -0.030 % | 2024 | -0.014 % | 68.68 |
| A3 | 45 s | 1029 | -0.057 % | 2001 | -0.017 % | 77.75 |
| A4 | 0 s | 8255 | -0.031 % | 9884 | -0.046 % | 46.26 |
| A4 | 15 s | 8369 | -0.027 % | 9814 | -0.041 % | 42.96 |
| A4 | 30 s | 8292 | -0.030 % | 9683 | -0.040 % | 43.44 |
| A4 | 45 s | 8171 | -0.027 % | 9703 | -0.041 % | 42.95 |

Top 10 monedas de A0 (por número de operaciones; media de las 4 fases):

| moneda | ops/fase | neto medio | $ por fase | sustos |
|---|---|---|---|---|
| UP-USDT-SWAP | 264.8 | -0.010 % | -1.12 | 2.0 % |
| BSP-USDT-SWAP | 132.5 | +0.029 % | -3.11 | 1.5 % |
| MRNA-USDT-SWAP | 68.0 | +0.073 % | +1.06 | 0.0 % |
| XIAOMI-USDT-SWAP | 60.8 | +0.190 % | +4.37 | 0.0 % |
| OL-USDT-SWAP | 58.0 | -0.088 % | -1.61 | 3.9 % |
| OPG-USDT-SWAP | 49.0 | +0.026 % | -1.35 | 2.0 % |
| KII-USDT-SWAP | 46.8 | +0.016 % | -0.73 | 2.1 % |
| OFC-USDT-SWAP | 26.2 | +0.120 % | +0.42 | 0.0 % |
| PROS-USDT-SWAP | 21.8 | -0.189 % | -2.14 | 4.6 % |
| RLS-USDT-SWAP | 21.0 | +0.070 % | +0.20 | 1.2 % |

(77 monedas operadas en total)

Top 10 monedas de A1 (por número de operaciones; media de las 4 fases):

| moneda | ops/fase | neto medio | $ por fase | sustos |
|---|---|---|---|---|
| UP-USDT-SWAP | 1014.8 | -0.003 % | -1.46 | 2.1 % |
| OL-USDT-SWAP | 335.5 | -0.063 % | -1.45 | 3.3 % |
| BSP-USDT-SWAP | 211.8 | +0.029 % | +1.79 | 1.5 % |
| OFC-USDT-SWAP | 181.8 | +0.059 % | +1.08 | 1.1 % |
| KIOXIA-USDT-SWAP | 156.8 | -0.145 % | -2.29 | 6.9 % |
| BB-USDT-SWAP | 131.8 | +0.085 % | +2.81 | 0.2 % |
| RLS-USDT-SWAP | 127.5 | -0.003 % | -0.06 | 2.0 % |
| MRNA-USDT-SWAP | 122.5 | +0.045 % | +1.03 | 0.2 % |
| KII-USDT-SWAP | 103.5 | +0.069 % | +1.12 | 1.0 % |
| OPG-USDT-SWAP | 89.0 | +0.077 % | +0.57 | 0.6 % |

(131 monedas operadas en total)

Top 10 monedas de A2 (por número de operaciones; media de las 4 fases):

| moneda | ops/fase | neto medio | $ por fase | sustos |
|---|---|---|---|---|
| UP-USDT-SWAP | 1367.5 | -0.017 % | -6.94 | 2.2 % |
| OL-USDT-SWAP | 1291.0 | -0.006 % | +4.02 | 2.6 % |
| OFC-USDT-SWAP | 352.8 | +0.032 % | +0.67 | 1.4 % |
| KIOXIA-USDT-SWAP | 348.5 | -0.100 % | -4.22 | 5.2 % |
| BSP-USDT-SWAP | 320.0 | +0.012 % | -0.06 | 2.0 % |
| ACU-USDT-SWAP | 240.2 | -0.075 % | -4.36 | 3.4 % |
| BB-USDT-SWAP | 239.0 | +0.027 % | -0.17 | 1.8 % |
| RLS-USDT-SWAP | 199.2 | -0.066 % | +0.22 | 3.4 % |
| CRDO-USDT-SWAP | 173.2 | -0.094 % | -3.37 | 4.2 % |
| AEHR-USDT-SWAP | 164.2 | +0.002 % | +0.57 | 3.5 % |

(189 monedas operadas en total)

Top 10 monedas de A3 (por número de operaciones; media de las 4 fases):

| moneda | ops/fase | neto medio | $ por fase | sustos |
|---|---|---|---|---|
| UP-USDT-SWAP | 554.0 | +0.005 % | +2.39 | 1.3 % |
| BSP-USDT-SWAP | 198.8 | -0.003 % | +0.08 | 2.0 % |
| OFC-USDT-SWAP | 152.0 | +0.029 % | +0.84 | 1.3 % |
| MRNA-USDT-SWAP | 148.5 | -0.009 % | -1.15 | 2.2 % |
| OL-USDT-SWAP | 139.8 | -0.075 % | -4.97 | 2.5 % |
| OPG-USDT-SWAP | 125.8 | +0.079 % | +1.65 | 0.4 % |
| AEON-USDT-SWAP | 114.2 | +0.005 % | +0.11 | 2.0 % |
| RLS-USDT-SWAP | 90.5 | +0.021 % | +0.40 | 1.1 % |
| PROS-USDT-SWAP | 89.2 | -0.049 % | -0.94 | 2.8 % |
| KII-USDT-SWAP | 83.8 | +0.010 % | +0.12 | 1.5 % |

(138 monedas operadas en total)

Top 10 monedas de A4 (por número de operaciones; media de las 4 fases):

| moneda | ops/fase | neto medio | $ por fase | sustos |
|---|---|---|---|---|
| UP-USDT-SWAP | 2439.8 | -0.013 % | -4.21 | 1.8 % |
| OL-USDT-SWAP | 1559.8 | -0.019 % | -2.81 | 2.3 % |
| OFC-USDT-SWAP | 697.2 | +0.023 % | +0.79 | 1.5 % |
| ACU-USDT-SWAP | 668.0 | -0.085 % | -5.85 | 2.7 % |
| KIOXIA-USDT-SWAP | 524.2 | -0.057 % | -3.06 | 3.2 % |
| NIGHT-USDT-SWAP | 496.2 | -0.065 % | -2.14 | 2.6 % |
| RLS-USDT-SWAP | 480.8 | -0.042 % | -1.87 | 2.4 % |
| SATS-USDT-SWAP | 437.8 | -0.025 % | -0.49 | 1.9 % |
| BSP-USDT-SWAP | 422.2 | -0.015 % | -1.47 | 2.2 % |
| MRNA-USDT-SWAP | 343.0 | -0.038 % | -0.83 | 2.2 % |

(250 monedas operadas en total)

## Por qué falla (descriptivo; no cambia el veredicto)

1. **Las operaciones normales siguen siendo buenas; el problema es la cola.**
   - En A0, las operaciones normales (pérdida ≤ 2 %) ganan +0,113 %, casi igual que la v10 real (+0,107 %).
   - El 1,72 % de sustos pierde de media −5,5 % y se lleva unos −0,094 % por operación.
   - Por tipo de salida:
     - maker: 88 % de las operaciones, +0,138 %
     - empate: 9 %, +0,014 %
     - máximo de 4 h: 2,4 %, −3,17 %
     - stop del 10 %: 0,3 %, −10,3 %
   - El 2σ60s no basta para esquivar la cola en este periodo.
2. **No es un sesgo del universo de octubre-noviembre.**
   - El universo de 79 monedas de mm-sim-historia lo elegí con información posterior, porque salió de las monedas del escáner de diciembre. Eso podía inflar aquel +0,24 % / +0,15 %.
   - Aquí, las operaciones de A0 con esas 79 monedas dan −0,142 % en agosto (20 ops/fase) y −0,025 % en septiembre (174 ops/fase).
   - Con el resto de monedas: +0,057 % (328 ops/fase) y +0,011 % (392 ops/fase).
   - Es decir, es el periodo el que no acompaña, no la elección de monedas. Aun así, el resultado de octubre-noviembre hay que leerlo con esa cautela.
3. **Bajar el volumen o el spread añade sobre todo operaciones malas.**
   - A1, A2 y A4 se llenan de UP, OL, KIOXIA, ACU y NIGHT, con medias de −0,02 a −0,15 % y entre el 3 y el 7 % de sustos.
   - Con más monedas activas, size_by_active reparte la cuenta y los sustos pesan igual.
4. **Las fases dispersan mucho el resultado**: la cuenta final de A0 va de 82 a 112 $ según el segundo del escáner. Un mes de papel de la v13 dirá poco por sí solo.
5. **La moneda que más opera es UP-USDT-SWAP** en las cinco políticas, con media ≈ 0. Sin ella, A0 da +0,042 % / +0,017 %, pero falla ×1,5 en septiembre (−0,003 %) y la t es −0,77.

## Archivos

- Resultados: `agente_c/hist3/res.pkl` (y res.A0-A4.pkl por política) y `agente_c/hist3/tablas.md`.
- Datos convertidos: `agente_c/hist3/data/` (7,4 GB de npz por día y moneda).
- Velas: `agente_c/candles3/` (646 MB). Volumen por minuto: `hist3/vol_ext.pkl`.
- Tamaño de contrato por día: `hist3/ct_day.json`.
- Trabajos y registro: `hist3/jobs.txt`, `hist3/log.jsonl`.
- Universo: `hist3/universe.json` y `hist3/dl_instruments.json`, el listado de OKX tal como se bajó el 24-12.

Cómo reproducirlo, en orden:
1. `research/prep_ampliar.py candles3 hist3/universe.json specs_raw.json hist3`
2. `hist3/run.sh`, que lanza `research/hist_day.py … 8`
3. `hist3/runsim.sh`, que lanza `research/sim_ampliar.py --only A0…A4`
4. `sim_ampliar.py --combine`
5. `research/report_ampliar.py hist3/res.pkl`

## Cambios de código (todos en agente_c/; el repo no se ha tocado)

Cambiados respecto a la copia del repo (research/mm_replay/):
- `research/mm_replay.py`
  - `Sim(..., share=)` y `set_dataset(ds, share=)` reutilizan las series precalculadas entre las 4 fases. Ahorra memoria y da resultados idénticos (comprobado).
  - `float(d.tsz[j])` al leer las operaciones, para poder guardarlas en float32.
- `research/hist_day.py`
  - 6.º argumento: el umbral del spread para guardar el día entero (aquí 8 pb, porque A3 y A4 cotizan desde 8 pb).
  - spec_tick = 0 para monedas retiradas.
  - Operaciones leídas con pandas (idéntico, unas 3 veces más rápido).
  - Descompresión con isa-l (`pip install isal`): unas 5 veces más rápida, misma salida (comprobado con cmp).

Nuevos:
- `research/sim_ampliar.py`: el driver, con `--only` y `--combine`.
- `research/prep_ampliar.py`: velas → volumen, contrato por día y trabajos.
- `research/report_ampliar.py`: las tablas.

Sin cambios: candles.py, sim_historia.py, cpp/book.cpp. Los tests (`tests/test_mm_replay.py`) siguen pasando: 10 de 10.
