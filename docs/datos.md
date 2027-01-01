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
la cartera de las 7 acciones día a día, la micro v16 día a día por tramo y la DVOL horaria de BTC. Se usan pasando `research/datos` como carpeta.

## 2. VPS (duradero mientras no se borre)

| Dónde | Qué es | Notas |
|---|---|---|
| `~/edge-lab/data/ledger.sqlite`, `news.sqlite`, `brain/memory.sqlite` | Lo mismo que `ledger/`, `news/` y `brain/` de la copia, pero al segundo | La copia es de cada noche |
| `~/edge-lab/data/market/AAAA-MM-DD.sqlite` (5,3 GB) | La grabadora de hoy y de los últimos días | Guarda 120 días; los días cerrados ya están en la copia |
| `~/edge-lab/data/leadlag/` | Binance-OKX de hoy | Igual |
| `~/agente/datos/historia/<tramo>/` (23,6 GB) | **Historial del simulador de la micro** (`research/mm_replay/montar.sh`): operaciones y libro de OKX por moneda-día con ≥ 1 M$, velas de 1 min (`candles_ext.pkl`), tamaños de contrato | Tramos montados: `sep` (agosto-septiembre, 16.079 moneda-días, 7,2 GB), `on` (octubre-noviembre) y `dic` (diciembre 2026). **`jj` (10-06 a 31-07) está a medias: 448 de 13.300 moneda-días** (`montar-jj-b` se paró el 30-12; lo completa `montar-jj-c`, en la cola). Ojo: una simulación con jj en el VPS usa solo ese 3 %. El jj completo solo estuvo en el contenedor de Claude (`agente_c/`) |
| `~/agente/trabajos/<id>/` (1,3 GB) | Trabajos de la cola: su salida completa | Lo < 90 MB se sube a `investigacion/<id>/` |

## 3. Grabándose ahora en la cola (se sube al acabar a `investigacion/<id>/`)

| Trabajo | Qué graba | Desde | Hasta |
|---|---|---|---|
| `lighter-libro-1` | Libro de Lighter cada minuto (IBS, mechas, micro; §213) | 01-01-2027 11:00 | +7 días |
| `mercados-1` | Spreads de otros mercados (`research/mercados_spread.py`) | 31-12-2026 03:50 | +48 h |
| `rpi-grabar-3` | Órdenes RPI ocultas de las X-Perps (§178) | 30-12-2026 18:03 | +120 h |
| `opciones-libro-1` | Opciones de OKX Europe en USDC: precios, volatilidad implícita y operaciones cada 1-2 min (§220) | en cuanto haya hueco (01-01-2027) | +14 días |

## 4. Contenedor de Claude (SE PIERDE al cerrar la sesión)

Carpeta de trabajo de esta sesión: `/tmp/claude-0/s/497661298088/scratchpad` y la caché `/tmp/externos`. **Nada de esto es duradero.**
Todo es público y se vuelve a bajar con el script de la última columna; lo marcado con ★ ya está guardado en `research/datos/` (1-1-2027).

| Datos | Fechas | Rehacer con |
|---|---|---|
| Velas de 1 min de Binance, 20 monedas (`mechas_hist/`, `mechas_datos/`) | 01-2023 → 12-2026 | `research/cazar_mechas.py` (archivos de data.binance.vision) |
| Velas de 1 min de Binance, 14 monedas (`mechas_2020/`) | 01-2020 → 12-2022 | igual |
| Velas de 1 min de OKX, 23 monedas (`mechas_okx/`) | 01-01-2023 → 30-12-2026 | igual (archivos públicos de OKX) |
| ★ Compras de cazar mechas con su contexto (`lev_okx_ctx.npz`, `lev_bnhist_ctx.npz`, `lev_bn2020_ctx.npz`) | 2020-2026 | `research/mechas_apalancadas.py` |
| Funding de Binance, 16 monedas (`data/`) | 01-2020 → 11-2026 | `research/externos.py` |
| Velas de 1 h y 1 d de Binance, todas (`/tmp/externos`, 2 GB) | varias | `research/externos.py` (su caché) |
| Índices de bolsa de Dukascopy (`hdidx/`, `hdidx2/`): Nasdaq 100, S&P 500, DAX, Eurostoxx, FTSE, Nikkei | 2010 → 11-2026 | `research/indices_intradia.py` |
| ★ Rentabilidad diaria de las 7 acciones (`acc15.csv`) | 2011 → 30-12-2026 | `research/contra_mantener.py` |
| ★ Resultado diario de la v16 por tramo (`v16_daily.json`) | jj, sep, on, dic de 2026 | el simulador (`research/mm_dinamica/`) |
| ★ DVOL y precio horario de BTC de Deribit (`deribit_dl/btc_dvol_1h.json`) | 04-2021 → 01-2027 | `research/opciones_put_spread.py bajar` |
| **Tramo jj completo del simulador** (`agente_c/hist7/`, 6,8 GB; enlazado en `datos_sim/historia/jj`) | 10-06 a 31-07-2026 | `research/mm_replay/montar.sh jj …` |
| Tramos dic, on y sep del simulador (`datos_sim/historia/<tramo>`), montándose desde el 01-01-2027 para las pruebas de capital y comisión cero (decisión del usuario); tras simular cada uno se borran sus datos en bruto | 2026 | `sims_locales/todo.sh` |
| Resultados de esas pruebas (`sims_locales/cap/`, `sims_locales/com/`: operaciones simuladas) | 2026 | los mismos |
| Dos días de la grabadora (`grab/`), operaciones sueltas de OKX y Binance (`dl_okx/`, `dl_bn/`, `okxeur/`), milisegundos de Binance (`bn/`, `adelanto_ms/`), interés abierto de Binance (`bnoi/`), desbloqueos de tokens (`unlocks/`, `unl/`) | diciembre 2026 | los scripts de §145, §176 y §95 |

## 5. Lo que NO tenemos (por si hace falta)

- El tramo `jj` completo en el VPS (hasta que acabe `montar-jj-c`).

- Precios reales de opciones de OKX del pasado: solo desde que corra `opciones-libro-1`. Del pasado solo la DVOL de Deribit (arriba).
- La grabadora del bot no se guardaba antes del 14-12-2026.
- Lighter: solo desde `lighter-libro-1` (01-01-2027).
