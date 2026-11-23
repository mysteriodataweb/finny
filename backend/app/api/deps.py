"""Dépendances partagées des routes : accès au moteur et enregistrement en arrière-plan."""
from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import HTTPException, Request

from app.config import get_settings
from app.services.market_data import AccessDeniedError, ProviderError, RateLimitError
from app.services.market_engine import EngineUnavailable, MarketDataEngine

logger = logging.getLogger("finny.api")


def get_engine(request: Request) -> MarketDataEngine:
    return request.app.state.engine


def provider_http_error(exc: Exception) -> HTTPException:
    """Traduit les erreurs fournisseur en réponses HTTP claires (sans détail sensible)."""
    if isinstance(exc, EngineUnavailable):
        return HTTPException(503, detail=str(exc))
    if isinstance(exc, RateLimitError):
        return HTTPException(429, detail=exc.message, headers={"Retry-After": str(int(exc.retry_after) + 1)})
    if isinstance(exc, AccessDeniedError):
        return HTTPException(403, detail=f"{exc.provider} : {exc.message}")
    if isinstance(exc, ProviderError):
        if exc.status_code == 404:
            return HTTPException(404, detail=exc.message)
        return HTTPException(502, detail=f"{exc.provider} : {exc.message}")
    if isinstance(exc, ValueError):
        return HTTPException(422, detail=str(exc))
    raise exc


def persist_in_background(save: Callable, *args) -> None:
    """Enregistre en base si DATABASE_URL est configurée. Une erreur ici ne casse jamais la réponse."""
    if get_settings().database_url is None:
        return
    try:
        from app.db.session import _session_factory

        with _session_factory()() as session, session.begin():
            count = save(session, *args)
        logger.info("%s : %s ligne(s) enregistrée(s)", save.__name__, count)
    except Exception:  # noqa: BLE001 — on journalise et on continue : l'affichage ne dépend pas de la base
        logger.exception("Échec de l'enregistrement en base (%s)", save.__name__)
