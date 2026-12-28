# Ciclo de vida: estrategias, ideas, cerebro y datos (28-12-2026)

Petición del usuario (28-12): «si están paradas, ¿para qué queremos que se regeneren? Lo útil es sencillamente los datos que obtuvimos
por su papel», y que no quede código muerto ni ruido que dé problemas. Este documento fija qué pasa con cada cosa al terminar.

## Estrategias

```
idea (ideas.json, regla fijada) → en papel (registry + reviews) → revisión (fecha fija) → aprobada → dinero real
                                                                                    ↘ descartada → ARCHIVADA
                         parada por su freno, sin revisión pendiente ─────────────────────────→ ARCHIVADA
```

**Archivar** una estrategia:
1. Su foto final va a `research/archivo/<nombre>.json`: resumen (capital, rentabilidad, caída máxima, operaciones, % ganadoras, días),
   todas sus operaciones cerradas, su curva de capital diaria, su regla y por qué se archivó (con la sección de RESULTS).
2. Sale del bot: no se crea en `app.py`, no recibe datos, no está en el panel activo, ni en el director ni en compare.
3. En la web, pestaña «Archivo»: lee solo esos archivos, sin cálculo.
4. Su historial en `data/ledger.sqlite` no se borra (es la prueba).
5. Su código se borra si ninguna versión posterior hereda de él; si alguna hereda, se queda (es la base de otra).
6. `registry.py` apunta la fecha del archivo.

**Ya hecho (28-12):** mientras no se archivan, las paradas sin nada abierto no se recalculan en el panel ni recorren monedas.

**Hecho el 28-12 (sí del usuario):** archivadas las paradas por su freno sin revisión pendiente. Para archivar otra: `edge_lab.archive.export(copia_del_registro, nombre, motivo)` + `write`, sacarla de app/director/web/reviews y apuntarlo en registry.

| Estrategia | Parada desde | ¿Su código lo usa otra? |
|---|---|---|
| market_maker (v1) | hace 14 días | no (solo su clase MMOrder, que se queda): se borra la estrategia |
| market_maker_v3 | 23-12 («no se reabre a mano») | no: se borra |
| market_maker_v5, v6, v7, v8, v9 | 18-12 a 23-12 | no: se borran |
| market_maker_v10 | 23-12 | sí (v11-v21, gemelos): se queda |
| market_maker_v11 | 20-12 | no: se borra |
| market_maker_adapt | 16-12 (pausada en JELLYJELLY, sin operar) | no: se borra |

Esperan a su revisión (no se archivan todavía): v2 (13-01), v10_xp (17-01), v10_kr y v10_spot (18-01), s005 (17-02).

## Ideas

Estados de `research/ideas.json`: pendiente → probando → probada / papel / descartada (y reabierta). En la web:
- **Por hacer:** pendientes con dueño (Claude, investigador, usuario) y sin datos que esperar.
- **Esperando datos hasta <fecha>:** las que no se pueden mirar antes (la fecha sale de su «siguiente»).
- **Cerradas:** descartadas y probadas, plegadas (son la memoria de lo que no funciona, no tareas).
Una fecha pasada sale en rojo; `staleness.py` ya la detecta, el auditor la apunta y el investigador la resuelve.

## Cerebro

Cada modelo y cada medidor con fecha de creación, fecha de revisión y estado (en uso, a la sombra, archivado). Un modelo sustituido se
archiva como una estrategia (sus métricas finales a `research/archivo/`), y su archivo de modelo sale del repositorio.

## Datos

Política fijada el 28-12 (A4):
- **Grabadora** (`data/market/AAAA-MM-DD.sqlite`, con el libro de 5 niveles): en el VPS, los últimos 120 días (`EDGE_RETENTION_DAYS`);
  si quedan menos de 5 GB libres, el bot borra los días más viejos (nunca los últimos 30). **Cada día cerrado se copia solo** a
  edge-lab-backup (`externos/grabadora/`, xz, ~55-75 MB/día; en trozos de 90 MB si pasa) desde la 01:00 UTC (`deploy/agente.sh`,
  `grabadora_step`). Antes del 27-12, la copia era a mano (21 a 26-12 copiados).
- **Grabadora Binance-OKX** (`data/leadlag/`): 45 días en el VPS (`leadlag.KEEP_DAYS`); no se copia (se puede volver a grabar).
- **Historial para simular** (junio-diciembre): en el VPS, `~/agente/datos/historia/<tramo>/`, solo lo compacto que usa el simulador
  (~3,5-7,5 GB por tramo); las velas descargadas se borran al terminar de montarlo (`research/mm_replay/montar.sh`). No se copia:
  se vuelve a montar desde los archivos públicos de OKX.
- **Vigilancia:** `lectura.json → agente.disco_gb` da el disco libre y lo que ocupa cada cosa.
- **Riesgo apuntado:** a ~65 MB/día, la copia de la grabadora suma ~2 GB al mes en GitHub; pasados ~5 GB GitHub pide reducir el
  repositorio. Antes de llegar (hacia marzo), decidir: guardar solo los últimos N meses en la copia, o mover lo viejo a otro sitio.

## Revisión diaria (que nada se quede sin mirar)

- 04:20 UTC: el auditor (reglas fijas) y la detección de desfases.
- Mañana: el investigador revisa la auditoría entera (`research/auditoria_revisada.json`) y lo desfasado.
- Lo que revisa se ve en la web esa misma mañana: sus PR que solo tocan sus archivos se fusionan solos con los tests en verde
  (`.github/workflows/investigador-automerge.yml`, hecho el 28-12). Lo demás sigue esperando el sí del usuario.
- 12:00 UTC: si la auditoría del día sigue sin revisar en main, el agente del VPS avisa por Telegram (`deploy/agente.sh`, `audit_check`).
