"""Orden de las microtransacciones en papel (MMOrder), con su modelo de cola.

La v1 (MarketMakerStrategy, 14-12-2026: cotizar a la vez el mejor bid y el mejor ask en ADA, WLD y PI) se archivó el
28-12-2026 tras saltar su freno el 14-12: su foto final está en research/archivo/market_maker.json y su código en el
historial de git (commit anterior a la retirada). Lo que queda aquí es lo que heredan la v2 y siguientes.

Modelo de cola (conservador): al poner la orden nos colocamos al FINAL de la cola de ese precio; solo nos ejecutan si una
operación imprime a un precio PEOR que el nuestro, o si se negocia a nuestro precio, del lado contrario, más volumen que
toda la cola que teníamos delante más nuestro tamaño. Las cancelaciones de otros no nos adelantan.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class MMOrder:
    side: str  # buy | sell
    px: float
    qty: float  # en moneda
    placed_ts: float
    queue: float  # contratos por delante al colocarla
    traded: float = 0.0  # contratos negociados a nuestro precio desde entonces
