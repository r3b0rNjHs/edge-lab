# El investigador: que el laboratorio piense cómo mejorar

Documento de diseño (16-12-2026). Amplía el «nivel 4, agente analista» de `docs/cerebro.md` §4.4: no solo un diario,
sino el ciclo completo de investigación que hasta ahora hacemos nosotros dos en esta conversación.

> Petición del usuario: «que el cerebro haga de nosotros, osease que piense como mejorar, nuevas maneras de hacerlo y
> que inspeccione lo que va pasando y encuentre puntos debiles y fuertes para mejorar con el objetivo claro de buscar
> rentabilidad del capital».

## 1. Lo que hacemos ahora a mano (y que hay que automatizar)

Mirando estos días, el trabajo se repite siempre en el mismo ciclo:

1. **Observar:** el resumen diario, `analizar`, `report` y `comparar`.
2. **Diagnosticar:** encontrar dónde se pierde. Por ejemplo, los cierres por tiempo y por stop en Microtransacciones,
   la caída de O tras un bombeo o la selección adversa: un 4,5 % de pérdidas grandes en vivo frente a un 1,7 % en el
   historial.
3. **Proponer una hipótesis:** «sin stop, empate a los 30 min», «pausa tras una pérdida», «el cerebro con el libro de
   órdenes».
4. **Fijar la regla antes de mirar:** las expectativas de `comparar` o los criterios de la §7.
5. **Probar:** con un script de `research/` sobre el historial o la grabadora.
6. **Decidir:** lanzar una versión nueva en papel o dejarlo, y el usuario aprueba.
7. **Recordar:** anotarlo en el ROADMAP, el calendario y el registro.

El investigador tiene que hacer los pasos 1 a 5 solo y presentar el 6 ya preparado. El 7 lo hace solo.

## 2. El objetivo, escrito para que una máquina lo pueda perseguir

«Buscar rentabilidad» hay que concretarlo, porque si no se acaba persiguiendo lo que salió bien por suerte:

- **Qué se maximiza:** el rendimiento **neto** de la cartera de papel (después de comisiones, deslizamiento y funding),
  medido hacia delante, en los días posteriores a cada decisión.
- **Con qué límites:** que la peor caída de la cartera no pase del límite de las reglas del README; que no se toquen
  las reglas fijadas; y que nada pase a dinero real sin el director y sin el usuario.
- **Cómo se mide el avance:** un marcador semanal con la rentabilidad de la cartera, la de cada estrategia, el
  número de ideas probadas, las que pasaron, las que fallaron en papel y por qué.
- **Lo que cuenta como éxito del investigador:** no el número de ideas, sino cuántas versiones que propuso **ganan
  en papel** frente a la versión de la que salieron.

## 3. Arquitectura: ojos en el VPS, cabeza en la nube

Hay dos piezas, porque el VPS tiene los datos y el plan de Claude tiene la inteligencia, y ninguno tiene las dos
cosas.

```
VPS (cada noche, sin IA, gratis)              Nube (cada día, Claude con el plan del usuario)
┌──────────────────────────────┐              ┌──────────────────────────────────────────────┐
│ Auditor                      │   copia de   │ Investigador                                 │
│ · reglas fijas que buscan    │  seguridad   │ · lee el auditor, el diario y las ideas      │
│   puntos débiles y fuertes   │ ───────────► │ · elige 1-3 ideas y fija sus reglas          │
│ · informe compacto (JSON+MD) │  (GitHub     │ · las prueba con los datos de la copia       │
│ · avisos por Telegram        │   privado)   │ · escribe el diario y propone en una rama    │
└──────────────────────────────┘              │ · avisa al móvil                             │
                                              └──────────────────────────────────────────────┘
                                                          │ propuesta (PR en borrador)
                                                          ▼
                                              El usuario aprueba → se despliega como versión nueva EN PAPEL
```

### 3.1 El auditor (VPS, cada noche, determinista)

Un script con **reglas fijas**: siempre mira lo mismo y de la misma forma. Es barato y ve todo, también la grabadora,
que es demasiado grande para la copia de seguridad.

Qué mira cada noche, por estrategia:

| Mira | Ejemplo de hallazgo |
|---|---|
| **Desviación respecto a lo esperado** (backtest o expectativa fijada) | «IBS Intel gana el doble de lo esperado (puede ser suerte: 3 operaciones)» |
| **Atribución de pérdidas:** por motivo de cierre, moneda, hora, lado, duración y régimen de volatilidad | «el 80 % de lo perdido en v4 viene de 3 cierres por stop tras subidas > 4 % en 15 min» |
| **Calidad de ejecución:** ejecución de órdenes límite, deslizamiento y selección adversa (precio 1/5/30 min tras la ejecución) | «tras cada compra ejecutada el precio baja de media un 0,08 % en 1 min» |
| **Comparación entre versiones:** solo en las horas en que coincidieron (como `comparar`) | «v10 = v4 ×1,7 en caída; dentro de lo esperado» |
| **Salud:** reinicios, huecos de datos, errores y latencia | «la grabadora no guardó 2 h de GRVT» |
| **Cerebro:** calibración de la sombra y lo que predijo mal | «dijo 1 % y pasó un 5 % en monedas recién elegidas» |

Claude apunta en `research/auditoria_revisada.json` lo que ya ha revisado de cada auditoría: estado (arreglado, conocido, sin acción o a medir) y una nota que remite a la sección o tarea. El panel lo muestra en cada hallazgo y cuenta aparte lo pendiente. **La tanda de la mañana del investigador revisa cada auditoría nueva y lo apunta en su PR** (INSTRUCCIONES.md §2.1, decisión del usuario del 25-12). **Lo lee antes de elegir:** lo marcado como «conocido» o «sin acción» no se vuelve a investigar, salvo que traiga una idea nueva con su regla. El auditor escribe `audit/AAAA-MM-DD.json` (cifras) y `.md` (texto), que van a la copia de seguridad, y manda por
Telegram solo lo que salta un umbral fijado. Cada hallazgo lleva un **tamaño de muestra** y la etiqueta «indicio» o
«evidencia», para no confundir el ruido con la señal.

### 3.2 El investigador (nube, cada día, Claude)

Una **tarea programada de Claude Code** (un tipo de sesión en la nube como esta), con el plan del usuario y sin
pagar API. Cada día (decisión del usuario del 16-12; el diseño proponía cada semana), después de la auditoría:

1. **Lee:** el repositorio, la copia de seguridad (registro, noticias, memoria del cerebro y auditorías), el diario
   anterior y el **registro de ideas**.
2. **Diagnostica:** ¿qué ha cambiado desde la semana pasada? ¿qué confirma o desmiente lo que se esperaba?
3. **Elige 1-3 ideas**, nuevas o del registro. Fuentes de ideas:
   - los puntos débiles del auditor;
   - lo que el cerebro predijo mal;
   - la literatura (puede buscar en la web: artículos y documentación);
   - variantes de lo que funciona («IBS va bien en Intel y Corea: ¿y en otros mercados de Hyperliquid?»);
   - ideas del usuario apuntadas en el registro.
4. **Fija la regla de cada idea antes de probarla:** la escribe en el registro con fecha, igual que hacemos ahora.
5. **Prueba:** escribe o reutiliza un script de `research/` y lo ejecuta con los datos de la copia. Siempre hacia
   delante, con costes ×1 y ×2, y en las dos mitades.
6. **Propone** en una rama `investigador/AAAA-MM-DD`, con un PR en borrador que incluye:
   - el diario de la semana (`docs/investigador/diario/AAAA-MM-DD.md`): qué vio, qué probó y qué salió;
   - el registro de ideas actualizado;
   - si una idea pasa, **la versión nueva ya programada y con tests**, lista para que el usuario la apruebe y la
     despliegue en papel.
7. **Avisa** al móvil con un resumen de 3 líneas.

**Lo que no hace nunca:** desplegar, fusionar su propia rama, tocar las reglas fijadas, el módulo de dinero real o
los secretos, ni cambiar una estrategia que ya está en marcha. Las mejoras siempre entran como **versión nueva en
papel**, que es como ya trabajamos.

## 4. Para que no se engañe (y no nos engañe)

Un investigador que prueba muchas ideas encontrará alguna que «funciona» por pura suerte. Es el riesgo número uno,
y por eso estas reglas son la parte más importante del diseño:

1. **Registro de ideas con todo lo probado** (`research/ideas.json` más su versión legible): idea, fecha, regla
   fijada, datos usados, resultado y estado (pendiente, probada, en papel, descartada o reabierta). Nada se prueba
   sin apuntarlo antes. Así se sabe cuántas cosas se probaron y no se repite lo ya descartado.
   Las ideas abiertas (pendiente, probando, reabierta) llevan `"datos": {"usa": …, "falta": …}`: qué datos ya tenemos y dónde, y cuáles no
   hay y cómo se conseguirían, mirando `docs/datos.md` (§6, petición del usuario 2-1-2027). Sin ese campo no pasan los tests.
2. **Corrección por número de pruebas:** cuantas más ideas se prueban, más exigente es la barra (Sharpe deflactado,
   como en `robust_paper.py`).
3. **El papel es el examen final.** Un backtest bueno solo da derecho a una versión en papel. Lo que decide es el
   resultado en papel hacia delante, con la fecha de revisión en el calendario.
4. **Datos que ve frente a datos que no ve:** la regla de cada idea se fija antes de ejecutarla. Si la prueba se
   repite con otros parámetros, cuenta como una idea más.
5. **Las reglas del README no las toca nunca.** Tampoco las expectativas ya fijadas.
6. **Límite de versiones vivas:** como mucho N versiones en papel a la vez por familia, para que el VPS y la
   comparación sigan siendo manejables. Para entrar una, sale la peor ya revisada.
7. **Sesgo del futuro visto:** Claude conoce el mercado hasta su fecha de corte, así que sus ideas sobre datos
   antiguos están contaminadas. Por eso la prueba que cuenta es siempre con **nuestros datos en vivo**, que son
   posteriores.

## 5. Lo que el usuario sigue haciendo

- Leer el aviso semanal y el diario (5 minutos).
- **Aprobar o rechazar** cada propuesta: fusionar el PR y desplegar.
- Añadir ideas al registro cuando se le ocurran (puede decírmelo y lo apunto).
- Decidir sobre dinero real.

## 6. Límites honestos

- **No crea rentabilidad de la nada.** Si el mercado no tiene un hueco aprovechable con nuestros costes, lo que hará
  es demostrarlo antes y mejor. Eso también ahorra dinero.
- **El plan Pro tiene límites de uso.** El usuario eligió una sesión diaria (16-12). Para que no choque con su uso
  normal, la sesión es acotada (1-3 ideas, sin rehacer lo que ya hizo) y a una hora en que no la usa; si se queda
  corta o molesta, se pasa a días alternos o semanal.
- **No ve la grabadora entera** (no cabe en la copia de seguridad): ve lo que el auditor resume y la memoria del
  cerebro. Si una idea necesita la grabadora, la propuesta incluye el script para ejecutarlo en el VPS.
- **Puede equivocarse programando:** por eso todo pasa por tests, por PR y por el usuario.

## 7. Plan de construcción

| Paso | Qué | Resultado |
|---|---|---|
| **A. Auditor** | `edge_lab/audit.py` con las reglas de la §3.1; lo lanza la copia nocturna; `python -m edge_lab auditar`; avisos por Telegram | Puntos débiles y fuertes cada mañana, sin IA |
| **B. Registro de ideas** | `research/ideas.json` con las ideas ya probadas en estas semanas (para que no se repitan) y las pendientes | Memoria de la investigación |
| **C. Instrucciones del investigador** | `docs/investigador/INSTRUCCIONES.md`: el ciclo, las reglas de la §4 y qué puede y qué no puede tocar | Un investigador predecible |
| **D. Tarea programada** | Sesión diaria en la nube con este repositorio y el de copias; aviso al móvil | El ciclo en marcha |
| **E. Marcador** ✅ (16-12) | `edge_lab/scoreboard.py`, `python -m edge_lab marcador`, pestaña Investigación → Marcador y una línea 🔬 en el resumen diario. Las propuestas son las ideas con `origen: investigador`; las que se programan llevan `version` y `base`. Regla fijada antes de la primera propuesta: gana si su cuenta rinde más que la de su base en todo el periodo y en las dos mitades, con ≥ 14 días y ≥ 30 operaciones | Saber si el investigador sirve |

Orden: A → B → C → D → E. A y B son útiles por sí solos, aunque D no llegue a funcionar.

**Hecho (16-12-2026):**
- **A. Auditor:** `edge_lab/audit.py`. Lo lanza `deploy/backup.sh` cada noche antes de la copia; también
  `python -m edge_lab auditar`. Escribe `data/audit/AAAA-MM-DD.json` y `.md` (van a la copia en `audit/`) y
  `latest.json`, del que el resumen diario saca la línea 🔎 con lo más importante. Umbrales fijados en el código.
- **B. Registro de ideas:** `research/ideas.json` con 39 ideas (15 descartadas, 12 en papel, 3 probadas, 3 en
  prueba y 6 pendientes); `python -m edge_lab ideas [estado]`. Un test comprueba que es válido.

- **C. Instrucciones:** `docs/investigador/INSTRUCCIONES.md` (lo que nunca hace, preparar, leer, elegir 1-3 ideas,
  fijar la regla con un commit antes de probar, probar, proponer como versión nueva en papel, diario y PR en
  borrador). `research/investigador/datos.py` reconstruye los datos del laboratorio desde la copia.
- **D. Tarea diaria:** sesión en la nube cada día a las 05:43 UTC (después de la auditoría y la copia de las 04:20 y
  antes del resumen de las 09:00), con aviso al móvil al terminar. Trabaja en ramas `investigador/AAAA-MM-DD` y abre
  un PR en borrador; el usuario aprueba.

**Criterio para juzgar al investigador** (fijado hoy): a los 3 meses de estar en marcha, al menos una versión
propuesta por él gana en papel a la versión de la que salió, con su regla de revisión. Si no, se revisa el
diseño.
