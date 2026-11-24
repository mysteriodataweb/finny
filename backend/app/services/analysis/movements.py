"""Détection DÉTERMINISTE des mouvements de marché (doc 12 §4) — jamais confiée au LLM.

Entrée : clôtures journalières dans l'ordre chronologique (plus ancienne d'abord).
Trois familles de signaux, toutes calculées sur les rendements journaliers :

1. Forte hausse / forte baisse : |variation de la dernière séance| ≥ seuil (3 % par défaut).
2. Mouvement inhabituel : la dernière variation est éloignée de la « normale » de l'actif
   (score z = (rendement − moyenne) / écart-type de la période de référence ≥ 2,5).
   Un même +2 % est banal pour Tesla mais inhabituel pour un ETF d'indice : le score z en tient compte.
3. Changement de volatilité : volatilité des 5 dernières séances comparée à celle de la période
   de référence (rapport ≥ 1,8 → hausse ; ≤ 0,5 → accalmie).

La période de référence EXCLUT les séances analysées (pas de comparaison d'une valeur avec elle-même).
Les seuils sont des conventions documentées (docs/JOURNAL.md, Phase 5c), pas des vérités de marché.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import Enum

from .indicators import daily_returns


class SignalKind(str, Enum):
    LARGE_GAIN = "large_gain"
    LARGE_LOSS = "large_loss"
    UNUSUAL_MOVE = "unusual_move"
    VOLATILITY_SPIKE = "volatility_spike"
    VOLATILITY_DROP = "volatility_drop"


@dataclass(frozen=True)
class Thresholds:
    move_pct: float = 3.0          # forte variation sur une séance, en %
    zscore: float = 2.5            # mouvement inhabituel
    vol_spike_ratio: float = 1.8   # volatilité récente / référence
    vol_drop_ratio: float = 0.5
    recent_window: int = 5         # séances pour la volatilité récente
    min_reference: int = 20        # rendements minimum pour une référence statistique fiable


DEFAULT_THRESHOLDS = Thresholds()


@dataclass
class Signal:
    kind: SignalKind
    severity: str  # "medium" | "high"
    message: str


@dataclass
class MovementAnalysis:
    bars: int
    last_change_pct: float | None = None
    zscore: float | None = None
    recent_volatility_pct: float | None = None
    reference_volatility_pct: float | None = None
    volatility_ratio: float | None = None
    signals: list[Signal] = field(default_factory=list)
    note: str | None = None


def _std(values: Sequence[float]) -> float | None:
    """Écart-type d'échantillon ; None si moins de 2 valeurs."""
    if len(values) < 2:
        return None
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


def _n(x: float, digits: int = 2, sign: bool = False) -> str:
    """Nombre au format français (virgule décimale) pour les messages affichés."""
    return f"{x:{'+' if sign else ''}.{digits}f}".replace(".", ",")


def analyze_movements(closes: Sequence[float], t: Thresholds = DEFAULT_THRESHOLDS) -> MovementAnalysis:
    closes = [c for c in closes if c is not None and c > 0]
    out = MovementAnalysis(bars=len(closes))
    returns = daily_returns(closes)
    if not returns:
        out.note = "Historique insuffisant (moins de 2 clôtures)."
        return out

    last = returns[-1]
    out.last_change_pct = round(last * 100, 2)
    signals: list[Signal] = []

    # 1. Forte variation sur la dernière séance
    if abs(last * 100) >= t.move_pct:
        high = abs(last * 100) >= 2 * t.move_pct
        kind = SignalKind.LARGE_GAIN if last > 0 else SignalKind.LARGE_LOSS
        word = "Forte hausse" if last > 0 else "Forte baisse"
        signals.append(Signal(kind, "high" if high else "medium",
                              f"{word} sur la dernière séance : {_n(last * 100, sign=True)} % (seuil ±{_n(t.move_pct, 1)} %)."))

    # 2. Mouvement inhabituel (référence = rendements AVANT la dernière séance)
    reference = returns[:-1]
    ref_std = _std(reference)
    if len(reference) >= t.min_reference and ref_std and ref_std > 0:
        mean = sum(reference) / len(reference)
        z = (last - mean) / ref_std
        out.zscore = round(z, 2)
        if abs(z) >= t.zscore:
            signals.append(Signal(
                SignalKind.UNUSUAL_MOVE, "high" if abs(z) >= 4 else "medium",
                f"Variation inhabituelle pour cet actif : {_n(abs(z), 1)} écarts-types de sa moyenne "
                f"sur {len(reference)} séances (dispersion habituelle ±{_n(ref_std * 100)} %/jour)."))
    else:
        out.note = f"Référence statistique insuffisante ({len(reference)} rendements, minimum {t.min_reference})."

    # 3. Changement de volatilité (référence = rendements AVANT la fenêtre récente)
    recent = returns[-t.recent_window:]
    base = returns[:-t.recent_window]
    recent_std, base_std = _std(recent), _std(base)
    if len(recent) == t.recent_window and len(base) >= t.min_reference and recent_std is not None and base_std:
        ratio = recent_std / base_std
        out.recent_volatility_pct = round(recent_std * 100, 2)
        out.reference_volatility_pct = round(base_std * 100, 2)
        out.volatility_ratio = round(ratio, 2)
        if ratio >= t.vol_spike_ratio:
            signals.append(Signal(
                SignalKind.VOLATILITY_SPIKE, "high" if ratio >= 2 * t.vol_spike_ratio else "medium",
                f"Volatilité en hausse : {_n(recent_std * 100)} %/jour sur {t.recent_window} séances, "
                f"contre {_n(base_std * 100)} % auparavant (×{_n(ratio, 1)})."))
        elif ratio <= t.vol_drop_ratio:
            signals.append(Signal(
                SignalKind.VOLATILITY_DROP, "medium",
                f"Volatilité en baisse : {_n(recent_std * 100)} %/jour sur {t.recent_window} séances, "
                f"contre {_n(base_std * 100)} % auparavant (×{_n(ratio, 1)})."))

    out.signals = signals
    return out
