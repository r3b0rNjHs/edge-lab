# mm-sim-historia — octubre y noviembre de 2026 con el historial de OKX (agente C)

> Copiado de la sesión del 24-12; las rutas del scratchpad de esa sesión hay que cambiarlas para repetirlo.

Regla: la de `research/ideas.json` (id `mm-sim-historia`), fijada el 24-12 antes de bajar datos y aplicada sin cambios.
Todo en `scratchpad/agente_c/` (no he hecho commits).

## Veredicto con la regla

**NO PASA NINGUNA de las 4.** La única condición que fallan (a) y (c) es la 4.ª: **≥ 300 operaciones al mes** (media de
las fases). En octubre solo hubo 72 operaciones por fase con (a) y 36 con (c), porque en octubre casi ninguna moneda
del universo tenía spread suficiente. Cumplen todo lo demás con holgura: neto > 0 en los dos meses, también con
comisiones ×1,5, t de la media diaria 6,3 y 5,3, y mejores que la v10 en los dos meses. (b) falla también la t
(−0,86): unos pocos días con un susto y pocas operaciones pesan mucho en la media diaria.

| política | oct ops/fase | oct neto/op | nov ops/fase | nov neto/op | ×1,5 oct | ×1,5 nov | t media diaria (días con ops) | t (61 días, 0 si no hay ops) | sustos | $ por fase (cuenta de 100 $) | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| v10 (control) | 820 | **−0,120 %** | 1.618 | **−0,008 %** | −0,140 | −0,028 | −2,22 (58) | −2,22 | 2,1 % | −12,9…+4,5 | no | no | no | sí | — |
| (a) ≥ 12 pb + 2σ60s | 72 | **+0,243 %** | 322 | **+0,151 %** | +0,223 | +0,130 | **+6,29** (29) | +4,81 | 1,0 % | +28,1…+30,7 | sí | sí | sí | **no** | sí |
| (b) ≥ 16 pb + freno 30 min ≥ 10 % | 108 | +0,046 % | 398 | +0,145 % | +0,026 | +0,125 | −0,86 (42) | −0,86 | 1,0 % | +25,3…+31,5 | sí | sí | **no** | **no** | sí |
| (c) las dos | 37 | **+0,197 %** | 227 | **+0,176 %** | +0,177 | +0,156 | **+5,32** (22) | +3,96 | 0,8 % | +19,6…+20,6 | sí | sí | sí | **no** | sí |

Criterios: 1 = neto > 0 en oct y nov · 2 = > 0 con comisiones ×1,5 · 3 = t ≥ 2,5 · 4 = ≥ 300 ops/mes · 5 = mejor que la v10.
La regla dice «t de la media diaria (61 días)». Con días sin operaciones la media de ese día no existe: he calculado la
t con los días que tienen operaciones y, como comprobación, con los 61 días poniendo 0 en los vacíos. El veredicto es
el mismo con las dos.

### Por fase (neto medio por operación; operaciones)

| política | fase | oct | nov | $ |
|---|---|---|---|---|
| v10 | 0 / 15 / 30 / 45 | −0,204 (759) · −0,063 (898) · −0,138 (762) · −0,089 (859) | −0,016 (1.457) · −0,006 (1.769) · +0,011 (1.736) · −0,024 (1.509) | +3,2 · −12,9 · −2,1 · +4,5 |
| (a) | 0 / 15 / 30 / 45 | +0,248 (73) · +0,234 (75) · +0,239 (70) · +0,253 (69) | +0,193 (282) · +0,145 (345) · +0,136 (323) · +0,135 (338) | +28,6 · +30,0 · +30,7 · +28,1 |
| (b) | 0 / 15 / 30 / 45 | +0,076 (119) · −0,037 (104) · +0,025 (106) · +0,118 (103) | +0,184 (337) · +0,172 (440) · +0,113 (411) · +0,115 (405) | +25,3 · +31,5 · +30,9 · +29,4 |
| (c) | 0 / 15 / 30 / 45 | +0,200 (36) · +0,197 (38) · +0,197 (36) · +0,195 (36) | +0,214 (197) · +0,191 (241) · +0,160 (234) · +0,146 (237) | +19,6 · +20,6 · +20,6 · +19,6 |

(a) y (c) salen positivas en las 8 combinaciones de mes y fase, y ganan +20-31 $ por cada 100 $ en dos meses en todas
las fases. La v10 pierde en las 8 de octubre y, en noviembre, solo gana en una fase (la 30, +0,011 %).

### Concentración (aviso)

La moneda que más opera con (a), (b) y (c) es AKE (+0,28/+0,30 % por operación), un memecoin con 4-6 millones de
operaciones al día en noviembre y un tick de ~4 pb. **Sin AKE** siguen positivas en los dos meses, con menos margen
en noviembre:

| | oct | nov |
|---|---|---|
| v10 | 806 · −0,103 % | 1.368 · −0,058 % |
| (a) | 72 · +0,243 % | 198 · +0,059 % |
| (b) | 108 · +0,046 % | 254 · +0,067 % |
| (c) | 36 · +0,197 % | 114 · +0,070 % |

## Cómo se hizo

- **Universo:** 81 perpetuos: los 77 de la grabadora del 15-22/12 más los que operó alguna versión en bk2.
  - **Quité BTC y ETH** (su spread no puede llegar a 12 pb y sus libros pesan GB). Es una desviación pequeña de la regla escrita; la apunto.
  - «Activo ese día» = hay velas de 1 min ese día. 157 monedas-día no existían: AXIS, BTW y STRN antes de su lanzamiento, y KUAISHOU nunca en esos meses.
  - Faltó un archivo de OKX: 0. Las 2.170 monedas-día descargadas tenían los dos archivos de operaciones y el libro.
- **Prefiltro barato** (para el disco y el tiempo; no cambia el resultado):
  - Con velas de 1 min, solo se baja el libro de las monedas-día cuyo volumen de 24 h llega a 5 M$ en algún minuto (1.922), más el día siguiente de cada una (248), por las posiciones que cruzan la medianoche.
  - De esas, si el spread interior no llega nunca a 12 pb, solo se guardan las primeras 4,5 h. Pasa el filtro de 12 pb en 1.150.
  - Los crudos se borraron al convertir. Queda 1,6 GB en `hist2/data/AAAA-MM-DD/INST.npz`: libro por segundo y cada operación.
- **Simulación:** el simulador de `research/mm_replay` con llenado `tick` exacto y la salida de la v10. Los días van encadenados (`Sim.set_dataset`: posiciones, órdenes, pausas y cuenta pasan al día siguiente).
  - El escáner va dentro del simulador, cada 60 s: ≥ 12 pb (≥ 16 en (b) y (c)) y volumen de 24 h de las velas ≥ 5 M$.
  - Sin freno general (como en la rejilla). 4 fases. 16 simulaciones de 61 días: 3 min con 4 procesos.
- **Ticks:** en octubre y noviembre muchos ticks eran **10-100 veces mayores que hoy** (por ejemplo, FET 1e-4 frente a 1e-5, AKE 1e-5 frente a 1e-7).
  - El tick de cada moneda-día se infiere del libro. Solo se acepta si todos los precios de las operaciones del día son múltiplos de él; si no, se usa el de hoy. Hubo 543 monedas-día en 20 monedas con tick distinto del de hoy.
  - **Mi primera corrida aplicaba un tope de ×10 y era errónea.** Con un tick 100 veces más pequeño que el real, cotizaba a precios que no existían; descartada (`hist2/res_v1_tick_mal.pkl`). La tabla de arriba es la corregida.
- **Libro:** lo reconstruye un programa en C++ (`cpp/book.cpp`), comprobado idéntico al lector de Python en un día de O (86.400 de 86.400 segundos iguales).
  - En una versión intermedia del lector rápido de Python encontré y corregí un fallo: al borrar el mejor precio, tomaba un precio nuevo peor. Lo corregí antes de lanzar la descarga.
- **Sesgos conocidos:**
  - El universo se eligió con información de diciembre (lo dice la regla).
  - El llenado supone que somos los primeros en un precio nuevo, como en papel: optimista si en la realidad otros también mejoran el precio. Pesa más en monedas de tick grueso como AKE.
  - Sin funding. Contratos (ctVal) de hoy.

## Lectura

- La v10 tal cual pierde también en octubre y noviembre (−0,12 % y −0,01 % por operación). La caída de diciembre no fue
  mala suerte: no tiene ventaja.
- Exigir que el spread sea grande **comparado con la volatilidad del último minuto** (a) o grande y sin nervios (c) da
  una ventaja que se repite en dos meses que nadie había mirado, con 4 de 4 fases positivas y sustos a la mitad
  (0,8-1,0 % frente a 2,1 %). Pero opera poco: unas 70 operaciones al mes por fase en octubre y unas 320 en noviembre.
  Con la regla fijada no pasa. Con criterios de solo signo y t, pasaría.
- Si el usuario quiere seguir: (1) no cambiar esta regla; (2) proponer una nueva prerregistrada, con diciembre a partir
  del 23-12 y enero, solo para (a) y (c), donde el mínimo de operaciones sea por el total de los dos meses; (3) a la vez,
  lanzar (a) en papel como versión nueva de la familia, sin tocar las que están en marcha, para medirla hacia delante.
  La decisión es del usuario.

## Archivos

`scratchpad/agente_c/research/hist_day.py` (descarga y conversión de un día), `cpp/book.cpp` (lector del libro),
`research/candles.py` (velas → rango y volumen), `research/sim_historia.py` (simulación encadenada y la regla),
`hist2/jobs.json` (universo, monedas-día bajadas y saltadas, con el motivo), `hist2/log.jsonl` (una línea por moneda-día),
`hist2/res.pkl` (todas las operaciones simuladas y la evaluación), `hist2/sim.out`.
Cambios en `research/mm_replay.py` (también en la copia de `agente_c/research/`):
- `Policy.vol_base_bp` para combinar (a) con (b);
- `Sim(vol_from_ext=True)` toma el volumen de 24 h de las velas;
- `Sim.set_dataset()` encadena días;
- `run()` aguanta que falte una moneda un día.

Tests: 10 de 10 pasan.
