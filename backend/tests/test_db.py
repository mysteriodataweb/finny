"""Tests de la couche base de données.

- `build_url` : sans réseau.
- Tests d'intégration : sur la vraie base Neon (DATABASE_URL), chacun dans une transaction
  ANNULÉE à la fin : aucune donnée n'est conservée. Ignorés si DATABASE_URL est absente.
"""
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

import app  # noqa: F401  (mode 100 % Python de SQLAlchemy sous Windows)
from app.config import get_settings
from app.db.models import (
    Asset,
    AssetType,
    DataSource,
    OrderSide,
    OrderStatus,
    OrderType,
    Portfolio,
    PortfolioTransaction,
    User,
    UserPreferences,
)
from app.db.session import build_url

CHECK_VIOLATION = "23514"  # code SQLSTATE PostgreSQL


def sqlstate(exc: DBAPIError) -> str | None:
    """pg8000 range toutes les erreurs serveur dans la même classe : on lit le code SQLSTATE."""
    args = getattr(exc.orig, "args", ())
    return args[0].get("C") if args and isinstance(args[0], dict) else None


# ------------------------------------------------------------------ sans réseau
def test_build_url_converts_neon_url():
    url = build_url("postgresql://u:p@ep-x-pooler.neon.tech/neondb?sslmode=require&channel_binding=require")
    assert url.drivername == "postgresql+pg8000"
    assert url.database == "neondb"
    assert dict(url.query) == {}  # paramètres libpq retirés ; TLS imposé par ssl_context


def test_build_url_rejects_non_postgres():
    with pytest.raises(ValueError):
        build_url("sqlite:///x.db")


# ------------------------------------------------------------------ intégration Neon
requires_db = pytest.mark.skipif(get_settings().database_url is None, reason="DATABASE_URL absente")


@pytest.fixture
def db():
    from app.db.session import get_engine

    connection = get_engine().connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()  # rien n'est conservé
        connection.close()


def _user_portfolio_asset(db: Session):
    user = User(email="test-integration@finny.invalid")
    db.add(user)
    db.flush()
    portfolio = Portfolio(user_id=user.id)
    asset = Asset(symbol="ZZTEST", asset_type=AssetType.ETF, exchange="TEST", tracks_index="Test index")
    db.add_all([portfolio, asset])
    db.flush()
    return user, portfolio, asset


@requires_db
def test_reference_sources_seeded(db):
    codes = set(db.scalars(select(DataSource.code)))
    assert {"twelvedata", "finnhub", "fred"} <= codes


@requires_db
def test_defaults_capital_and_risk(db):
    user, portfolio, _ = _user_portfolio_asset(db)
    db.add(UserPreferences(user_id=user.id))
    db.flush()
    db.refresh(portfolio)
    prefs = db.get(UserPreferences, user.id)
    assert portfolio.initial_capital == Decimal("100")  # doc 3 : 100 USD fictifs
    assert portfolio.cash_balance == Decimal("100")
    assert prefs.risk_tolerance.value == "moderate"
    assert prefs.timezone == "Africa/Casablanca"


@requires_db
def test_cash_cannot_go_negative(db):
    _, portfolio, _ = _user_portfolio_asset(db)
    portfolio.cash_balance = Decimal("-1")
    with pytest.raises(DBAPIError) as exc:
        db.flush()
    assert sqlstate(exc.value) == CHECK_VIOLATION


@requires_db
def test_limit_order_requires_trigger_price(db):
    _, portfolio, asset = _user_portfolio_asset(db)
    db.add(PortfolioTransaction(portfolio_id=portfolio.id, asset_id=asset.id, side=OrderSide.BUY,
                                order_type=OrderType.LIMIT, quantity=Decimal("1")))
    with pytest.raises(DBAPIError) as exc:
        db.flush()
    assert sqlstate(exc.value) == CHECK_VIOLATION


@requires_db
def test_executed_order_requires_observed_price(db):
    """Doc 12 : un ordre ne peut pas être exécuté sans prix réel observé."""
    _, portfolio, asset = _user_portfolio_asset(db)
    db.add(PortfolioTransaction(portfolio_id=portfolio.id, asset_id=asset.id, side=OrderSide.BUY,
                                order_type=OrderType.MARKET, quantity=Decimal("1"), status=OrderStatus.EXECUTED,
                                executed_price=Decimal("10"), executed_at=datetime.now(timezone.utc)))
    with pytest.raises(DBAPIError) as exc:
        db.flush()
    assert sqlstate(exc.value) == CHECK_VIOLATION


@requires_db
def test_invalid_enum_value_rejected_by_database(db):
    from sqlalchemy import text

    _, portfolio, asset = _user_portfolio_asset(db)
    with pytest.raises(DBAPIError) as exc:
        db.execute(text("update assets set asset_type = 'bond' where id = :id"), {"id": asset.id})
    assert sqlstate(exc.value) == CHECK_VIOLATION
