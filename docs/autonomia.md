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
  - Plazas limitadas (p. ej. 12 variantes vivas por familia), para no probar infinitas cosas y acabar eligiendo
    a la afortunada.
  - Una variante se **retira** si, pasado su periodo mínimo, va peor que la versión base de su familia en todo el
    periodo y en las dos mitades.
  - Una variante **gana** si va mejor que la base con la regla del marcador (`edge_lab/scoreboard.py`) y además
    supera una corrección por el número de variantes probadas (cuantas más se prueben, más tiene que ganar).
  - Las ganadoras pasan a ser candidatas para el director, con las reglas de éxito de su familia.
- **El cerebro** se reentrena solo cada noche con la ventana más reciente; un modelo nuevo solo sustituye al
  anterior si pasa la validación hacia delante (`research/brain_train.py`) y, para decidir, la sombra (§7 de
  `docs/cerebro.md`).

## 5. La escalera de dinero real: de menos a más

El módulo de dinero real ya existe (`edge_lab/execution.py`, Hyperliquid, cartera sin permiso de retiro, con parada
de emergencia, tope por orden, pérdida diaria máxima y control de precio). Falta que el capital **suba y baje solo**:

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

El oyente (reglas en el VPS, 24/7) detecta situaciones que merecen pensar: una pérdida grande, una estrategia que se
rompe, un cambio brusco de mercado, una noticia fuerte sobre lo que hay abierto, real y papel que se separan. Entonces:

1. **Al instante**, los frenos automáticos hacen lo urgente (no depende de la IA).
2. **Se despierta a la IA** con lo ocurrido. Razona y elige de una **lista cerrada de acciones**, todas para quitar
   riesgo: pausar una estrategia o una moneda, bajar un peldaño, cerrar una posición, avisar con su explicación.
3. **Actúa por un buzón:** escribe la acción; el VPS la lee, comprueba que está en la lista y la ejecuta. La IA nunca
   entra en el servidor. Cada acción queda apuntada con su motivo y se puede deshacer desde Telegram.

Pendiente de investigar antes de construirlo: cómo despertar a la IA desde el VPS. Las opciones son lanzar una sesión
en la nube con el plan Pro, si hay una forma segura y limitada (la credencial guardada en el VPS solo debería poder
eso), o pagar la API con un modelo pequeño (calcular el coste antes). Mientras tanto, el investigador diario cubre la
parte de pensar, y los frenos la de reaccionar.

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
| 4 | Oyente + IA por eventos + buzón de acciones | Investigar cómo despertarla (§6) |

El paso 1 es el que hace que el sistema empiece a evolucionar solo, y se puede construir ya.
