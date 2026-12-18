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

## Mapa

- `edge_lab/app.py` orquesta los bucles; `strategies/` contiene la lógica de cada estrategia.
- `edge_lab/dashboard.py` define las reglas de éxito que muestra el panel. `edge_lab/lab_view.py` prepara para el panel la auditoría,
  el cerebro, el calendario, las ideas y las fechas (`web/index.html`).
- `edge_lab/brain/`: el cerebro (`docs/cerebro.md`). `features.py` es el ÚNICO código de variables para vivo,
  grabadora e historial: no calcular variables en otro sitio.
- `research/` contiene los backtests que justifican cada estrategia (`RESULTS.md`).
- `research/ideas.json`: registro de TODO lo probado y pendiente (`docs/investigador.md`). Apuntar cada idea con su regla
  antes de probarla. `edge_lab/audit.py`: el auditor nocturno con reglas fijas. `edge_lab/scoreboard.py`: el marcador del investigador.
- `docs/investigador/MAPA.md`: territorios por explorar y revelaciones. El objetivo es encontrar la táctica ganadora, no
  solo pulir lo que hay: cada fracaso se apunta como revelación y abre una puerta nueva.
- `docs/palancas.md`: decisiones de base (exchanges, comisiones, datos, instrumentos) y sus propuestas.
- `docs/autonomia.md`: hacia dónde va todo (torneo, escalera de dinero real, IA por eventos).
  `edge_lab/genome.py` (variantes como datos; la familia «sucesos» usa `edge_lab/events.py`) y `edge_lab/tournament.py` (reglas fijas del torneo), `edge_lab/portfolio.py` (cartera de ventajas en papel), `edge_lab/watcher.py`
  (vigilante: oyente, despertador de la IA y buzón de acciones; `docs/investigador/VIGILANTE.md`).
- `ROADMAP.md`: lo pendiente y las fechas de revisión. Actualizarlo en cada cambio. **Toda tarea propuesta o pedida se apunta
  en su «Tareas pendientes (lista única)» en el mismo momento**, aunque no se vaya a hacer ya: el usuario no quiere perder ninguna.
- `edge_lab/registry.py`: fecha de creación de cada estrategia y de cada cambio que afecte a sus resultados (y
  desde cuándo hay cada dato grabado). Apuntar ahí toda estrategia nueva y todo cambio. Las fechas de revisión van en
  `edge_lab/reviews.py` y en la tabla del ROADMAP.

## Proponer, no esperar

El objetivo es la rentabilidad y la autonomía: proponer las mejoras sin esperar a que el usuario las pida. Antes de
proponer el siguiente paso, revisar `docs/palancas.md` (las decisiones de base: exchanges, comisiones, datos,
instrumentos). **Un límite del contenedor de Claude no es un límite del proyecto:** Binance y Bybit están bloqueados
aquí (sus APIs), pero el VPS sí llega, y sus archivos públicos de historial se descargan desde aquí con
`research/externos.py` (comprobado el 17-12-2026). Antes de dar algo por imposible, buscar otra vía. Si
solo el VPS llega, añadir un subcomando a `research/recolectar.py` (lo ejecuta la copia de cada noche) y pedirle al
usuario que lo lance una vez si corre prisa.
