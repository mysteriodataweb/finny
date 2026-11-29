"""Routes Finny Guard : règles, évaluation Python, puis enregistrement sur Solana Devnet après confirmation."""
from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.routes.chat import IpRateLimiter, _client_ip
from app.db.models import ChainState, GuardDecision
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


# --------------------------------------------------------------------------- Solana Devnet
# `solders` est une extension compilée : importée seulement ici, pour que Finny démarre même si elle est bloquée.
Db = Annotated[Session, Depends(get_db)]


class SubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")  # ni « approved », ni « status »

    request_id: UUID  # un identifiant par clic : un renvoi ne crée pas de seconde transaction
    allocations: Any
    rationale: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    confirmed: Literal[True]  # accord explicite de l'utilisateur


class ChainStatusOut(BaseModel):
    configured: bool
    ready: bool
    message: str
    program_id: str | None = None
    program_url: str | None = None
    authority: str | None = None
    policy_url: str | None = None
    max_asset_bps: int | None = None
    policy_version: int | None = None


class RecordedOut(BaseModel):
    id: int
    created_at: datetime
    allocations: list[dict]
    rationale: str | None
    python_status: Literal["APPROVED", "REJECTED"]
    python_reasons: list[ReasonOut]
    state: ChainState
    chain_status: Literal["APPROVED", "REJECTED"] | None
    chain_reasons: list[str] | None
    chain_max_asset_bps: int | None
    policy_version: int | None
    decision_hash: str | None
    chain_time: datetime | None
    signature: str | None
    transaction_url: str | None
    decision_url: str | None
    error: str | None


def _recorded(row: GuardDecision) -> RecordedOut:
    from app.services.solana.client import explorer_address, explorer_tx

    computed = {"signature", "transaction_url", "decision_url"}
    data = {name: getattr(row, name) for name in RecordedOut.model_fields if name not in computed}
    # Signature montrée uniquement si la transaction est confirmée : une signature calculée n'est pas une preuve.
    confirmed = row.state is ChainState.CONFIRMED
    return RecordedOut(
        **data,
        signature=row.signature if confirmed else None,
        transaction_url=explorer_tx(row.signature) if confirmed and row.signature else None,
        decision_url=explorer_address(row.decision_address) if confirmed and row.decision_address else None,
    )


def _client(request: Request):
    client = getattr(request.app.state, "solana", None)
    if client is None:
        raise HTTPException(503, detail="Solana n'est pas configuré (SOLANA_AUTHORITY_KEYPAIR).")
    return client


@router.get("/chain", response_model=ChainStatusOut)
async def chain_status(request: Request):
    client = getattr(request.app.state, "solana", None)
    if client is None:
        return ChainStatusOut(configured=False, ready=False, message="Solana n'est pas configuré sur ce serveur.")
    from app.services.solana.client import SolanaError, explorer_address

    out = ChainStatusOut(configured=True, ready=False, message="", program_id=client.program_id,
                         program_url=explorer_address(client.program_id), authority=client.authority)
    try:
        await client.check_devnet()
        if not await client.program_deployed():
            out.message = "Le programme risk_guard n'est pas déployé sur Devnet."
            return out
        policy = await client.policy()
    except (SolanaError, ValueError) as exc:
        out.message = str(exc)
        return out
    if policy is None:
        out.message = "La politique de risque n'est pas encore créée sur Devnet."
        return out
    out.ready, out.message = True, "Prêt sur Solana Devnet."
    out.policy_url = explorer_address(client.policy_address)
    out.max_asset_bps, out.policy_version = policy.max_asset_bps, policy.version
    return out


@router.post("/decisions", response_model=RecordedOut)
async def submit(body: SubmitRequest, request: Request, db: Db):
    client = _client(request)
    from app.services.guard import decisions

    request_id = str(body.request_id)
    if existing := decisions.find_request(db, request_id):
        return _recorded(existing)
    try:
        preliminary = decisions.check_submittable(body.allocations)
    except decisions.NotSubmittable as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    limiter: IpRateLimiter = request.app.state.guard_limiter
    limiter.check(_client_ip(request))
    return _recorded(await decisions.record(db, client, request_id, body.allocations, body.rationale, preliminary))


@router.get("/decisions", response_model=list[RecordedOut])
def list_decisions(db: Db, limit: Annotated[int, Query(ge=1, le=50)] = 10):
    from app.services.guard import decisions

    return [_recorded(row) for row in decisions.recent(db, limit)]


@router.post("/decisions/{decision_id}/refresh", response_model=RecordedOut)
async def refresh(decision_id: Annotated[int, Path(ge=1)], request: Request, db: Db):
    client = _client(request)
    from app.services.guard import decisions
    from app.services.solana.client import SolanaError

    row = db.get(GuardDecision, decision_id)
    if row is None:
        raise HTTPException(404, detail="Décision introuvable.")
    try:
        return _recorded(await decisions.refresh(db, client, row))
    except SolanaError as exc:
        raise HTTPException(502, detail=str(exc)) from exc
