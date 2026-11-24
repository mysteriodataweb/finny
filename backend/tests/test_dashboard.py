"""Tests de la Phase 7 : recherche, secteurs, watchlist (Finnhub simulé, base SQLite en mémoire)."""
import asyncio
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import Base, Watchlist, WatchlistItem
from app.services import watchlist as wl
from app.services.market_data import SECTOR_ETFS
from app.services.market_engine import Freshness
from app.services.simulator.service import SimulatorError
from tests.test_engine import NOW, engine_with
from tests.test_simulator import TABLES

KNOWN = {"AAPL": 190.0, "MSFT": 410.0, **{s: 50.0 + i for i, s in enumerate(SECTOR_ETFS)}}
FRESH_TS = int((NOW - timedelta(minutes=5)).timestamp())


def fh_quote(request):
    sym = request.url.params["symbol"]
    if sym == "OLD":
        return {"c": 10, "d": 0, "dp": 0, "pc": 10, "t": int((NOW - timedelta(days=30)).timestamp())}
    if sym not in KNOWN:
        return {"c": 0, "d": None, "dp": None, "h": 0, "l": 0, "o": 0, "pc": 0, "t": 0}  # symbole inconnu
    price = KNOWN[sym]
    return {"c": price, "d": 1.0, "dp": 1.0 / (price - 1) * 100, "pc": price - 1, "t": FRESH_TS}


SEARCH = {"count": 4, "result": [
    {"description": "APPLE INC", "displaySymbol": "AAPL", "symbol": "AAPL", "type": "Common Stock"},
    {"description": "APPLE INC", "displaySymbol": "AAPL.MX", "symbol": "AAPL.MX", "type": "Common Stock"},
    {"description": "APPLE HOSPITALITY REIT", "displaySymbol": "APLE", "symbol": "APLE", "type": "REIT"},
    {"nonsense": True},
]}


def engine():
    return engine_with(fh={"/quote": fh_quote, "/search": SEARCH})


def run(coro):
    return asyncio.run(coro)


def test_finnhub_quote_normalised_never_real_time():
    quotes = run(engine().light_quotes(["aapl", "ZZZZ", "OLD"]))
    by = {q.symbol: q for q in quotes}
    assert by["AAPL"].price == 190.0 and by["AAPL"].provenance.freshness is Freshness.DELAYED
    assert by["ZZZZ"].price is None and by["ZZZZ"].provenance.freshness is Freshness.UNAVAILABLE
    assert by["OLD"].provenance.freshness is Freshness.STALE


def test_sectors_are_labelled_etfs():
    sectors = run(engine().sectors())
    assert len(sectors) == 11 and {s.quote.symbol for s in sectors} == set(SECTOR_ETFS)
    assert next(s for s in sectors if s.quote.symbol == "XLK").sector == "Technologie"


def test_search_filters_foreign_listings_and_bad_rows():
    results = run(engine().search("apple"))
    assert [r.symbol for r in results] == ["AAPL", "APLE"] and results[0].type == "Common Stock"
    assert [r.symbol for r in run(engine().search("apple", us_only=False))] == ["AAPL", "AAPL.MX", "APLE"]


# ------------------------------------------------------------------ watchlist
@pytest.fixture
def factory():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng, tables=TABLES + [Watchlist.__table__, WatchlistItem.__table__])
    return sessionmaker(bind=eng, expire_on_commit=False)


def test_watchlist_add_remove_and_validation(factory):
    with factory() as s:
        assert run(wl.add(s, engine(), "aapl", "Apple Inc")) == ["AAPL"]
        assert run(wl.add(s, engine(), "AAPL")) == ["AAPL"]          # pas de doublon
        with pytest.raises(SimulatorError):
            run(wl.add(s, engine(), "ZZZZ"))                          # symbole sans cotation : refusé
        assert wl.remove(s, "aapl") == []


def test_watchlist_limit(factory, monkeypatch):
    monkeypatch.setattr(wl, "MAX_ITEMS", 1)
    with factory() as s:
        run(wl.add(s, engine(), "AAPL"))
        with pytest.raises(SimulatorError):
            run(wl.add(s, engine(), "MSFT"))


@pytest.fixture
def api(monkeypatch, factory):
    from app import main
    from app.api import deps

    monkeypatch.setattr(main, "build_engine", lambda s: engine())

    def db():
        with factory() as s, s.begin():
            yield s

    main.app.dependency_overrides[deps.get_db] = db
    with TestClient(main.app) as client:
        yield client
    main.app.dependency_overrides.clear()


def test_routes(api):
    assert api.get("/api/market/search", params={"q": "apple"}).json()[0]["symbol"] == "AAPL"
    assert api.get("/api/market/search", params={"q": ""}).status_code == 422
    assert len(api.get("/api/market/sectors").json()) == 11
    r = api.post("/api/watchlist", json={"symbol": "msft", "name": "Microsoft"})
    assert r.status_code == 201 and r.json()[0]["quote"]["price"] == 410.0 and r.json()[0]["name"] == "Microsoft"
    assert api.post("/api/watchlist", json={"symbol": "ZZZZ"}).status_code == 422
    assert api.get("/api/watchlist/symbols").json() == ["MSFT"]
    assert api.delete("/api/watchlist/MSFT").status_code == 204
    assert api.get("/api/watchlist").json() == []

