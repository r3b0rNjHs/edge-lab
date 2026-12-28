"""Inventario del cerebro (28-12-2026, docs/ciclo_de_vida.md): cada pieza con su estado, desde cuándo y cuándo se revisa.

Estados: «en uso» (decide algo, aunque sea en papel), «a la sombra» (opina sin decidir), «grabando» (solo junta datos) y
«archivado» (sustituido: sus métricas finales van a research/archivo/ y su archivo de modelo sale del repositorio).
Al cambiar una pieza: actualizar aquí la fila, la fecha de revisión en edge_lab/reviews.py y la idea en research/ideas.json.
"""

from __future__ import annotations

from datetime import date

PIECES: list[dict] = [
    {"pieza": "Aviso de desplomes", "estado": "en uso",
     "que": "Dos modelos LightGBM (bajada y subida) que puntúan el peligro de desplome en los próximos segundos; deciden la puerta de la v18, "
            "la v20 y la v21 (en papel)", "desde": "2026-12-27", "revision": "2027-01-28",
     "donde": "edge_lab/brain/models/desplome_*.txt · RESULTS §149-§151 · idea mm-desplomes-datos-nuevos (reentrenar a finales de enero)"},
    {"pieza": "VPIN rápido (flujo tóxico)", "estado": "en uso",
     "que": "Medidor del desequilibrio del flujo por paquetes de volumen; decide la puerta de la v19 y la v20 (en papel)",
     "desde": "2026-12-28", "revision": "2027-01-28", "donde": "edge_lab/strategies/market_maker_v2.py (V19) · RESULTS §150"},
    {"pieza": "Cerebro a la sombra", "estado": "a la sombra",
     "que": "Modelos de entrada que dicen «yo no habría entrado» en cada oportunidad, sin decidir; cada noche se mide si acertaron",
     "desde": "2026-12-16", "revision": "2027-01-14", "donde": "edge_lab/brain/shadow.py · docs/cerebro.md §12 (fase 3) · idea brain-shadow"},
    {"pieza": "Modelo de entrada con libro (fase 2)", "estado": "a la sombra",
     "que": "Meta-etiquetado de las entradas con libro de órdenes, flujo y liquidaciones de la grabadora",
     "desde": "2026-12-16", "revision": "2027-01-06", "donde": "research/brain_build.py · research/brain_train.py · idea brain-book"},
    {"pieza": "Memoria de oportunidades", "estado": "grabando",
     "que": "Cada minuto en las monedas del escáner y en cada entrada real: libro, flujo, velas y el resultado después",
     "desde": "2026-12-16", "revision": None, "donde": "edge_lab/brain/memory.py · data/brain/memory.sqlite"},
    {"pieza": "Variables (features.py)", "estado": "en uso",
     "que": "El ÚNICO código de variables para vivo, grabadora e historial (todas las piezas de arriba las calculan aquí)",
     "desde": "2026-12-16", "revision": None, "donde": "edge_lab/brain/features.py"},
]


def rows(today: date) -> list[dict]:
    out = []
    for p in PIECES:
        r = dict(p)
        r["dias"] = (date.fromisoformat(p["revision"]) - today).days if p.get("revision") else None
        out.append(r)
    return out
