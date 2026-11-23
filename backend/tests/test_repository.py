"""Enregistrement du moteur dans Neon — transaction ANNULÉE à la fin de chaque test.

Les valeurs ci-dessous sont des FIXTURES de test (symbole fictif ZZTEST), pas des données réelles.
"""
from datetime import date, datetime, timezone

from sqlalchemy import func, select

from app.db.models import Asset, EconomicObservation, FinancialNews, MarketData, ValidationStatus
from app.services.market_engine import Bar, Freshness, History, IndicatorValue, NewsItem, Provenance
from app.services.market_engine import repository
from tests.test_db import db, requires_db  # noqa: F401  (fixture réutilisée)

NOW = datetime(2026, 11, 23, 15, 0, tzinfo=timezone.utc)


def prov(source, freshness=Freshness.HISTORICAL):
    return Provenance(source=source, retrieved_at=NOW, freshness=freshness)


def history(asset_type="ETF", closes=(10.0, 11.0)):
    bars = [Bar(time=datetime(2026, 11, 18 + i, tzinfo=timezone.utc), open=c, high=c + 1, low=c - 1, close=c)
            for i, c in enumerate(closes)]
    return History(symbol="ZZTEST", interval="1day", currency="USD", exchange="TEST", asset_type=asset_type,
                   bars=bars, provenance=prov("twelvedata"))


@requires_db
def test_save_history_is_idempotent_and_updates(db):
    assert repository.save_history(db, history()) == 2
    repository.save_history(db, history(closes=(10.0, 12.0)))  # 2e passage : mise à jour, pas de doublon
    rows = db.execute(select(MarketData.close, MarketData.validation_status)
                      .join(Asset, Asset.id == MarketData.asset_id).where(Asset.symbol == "ZZTEST")
                      .order_by(MarketData.bar_time)).all()
    assert [float(r.close) for r in rows] == [10.0, 12.0]
    assert all(r.validation_status is ValidationStatus.VALIDATED for r in rows)


@requires_db
def test_unknown_asset_type_is_not_guessed(db):
    assert repository.save_history(db, history(asset_type="Mystery")) == 0
    assert db.scalar(select(func.count()).select_from(Asset).where(Asset.symbol == "ZZTEST")) == 0


@requires_db
def test_save_indicator_stores_both_observations(db):
    iv = IndicatorValue(series_id="ZZTEST_SERIES", theme="Test", label="Série de test", value=4.1,
                        observation_date=date(2026, 9, 1), previous_value=4.0, previous_date=date(2026, 8, 1),
                        provenance=prov("fred"))
    assert repository.save_indicator(db, iv) == 2
    repository.save_indicator(db, iv)
    assert db.scalar(select(func.count()).select_from(EconomicObservation)
                     .where(EconomicObservation.observation_date.in_([date(2026, 9, 1), date(2026, 8, 1)]))) >= 2


@requires_db
def test_save_news_ignores_duplicates(db):
    item = NewsItem(id="zztest-1", headline="Titre de test", publisher="Test", related_symbols=["ZZTEST"],
                    published_at=NOW, provenance=prov("finnhub", Freshness.DELAYED))
    repository.save_news(db, [item])
    repository.save_news(db, [item])
    assert db.scalar(select(func.count()).select_from(FinancialNews)
                     .where(FinancialNews.external_id == "zztest-1")) == 1
