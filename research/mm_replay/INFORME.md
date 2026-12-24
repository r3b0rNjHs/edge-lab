# Agente C — simulador fuera de línea de las microtransacciones (v10) — informe

(Se rellena por partes. La sección «Regla de aprobación» se escribió **antes** de ver ningún resultado de la rejilla;
hora de escritura: 23-12-2026 ~23:50 UTC, después de la validación A y antes de lanzar la rejilla B.)

## Regla de aprobación de la rejilla (FIJADA ANTES DE MIRAR)

- **Datos:** grabadora del VPS (`scratchpad/grab/2026-12-14…22.sqlite`), todos los perpetuos `-USDT-SWAP` grabados,
  entradas del 15-12 00:00 al 22-12 23:59 UTC. La grabadora solo graba las monedas elegidas o candidatas (≥ 5 M$/día), así
  que el filtro de volumen se da por cumplido (min_volume_usd = 0). Sin freno general (kill 100 %), sin pausas del vigilante,
  sin reinicios. **La salida es la de la v10** (empate a los 30 min, stop 10 %, 4 h, pausa 5 min tras pérdida); solo cambia la entrada.
- **Escáner:** cada 60 s; como en vivo la fase cambia con cada arranque, cada política se corre con 4 fases
  (segundo 0, 15, 30, 45) y se juntan las operaciones de las 4 (cada fase es otra realización del mismo mercado).
- **Llenado principal:** `agg_pes` (pesimista: solo si el precio atraviesa nuestra orden). Comprobación: `agg` (fiel).
- **Mitades:** H1 = entradas del 15 al 18-12; H2 = del 19 al 22-12.
- **Una política PASA si cumple todo:**
  1. neto medio por operación (comisiones reales 0,02 % maker, 0,05 % taker) **> 0 en H1 y en H2**;
  2. **t ≥ máx(2, z(0,05/K))** en el total, con t = media / (desv. típica / √(n/4)) (n/4: las 4 fases no son
     independientes) y K = número de políticas probadas (unilateral, Bonferroni);
  3. con comisiones ×1,5, neto medio > 0 en H1 y en H2;
  4. ≥ 200 operaciones por mitad (media por fase);
  5. con el llenado `agg` (fiel), neto medio total > 0.
- Se informa además de la v10 base con las mismas reglas, del % de «sustos» (pérdida > 2 %) y de la media sin sustos.
- No se cambia nada de esto a la vista de resultados. Si no pasa ninguna, se dice así.

---

## 0. Resumen

- **El simulador funciona y se parece a la v10 real en lo que se puede comparar** (agregados, no operación a operación):
  media de las operaciones normales +0,10/+0,11 % en las dos (real +0,107 %), % de sustos 0,9-2,9 % según la fase del
  escáner (real 1,2 %), mismo orden de operaciones (600-1.000 frente a 692), neto por operación entre −0,16 % y +0,04 %
  según la fase (real −0,017 %). Con el historial tick a tick de OKX (17 monedas): 737 operaciones frente a 662, media
  −0,013 % frente a −0,022 %, sustos 1,4 % frente a 1,2 %, media sin sustos +0,106 % frente a +0,108 %.
- Emparejar operación a operación casi no casa (5-12 %): con una sola posición por moneda, cualquier diferencia de un
  segundo cambia todo lo que viene después; y **qué entradas caen en un salto (los sustos) es una lotería**: en la real
  los sustos fueron WOO e INIT, en la simulada CAP. Por eso hay que juzgar con 4 fases del escáner y por agregados.
- **Rejilla de 46 políticas de entrada (regla fijada antes): NO PASA NINGUNA.** La v10 simulada en 15-22-12 da −0,032 %
  y −0,073 % por operación en las mitades. Lo único en positivo en las dos mitades fue exigir **spread ≥ 12 pb + 2·σ(1 s,
  60 s)** (+0,132 % y +0,023 %, y aún > 0 con comisiones ×1,5), pero con pocas operaciones (68/fase en H1) y t = 0,99.
- **La aritmética que manda:** operación normal +0,103 %, susto medio −8,3 %: se empata con un 1,25 % de sustos y la v10
  tiene ~1,9 %. Ningún filtro de flujo, libro, deriva o tamaño baja los sustos; casi todos bajan también la ganancia de
  las normales. Cotizar más por dentro (2-5 ticks, % del spread) es peor; cotizar detrás sube la media normal
  (+0,17/+0,20 %) pero también los sustos (2,7-2,8 %).
- **Dato nuevo clave:** OKX publica gratis y se descarga desde aquí el historial de **cada operación** y del **libro L2 de 400
  niveles** (actualizaciones a ms) de todos los perpetuos, al día siguiente. Con eso el simulador es exacto (modo `tick`)
  y no depende de la grabadora salvo para saber qué monedas miraba el escáner.

## 1. Qué hay (todo en `scratchpad/agente_c/`, nada en el repo)

| archivo | qué hace |
|---|---|
| `research/mm_replay.py` | el simulador: `Policy` (todos los parámetros), `load()` (grabadora u okx_hist), `Sim`/`run()` |
| `research/okx_hist.py` | descarga y convierte el historial público de OKX (operaciones + libro L2) al esquema de la grabadora + `trades_tick` y `bbo_ev` |
| `research/candles.py` | velas de 1 min del historial de OKX → rango de 30 min / 4 h y volumen de 24 h por minuto, sin mirar al futuro |
| `research/validate_v10.py` | validación contra `round_trips` de la v10 (por día, mitades, moneda, emparejado ±5 s) |
| `research/compare_modes.py` | llenado agregado por segundo frente al exacto con cada operación |
| `research/grid.py` | la rejilla con la regla fijada (4 fases × 2 llenados × 46 políticas, en paralelo) |
| `research/explore_entry.py`, `explore_round2.py` | exploratorio (fuera de la regla) |
| `tests/test_mm_replay.py` | 10 tests (pytest): ida y vuelta maker, operación del mismo lado no llena, parcial, stop, empate y 4 h, pausa tras pérdida, cola al unirse al mejor precio, filtros de un lado, agregado frente a exacto en un mercado sintético, reconstrucción del libro |
| `hist/AAAA-MM-DD.sqlite` | 15-22-12, 17 monedas (JELLYJELLY AXIS WOO O CYPH OL CP PROS XDP CAP RESOLV AEON ASTS GRVT INIT ZIL ARX), libro cada s + cada operación |
| `grab_ds.pkl`, `candles_ext.pkl` | la grabadora y las velas ya cargadas (1,4 GB; se cargan en 5 s) |
| `val_grab_p{0,15,30,45}.txt`, `val_hist.txt`, `grid.md` | salidas completas |

**Fidelidad a `market_maker_v2.py`** (leído entero): escáner cada 60 s (spread interior ≥ 12 pb dejando un tick,
volumen 24 h ≥ 5 M$, 3 de más volumen), `_quote_flat` (un tick por dentro, regla de «mantener» si sigue siendo el mejor o
nos han igualado, comprobación del spread en cada tick), `_fill` (objetivo = la otra orden, nunca a menos de 2,5 comisiones
maker), `_manage_inventory` (empate a los 30 min con orden nueva, stop 10 % sobre bid/ask, 4 h, taker), `on_trade` (llena
cualquier operación más allá de nuestro precio o igual con agresor contrario; entrada parcial = lo que mide esa
operación y se retira el resto; cierre parcial acumulado), `_close_trip` (neto con comisiones, pausa de 5 min si pierde),
`size_by_active` (patrimonio·0,9 entre las monedas activas, sin pasar del capital), freno general, pausas por moneda del
vigilante (vía cooldown, como `watcher.py`) y la caída del 18-12. **No modela:** funding, latencia, que el escáner en vivo
compite con todos los perpetuos (aquí solo con los que hay en los datos; casi nunca hay más de una moneda válida a la vez,
así que apenas importa), ni los reinicios (se excluyen de las dos partes).

**Reglas de llenado con datos agregados (`trades_1s`):** `agg` (fiel): hay llenado si lo < px, o lo = px con
sell_vol > 0; entrada = tamaño medio de operación del segundo; cierre = volumen «elegible». `agg_pes` (pesimista): solo si
el precio atraviesa la orden. Medido contra el exacto con el historial de OKX (16-18-12, 17 monedas, fases 0 y 30):

| llenado | n (fase 0 / 30) | media % | sustos | media sin sustos % |
|---|---|---|---|---|
| exacto (`tick`) | 325 / 357 | −0,010 / −0,044 | 4 / 7 | +0,098 / +0,099 |
| `agg` mismo segundo | 331 / 391 | +0,017 / −0,040 | 3 / 7 | +0,092 / +0,101 |
| `agg_pes` mismo segundo | 337 / 356 | +0,025 / −0,060 | 3 / 7 | +0,098 / +0,094 |
| `agg` segundo siguiente | 292 / 285 | −0,050 / −0,222 | 5 / 11 | +0,098 / +0,093 |

El agregado del mismo segundo reproduce el exacto en lo que importa (n, media normal, sustos); el «segundo siguiente»
es más pesimista. Operación a operación casan el 36-60 %.

## 2. A) Validación contra la v10 real (sin operaciones que atraviesan un arranque, RESULTS §96)

Misma regla de exclusión a las simuladas. Grabadora (77 perpetuos), llenado `agg` y `agg_pes`, desde el 16-12 12:01
(creación de la cuenta) hasta el 22-12, con las pausas del vigilante y la caída del 18-12:

| | n | media % | sustos (< −2 %) | media sin sustos % | stops | H1 media | H2 media |
|---|---|---|---|---|---|---|---|
| **real v10** | 692 | −0,017 | 8 (1,2 %) | +0,107 | 8 | +0,042 | −0,072 |
| sim `agg` fase 0 | 603 | −0,100 | 15 (2,5 %) | +0,104 | 9 | +0,031 | −0,177 |
| sim `agg` fase 15 | 731 | −0,047 | 13 (1,8 %) | +0,101 | 9 | +0,028 | −0,098 |
| sim `agg` fase 30 | 999 | −0,016 | 15 (1,5 %) | +0,109 | 11 | +0,001 | −0,028 |
| sim `agg` fase 45 | 789 | +0,033 | 7 (0,9 %) | +0,110 | 5 | −0,009 | +0,057 |
| sim `agg_pes` (4 fases) | 609-839 | −0,084…+0,035 | 0,9-2,1 % | +0,099…+0,107 | 4-10 | | |

Historial tick a tick de OKX (17 monedas, filtro de volumen real de 5 M$, fase 30), solo operaciones reales en esas monedas:

| | n | media % | sustos | media sin sustos % | stops | 4 h |
|---|---|---|---|---|---|---|
| real v10 | 662 | −0,022 | 8 (1,2 %) | +0,108 | 8 | 0 |
| sim `tick` (exacto) | 737 | −0,013 | 10 (1,4 %) | +0,106 | 7 | 4 |
| sim `agg_pes` | 656 | −0,058 | 12 (1,8 %) | +0,104 | 9 | 4 |

**Cuánto se parece:** la ganancia de las operaciones normales es la misma (±0,01 puntos), el número de operaciones y el
% de sustos están dentro del margen por azar (para la real, intervalo 0,9-2,9 %), y el neto por operación de la real cae
dentro del abanico de las 4 fases. Mi criterio previo de emparejar ≥ 60 % uno a uno **no se cumple** (5-12 %), y he
entendido por qué no puede cumplirse: dependencia de trayectoria (una posición por moneda) y la fase del escáner, que en
vivo cambia con cada arranque (108 arranques). **Por qué difiere:** (1) fase del escáner (es la mayor fuente: ±0,07
puntos por operación); (2) la grabadora muestrea el libro una vez por segundo y en los desplomes de segundos (JELLYJELLY
19-12 19:42) el simulador entra a un precio que ya no existía; (3) unos pocos sustos deciden el resultado y caen en
monedas distintas; (4) 4 h: 3-7 simuladas frente a 0 reales sin reinicio (las largas reales casi siempre atravesaron un
arranque y se excluyeron). **Conclusión: suficientemente fiel para comparar políticas por agregados con varias fases, no
para reproducir operaciones concretas.**

## 3. B) Rejilla de entrada (regla de arriba; K = 46, t crítico 3,07)

Todas con la salida de la v10. Ordenadas por media (llenado pesimista, 4 fases juntas). «falla» = criterios no cumplidos.

| política | n/fase H1 | n/fase H2 | H1 % | H2 % | t | ×1,5 H1 | ×1,5 H2 | sustos % | sin sustos % | fiel % | falla |
|---|---|---|---|---|---|---|---|---|---|---|---|
| spread ≥ 12 pb + 2·σ60s | 68 | 234 | +0,132 | +0,023 | +0,99 | +0,112 | +0,002 | 1,8 | +0,150 | +0,047 | 2,4 |
| spread ≥ 12 pb + 2·σ300s | 55 | 204 | +0,133 | −0,007 | +0,38 | +0,113 | −0,028 | 2,5 | +0,159 | +0,030 | 1,2,3,4 |
| spread ≥ 12 pb + 1·σ60s | 71 | 316 | +0,076 | −0,008 | +0,15 | | | 1,9 | +0,139 | +0,022 | 1,2,3,4 |
| spread ≥ 12 pb + 1·σ300s | 80 | 320 | +0,096 | −0,014 | +0,15 | | | 2,1 | +0,147 | +0,023 | 1,2,3,4 |
| spread ≥ 12 pb + 0,5·σ60s | 140 | 376 | +0,080 | −0,021 | +0,15 | | | 1,8 | +0,127 | +0,008 | 1,2,3,4 |
| freno 30 min ≥ 3 % | 112 | 285 | +0,099 | −0,053 | −0,16 | | | 2,1 | +0,130 | −0,014 | todos |
| freno 4 h ≥ 16 % | 218 | 406 | −0,011 | −0,030 | −0,56 | | | 1,8 | +0,104 | −0,020 | 1,2,3,5 |
| freno 30 min ≥ 5 % | 178 | 394 | +0,001 | −0,039 | −0,60 | | | 1,7 | +0,104 | −0,019 | todos |
| 2 ticks detrás | 244 | 389 | −0,043 | −0,026 | −0,54 | | | 2,8 | +0,203 | −0,009 | 1,2,3,5 |
| freno 4 h ≥ 10 % | 159 | 264 | −0,006 | −0,057 | −0,71 | | | 1,9 | +0,103 | −0,053 | todos |
| 1 tick detrás | 267 | 366 | −0,038 | −0,060 | −0,87 | | | 2,7 | +0,173 | −0,009 | 1,2,3,5 |
| tamaño fijo 30 $ / con tope 1/3 | 421 | 624 | −0,020 | −0,074 | −1,41 | | | 1,8 | +0,103 | −0,042 | 1,2,3,5 |
| **v10** | 396 | 588 | −0,032 | −0,073 | −1,45 | −0,052 | −0,094 | 1,9 | +0,103 | −0,045 | 1,2,3,5 |
| al mejor precio (con cola) | 278 | 470 | −0,075 | −0,051 | −1,23 | | | 2,4 | +0,135 | −0,038 | 1,2,3,5 |
| libro (bid_sz/ask_sz) 0,2 / 0,35, normal e inverso | 416-503 | 647-794 | −0,026…−0,051 | −0,063…−0,103 | −1,6…−2,3 | | | 1,3-1,5 | +0,048…+0,075 | | 1,2,3,5 |
| flujo 10/30/60 s, umbral 0,3/0,6, normal e inverso (12) | 384-439 | 637-827 | −0,023…−0,061 | −0,053…−0,126 | −1,35…−2,79 | | | 1,4-1,9 | +0,047…+0,092 | | 1,2,3,5 |
| deriva 5/30 min, 50/150 pb, normal e inversa (8) | 411-469 | 639-832 | −0,006…−0,050 | −0,063…−0,111 | −1,73…−2,48 | | | 1,2-1,7 | +0,040…+0,078 | | 1,2,3,5 |
| dentro 2/3/5 ticks | 445-515 | 639-764 | −0,053…−0,081 | −0,116…−0,131 | −2,45…−3,46 | | | 1,6-2,0 | +0,026…+0,069 | | 1,2,3,5 |
| dentro 15/30/45 % del spread | 427-512 | 634-772 | −0,038…−0,088 | −0,104…−0,152 | −2,06…−4,00 | | | 1,7-1,9 | +0,011…+0,083 | | 1,2,3,5 |

(tabla completa con todas las filas en `scratchpad/agente_c/grid.md`)

**No pasa ninguna.** Lo que enseña (revelaciones):
1. **El spread exigido en relación con la volatilidad reciente es la única palanca con signo bueno** en las dos mitades:
   sube la media de las normales (+0,10 → +0,15 %) sin subir los sustos. Le falta muestra (≈ 300 operaciones por fase en 8
   días) y H2 es casi cero.
2. **Los filtros de un lado (libro, flujo, deriva) empeoran** en las dos direcciones: quitan sobre todo operaciones
   normales buenas (media sin sustos baja a +0,04/+0,09 %) y casi no tocan los sustos. La entrada a contraflujo es la que
   gana el spread; el susto es un salto que no se anuncia en 10-60 s de flujo ni en el libro.
3. **Cotizar más agresivo es peor y cotizar lejos no compensa**: dentro 2-5 ticks se cobra menos spread y los sustos no
   bajan; detrás de la cola la media normal sube (+0,17/+0,20 %) pero entran más sustos (solo te llenan cuando barren el libro).
4. **El tamaño no cambia el % por operación** (tope 1/3 y fijo 30 $ dan lo mismo por operación); sí reduce los dólares de
   los golpes grandes (RESULTS §97).
5. **El freno por moneda nerviosa** con umbrales bajos (3-5 % en 30 min, 10-16 % en 4 h) quita demasiadas normales; ver
   exploratorio.

## 4. Exploratorio (después de ver la rejilla: NO cuenta; sirve para la siguiente regla)

Operaciones de la v10 simulada (3.935, 4 fases) por quintiles de lo que se veía al entrar:
- spread interior ≥ 15,6 pb (quintil alto): +0,046 % y +0,063 % en las mitades, sustos 1,0 % (el resto, negativo);
- rango de 30 min ≥ 10,5 % (quintil alto): −0,151 % y −0,231 %, sustos 2,9 %; rango de 4 h ≥ 26 %: −0,046 % y −0,303 %;
- spread/σ300 en el quintil bajo (< 0,39): −0,107 % y −0,199 %, sustos 2,8 %.

Combinaciones probadas a posteriori (K pasaría a 52): «spread ≥ 16 pb + freno 30 min ≥ 10 %» +0,082 % y +0,043 %
(72 y 252 por fase, t 1,16); «spread ≥ 12 + 2σ60 + freno 30 min ≥ 10 %» +0,132 % y +0,021 %; «spread ≥ 16 + 2σ60»
+0,145 % y +0,039 % con muy pocas. Todas positivas en las dos mitades y con comisiones ×1,5, ninguna con t ≥ 2.

**Propuesta para la siguiente regla prerregistrada** (con días nuevos de la grabadora, 23-12 en adelante, sin tocarla):
probar solo 3 políticas (K = 3): (a) spread ≥ 12 pb + 2·σ60s; (b) spread ≥ 16 pb + freno 30 min ≥ 10 %; (c) las dos
juntas. Con ~300 operaciones/fase en 8 días y t ≈ 1, para t ≥ 2,4 hacen falta ≈ 4-6 veces más días (≈ 1 mes), o meter
más monedas (spread exigido sobre σ abre la puerta a monedas con spread < 12 pb si σ es muy baja: probarlo también).
En vivo podría lanzarse ya como versión en papel de la familia (como la v12), sin pasar la regla, si el usuario lo pide.

## 5. C) Qué datos hacen falta y cómo exportarlos

1. **Historial de OKX (ya, sin hacer nada el usuario):** `okx_hist.py` descarga operaciones (CSV, ms; archivo «D» = D−1
   16:00 → D 16:00 UTC) y libro L2 400 niveles (JSON por línea, snapshot cada 15 min + cambios; día UTC) de cualquier
   perpetuo, al día siguiente (~07:00 UTC+8). Ocupa ~15 MB/moneda/día comprimido y ~50-400 MB convertido. **Esto da el bbo
   de verdad (cada cambio, no cada segundo) y cada operación**: con ello el llenado es exacto. URL de la API para listar:
   `POST https://www.okx.com/priapi/v5/broker/public/trade-data/download-link` (module 1 operaciones, 2 velas, 4 libro 400,
   5 libro 5000). También velas de 1 min (`candlesticks/daily`), usadas para el rango de 30 min / 4 h y el volumen 24 h.
2. **Lo que solo tiene la grabadora y sigue haciendo falta:** qué monedas miraba el escáner y cuándo (hoy se deduce de qué
   se grabó). **Propuesta de cambio en el VPS (apuntar en el ROADMAP):** que el escáner grabe cada minuto una fila por
   perpetuo con spread interior ≥ 6 pb: `scanner_1m (ts, inst, bid, ask, vol_usd, inner_bp, selected)`. Así el escáner se
   reproduce exacto y se puede descargar el historial de OKX solo de esas monedas.
3. **Cómo exportar la grabadora** (lo que ya se hizo vale): cada día UTC cerrado, `xz -T0 -9 data/market/AAAA-MM-DD.sqlite`
   → `/home/user/edge-lab-backup/externos/grabadora/AAAA-MM-DD.sqlite.xz`, junto con una copia del ledger
   (`data/ledger.sqlite`, para `round_trips`, `fills` y `events`: arranques y pausas del vigilante). Hay que exportar los días
   nuevos (23-12 en adelante) para la regla de la sección 4.
4. **Para validar mejor:** que el ledger guarde en cada entrada de las microtransacciones el segundo del minuto en que corre
   el escáner (o un evento por arranque con esa fase), porque la fase explica la mayor parte de la diferencia entre
   simulación y realidad.

## 6. Cómo usarlo

```
cd scratchpad/agente_c
../venv/bin/python -m pytest -q tests                                   # 10 tests
../venv/bin/python -I research/okx_hist.py --out hist --dl dl_okx --days 2026-12-23:2026-12-23 JELLYJELLY AXIS   # datos de OKX
../venv/bin/python research/validate_v10.py --ledger ../bk2.sqlite --specs specs_raw.json --hist grab_ds.pkl --min-volume 0 --phase 30 --modes agg,agg_pes
../venv/bin/python research/grid.py --ds grab_ds.pkl --ext candles_ext.pkl --out grid_res.pkl --procs 4   # ~30 min
```
En Python: `mm_replay.run(ds, replace(mm_replay.V10, vol_widen_k=2, fill_mode="agg_pes"), start_ts, end_ts, ext=velas)`.
Una simulación de 8 días y 77 monedas tarda ~10 s.
