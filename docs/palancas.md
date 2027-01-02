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
| Dinero real | Hyperliquid (API wallet sin retiro) y **OKX Europe** (cuenta abierta y clave sin retiro atada a la IP del VPS, 18-12; en ensayo) | Kraken (195 perpetuos, MiFID), Coinbase (cuenta pendiente) | Mirado (tabla de abajo, revisada el 21-12) |

**Qué se puede usar desde España (búsqueda del 17-12-2026; casi todo son blogs y comparadores, no la CNMV: verificar
en el registro de la CNMV/ESMA antes de meter dinero):**

| Exchange | Desde España | Perpetuos para particulares |
|---|---|---|
| **Binance** | **Cierra las cuentas de España el 31-12-2026**; sin licencia MiCA, desde el 1-7 solo retirar, vender y reducir | No |
| **Bybit** | Bybit EU tiene licencia MiCA (Austria) | **No**: solo contado; los perpetuos necesitan MiFID II, pendiente |
| **MEXC** | Aviso de la CNMV (abril 2024); pidió a los usuarios de la UE retirar antes del 1-7-2026 | No |
| **OKX** | OKX Europe con licencia MiCA (Malta) y en la lista de la CNMV | Con permiso MiFID II, pero con productos propios para la UE («X-Perps» con vencimiento, poco apalancamiento): a comprobar cuáles son |
| **Hyperliquid** | Descentralizado: sin licencia, pero sin aviso de la CNMV y España no está en sus países restringidos | Sí (es lo que ya está preparado para el dinero real) |
| **Kraken** (añadido el 19-12, pregunta del usuario) | Kraken tiene MiCA; los derivados los da *Payward Europe Digital Solutions (CY) Ltd*, CySEC licencia 342/17 (MiFID II) | **Sí: 195 perpetuos de verdad** (API pública comprobada el 19-12). Comisiones de Kraken Pro/API 0,02 % maker y 0,05 % taker (como OKX), bajando con volumen hasta pagar al maker; la app «Consumer» cobra 0,25 %. 13 cumplían la regla del gemelo de X-Perps (≥ 12 pb y ≥ 0,5 M$/día) en una foto. **Confirmado por el usuario en la CNMV el 19-12-2026:** «Empresa de Servicios de Inversión del EEE en Libre Prestación», n.º de registro oficial **4474**, desde el 05-01-2018, país de origen Chipre. Ojo: «PAYWARD LTD (CLONE)» en la misma búsqueda es un aviso contra impostores, no Kraken |
| **Coinbase** (19-12; revisado el 21-12) | **MiCA confirmado en el registro oficial de ESMA** (CASPS.csv, 21-12-2026): *Coinbase Luxembourg S.A.*, CSSF, autorizada el 20-06-2025, con pasaporte a **ES** (custodia, cambio cripto-dinero y cripto-cripto, órdenes) | Los futuros los da otra sociedad: *Coinbase Financial Services Europe Ltd.* (CySEC, licencia 374/19, MiFID II), «perpetuos de estilo» a 5 años con funding cada hora y fechados, hasta 10×, en **26 países** desde el 9-3-2026. La lista de los 26 no se publica. **21-12: el usuario la encontró en el buscador de la CNMV** («COINBASE FINANCIAL SERVICES EUROPE LTD» aparece; también «Coinbase Luxembourg S.A.»). **Ficha confirmada el 21-12:** «Empresa de Servicios de Inversión del EEE en Libre Prestación», n.º de registro oficial **4854**, desde el 23-10-2019, país de origen Chipre (lo mismo que Kraken, n.º 4474). La API pública de Coinbase (`/api/v3/brokerage/market/products?product_type=FUTURE`) lista 175 futuros, todos del mercado estadounidense CDE (perpetuos «a 2089» de acciones: PFE, INTC, NVDA, MU, TSLA…; y de BTC y ETH): **no se sabe si los clientes de la UE ven los mismos**. Ojo: «COINBASE LIMITED (CLONE)» y «WWW.COINBASELIMITED.COM (CLONE)» son avisos contra impostores |
| **Bitpanda, Bit2Me** (19-12) | MiCA (Bit2Me inscrito en la CNMV) | No: solo contado, según comparadores |
| **Bitget** (19-12) | Pidió MiCA en Austria (06-2026) | **No**: sus condiciones excluyen a residentes en España de los futuros |
| **Crypto.com** (19-12; revisado el 21-12) | **MiCA confirmado en el registro oficial de ESMA**: *Foris DAX MT Limited*, MFSA (Malta), autorizada el 27-01-2025, con pasaporte a **ES** | Su permiso MiFID II (compró *A.N. Allnew Investments*, CySEC, 21-05-2025) es para derivados a **profesionales e institucionales**, según la prensa; para un particular español: no consta. **Buscado por el usuario en la CNMV el 22-12: «A.N. Allnew Investments» no aparece** (no está notificada para prestar servicios de inversión en España). Conclusión: Crypto.com sirve para el contado (MiCA), no para derivados desde España. Cuatro preguntas: (1) el contado sí vale para estrategias de contado, como Coinbase u OKX Europe; (2) sus datos y altas pueden servir de suceso; (3) no aplica; (4) revisar si la notifica más adelante (próxima revisión de la palanca 1) |

**Ojo con el apalancamiento en España (19-12):** según un comparador, la circular C785 de CySEC (10-06-2026) recoge que la
CNMV trata los perpetuos vendidos a minoristas españoles como CFD: apalancamiento máximo 2:1 en cripto. Al laboratorio no le
afecta (opera siempre a 1×), pero conviene saberlo.
**Comprobado el 21-12 (prensa especializada, sin el texto oficial):** la CNMV pidió a CySEC (junio 2026) que lo trasladara a
sus empresas; ESMA dijo en febrero de 2026 que los perpetuos cripto entran en las reglas de CFD y la AMF francesa ya lo aplica.
Además del 2:1, conlleva la prohibición de publicidad de CFD a minoristas en España (resolución de julio de 2023). **Riesgo de
fondo:** que un exchange decida dejar de ofrecer perpetuos a españoles (como Bitget). Por eso conviene que ninguna estrategia
dependa de un solo sitio: Kraken y OKX X-Perps son de MiFID; el contado (MiCA) no tiene este problema.


**Comprobado el 18-12-2026 en fuentes oficiales:**
- **Registro MiCA de ESMA** (`CASPS.csv`, actualizado el 28-11-2025): *OKX Europe Limited* (LEI 54930069NLWEIGLHXU42), autorizada
  por la MFSA de Malta el 27-01-2025 (art. 63 MiCA), con pasaporte a **ES** y otros 28 países del EEE. Cubre custodia, plataforma de
  negociación, cambio y transferencias de cripto: es decir, el contado. Ni OKX ni Hyperliquid están en la lista de no conformes (`NCASP.csv`).
- **X-Perps:** las ofrece otra sociedad, *OKX Europe Markets Limited* (licencia MiFID II de la MFSA). **Confirmado por el usuario en la
  CNMV el 18-12-2026:** inscrita como «Empresa de Servicios de Inversión del EEE en libre prestación», n.º de registro oficial 5024,
  desde el 14-01-2021, país de origen Malta. Puede ofrecer servicios de inversión en España. Detalle opcional: la pestaña «Programa de
  actividades» dice qué servicios exactos tiene notificados.
- **Aviso antiguo de la CNMV (04-04-2022)** sobre okx.com (*OKX Aux Cayes Fintech* y *OKEX Malta*), anterior a MiCA y a otras
  sociedades del grupo: hay que usar la web europea (my.okx.com / eea.okx.com) con la cuenta de *OKX Europe*, no la global.
- **Conclusión:** OKX Europe es la vía regulada desde España para el contado (MiCA) y para las X-Perps (MiFID II), las dos confirmadas en registros oficiales.

Fuentes: [guiafiscal](https://guiafiscal.es/irpf/exchanges-cripto-regulados-espana/) ·
[qualebroker](https://www.qualebroker.com/es/blog/noticias/binance-deja-espana-que-hacer) ·
[comparadorfinanciero](https://comparadorfinanciero.com/blog/mejores-exchanges-cripto) ·
[perpfinder Bybit](https://perpfinder.com/mica/bybit) · [eumica Bybit](https://eumica.com/exchange/bybit) ·
[coinperps MEXC](https://www.coinperps.com/learn/mexc-restricted-countries) ·
[coinperps España](https://www.coinperps.com/learn/best-crypto-exchanges-spain) ·
[airdropalert Hyperliquid](https://airdropalert.com/blogs/hyperliquid-restricted-countries/)

**Comprobación del 18-12-2026 (OKX Europe y perpetuos en España).** Sigue sin fuente primaria (la web de la CNMV y
el comunicado de ESMA no se pudieron leer desde aquí): son prensa y agregadores, pero coinciden.
- **OKX Europe** (OKX Europe Limited, MiCA en Malta, pasaporte a España desde el 27-11-2025): contado y OTC. Los
  derivados van por otra entidad, **OKX Europe Markets Ltd** (MiFID II, MFSA), con las **X-Perps** desde el 15-04-2026:
  futuros con vencimiento a 5 años y funding cada 8 h (en la práctica, perpetuos), **apalancamiento máximo 10×**, test
  de conveniencia. La prensa hablaba de una lista corta, pero **la API pública de OKX (eea.okx.com, 18-12) da 274
  X-Perps** (`<MONEDA>-USD_UM_XPERP-31xxxx`, vencimiento en 2031): cripto grandes y **también monedas pequeñas** (NOT,
  WLD, CAP, ADA, ACT, AEON, ZK…), acciones (NVDA, AAPL, AMD, ASML, INTC, TSLA…), SOXL, SPY, QQQ, oro… Su director dijo que los perpetuos «no pueden existir»
  bajo MiFID II porque serían CFD.
- **Perpetuos en España:** según prensa especializada, la CNMV trata los perpetuos para minoristas como CFD
  (apalancamiento máximo 2× en cripto y límites de publicidad). **Sin verificar en la CNMV.**
- **Hyperliquid:** sin licencia MiCA (registro de ESMA, 24-11-2026), sin aviso de la CNMV encontrado; avisos o listas
  de Singapur (MAS), Hong Kong (SFC) y, según una fuente, Reino Unido (FCA). La obligación de licencia es del que presta
  el servicio, no del usuario, pero **no hay ninguna protección** si algo sale mal y puede cerrar cuentas por país.

**Lo que cambia para nosotros:**
1. **Las microtransacciones SÍ podrían tener versión regulada.** Foto del 18-12 (tickers de las 274 X-Perps, volumen
   total ~585 M$/día, mediana del diferencial 35 pb): **8 con diferencial ≥ 12 pb y ≥ 0,5 M$/día**, justo el terreno de
   las microtransacciones: NOT 16 pb (4,8 M$), WLD 22 (3,0), CAP 22 (1,8), TRUMP 17 (1,6), ADA 15 (1,4), PIEVERSE 22
   (1,3), ZK 60 (0,8), FET 18 (0,7). Es una foto de un instante: hay que grabarla días (propuesta **1e**). Comisión según
   OKX Europe: 0,02 % maker y 0,05 % taker (igual que OKX global). Falta saber y si el libro de las X-Perps se mueve igual que el del perpetuo global.
2. **IBS:** en X-Perps, QQQ 4,5 pb de diferencial (0,7 M$/día), SPY 14 pb (0,3 M$), SOXL 2,4 pb (7,4 M$), NVDA 1,5 pb
   (7,8 M$), INTC 5 pb. **SOXL y QQQ caben**; SPY es caro para 100 € de ida y vuelta, LITE (38 pb) no. Propuesta
   **1d**: papel de IBS SOXL y QQQ por X-Perps en paralelo a Hyperliquid.
3. Todo lo de Hyperliquid (IBS SMH, SOXL, Alibaba, VIX…) depende de aceptar operar en una plataforma sin licencia:
   **decisión del usuario** antes del dinero real, con el capital pequeño que fije.

Fuentes del 18-12: [eumica OKX](https://eumica.com/exchange/okx) · [eumica Hyperliquid](https://eumica.com/exchange/hyperliquid) ·
[Cointelegraph X-Perps](https://cointelegraph.com/news/okx-europex-perps-regulated-crypto-derivatives) ·
[Business Wire X-Perps acciones y materias](https://www.businesswire.com/news/home/20260609760528/en/OKX-Launches-X-Perps-on-the-Magnificent-7-Stocks-Gold-Silver-and-Oil-for-European-Traders) ·
[OKX X-Perps nuevos pares](https://www.okx.com/en-eu/learn/x-perps-new-pairs-tao-bnb-hype-link-trx-may-2026) ·
[Ledger Insights](https://www.ledgerinsights.com/okx-launches-x-perps-on-us-stocks-in-eu-despite-esma-pushback-on-perpetuals/) ·
[The Block: Hyperliquid y MiCA](https://www.theblock.co/news/regulation/2026-10-01-hyperliquid-circle-mica-review-417452) ·
[criptohacienda: lista MiCA en España](https://criptohacienda.com/blog/exchanges-licencia-mica-espana-listado-cnmv)

**Consecuencia:** Binance, Bybit y MEXC sirven como **fuentes de datos y de sucesos**, no como sitio donde operar. El papel
debe parecerse a donde se puede cobrar: **Hyperliquid** (y OKX Europe cuando se compruebe qué ofrece).

**Propuestas:**
- **1a. HECHA (17-12): Hyperliquid como exchange de papel para las variantes de sucesos** (parámetro `exchange`):
  los listados y desbloqueos se simularían donde de verdad se podría operar, y Hyperliquid lista muchas monedas
  nuevas pronto. ~~Binance como segundo exchange de papel~~: descartado, no se puede operar desde España.
- **1a-antigua. Binance como segundo exchange de papel** para las variantes de sucesos (parámetro `exchange`): casi 7 de cada
  8 monedas anunciadas por Binance no tienen perpetuo en OKX (§33). Más casos y más volumen.
- **1b. HECHA (17-12, ampliada el 18-12):** tabla de arriba y comprobación de OKX Europe. Falta la fuente primaria
  (registro de la CNMV y comunicado de ESMA sobre perpetuos), que hay que mirar a mano en el navegador.
- **1d. EN PAPEL (18-12, `ibs_xp_qqq` e `ibs_xp_soxl`): X-Perps de OKX Europe como vía regulada** para IBS (SOXL y QQQ caben por diferencial; SPY no):
  medir funding y comisión, y si cuadran, papel en paralelo al de Hyperliquid.
- **Ronda 6 del escáner HECHA (18-12, RESULTS §45):** todas las familias en los 90 subyacentes de X-Perps con historia, con
  sus costes. A papel `vix_xp_soxl`; SOXL es donde mejor viajan las ventajas; las acciones sueltas tienen diferenciales
  de 10-40 pb en X-Perps. TTWO y NOW, a repetir el 01-03-2027.
- **1e. MIDIENDO (18-12, tabla `xperp_spread`, revisión el 28-12): microtransacciones sobre X-Perps.** Grabar unos días el diferencial y el volumen de las X-Perps
  de monedas pequeñas (con la grabadora o un medidor como el de Hyperliquid) y, si el terreno aguanta, una versión de
  microtransacciones en papel sobre ellas: sería la única vía regulada desde España para la estrategia que más se mueve.
- **1c. Medir cada estrategia en el exchange donde le sale más barata o tiene más liquidez**, no solo en OKX.

### Lighter: 0 % de comisión (31-12-2026, RESULTS §213)

DEX de perpetuos en su propio zk-rollup. Cuentas estándar: **0 % maker y 0 % taker** en perpetuos y contado (los takers estándar
llevan 300 ms de retraso; las cuentas «Advanced» pagan 0,004 %/0,028 %). 256 perpetuos, entre ellos acciones y ETF de EE. UU. (SPY,
QQQ, NVDA, SOXL, TSLA, AAPL, MU…), índices (US500, US100), oro, plata y petróleo; margen inicial 5-10 % (hasta 10-20×). Términos
(21-12-2026): restringidos EE. UU., Canadá, Reino Unido, China, Rusia, Ucrania y sancionados; **España no**. Spread medido el 31-12 a
las 22:24 UTC (bolsa cerrada): SPY 0,28 pb, QQQ 0,30, NVDA 0,67, SOXL 2,97, BTC 0,02, ETH 0,31, XRP 1,30, AVAX 3,78; libro a ±0,1 %
de 20 k$ (AVAX) a 1 M$ (US100). API pública sin clave (`mainnet.zklighter.elliot.ai/api/v1/...`).
Paradex (Starknet): 0/0 en la web, pero **por API 0 % maker y 0,02 % taker**; tampoco restringe España.
En papel desde el 01-01-2027: `ibs_lt_*` y `cazar_mechas_lt*`. Claves: una clave limitada a una lista de mercados no puede retirar
(error 71003), así que cumple nuestra regla; la crea la cartera del usuario con su firma.
Riesgos: contrato y puente, sin regulador MiCA, el retraso de 300 ms del taker. Pendiente: grabar 7 días de libro antes de usarlo.

## 2. Comisiones

Nivel base de perpetuos (a comprobar en la web de cada exchange antes de usarlas, cambian a menudo):

| Exchange | Maker | Taker | Notas |
|---|---|---|---|
| OKX | 0,020 % | 0,050 % | Lo que simulamos hoy |
| Hyperliquid | 0,015 % | 0,045 % | Bajan con el volumen; con mucho volumen el maker cobra |
| Binance | 0,020 % | 0,050 % | 10 % de descuento pagando en BNB |
| Bybit | 0,020 % | 0,055 % | |
| MEXC | 0 % (históricamente) | 0,02 % | **No usable desde España** (ver 1b) |
| OKX Europe, X-Perps | 0,020 % | 0,050 % | Leído de la cuenta del usuario (`okx-comprobar`, 18-12-2026) |
| OKX Europe, **contado** | **0,200 %** | **0,350 %** | Ídem, nivel Lv1: 10 veces las X-Perps. Las microtransacciones en contado necesitan spreads ≥ 0,5 % |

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

**4b. PROPUESTA (20-12): las IBS en los perpetuos de Kraken.** Kraken (regulado, CNMV n.º 4474) lista perpetuos de SOXL, Intel, EWY (Corea), SPY y QQQ entre otros 40 no cripto (ver el registro de revisiones). Es la vía regulada para las IBS que hoy solo tienen sitio en Hyperliquid; falta confirmar que un residente en España puede operarlos (test de conveniencia al abrir la cuenta) y si les afecta PRIIPs. Primer paso: gemelos en papel con sus precios (idea `ibs-kraken`).

**4a, primer paso (17-12):** xyz:SMH pasa (RESULTS §40) y queda en papel como `ibs_hl_smh`. Ronda 4 del escáner (RESULTS §41): 4 robustas nuevas en papel (IBS SOXL, IBS Alibaba, VIX alto en SOXL y en Lumentum). Las materias primas, XLE y TLT ya fallaron en la ronda 2. Divisas con datos limpios de Dukascopy: nada (§43). Deriva nocturna en perpetuos: nada (§42). **4a cerrada** el 18-12-2026: 5 estrategias nuevas en papel (SMH, SOXL, Alibaba, VIX alto en SOXL y Lumentum).

## 5. El dinero que no trabaja

En papel no cuenta; con dinero real, el capital parado en el exchange no gana nada. Toda estrategia debe ganar más que
la alternativa sin riesgo (Letras del Tesoro, ~2-3 %). **Propuesta 5a:** cuando haya dinero real, que la parte sin
usar rinda algo (si el exchange lo permite sin riesgo de contraparte añadido) y que el panel compare cada estrategia
con ese mínimo.

**Revisión del 18-12-2026 (investigador).** Dos vías para que rinda el dinero parado, las dos sin verificar en fuente
primaria (prensa y agregadores):
- **Hyperliquid:** desde 2026 tiene préstamos nativos de USDC; quien presta cobra un tipo variable según la utilización
  (≈ 3 % normal, picos del 17 % el 21-10-2026). Con margen de cartera, el saldo sin usar puede rendir solo porque
  alimenta esos mismos préstamos. Riesgo añadido: el de la plataforma (sin auditorías en DefiLlama) y que el saldo
  prestado esté disponible cuando haga falta como margen.
- **OKX Europe:** Simple Earn para clientes del EEE; USDC rindió ≈ 3,5 % al año de media (un solo artículo, enero de
  2026), ligado al margen de contado de OKX. USDC y USDG son las monedas estables MiCA de OKX Europe (USDT no se puede
  operar desde el 1-7-2026).
- **USDT no aparece en el contado de la cuenta del usuario** (captura del 19-12): solo pares en USDC y EUR. La API pública
  de eea.okx.com lista también los pares en USDT (es la misma que la global), así que no sirve para saber qué se puede
  operar: lo que cuenta es la cuenta.
- **Comprobado el 18-12 (idea 8 de la v10, «que el dinero parado rinda»):** la API de OKX da USDC al 4 % y USDT al 3,2 %
  hoy (dato general de OKX, no confirma que salga en una cuenta española). El contrato «EEA Simple Earn» de OKX Europe
  dice que el servicio **queda fuera de MiCA**: no aplican sus protecciones (custodia separada de los activos) y se puede
  perder parte o todo lo depositado (son préstamos). Además, el artículo 50 de MiCA prohíbe a los exchanges pagar
  intereses por monedas de dinero electrónico (USDC lo es en la UE); cómo encaja Simple Earn con eso no está claro.
  Lo depositado no sirve de margen: habría que sacarlo (por API) antes de cada operación. Con 100 € serían ~3,7 € al año.
  **Decisión:** no se monta ahora; se retoma con dinero real y capital de miles, y antes el usuario mira en la app si le
  aparece Simple Earn para USDC.
Ninguna cambia nada en papel. **Propuesta 5b** (para cuando haya dinero real): mantener el saldo en USDC (no USDT) y
comparar cada estrategia con ≈ 3-3,5 % al año, no con 0 %, que es lo que de verdad cuesta tener el dinero parado.
Fuentes: [cryptoslate](https://cryptoslate.com/hyperliquid-opens-native-lending-as-hype-hits-new-ath-above-90/) ·
[kucoin](https://www.kucoin.com/news/flash/hyperliquid-launches-manual-borrowing-and-lending-269m-borrowed-on-day-one) ·
[DefiLlama](https://defillama.com/yields/pool/6cd85774-b80b-5fd4-8194-7b4126b24634?from=discover) ·
[cryptonomist](https://en.cryptonomist.ch/2026/01/08/okx-simple-earn-europe/) ·
[OKX](https://www.okx.com/en-us/learn/usdt-not-tradeable-okx-europe-stablecoin-guide).

## 6. Quién propone

| Hoy | Hueco |
|---|---|
| Investigador dos veces al día; Claude cuando el usuario pregunta | Nadie revisaba las decisiones de base |
| (21-12) Investigador, vigilante, auditor nocturno, torneo del genoma y Claude | Lo que el vigilante veía solo llegaba a Telegram: ahora tiene la acción `apuntar` y el investigador lo pasa a la lista única |

**Arreglado con este documento** y con el paso «revisar una palanca» en `docs/investigador/INSTRUCCIONES.md`.

## Registro de revisiones

| Fecha | Palanca | Qué se vio | Qué se propuso |
|---|---|---|---|
| 17-12-2026 | Todas | Primera versión, tras el aviso del usuario sobre Binance | 1a, 1b, 2a, 3a, 4a, 5a |
| 17-12-2026 | 3 | Los archivos públicos de Binance y Bybit se descargan desde el contenedor | 3a hecha con `research/externos.py`, sin relevo |
| 17-12-2026 | 1 y 2 | Binance cierra en España el 31-12; Bybit EU sin perpetuos; MEXC fuera; OKX Europe con MiCA y MiFID II; Hyperliquid usable | 1a y 2a pasan a Hyperliquid |
| 19-12-2026 | 2 | Hyperliquid sin cambios en la base (0,015 % maker / 0,045 % taker; con > 5 M$ en 14 días, 0,012 / 0,040 %). OKX Europe: sin cambios anunciados para diciembre; sus tarifas van por **grupos de pares** desde 2026 y DefiLlama da 0,08 % / 0,10 % en el contado frente al 0,20 / 0,35 % que leyó `okx-comprobar` (que solo lee la cifra general, no la de cada grupo) | 2b: leer la comisión de contado por grupo (`feeGroup`) en `okx-comprobar`; si los pares grandes salen más baratos, recalcular el gemelo de contado y s007/s008 |
| 19-12-2026 | 3 | Sin huecos nuevos en Binance/Bybit. Corea: Upbit (`/v1/market/all?is_details=true`) y **Bithumb** (`api.bithumb.com/v1/market/all?isDetails=true`) publican su lista de mercados con la etiqueta de riesgo, y responden desde el contenedor; los avisos de Bithumb (feed.bithumb.com) dan 403 aquí. Los avisos de Upbit que ya recogemos traen también las etiquetas de riesgo y las retiradas, que nadie leía (§53) | 3b: fuente de sucesos `bithumb` (moneda nueva en su lista, como `coinbase`) y tipo `riesgo` en la fuente `upbit`; historial de avisos de Bithumb desde el VPS (`recolectar.py`) |
| 18-12-2026 | 5 | Hyperliquid presta USDC (≈ 3 %, picos del 17 %); OKX Europe Simple Earn USDC ≈ 3,5 %; USDT fuera en la UE | 5b: saldo en USDC y listón de 3-3,5 % al año |
| 21-12-2026 | 2b | **Comprobado en la cuenta** (`okx-comprobar`, API privada) y cruzado con `public/instruments` de eea.okx.com: OKX Europe cobra por grupos. Los 312 pares en USDC y 495 de los 500 en USDT son del **grupo 12: 0,10 % maker y 0,20 % taker**; los 270 en EUR, del grupo 18 (igual). La cifra general de 0,20/0,35 % no se aplica a casi nada. Grupos 11 y 16 al 0 % (pares de monedas estables y fiat). X-Perps sin cambios (0,02/0,05 %) | Hecho: gemelo de contado de la v10 y sucesos s007/s008 a 0,10/0,20 % desde el 21-12 (registro). El contado cuesta la mitad de lo simulado: ≈ 0,20 % ida y vuelta maker · **23-12:** arbitrage, trend y grid seguían a 0,10/0,08 % (el `.env` del VPS lo fijaba): pasan a 0,20/0,10 % con variables nuevas |
| 20-12-2026 (tarde) | 2 | Hyperliquid sin cambios (docs oficiales): 0,045 % / 0,015 % de base, 0,040 % / 0,012 % desde 5 M$ en 14 días, 5-40 % de descuento con HYPE en *staking* (> 10 HYPE: 5 %). Los mercados `xyz:` de acciones e índices (INTC, KR200, EWY…) siguen en **modo crecimiento** con `deployerFeeScale` 1,0 (API `meta`, dex `xyz`): ≈ 0,009 % de taker, lo que ya simula `ibs_hl.py` (con aviso si cambia). Kraken y OKX Europe: los de la tabla | Nada nuevo. Con capital real, 10 HYPE en *staking* (≈ 5 % menos de comisión) solo compensa con mucho volumen: no por ahora |
| 20-12-2026 | 4 | Kraken (CNMV n.º 4474) tiene 40 perpetuos no cripto en su MTF, sin España vetada: acciones (SOXL, SOXS, Intel, Micron, AMD, Marvell, Samsung, SK Hynix, Sandisk, Nebius, Palantir), ETF de Corea (EWY) y Brasil (EWZ), xStocks (SPY, QQQ, oro GLD, Tesla, Nvidia, Apple, Google, Meta, Amazon, Coinbase, MSTR, Circle, Robinhood), materias primas (oro, plata, cobre, WTI, Brent, gas) y divisas (EUR, GBP, CHF). Domingo 20-12: spread 3-7 pb (EWY 22 pb), volumen 7 k-1 M$/día. Son los mismos subyacentes de las IBS de Hyperliquid (Intel, Corea, SOXL, SMH≈SOXL) y podrían esquivar el bloqueo PRIIPs de Interactive Brokers (a confirmar) | 4b: gemelos en papel de las IBS en los perpetuos de Kraken (idea `ibs-kraken`) |
| 21-12-2026 | 3 | Latencia de los avisos de Upbit (de §56: el movimiento dura 1-2 min). Upbit no documenta un canal de avisos en tiempo real (su websocket es de precios y cuenta); el vigilante sondea su API de avisos cada 2 min. Hay servicios de pago que dicen detectar los anuncios en ≤ 1 s (no verificado). Palancas 1 y 6 siguen sin revisar desde el 17-12 | `upbit-avisos-segundos`: registrar hacia delante cuándo ve el vigilante cada aviso frente a `first_listed_at` y el precio en Hyperliquid en ese momento. Sin datos de latencia real, no gastar más en la velocidad |
| 21-12-2026 | 1 | Recuento por API: 274 X-Perps y 1.257 pares de contado en OKX Europe, 195 perpetuos en Kraken y 235 en Hyperliquid, como el 18-19/12. **Bybit EU** sigue sin perpetuos (MiFID II pedido en 09-2025, sin aprobar). **Hyperliquid**: sin licencia; su grupo de presión pide a la UE que los perpetuos vayan por MiFID (revisión de MiCA, 10-2026): riesgo regulatorio igual. **Binance cierra cuentas españolas el 31-12**: no nos afecta como cuenta, pero sí como fuente (avisos de altas, archivos públicos): comprobar el 02-01-2027 que el VPS (Francia) sigue leyéndolos | Comprobación del 02-01-2027 (lista única y calendario); sin cambios de exchange |
| 24-12-2026 (tarde) | 1 | Recuento por API: OKX Europe, 274 X-Perps y 1.260 pares de contado; Kraken, 195 perpetuos. **Corrección:** de los 235 perpetuos cripto de Hyperliquid solo **177 están activos** (58 retirados); 50 mueven ≥ 1 M$/día y 17 ≥ 5 M$. **Bybit EU:** solo encuentro noticias de 2025 (licencia pedida, sin aprobar); no confirmado en el registro austriaco | Nada que cambiar. En Hyperliquid caben pocas monedas con volumen: contarlo en cualquier estrategia de muchas monedas |
| 21-12-2026 | 6 | Hoy proponen: investigador (2 al día, PR), vigilante (por sucesos, buzón `acciones`), auditor nocturno, torneo del genoma y Claude. **Hueco:** lo que el vigilante veía solo iba a Telegram y se podía perder | Acción `apuntar` del vigilante (guarda la tarea) y el investigador la pasa a la lista única en cada tanda |
| 22-12-2026 | 1 | El usuario buscó en la CNMV «A.N. Allnew Investments» (la sociedad MiFID de Crypto.com): no aparece | Crypto.com queda solo como contado (MiCA); sin derivados desde España |
| 23-12-2026 (tarde) | 2 | Leído por API: **Hyperliquid** sigue en 0,045 % taker y 0,015 % maker de base (0,040 / 0,012 % desde 5 M$ en 14 días; contado 0,070 / 0,040 %; descuento por HYPE en *staking* desde el 5 %). **OKX Europe:** 274 X-Perps, todas en el mismo grupo de comisión (7): 171 de cripto, 96 de acciones y ETF y 7 de materias primas. La comisión de la cuenta no se puede leer desde aquí | Nada que cambiar. De §83: en los cortos de monedas nuevas el coste que manda es el **funding** (hasta 2 % por liquidación), no la comisión |
| 22-12-2026 | 5 | API de Hyperliquid (`allBorrowLendReserveStates`): prestar USDC rinde hoy **2,63 %** al año (utilización 58 %, 618 M$ prestados); el 18-12 se apuntó ≈ 3 %. API general de OKX: USDC al **4 %** (no confirma que salga en una cuenta española). No encontré novedades sobre el encaje de Simple Earn en MiCA; en octubre OKX Europe cambió su «DeFi Earn» a LYUSDC, que es otro producto | Nada nuevo: sigue la 5b (listón de 3-3,5 % al año) y esperar a tener dinero real |
| 23-12-2026 | 5 | Prestar USDC en Hyperliquid **2,79 %** (utilización 62 %, 631 M$ depositados); OKX Simple Earn USDC **4 %** (misma cifra en la API de OKX Europe). Ninguna estrategia está aprobada todavía (la más cerca, `ibs`, lleva 2 de 30 operaciones): hasta entonces el dinero parado no gana nada | Si el usuario mete dinero antes de que haya aprobadas, dejarlo en Simple Earn de OKX Europe (a mano, sin clave de API con permisos de Earn) |
| 22-12-2026 (tarde) | 4 | Recuento por API. **OKX Europe**: 274 X-Perps, de ellas 103 que no son cripto (96 de categoría 3 y 7 de categoría 4), ninguna nueva desde el 18-12. **Kraken**: 195 perpetuos negociables, los mismos en número. **Hyperliquid** (`xyz:`): 140 mercados no cripto activos | Nada nuevo que probar: el escáner ya cubrió lo que tiene historia larga y se repite el 01-03-2027 (`ibs-more-hl`) |
| 23-12-2026 | 3 | **Dato nuevo sin usar:** el archivo público de Binance trae `metrics` (cada 5 min: interés abierto, ratio largo/corto de todas las cuentas y de los grandes, agresividad), por moneda y con las retiradas; el dato de los grandes está vacío en gran parte de 2022. También `bookDepth` (profundidad del libro) hasta 12-2026; `liquidationSnapshot` y `bookTicker` no tienen archivos recientes de BTC. OKX da los mismos ratios en vivo y gratis (API rubik, responde desde el contenedor) | Primer uso: §87, no pasa. Queda `posicion-filtro-euforia`. El interés abierto y la profundidad siguen sin probar |
| 24-12-2026 | 6 | Desde el 21-12 funciona: el vigilante ha apuntado 11 tareas y todas llegan a la lista única; los PR del investigador se fusionan en 1-2 días. **Hueco:** de las 14 ideas del investigador en el registro, 11 están descartadas y ninguna versión suya gana aún (marcador: 0; objetivo, 1 antes del 16-03). Lo que sí va a papel sale de darle la vuelta a un fracaso (cortos tras euforia) o de tener datos nuevos (simulador, §98-99) | Seguir eligiendo ideas de sucesos con control y mirar primero datos que aún no hemos usado; repasar la cuenta en la revisión del 16-03 |
| 24-12-2026 | 1c | Medidor de Hyperliquid, 6 días (§101): 14 monedas con spread ≥ 9 pb en ≥ 30 % de las fotos; con ≥ 300 fotos quedan 4 (EIGEN, XTEN, PURR, CASHCAT) | La regla pasa. Decide el usuario; si se construye, con el filtro de la v13, no como la v10 |
| 25-12-2026 | 4 | Recuento por API. **OKX Europe**: 274 X-Perps, 103 que no son cripto (96 y 7), igual que el 22-12. **Kraken**: 195 perpetuos; el último, del 13-11. **Hyperliquid** (`xyz:`): 142 mercados activos (140 el 22-12); 68 mueven ≥ 1 M$/día y 37 ≥ 5 M$, más que en cripto (54 y 19) | Nada que cambiar. En Hyperliquid hay más mercados con volumen en acciones e índices que en cripto: otra razón para buscar ahí. El escáner se repite el 01-03-2027 (`ibs-more-hl`) |
| 25-12-2026 (tarde) | 3 | **Fuente nueva: la SEC** (`data.sec.gov/submissions`): gratis, sin clave, se lee desde el contenedor y da la hora de cada comunicado de las empresas de EE. UU. desde 2004. `www.sec.gov` (la lista de símbolos) responde 403 desde aquí | Usada en §106. Sirve también de calendario de sustos para lo que opere acciones sueltas (`calendario-resultados`, en el ROADMAP) |
| 26-12-2026 | 5 | **HLP**, el fondo de la casa de Hyperliquid (§118): +13,5 % anual en 24 meses con caída máxima del 0,9 %, pero dos quincenas son dos tercios de lo ganado; sin ellas, +3,2 % en el último año. Bloqueo de 4 días. Prestar USDC en Hyperliquid da hoy un 2,93 % (utilización del 65 %). De paso, palanca 2: Hyperliquid (0,045 / 0,015 %) y Kraken (0,05 / 0,02 %) sin cambios, por API | No pasa su regla: el dinero parado sigue mejor en Simple Earn o prestado. Repetir HLP en 06-2027 |
| 26-12-2026 (tarde) | 1 | Recuento por API. **OKX Europe**: 274 X-Perps y 1.260 pares de contado, igual que el 24-12. **Kraken**: 195 perpetuos, igual. **Hyperliquid**: 177 perpetuos cripto activos y 147 mercados `xyz:` (142 el 25-12). Para operar el S&P 500 y el Nasdaq 100, foto de un sábado: en Hyperliquid, spread < 0,1 pb y 51 y 29 M$ al día; en OKX Europe (SPY 14 pb, QQQ 6 pb) y Kraken (SPY 4 pb, QQQ 6 pb) casi no hay volumen | Nada que cambiar. Si una idea de índices pasa su regla, empezar en papel en `xyz:SP500`; medir OKX Europe y Kraken con la bolsa abierta antes de dinero real |
| 27-12-2026 | 6 | Los PR del investigador se fusionan en el mismo día o al siguiente y no queda ninguno abierto. Las tareas del vigilante llegan a la lista única. **Sigue el hueco del 24-12:** de sus 32 ideas propias, 28 están descartadas y ninguna versión suya gana aún (marcador: 0; objetivo, 1 antes del 16-03). Las tres versiones nuevas de esta semana (v14, v15 y v16) salen del simulador de microtransacciones, no de sus tandas | Nada que cambiar en la automatización. Para el investigador: medir el coste real **antes** de probar cuando el efecto esperado sea de décimas (en §138 el resultado depende de eso) |
| 27-12-2026 (tarde) | 3 | **Fuente que no estábamos usando para estudiar el pasado:** la lista pública de anuncios de Binance (`www.binance.com/bapi/composite/v1/public/cms/article/list/query`, `catalogId=161` para retiradas) responde desde el contenedor, con la hora exacta y el texto completo: 458 avisos, de 2022 a hoy. El laboratorio solo la leía hacia delante (`edge_lab/news.py`) | Usada en §146 (`articles` y `body` de `research/retiradas_binance.py`). Comprobar el 02-01 si sigue respondiendo tras el cierre de Binance en España |
| 28-12-2026 | 2 | Leído por API: **Hyperliquid** (0,045 / 0,015 %; 0,040 / 0,012 % desde 5 M$ en 14 días) y **Kraken** (0,05 / 0,02 %) sin cambios; las 274 X-Perps siguen en el mismo grupo de comisión (7). **Detalle:** 6 de los 147 mercados `xyz:` no están en modo crecimiento, el de la comisión rebajada: GOLD, MSTR, PURRDAT, STRC, BMNR y WULF | Nada que cambiar: ninguno de los seis está en papel. Antes de proponer oro o MSTR en Hyperliquid, leer su comisión real |
| 28-12-2026 (tarde) | 4 | Recuento por API. **OKX Europe**: 274 X-Perps, 103 que no son cripto (96 y 7); **Kraken**: 195 perpetuos; **Hyperliquid**: 147 mercados `xyz:`; todo igual que el 26-12. **Medido con la bolsa abierta** (§154): 15 acciones grandes de Hyperliquid tienen un spread mediano de 0,87 pb, y cruzar 1.000 $ cuesta casi lo mismo que 100 $. Con comisión, unos 2,7 pb ida y vuelta. **Ojo:** los dividendos bajan el perpetuo y el funding no siempre los compensa (EWY, 15-12) | Para acciones, usar unos 3 pb de coste ida y vuelta en `xyz:` en vez de 15, y más en las pequeñas. Mirar el calendario de dividendos antes de tener un ETF en perpetuo con dinero real |
| 29-12-2026 | 5 | Leído por API: prestar USDC en Hyperliquid da un **2,92 %** (utilización del 65 %, 611 M$ depositados), como el 26-12. OKX sigue al **4 %** en su API general y en la europea. Fuera de los exchanges, según DefiLlama: Spark 3,8 % y Aave en Ethereum 3,5 % (media de 30 días, 3,4 %). Cuatro sitios entre el 3 y el 4 % | Nada que cambiar: el listón para el dinero parado sigue en 3-3,5 % al año. Con 100 € no compensa mover nada, y en Ethereum la comisión de red pesa |
| 29-12-2026 (tarde) | 1 | Recuento por API. **OKX Europe**: 274 X-Perps y 1.259 pares de contado; **Kraken**: 195 perpetuos (el último, del 13-11); **Hyperliquid**: 177 cripto, todo como el 26-12. Los mercados `xyz:` suben de 147 a **153**; los nuevos son sobre todo empresas sin salir a bolsa (OpenAI, Anduril, Stripe, Kraken, Revolut). **Binance** cierra las cuentas de España el 31-12 (prensa); no encontré nada sobre sus datos públicos, que no necesitan cuenta | Nada que cambiar. El 1 y el 2 de enero, comprobar en la auditoría que el VPS sigue recibiendo los datos de Binance. Las empresas sin salir a bolsa no tienen un precio de referencia fuera: no meterlas en el escáner |
| 30-12-2026 | 6 | Desde el 28-12 los PR del investigador se fusionan solos en uno o dos minutos y hoy no hay ninguno abierto. Las tareas del vigilante siguen llegando a la lista única. **Sigue el hueco:** de las 19 ideas que ha apuntado el investigador desde el 27-12, ninguna ha pasado su regla y ninguna versión suya gana aún (objetivo: 1 antes del 16-03). De paso, palanca 1: Kraken tiene perpetuos de unas 20 acciones que también están en Hyperliquid, con su funding completo por API desde febrero | Comparar las ideas de cobrar sin dirección con el 3,5 % al año del dinero parado, no con cero (§179). Medir primero la diferencia y el coste ahorra pruebas |
| 30-12-2026 (tarde) | 3 | Comprobado desde el contenedor en vísperas del cierre de Binance en España: responden los archivos públicos de Binance (velas y `metrics` del 29-12) y de Bybit, los avisos de Binance, SEC, Coinbase, Deribit, Upbit y OKX Europe. Siguen bloqueadas las API de Binance (451) y Bybit (403). **Yahoo da velas de 1 h de los últimos 730 días** (desde 02-2024), que ya se usaban en §138. **Dukascopy** contesta desde aquí, pero sus archivos de velas dan error por exceso de peticiones (429) o no llegan | Hueco: minutos de índices de EE. UU. con muchos años. El VPS ya baja divisas de Dukascopy; falta saber si sirve también los índices (`datos-indices-minuto`, en el ROADMAP). Repetir esta comprobación el 1 y el 2 de enero |
| 31-12-2026 | 2 | Leído por API: **Hyperliquid** (0,045 / 0,015 %; 0,040 / 0,012 % desde 5 M$ en 14 días) y **Kraken** (0,05 / 0,02 %; 0,045 / 0,0175 % desde 5 M$) sin cambios; las X-Perps, ahora 275, siguen en el mismo grupo de comisión (7). De paso, palanca 1: Kraken tiene hoy 188 perpetuos negociables (195 el 29-12). **Leyendo la documentación de OKX:** cada contrato trae `expTime`, la hora en que se retira, y el laboratorio no la usa | Nada que cambiar en comisiones. `instrumento-retirado` en el ROADMAP |
| 02-01-2027 | 1 | **Revisión: ¿sigue llegando Binance tras su cierre en España (31-12)?** (a) **El precio en vivo de Binance, sí:** la grabadora Binance-OKX (`leadlag.py`, WebSocket de futuros) grabó todas las horas del 31-12 y del 01-01; entre las 23:00 y las 24:00 del 01-01, 93.230 filas con precio de Binance en 31 monedas, ninguna vacía, y 156 ms de retraso mediano. Lo usan la v17 y la v18. (b) **Los archivos públicos (data.binance.vision), sí:** bajados hoy desde el contenedor para §235 y §236, con diciembre de 2026 incluido. (c) **Los anuncios (listados), sin confirmar:** `listing_binance` no ha visto ningún anuncio desde el 19-12, y el bot no distinguía «lista vacía» de «nada nuevo». Añadido un contador (`lectura` en su resumen: bien, vacías, errores y el anuncio más nuevo). **Resuelto el mismo día: el usuario probó la página desde el VPS y responde bien** (2.326 artículos en el catálogo 48); el más nuevo se publicó el 22-12 («Binance Will Add 3 bStocks… as Collateral»), que no es un listado. Es decir: llega, pero Binance no ha anunciado listados desde el 19-12 | Nada que cambiar. El contador deja verlo en el panel si un día deja de llegar |
| 31-12-2026 (tarde) | 4 | Recuento por API. **OKX Europe**: 273 X-Perps, 96 que son acciones (274-275 estos días). **Kraken**: 188 perpetuos negociables, como esta mañana. **Hyperliquid**: 177 cripto (66 mueven ≥ 1 M$/día y 25 ≥ 5 M$) y 153 mercados `xyz:` (72 y 42), como el 29-12. Ningún perpetuo de OKX tiene hoy puesta hora de retirada (`expTime` vacío en los 571) | Nada que cambiar. Para cazar mechas, lo que cuenta es con qué regla se eligen las monedas, no cuántos mercados hay (§209) |
| 01-01-2027 | 5 | Leído por API: OKX sigue al **4 %** por el USDC en su API general y en la europea. Fuera de los exchanges, según DefiLlama: sUSDS y Spark 3,8 %, Aave en Ethereum 3,5 % (media de 30 días, 3,4 %). Igual que el 29-12. La tasa de Hyperliquid no se pudo leer hoy (su API contestó vacío) | Nada que cambiar: el listón del dinero parado sigue en 3-4 % al año y es el que se usa en §217 |
| 01-01-2027 (tarde) | 1 | Recuento por API. **OKX Europe**: 275 X-Perps y 1.259 pares de contado; **Kraken**: 188 perpetuos negociables (195 el 29-12); **Hyperliquid**: 177 cripto y 153 mercados `xyz:`. Primer día tras el cierre de Binance en España: sus archivos públicos siguen bajando desde el contenedor (falta mirarlo desde el VPS, revisión del 02-01). **Documentación de OKX:** las órdenes con disparador no apartan saldo y, si falta al saltar, compran con lo que haya; hasta 500 a la vez | Nada que cambiar de sitio. El disparador no vale para cazar mechas (§223), pero sirve para stops que esperen en OKX aunque el bot se caiga |
| 02-01-2027 | 6 y 3 | **6 (autonomía):** el torneo juzga los sucesos a los 14 días y retiró solo la s006, que el usuario quería seguir hasta el 17-02: una decisión dicha de palabra no llega a las reglas automáticas. El auditor cuenta los aportes como ganancia: da +1,24 % al bot real, que pierde. **3 (datos):** tras el cierre de Binance en España siguen llegando sus precios en vivo al VPS (hasta las 23:59 del 01-01), sus archivos públicos y sus avisos (sin errores). | `auditor-aportes` y la decisión del grupo 0 (a180), en el ROADMAP |

**Regla (petición del usuario, 29-12-2026):** antes de dar por buena una forma de hacer algo con un exchange, leer su documentación oficial y preguntarse si su API ofrece una forma mejor (otro canal, otro tipo de orden, descuentos, límites). Si algo solo se ve con la cuenta del usuario, pedírselo. Primera tarea: la documentación de OKX y OKX Europe (ROADMAP, grupo 1).

## Vembit y su «AI Desk» (1-1-2027, pregunta del usuario): descartado

Bróker de CFD nacido en 2026, de Deepspot Ai LLC (Wyoming, EE. UU.). **Su propia web dice que no tiene licencia de ningún regulador financiero**;
apalancamiento hasta 1000× con margen cruzado (todo el saldo respalda cada operación). El «AI Desk» son «ocho agentes de IA» que operan la
cuenta del cliente; no publica ningún resultado verificado (en su web: «Vembit no promete ganancias», «muchas operaciones cierran con pérdida»).
WikiFX le da nota baja («manténgase alejado»), Gridinsoft 16/100; las reseñas favorables que aparecen son artículos patrocinados (programa de
afiliados). No aparece (todavía) en las advertencias de la CNMV que salieron en la búsqueda.
**Cuatro preguntas:** (1) ¿Otra estrategia? No: el problema no es la estrategia, es la contraparte (sin regulador, el bróker puede ser quien
gana cuando pierdes, y nada garantiza poder retirar). (2) ¿Dato o señal? No. (3) ¿Poco en euros? El riesgo es perder el depósito entero.
(4) ¿Cambia con el tiempo? Solo si obtiene una licencia de la UE (MiCA o MiFID II) y publica resultados auditados.

## ¿Operar en OKX global desde España? (1-1-2027, pregunta del usuario): no por una vía legal

Los perpetuos de OKX global no se ofrecen a minoristas del EEE: bajo MiFID II un perpetuo se trata como CFD (ESMA lo recordó en marzo de 2026),
por eso OKX Europe creó las X-Perps (futuros a 5 años). La única forma sería aparentar otra residencia (VPN, otra entidad): va contra las
condiciones de OKX (cuenta congelada) y contra la regla del proyecto de no sortear bloqueos geográficos. Descartado.
Las monedas de las que vive la v14 (AXIS, CRML, CYPH, CNPY): no están en Hyperliquid ni en Lighter. En X-Perps están AXIS, CNPY y MINA, pero
casi sin volumen (AXIS: spread de 198 pb y 0,05 M$/día, frente a 12,6 pb y 2,4 M$/día en OKX global; CNPY: 0,47 frente a 33 M$/día). El
spread ancho sin nadie que lo cruce no da llenados: la ventaja de la v14 está en el volumen de OKX global, no en el spread.
**Cuatro preguntas:** (1) ¿Otra estrategia? Las micro en X-Perps siguen en papel (v16_xp) y el escáner elegirá esas monedas si llega volumen.
(2) ¿Dato o señal? Sí: los precios de OKX global ya se usan de referencia. (3) ¿Poco en euros? No aplica. (4) ¿Cambia con el tiempo? Sí: el
volumen de X-Perps crece (OKX dice ×22 en 2026); revisar el volumen de AXIS y CNPY en X-Perps cada mes.
