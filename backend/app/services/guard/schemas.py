"""Modèles de la future fonction `propose_allocation` (agent Groq).

Une proposition ne contient AUCUN champ de décision (status, approved…) et tout champ inconnu est refusé :
l'IA ne peut donc pas transmettre sa propre approbation. Ces modèles vérifient la FORME ;
les règles de risque restent dans risk_engine.evaluate, seul à décider.
"""
from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.services.guard.risk_engine import MAX_LINES, RiskDecision, evaluate


class AllocationLine(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    asset: Annotated[str, StringConstraints(strict=True, max_length=32)]
    # Pas de borne ici : une valeur négative ou trop grande doit produire un REJECTED expliqué par le moteur.
    bps: Annotated[int, Field(strict=True)]


class AllocationProposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    allocations: Annotated[tuple[AllocationLine, ...], Field(max_length=MAX_LINES)]
    rationale: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=500)]


def evaluate_proposal(proposal: AllocationProposal) -> RiskDecision:
    """Le moteur reçoit uniquement les allocations, jamais la justification de l'IA."""
    return evaluate([line.model_dump() for line in proposal.allocations])
