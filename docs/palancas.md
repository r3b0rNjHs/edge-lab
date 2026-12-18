# Palancas: las decisiones de base, revisadas (17-12-2026)

**Por qué existe este documento.** Hasta ahora hemos mejorado *lo que ya teníamos* (versiones, filtros, variantes) sin
revisar nunca las decisiones de base: dónde operamos, cuánto pagamos de comisión, qué datos tenemos, en qué
instrumentos podemos operar. La prueba del fallo es Binance: está bloqueado en el contenedor de Claude, y se trató como
un límite del proyecto cuando el VPS podía usarlo desde el primer día. Lo propuso el usuario, no el sistema.

**Regla (Claude e investigador).** Cada palanca tiene un estado y una propuesta. Antes de proponer el siguiente paso,
mira esta lista. El investigador revisa **una palanca en cada tanda** (rotando, la más antigua primero): busca qué ha
cambiado y si hay algo mejor, y lo apunta aquí con la fecha y como idea en `research/ideas.json`. **Un límite del
contenedor no es un límite del proyecto:** si algo está bloqueado desde aquí, se pregunta si el VPS llega.

Las propuestas van de más a menos impacto esperado en la rentabilidad o la autonomía.

## 1. Dónde operamos (exchanges)

| | Hoy | Alternativas | Estado |
|---|---|---|---|
| Papel | OKX en casi todo; Hyperliquid para IBS y Tesla | Binance, Bybit, Bitget, MEXC, Gate | Binance y Bybit responden desde el VPS (200, 17-12) |
| Dinero real | Hyperliquid (API wallet sin retiro) | Binance, Bybit… | Sin mirar qué permite cada uno a residentes en España (MiCA, futuros) |

**Qué se puede usar desde España (búsqueda del 17-12-2026; casi todo son blogs y comparadores, no la CNMV: verificar
en el registro de la CNMV/ESMA antes de meter dinero):**

| Exchange | Desde España | Perpetuos para particulares |
|---|---|---|
| **Binance** | **Cierra las cuentas de España el 31-12-2026**; sin licencia MiCA, desde el 1-7 solo retirar, vender y reducir | No |
| **Bybit** | Bybit EU tiene licencia MiCA (Austria) | **No**: solo contado; los perpetuos necesitan MiFID II, pendiente |
| **MEXC** | Aviso de la CNMV (abril 2024); pidió a los usuarios de la UE retirar antes del 1-7-2026 | No |
| **OKX** | OKX Europe con licencia MiCA (Malta) y en la lista de la CNMV | Con permiso MiFID II, pero con productos propios para la UE («X-Perps» con vencimiento, poco apalancamiento): a comprobar cuáles son |
| **Hyperliquid** | Descentralizado: sin licencia, pero sin aviso de la CNMV y España no está en sus países restringidos | Sí (es lo que ya está preparado para el dinero real) |

Fuentes: [guiafiscal](https://guiafiscal.es/irpf/exchanges-cripto-regulados-espana/) ·
[qualebroker](https://www.qualebroker.com/es/blog/noticias/binance-deja-espana-que-hacer) ·
[comparadorfinanciero](https://comparadorfinanciero.com/blog/mejores-exchanges-cripto) ·
[perpfinder Bybit](https://perpfinder.com/mica/bybit) · [eumica Bybit](https://eumica.com/exchange/bybit) ·
[coinperps MEXC](https://www.coinperps.com/learn/mexc-restricted-countries) ·
[coinperps España](https://www.coinperps.com/learn/best-crypto-exchanges-spain) ·
[airdropalert Hyperliquid](https://airdropalert.com/blogs/hyperliquid-restricted-countries/)

**Consecuencia:** Binance, Bybit y MEXC sirven como **fuentes de datos y de sucesos**, no como sitio donde operar. El papel
debe parecerse a donde se puede cobrar: **Hyperliquid** (y OKX Europe cuando se compruebe qué ofrece).

**Propuestas:**
- **1a. HECHA (17-12): Hyperliquid como exchange de papel para las variantes de sucesos** (parámetro `exchange`):
  los listados y desbloqueos se simularían donde de verdad se podría operar, y Hyperliquid lista muchas monedas
  nuevas pronto. ~~Binance como segundo exchange de papel~~: descartado, no se puede operar desde España.
- **1a-antigua. Binance como segundo exchange de papel** para las variantes de sucesos (parámetro `exchange`): casi 7 de cada
  8 monedas anunciadas por Binance no tienen perpetuo en OKX (§33). Más casos y más volumen.
- **1b. HECHA (17-12):** tabla de arriba. Falta confirmar en el registro de la CNMV qué ofrece OKX Europe.
- **1c. Medir cada estrategia en el exchange donde le sale más barata o tiene más liquidez**, no solo en OKX.

## 2. Comisiones

Nivel base de perpetuos (a comprobar en la web de cada exchange antes de usarlas, cambian a menudo):

| Exchange | Maker | Taker | Notas |
|---|---|---|---|
| OKX | 0,020 % | 0,050 % | Lo que simulamos hoy |
| Hyperliquid | 0,015 % | 0,045 % | Bajan con el volumen; con mucho volumen el maker cobra |
| Binance | 0,020 % | 0,050 % | 10 % de descuento pagando en BNB |
| Bybit | 0,020 % | 0,055 % | |
| MEXC | 0 % (históricamente) | 0,02 % | **No usable desde España** (ver 1b) |

**Por qué importa tanto:** las microtransacciones pagan dos veces la comisión de maker (0,04 %) y por eso exigen un
spread ≥ 12 pb. Con maker a 0 %, el mínimo bajaría mucho y habría muchas más oportunidades; buena parte de las
pérdidas de la v1 y la v2 fueron comisiones. **Propuesta 2a (cambiada tras 1b):** MEXC queda fuera. La vía es
Hyperliquid: maker 0,015 % y bajando con volumen. Microtransacciones en papel con precios y comisiones de Hyperliquid.

## 3. Datos

| | Hoy | Hueco |
|---|---|---|
| Historial para probar ideas | OKX, Hyperliquid, DefiLlama, CoinGecko, Coinbase, **Binance y Bybit (archivos públicos)** | — (los anuncios de Bybit los recoge el VPS cada noche) |
| En vivo (VPS) | OKX (WebSocket), Hyperliquid, anuncios de Binance, Coinbase, Bybit | — |

**3a. HECHA (17-12), sin relevo por el VPS:** las APIs de Binance y Bybit están bloqueadas en el contenedor, pero sus
**archivos públicos no**: `data.binance.vision` (1.094 perpetuos de Binance, también los retirados: velas de 1 m a 1 d,
funding…) y `public.bybit.com` (todas las operaciones de cada perpetuo de Bybit, por día). `research/externos.py` los
descarga con caché: `binance_symbols`, `binance_klines`, `binance_funding`, `bybit_trades`. La lista de anuncios de Bybit no
tiene archivo: la recoge el VPS cada noche (`research/recolectar.py bybit-anuncios`, en `edge-lab-backup/externos/`)
y se lee con `bybit_announcements`.

## 4. Qué instrumentos

| Hoy | Alternativas vistas |
|---|---|
| Perpetuos cripto; perpetuos de acciones en Hyperliquid (IBS Intel, Corea, Tesla) | Bybit lista perpetuos «TradFi» nuevos (IVV, KRE, platino, paladio, cobre, gas natural… vistos el 17-12) |

**Propuesta 4a:** IBS y RSI(2) funcionan en índices y acciones (§12, §22). Ampliar la idea pendiente `ibs-more-hl` a
todo lo que Hyperliquid liste de acciones, índices y materias primas. Los TradFi de Bybit y Binance no se pueden operar
desde España (1b).

**4a, primer paso (17-12):** xyz:SMH pasa (RESULTS §40) y queda en papel como `ibs_hl_smh`. Ronda 4 del escáner (RESULTS §41): 4 robustas nuevas en papel (IBS SOXL, IBS Alibaba, VIX alto en SOXL y en Lumentum). Las materias primas, XLE y TLT ya fallaron en la ronda 2. Divisas con datos limpios de Dukascopy: nada (§43). Deriva nocturna en perpetuos: nada (§42). **4a cerrada** el 18-12-2026: 5 estrategias nuevas en papel (SMH, SOXL, Alibaba, VIX alto en SOXL y Lumentum).

## 5. El dinero que no trabaja

En papel no cuenta; con dinero real, el capital parado en el exchange no gana nada. Toda estrategia debe ganar más que
la alternativa sin riesgo (Letras del Tesoro, ~2-3 %). **Propuesta 5a:** cuando haya dinero real, que la parte sin
usar rinda algo (si el exchange lo permite sin riesgo de contraparte añadido) y que el panel compare cada estrategia
con ese mínimo.

## 6. Quién propone

| Hoy | Hueco |
|---|---|
| Investigador dos veces al día; Claude cuando el usuario pregunta | Nadie revisaba las decisiones de base |

**Arreglado con este documento** y con el paso «revisar una palanca» en `docs/investigador/INSTRUCCIONES.md`.

## Registro de revisiones

| Fecha | Palanca | Qué se vio | Qué se propuso |
|---|---|---|---|
| 17-12-2026 | Todas | Primera versión, tras el aviso del usuario sobre Binance | 1a, 1b, 2a, 3a, 4a, 5a |
| 17-12-2026 | 3 | Los archivos públicos de Binance y Bybit se descargan desde el contenedor | 3a hecha con `research/externos.py`, sin relevo |
| 17-12-2026 | 1 y 2 | Binance cierra en España el 31-12; Bybit EU sin perpetuos; MEXC fuera; OKX Europe con MiCA y MiFID II; Hyperliquid usable | 1a y 2a pasan a Hyperliquid |
