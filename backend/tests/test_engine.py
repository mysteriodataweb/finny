"""Tests du Market Data Engine et de ses routes.

Réseau simulé (httpx.MockTransport) : les réponses sont des FIXTURES de test ayant la forme
des vraies réponses observées, pas des données réelles. Horloge fixe pour des résultats stables.
"""
from datetime import date, datetime, timezone

import httpx
import pytest
from fastapi.testclient import TestClient

from app.services.market_data import FinnhubClient, FredClient, TwelveDataClient
from app.services.market_data.base import ProviderResult
from app.services.market_engine import Freshness, MarketDataEngine
from app.services.market_engine.engine import normalize_td_quote, parse_bar_time, quote_freshness, validate_bar

NOW = datetime(2026, 11, 23, 15, 0, tzinfo=timezone.utc)  # lundi
FRIDAY = date(2026, 11, 20)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def mock(routes: dict):
    """routes : {chemin: corps JSON | callable(request) -> corps}."""
    def handler(request: httpx.Request) -> httpx.Response:
        for path, body in routes.items():
            if request.url.path.endswith(path):
                return httpx.Response(200, json=body(request) if callable(body) else body)
        return httpx.Response(404, json={"error": "route de test inconnue"})
    return httpx.MockTransport(handler)


def td_quote(symbol, close="100.5", is_open=False, day="2026-11-20", ts=1795185000):
    return {"symbol": symbol, "name": f"{symbol} test", "exchange": "NYSE", "currency": "USD", "datetime": day,
            "timestamp": ts, "last_quote_at": ts, "close": close, "previous_close": "99.5", "change": "1",
            "percent_change": "1.005", "volume": "1000", "is_market_open": is_open}


def engine_with(td=None, fh=None, fred=None):
    return MarketDataEngine(
        TwelveDataClient("k", transport=mock(td)) if td is not None else None,
        FinnhubClient("k", transport=mock(fh)) if fh is not None else None,
        FredClient("k", transport=mock(fred)) if fred is not None else None,
        clock=lambda: NOW,
    )


# ------------------------------------------------------------------ fraîcheur
def test_closed_market_recent_close_is_delayed_not_real_time():
    f, note = quote_freshness(False, None, FRIDAY, NOW)
    assert f is Freshness.DELAYED and "clôture du 2026-11-20" in note


def test_old_quote_is_stale():
    f, _ = quote_freshness(False, None, date(2026, 11, 10), NOW)
    assert f is Freshness.STALE


def test_open_market_old_intraday_quote_is_stale():
    f, _ = quote_freshness(True, datetime(2026, 11, 23, 14, 0, tzinfo=timezone.utc), NOW.date(), NOW)
    assert f is Freshness.STALE


def test_open_market_fresh_quote_is_delayed_never_real_time():
    f, _ = quote_freshness(True, datetime(2026, 11, 23, 14, 55, tzinfo=timezone.utc), NOW.date(), NOW)
    assert f is Freshness.DELAYED


def test_no_timestamp_is_unavailable():
    f, _ = quote_freshness(None, None, None, NOW)
    assert f is Freshness.UNAVAILABLE


# ------------------------------------------------------------------ normalisation et validation
def _result(data):
    return ProviderResult("twelvedata", "/quote", data, NOW)


def test_invalid_price_becomes_unavailable_not_zero():
    q = normalize_td_quote("AAPL", td_quote("AAPL", close="0"), _result({}), NOW)
    assert q.price is None and q.provenance.freshness is Freshness.UNAVAILABLE


def test_provider_error_for_one_symbol_becomes_unavailable():
    q = normalize_td_quote("SPX", {"status": "error", "message": "Pro plan"}, _result({}), NOW)
    assert q.price is None and "Pro plan" in q.provenance.note


def test_etf_proxy_is_labelled():
    q = normalize_td_quote("SPY", td_quote("SPY"), _result({}), NOW)
    assert q.tracks_index == "S&P 500" and "pas l'indice" in q.provenance.note


@pytest.mark.parametrize("bar", [
    {"datetime": "2026-11-20", "open": "10", "high": "9", "low": "11", "close": "10"},   # haut < bas
    {"datetime": "2026-11-20", "open": "10", "high": "12", "low": "9", "close": "15"},   # clôture hors bornes
    {"datetime": "2026-11-20", "open": "10", "high": "12", "low": "9", "close": "-1"},   # prix négatif
    {"datetime": "pas-une-date", "close": "10"},
    {"datetime": "2026-11-20", "close": "abc"},
])
def test_incoherent_bars_rejected(bar):
    assert validate_bar(bar) is None


def test_intraday_time_converted_from_exchange_timezone():
    from zoneinfo import ZoneInfo

    t = parse_bar_time("2026-11-20 09:30:00", ZoneInfo("America/New_York"))
    assert t == datetime(2026, 11, 20, 14, 30, tzinfo=timezone.utc)  # 9h30 New York = 14h30 UTC (hiver)


# ------------------------------------------------------------------ moteur
@pytest.mark.anyio
async def test_overview_uses_one_batch_request_for_three_etfs():
    calls = []

    def quote(request):
        calls.append(request.url.params["symbol"])
        return {s: td_quote(s) for s in request.url.params["symbol"].split(",")}

    eng = engine_with(td={"/quote": quote})
    quotes = await eng.overview()
    await eng.aclose()
    assert calls == ["DIA,QQQ,SPY"]
    assert [q.symbol for q in quotes] == ["DIA", "QQQ", "SPY"]
    assert all(q.provenance.source == "twelvedata" and q.price == 100.5 for q in quotes)


@pytest.mark.anyio
async def test_too_many_symbols_refused_to_protect_quota():
    eng = engine_with(td={})
    with pytest.raises(ValueError):
        await eng.quotes(["A", "B", "C", "D", "E", "F"])
    await eng.aclose()


@pytest.mark.anyio
async def test_history_sorted_oldest_first_and_counts_rejected():
    body = {"meta": {"symbol": "SPY", "currency": "USD", "exchange": "NYSE", "type": "ETF",
                     "exchange_timezone": "America/New_York"},
            "values": [{"datetime": "2026-11-20", "open": "1", "high": "2", "low": "1", "close": "1.5", "volume": "5"},
                       {"datetime": "2026-11-19", "open": "1", "high": "1", "low": "2", "close": "1.5"},
                       {"datetime": "2026-11-18", "open": "1", "high": "2", "low": "1", "close": "1.2"}]}
    eng = engine_with(td={"/time_series": body})
    h = await eng.history("spy", "1day", 3)
    await eng.aclose()
    assert [b.time.date().isoformat() for b in h.bars] == ["2026-11-18", "2026-11-20"]
    assert h.rejected_bars == 1 and h.provenance.freshness is Freshness.HISTORICAL


@pytest.mark.anyio
async def test_news_skips_items_without_id_or_headline_and_sorts():
    body = [{"id": 1, "headline": "Ancienne", "datetime": 1795000000, "source": "Reuters", "related": "AAPL, MSFT"},
            {"id": 2, "headline": "", "datetime": 1795300000},
            {"headline": "Sans id", "datetime": 1795300000},
            {"id": 3, "headline": "Récente", "datetime": 1795200000, "source": "CNBC", "related": ""}]
    eng = engine_with(fh={"/news": body})
    items = await eng.market_news(limit=10)
    await eng.aclose()
    assert [n.headline for n in items] == ["Récente", "Ancienne"]
    assert items[1].related_symbols == ["AAPL", "MSFT"]


@pytest.mark.anyio
async def test_indicator_skips_missing_values():
    body = {"observations": [{"date": "2026-10-01", "value": "."}, {"date": "2026-09-01", "value": "4.1"},
                             {"date": "2026-08-01", "value": "4.0"}]}
    eng = engine_with(fred={"/series/observations": body})
    iv = await eng.indicator("UNRATE")
    await eng.aclose()
    assert (iv.value, iv.observation_date) == (4.1, date(2026, 9, 1))
    assert iv.previous_value == 4.0


@pytest.mark.anyio
async def test_missing_provider_reported_as_unavailable():
    from app.services.market_engine import EngineUnavailable

    eng = MarketDataEngine(None, None, None)
    with pytest.raises(EngineUnavailable):
        await eng.overview()


# ------------------------------------------------------------------ routes HTTP
@pytest.fixture
def api(monkeypatch):
    from app import main

    def quote(request):
        syms = request.url.params["symbol"].split(",")
        if "LIMIT" in syms:
            return {"code": 429, "message": "quota", "status": "error"}
        return {s: td_quote(s) for s in syms} if len(syms) > 1 else td_quote(syms[0])

    monkeypatch.setattr(main, "build_engine", lambda s: engine_with(td={"/quote": quote}, fh={"/news": []}))
    monkeypatch.setattr("app.api.deps.get_settings", lambda: type("S", (), {"database_url": None})())
    with TestClient(main.app) as client:
        yield client


def test_route_overview(api):
    r = api.get("/api/market/overview")
    assert r.status_code == 200
    body = r.json()
    assert {q["symbol"] for q in body} == {"SPY", "QQQ", "DIA"}
    assert body[0]["provenance"]["freshness"] == "delayed"


def test_route_rejects_bad_symbol(api):
    assert api.get("/api/market/quotes", params={"symbols": "AAPL;DROP"}).status_code == 422


def test_route_rate_limit_gives_429_with_retry_after(api):
    r = api.get("/api/market/quotes", params={"symbols": "LIMIT"})
    assert r.status_code == 429 and "Retry-After" in r.headers


def test_route_provider_not_configured_gives_503(api):
    r = api.get("/api/economy/indicators")  # FRED non configuré dans ce test
    assert r.status_code == 503


def test_current_session_daily_bar_is_provisional():
    """La barre journalière du jour, marché ouvert, n'est pas une clôture (corrigé après un essai réel)."""
    from zoneinfo import ZoneInfo

    from app.services.market_engine.engine import is_session_open_bar

    ny = ZoneInfo("America/New_York")
    bar = datetime(2026, 11, 23, tzinfo=timezone.utc)                       # séance du lundi 23/11
    assert is_session_open_bar(bar, ny, datetime(2026, 11, 23, 18, 0, tzinfo=timezone.utc))      # 13h New York
    assert not is_session_open_bar(bar, ny, datetime(2026, 11, 23, 21, 30, tzinfo=timezone.utc))  # 16h30 : clôturée
    assert not is_session_open_bar(bar, ny, datetime(2026, 11, 24, 15, 0, tzinfo=timezone.utc))   # lendemain


@pytest.mark.anyio
async def test_history_flags_provisional_last_bar():
    body = {"meta": {"symbol": "NVDA", "type": "Common Stock", "exchange_timezone": "America/New_York"},
            "values": [{"datetime": "2026-11-23", "open": "1", "high": "2", "low": "1", "close": "1.5"},
                       {"datetime": "2026-11-20", "open": "1", "high": "2", "low": "1", "close": "1.2"}]}
    eng = engine_with(td={"/time_series": body})   # horloge fixe : lundi 23/11 15:00 UTC = 10:00 New York
    h = await eng.history("NVDA")
    await eng.aclose()
    assert h.last_bar_provisional and "séance EN COURS" in h.provenance.note
