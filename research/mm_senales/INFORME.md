# Microtransacciones: ¿avisan los datos de Binance o las otras estrategias de las entradas tóxicas? (agente D, 23-12-2026)

> Scripts en esta carpeta (prep.py → dl.py → feat.py → evalua.py), escritos para la copia del 23-12 (`bk2.sqlite`) con rutas fijas del scratchpad de la sesión: cambiar `D`/`C` para repetirlo.

## Regla, fijada ANTES de mirar resultados (no se cambia)

- Entradas: operaciones de papel de las market_maker* con ≥ 300 operaciones (bk2.sqlite). Las que repiten moneda y lado con
  entrada a ≤ 5 s de la primera del grupo, en una o varias versiones, cuentan como **una sola entrada**. Una entrada es
  **tóxica** si alguna de sus operaciones pierde más del 2 % neto o sale por stop («taker-stop»). Su dinero es la suma en $ de
  todas sus operaciones reales.
- Mitades por fecha: antes y después del **19-12-2026 12:00 UTC**.
- Una variable (o la combinación) **sirve** si: (a) su AUC para separar tóxicas es **≥ 0,62 en las dos mitades, con el mismo
  sentido**, con **≥ 15 tóxicas con dato en cada mitad**; y (b) quitando las entradas marcadas, **la suma neta real en $ mejora en
  las dos mitades**, quitando **< 40 %** de las operaciones.
- Precisión del «marcado» (añadida antes de ver nada): en las variables sí/no, marcada = sí. En las continuas, marcada = el 20 %
  más extremo en el sentido malo, con el umbral sacado **solo de la mitad 1** y aplicado igual en la mitad 2 (el sentido malo es
  el de la AUC de la mitad 1). La combinación: regresión logística entrenada en una mitad y medida en la otra (las dos vueltas),
  marcando el 20 % peor según el umbral de la mitad de entrenamiento.
- Datos de Binance solo estrictamente anteriores (último dato de 5 min cerrado al menos 1 min antes de la entrada y con ≤ 15 min
  de antigüedad). Las entradas sin dato no se marcan nunca.

## Tabla completa (todas las plataformas; 5.186 entradas, 1.098 tóxicas)

«Mejora» = $ que se habrían ahorrado quitando las marcadas. «Azar» = lo que se ahorra quitando ese mismo % de operaciones al azar (como casi todo pierde, quitar cualquier cosa «mejora»).

| Variable | AUC m1 | AUC m2 | Tóx. con dato m1/m2 | % ops quitadas m1/m2 | Mejora m1 (azar) | Mejora m2 (azar) | ¿Pasa? |
|---|---|---|---|---|---|---|---|
| oi_1h (+) | 0.58 | 0.49 | 320/147 | 12%/17% | +29.9 $ (+13.5) | +21.6 $ (+19.0) | no |
| oi_6h (+) | 0.56 | 0.49 | 320/147 | 11%/19% | +15.1 $ (+12.4) | +50.0 $ (+22.3) | no |
| oi_1h_lado (+) | 0.53 | 0.50 | 320/147 | 11%/14% | +31.5 $ (+12.4) | +24.7 $ (+16.1) | no |
| oi_6h_lado (+) | 0.51 | 0.50 | 320/147 | 9%/13% | +14.9 $ (+10.1) | +45.2 $ (+15.4) | no |
| taker5_contra (+) | 0.51 | 0.53 | 320/147 | 8%/14% | +3.5 $ (+8.8) | +28.9 $ (+16.5) | no |
| taker30_contra (+) | 0.51 | 0.49 | 320/147 | 9%/10% | +9.4 $ (+9.8) | +1.5 $ (+11.6) | no |
| taker5_abs (−) | 0.61 | 0.50 | 320/147 | 10%/15% | +19.0 $ (+11.5) | +26.8 $ (+17.5) | no |
| cuentas_vs7d (−) | 0.70 | 0.53 | 320/147 | 13%/19% | +30.4 $ (+14.0) | +30.3 $ (+21.5) | no |
| cuentas_vs7d_lado (−) | 0.51 | 0.50 | 320/147 | 10%/14% | +25.7 $ (+11.0) | +38.3 $ (+15.7) | no |
| grandes_pos_vs7d (+) | 0.53 | 0.49 | 320/147 | 6%/25% | +4.3 $ (+7.0) | +41.5 $ (+28.3) | no |
| grandes_pos_vs7d_lado (−) | 0.50 | 0.50 | 320/147 | 5%/6% | +5.6 $ (+6.0) | +8.7 $ (+7.0) | no |
| grandes_cuentas_vs7d (−) | 0.71 | 0.51 | 320/147 | 13%/18% | +27.7 $ (+15.0) | +31.8 $ (+20.1) | no |
| grandes_cuentas_vs7d_lado (−) | 0.50 | 0.51 | 320/147 | 10%/15% | +27.6 $ (+11.4) | +47.1 $ (+17.6) | no |
| oi_vs7d (+) | 0.53 | 0.55 | 320/147 | 5%/9% | +4.1 $ (+5.7) | +3.2 $ (+9.9) | no |
| ev_otra_estrategia_msg | 0.49 | 0.51 | 790/308 | 16%/19% | +11.3 $ (+17.7) | +38.5 $ (+22.3) | no |
| ev_funding_extremo | 0.49 | 0.49 | 790/308 | 8%/2% | -0.7 $ (+9.3) | -0.0 $ (+2.8) | no |
| ev_pausa_vigilante | 0.50 | 0.56 | 790/308 | 0%/8% | -0.1 $ (+0.1) | +1.0 $ (+9.5) | no |
| ev_otra_estrategia_op | 0.50 | 0.50 | 790/308 | 20%/15% | +10.2 $ (+22.7) | +40.5 $ (+17.5) | no |
| ev_corea_cambio | 0.50 | 0.49 | 790/308 | 0%/4% | +0.0 $ (+0.0) | +6.8 $ (+4.2) | no |
| ev_bithumb_aviso | 0.50 | 0.50 | 790/308 | 0%/0% | +0.0 $ (+0.0) | +1.0 $ (+0.2) | no |
| ev_desbloqueo_Dm7_Dp2 | 0.50 | 0.50 | 790/308 | 0%/4% | +0.0 $ (+0.0) | -2.0 $ (+4.9) | no |
| ev_cualquiera | 0.50 | 0.54 | 790/308 | 20%/33% | +10.2 $ (+22.7) | +43.2 $ (+38.1) | no |
| propia_toxica_1h | 0.58 | 0.67 | 790/308 | 81%/52% | +91.0 $ (+91.1) | +68.6 $ (+59.8) | no |
| COMBINACIÓN logística (fuera de muestra) | 0.51 | 0.47 | 320/147 | 3%/11% | +0.8 $ (+3.8) | +23.3 $ (+12.2) | no |
| COMBINACIÓN solo sucesos (fuera de muestra) | 0.57 | 0.68 | 790/308 | 64%/49% | +79.5 $ (+72.4) | +71.1 $ (+56.1) | no |

(En los sucesos sí/no la AUC sale cerca de 0,50 por construcción cuando marcan pocas entradas; lo que cuenta ahí es la tasa de
tóxicas entre las marcadas, columna «tox_marc» en `resultado_todas.csv`.)

## Veredicto: NO PASA NINGUNA

**25 pruebas dentro de la regla** (14 variables de Binance, 9 sucesos de otras estrategias o del propio laboratorio, 2
combinaciones). Ninguna cumple. Con 25 intentos, alguna habría podido pasar por casualidad; no ha hecho falta descontarlo.

### Datos que se usaron
- 10.155 operaciones de 15 versiones (market_maker, v2-v11, v10_kr/xp/spot) → **5.186 entradas únicas**, 1.098 tóxicas (790 en
  la mitad 1, 308 en la 2). Suma real: −112,3 $ en la mitad 1 (6.211 ops) y −114,5 $ en la 2 (3.944 ops).
- Binance «metrics» cada 5 min: 1.292 archivos diarios, 76 de 97 monedas. **Faltan monedas clave** que no tienen perpetuo en
  Binance: AXIS, OL, PI, PROS, CP, XDP, AEON, STRN. Con dato: **59 % de las entradas** (1.111 en la mitad 1, 1.935 en la 2), y
  320/147 tóxicas.
- Sucesos del laboratorio: entradas de otras estrategias (mensajes y operaciones: suceso_s005/s006, funding_extreme,
  token_unlocks, genoma…), pausas del vigilante, funding extremo, cambios de etiquetas de Upbit (korea.changes) y avisos de Bithumb,
  desbloqueos (D−7 a D+2). **Problema de historia:** korea.changes y los avisos de Bithumb solo empiezan el 21-12 (en la mitad 1
  no marcan nada) y la copia no guarda historia de la prima ni de las etiquetas, solo la foto actual.

### Lo que se ve
1. **Binance (interés abierto, taker, cuentas largas/cortas, grandes):** ninguna llega a 0,62 en la mitad 2 (todas entre 0,49 y
   0,55). La que más prometía, «cuentas largas frente a su mediana de 7 días» (baja → más tóxica), da **0,70 en la mitad 1 y
   0,53 en la 2**; «cuentas de los grandes», 0,71 → 0,51. **Es la moneda, no el momento:** medida dentro de cada moneda baja a
   0,55-0,61 en la mitad 1 y a 0,43-0,45 (al revés) en la 2. En la mitad 1, O, JELLYJELLY y CAP (50-68 % de tóxicas) tenían las
   cuentas por debajo de su mediana y TRUTH/WLD (2-19 %) no. El filtro de §94 no se traslada a las microtransacciones.
   - Lado de la cola: «nos llenan comprando mientras los taker venden fuerte» (taker 5 min y 30 min en contra) da 0,51/0,53 y
     0,51/0,49. **El flujo taker de los minutos previos no anuncia nada**, igual que el libro de §67.
   - Cambio del interés abierto en 1 h/6 h, con y sin signo: 0,51-0,58 en la mitad 1 y 0,49-0,50 en la 2.
2. **Sucesos de las otras estrategias:** nada. «Cualquier suceso en las 24 h previas» 0,50/0,54; entre las marcadas hay
   29 %/15 % de tóxicas frente a 30 %/12 % de media. Funding extremo (26 %/3 % de tóxicas entre marcadas) y desbloqueos, sin
   efecto o al revés.
3. **Combinación (regresión entrenada en una mitad, medida en la otra):** con Binance + sucesos, 0,51 y 0,47. Solo sucesos,
   0,57 y 0,68, pero quita el 64 % y el 49 % de las operaciones: es casi enteramente la variable de memoria propia (punto 4).
4. **Memoria propia («otra versión tuvo una tóxica en esta moneda en la hora previa»):** 0,58/0,67, pero marca el 81 % y el 52 %
   de las operaciones, y lo que ahorra es lo mismo que quitar ese % al azar (+91,0 $ frente a +91,1 $ en la mitad 1). En OKX
   solo: 0,52/0,51.

### Pruebas exploratorias, FUERA de la regla (no cuentan como aprobadas; 10 pruebas más)
- Nº de tóxicas en la misma moneda en los 30 min previos (≥ 1, 2, 3): AUC 0,64/0,67 en todas, pero en OKX 0,60/0,47.
  Ahorro ≈ azar en la mitad 1.
- **Tasa de tóxicas de la moneda en las 24 h/72 h previas:** AUC **0,77 y 0,73** (todas; OKX 0,77 y 0,60). Es la variable que
  mejor separa las tóxicas de todo el trabajo… **y aun así no ahorra dinero**: marcando las monedas con ≥ 30 % de tóxicas, se
  ahorra +61,0 $ frente a +66,7 $ al azar (mitad 1) y +8,5 $ frente a +13,2 $ (mitad 2). Es decir, **peor que quitar al azar**.

## La clave que sale de aquí (lo importante)

**«Tóxica» no es lo mismo que «pierde dinero».** Pérdida media por operación según lo tóxica que es la moneda:

| Grupo de monedas (tasa de tóxicas en la mitad) | $/operación mitad 1 | $/operación mitad 2 |
|---|---|---|
| < 10 % tóxicas (tranquilas) | −0,022 | −0,016 |
| 10-30 % | −0,023 | −0,069 |
| > 30 % (las que dan stops) | −0,017 | −0,009 |

Las monedas tranquilas pierden **lo mismo o más por operación** que las que dan stops: allí no hay sustos, pero las ganancias
pequeñas no cubren las comisiones y los pequeños resbalones. Las monedas «tóxicas» tienen más diferencial y sus operaciones
buenas pagan casi todos los stops. Por eso todos los filtros que se han probado (libro, velas, flujo, Corea, funding, edad,
Binance, sucesos) fallan aunque algunos separen bien las tóxicas: **evitar los sustos no arregla la cuenta, porque el resto de
operaciones también pierde**. Un filtro perfecto de tóxicas dejaría +40 $ (mitad 1) y +57 $ (mitad 2), pero nadie ha encontrado
una señal *anterior a la entrada*, dentro de cada moneda, que las anticipe.

Conjeturas para seguir (por dónde buscar, en vez de más filtros de entrada):
1. **Atacar el coste por operación, no la toxicidad:** comisión maker real de OKX (¿nivel VIP/reembolso?), y ensanchar la
   cotización en las monedas tranquilas, donde hoy se pierde sin sustos. Medir el diferencial cobrado frente a la comisión por
   moneda.
2. **Gestión después del llenado** (la salida, no la entrada): las tóxicas tienen un perfil distinto en los primeros segundos
   tras el llenado (cuánto se mueve en 5-30 s). Un corte rápido condicionado a ese movimiento no es un filtro de entrada y no se
   ha probado con la regla de dos mitades.
3. Si se quiere repetir Binance, hace falta historia de AXIS/OL/PI/PROS (no están en Binance; habría que usar el interés
   abierto de la propia OKX, que no tiene archivo público histórico: grabarlo desde ya).

## Archivos
- Scripts: `/tmp/claude-0/s/497661298088/scratchpad/agente_d/scripts/` (prep.py, dl.py, feat.py, evalua.py).
- Entradas y variables: `/tmp/claude-0/s/497661298088/scratchpad/agente_d/feat.csv`; resultados:
  `/tmp/claude-0/s/497661298088/scratchpad/agente_d/resultado_todas.csv` y `resultado_okx.csv` (solo perpetuos de OKX: 3.052
  entradas, 990 tóxicas, tampoco pasa ninguna; solo 67 tóxicas con dato de Binance en la mitad 2).
