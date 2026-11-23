"""Routes du Market Data Engine : cotations, historique, actualités, macroéconomie."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Path, Query

from app.api.deps import get_engine, persist_in_background, provider_http_error
from app.services.market_data import FRED_SERIES, ProviderError
from app.services.market_data.finnhub import NEWS_CATEGORIES
from app.services.market_data.twelvedata import VALID_INTERVALS
from app.services.market_engine import (
    MAX_QUOTE_SYMBOLS,
    EngineUnavailable,
    History,
    IndicatorValue,
    MarketDataEngine,
    NewsItem,
    Quote,
    repository,
)

router = APIRouter(prefix="/api", tags=["market"])

Engine = Annotated[MarketDataEngine, Depends(get_engine)]
SYMBOL_PATTERN = r"^[A-Za-z0-9.\-]{1,15}$"
Symbol = Annotated[str, Path(pattern=SYMBOL_PATTERN, description="Symbole, ex. AAPL")]
ERRORS = (EngineUnavailable, ProviderError, ValueError)


@router.get("/market/overview", response_model=list[Quote])
async def market_overview(engine: Engine):
    """Grands indices, représentés par les ETF qui les répliquent (SPY, QQQ, DIA)."""
    try:
        return await engine.overview()
    except ERRORS as exc:
        raise provider_http_error(exc) from exc


@router.get("/market/quotes", response_model=list[Quote])
async def market_quotes(
    engine: Engine,
    symbols: Annotated[str, Query(description=f"Symboles séparés par des virgules (max {MAX_QUOTE_SYMBOLS})",
                                  pattern=r"^[A-Za-z0-9.\-]{1,15}(,[A-Za-z0-9.\-]{1,15})*$")],
):
    try:
        return await engine.quotes(symbols.split(","))
    except ERRORS as exc:
        raise provider_http_error(exc) from exc


@router.get("/market/history/{symbol}", response_model=History)
async def market_history(
    engine: Engine,
    background: BackgroundTasks,
    symbol: Symbol,
    interval: Annotated[str, Query(description=", ".join(sorted(VALID_INTERVALS)))] = "1day",
    outputsize: Annotated[int, Query(ge=1, le=500)] = 30,
):
    try:
        history = await engine.history(symbol, interval, outputsize)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc
    # On ne stocke que le journalier (Neon gratuit : 0,5 Go) et seulement une réponse fraîche.
    if interval == "1day" and not history.provenance.from_cache:
        background.add_task(persist_in_background, repository.save_history, history)
    return history


@router.get("/news", response_model=list[NewsItem])
async def news(
    engine: Engine,
    background: BackgroundTasks,
    category: Annotated[str, Query(description=", ".join(sorted(NEWS_CATEGORIES)))] = "general",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    try:
        items = await engine.market_news(category, limit)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc
    if items and not items[0].provenance.from_cache:
        background.add_task(persist_in_background, repository.save_news, items)
    return items


@router.get("/news/company/{symbol}", response_model=list[NewsItem])
async def company_news(
    engine: Engine,
    background: BackgroundTasks,
    symbol: Symbol,
    days: Annotated[int, Query(ge=1, le=30)] = 7,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    try:
        items = await engine.company_news(symbol, days, limit)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc
    if items and not items[0].provenance.from_cache:
        background.add_task(persist_in_background, repository.save_news, items)
    return items


@router.get("/economy/indicators", response_model=list[IndicatorValue])
async def economy_indicators(engine: Engine, background: BackgroundTasks):
    try:
        values = await engine.indicators()
    except ERRORS as exc:
        raise provider_http_error(exc) from exc
    for iv in values:
        if iv.value is not None and not iv.provenance.from_cache:
            background.add_task(persist_in_background, repository.save_indicator, iv)
    return values


@router.get("/economy/indicators/{series_id}", response_model=IndicatorValue)
async def economy_indicator(
    engine: Engine,
    series_id: Annotated[str, Path(description=", ".join(FRED_SERIES))],
):
    try:
        return await engine.indicator(series_id.upper())
    except ERRORS as exc:
        raise provider_http_error(exc) from exc
