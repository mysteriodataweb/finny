"""Enregistrement d'une décision : ligne en base AVANT l'envoi, transaction Solana, puis résultat relu sur la chaîne.

Le statut Python (préliminaire) et le statut on-chain sont deux champs distincts, jamais recopiés l'un dans l'autre.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import ChainState, GuardDecision
from app.services.guard.risk_engine import ReasonCode, RiskDecision, evaluate
from app.services.solana.client import SolanaClient, SolanaError, SolanaUnknown
from app.services.solana.risk_guard import DecisionAccount

# Rejets que l'on ne peut pas coder pour le programme (actif sans code, valeur non entière…) ou trop longs à envoyer.
NOT_ENCODABLE = {ReasonCode.INVALID_LINE, ReasonCode.INVALID_BPS, ReasonCode.UNKNOWN_ASSET,
                 ReasonCode.EMPTY_ALLOCATION, ReasonCode.TOO_MANY_LINES}
SIGNING_GRACE_S = 120


class NotSubmittable(ValueError):
    pass


def check_submittable(allocations: Any) -> RiskDecision:
    """Une allocation REJECTED reste envoyable : le programme doit pouvoir enregistrer le refus."""
    decision = evaluate(allocations)
    blocking = [r.message for r in decision.reasons if r.code in NOT_ENCODABLE]
    if blocking:
        raise NotSubmittable("Allocation impossible à envoyer sur Solana : " + " ".join(blocking[:3]))
    return decision


def lines_of(row: GuardDecision) -> list[tuple[str, int]]:
    return [(line["asset"], line["bps"]) for line in row.allocations]


def find_request(db: Session, request_id: str) -> GuardDecision | None:
    return db.scalar(select(GuardDecision).where(GuardDecision.request_id == request_id))


def recent(db: Session, limit: int) -> list[GuardDecision]:
    return list(db.scalars(select(GuardDecision).order_by(GuardDecision.id.desc()).limit(limit)))


def _apply_chain(row: GuardDecision, found: DecisionAccount) -> None:
    row.state = ChainState.CONFIRMED
    row.chain_status = found.status
    row.chain_reasons = list(found.reasons)
    row.chain_max_asset_bps = found.max_asset_bps
    row.policy_version = found.policy_version
    row.decision_hash = found.decision_hash
    row.chain_time = datetime.fromtimestamp(found.timestamp, timezone.utc)
    row.error = None


def _fail(row: GuardDecision, message: str) -> None:
    row.state = ChainState.FAILED
    row.error = message[:300]


async def record(db: Session, client: SolanaClient, request_id: str, allocations: list[dict], rationale: str | None,
                 preliminary: RiskDecision) -> GuardDecision:
    row = GuardDecision(
        request_id=request_id, allocations=allocations, rationale=rationale,
        python_status=preliminary.status.value, python_reasons=preliminary.as_dict()["reasons"],
        state=ChainState.PENDING, program_id=client.program_id, policy_address=client.policy_address,
        nonce=str(secrets.randbits(64)),
    )
    lines = lines_of(row)
    db.add(row)
    try:
        db.commit()  # avant tout envoi : deux requêtes identiques ne peuvent pas payer deux transactions
    except IntegrityError:
        db.rollback()
        existing = find_request(db, request_id)
        if existing is None:
            raise
        return existing

    try:
        prepared = await client.prepare_decision(int(row.nonce), lines)
    except SolanaError as exc:  # même SolanaUnknown : rien n'a encore été envoyé
        _fail(row, str(exc))
        db.commit()
        return row
    row.signature = prepared.signature
    row.decision_address = prepared.decision
    row.last_valid_block_height = prepared.last_valid_block_height
    db.commit()

    try:
        _apply_chain(row, await client.submit(prepared, lines))
    except SolanaUnknown as exc:
        row.error = str(exc)[:300]  # reste PENDING : `refresh` tranchera en relisant la chaîne
    except SolanaError as exc:
        _fail(row, str(exc))
    db.commit()
    return row


async def refresh(db: Session, client: SolanaClient, row: GuardDecision) -> GuardDecision:
    """Tranche une décision en attente en relisant la chaîne. Ne renvoie jamais de transaction."""
    if row.state is not ChainState.PENDING:
        return row
    if row.program_id != client.program_id or row.policy_address != client.policy_address:
        raise SolanaError("Cette décision concerne un autre programme ou une autre autorité.")
    if row.signature is None or row.decision_address is None:
        # Interrompue avant la signature : rien n'a pu être envoyé. Délai de garde si la requête est encore en cours.
        created = row.created_at if row.created_at.tzinfo else row.created_at.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - created).total_seconds() > SIGNING_GRACE_S:
            _fail(row, "Interrompue avant l'envoi : rien n'a été enregistré.")
            db.commit()
        return row
    # Hauteur lue AVANT le compte : si le délai était déjà dépassé, le compte ne peut plus apparaître ensuite.
    height = await client.finalized_block_height()
    found = await client.verified_decision(row.decision_address, int(row.nonce), lines_of(row))
    if found is not None:
        _apply_chain(row, found)
    elif error := await client.transaction_error(row.signature):
        _fail(row, f"Transaction refusée par Solana : {error}")
    elif row.last_valid_block_height is not None and height > row.last_valid_block_height:
        _fail(row, "Transaction expirée : rien n'a été enregistré.")
    db.commit()
    return row
