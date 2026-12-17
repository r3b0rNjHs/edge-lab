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

**Propuestas:**
- **1a. Binance como segundo exchange de papel** para las variantes de sucesos (parámetro `exchange`): casi 7 de cada
  8 monedas anunciadas por Binance no tienen perpetuo en OKX (§33). Más casos y más volumen.
- **1b. Comprobar qué exchanges son legales y usables desde España** para dinero real, con futuros. Tabla con
  fecha y fuente. Sin esto, una ventaja encontrada en otro exchange no se puede cobrar.
- **1c. Medir cada estrategia en el exchange donde le sale más barata o tiene más liquidez**, no solo en OKX.

## 2. Comisiones

Nivel base de perpetuos (a comprobar en la web de cada exchange antes de usarlas, cambian a menudo):

| Exchange | Maker | Taker | Notas |
|---|---|---|---|
| OKX | 0,020 % | 0,050 % | Lo que simulamos hoy |
| Hyperliquid | 0,015 % | 0,045 % | Bajan con el volumen; con mucho volumen el maker cobra |
| Binance | 0,020 % | 0,050 % | 10 % de descuento pagando en BNB |
| Bybit | 0,020 % | 0,055 % | |
| MEXC | 0 % (históricamente) | 0,02 % | A comprobar, también si es legal en España |

**Por qué importa tanto:** las microtransacciones pagan dos veces la comisión de maker (0,04 %) y por eso exigen un
spread ≥ 12 pb. Con maker a 0 %, el mínimo bajaría mucho y habría muchas más oportunidades; buena parte de las
pérdidas de la v1 y la v2 fueron comisiones. **Propuesta 2a:** una versión de microtransacciones en papel con las
comisiones de un exchange de maker 0 %, solo si 1b lo confirma como usable.

## 3. Datos

| | Hoy | Hueco |
|---|---|---|
| Historial para probar ideas | OKX, Hyperliquid, DefiLlama, CoinGecko, Coinbase | Binance y Bybit bloqueados en el contenedor del investigador |
| En vivo (VPS) | OKX (WebSocket), Hyperliquid, anuncios de Binance, Coinbase, Bybit | — |

**Propuesta 3a (la más importante para la autonomía): que el VPS descargue lo que el investigador no puede** (velas,
funding e historial de anuncios de Binance y Bybit) y lo deje en `edge-lab-backup`, que el investigador ya lee.
Así las ideas de Binance y Bybit también se pueden probar con historial, no solo hacia delante.

## 4. Qué instrumentos

| Hoy | Alternativas vistas |
|---|---|
| Perpetuos cripto; perpetuos de acciones en Hyperliquid (IBS Intel, Corea, Tesla) | Bybit lista perpetuos «TradFi» nuevos (IVV, KRE, platino, paladio, cobre, gas natural… vistos el 17-12) |

**Propuesta 4a:** IBS y RSI(2) funcionan en índices y acciones (§12, §22). Ampliar la idea pendiente `ibs-more-hl` a
los perpetuos TradFi de Bybit y Binance, si 1b los permite y hay historial suficiente (3a).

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
