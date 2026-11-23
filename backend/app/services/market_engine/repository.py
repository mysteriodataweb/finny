"""Enregistrement des données du moteur dans Neon (historique, macro, actualités).

Idempotent : rejouer le même enregistrement ne crée pas de doublon (ON CONFLICT).
Seules les données déjà validées par le moteur arrivent ici.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db.models import (
    Asset,
    AssetType,
    DataSource,
    EconomicIndicator,
    EconomicObservation,
    FinancialNews,
    MarketData,
    ValidationStatus,
)
from app.services.market_data import INDEX_PROXIES

from .schemas import History, IndicatorValue, NewsItem

logger = logging.getLogger("finny.repository")

# Types Twelve Data (meta.type) connus. Un type inconnu n'est PAS deviné : on n'enregistre pas.
TD_ASSET_TYPES = {"ETF": AssetType.ETF, "Common Stock": AssetType.STOCK, "Index": AssetType.INDEX}


def source_id(session: Session, code: str) -> int:
    sid = session.scalar(select(DataSource.id).where(DataSource.code == code))
    if sid is None:
        raise LookupError(f"Source inconnue en base : {code} (migration appliquée ?)")
    return sid


def upsert_asset(session: Session, *, symbol: str, exchange: str | None, asset_type: AssetType,
                 currency: str | None = None, name: str | None = None) -> int:
    stmt = insert(Asset).values(
        symbol=symbol, exchange=exchange or "", asset_type=asset_type, currency=currency, name=name,
        tracks_index=INDEX_PROXIES.get(symbol, {}).get("index"),
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[Asset.symbol, Asset.exchange],
        set_={"currency": stmt.excluded.currency, "updated_at": datetime.now(timezone.utc)},
    ).returning(Asset.id)
    return session.execute(stmt).scalar_one()


def save_history(session: Session, history: History) -> int:
    """Enregistre les barres validées. Retourne le nombre de lignes envoyées (0 si non enregistrable)."""
    asset_type = TD_ASSET_TYPES.get(history.asset_type or "")
    if asset_type is None or not history.bars:
        logger.info("Historique %s non enregistré (type %r, %d barres)", history.symbol, history.asset_type,
                    len(history.bars))
        return 0
    sid = source_id(session, history.provenance.source)
    asset_id = upsert_asset(session, symbol=history.symbol, exchange=history.exchange, asset_type=asset_type,
                            currency=history.currency)
    rows = [{
        "asset_id": asset_id, "interval": history.interval, "bar_time": bar.time,
        "open": bar.open, "high": bar.high, "low": bar.low, "close": bar.close, "volume": bar.volume,
        "source_id": sid, "retrieved_at": history.provenance.retrieved_at,
        "reference_period_start": bar.time.date(), "reference_period_end": bar.time.date(),
        "validation_status": ValidationStatus.VALIDATED,
    } for bar in history.bars]
    stmt = insert(MarketData).values(rows)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_market_data_asset_id_interval_bar_time_source_id",
        set_={k: stmt.excluded[k] for k in ("open", "high", "low", "close", "volume", "retrieved_at")},
    )
    session.execute(stmt)
    return len(rows)


def save_indicator(session: Session, iv: IndicatorValue, *, frequency: str | None = None,
                   units: str | None = None) -> int:
    sid = source_id(session, iv.provenance.source)
    stmt = insert(EconomicIndicator).values(source_id=sid, code=iv.series_id, title=iv.label, theme=iv.theme,
                                            frequency=frequency, units=units)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_economic_indicators_source_id_code",
        set_={"title": stmt.excluded.title, "theme": stmt.excluded.theme},
    ).returning(EconomicIndicator.id)
    indicator_id = session.execute(stmt).scalar_one()

    rows = [{
        "indicator_id": indicator_id, "observation_date": d, "value": v, "source_id": sid,
        "retrieved_at": iv.provenance.retrieved_at, "reference_period_start": d, "reference_period_end": d,
        "validation_status": ValidationStatus.VALIDATED,
    } for d, v in ((iv.observation_date, iv.value), (iv.previous_date, iv.previous_value)) if d is not None]
    if not rows:
        return 0
    obs = insert(EconomicObservation).values(rows)
    obs = obs.on_conflict_do_update(
        constraint="uq_economic_observations_indicator_id_observation_date",
        set_={"value": obs.excluded.value, "retrieved_at": obs.excluded.retrieved_at},
    )
    session.execute(obs)
    return len(rows)


def save_news(session: Session, items: list[NewsItem]) -> int:
    if not items:
        return 0
    sid = source_id(session, items[0].provenance.source)
    rows = [{
        "source_id": sid, "external_id": n.id, "headline": n.headline, "summary": n.summary, "url": n.url,
        "image_url": n.image_url, "publisher": (n.publisher or "")[:100] or None, "category": n.category,
        "related_symbols": n.related_symbols, "published_at": n.published_at,
        "retrieved_at": n.provenance.retrieved_at, "validation_status": ValidationStatus.VALIDATED,
    } for n in items]
    stmt = insert(FinancialNews).values(rows).on_conflict_do_nothing(
        constraint="uq_financial_news_source_id_external_id")
    session.execute(stmt)
    return len(rows)
