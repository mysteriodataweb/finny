"""Routes « Web » : informations complémentaires via le serveur MCP Scrapling (doc 5).

Elles complètent Twelve Data / Finnhub / FRED sans les remplacer. Seuls les domaines autorisés
du serveur MCP sont accessibles ; le contrôle est fait PAR LE SERVEUR (indépendamment du backend).
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request

from app.services.scrapling_client import ScraplingMCPClient, ScraplingToolError, ScraplingUnavailable

router = APIRouter(prefix="/api/web", tags=["web"])


def _client(request: Request) -> ScraplingMCPClient:
    return request.app.state.scrapling


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ScraplingUnavailable):
        return HTTPException(503, detail=str(exc))
    if isinstance(exc, ScraplingToolError):
        return HTTPException(422, detail=str(exc))
    raise exc


@router.get("/allowed-domains", response_model=list[str])
async def allowed_domains(request: Request):
    try:
        return await _client(request).allowed_domains()
    except (ScraplingUnavailable, ScraplingToolError) as exc:
        raise _http_error(exc) from exc


@router.get("/page")
async def page(
    request: Request,
    url: Annotated[str, Query(max_length=2048, description="URL https d'un domaine autorisé")],
    max_chars: Annotated[int, Query(ge=500, le=50_000)] = 8_000,
):
    """Contenu principal (Markdown) d'une page officielle autorisée, avec source et date de récupération."""
    try:
        return await _client(request).fetch_page(url, max_chars=max_chars)
    except (ScraplingUnavailable, ScraplingToolError) as exc:
        raise _http_error(exc) from exc


@router.get("/search")
async def search(
    request: Request,
    url: Annotated[str, Query(max_length=2048)],
    keywords: Annotated[str, Query(min_length=2, max_length=200, description="Mots-clés séparés par des virgules")],
    max_passages: Annotated[int, Query(ge=1, le=20)] = 5,
):
    """Passages d'une page autorisée contenant les mots-clés."""
    terms = [k.strip() for k in keywords.split(",") if k.strip()][:10]
    try:
        return await _client(request).find_in_page(url, terms, max_passages)
    except (ScraplingUnavailable, ScraplingToolError) as exc:
        raise _http_error(exc) from exc
