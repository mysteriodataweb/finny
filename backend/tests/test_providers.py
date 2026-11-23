"""Tests unitaires des clients fournisseurs.

Le réseau est remplacé par httpx.MockTransport : les réponses ci-dessous sont des
FIXTURES DE TEST (forme copiée des vraies réponses observées), pas des données réelles.
Le test avec les vraies API est le script scripts/check_providers.py.
"""
from datetime import date

import httpx
import pytest

from app.services.market_data import (
    AccessDeniedError,
    FinnhubClient,
    FredClient,
    ProviderError,
    RateLimitError,
    TwelveDataClient,
)
from app.services.market_data.base import RateLimiter, TTLCache


@pytest.fixture
def anyio_backend():
    return "asyncio"


def transport(handler, calls: list | None = None):
    def _handle(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        return handler(request)

    return httpx.MockTransport(_handle)


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


# ------------------------------------------------------------------ base : limite et cache
def test_rate_limiter_blocks_then_releases():
    clock = FakeClock()
    rl = RateLimiter(2, 60, clock=clock)
    rl.acquire("x")
    rl.acquire("x")
    with pytest.raises(RateLimitError) as exc:
        rl.acquire("x")
    assert 0 < exc.value.retry_after <= 60
    clock.t = 61
    rl.acquire("x")  # la fenêtre a glissé


def test_missing_key_rejected():
    with pytest.raises(ValueError):
        TwelveDataClient("   ")


@pytest.mark.anyio
async def test_cache_avoids_second_call():
    calls: list = []
    t = transport(lambda r: httpx.Response(200, json={"symbol": "AAPL", "close": "1"}), calls)
    async with TwelveDataClient("k", transport=t) as td:
        first = await td.quote("aapl")
        second = await td.quote("AAPL")
    assert len(calls) == 1
    assert first.from_cache is False and second.from_cache is True
    assert second.as_dict()["source"] == "twelvedata"


@pytest.mark.anyio
async def test_cache_expires():
    clock = FakeClock()
    calls: list = []
    t = transport(lambda r: httpx.Response(200, json={"symbol": "AAPL"}), calls)
    async with TwelveDataClient("k", transport=t, cache=TTLCache(clock=clock)) as td:
        await td.quote("AAPL")
        clock.t = 61  # TTL des cotations = 60 s
        await td.quote("AAPL")
    assert len(calls) == 2


@pytest.mark.anyio
async def test_api_key_sent_but_never_in_result():
    calls: list = []
    t = transport(lambda r: httpx.Response(200, json={"ok": True}), calls)
    async with TwelveDataClient("  secret-key  ", transport=t) as td:
        res = await td.quote("AAPL")
    assert calls[0].url.params["apikey"] == "secret-key"  # espaces retirés
    assert "secret-key" not in str(res.as_dict())


@pytest.mark.anyio
async def test_network_error_wrapped():
    def boom(request):
        raise httpx.ConnectError("down")

    async with FredClient("k", transport=transport(boom)) as fred:
        with pytest.raises(ProviderError):
            await fred.observations("UNRATE")


@pytest.mark.anyio
async def test_http_429_is_rate_limit():
    async with FinnhubClient("k", transport=transport(lambda r: httpx.Response(429))) as fh:
        with pytest.raises(RateLimitError):
            await fh.market_news()


# ------------------------------------------------------------------ Twelve Data
@pytest.mark.anyio
async def test_twelvedata_plan_error_in_body_is_access_denied():
    body = {"code": 404, "message": "This symbol is available starting with the Pro or Venture plan.", "status": "error"}
    async with TwelveDataClient("k", transport=transport(lambda r: httpx.Response(200, json=body))) as td:
        with pytest.raises(AccessDeniedError):
            await td.quote("SPX")


@pytest.mark.anyio
async def test_twelvedata_error_not_cached():
    calls: list = []
    body = {"code": 400, "message": "invalid", "status": "error"}
    async with TwelveDataClient("k", transport=transport(lambda r: httpx.Response(200, json=body), calls)) as td:
        for _ in range(2):
            with pytest.raises(ProviderError):
                await td.quote("XXX")
    assert len(calls) == 2


@pytest.mark.anyio
async def test_twelvedata_validates_interval():
    async with TwelveDataClient("k", transport=transport(lambda r: httpx.Response(200, json={}))) as td:
        with pytest.raises(ValueError):
            await td.time_series("AAPL", interval="3day")


# ------------------------------------------------------------------ Finnhub
@pytest.mark.anyio
async def test_finnhub_unknown_symbol_zeros_are_not_a_price():
    zeros = {"c": 0, "d": None, "dp": None, "h": 0, "l": 0, "o": 0, "pc": 0, "t": 0}
    async with FinnhubClient("k", transport=transport(lambda r: httpx.Response(200, json=zeros))) as fh:
        with pytest.raises(ProviderError):
            await fh.quote("NOPE")


@pytest.mark.anyio
async def test_finnhub_403_is_access_denied():
    resp = httpx.Response(403, json={"error": "You don't have access to this resource."})
    async with FinnhubClient("k", transport=transport(lambda r: resp)) as fh:
        with pytest.raises(AccessDeniedError):
            await fh.company_profile("AAPL")


@pytest.mark.anyio
async def test_finnhub_company_news_params():
    calls: list = []
    async with FinnhubClient("k", transport=transport(lambda r: httpx.Response(200, json=[]), calls)) as fh:
        await fh.company_news("aapl", date(2026, 11, 1), date(2026, 11, 3))
        with pytest.raises(ValueError):
            await fh.company_news("AAPL", date(2026, 11, 3), date(2026, 11, 1))
    p = calls[0].url.params
    assert (p["symbol"], p["from"], p["to"], p["token"]) == ("AAPL", "2026-11-01", "2026-11-03", "k")


# ------------------------------------------------------------------ FRED
@pytest.mark.anyio
async def test_fred_missing_value_becomes_none():
    body = {"observations": [{"date": "2026-10-01", "value": "4.1"}, {"date": "2026-09-01", "value": "."}]}
    async with FredClient("k", transport=transport(lambda r: httpx.Response(200, json=body))) as fred:
        res = await fred.observations("UNRATE", limit=2)
    assert res.data["observations"] == [{"date": "2026-10-01", "value": 4.1}, {"date": "2026-09-01", "value": None}]


@pytest.mark.anyio
async def test_fred_error_message():
    body = {"error_code": 400, "error_message": "Bad Request. The series does not exist."}
    async with FredClient("k", transport=transport(lambda r: httpx.Response(400, json=body))) as fred:
        with pytest.raises(ProviderError):
            await fred.series_info("NOPE")


@pytest.mark.anyio
async def test_empty_news_not_cached():
    """Finnhub renvoie parfois une liste vide ponctuellement : elle ne doit pas rester en cache."""
    calls: list = []
    async with FinnhubClient("k", transport=transport(lambda r: httpx.Response(200, json=[]), calls)) as fh:
        await fh.market_news()
        await fh.market_news()
    assert len(calls) == 2


def test_log_filter_masks_keys():
    from app.logging_utils import RedactSecretsFilter

    f = RedactSecretsFilter(["supersecretvalue"])
    line = 'GET https://finnhub.io/api/v1/news?category=general&token=abc123 apikey=xyz "supersecretvalue"'
    out = f.redact(line)
    assert "abc123" not in out and "xyz" not in out and "supersecretvalue" not in out
    assert "token=***" in out and "category=general" in out
