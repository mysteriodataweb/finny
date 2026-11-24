"""Alertes de marché configurables (Phase 5c). Nécessitent la base (DATABASE_URL)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_engine, provider_http_error
from app.db.models import AlertCondition, AlertStatus, MarketAlert
from app.services import alerts as svc
from app.services.market_data import ProviderError
from app.services.market_engine import EngineUnavailable, MarketDataEngine

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

Db = Annotated[Session, Depends(get_db)]
Engine = Annotated[MarketDataEngine, Depends(get_engine)]
AlertId = Annotated[int, Path(ge=1)]


class AlertCreate(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z0-9.\-]{1,15}$")
    condition: AlertCondition
    threshold: Decimal = Field(gt=0, le=Decimal("10000000"), max_digits=20, decimal_places=8)
    note: str | None = Field(default=None, max_length=200)


class AlertOut(BaseModel):
    id: int
    symbol: str
    condition: AlertCondition
    threshold: float
    description: str
    status: AlertStatus
    note: str | None
    created_at: datetime | None
    last_checked_at: datetime | None
    triggered_at: datetime | None
    triggered_value: float | None
    triggered_source: str | None
    triggered_market_time: datetime | None


class CheckResult(BaseModel):
    checked_at: datetime
    triggered: list[AlertOut]
    remarks: list[str]


def to_out(a: MarketAlert) -> AlertOut:
    return AlertOut(
        id=a.id, symbol=a.symbol, condition=a.condition, threshold=float(a.threshold), description=svc.describe(a),
        status=a.status, note=a.note, created_at=a.created_at, last_checked_at=a.last_checked_at,
        triggered_at=a.triggered_at,
        triggered_value=float(a.triggered_value) if a.triggered_value is not None else None,
        triggered_source=a.triggered_source, triggered_market_time=a.triggered_market_time)


def _get(db: Session, alert_id: int) -> MarketAlert:
    alert = svc.get_alert(db, alert_id)
    if alert is None:
        raise HTTPException(404, detail="Alerte introuvable.")
    return alert


@router.get("", response_model=list[AlertOut])
def list_alerts(db: Db):
    return [to_out(a) for a in svc.list_alerts(db)]


@router.post("", response_model=AlertOut, status_code=201)
def create_alert(body: AlertCreate, db: Db):
    try:
        return to_out(svc.create_alert(db, body.symbol, body.condition, body.threshold, body.note))
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.delete("/{alert_id}", status_code=204)
def delete_alert(alert_id: AlertId, db: Db):
    svc.delete_alert(db, _get(db, alert_id))


@router.post("/{alert_id}/rearm", response_model=AlertOut)
def rearm_alert(alert_id: AlertId, db: Db):
    try:
        return to_out(svc.rearm_alert(db, _get(db, alert_id)))
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.post("/check", response_model=CheckResult)
async def check_alerts(db: Db, engine: Engine):
    """Vérifie les alertes actives avec les derniers cours (une seule requête Twelve Data)."""
    now = engine.now()
    try:
        fired, remarks = await svc.check_alerts(db, engine, now)
    except (EngineUnavailable, ProviderError, ValueError) as exc:
        raise provider_http_error(exc) from exc
    return CheckResult(checked_at=now, triggered=[to_out(a) for a in fired], remarks=remarks)
