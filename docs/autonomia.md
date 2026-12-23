# Autonomía: que el laboratorio decida, aprenda y crezca solo

Escrito el 17-12-2026 a partir de lo que pide el usuario: «que funcione solo y consigamos que vaya evolucionando de tal
manera que se sostenga el solito en la toma de decisiones y que cuando confirmemos que va bien, darle el poder de
actuar con dinero real (empezando de menos a mas para ir sopesando y viendo claro)».

## 1. La idea en una frase

Un sistema que **busca, prueba, elige y reparte el dinero por sí mismo**, con reglas que se fijan antes de ver los
resultados, y que va ganando permiso para usar dinero real paso a paso, solo cuando sus propias cifras lo justifican.
El usuario fija el techo y puede pararlo todo; el resto lo decide el sistema.

## 2. Qué decide quién (la parte importante)

«Que decida solo» no significa que una IA improvise con el dinero. Las decisiones se reparten así:

| Decisión | Quién la toma | Por qué así |
|---|---|---|
| Entrar o salir de una operación (cada segundo) | Las reglas de cada estrategia + el cerebro | Tiene que ser instantáneo, barato y repetible |
| Qué estrategias siguen vivas, cuáles se retiran | **El torneo** (§4), con reglas fijas | Si lo decide alguien a la vista de los resultados, se engaña |
| Cuánto dinero real recibe cada una | **El director** + **la escalera** (§5) | Mismo motivo; además es lo más peligroso |
| Inventar versiones nuevas, explicar lo que pasa | **La IA** (el investigador) | Es lo que una IA hace bien: razonar y proponer |
| Frenar en una emergencia | Los frenos automáticos al instante; la IA después | Una IA tarda minutos; un freno, milisegundos |
| El techo de dinero real y el botón de parar | **El usuario** | Lo único que nunca se delega |

**Regla de oro: la IA solo puede quitar riesgo, nunca añadirlo.** Puede proponer versiones (que empiezan en papel),
pausar o reducir. Subir dinero real solo lo hace la escalera cuando se cumplen sus condiciones.

## 3. El ciclo completo

```
        ┌──────────── IA (investigador): inventa variantes y explica lo que pasa ───────────┐
        ▼                                                                                   │
   candidatas en papel ──► torneo: reglas fijas eligen y retiran ──► aprobadas ──► escalera de
   (genoma, §4)            (con datos hacia delante)                 (director)    dinero real (§5)
        ▲                                                                                   │
        └─────── resultados reales y en papel, auditoría, cerebro reentrenado cada noche ──┘
```

Todo funciona solo excepto dos cosas, que siguen siendo del usuario: fijar el techo de dinero real y aprobar el
**código** nuevo (las variaciones de parámetros no necesitan aprobación, ver §4).

## 4. El genoma y el torneo: que evolucione solo

Hoy, cada versión nueva es código que el usuario tiene que aprobar y desplegar. Así el sistema no puede evolucionar
solo. La solución: separar **la familia** (código revisado una vez) de **sus variantes** (datos).

- **Genoma:** un archivo `research/genoma.json` con variantes de familias ya existentes, cada una con sus parámetros
  dentro de rangos permitidos. Ejemplo para microtransacciones: spread mínimo, tiempo hasta el empate, plazo máximo,
  stop de catástrofe, pausa tras pérdidas, tamaño. Nada de código: si un parámetro sale de su rango, el VPS rechaza
  la variante.
- **El investigador** puede añadir variantes al genoma cada día (con su regla fijada en el registro de ideas). Como
  son datos validados y siempre empiezan en papel, **entran solas** en el laboratorio sin que el usuario despliegue.
  Las ideas que necesitan código nuevo siguen yendo en un PR.
- **El torneo**, con reglas fijas, cada noche:
  - Plazas limitadas (p. ej. 12 variantes vivas por familia; 16 en sucesos desde el 23-12, porque comparten una sola lectura de las fuentes), para no probar infinitas cosas y acabar eligiendo
    a la afortunada.
  - Una variante se **retira** si, pasado su periodo mínimo, va peor que la versión base de su familia en todo el
    periodo y en las dos mitades.
  - Una variante **gana** si va mejor que la base con la regla del marcador (`edge_lab/scoreboard.py`) y además
    supera una corrección por el número de variantes probadas (cuantas más se prueben, más tiene que ganar).
  - Las ganadoras pasan a ser candidatas para el director, con las reglas de éxito de su familia.
- **Familia «sucesos» (17-12-2026):** estrategias de sucesos descritas como datos (`edge_lab/events.py`). Una variante
  dice qué suceso mira (funding extremo, listado de Binance o desbloqueo de tokens), su filtro, cuándo entra respecto al
  suceso, cuánto aguanta, en qué sentido, si se cubre con BTC y si lleva stop de catástrofe. No tiene versión base con
  la que compararse, así que el torneo la juzga con **reglas absolutas, fijadas el 17-12-2026 antes de que exista
  ninguna variante**:
  1. Freno: si su cuenta cae un 20 %, se detiene y se retira.
  2. Periodo mínimo: no se juzga antes de 14 días y 20 sucesos cerrados.
  3. Retiro: pasado el mínimo, si la media neta por suceso es ≤ 0 en todo el periodo o en alguna de sus dos mitades
     (por fecha de cierre).
  4. Victoria: ≥ 40 sucesos cerrados; media neta > 0 en todo y en las dos mitades; mediana > 0; y t sobre las medias
     por día ≥ 2 + 0,5·log2(N), con N = variantes de sucesos probadas.
  5. Plazo: si a los 120 días no ha ganado, se retira.
  Las ganadoras son candidatas del director, como las demás. Las tres estrategias de sucesos ya en marcha
  (`funding_extreme`, `listing_binance`, `token_unlocks`) siguen como están: el genoma no las toca.
- **Cartera de ventajas (reglas fijadas el 17-12-2026, antes de construirla):** el objetivo deja de ser «una
  ganadora» y pasa a ser una cartera de ventajas modestas que no se mueven juntas.
  1. Director: al repartir entre las aprobadas, dos estrategias cuyas rentabilidades diarias tengan correlación
     ≥ 0,7 (con ≥ 20 días en común) cuentan como un grupo y se reparten el peso de una sola.
  2. Cartera en papel (`edge_lab/portfolio.py`), para tener evidencia de la combinación antes que de cada pieza: cada
     lunes (UTC) elige sus miembros entre las estrategias del panel que no estén detenidas, con ≥ 10 operaciones
     cerradas y media por operación > 0 y ≥ 10 días de serie (las variantes del genoma solo si ganaron el torneo, y
     nunca las mediciones). Pesos: inversos a la volatilidad diaria, con el mismo agrupamiento por correlación, como
     mucho un 30 % cada una. Cada día suma la rentabilidad diaria de cada miembro por su peso. Solo cuenta hacia
     delante: los días anteriores a que un miembro entre no cuentan.
  3. La cartera «pasa» con ≥ 60 días de serie, rentabilidad > 0 en todo y en las dos mitades, t ≥ 2 sobre las
     rentabilidades diarias y peor caída mejor que −15 %. Pasar no da dinero real por sí solo: el director sigue
     exigiendo que cada pieza cumpla sus reglas; pasar dice que la combinación funciona y que conviene priorizarla.
- **El cerebro** se reentrena solo cada noche con la ventana más reciente; un modelo nuevo solo sustituye al
  anterior si pasa la validación hacia delante (`research/brain_train.py`) y, para decidir, la sombra (§7 de
  `docs/cerebro.md`).

## 5. La escalera de dinero real: de menos a más

El módulo de dinero real ya existe para dos sitios, con los mismos frenos (parada de emergencia común, tope por orden,
pérdida diaria máxima, control de precio, sin apalancamiento) y el mismo reparto:
- `edge_lab/execution.py`: Hyperliquid, cartera de API sin permiso de retiro.
- `edge_lab/execution_okx.py` (18-12-2026): las X-Perps de OKX Europe (MiFID II, CNMV registro 5024), la vía regulada
  desde España. Clave de API de OKX con permiso de operar y sin permiso de retirar; apalancamiento 1 en margen aislado.
  Opera `ibs_xp_qqq`, `ibs_xp_soxl` y `vix_xp_soxl` cuando el director las apruebe. Empieza en ensayo (EDGE_OKX_EXEC_MODE). Falta que el capital **suba y baje solo**:

| Peldaño | Capital real | Para subir al siguiente (todo a la vez) |
|---|---|---|
| 0 | 0 € (ensayo: firma las órdenes sin enviarlas) | El director aprueba la estrategia |
| 1 | 10-15 € (el mínimo de Hyperliquid) | 30 días · resultado real ≥ 0 · diferencia real/papel por operación pequeña · ningún freno saltado |
| 2 | 25 € | 30 días más con las mismas condiciones |
| 3 | 50 € | Ídem |
| 4 | 100 € | Ídem; a partir de aquí, el techo que fije el usuario |

- **Bajar es automático e inmediato:** una caída mayor que la de su backtest, o que real y papel se separen, baja un
  peldaño; saltar un freno lo pone a 0 € y avisa.
- **El techo lo fija el usuario** (`EDGE_REAL_CAPITAL`) y la escalera nunca lo supera. Subir el techo es la única
  decisión de dinero que no se delega.
- Las cifras exactas de cada condición se fijarán por escrito antes de activar el peldaño 1, como todas las reglas.

## 6. La IA que vigila: despierta cuando pasa algo

### 6.1 Cómo se despierta (investigado el 17-12-2026)

Claude Code permite lanzar una tarea programada desde fuera con una llamada HTTP (en vista previa: puede cambiar):
`POST https://api.anthropic.com/v1/claude_code/routines/{trig_…}/fire` con `Authorization: Bearer <token>`,
`anthropic-version`, y un campo `text` de hasta 64 KB que la sesión recibe dentro de `<routine-fire-payload>`.
Responde con el enlace de la sesión creada. Fuentes: code.claude.com/docs/en/routines y
platform.claude.com/docs/en/api/claude-code/routines-fire.

- **El token solo sirve para disparar ESA tarea**: no lee nada, no toca otras tareas ni la cuenta. Si se filtra, lo
  peor que puede pasar es que alguien lance sesiones de esa tarea. Se regenera o se borra desde la web.
- **Va con el plan del usuario, sin API de pago**: cada sesión gasta del uso del plan Pro, igual que una conversación.
  Límites: 30 lanzamientos por hora por tarea y 100 por cuenta. Sin idempotencia: cada llamada crea una sesión, así que
  el VPS no debe reintentar a ciegas.
- **El token se crea en la web** (claude.ai/code/routines → la tarea → Trigger → API → Generate token); se ve una sola
  vez. Se guarda en el `.env` del VPS.

### 6.2 Diseño

1. **Oyente (VPS, reglas, 24/7).** Detecta: una pérdida grande (< −6 % en una operación), una estrategia o variante
   detenida por su freno, un cambio de estado del director, la parada del dinero real, una racha de errores. Lo urgente
   ya lo hacen los frenos al instante.
2. **Despertador.** Llama a una tarea **distinta** del investigador diario («Vigilante edge-lab», sin horario, solo por
   API) con el suceso y una foto compacta del laboratorio en `text` (estado de las estrategias afectadas, últimas
   operaciones y eventos, auditoría): así no depende de la copia de las 04:20. Topes para no gastar el plan: como mucho
   6 al día y una vez cada 3 h por tipo de suceso; nunca reintenta.
3. **La IA razona y elige** de una lista cerrada que solo quita riesgo: pausar o reanudar una estrategia o variante en
   papel, pausar una moneda, cerrar una posición en papel, o solo avisar. Explica el porqué en 3 líneas.
4. **Buzón.** Escribe la acción en `acciones.json` de la rama `acciones` (solo añadir). El VPS la lee cada 2 min,
   comprueba que está en la lista y que es reciente, la ejecuta, la apunta con su motivo y avisa por Telegram con
   `/deshacer <id>`. La IA nunca entra en el servidor.

**Construido el 17-12-2026:** `edge_lab/watcher.py` (oyente, despertador y buzón), bucle `watcher_loop` en la app (oyente cada minuto, buzón cada 2 min), `/deshacer <id>` por Telegram, instrucciones en `docs/investigador/VIGILANTE.md` y la tarea «Vigilante edge-lab» (`trig_015RmuTmcV1bEtuSmP9biYKH`, sin horario). Las pausas del vigilante solo existen en las microtransacciones y sus variantes (`paused`: no abre nuevas). Falta que el usuario le añada el disparador por API en la web y ponga `EDGE_WATCH_URL` y `EDGE_WATCH_TOKEN` en el `.env`; sin ellos, el oyente solo apunta en el registro cuándo habría despertado a la IA.

## 7. Lo que no cambia

- Las reglas se fijan antes de ver resultados; la IA no puede cambiarlas (`docs/investigador/INSTRUCCIONES.md` §0).
- Sin claves con permiso de retiro. El dinero real está en una cartera aparte; lo que haya fuera no es accesible.
- La parada de emergencia (`/parar` por Telegram o `python -m edge_lab parar`) siempre gana a todo.
- Sin ventaja real, no hay autonomía que valga: el sistema ayuda a encontrarla y a no perder mientras tanto, no la
  crea. Si nada pasa sus reglas, la escalera se queda en 0 € y eso también es un buen resultado.

## 8. Orden de construcción

| Paso | Qué | Necesita |
|---|---|---|
| 1 ✅ (17-12) | Genoma + torneo de microtransacciones (variantes como datos, entran solas en papel, retiro y victoria automáticos): `edge_lab/genome.py`, `edge_lab/tournament.py`, `python -m edge_lab genoma` | Nada nuevo; reutiliza la familia market_maker_v2 |
| 2 | Cerebro: reentreno nocturno automático y sustitución solo si valida | La grabadora con días suficientes (06-01) |
| 3 ⏸ (decisión del usuario, 17-12: no por ahora; basta el director con un capital inicial pequeño fijado por él y los frenos de `execution.py`) | Escalera de dinero real con las cifras fijadas por escrito | Que alguna estrategia esté aprobada; el usuario activa el modo real y fija el techo |
| 4 ✅ (17-12) | Oyente + IA por eventos + buzón de acciones | Falta el token de la tarea en el `.env` del VPS (§6) |

El paso 1 es el que hace que el sistema empiece a evolucionar solo, y se puede construir ya.
