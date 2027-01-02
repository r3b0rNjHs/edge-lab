# edge-lab

Laboratorio personal 24/7 de estrategias de trading **en papel** (OKX, datos públicos). Python 3.12 en el
VPS de yoqze (Ubuntu 24.04), PM2 + Caddy como Hanyo. Idioma del proyecto: español (código en inglés,
textos, logs y documentación en español).

## Principios

1. **Evidencia antes que dinero.** Nada pasa a dinero real sin cumplir las reglas de éxito del README, que
   están fijadas de antemano: no cambiarlas a la vista de resultados.
2. **Simulación conservadora.** Órdenes límite solo se ejecutan si el precio las atraviesa; comisiones reales;
   nunca suponer mejor ejecución que la que se tendría en vivo.
3. **Sin mirar al futuro.** Toda decisión usa solo datos disponibles en ese momento (velas cerradas).
4. **Nada de secretos en el repositorio.** `.env` está ignorado. Para dinero real: claves de API sin permiso
   de retiro.
5. **Ligero.** El VPS comparte recursos con otros servicios: un solo proceso asyncio, SQLite, < 400 MB.
6. **Tests.** `python -m pytest -q` debe pasar; deploy.sh no despliega si fallan.
7. **Microtransacciones: cada moneda es única y las salidas son dinámicas.** Antes de tocar esa familia, leer
   `docs/microtransacciones_vision.md` (acordado con el usuario el 26-12).

## Mapa

- **`docs/lo_que_vale.md`: la foto corta de lo que vale la pena** (en real, confirmado, en papel con su fecha, investigándose, pendiente de decisión del usuario y lo que ya no). Leerlo primero y **ponerlo al día en el mismo commit que cada resultado o decisión** (petición del usuario, 02-01-2027: «me da miedo perder cosas por el camino»). Lo vigila `edge_lab/staleness.py`: una sección nueva en RESULTS sin subir su «Repasado hasta: §N» hace fallar los tests; sus fechas en negrita pasadas salen en la auditoría y en el panel. **Lo que el usuario decide u opina en la conversación se apunta en su §0 en ese mismo turno**, sin esperar a un resultado (usuario, 02-01-2027: «hay decisiones y cosas que pasan que no dependerán de un commit»). `.claude/hooks/memoria.py` lo recuerda en cada mensaje, guarda cada mensaje literal en `docs/diario/AAAA-MM.md` (sin claves ni correos; se sube solo al acabar cada turno; el usuario prefiere guardarlo aunque el repositorio sea público), enseña la foto al empezar y tras compactar, guía el resumen al compactar y no deja acabar un turno con cambios sin subir.
- `edge_lab/app.py` orquesta los bucles; `strategies/` contiene la lógica de cada estrategia.
- `edge_lab/dashboard.py` define las reglas de éxito que muestra el panel. `edge_lab/lab_view.py` prepara para el panel la auditoría,
  el cerebro, el calendario, las ideas y las fechas (`web/index.html`).
- `edge_lab/brain/`: el cerebro (`docs/cerebro.md`; replanteado el 30-12 en `docs/cerebro_replanteo.md`). `features.py` es el ÚNICO código de variables para vivo,
  grabadora e historial: no calcular variables en otro sitio.
- `docs/datos.md`: **qué datos tenemos y dónde** (copia, VPS, cola, contenedor). Mirarlo antes de descargar nada y apuntar ahí lo nuevo (petición del usuario, 1-1-2027). Cada idea abierta lleva su campo `datos` (`usa` y `falta`) y las tareas del ROADMAP van en su §6 (petición del usuario, 2-1-2027).
- `research/` contiene los backtests que justifican cada estrategia (`RESULTS.md`). Antes de numerar una sección nueva,
  `python research/siguiente_seccion.py`: mira main **y** las ramas sin fusionar del investigador (el 23-12 chocaron cuatro PR).
- `research/ideas.json`: registro de TODO lo probado y pendiente (`docs/investigador.md`). Apuntar cada idea con su regla
  antes de probarla. `edge_lab/audit.py`: el auditor nocturno con reglas fijas. `edge_lab/scoreboard.py`: el marcador del investigador.
- `docs/investigador/CONTEXTO.md`: la foto que leen primero el investigador y el vigilante (qué quiere el usuario, qué sabemos, qué está decidido y cómo leer la auditoría). **Actualizarlo con cada decisión del usuario y con cada resultado importante.**
- `docs/investigador/MAPA.md`: territorios por explorar y revelaciones. El objetivo es encontrar la táctica ganadora, no
  solo pulir lo que hay: cada fracaso se apunta como revelación y abre una puerta nueva.
- `docs/mejoras_2026-12.md`: lo que dice la literatura de 2025-2026 sobre cómo mejorar (señal externa de Binance, latencia, pruebas
  múltiples, verificador) y el orden acordado.
- `docs/direccion_aparcadas.md`: qué dice la investigación sobre hacia dónde va el precio tras un sacudón (vuelve si es solo de la moneda,
  sin noticia y con poco volumen; sigue si es de todo el mercado o con noticia) y cómo gestionan los profesionales una posición en contra.
- `docs/palancas.md`: decisiones de base (exchanges, comisiones, datos, instrumentos) y sus propuestas.
- `docs/autonomia.md`: hacia dónde va todo (torneo, escalera de dinero real, IA por eventos).
  `edge_lab/genome.py` (variantes como datos; la familia «sucesos» usa `edge_lab/events.py`) y `edge_lab/tournament.py` (reglas fijas del torneo), `edge_lab/portfolio.py` (cartera de ventajas en papel), `edge_lab/watcher.py`
  (vigilante: oyente, despertador de la IA y buzón de acciones; `docs/investigador/VIGILANTE.md`).
- **El calendario y las ideas siempre al día** (petición del usuario, 25-12): al hacer una revisión o probar una idea, en el mismo commit se quita de `edge_lab/reviews.py` y del ROADMAP y se cambia su estado en `research/ideas.json`. `edge_lab/staleness.py` detecta lo desfasado: el auditor lo apunta cada noche, el panel lo enseña y el investigador lo resuelve por la mañana.
- `ROADMAP.md`: lo pendiente y las fechas de revisión. Actualizarlo en cada cambio. **Toda tarea propuesta o pedida se apunta
  en su «Tareas pendientes (lista única)» en el mismo momento**, aunque no se vaya a hacer ya: el usuario no quiere perder ninguna.
- `edge_lab/registry.py`: fecha de creación de cada estrategia y de cada cambio que afecte a sus resultados (y
  desde cuándo hay cada dato grabado). Apuntar ahí toda estrategia nueva y todo cambio. Las fechas de revisión van en
  `edge_lab/reviews.py` y en la tabla del ROADMAP.

## Agente del VPS (28-12-2026)

`deploy/agente.sh` corre cada 10 min en el VPS (instalado con `deploy/setup_agente.sh`):
- **Despliega solo** lo que llega a main si toca código del bot (`edge_lab/`, `web/`, `pyproject.toml`, `deploy/deploy.sh`,
  `deploy/ecosystem.config.cjs`), tras pasar los tests en una copia aparte, fuera de 20:45-23:10 UTC y con 2 h entre despliegues.
  Lo demás (documentación, research/, tests/) se pone al día sin reiniciar. «[manual]» en el mensaje de un commit lo deja para el usuario.
  Una dependencia nueva en pyproject.toml hace fallar la prueba previa: avisar al usuario para que despliegue a mano.
- **Cola de investigación:** rama `cola`, archivo `cola.json` = `{"trabajos": [{"id": "...", "orden": "python research/... {OUT}", "horas": N, "cpu": 200}], "parar": ["id"]}`
  («cpu» en %, de 25 a núcleos − 1; «parar» corta un trabajo en marcha, 29-12).
  Solo órdenes que empiezan por `python research/` o `bash research/`; corren con el código de main, tope de 2,5 GB, 2 núcleos (o lo que diga «cpu») y
  prioridad baja; hasta 8 a la vez mientras la CPU que piden entre todos no pase de núcleos × 100 % (31-12, antes 2 fijos; 1-1-2027, 8: cuatro grabaciones ligeras llenaban los 4 sitios; un trabajo ligero, p. ej. una grabación, pide «cpu»: 50). Memoria: «mem» en MB (por defecto 2500, hasta 8000), y entre todos nunca más que la del VPS menos 2 GB para el bot (1-1-2027). Cada trabajo reserva su «mem» (se puede bajar en cola.json con el trabajo en marcha), pero nunca menos de 1,5 × lo que usa de verdad; un trabajo nuevo solo arranca si además cabe en la memoria libre de verdad menos 1 GB (el VPS tiene 7,6 GB y otros servicios); `lectura.json` → `agente` enseña `memoria_mb` del VPS y, por trabajo, `mem_reservada`, `mem_real` y `cpu` (1-1-2027, decisión del usuario). Lo que dejan en `{OUT}` (archivos < 90 MB) se sube a edge-lab-backup, en `investigacion/<id>/`.
  Un id ya usado no se repite: para relanzar, otro id.
- Estado en `lectura.json` → `agente`. El usuario lo para con `touch ~/agente.off` (o solo el despliegue: `~/agente.nodeploy`).

## Leer la documentación del exchange (petición del usuario, 29-12-2026)

Que algo ya funcione no quiere decir que sea la mejor forma. Antes de construir o dar por bueno algo que hable con un exchange (datos, órdenes, cuenta), leer su documentación oficial buscando una forma mejor (canales, tipos de orden, descuentos, límites). Si algo solo se ve con la cuenta del usuario, pedirle que lo enseñe.

## Freno del dinero real (31-12-2026)

`.claude/hooks/sin_dinero_real.py` (hook PreToolUse en `.claude/settings.json`) para a Claude si una orden o un cambio pone un
`EDGE_*_MODE=real`, quita la cabecera de cuenta de prueba de OKX o entra al VPS por ssh. No se quita ni se sortea: si frena algo
legítimo, se le dice al usuario. Los tests y la documentación (.md) quedan fuera.

## Mando del dinero real (1-1-2027)

`edge_lab/real_control.py`: encender, pausar, parar, aportar… los bots de dinero real, por el comando del VPS (`python -m edge_lab.real`),
el panel de la web (`edge_lab/mando_web.py`, con la clave EDGE_MANDO_CLAVE) y Telegram (solo lo que baja el riesgo). El permiso de
dinero real sigue en el `.env` (freno). Guía: `docs/dinero_real_prueba.md`.
**Papel = real en las decisiones** (exigencia del usuario, 1-1-2027): todo cambio en un bot real o en su estrategia de papel tiene que
seguir pasando `tests/test_papel_igual_real.py`, y toda diferencia nueva se apunta en `docs/papel_vs_real.md`. No afirmar cómo se
comporta un bot sin haberlo leído en el código.

## Antes de descartar algo (regla del usuario, 18-12-2026)

Descartar mirando solo la estrategia de ese momento deja pasar oportunidades. Antes de dar algo por descartado (un exchange,
un mercado, una moneda, un producto, una idea), responder por escrito, donde se apunte el descarte, a estas cuatro preguntas:
1. **¿Otra estrategia?** ¿Sirve para alguna estrategia distinta de la que se estaba mirando (por ejemplo, comisiones altas
   matan las microtransacciones pero no una estrategia que busca movimientos del 2-3 %)?
2. **¿Dato o señal?** Aunque no se pueda operar ahí, ¿sus datos sirven de aviso o de suceso para otra cosa?
3. **¿Poco en euros o poco de verdad?** Pensarlo en porcentaje y a escala: lo pequeño con 100 € puede ser mucho con más
   capital o sumado a todo lo demás.
4. **¿Cambia con el tiempo?** ¿Con más volumen, otro nivel de comisiones, una licencia nueva u otra fecha?
Lo que salga de esas respuestas se apunta en la lista única del ROADMAP aunque no se haga ya.

## Antes de contar un resultado (petición del usuario, 27-12-2026)

El usuario tuvo que avisar dos veces de conclusiones que no se sostenían: un descarte por una t que bajaba de 3,36 a 3,24 (ruido) y un
«con 10 segundos sale mejor que con milisegundos» (eran dos preguntas distintas). Antes de escribir un veredicto (en RESULTS, en
ideas.json o al usuario), contestar por escrito:
1. **¿Gana, empata o pierde?** Además de «pasa / no pasa». Si la diferencia es menor que lo que varía entre fases o tramos, es un
   **empate**. Los empates van a papel (decisión del usuario, 27-12): cuesta poco y da datos reales.
2. **¿Tiene sentido común?** Si la conclusión choca con algo evidente (más información sale peor, pagar más sale mejor), sospechar
   primero de la prueba: ¿se comparan cosas iguales?, ¿la misma pregunta?, ¿los mismos días?, ¿un fallo de datos (cambio de contrato,
   precio roto)?
3. **¿Cuántos casos?** Si descansa en menos de ~30 sucesos (p. ej. los golpes), decirlo: con eso no se distingue nada del azar.
4. **¿Qué diría un escéptico?** Una frase. Si no hay respuesta, el veredicto se rebaja.
5. **¿Qué haría falta para que funcionara?** Nada se da por descartado sin apuntar la salida (las cuatro preguntas de arriba).

Con resultados del simulador, pasar antes `python research/verificar.py BASE:pkls VARIANTE:pkls` (verificador fijo, 28-12): siempre las
mismas pruebas (por tramo, por fase, sin la moneda o el día que más aportan, cuántas operaciones cambian, día a día) y un veredicto
GANA / EMPATA / PIERDE con las objeciones del escéptico. Copiar su salida en RESULTS. Si mi conclusión y la suya no coinciden, gana la
suya hasta explicar por qué.

## Proponer, no esperar

El objetivo es la rentabilidad y la autonomía: proponer las mejoras sin esperar a que el usuario las pida. Antes de
proponer el siguiente paso, revisar `docs/palancas.md` (las decisiones de base: exchanges, comisiones, datos,
instrumentos). **Un límite del contenedor de Claude no es un límite del proyecto:** Binance y Bybit están bloqueados
aquí (sus APIs), pero el VPS sí llega, y sus archivos públicos de historial se descargan desde aquí con
`research/externos.py` (comprobado el 17-12-2026). Antes de dar algo por imposible, buscar otra vía. Si
solo el VPS llega, añadir un subcomando a `research/recolectar.py` (lo ejecuta la copia de cada noche) y pedirle al
usuario que lo lance una vez si corre prisa.
