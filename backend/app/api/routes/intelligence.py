"""Market Intelligence (Phase 5c) : détection des mouvements et calendrier des résultats."""
from __future__ import annotations

from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_engine, provider_http_error
from app.config import get_settings
from app.services.market_data import ProviderError
from app.services.market_engine import EarningsEvent, EngineUnavailable, MarketDataEngine, MovementReport

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])

Engine = Annotated[MarketDataEngine, Depends(get_engine)]
SYMBOLS = r"^[A-Za-z0-9.\-]{1,15}(,[A-Za-z0-9.\-]{1,15})*$"
ERRORS = (EngineUnavailable, ProviderError, ValueError)


@router.get("/movements", response_model=list[MovementReport])
async def movements(
    engine: Engine,
    symbols: Annotated[str | None, Query(pattern=SYMBOLS,
                                         description="Symboles séparés par des virgules (défaut : MONITOR_SYMBOLS)")] = None,
):
    """Fortes variations, mouvements inhabituels et changements de volatilité (calculs Python déterministes)."""
    wanted = symbols.split(",") if symbols else get_settings().monitor_symbol_list
    try:
        return await engine.scan_movements(wanted)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc


@router.get("/earnings", response_model=list[EarningsEvent])
async def earnings(
    engine: Engine,
    days: Annotated[int, Query(ge=1, le=30)] = 14,
    scope: Annotated[str, Query(pattern="^(followed|all)$",
                                description="followed : sociétés suivies (EARNINGS_SYMBOLS) ; all : toutes")] = "followed",
    symbols: Annotated[str | None, Query(pattern=SYMBOLS, description="Filtre explicite (prioritaire sur scope)")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
):
    """Publications de résultats à venir (Finnhub). Les montants sont des estimations tant que non publiés."""
    if symbols:
        wanted = symbols.split(",")
    else:
        wanted = get_settings().earnings_symbol_list if scope == "followed" else None
    today = engine.now().date()
    try:
        return await engine.earnings(today, today + timedelta(days=days), wanted, limit)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc
