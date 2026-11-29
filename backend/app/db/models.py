"""Modèles de la base Finny (doc 9 : 13 entités + 3 tables de liaison).

Conventions :
- Montants et prix en Numeric (décimal exact), jamais en float.
- Dates/heures en UTC (timestamptz). Le fuseau du Maroc n'est utilisé qu'à l'affichage.
- Toute donnée financière importante porte sa PROVENANCE (mixin `Provenance`) :
  source, identifiant externe, date de publication, date de récupération,
  période de référence et statut de validation (exigence du doc 9).
"""
from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column, relationship

# Noms de contraintes stables : indispensable pour que les migrations Alembic restent reproductibles.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

MONEY = Numeric(20, 8)  # prix, quantités, montants


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def str_enum(enum_cls: type[enum.Enum], name: str) -> Enum:
    """Enum stocké en texte + contrainte CHECK (plus simple à faire évoluer qu'un type ENUM PostgreSQL)."""
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda e: [m.value for m in e],
    )


# --------------------------------------------------------------------------- énumérations
class ValidationStatus(str, enum.Enum):
    PENDING = "pending"      # récupérée, pas encore contrôlée
    VALIDATED = "validated"  # contrôles passés (format, cohérence, fraîcheur)
    REJECTED = "rejected"    # incohérente : ne doit pas être affichée
    STALE = "stale"          # trop ancienne pour être présentée comme actuelle


class RiskTolerance(str, enum.Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"


class AssetType(str, enum.Enum):
    STOCK = "stock"
    ETF = "etf"
    INDEX = "index"
    FOREX = "forex"
    COMMODITY = "commodity"
    CRYPTO = "crypto"


class OrderSide(str, enum.Enum):
    BUY = "buy"
    SELL = "sell"


class OrderType(str, enum.Enum):
    MARKET = "market"
    LIMIT = "limit"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"


class OrderStatus(str, enum.Enum):
    PENDING = "pending"      # ordre limit/stop en attente d'un prix observé qui remplit la condition
    EXECUTED = "executed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"    # ex. liquidités insuffisantes


class DecidedBy(str, enum.Enum):
    USER = "user"
    AI = "ai"


class ReportStatus(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    SENT = "sent"      # envoyé sur Telegram
    FAILED = "failed"


class AlertCondition(str, enum.Enum):
    PRICE_ABOVE = "price_above"            # cours ≥ seuil
    PRICE_BELOW = "price_below"            # cours ≤ seuil
    CHANGE_PCT_UP = "change_pct_up"        # variation du jour ≥ +seuil %
    CHANGE_PCT_DOWN = "change_pct_down"    # variation du jour ≤ −seuil %


class AlertStatus(str, enum.Enum):
    ACTIVE = "active"        # surveillée
    TRIGGERED = "triggered"  # condition remplie par un cours observé (ne se redéclenche pas avant réarmement)
    DISABLED = "disabled"


class ChainState(str, enum.Enum):
    PENDING = "pending"      # transaction peut-être envoyée, résultat pas encore relu
    CONFIRMED = "confirmed"  # décision relue sur Solana (APPROVED ou REJECTED)
    FAILED = "failed"        # aucune décision valable sur Solana


# --------------------------------------------------------------------------- mixins
class Timestamps:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Provenance:
    """Traçabilité d'une donnée financière (doc 9)."""

    @declared_attr
    def source_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("data_sources.id", ondelete="RESTRICT"), index=True)

    external_id: Mapped[str | None] = mapped_column(String(128))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reference_period_start: Mapped[date | None] = mapped_column(Date)
    reference_period_end: Mapped[date | None] = mapped_column(Date)

    @declared_attr
    def validation_status(cls) -> Mapped[ValidationStatus]:
        return mapped_column(
            str_enum(ValidationStatus, f"{cls.__tablename__}_validation_status"),
            default=ValidationStatus.PENDING,
            server_default=ValidationStatus.PENDING.value,
        )


# --------------------------------------------------------------------------- référentiels
class DataSource(Base):
    """Fournisseur de données (twelvedata, finnhub, fred, scrapling…)."""

    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    base_url: Mapped[str | None] = mapped_column(String(255))
    documentation_url: Mapped[str | None] = mapped_column(String(255))
    plan: Mapped[str | None] = mapped_column(String(64))
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class User(Timestamps, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    display_name: Mapped[str | None] = mapped_column(String(100))

    preferences: Mapped[UserPreferences | None] = relationship(back_populates="user", cascade="all, delete-orphan")
    watchlists: Mapped[list[Watchlist]] = relationship(back_populates="user", cascade="all, delete-orphan")
    portfolios: Mapped[list[Portfolio]] = relationship(back_populates="user", cascade="all, delete-orphan")


class UserPreferences(Timestamps, Base):
    __tablename__ = "user_preferences"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    # Doc 3 : tolérance au risque modérée, protection du capital prioritaire.
    risk_tolerance: Mapped[RiskTolerance] = mapped_column(
        str_enum(RiskTolerance, "risk_tolerance"), default=RiskTolerance.MODERATE, server_default="moderate"
    )
    language: Mapped[str] = mapped_column(String(5), default="fr", server_default="fr")
    theme: Mapped[str] = mapped_column(String(10), default="light", server_default="light")
    timezone: Mapped[str] = mapped_column(String(64), default="Africa/Casablanca", server_default="Africa/Casablanca")
    base_currency: Mapped[str] = mapped_column(String(3), default="USD", server_default="USD")
    telegram_chat_id: Mapped[str | None] = mapped_column(String(64))
    daily_report_enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    user: Mapped[User] = relationship(back_populates="preferences")

    __table_args__ = (CheckConstraint("theme in ('light', 'dark')", name="theme"),)


class Asset(Timestamps, Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32))
    name: Mapped[str | None] = mapped_column(String(255))
    # None = type non vérifié auprès d'un fournisseur (jamais deviné ; Phase 6).
    asset_type: Mapped[AssetType | None] = mapped_column(str_enum(AssetType, "asset_type"))
    exchange: Mapped[str] = mapped_column(String(64), default="", server_default="")
    mic_code: Mapped[str | None] = mapped_column(String(16))
    currency: Mapped[str | None] = mapped_column(String(3))
    country: Mapped[str | None] = mapped_column(String(64))
    sector: Mapped[str | None] = mapped_column(String(100))
    # ETF utilisé comme approximation d'un indice (ex. SPY → « S&P 500 ») : toujours affiché comme ETF.
    tracks_index: Mapped[str | None] = mapped_column(String(100))

    __table_args__ = (UniqueConstraint("symbol", "exchange"),)


# --------------------------------------------------------------------------- utilisateur
class Watchlist(Timestamps, Base):
    __tablename__ = "watchlists"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))

    user: Mapped[User] = relationship(back_populates="watchlists")
    items: Mapped[list[WatchlistItem]] = relationship(back_populates="watchlist", cascade="all, delete-orphan")

    __table_args__ = (UniqueConstraint("user_id", "name"),)


class WatchlistItem(Base):
    """Liaison watchlist ↔ actif."""

    __tablename__ = "watchlist_items"

    watchlist_id: Mapped[int] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"), primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"), primary_key=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    watchlist: Mapped[Watchlist] = relationship(back_populates="items")
    asset: Mapped[Asset] = relationship()


# --------------------------------------------------------------------------- données de marché
class MarketData(Provenance, Base):
    """Barre OHLCV d'un actif pour un intervalle donné (1day, 1h…)."""

    __tablename__ = "market_data"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="CASCADE"))
    interval: Mapped[str] = mapped_column(String(10))
    bar_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    open: Mapped[Decimal | None] = mapped_column(MONEY)
    high: Mapped[Decimal | None] = mapped_column(MONEY)
    low: Mapped[Decimal | None] = mapped_column(MONEY)
    close: Mapped[Decimal] = mapped_column(MONEY)
    volume: Mapped[Decimal | None] = mapped_column(Numeric(24, 4))

    asset: Mapped[Asset] = relationship()

    __table_args__ = (
        UniqueConstraint("asset_id", "interval", "bar_time", "source_id"),
        Index("ix_market_data_asset_interval_time", "asset_id", "interval", "bar_time"),
        CheckConstraint("close >= 0", name="close_non_negative"),
        CheckConstraint("high IS NULL OR low IS NULL OR high >= low", name="high_gte_low"),
    )


class FinancialNews(Provenance, Base):
    __tablename__ = "financial_news"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    headline: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    publisher: Mapped[str | None] = mapped_column(String(100))  # ex. « Reuters » (≠ fournisseur de l'API)
    category: Mapped[str | None] = mapped_column(String(50))
    related_symbols: Mapped[list[str]] = mapped_column(ARRAY(String(32)), default=list, server_default="{}")

    __table_args__ = (
        UniqueConstraint("source_id", "external_id"),
        Index("ix_financial_news_published_at", "published_at"),
        Index("ix_financial_news_related_symbols", "related_symbols", postgresql_using="gin"),
    )


class EconomicIndicator(Base):
    """Définition d'une série macroéconomique (ex. FRED UNRATE)."""

    __tablename__ = "economic_indicators"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id", ondelete="RESTRICT"))
    code: Mapped[str] = mapped_column(String(64))  # identifiant de série chez le fournisseur
    title: Mapped[str] = mapped_column(String(255))
    theme: Mapped[str | None] = mapped_column(String(64))  # Inflation, Chômage, PIB…
    frequency: Mapped[str | None] = mapped_column(String(32))  # lue chez le fournisseur, pas supposée
    units: Mapped[str | None] = mapped_column(String(100))
    seasonal_adjustment: Mapped[str | None] = mapped_column(String(100))
    last_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    observations: Mapped[list[EconomicObservation]] = relationship(
        back_populates="indicator", cascade="all, delete-orphan"
    )

    __table_args__ = (UniqueConstraint("source_id", "code"),)


class EconomicObservation(Provenance, Base):
    """Valeur d'un indicateur à une date (la période de référence est la date d'observation)."""

    __tablename__ = "economic_observations"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    indicator_id: Mapped[int] = mapped_column(ForeignKey("economic_indicators.id", ondelete="CASCADE"))
    observation_date: Mapped[date] = mapped_column(Date)
    value: Mapped[Decimal | None] = mapped_column(Numeric(20, 6))  # None = valeur absente chez le fournisseur

    indicator: Mapped[EconomicIndicator] = relationship(back_populates="observations")

    __table_args__ = (UniqueConstraint("indicator_id", "observation_date"),)


# --------------------------------------------------------------------------- portefeuille virtuel
class Portfolio(Timestamps, Base):
    __tablename__ = "portfolios"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100), default="Portefeuille virtuel")
    base_currency: Mapped[str] = mapped_column(String(3), default="USD", server_default="USD")
    # Doc 3 : capital initial de 100 USD fictifs.
    initial_capital: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("100"), server_default="100")
    cash_balance: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("100"), server_default="100")
    benchmark_symbol: Mapped[str] = mapped_column(String(32), default="SPY", server_default="SPY")

    user: Mapped[User] = relationship(back_populates="portfolios")
    positions: Mapped[list[PortfolioPosition]] = relationship(back_populates="portfolio", cascade="all, delete-orphan")
    transactions: Mapped[list[PortfolioTransaction]] = relationship(
        back_populates="portfolio", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("initial_capital > 0", name="initial_capital_positive"),
        CheckConstraint("cash_balance >= 0", name="cash_non_negative"),  # pas de découvert
    )


class PortfolioPosition(Base):
    """Quantité détenue d'un actif (mise à jour à chaque exécution)."""

    __tablename__ = "portfolio_positions"

    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id", ondelete="CASCADE"), primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="RESTRICT"), primary_key=True)
    quantity: Mapped[Decimal] = mapped_column(MONEY)
    average_cost: Mapped[Decimal] = mapped_column(MONEY)  # frais inclus
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    portfolio: Mapped[Portfolio] = relationship(back_populates="positions")
    asset: Mapped[Asset] = relationship()

    __table_args__ = (CheckConstraint("quantity >= 0", name="quantity_non_negative"),)  # pas de vente à découvert


class PortfolioTransaction(Base):
    """Ordre virtuel et, s'il est exécuté, son exécution."""

    __tablename__ = "portfolio_transactions"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id", ondelete="CASCADE"))
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id", ondelete="RESTRICT"))
    side: Mapped[OrderSide] = mapped_column(str_enum(OrderSide, "order_side"))
    order_type: Mapped[OrderType] = mapped_column(str_enum(OrderType, "order_type"))
    status: Mapped[OrderStatus] = mapped_column(
        str_enum(OrderStatus, "order_status"), default=OrderStatus.PENDING, server_default="pending"
    )
    decided_by: Mapped[DecidedBy] = mapped_column(
        str_enum(DecidedBy, "decided_by"), default=DecidedBy.USER, server_default="user"
    )
    quantity: Mapped[Decimal] = mapped_column(MONEY)
    trigger_price: Mapped[Decimal | None] = mapped_column(MONEY)  # prix limite / stop / take profit
    executed_price: Mapped[Decimal | None] = mapped_column(MONEY)
    fees: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"), server_default="0")
    spread_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"), server_default="0")
    slippage_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"), server_default="0")
    # Prix réel observé ayant servi à l'exécution (doc 12 : pas d'exécution arbitraire).
    price_source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id", ondelete="RESTRICT"))
    price_observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(Text)  # justification (notamment si décidée par l'IA)
    # Phase 6 : cours réellement observé (avant spread/slippage) ; executed_price = prix effectif payé/reçu.
    observed_price: Mapped[Decimal | None] = mapped_column(MONEY)
    realized_pnl: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))  # ventes : gain/perte réalisé, frais inclus
    status_reason: Mapped[str | None] = mapped_column(Text)  # motif d'attente, de rejet ou d'annulation
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    portfolio: Mapped[Portfolio] = relationship(back_populates="transactions")
    asset: Mapped[Asset] = relationship()

    __table_args__ = (
        Index("ix_portfolio_transactions_portfolio_created", "portfolio_id", "created_at"),
        Index("ix_portfolio_transactions_status", "status"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("fees >= 0 AND spread_cost >= 0 AND slippage_cost >= 0", name="costs_non_negative"),
        CheckConstraint("order_type = 'market' OR trigger_price IS NOT NULL", name="trigger_price_required"),
        # Stop loss / take profit protègent une position détenue : ce sont des ordres de vente.
        CheckConstraint("order_type IN ('market', 'limit') OR side = 'sell'", name="protective_orders_sell_only"),
        CheckConstraint(
            "status <> 'executed' OR (executed_price IS NOT NULL AND executed_at IS NOT NULL "
            "AND price_observed_at IS NOT NULL)",
            name="executed_has_price",
        ),
    )


class PortfolioSnapshot(Base):
    """Valeur du portefeuille à un instant (courbe de performance, comparaison au benchmark)."""

    __tablename__ = "portfolio_snapshots"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id", ondelete="CASCADE"))
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    cash_balance: Mapped[Decimal] = mapped_column(MONEY)
    positions_value: Mapped[Decimal] = mapped_column(MONEY)
    total_value: Mapped[Decimal] = mapped_column(MONEY)
    benchmark_price: Mapped[Decimal | None] = mapped_column(MONEY)
    positions: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")

    __table_args__ = (UniqueConstraint("portfolio_id", "taken_at"),)


# --------------------------------------------------------------------------- IA et rapports
class Analysis(Base):
    """Analyse produite par l'IA : faits, hypothèses et prévisions séparés (doc 6)."""

    __tablename__ = "analyses"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    asset_id: Mapped[int | None] = mapped_column(ForeignKey("assets.id", ondelete="SET NULL"), index=True)
    analysis_type: Mapped[str] = mapped_column(String(50))  # market, asset, portfolio, learning…
    model: Mapped[str | None] = mapped_column(String(100))  # modèle d'IA utilisé
    language: Mapped[str] = mapped_column(String(5), default="fr", server_default="fr")
    content: Mapped[str] = mapped_column(Text)
    facts: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default="[]")
    hypotheses: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default="[]")
    forecasts: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default="[]")
    risks: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default="[]")
    sources: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default="[]")  # provenance des données
    validation_status: Mapped[ValidationStatus] = mapped_column(
        str_enum(ValidationStatus, "analyses_validation_status"),
        default=ValidationStatus.PENDING,
        server_default="pending",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class DailyReport(Base):
    """Rapport quotidien de 20 h (heure du Maroc), affiché sur le dashboard et envoyé sur Telegram."""

    __tablename__ = "daily_reports"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    report_date: Mapped[date] = mapped_column(Date)  # date au Maroc
    status: Mapped[ReportStatus] = mapped_column(
        str_enum(ReportStatus, "report_status"), default=ReportStatus.DRAFT, server_default="draft"
    )
    content: Mapped[str] = mapped_column(Text)  # Markdown
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    sources: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default="[]")
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (UniqueConstraint("user_id", "report_date"),)


# --------------------------------------------------------------------------- alertes (Phase 5c)
class MarketAlert(Base):
    """Alerte de marché configurable. Elle ne se déclenche que sur un cours RÉELLEMENT observé,
    dont la provenance est conservée (fournisseur, horodatage de marché)."""

    __tablename__ = "market_alerts"

    # BIGINT sur PostgreSQL ; INTEGER sur SQLite (tests) car SQLite n'auto-incrémente que INTEGER.
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    # Facultatif tant que l'authentification n'existe pas (Phase 9).
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    condition: Mapped[AlertCondition] = mapped_column(str_enum(AlertCondition, "alert_condition"))
    threshold: Mapped[Decimal] = mapped_column(MONEY)  # prix (USD…) ou pourcentage selon la condition
    status: Mapped[AlertStatus] = mapped_column(
        str_enum(AlertStatus, "alert_status"), default=AlertStatus.ACTIVE, server_default="active"
    )
    note: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    triggered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Valeur observée (cours ou variation %) qui a déclenché l'alerte, et sa provenance.
    triggered_value: Mapped[Decimal | None] = mapped_column(MONEY)
    triggered_source: Mapped[str | None] = mapped_column(String(32))
    triggered_market_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_market_alerts_status", "status"),
        CheckConstraint("threshold > 0", name="threshold_positive"),
        CheckConstraint(
            "status <> 'triggered' OR (triggered_at IS NOT NULL AND triggered_value IS NOT NULL "
            "AND triggered_source IS NOT NULL)",
            name="triggered_has_observation",
        ),
    )


# --------------------------------------------------------------------------- Finny Guard (Solana Devnet)
class GuardDecision(Base):
    """Proposition soumise au programme risk_guard : détails hors chaîne + résultat relu sur la chaîne."""

    __tablename__ = "guard_decisions"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True)  # identifiant du clic : pas de double envoi
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    allocations: Mapped[list[Any]] = mapped_column(JSONB)
    rationale: Mapped[str | None] = mapped_column(Text)  # texte de l'IA, jamais envoyé sur la chaîne
    python_status: Mapped[str] = mapped_column(String(16))  # contrôle préliminaire
    python_reasons: Mapped[list[Any]] = mapped_column(JSONB)
    state: Mapped[ChainState] = mapped_column(str_enum(ChainState, "chain_state"))
    chain_status: Mapped[str | None] = mapped_column(String(16))  # décision du programme Rust
    chain_reasons: Mapped[list[Any] | None] = mapped_column(JSONB(none_as_null=True))
    chain_max_asset_bps: Mapped[int | None] = mapped_column(Integer)
    policy_version: Mapped[int | None] = mapped_column(BigInteger)
    decision_hash: Mapped[str | None] = mapped_column(String(64))
    chain_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    program_id: Mapped[str] = mapped_column(String(44))
    policy_address: Mapped[str] = mapped_column(String(44))
    nonce: Mapped[str] = mapped_column(String(20))  # u64 : dépasse BIGINT
    decision_address: Mapped[str | None] = mapped_column(String(44))
    signature: Mapped[str | None] = mapped_column(String(88))
    last_valid_block_height: Mapped[int | None] = mapped_column(BigInteger)
    error: Mapped[str | None] = mapped_column(String(300))

    __table_args__ = (
        CheckConstraint("(state = 'confirmed') = (chain_status IS NOT NULL)", name="confirmed_has_chain_status"),
    )
