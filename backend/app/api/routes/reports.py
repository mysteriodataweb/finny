"""Rapports quotidiens (Phase 9). Déclenchement planifié protégé par un secret ; lecture protégée par connexion."""
from __future__ import annotations

import hmac
import logging
from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import get_settings
from app.db.models import DailyReport
from app.services.reporting import daily

logger = logging.getLogger("finny.report")
public = APIRouter(prefix="/api/reports", tags=["reports"])
router = APIRouter(prefix="/api/reports", tags=["reports"])
Db = Annotated[Session, Depends(get_db)]
CRON_HEADER = "X-Finny-Cron-Secret"


class ReportSummary(BaseModel):
    report_date: date
    status: str
    generated_at: datetime | None
    sent_at: datetime | None


class ReportOut(ReportSummary):
    content: str
    summary: dict[str, Any]


class RunResult(BaseModel):
    status: str       # started | skipped | running
    reason: str | None = None
    report_date: date


def _summary(r: DailyReport) -> ReportSummary:
    return ReportSummary(report_date=r.report_date, status=r.status.value, generated_at=r.generated_at,
                         sent_at=r.sent_at)


async def _run(state, force: bool) -> None:
    state.report_running = True
    try:
        await daily.generate(state, get_settings(), datetime.now(daily.MOROCCO), force=force)
    except Exception:  # noqa: BLE001
        logger.exception("Génération du rapport en échec")
    finally:
        state.report_running = False


def _start(request: Request, background: BackgroundTasks, force: bool, now: datetime) -> RunResult:
    state = request.app.state
    day = daily.morocco_date(now)
    if state.tools_ctx.db is None:
        raise HTTPException(503, detail="Base de données non configurée : rapports indisponibles.")
    if getattr(state, "report_running", False):
        return RunResult(status="running", reason="Génération déjà en cours.", report_date=day)
    with state.tools_ctx.db() as session:
        if not force and daily.get(session, day) is not None:
            return RunResult(status="skipped", reason="Rapport du jour déjà généré.", report_date=day)
    background.add_task(_run, state, force)
    return RunResult(status="started", report_date=day)


@public.post("/cron", response_model=RunResult, status_code=202)
def cron(request: Request, background: BackgroundTasks):
    """Appelé par le planificateur (GitHub Actions) plusieurs fois autour de 20 h : idempotent."""
    s = get_settings()
    if s.reports_cron_secret is None:
        raise HTTPException(503, detail="REPORTS_CRON_SECRET non configuré.")
    if not hmac.compare_digest(request.headers.get(CRON_HEADER, "").encode(),
                               s.reports_cron_secret.get_secret_value().encode()):
        raise HTTPException(403, detail="Secret invalide.")
    now = datetime.now(daily.MOROCCO)
    if not daily.is_report_time(now, s.report_hour_morocco):
        return RunResult(status="skipped", reason=f"Avant {s.report_hour_morocco} h (heure du Maroc).",
                         report_date=daily.morocco_date(now))
    return _start(request, background, force=False, now=now)


@router.post("/generate", response_model=RunResult, status_code=202)
def generate_now(request: Request, background: BackgroundTasks):
    """Génère (ou régénère) le rapport du jour à la demande, depuis le dashboard."""
    request.app.state.chat_limiter.check("report-generate")  # coûte des crédits et des tokens : limité
    return _start(request, background, force=True, now=datetime.now(daily.MOROCCO))


@router.get("", response_model=list[ReportSummary])
def list_reports(db: Db):
    return [_summary(r) for r in daily.list_reports(db)]


@router.get("/latest", response_model=ReportOut | None)
def latest(db: Db):
    r = daily.latest(db)
    return ReportOut(**_summary(r).model_dump(), content=r.content, summary=r.summary or {}) if r else None


@router.get("/{day}", response_model=ReportOut)
def by_date(day: Annotated[date, Path()], db: Db):
    r = daily.get(db, day)
    if r is None:
        raise HTTPException(404, detail="Aucun rapport à cette date.")
    return ReportOut(**_summary(r).model_dump(), content=r.content, summary=r.summary or {})
