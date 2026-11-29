"""Routes Finny Guard : règles en vigueur et évaluation d'une allocation (ni base, ni IA, ni exécution)."""
from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from app.services.guard import risk_engine

router = APIRouter(prefix="/api/guard", tags=["guard"])


class EvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # « approved » ou « status » dans la requête : refusé

    # Contenu libre : c'est le moteur qui valide et explique chaque erreur (REJECTED plutôt qu'un 422 opaque).
    allocations: Any


class ReasonOut(BaseModel):
    code: risk_engine.ReasonCode
    asset: str | None
    message: str


class LineOut(BaseModel):
    asset: str
    bps: int
    limit_bps: int | None


class DetailsOut(BaseModel):
    total_bps: int | None
    required_total_bps: int
    max_asset_bps_seen: int
    max_asset_bps: int
    lines: list[LineOut]


class DecisionOut(BaseModel):
    status: Literal["APPROVED", "REJECTED"]
    reasons: list[ReasonOut]
    details: DetailsOut


@router.get("/policy")
def policy() -> dict:
    return {"assets": list(risk_engine.ALLOWED_ASSETS), "cash_asset": risk_engine.CASH,
            "total_bps": risk_engine.TOTAL_BPS, "max_asset_bps": risk_engine.MAX_ASSET_BPS,
            "initial_capital_usd": risk_engine.INITIAL_CAPITAL_USD}


@router.post("/evaluate", response_model=DecisionOut)
def evaluate(body: EvaluateRequest):
    return risk_engine.evaluate(body.allocations).as_dict()
