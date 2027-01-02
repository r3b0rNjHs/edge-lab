# Qué datos tenemos y dónde (inventario, 1-1-2027)

Petición del usuario (1-1-2027): «comprueba qué datos tenemos ya grabados en todo nuestro sistema… por si vamos a estar volviendo a
descargar datos que ya tenemos».

**Regla:** antes de descargar o grabar algo, mirar aquí. Al descargar o grabar algo nuevo, apuntarlo aquí en el mismo commit
(sección que toque) con qué es, fechas, dónde está y qué script lo rehace. Las fechas de inicio de cada grabadora del bot van también en
`edge_lab/registry.py` (`DATA`).

Hay cinco sitios, de más duradero a menos:

| Sitio | Dura | Tamaño (1-1-2027) |
|---|---|---|
| **edge-lab-backup** (repositorio privado en GitHub) | siempre | 2,9 GB |
| **`research/datos/`** (en el repositorio del bot, llega también al VPS) | siempre | ~1,3 MB |
| **VPS** (`/home/deploy/...`) | mientras no se borre; la grabadora guarda 120 días (`EDGE_RETENTION_DAYS`) | 76,9 GB de disco, 16,9 libres |
| **Cola de trabajos en marcha** (VPS → `edge-lab-backup/investigacion/<id>/` al acabar) | al acabar se sube | — |
| **Contenedor de Claude** (`/tmp/...`) | **se pierde** cuando se cierra la sesión | ~23 GB |

## 1. edge-lab-backup (duradero)

Clon en el contenedor: `/home/user/edge-lab-backup` (`git pull` antes de usarlo). Lo escriben solo el VPS (copia nocturna,
`deploy/backup.sh`, y el agente, `deploy/agente.sh`): **no empujar ahí desde otro sitio**, que la copia del VPS fallaría.

| Carpeta | Qué es | Desde – hasta | Rehacerlo / leerlo |
|---|---|---|---|
| `ledger/` (54 MB) | Registro del bot en texto SQL: cuentas, capital, llenados, operaciones, eventos, kv (primas, Corea, tokens, atascos…) | 14-12-2026 → cada noche | `python research/investigador/datos.py ../edge-lab-backup data` |
| `news/` | Noticias, anuncios y calendario macro | 14-12-2026 → cada noche | igual |
| `brain/` | Oportunidades del cerebro en vivo, un .csv.gz por día | 17-12-2026 → cada noche | igual |
| `state/state.json` | Última foto del panel | la de anoche | igual |
| `audit/` | Auditoría nocturna (.md y .json) | 16-12-2026 → cada noche | — |
| `externos/grabadora/` (1,3 GB) | **La grabadora de mercado del bot**, un SQLite por día (xz; > 90 MB en trozos `.part00`, `.part01`: `cat` y `xz -d`). Tablas: `bbo_1s` (mejor precio cada s), `trades_1s`, `book5_1s` (5 niveles), `liquidations`, `funding`, `oi_5m`, `scanner_1m`, `hl_ctx_1m`, `hl_spread`, `xperp_spread`. Qué monedas y desde cuándo cada tabla: `edge_lab/registry.py` → `DATA` | 14-12-2026 → ayer (el agente copia cada día cerrado a la 01:00 UTC) | — |
| `externos/leadlag/` (116 MB) | Binance frente a OKX al cuarto de segundo (`edge_lab/leadlag.py`), monedas en `coins.json` | 27-12-2026 → ayer | — |
| `externos/fx/` (28 MB) | Divisas de Dukascopy por año (EURUSD, USDJPY…) | 2004 → 2026 | `research/recolectar.py dukascopy-fx` (cada noche) |
| `externos/gdelt_tono.csv` | Tono diario de las noticias (GDELT) | 01-06-2017 → cada noche | `research/recolectar.py gdelt-tono` |
| `externos/bybit_anuncios.jsonl` | Anuncios de Bybit (altas, retiradas) | histórico → cada noche | `research/recolectar.py bybit-anuncios` |
| `externos/upbit_avisos.jsonl` | Avisos de Upbit | histórico → cada noche | `research/recolectar.py upbit-avisos` |
| `externos/bls_fechas.csv` | Fechas de los datos de empleo e inflación de EE. UU. | 2015 → | — |
| `investigacion/<id>/` | Lo que deja cada trabajo de la cola (resúmenes, no los datos grandes). Con datos: `rpi-grabar-1` y `-2` (órdenes RPI ocultas de las X-Perps, 30-12-2026, `rpi_*.jsonl.gz`) | — | el script de cada trabajo |

## 1b. research/datos/ (duradero)

Datos pequeños que tardan en rehacerse, con su lista en `research/datos/LEEME.md`: compras de cazar mechas con contexto (2020-26),
la cartera de las 7 acciones día a día, la micro v16 día a día por tramo, la DVOL horaria de BTC y el precio de BTC por horas de OKX (06-2026 → 01-2027, `btc_1h_okx.txt.gz`, 02-01-2027). Se usan pasando `research/datos` como carpeta.

## 2. VPS (duradero mientras no se borre)

| Dónde | Qué es | Notas |
|---|---|---|
| `~/edge-lab/data/ledger.sqlite`, `news.sqlite`, `brain/memory.sqlite` | Lo mismo que `ledger/`, `news/` y `brain/` de la copia, pero al segundo | La copia es de cada noche |
| `~/edge-lab/data/market/AAAA-MM-DD.sqlite` (5,3 GB) | La grabadora de hoy y de los últimos días | Guarda 120 días; los días cerrados ya están en la copia |
| `~/edge-lab/data/leadlag/` | Binance-OKX de hoy | Igual |
| `~/agente/datos/historia/<tramo>/` (23,6 GB) | **Historial del simulador de la micro** (`research/mm_replay/montar.sh`): operaciones y libro de OKX por moneda-día con ≥ 1 M$, velas de 1 min (`candles_ext.pkl`), tamaños de contrato | Tramos montados: `sep` (agosto-septiembre, 16.079 moneda-días, 7,2 GB), `on` (octubre-noviembre) y `dic` (diciembre 2026). **`jj` (10-06 a 31-07) está a medias** (868 de 13.300 moneda-días el 02-01 a las 05:10; lo completa `montar-jj-d`, con 2 a la vez, ~04-01; lo hecho no se repite). Ojo: una simulación con jj en el VPS antes de eso usa solo una parte. El jj completo está también en el contenedor de Claude (`agente_c/hist7/`), pero se pierde al cerrar la sesión y no se puede subir al VPS (6,8 GB): por eso el VPS lo vuelve a montar. **Los tramos NO traen las velas de BTC** (el `candles_ext.pkl` de jj tiene 421 monedas sin BTC: comprobado el 02-01; BTC por horas en `research/datos/btc_1h_okx.txt.gz`) |
| `~/agente/trabajos/<id>/` (1,3 GB) | Trabajos de la cola: su salida completa | Lo < 90 MB se sube a `investigacion/<id>/` |

## 3. Grabándose ahora en la cola (se sube al acabar a `investigacion/<id>/`)

| Trabajo | Qué graba | Desde | Hasta |
|---|---|---|---|
| `lighter-libro-1` | Libro de Lighter cada minuto (IBS, mechas, micro; §213) | 01-01-2027 11:00 | +7 días |
| `mercados-1` | Spreads de otros mercados (`research/mercados_spread.py`) | 31-12-2026 03:50 | +48 h |
| `rpi-grabar-3` | Órdenes RPI ocultas de las X-Perps (§178) | 30-12-2026 18:03 | +120 h |
| `opciones-libro-1` | Opciones de OKX Europe en USDC: precios, volatilidad implícita y operaciones cada 1-2 min (§220) | en cuanto haya hueco (01-01-2027) | +14 días |

## 4. Contenedor de Claude (SE PIERDE al cerrar la sesión)

Carpeta de trabajo de esta sesión: `/tmp/claude-0/s/497661298088/scratchpad`. **Nada de esto es duradero.** Repasado el 02-01-2027: mucho de lo
que había se borró el 01-01 al quedarse sin disco. Lo marcado con ★ ya está guardado en `research/datos/`.

| Datos | Fechas | ¿Sigue ahí? | Rehacer con |
|---|---|---|---|
| **Tramo jj completo del simulador** (`agente_c/hist7/`, 6,8 GB, con `candles_ext.pkl`) | 10-06 a 31-07-2026 | sí | `research/mm_replay/montar.sh jj …` (el VPS lo vuelve a montar: `montar-jj-f`, 02-01; jj-d y jj-e murieron por memoria) |
| Funding de Binance, 16 monedas (`data/`, 254 zip) | 01-2020 → 11-2026 | sí | `research/externos.py` |
| Operaciones sueltas de OKX y Binance (`dl_okx/`, `dl_bn/`, `okxeur/`), milisegundos de Binance (`bn/`, `adelanto_ms/`) | diciembre 2026 | sí | los scripts de §145 y §176 |
| ★ Precio de BTC por horas de OKX (`btc1h/`) | 06-2026 → 01-2027 | sí | API pública de OKX (`history-candles`) |
| Velas de 1 min de Binance, 20 monedas (`mechas_hist/`, `mechas_datos/`) y 14 monedas (`mechas_2020/`) | 2020 → 12-2026 | **no** | `research/cazar_mechas.py` (archivos de data.binance.vision) |
| Velas de 1 min de OKX, 23 monedas (`mechas_okx/`) | 2023 → 12-2026 | **no** | igual (archivos públicos de OKX) |
| ★ Compras de cazar mechas con su contexto (`lev_*_ctx.npz`) | 2020-2026 | en `research/datos/` | `research/mechas_apalancadas.py` |
| Velas de 1 h y 1 d de Binance (`/tmp/externos`) | varias | **no** | `research/externos.py` |
| Velas de 1 h de los 947 perpetuos USDT de Binance, también retirados (cierre y volumen, un npz por moneda, 193 MB, `scratchpad/bn1h/npz`) | 01-2020 → 12-2026 | **no** (contenedor de Claude, 02-01-2027) | `python research/btc_caida.py bajar DIR` (~30 min) |
| Índices de bolsa de Dukascopy (`hdidx/`, `hdidx2/`) | 2010 → 11-2026 | **no** | `research/indices_intradia.py` |
| Dos días de la grabadora (`grab/`), interés abierto de Binance (`bnoi/`), desbloqueos (`unlocks/`, `unl/`) | diciembre 2026 | **no** | los días de la grabadora están en la copia; el resto, los scripts de §95 |
| Contado de Binance de 15 monedas con ancla, velas de 1 min (investigador, 02-01-2027) | 01-2020 → 11-2026 | **no** (contenedor del investigador) | `research/ancla_despegue.py bajar` (~30 s) |
| Señales de mecha de las 60 maduras (investigador, 02-01-2027) | 01-2021 → 12-2022 | **no** (contenedor del investigador) | `research/mechas_cierre.py bajar` (~2 min) |

## 5. Lo que NO tenemos (por si hace falta)

- El tramo `jj` completo en el VPS (hasta que acabe `montar-jj-f`, lanzado el 02-01).
- **El tramo de enero del simulador** (véase §6, hueco 1).
- Precios reales de opciones de OKX del pasado: solo desde `opciones-libro-1` (01-01 → 15-01). Del pasado, solo la DVOL de Deribit.
- La grabadora del bot no se guardaba antes del 14-12-2026.
- Lighter: solo desde `lighter-libro-1` (01-01-2027).
- Precio de las X-Perps por debajo del segundo: la grabadora guarda cada segundo (`bbo_1s`); el cuarto de segundo (`leadlag`) es Binance frente a OKX global.
- Velas de precio de marca de OKX.
- La lista diaria de instrumentos de Kraken y del contado de OKX Europe (para ver qué se retira y cuándo).

## 6. Qué datos necesita cada tarea e idea pendiente (02-01-2027, petición del usuario)

Petición del usuario (02-01-2027): «que asignes los datos que ya tenemos descargados… y también lo que no tienen, para tenerlo en cuenta»,
para no bajar dos veces lo mismo ni dar por hecho un dato que no existe.

- **Cada idea abierta de `research/ideas.json` lleva un campo `datos`** con `usa` (lo que ya tenemos y dónde) y `falta` (lo que no hay y cómo
  se consigue). Es obligatorio en las ideas pendientes, en prueba o reabiertas (`edge_lab/ideas.py`; sin él no pasan los tests). Al apuntar
  una idea, rellenarlo mirando este archivo. Las que están en papel usan el registro del bot (`ledger`).
- Las tareas del ROADMAP que no son una idea van en la tabla de abajo.

### Huecos: lo que falta y de qué depende

| # | Falta | Lo necesitan | Cómo y cuándo |
|---|---|---|---|
| 1 | **Tramo de enero del simulador** (24-12-2026 → 25-01-2027). Nadie lo tenía previsto en la cola | `mm-spread-estable`, `mm-aparcar`, `mm-liq-previa`, `mm-v16-spread-16` (pruebas de verdad de ~27-01), `mm-dias-frenesi`, el tope de aparcadas por lado, `mm-sim-calibrar` (24-12 → 05-01) | `research/mm_replay/montar.sh ene 2026-12-24 …` en la cola. Necesita dos días después del último día: una primera parte hasta el 05-01 a partir del **07-01** (calibrar) y el resto hasta el 25-01 a partir del **28-01** (lo hecho no se repite). Apuntado en el calendario |
| 2 | Tramo jj completo en el VPS | `mm-sim-comision-cero`, `mm-exposicion-btc`, `escaner-llenables`, `escaner-volumen-reciente`, `mm-cola-tamano`, `mm-capas-tamano`, `hermanas-sector` | en el contenedor ya está completo (`agente_c/hist7`); en el VPS, `montar-jj-f` desde el 02-01 |
| 3b | Velas de 1 min de Binance 2024-2026: BTCUSDT entero y las 19 de cazar mechas en los días de caída de BTC (§236) | `btc-caida-minutos` | bajadas el 02-01 a `$S/bn1m` (1,1 GB, solo en el contenedor; se vuelven a bajar con `research/btc_caida_minutos.py`) |
| 3 | Velas de 1 min de Binance y OKX de cazar mechas (se borraron del contenedor el 01-01) | `mechas-a-mercado`; `mechas-filtro-manias` si los npz no traen la subida de 24 h; `seguro-caida-general` (BTC por minutos: no está en los tramos) | archivos públicos (`research/cazar_mechas.py`, `research/mechas_mercado.py`); bajarlas solo cuando toque esa prueba, y guardar el resultado pequeño en `research/datos/` |
| 4 | Velas de precio de marca de OKX | `mechas-precio-marca` | API pública de OKX (`mark-price-candles`), solo los días de desplome de §212 |
| 5 | Ratio largo/corto de OKX (rubik) en cada entrada de s010-s015 | `posicion-filtro-euforia` | hoy el bot solo lo lee cuando entra una variante con el filtro (s016, s017). Mirar en la documentación de OKX cuánto histórico diario da su API; si no llega, grabarlo cada día para todas las monedas |
| 6 | Lista de sectores por moneda (IA, memes, capa 1…) | `hermanas-sector` | escribirla a mano antes de mirar (no se descarga) |
| 7 | Precio de las X-Perps a los 0,3, 1 y 3 s de cada mecha | la tarea de §223 | que el papel de cazar mechas lo apunte al llenarse (el WebSocket ya lo da); la grabadora va por segundos |
| 8 | Lista diaria de instrumentos de Kraken y del contado de OKX Europe | «Retirados en Kraken y en el contado» | grabarla cada día (API pública de instrumentos); sin ella solo se ve lo que hay hoy |
| 9 | Cuenta de papel de Interactive Brokers | `funding-fx-cubierto` | no es un dato: hace falta abrirla |
| 10 | Datos que aún se están grabando | `lighter-coste-cero` (08-01), opciones (15-01), `mm-rpi-oculto` (04-01), `mm-mas-mercados` (terminado, a la copia) | la cola; al acabar, en `investigacion/<id>/` |

### Tareas del ROADMAP que no son una idea

| Tarea | Usa (ya lo tenemos) | Falta |
|---|---|---|
| s006 y s014: ¿torneo o 17-02? · funding extremo (17-02) · s007 y s008 · Corea (15-03) | registro del bot (`ledger`): papel de cada variante; kv de Corea | — |
| Sequía de monedas en OKX global · Volumen de la v14 en X-Perps | grabadora (`scanner_1m`, `xperp_spread`, copia) | — |
| Vigilar si cazar mechas se queda sin saldo · ¿Cómo repartir el saldo? · ¿Hace falta más saldo? · `real-aparcadas-diario` | registro del bot: real y espejo (contador `sin_saldo`), diario del módulo real, `state.json` | unos días más de real |
| ¿Cazar mechas sin órdenes puestas? (§221-§223) | compras de cazar mechas (`research/datos/lev_*_ctx.npz`) | hueco 7 |
| 29-01: ¿el seguro de la v23 al real? | registro del bot: v23, v23_xp, v16_xp | — |
| Plan maestro · Apalancar las 7 de acciones · Bajar la probabilidad de perderlo todo | `research/datos/` (acc15, v16_daily, lev_*_ctx, DVOL) | — |
| Opciones en OKX Europe | `opciones-libro-1` (cola, hasta el 15-01) | — |
| Vigilar la selección adversa | auditoría (copia `audit/`), grabadora | — |
| Flaquezas del real: medida (4) | registro del bot (real, espejo y v16_xp desde el 01-01 12:29) y grabadora del VPS (precio segundo a segundo de las X-Perps); `seleccion-real-1` deja su resultado en la copia, `investigacion/seleccion-real-1/` | — |
| Entrada con el libro en contra (`mm-entrada-libro`, §233) | registro del bot y grabadora del VPS (`bbo_1s` y `book5_1s` de las X-Perps); resultado en la copia, `investigacion/entrada-libro-1/` | operaciones de las X-Perps (`trades_1s`): se graban desde el 02-01-2027 (antes no), para repetirla con las variables de flujo el 16-01 |
| Flaquezas del real: lote más pequeño (5) e interés abierto (6) | registro del bot: real, espejo y xp6 (contador `sin_saldo`) | (6): el interés abierto de las X-Perps no se graba; habría que añadirlo a la grabadora |
| Lighter, comisión 0 | `lighter-libro-1` (cola, hasta el 08-01) | — |
| Retirados en Kraken y en el contado | — | hueco 8 |
| Días de frenesí · Tope de aparcadas por lado · Calibrar el simulador | historial del simulador (VPS) | hueco 1 |
| Aviso de desplomes con los datos nuevos (finales de enero) | grabadora (liquidaciones, `book5_1s`, desde 26-12) y `leadlag` (desde 27-12) | — |
| Latencia con OKX en un momento movido · Spread de las acciones con la bolsa abierta | se mide en el momento (`research/okx_latencia.py`, `research/spread_acciones.py`) | — |
| Horas de datos de EE. UU. · Volatilidad como filtro · Avisos de Upbit como filtro | registro del bot (meses de operaciones), `externos/bls_fechas.csv`, avisos de Upbit (copia) | meses de 2027 |
| Revisiones del 13-01 al 26-01 (CNPY, POPCAT, INIT, BANANA, v12, v13, v14…) | registro del bot y grabadora de esos días (copia) | — |
| Repeticiones de 12-2027 y 12-2028 (`mechas-arriba`, `funding-hl-lighter`, `vix-curva-invertida`, …) | — | se bajan entonces: meses nuevos de los archivos públicos o de las APIs |
| 06-2027, HLP (`research/fondos_hl.py`) | — | API de Hyperliquid en el momento |
