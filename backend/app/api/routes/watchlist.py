"""Watchlist, recherche d'actifs et secteurs (Phase 7). Cotations Finnhub : aucun crédit Twelve Data."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_engine, provider_http_error
from app.services import watchlist as svc
from app.services.market_data import ProviderError
from app.services.market_engine import EngineUnavailable, MarketDataEngine, Quote, SearchResult, SectorQuote

router = APIRouter(prefix="/api", tags=["dashboard"])

Db = Annotated[Session, Depends(get_db)]
Engine = Annotated[MarketDataEngine, Depends(get_engine)]
ERRORS = (EngineUnavailable, ProviderError, ValueError)
SYMBOL = r"^[A-Za-z0-9.\-]{1,15}$"


class WatchlistEntry(BaseModel):
    symbol: str
    name: str | None
    quote: Quote


class WatchlistAdd(BaseModel):
    symbol: str = Field(pattern=SYMBOL)
    name: str | None = Field(default=None, max_length=255)


@router.get("/market/search", response_model=list[SearchResult])
async def search(engine: Engine, q: Annotated[str, Query(min_length=1, max_length=50)],
                 us_only: bool = True):
    try:
        return await engine.search(q, us_only=us_only)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc


@router.get("/market/sectors", response_model=list[SectorQuote])
async def sectors(engine: Engine):
    """Secteurs du S&P 500 via les ETF « Select Sector SPDR » (ce sont des ETF, pas les indices sectoriels)."""
    try:
        return await engine.sectors()
    except ERRORS as exc:
        raise provider_http_error(exc) from exc


async def _entries(db: Session, engine: MarketDataEngine) -> list[WatchlistEntry]:
    syms = svc.symbols(db)
    if not syms:
        return []
    quotes = {q.symbol: q for q in await engine.light_quotes(syms)}
    names = svc.names(db, syms)
    return [WatchlistEntry(symbol=s, name=names.get(s), quote=quotes[s]) for s in syms]


@router.get("/watchlist", response_model=list[WatchlistEntry])
async def get_watchlist(db: Db, engine: Engine):
    try:
        return await _entries(db, engine)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc


@router.post("/watchlist", response_model=list[WatchlistEntry], status_code=201)
async def add_to_watchlist(body: WatchlistAdd, db: Db, engine: Engine):
    try:
        await svc.add(db, engine, body.symbol, body.name)
        return await _entries(db, engine)
    except ERRORS as exc:
        raise provider_http_error(exc) from exc


@router.delete("/watchlist/{symbol}", status_code=204)
def remove_from_watchlist(symbol: Annotated[str, Path(pattern=SYMBOL)], db: Db):
    svc.remove(db, symbol)


@router.get("/watchlist/symbols", response_model=list[str])
def watchlist_symbols(db: Db):
    """Liste seule (sans cotation) : utile pour le bot Telegram et l'interface."""
    try:
        return svc.symbols(db)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(500, detail="Lecture de la watchlist impossible.") from exc
