"""Calculs financiers DÉTERMINISTES (doc 3 : « ne jamais confier les calculs financiers au LLM »).

Le LLM reçoit les résultats de ces fonctions ; il ne refait aucun calcul lui-même.
Entrée : clôtures dans l'ordre chronologique (plus ancienne d'abord).
"""
from __future__ import annotations

import math
from collections.abc import Sequence


def pct_change(start: float, end: float) -> float | None:
    if start is None or end is None or start <= 0:
        return None
    return (end - start) / start * 100


def daily_returns(closes: Sequence[float]) -> list[float]:
    return [(b - a) / a for a, b in zip(closes, closes[1:]) if a > 0]


def volatility_pct(closes: Sequence[float]) -> float | None:
    """Écart-type (échantillon) des rendements journaliers, en %. None si moins de 3 clôtures."""
    returns = daily_returns(closes)
    if len(returns) < 2:
        return None
    mean = sum(returns) / len(returns)
    variance = sum((r - mean) ** 2 for r in returns) / (len(returns) - 1)
    return math.sqrt(variance) * 100


def max_drawdown_pct(closes: Sequence[float]) -> float | None:
    """Pire baisse depuis un plus haut précédent sur la période, en % (valeur ≤ 0)."""
    if len(closes) < 2:
        return None
    peak = closes[0]
    worst = 0.0
    for close in closes:
        peak = max(peak, close)
        if peak > 0:
            worst = min(worst, (close - peak) / peak)
    return worst * 100


def price_stats(closes: Sequence[float]) -> dict:
    """Synthèse d'une série de clôtures. Valeurs arrondies pour un affichage stable."""
    closes = [c for c in closes if c is not None and c > 0]
    if not closes:
        return {"bars": 0}

    def r(x, n=4):
        return None if x is None else round(x, n)

    returns = daily_returns(closes)
    best_day = max(returns, default=None)
    worst_day = min(returns, default=None)
    return {
        "bars": len(closes),
        "first_close": r(closes[0]),
        "last_close": r(closes[-1]),
        "change_pct": r(pct_change(closes[0], closes[-1]), 2),
        "highest_close": r(max(closes)),
        "lowest_close": r(min(closes)),
        "daily_volatility_pct": r(volatility_pct(closes), 2),
        "max_drawdown_pct": r(max_drawdown_pct(closes), 2),
        "best_day_pct": r(best_day * 100 if best_day is not None else None, 2),
        "worst_day_pct": r(worst_day * 100 if worst_day is not None else None, 2),
    }
