"""Simulateur et portefeuilles virtuels (Phase 6a). Aucune transaction réelle. Nécessite la base."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_engine, provider_http_error
from app.config import get_settings
from app.db.models import DecidedBy, OrderSide, OrderStatus, OrderType, Portfolio, PortfolioTransaction
from app.services.market_data import ProviderError
from app.services.market_engine import EngineUnavailable, MarketDataEngine, Provenance
from app.services.simulator import service as svc
from app.services.simulator.rules import Costs

router = APIRouter(prefix="/api/portfolios", tags=["simulator"])

Db = Annotated[Session, Depends(get_db)]
Engine = Annotated[MarketDataEngine, Depends(get_engine)]
PortfolioId = Annotated[int, Path(ge=1)]
DISCLAIMER = "Simulation pédagogique : argent fictif, aucune transaction réelle, pas un conseil en investissement."


def costs() -> Costs:
    s = get_settings()
    return Costs(fee_rate=s.sim_fee_rate, spread_rate=s.sim_spread_rate, slippage_rate=s.sim_slippage_rate)


def f(x: Decimal | None) -> float | None:
    return float(x) if x is not None else None


# --------------------------------------------------------------------------- schémas
class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    initial_capital: Decimal = Field(gt=0, max_digits=20, decimal_places=2)


class PortfolioOut(BaseModel):
    id: int
    name: str
    base_currency: str
    initial_capital: float
    cash_balance: float
    benchmark_symbol: str
    created_at: datetime | None


class OrderCreate(BaseModel):
    symbol: str = Field(pattern=r"^[A-Za-z0-9.\-]{1,15}$")
    side: OrderSide
    order_type: OrderType
    quantity: Decimal | None = Field(default=None, gt=0, max_digits=20, decimal_places=6)
    amount: Decimal | None = Field(default=None, gt=0, max_digits=20, decimal_places=2)
    trigger_price: Decimal | None = Field(default=None, gt=0, max_digits=20, decimal_places=8)
    decided_by: DecidedBy = DecidedBy.USER
    reason: str | None = Field(default=None, max_length=500)


class OrderOut(BaseModel):
    id: int
    symbol: str
    side: OrderSide
    order_type: OrderType
    status: OrderStatus
    decided_by: DecidedBy
    quantity: float
    trigger_price: float | None
    observed_price: float | None
    executed_price: float | None
    fees: float
    spread_cost: float
    slippage_cost: float
    realized_pnl: float | None
    price_source: str | None
    price_observed_at: datetime | None
    reason: str | None
    status_reason: str | None
    created_at: datetime | None
    executed_at: datetime | None


class PositionOut(BaseModel):
    symbol: str
    tracks_index: str | None
    quantity: float
    average_cost: float
    cost_basis: float
    price: float | None
    market_value: float | None
    unrealized_pnl: float | None
    unrealized_pnl_pct: float | None
    provenance: Provenance | None


class BenchmarkOut(BaseModel):
    symbol: str
    tracks_index: str | None
    since: datetime
    portfolio_return_pct: float | None
    benchmark_return_pct: float | None
    note: str


class ValuationOut(BaseModel):
    portfolio: PortfolioOut
    cash: float
    positions: list[PositionOut]
    positions_value: float | None
    total_value: float | None
    return_pct: float | None
    realized_pnl: float
    unrealized_pnl: float | None
    total_fees: float
    benchmark: BenchmarkOut | None
    executed_now: list[OrderOut]
    pending_orders: list[OrderOut]
    notes: list[str]
    priced_at: datetime | None
    costs: dict[str, float]
    disclaimer: str = DISCLAIMER


class SnapshotOut(BaseModel):
    taken_at: datetime
    total_value: float
    cash_balance: float
    positions_value: float
    benchmark_price: float | None


# --------------------------------------------------------------------------- conversions
def portfolio_out(p: Portfolio) -> PortfolioOut:
    return PortfolioOut(id=p.id, name=p.name, base_currency=p.base_currency, initial_capital=float(p.initial_capital),
                        cash_balance=float(p.cash_balance), benchmark_symbol=p.benchmark_symbol, created_at=p.created_at)


def order_out(db: Session, o: PortfolioTransaction) -> OrderOut:
    from app.db.models import DataSource

    source = db.get(DataSource, o.price_source_id).code if o.price_source_id else None
    return OrderOut(
        id=o.id, symbol=o.asset.symbol, side=o.side, order_type=o.order_type, status=o.status,
        decided_by=o.decided_by, quantity=float(o.quantity), trigger_price=f(o.trigger_price),
        observed_price=f(o.observed_price), executed_price=f(o.executed_price), fees=float(o.fees or 0),
        spread_cost=float(o.spread_cost or 0), slippage_cost=float(o.slippage_cost or 0),
        realized_pnl=f(o.realized_pnl), price_source=source, price_observed_at=o.price_observed_at,
        reason=o.reason, status_reason=o.status_reason, created_at=o.created_at, executed_at=o.executed_at)


def _errors(exc: Exception) -> HTTPException:
    if isinstance(exc, svc.NotFound):
        return HTTPException(404, detail=str(exc))
    if isinstance(exc, (EngineUnavailable, ProviderError, ValueError)):
        return provider_http_error(exc)
    raise exc


# --------------------------------------------------------------------------- routes
@router.get("", response_model=list[PortfolioOut])
def list_portfolios(db: Db):
    """Portefeuilles virtuels (le portefeuille par défaut de 100 USD est créé au premier appel)."""
    return [portfolio_out(p) for p in svc.list_portfolios(db)]


@router.post("", response_model=PortfolioOut, status_code=201)
def create_portfolio(body: PortfolioCreate, db: Db):
    try:
        return portfolio_out(svc.create_portfolio(db, body.name, body.initial_capital))
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.get("/{portfolio_id}", response_model=ValuationOut)
async def valuation(portfolio_id: PortfolioId, db: Db, engine: Engine):
    """Valorisation aux derniers cours observés. Exécute au passage les ordres en attente dont la condition
    est remplie (une seule requête de cotations)."""
    try:
        v = await svc.valuate(db, engine, portfolio_id, costs(), engine.now())
    except Exception as exc:  # noqa: BLE001 — traduit ci-dessous
        raise _errors(exc) from exc
    return ValuationOut(
        portfolio=portfolio_out(v.portfolio), cash=float(v.cash),
        positions=[PositionOut(symbol=p.symbol, tracks_index=p.tracks_index, quantity=float(p.quantity),
                               average_cost=float(p.average_cost), cost_basis=float(p.cost_basis), price=f(p.price),
                               market_value=f(p.market_value), unrealized_pnl=f(p.unrealized_pnl),
                               unrealized_pnl_pct=p.unrealized_pnl_pct,
                               provenance=p.quote.provenance if p.quote else None) for p in v.positions],
        positions_value=f(v.positions_value), total_value=f(v.total_value), return_pct=v.return_pct,
        realized_pnl=float(v.realized_pnl), unrealized_pnl=f(v.unrealized_pnl), total_fees=float(v.total_fees),
        benchmark=BenchmarkOut(**v.benchmark) if v.benchmark else None,
        executed_now=[order_out(db, o) for o in v.executed_now],
        pending_orders=[order_out(db, o) for o in svc.orders(db, v.portfolio, OrderStatus.PENDING)],
        notes=v.notes, priced_at=v.priced_at, costs=costs().as_dict())


@router.get("/{portfolio_id}/orders", response_model=list[OrderOut])
def list_orders(portfolio_id: PortfolioId, db: Db, status: OrderStatus | None = None,
                limit: Annotated[int, Query(ge=1, le=500)] = 100):
    try:
        portfolio = svc.get_portfolio(db, portfolio_id)
    except svc.NotFound as exc:
        raise HTTPException(404, detail=str(exc)) from exc
    return [order_out(db, o) for o in svc.orders(db, portfolio, status, limit)]


@router.post("/{portfolio_id}/orders", response_model=OrderOut, status_code=201)
async def place_order(portfolio_id: PortfolioId, body: OrderCreate, db: Db, engine: Engine):
    req = svc.OrderRequest(symbol=body.symbol, side=body.side, order_type=body.order_type, quantity=body.quantity,
                           amount=body.amount, trigger_price=body.trigger_price, decided_by=body.decided_by,
                           reason=body.reason)
    try:
        order = await svc.place_order(db, engine, portfolio_id, req, costs(), engine.now())
    except Exception as exc:  # noqa: BLE001
        raise _errors(exc) from exc
    return order_out(db, order)


@router.post("/{portfolio_id}/orders/{order_id}/cancel", response_model=OrderOut)
def cancel_order(portfolio_id: PortfolioId, order_id: Annotated[int, Path(ge=1)], db: Db):
    try:
        return order_out(db, svc.cancel_order(db, portfolio_id, order_id))
    except Exception as exc:  # noqa: BLE001
        raise _errors(exc) from exc


@router.get("/{portfolio_id}/snapshots", response_model=list[SnapshotOut])
def list_snapshots(portfolio_id: PortfolioId, db: Db):
    try:
        rows = svc.snapshots(db, portfolio_id)
    except svc.NotFound as exc:
        raise HTTPException(404, detail=str(exc)) from exc
    return [SnapshotOut(taken_at=s.taken_at, total_value=float(s.total_value), cash_balance=float(s.cash_balance),
                        positions_value=float(s.positions_value), benchmark_price=f(s.benchmark_price)) for s in rows]
