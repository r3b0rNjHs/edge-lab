# edge-lab

Laboratorio 24/7 para encontrar una **ventaja real** (*edge*) en trading antes de arriesgar dinero.
Corre en el VPS, opera **en papel** con datos en vivo de OKX y comisiones reales, graba datos que no se pueden
descargar después y muestra todo en un panel para el móvil.

> Ningún backtest garantiza nada. Aquí deciden los datos en vivo, con reglas fijadas antes de ver resultados.

Pendiente y fechas de revisión: [ROADMAP.md](ROADMAP.md).

## Qué hace

| Componente | Qué es |
|---|---|
| 🌙 **Hora mágica** | Largo en BTC y ETH (perpetuos) de 21:00 a 23:00 UTC con órdenes límite. Simulación conservadora: una orden solo se ejecuta si el precio la **atraviesa**. Mide la tasa de ejecución y compara con la versión ideal |
| 📈 **Tendencia multi-activo** | 14 monedas al contado, peso por tendencia y volatilidad, filtro de mercado bajista con BTC. Calcula cada día a las 00:15 UTC y rebalancea los lunes |
| ⚡ **Ruptura de volatilidad** | BTC y ETH (perpetuos): compra a mercado si el precio supera apertura + 0,6 × rango de ayer (solo si el cierre de ayer está sobre su media de 20 días) y cierra a las 00:00 UTC. Incluye funding y mide el deslizamiento real |
| 🌃 **Deriva nocturna (CME)** | Micro futuros de Nasdaq-100 (MNQ), Russell 2000 (M2K) y oro (MGC) a partes iguales: comprado de 16:00 a 9:30 de Nueva York cada día de bolsa. Precios de Yahoo (~15 min de retraso), anotados al precio exacto de esas horas; coste de Interactive Brokers (0,0075 % por operación) |
| 🌏 **Deriva nocturna internacional** | DAX, IBEX 35, Nikkei 225 y Hang Seng, una cuarta parte del capital en cada uno: comprado del cierre oficial a la apertura siguiente, cada mercado a su hora local. Velas diarias de Yahoo; coste de micro futuros (0,006 % por noche). Salió del escáner universal (RESULTS §20) |
| 🌏 **Deriva nocturna de Asia** | KOSPI (Corea) y Nifty 50 (India), mitad del capital en cada uno, con la misma mecánica que la internacional. Escáner universal, ronda 2 (RESULTS §21) |
| 📊 **IBS EE. UU.** | Nasdaq-100 (QQQ) y semiconductores (SMH): compra al cierre si el índice cierra en el 30 % bajo del rango del día y vende al primer cierre fuera de esa zona. Escáner universal, ronda 2 (RESULTS §21) |
| 📊 **IBS Nasdaq-100 en Hyperliquid** | La versión operable con 100 €: señal IBS a las 15:58 de Nueva York (velas de 1 minuto de QQQ) y ejecución en el perpetuo xyz:XYZ100 al precio real del libro, con la comisión vigente (vigila el "modo crecimiento") y el funding real. RESULTS §22 |
| 📊 **IBS Corea en Hyperliquid** | Igual que el del Nasdaq-100, con la señal del ETF EWY (Nueva York) y ejecución en el perpetuo xyz:EWY. RESULTS §23 |
| 📊 **IBS Intel en Hyperliquid** | A las 15:58 de Nueva York, si la acción INTC está en el 10 % más bajo de su rango del día (IBS < 0,1), compra el perpetuo xyz:INTC; vende cuando el IBS vuelve a ≥ 0,1. Reglas: ≥ 20 operaciones, gana tras costes y funding, peor caída mejor que −45 % (histórica −37 %), señal de las 15:58 igual a la del cierre ≥ 90 %. RESULTS §24 |
| ↩️ **Reversión Tesla en Hyperliquid** | A las 15:58, si TSLA cae hoy más de 1,5 desviaciones de sus últimas 20 sesiones, compra el perpetuo xyz:TSLA y vende al día siguiente salvo que vuelva a cumplirse. Reglas: ≥ 12 operaciones (unas 14 al año: prueba con poca potencia, lo que se valida sobre todo es la ejecución), gana tras costes y funding, peor caída mejor que −25 % (histórica −14 %), coincidencia de señal ≥ 90 %. RESULTS §24 |
| 📉 **RSI(2) S&P 500** | Compra al cierre cuando el RSI de 2 días baja de 10 con el S&P 500 sobre su media de 200 días; vende al cierre en que supera 70. Invertido ~20 % del tiempo. Escáner universal (RESULTS §20) |
| 🔁 **Microtransacciones v2** | *Market making* solo donde el spread deja margen: un escáner revisa cada minuto todos los perpetuos de OKX y elige las 3 de más volumen con spread ≥ 0,12 % (dejando un tick a cada lado) y ≥ 5 M$/día. Cotiza un tick por dentro del spread (primeros de la cola), cierre fijo con beneficio, salida a mercado a los 10 min o con −1 %, pausa de 5 min tras perder |
| 🔁 **Microtransacciones v3** | La v2 con stop al 3 % y hasta 30 min por operación: lo único que mejoró en las dos mitades de su diagnóstico (`research/mm2_diagnose.py`). Corre en paralelo a la v2 para compararlas en los mismos días |
| 🔁 **Microtransacciones v4** | Sin stop ajustado: a los 30 min el cierre baja al precio de empate, como mucho 4 h y stop de catástrofe al 10 %. Sale de la sección 10 del diagnóstico (aguantar hasta 4 h mejoraba en las dos mitades). Corre en paralelo a la v2 y la v3 |
| 🔁 **Microtransacciones v5** | La v4 pero cerrando a mercado en cuanto el precio medio queda en contra de la entrada ("cerrar al primer negativo") |
| 🔁 **Microtransacciones v6** | La v4 con stop al 0,2 %: corta pronto las pérdidas con un pequeño margen |
| 🔁 **Microtransacciones v7, v8 y v9** | La v4, la v5 y la v6 sin la pausa de 5 min tras una operación con pérdidas |
| 🔁 **Microtransacciones v10** | La v4 usando todo el capital (con lo ganado) repartido entre las monedas activas, en vez de un tercio fijo por entrada |
| 🧠 **Microtransacciones adaptativa** | Entra como la v2/v3/v4, pero en cada moneda elige con qué reglas salir (las de la versión que mejor va últimamente) o no opera, y se pausa sola si deja de funcionar. Diseño en `docs/capa_adaptativa.md` |
| 🔁 Microtransacciones v1 (parada) | Detenida por el freno (−20 %) el 14-12-2026; se queda como referencia. *Market making* en ADA, WLD y PI (perpetuos con spread ancho): orden de compra en el bid y de venta en el ask para ganar el spread. Modelo de cola pesimista, inventario máximo de un lote, cierre a mercado a los 3 min o con −0,3 % |
| 💧 **Proveedor de liquidez** | Uniswap v3 WETH/USDC 0,05 % en Base, simulado con los datos reales del fondo leídos de la blockchain cada 30 s. Dos variantes: rango ±20 % sin cubrir, y ±10 % con un corto en OKX que quita el riesgo de precio |
| 📊 **Rejilla (grid)** | ETH-USDT al contado en OKX: 20 escalones en ±20 % con órdenes límite. Mismo rango y regla de recolocación que la liquidez ±20 %, para compararlas |
| 🔀 **Arbitraje entre exchanges** | Medición: compara cada segundo OKX, Kraken y Bitvavo (BTC y ETH en euros y en USDT) y cuenta las veces que comprar en uno y vender en otro gana después de las dos comisiones |
| 💥 **Cascadas de liquidaciones** | Análisis (no opera) sobre las liquidaciones grabadas: `python -m edge_lab liquidations` |
| 🎙️ **Grabadora** | Mejor precio cada segundo, operaciones agregadas por segundo, liquidaciones y funding. Un SQLite por día, 120 días de retención |
| 📱 **Panel** | `https://edge.yoqze.com` (con contraseña): equity, ganado/perdido, peor caída, reglas de éxito y registro |
| 🌐 **Radar de Hyperliquid** | Solo datos (no opera): cada minuto, una foto de los ~160 mercados con volumen de Hyperliquid (cripto, acciones, índices, oro, petróleo, divisas, 24/7) con precio, funding, interés abierto y volumen; además precios y operaciones en vivo de una lista corta (`EDGE_HL_LIVE`). Sirve para buscar en qué mercado funciona cada estrategia |
| 📰 **Noticias** | Solo datos: titulares (Cointelegraph, Decrypt, The Block, MarketWatch), anuncios de listados y retiradas de OKX y Binance, y calendario macro, con la hora exacta en que se vieron y etiquetas automáticas. Gratis (sin API de pago). Se analizará más adelante si algún tipo de noticia anticipa el precio; los datos macro de impacto alto salen en el resumen diario |
| 💶 **Dinero real** (`edge_lab/execution.py`) | Convierte las decisiones de una estrategia en órdenes de Hyperliquid. Modo **ensayo** (por defecto): firma la orden real y pasa todos los frenos, pero no la envía. Modo **real**: la envía y comprueba lo ejecutado. Frenos: parada de emergencia, solo mercados autorizados y estrategias aprobadas por el director, tope por orden y sin apalancamiento, pérdida diaria máxima, precio razonable frente al oráculo. Reparto: la cuenta se divide a partes iguales entre las estrategias que están dentro, con un máximo del 50 % para cada una (RESULTS §25). Conectado a las cuatro estrategias de Hyperliquid |
| 🧭 **Director** | No opera: con reglas fijas propone cuánto capital real (`EDGE_REAL_CAPITAL`, 100 € por defecto) recibiría cada estrategia. Solo las que cumplen **todas** sus reglas y se pueden operar con ese capital; peso inverso a su volatilidad, máximo 50 % cada una; el resto en efectivo. Avisa por Telegram cuando una estrategia pasa a aprobada, a revisar o se detiene |
| 🔔 **Avisos** | Telegram (opcional): cada compra, venta, rebalanceo y alerta; **resumen diario a las 9:00 (hora canaria)** y **semanal los domingos**. Prueba: `python -m edge_lab summary --send` |

El porqué de cada estrategia, con datos y fuentes: [research/RESULTS.md](research/RESULTS.md).

## Plan por fases

| Fase | Capital | Qué ocurre | Para pasar a la siguiente |
|---|---|---|---|
| **0. Laboratorio** | 0 € | Todo en papel, 24/7 | Cumplir las reglas de éxito de abajo |
| **1. Validación** | 100 € | La estrategia que pase, con dinero real (claves de API **sin permiso de retiro**) | 3 meses con resultados reales parecidos a los de papel |
| **2. Crecimiento** | + aportaciones | Reinversión de todo | Caída máxima dentro de lo previsto |
| **3. Escala** | miles de € | Varias estrategias; vigilar que la ventaja aguanta con más capital | — |

Freno en cualquier fase: si una estrategia pierde más de lo que su historial considera normal, se para y se revisa.

### Reglas de éxito (fijadas el 14-12-2026, antes de ver ningún resultado)

**Hora mágica** — pasa a dinero real si, tras al menos **40 días** operados:
1. se ejecutan **≥ 80%** de las órdenes límite de entrada, y
2. el resultado acumulado es **positivo después de comisiones reales**.

**Tendencia** — su ventaja es de meses o años, así que en 8 semanas solo se valida la ejecución:
**56 días** funcionando sin errores y ejecutando lo que dice el modelo.

**Ruptura de volatilidad** (añadida el 14-12-2026) — pasa a dinero real si, tras al menos **60 días**:
1. la cuenta gana **después de comisiones y funding**, y
2. el deslizamiento medio de entrada (precio pagado frente al nivel) es **≤ 0,05%**.

**Microtransacciones** (añadida el 14-12-2026) — es un experimento: pasa a dinero real si, tras al menos
**30 días** y **200 operaciones completas**, la cuenta gana **después de comisiones**. Si la simulación
gana, antes de arriesgar dinero se comprobará con órdenes reales mínimas, porque el modelo de cola es la
parte más incierta de toda la simulación.

**Microtransacciones v2** (fijada el 14-12-2026, tras el diagnóstico de la v1 y antes de arrancarla) — cuenta
nueva de 100 $. Pasa a dinero real si, tras al menos **30 días** y **200 operaciones completas**, la cuenta gana
**después de comisiones**, con la misma comprobación previa con órdenes reales mínimas. El escáner registra además
qué porcentaje del tiempo hay alguna moneda que cumpla la regla: si es casi nunca, la conclusión es que esta vía
no está disponible para un particular con estas comisiones.

**Microtransacciones v3** (fijada el 15-12-2026, tras el diagnóstico de la v2 y antes de arrancarla) — cuenta nueva
de 100 $, mismas reglas que la v2 (30 días, 200 operaciones, ganar después de comisiones). Expectativa declarada de
antemano: perder menos que la v2, no ganar. Se considera que el cambio funciona si, en los mismos días, la v3
pierde menos que la v2 por operación; si además se confirma la hipótesis de la franja de 18 a 24 h UTC con días
nuevos, la siguiente versión puede combinar las dos.

**Microtransacciones v4** (fijada el 15-12-2026, antes de arrancarla) — cuenta nueva de 100 $, mismas reglas que
la v2 y la v3 (30 días, 200 operaciones, ganar después de comisiones). Riesgo declarado de antemano: la simulación
que la justifica es casi un solo día y una sola moneda que siempre volvía; sin stop ajustado, un desplome de una
moneda puede comerse cientos de operaciones buenas. Se anota también la peor operación: si alguna pasa del −6 % (la
peor de la simulación a 1 h) se revisa aunque la cuenta vaya ganando.

**Microtransacciones v5 y v6** (fijadas el 15-12-2026, antes de arrancarlas) — cuentas nuevas de 100 $, mismas
reglas que la v2/v3/v4 (30 días, 200 operaciones, ganar después de comisiones). Son la v4 cambiando solo el stop: la
v5 cierra en cuanto el precio medio queda en contra de la entrada; la v6, si el precio de cierre pierde más del 0,2 %.
Expectativa declarada (sección 4 del diagnóstico: stops más ajustados salían peor): las dos pierden más que la v4,
la v5 más que la v6. Se comparan con la v4 en los mismos días y monedas.

**Microtransacciones v7, v8 y v9** (fijadas el 15-12-2026, antes de arrancarlas) — cuentas nuevas de 100 $, mismas
reglas que la v2/v3/v4. Son la v4, la v5 y la v6 sin pausa tras pérdidas. Expectativa declarada (research/mm_cooldown.py):
diferencia pequeña con su pareja; la v7 casi igual que la v4 (la v4 casi nunca pierde), la v8 la que más cambia.

**Microtransacciones v10** (fijada el 16-12-2026, antes de arrancarla) — cuenta nueva de 100 $, mismas reglas que la
v2/v3/v4. Expectativa declarada: el mismo resultado por operación que la v4 y, sobre la cuenta, unas 2-3 veces su
rentabilidad y también sus caídas. Si una sola operación mala pesa mucho más que en la v4, se revisa.

**Ejecución parcial (16-12-2026, todas las microtransacciones desde la v2):** una operación del mercado a nuestro
precio solo nos ejecuta la cantidad que movió; antes se daba por ejecutada la orden entera. Una entrada parcial se
queda con lo ejecutado; un cierre parcial deja el resto en la cola. Hace el papel más conservador, sobre todo con
órdenes grandes como las de la v10.

**Microtransacciones adaptativa** (fijada el 15-12-2026, antes de arrancarla) — cuenta nueva de 100 $, mismas
reglas que la v2/v3/v4 (30 días, 200 operaciones, ganar después de comisiones). Parámetros fijos: vida media de 50
operaciones, mínimo 30 operaciones por versión y moneda, cota inferior al 80 %; freno por moneda si la pérdida
acumulada pasa del 3 % en las últimas 20 operaciones y del 5 % en las últimas 100. Se considera que aprender aporta si, en
los mismos días, su resultado por operación es mejor que la media de la v2, la v3 y la v4 (desde el 15-12 también elige entre las reglas de la v5 y la v6). Expectativa declarada: al principio operará poco (necesita 30 operaciones de cada versión en cada moneda).

**Deriva nocturna (CME)** (fijada el 14-12-2026) — la ventaja (~0,035 % por noche) no se puede confirmar con
pocas semanas de datos: la evidencia son 20-25 años de backtest (`research/indices.py`). El papel valida la
ejecución. Pasa a dinero real si, tras al menos **60 noches**: la diferencia media con el backtest de esas mismas
noches es **≤ 0,02 %** y la peor caída no supera el **−25 %**. Para operarla en real hace falta una cuenta de
Interactive Brokers con ~3.000-5.000 $ por micro futuro sin apalancarse en exceso (un MNQ mueve ~53.000 $).

**Deriva nocturna internacional** (fijada el 14-12-2026, antes de arrancarla) — pasa a dinero real (micro
futuros) si, tras al menos **60 noches por mercado**: gana después de costes (media por noche > 0) y su peor
caída es mejor que **−30 %** (histórica: −17 % a −34 %). Antes de dinero real, validar con datos de futuros
(Interactive Brokers) que la ejecución se parece al índice.

**RSI(2) S&P 500** (fijada el 14-12-2026, antes de arrancarla) — pasa a dinero real si, tras al menos
**10 operaciones completas** (~9-12 meses): gana después de costes y su peor caída es mejor que **−15 %**.

**Deriva nocturna de Asia** (fijada el 14-12-2026, antes de arrancarla) — pasa a dinero real si, tras al menos
**60 noches por mercado** (KOSPI y Nifty 50): gana después de costes (0,02 % por noche) y su peor caída es mejor
que **−30 %** (histórica: −21 % a −27 %). Antes de dinero real, validar la ejecución con futuros (mini KOSPI 200,
GIFT Nifty).

**IBS EE. UU.** (fijada el 14-12-2026, antes de arrancarla) — pasa a dinero real si, tras al menos **30
operaciones completas** (Nasdaq-100 y semiconductores juntos): gana después de costes y su peor caída es mejor
que **−25 %** (histórica: −15 % a −20 %). Antes de dinero real, resolver el instrumento (los ETFs de EE. UU. no
se pueden comprar desde España: micro futuro MNQ; para semiconductores, CFD o UCITS).

**IBS Nasdaq-100 en Hyperliquid** (fijada el 14-12-2026, antes de arrancarla) — candidata a los 100 € reales
si, tras al menos **30 operaciones completas**: gana después de comisiones y funding, su peor caída es mejor que
**−25 %** (histórica −16 %) y la señal de las 15:58 coincide con la del cierre oficial en **≥ 90 %** de al menos
20 días comprobados. Si xyz desactiva el modo crecimiento, se avisa y se reevalúa con la comisión normal.

**IBS Corea en Hyperliquid** (fijada el 14-12-2026, antes de arrancarla) — mismas reglas que el del Nasdaq-100:
**30 operaciones completas**, gana después de comisiones y funding, peor caída mejor que **−25 %** (histórica
−21 %) y señal de las 15:58 igual a la del cierre en **≥ 90 %** de al menos 20 días comprobados.

**Proveedor de liquidez** (añadido el 14-12-2026) — pasa a dinero real si, tras al menos **60 días**:
1. gana **después de todos los costes** (red, cambios, y en la cubierta también comisiones del corto y funding), y
2. sin cubrir: gana **más que guardar la misma mezcla de ETH y USDC** (las comisiones superan la pérdida
   impermanente); cubierta: su peor caída no pasa del **−10 %**.

**Rejilla** (añadida el 14-12-2026) — pasa a dinero real si, tras al menos **60 días**, gana después de
comisiones **y** gana más que la liquidez ±20 % en el mismo periodo (si no, la liquidez es la mejor versión de
la misma idea).

**Arbitraje entre exchanges** (añadido el 14-12-2026) — es una medición. Merece una versión real solo si, tras
**30 días**, hay de media **≥ 1 oportunidad al día que dure ≥ 2 s con margen neto ≥ 0,05 %** y el beneficio
simulado es positivo. Aun así, antes habría que contar el coste de tener dinero en dos exchanges.

**Cascadas de liquidaciones** (hipótesis fijada el 14-12-2026) — se analiza a partir del **15-01-2027** con
≥ 30 días grabados. El umbral se calcula con la primera mitad y el resultado se mide en la segunda; pasa a
estrategia en papel si hay ≥ 20 casos y la rentabilidad neta media a 1 h es positiva con t ≥ 2.

**Grabadora** — una idea nueva solo se prueba si gana con datos grabados **posteriores** a formularla.

No se cambian las reglas a la vista de los datos.

## Instalación en el VPS

Requisitos: el VPS de yoqze (Ubuntu 24.04 con usuario `deploy`, PM2 y Caddy, igual que Hanyo).
Entra por SSH como `ubuntu` y ejecuta (igual que Hanyo; requiere que el repositorio sea público):

```bash
curl -fsSL https://raw.githubusercontent.com/r3b0rNjHs/edge-lab/main/deploy/setup.sh -o setup.sh && bash setup.sh
```

El script instala Python, clona el repositorio (si es privado, te muestra una **Deploy Key** de solo lectura
para añadir en GitHub), pide los datos de Telegram (opcional) y la contraseña del panel, y lo deja corriendo
en PM2. Después, añade en IONOS el registro DNS `A  edge → IP del VPS`.

Comandos útiles en el VPS:

```bash
sudo -u deploy pm2 logs edge-lab        # ver lo que hace
sudo -u deploy pm2 status
sudo -u deploy bash -lc 'cd ~/edge-lab && bash deploy/deploy.sh'   # actualizar a mano
sudo -u deploy bash -lc 'cd ~/edge-lab && .venv/bin/python -m edge_lab report'
```

Despliegue automático en cada push a `main`: los mismos secretos que Hanyo (`VPS_HOST`, `VPS_USER`,
`VPS_SSH_KEY`) y la variable `DEPLOY_ENABLED=true`.

### Telegram (2 minutos)

1. En Telegram habla con **@BotFather** → `/newbot` → copia el token.
2. Escribe cualquier cosa a tu bot nuevo.
3. Abre `https://api.telegram.org/bot<TOKEN>/getUpdates` y copia `chat.id`.
4. Pon ambos en `~/edge-lab/.env` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) y reinicia: `pm2 restart edge-lab`.

## Dinero real: parada de emergencia

- Desde el VPS: `sudo -u deploy bash -lc 'cd ~/edge-lab && .venv/bin/python -m edge_lab parar'` (y `reanudar`).
- Desde Telegram, escribiendo a tu bot: `/parar`, `/reanudar` o `/estado` (solo atiende a tu chat).
- Con la parada activa no sale ninguna orden y, en modo real, se cierran las posiciones en menos de 15 s.
- El paso a modo real lo hace la persona, no el bot: `EDGE_EXEC_MODE=real` en `.env` con la clave de una cartera
  de API sin permiso de retiro. Aun así, solo opera estrategias que el director tenga aprobadas.

## Copia de seguridad

Cada noche (04:20 UTC) el VPS vuelca el registro de operaciones y las noticias a texto (un `.sql` por tabla)
y lo sube al repositorio privado `r3b0rNjHs/edge-lab-backup`. Configuración, una sola vez, como `ubuntu`:

```bash
sudo -u deploy bash -lc 'cd ~/edge-lab && git pull -q' && bash <(sudo cat /home/deploy/edge-lab/deploy/setup_backup.sh)
```

Restaurar: `git clone` del repositorio de copias y
`python -c "from edge_lab.backup import restore; from pathlib import Path; restore(Path('ledger'), Path('data/ledger.sqlite'))"`.
La grabadora de mercado no se copia (~200 MB/día).

## Desarrollo

```bash
python -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest -q
.venv/bin/python -m edge_lab run --feed rest --seconds 60   # prueba local (REST en vez de WebSocket)
.venv/bin/python -m edge_lab trend-preview                  # pesos objetivo de hoy
```

```
edge_lab/
  app.py            proceso principal: bucles de datos, estrategias, panel y mantenimiento
  feed.py           WebSocket público de OKX (producción) o sondeo REST (pruebas)
  okx.py            cliente REST de OKX (solo datos públicos)
  market.py         estado de mercado en memoria
  recorder.py       grabadora diaria en SQLite
  ledger.py         contabilidad en papel (cuentas, ejecuciones, equity, eventos)
  metrics.py        peor caída, ganado/perdido, tasa de acierto…
  dashboard.py      genera state.json para el panel + reglas de éxito
  strategies/       night_hour.py, trend.py
web/index.html      panel (lee state.json); web/vendor/ gráficos, fuentes e iconos
deploy/             setup.sh, deploy.sh, PM2, Caddy
research/           backtests reproducibles y RESULTS.md
```

## Aviso

Esto es un experimento personal, no asesoramiento financiero. Operar con criptoactivos y derivados puede hacer
perder todo el dinero invertido. En España, las ganancias tributan en la base del ahorro.
