"""Backtesting historique (Phase 6c). Coût : 1 à 2 crédits Twelve Data (actif + SPY), mis en cache 1 h."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import get_engine, provider_http_error
from app.api.routes.portfolios import costs
from app.services.backtest.service import BacktestRequest, run_backtest
from app.services.market_data import ProviderError
from app.services.market_engine import EngineUnavailable, MarketDataEngine

router = APIRouter(prefix="/api", tags=["backtest"])


class BacktestBody(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z0-9.\-]{1,15}$")
    period: Literal["1y", "3y", "5y", "10y"] = "3y"
    strategy: Literal["buy_and_hold", "sma_crossover", "dca"] = "buy_and_hold"
    capital: float = Field(default=100, ge=10, le=1_000_000)
    short_window: int = Field(default=20, ge=2, le=199)
    long_window: int = Field(default=50, ge=3, le=200)
    months: int = Field(default=12, ge=2, le=120)


@router.post("/backtest")
async def backtest(body: BacktestBody, engine: Annotated[MarketDataEngine, Depends(get_engine)]) -> dict:
    try:
        return await run_backtest(engine, BacktestRequest(**body.model_dump()), costs())
    except (EngineUnavailable, ProviderError, ValueError) as exc:
        raise provider_http_error(exc) from exc
