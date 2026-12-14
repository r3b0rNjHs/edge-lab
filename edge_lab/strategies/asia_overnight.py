"""Deriva nocturna de Asia: comprado de cierre a apertura en el KOSPI (Corea) y el Nifty 50 (India).

Base: escáner universal, ronda 2 (research/scanner, RESULTS §21). Con 20-30 años de datos y validación en el
40 % final, pasaron la corrección por pruebas múltiples sobre 867 pares: KOSPI Sharpe 1,22 en validación
(mantener: 0,46), Nifty 1,80 (0,68); positivos en los tres subperiodos y aguantan triplicar costes.

Es una estrategia aparte de la deriva internacional para no reiniciar la prueba de esta. Misma mecánica: una
mitad del capital por mercado, compra al cierre oficial y venta a la apertura siguiente.
Coste de ida y vuelta: 0,02 % (futuros mini KOSPI 200 y GIFT Nifty, menos líquidos que los europeos).

Limitaciones declaradas: se opera al precio del índice (KOSPI compuesto, no KOSPI 200). El Sharpe de diseño del
Nifty (2,2) es sospechosamente alto: posibles aperturas imprecisas en Yahoo. Es lo que esta prueba ha de aclarar.
"""

from __future__ import annotations

from .world_overnight import WorldOvernightStrategy


class AsiaOvernightStrategy(WorldOvernightStrategy):
    NAME = "asia_overnight"
    MARKETS = {
        "^KS11": ("KOSPI", "mini KOSPI 200", "Asia/Seoul", (9, 0), (15, 30)),
        "^NSEI": ("Nifty 50", "GIFT Nifty", "Asia/Kolkata", (9, 15), (15, 30)),
    }
    COST = 0.0002
    MIN_NIGHTS = 60
    MAX_DD = -0.30
    EMOJI = "🌏"
    TITLE = "🌏 Deriva nocturna de Asia"
    SUBTITLE = "Comprado de cierre a apertura en KOSPI (Corea) y Nifty 50 (India)"
    DD_LABEL = "Peor caída mejor que −30 % (histórica: −21 % a −27 %)"
