"""Dépendances partagées des routes : accès au moteur et enregistrement en arrière-plan."""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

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


def get_db() -> Iterator[Session]:
    """Session de base pour les fonctionnalités qui EXIGENT la base (alertes).

    Sans DATABASE_URL : 503 explicite plutôt qu'une fonctionnalité qui ferait semblant de marcher.
    Transaction validée à la fin de la requête si aucune erreur, annulée sinon.
    """
    if get_settings().database_url is None:
        raise HTTPException(503, detail="Base de données non configurée (DATABASE_URL) : alertes indisponibles.")
    from app.db.session import _session_factory

    session = _session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Session hors requête HTTP (outils de l'agent, Telegram, rapports) : validée à la fin, annulée en cas d'erreur."""
    from app.db.session import _session_factory

    session = _session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def require_auth(request: Request) -> None:
    """Protège les routes privées (doc 10). Voir app/services/auth.py pour la politique."""
    from app.services.auth import policy_from_settings

    policy = policy_from_settings()
    if not policy.required:
        return  # développement local sans mot de passe
    if not policy.enabled:
        raise HTTPException(503, detail="Authentification non configurée sur le serveur (FINNY_ACCESS_PASSWORD).")
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else None
    if not policy.verify(token):
        raise HTTPException(401, detail="Authentification requise.", headers={"WWW-Authenticate": "Bearer"})
