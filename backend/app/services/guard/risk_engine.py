"""Risk Engine de Finny Guard — fonctions PURES et déterministes (ni base, ni réseau, ni IA).

L'IA propose une allocation ; SEUL ce module décide APPROVED ou REJECTED.

Règles (en points de base, entiers uniquement : 10 000 bps = 100 %) :
- actifs autorisés : BTC, ETH, SP500_ETF, CASH (casse exacte), chacun au plus une fois ;
- chaque allocation est un entier >= 0 (ni bool, ni float, ni texte : aucune conversion) ;
- au plus 3 000 bps par actif, CASH exempté ;
- total exactement égal à 10 000 bps, CASH compris.

L'entrée est une LISTE de lignes : un dictionnaire effacerait les actifs dupliqués sans prévenir.
Toute entrée invalide donne REJECTED avec toutes les raisons trouvées, sans exception levée.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any

TOTAL_BPS = 10_000
MAX_ASSET_BPS = 3_000
INITIAL_CAPITAL_USD = 1_000
CASH = "CASH"
ALLOWED_ASSETS = ("BTC", "ETH", "SP500_ETF", CASH)
MAX_LINES = 20  # borne de sécurité : au-delà, l'entrée est refusée sans être parcourue


class Status(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ReasonCode(str, Enum):
    """Codes stables (repris plus tard par le programme Solana) : ne pas renommer."""

    EMPTY_ALLOCATION = "EMPTY_ALLOCATION"
    TOO_MANY_LINES = "TOO_MANY_LINES"
    INVALID_LINE = "INVALID_LINE"
    UNKNOWN_ASSET = "UNKNOWN_ASSET"
    DUPLICATE_ASSET = "DUPLICATE_ASSET"
    INVALID_BPS = "INVALID_BPS"
    NEGATIVE_BPS = "NEGATIVE_BPS"
    ASSET_LIMIT_EXCEEDED = "ASSET_LIMIT_EXCEEDED"
    TOTAL_MISMATCH = "TOTAL_MISMATCH"


@dataclass(frozen=True)
class Reason:
    code: ReasonCode
    message: str
    asset: str | None = None


@dataclass(frozen=True)
class LineCheck:
    asset: str
    bps: int
    limit_bps: int | None  # None : exempté de limite (CASH)


@dataclass(frozen=True)
class RiskDecision:
    status: Status
    reasons: tuple[Reason, ...]
    lines: tuple[LineCheck, ...]  # lignes bien formées uniquement
    total_bps: int | None         # None si au moins une ligne est illisible (total inconnu)
    max_asset_bps_seen: int       # plus forte allocation hors CASH, parmi les lignes bien formées

    @property
    def approved(self) -> bool:
        return self.status is Status.APPROVED

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "reasons": [{"code": r.code.value, "asset": r.asset, "message": r.message} for r in self.reasons],
            "details": {
                "total_bps": self.total_bps,
                "required_total_bps": TOTAL_BPS,
                "max_asset_bps_seen": self.max_asset_bps_seen,
                "max_asset_bps": MAX_ASSET_BPS,
                "lines": [{"asset": x.asset, "bps": x.bps, "limit_bps": x.limit_bps} for x in self.lines],
            },
        }


def _reject(code: ReasonCode, message: str) -> RiskDecision:
    return RiskDecision(Status.REJECTED, (Reason(code, message),), (), None, 0)


def evaluate(allocations: Any) -> RiskDecision:
    """Évalue une liste de lignes {"asset": str, "bps": int}."""
    if not isinstance(allocations, (list, tuple)):
        return _reject(ReasonCode.INVALID_LINE, "L'allocation doit être une liste de lignes {asset, bps}.")
    if not allocations:
        return _reject(ReasonCode.EMPTY_ALLOCATION, "L'allocation est vide.")
    if len(allocations) > MAX_LINES:
        return _reject(ReasonCode.TOO_MANY_LINES, f"Au plus {MAX_LINES} lignes.")

    reasons: list[Reason] = []
    lines: list[LineCheck] = []
    seen: set[str] = set()
    total, max_seen = 0, 0
    total_known = True

    for index, raw in enumerate(allocations, start=1):
        if not isinstance(raw, Mapping) or set(raw) != {"asset", "bps"} or type(raw["asset"]) is not str:
            reasons.append(Reason(ReasonCode.INVALID_LINE,
                                  f"Ligne {index} : attendu exactement asset (texte) et bps (entier)."))
            total_known = False
            continue
        asset, bps = raw["asset"], raw["bps"]
        # ASCII : un caractère Unicode invalide (surrogate) ferait échouer l'encodage de la réponse JSON.
        label = asset[:32].encode("ascii", "backslashreplace").decode("ascii")
        if asset not in ALLOWED_ASSETS:
            reasons.append(Reason(ReasonCode.UNKNOWN_ASSET, f"Actif inconnu : {label!r}.", label))
        if asset in seen:
            reasons.append(Reason(ReasonCode.DUPLICATE_ASSET, f"{label} apparaît plusieurs fois.", label))
        seen.add(asset)

        # type() et non isinstance() : True est un int en Python. Au-delà de 64 bits : jamais une allocation.
        if type(bps) is not int or bps.bit_length() > 63:
            reasons.append(Reason(ReasonCode.INVALID_BPS, f"{label} : bps doit être un entier raisonnable.", label))
            total_known = False
            continue

        limit = None if asset == CASH else MAX_ASSET_BPS
        lines.append(LineCheck(label, bps, limit))
        total += bps
        if bps < 0:
            reasons.append(Reason(ReasonCode.NEGATIVE_BPS, f"{label} : {bps} bps est négatif.", label))
        if limit is not None:
            max_seen = max(max_seen, bps)
            if bps > limit:
                reasons.append(Reason(ReasonCode.ASSET_LIMIT_EXCEEDED,
                                      f"{label} : {bps} bps dépasse la limite de {limit} bps.", label))

    if total_known and total != TOTAL_BPS:
        reasons.append(Reason(ReasonCode.TOTAL_MISMATCH, f"Total de {total} bps au lieu de {TOTAL_BPS}."))

    return RiskDecision(
        status=Status.REJECTED if reasons else Status.APPROVED,
        reasons=tuple(reasons),
        lines=tuple(lines),
        total_bps=total if total_known else None,
        max_asset_bps_seen=max_seen,
    )
