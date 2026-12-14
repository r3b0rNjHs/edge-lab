"""Métricas de rendimiento: lo que de verdad importa es ganancias frente a pérdidas."""

from __future__ import annotations

import math


def max_drawdown(equity: list[float]) -> float:
    """Peor caída desde un máximo, como fracción negativa (p. ej. -0.12)."""
    peak = -math.inf
    worst = 0.0
    for v in equity:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v / peak - 1)
    return worst


def trade_stats(returns: list[float]) -> dict:
    """Estadísticas de una lista de rendimientos por operación (fracciones)."""
    wins = [r for r in returns if r > 0]
    losses = [r for r in returns if r < 0]
    gross_win = sum(wins)
    gross_loss = -sum(losses)
    compounded = 1.0
    for r in returns:
        compounded *= 1 + r
    return {
        "n": len(returns),
        "win_rate": len(wins) / len(returns) if returns else None,
        "avg_win": gross_win / len(wins) if wins else None,
        "avg_loss": -gross_loss / len(losses) if losses else None,
        "profit_factor": (gross_win / gross_loss) if gross_loss > 0 else (math.inf if gross_win > 0 else None),
        "expectancy": sum(returns) / len(returns) if returns else None,
        "total_return": compounded - 1,
    }
