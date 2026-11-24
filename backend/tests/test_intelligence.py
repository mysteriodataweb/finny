"""Tests de la Phase 5c : détection des mouvements, calendrier des résultats, alertes.

Séries de prix et réponses fournisseur = FIXTURES de test construites à la main (forme des vraies
réponses), pas des données de marché réelles. Les alertes sont testées sur SQLite en mémoire
(table créée à partir des modèles) : aucune base réelle n'est touchée.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import AlertCondition, AlertStatus, Base, MarketAlert, User
from app.services import alerts as svc
from app.services.analysis.movements import SignalKind, Thresholds, analyze_movements
from app.services.market_data import TwelveDataClient
from app.services.market_data.base import RateLimiter
from app.services.market_engine import Freshness, MarketDataEngine, Provenance, Quote
from tests.test_engine import NOW, engine_with, mock, td_quote


@pytest.fixture
def anyio_backend():
    return "asyncio"


def calm_series(n=40, start=100.0, step=0.003):
    """Alternance régulière +0,3 % / −0,3 % : volatilité faible et stable."""
    closes = [start]
    for i in range(n - 1):
        closes.append(closes[-1] * (1 + (step if i % 2 == 0 else -step)))
    return closes


def kinds(analysis):
    return {s.kind for s in analysis.signals}


# ------------------------------------------------------------------ détection (pur Python)
def test_calm_series_has_no_signal():
    a = analyze_movements(calm_series())
    assert a.signals == [] and a.zscore is not None and abs(a.last_change_pct) < 1


def test_large_gain_and_unusual_move_detected():
    closes = calm_series() + [calm_series()[-1] * 1.05]
    a = analyze_movements(closes)
    assert a.last_change_pct == 5.0
    assert {SignalKind.LARGE_GAIN, SignalKind.UNUSUAL_MOVE} <= kinds(a)
    gain = next(s for s in a.signals if s.kind is SignalKind.LARGE_GAIN)
    assert gain.severity == "medium" and "+5,00 %" in gain.message


def test_large_loss_high_severity_beyond_twice_threshold():
    closes = calm_series() + [calm_series()[-1] * 0.92]
    a = analyze_movements(closes)
    loss = next(s for s in a.signals if s.kind is SignalKind.LARGE_LOSS)
    assert loss.severity == "high" and a.last_change_pct == -8.0


def test_small_move_can_be_unusual_for_a_calm_asset():
    """+1,5 % n'atteint pas le seuil de 3 %, mais c'est 5× la dispersion habituelle de cet actif."""
    closes = calm_series() + [calm_series()[-1] * 1.015]
    a = analyze_movements(closes)
    assert kinds(a) >= {SignalKind.UNUSUAL_MOVE}
    assert SignalKind.LARGE_GAIN not in kinds(a)


def test_volatility_spike_detected():
    closes = calm_series(40)
    for i in range(5):  # 5 dernières séances : ±2 %
        closes.append(closes[-1] * (1.02 if i % 2 == 0 else 0.98))
    a = analyze_movements(closes)
    assert SignalKind.VOLATILITY_SPIKE in kinds(a) and a.volatility_ratio > 1.8


def test_volatility_drop_detected():
    closes = calm_series(40, step=0.02)
    for i in range(5):
        closes.append(closes[-1] * (1.001 if i % 2 == 0 else 0.999))
    a = analyze_movements(closes)
    assert SignalKind.VOLATILITY_DROP in kinds(a)


def test_short_history_gives_no_statistical_signal_but_keeps_large_move():
    a = analyze_movements([100, 101, 106])
    assert a.zscore is None and a.volatility_ratio is None
    assert kinds(a) == {SignalKind.LARGE_GAIN}  # le seuil absolu reste applicable
    assert "insuffisante" in a.note


def test_no_data_no_signal():
    a = analyze_movements([])
    assert a.signals == [] and a.last_change_pct is None and a.bars == 0


def test_reference_excludes_the_analysed_day():
    """Si le dernier jour était inclus dans la référence, il diluerait son propre score z."""
    closes = calm_series() + [calm_series()[-1] * 1.05]
    a = analyze_movements(closes, Thresholds(zscore=10))
    assert a.zscore > 10


# ------------------------------------------------------------------ moteur
def ts_body(closes, start=date(2026, 8, 3)):
    values, d = [], start
    for c in closes:
        values.append({"datetime": d.isoformat(), "open": f"{c}", "high": f"{c * 1.01}", "low": f"{c * 0.99}",
                       "close": f"{c}", "volume": "1000"})
        d += timedelta(days=1)
    return {"meta": {"symbol": "X", "currency": "USD", "exchange_timezone": "America/New_York", "type": "ETF"},
            "values": list(reversed(values)), "status": "ok"}  # Twelve Data : plus récente d'abord


@pytest.mark.anyio
async def test_engine_movement_report_has_provenance_and_signals():
    closes = calm_series() + [calm_series()[-1] * 1.05]
    eng = engine_with(td={"/time_series": ts_body(closes)})
    report = await eng.movement("spy")
    assert report.symbol == "SPY" and report.tracks_index == "S&P 500"
    assert report.available and report.last_change_pct == 5.0
    assert report.provenance.source == "twelvedata" and report.provenance.freshness is Freshness.HISTORICAL
    assert {s.kind for s in report.signals} >= {"large_gain", "unusual_move"}


@pytest.mark.anyio
async def test_scan_keeps_credit_reserve_and_sorts_signals_first():
    """Limite de 5 crédits, réserve de 3 : 2 analyses, la 3e est reportée (jamais inventée)."""
    closes_calm = calm_series()
    closes_move = calm_series() + [calm_series()[-1] * 0.95]

    def series(request):
        return ts_body(closes_move if request.url.params["symbol"] == "NVDA" else closes_calm)

    td = TwelveDataClient("k", transport=mock({"/time_series": series}), rate_limiter=RateLimiter(5, 60))
    eng = MarketDataEngine(td, None, None, clock=lambda: NOW)
    reports = await eng.scan_movements(["AAPL", "NVDA", "MSFT"])
    assert [r.symbol for r in reports] == ["NVDA", "AAPL", "MSFT"]
    deferred = reports[-1]
    assert not deferred.available and deferred.deferred and deferred.signals == []
    assert deferred.provenance.freshness is Freshness.UNAVAILABLE and "reportée" in deferred.note
    assert td.remaining_credits() == 3  # la réserve est intacte pour l'affichage

    # Données en cache : aucun crédit consommé, donc pas de report pour AAPL et NVDA.
    again = await eng.scan_movements(["AAPL", "NVDA"])
    assert all(r.available for r in again) and td.remaining_credits() == 3


@pytest.mark.anyio
async def test_scan_survives_provider_quota_error():
    def series(request):
        if request.url.params["symbol"] == "MSFT":
            return {"code": 429, "message": "quota", "status": "error"}
        return ts_body(calm_series())

    eng = engine_with(td={"/time_series": series})
    reports = await eng.scan_movements(["AAPL", "MSFT"])
    msft = next(r for r in reports if r.symbol == "MSFT")
    assert not msft.available and not msft.deferred and "réessayer" in msft.note
    assert next(r for r in reports if r.symbol == "AAPL").available


def test_rate_limiter_counts_credits():
    t = [0.0]
    rl = RateLimiter(7, 60, clock=lambda: t[0])
    rl.acquire("x", cost=3)
    assert rl.remaining() == 4
    t[0] = 10
    rl.acquire("x", cost=4)
    assert rl.remaining() == 0 and rl.retry_after(1) == 50  # les 3 premiers crédits expirent à t=60
    assert rl.retry_after(4) == 60                          # il faut aussi attendre l'expiration de ceux de t=10
    with pytest.raises(Exception):
        rl.acquire("x")
    with pytest.raises(ValueError):
        rl.acquire("x", cost=8)
    t[0] = 60
    assert rl.remaining() == 3


@pytest.mark.anyio
async def test_batch_quote_costs_one_credit_per_symbol():
    td = TwelveDataClient("k", transport=mock({"/quote": lambda r: {s: td_quote(s) for s in r.url.params["symbol"].split(",")}}))
    await td.quotes(["SPY", "QQQ", "DIA"])
    assert td.remaining_credits() == 4
    await td.quotes(["SPY", "QQQ", "DIA"])  # cache : gratuit
    assert td.remaining_credits() == 4


@pytest.mark.anyio
async def test_scan_rejects_too_many_symbols():
    eng = engine_with(td={})
    with pytest.raises(ValueError):
        await eng.scan_movements([f"S{i}" for i in range(9)])


EARNINGS = {"earningsCalendar": [
    {"date": "2026-11-26", "epsActual": None, "epsEstimate": 1.25, "hour": "amc", "quarter": 3,
     "revenueActual": None, "revenueEstimate": 54000000000, "symbol": "NVDA", "year": 2026},
    {"date": "2026-11-25", "epsActual": 0.5, "epsEstimate": 0.45, "hour": "bmo", "quarter": 4,
     "revenueActual": 1000000, "revenueEstimate": 900000, "symbol": "zzz", "year": 2026},
    {"date": "pas-une-date", "symbol": "BAD"},
    {"date": "2026-11-27", "symbol": "", "hour": "amc"},
    {"date": "2026-11-27", "symbol": "AAPL", "hour": "weird", "epsEstimate": "."},
]}


@pytest.mark.anyio
async def test_earnings_normalised_sorted_and_invalid_rows_dropped():
    eng = engine_with(fh={"/calendar/earnings": EARNINGS})
    events = await eng.earnings(date(2026, 11, 24), date(2026, 12, 8))
    assert [e.symbol for e in events] == ["ZZZ", "NVDA", "AAPL"]
    nvda = events[1]
    assert nvda.hour == "amc" and nvda.eps_actual is None and nvda.eps_estimate == 1.25 and nvda.quarter == 3
    assert events[2].hour is None and events[2].eps_estimate is None  # valeurs non reconnues -> None
    assert nvda.provenance.source == "finnhub"


@pytest.mark.anyio
async def test_earnings_symbol_filter():
    eng = engine_with(fh={"/calendar/earnings": EARNINGS})
    events = await eng.earnings(date(2026, 11, 24), date(2026, 12, 8), ["nvda", "MSFT"])
    assert [e.symbol for e in events] == ["NVDA"]


# ------------------------------------------------------------------ alertes : règle pure
def quote(price=100.0, change_pct=1.0, freshness=Freshness.DELAYED):
    return Quote(symbol="AAPL", price=price, change_percent=change_pct,
                 provenance=Provenance(source="twelvedata", retrieved_at=NOW, market_time=NOW, freshness=freshness))


@pytest.mark.parametrize("condition,threshold,q,expected", [
    (AlertCondition.PRICE_ABOVE, 100, quote(price=100), True),
    (AlertCondition.PRICE_ABOVE, 100.01, quote(price=100), False),
    (AlertCondition.PRICE_BELOW, 99, quote(price=100), False),
    (AlertCondition.PRICE_BELOW, 100, quote(price=99.5), True),
    (AlertCondition.CHANGE_PCT_UP, 3, quote(change_pct=3.2), True),
    (AlertCondition.CHANGE_PCT_UP, 3, quote(change_pct=-4), False),
    (AlertCondition.CHANGE_PCT_DOWN, 3, quote(change_pct=-3), True),
    (AlertCondition.CHANGE_PCT_DOWN, 3, quote(change_pct=2.9), False),
])
def test_evaluate_rules(condition, threshold, q, expected):
    assert svc.evaluate(condition, threshold, q).triggered is expected


@pytest.mark.parametrize("freshness", [Freshness.STALE, Freshness.UNAVAILABLE])
def test_evaluate_never_decides_on_unusable_quote(freshness):
    result = svc.evaluate(AlertCondition.PRICE_ABOVE, 1, quote(price=500, freshness=freshness))
    assert result.triggered is None and "non évaluée" in result.reason


def test_evaluate_missing_value_gives_no_decision():
    assert svc.evaluate(AlertCondition.PRICE_BELOW, 1, quote(price=None)).triggered is None


# ------------------------------------------------------------------ alertes : base (SQLite en mémoire)
@pytest.fixture
def session_factory():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=__import__("sqlalchemy.pool", fromlist=["StaticPool"]).StaticPool)
    Base.metadata.create_all(engine, tables=[User.__table__, MarketAlert.__table__])
    return sessionmaker(bind=engine, expire_on_commit=False)


def test_alert_limits(session_factory, monkeypatch):
    monkeypatch.setattr(svc, "MAX_ALERT_SYMBOLS", 2)  # valeur réduite pour le test
    with session_factory() as s:
        svc.create_alert(s, "aapl", AlertCondition.PRICE_ABOVE, Decimal("200"))
        svc.create_alert(s, "AAPL", AlertCondition.PRICE_BELOW, Decimal("150"))
        svc.create_alert(s, "MSFT", AlertCondition.CHANGE_PCT_DOWN, Decimal("3"))
        with pytest.raises(svc.AlertLimitError):
            svc.create_alert(s, "NVDA", AlertCondition.PRICE_ABOVE, Decimal("1"))
        with pytest.raises(ValueError):
            svc.create_alert(s, "AAPL", AlertCondition.PRICE_ABOVE, Decimal("0"))


def fh_alert_quote(price=250.0, days_old=0):
    """Cotation Finnhub de test (c cours, dp variation %, t horodatage)."""
    ts = int((NOW - timedelta(days=days_old, minutes=5)).timestamp())
    return lambda r: {"c": price, "d": 1.0, "dp": 1.0, "pc": price - 1, "t": ts}


@pytest.mark.anyio
async def test_check_alerts_triggers_once_with_provenance(session_factory):
    eng = engine_with(td={}, fh={"/quote": fh_alert_quote(250.0)})
    with session_factory() as s:
        hit = svc.create_alert(s, "AAPL", AlertCondition.PRICE_ABOVE, Decimal("200"))
        miss = svc.create_alert(s, "MSFT", AlertCondition.PRICE_BELOW, Decimal("100"))
        fired, remarks = await svc.check_alerts(s, eng, NOW)
        assert fired == [hit] and remarks == []
        assert hit.status is AlertStatus.TRIGGERED and hit.triggered_value == Decimal("250")
        assert hit.triggered_source == "finnhub" and hit.triggered_market_time is not None
        assert miss.status is AlertStatus.ACTIVE and miss.last_checked_at == NOW
        fired_again, _ = await svc.check_alerts(s, eng, NOW)
        assert fired_again == []  # pas de redéclenchement tant qu'elle n'est pas réarmée
        svc.rearm_alert(s, hit)
        assert hit.status is AlertStatus.ACTIVE and hit.triggered_value is None


@pytest.mark.anyio
async def test_check_alerts_stale_quote_does_not_trigger(session_factory):
    eng = engine_with(td={}, fh={"/quote": fh_alert_quote(250.0, days_old=30)})  # > 5 jours : périmé
    with session_factory() as s:
        alert = svc.create_alert(s, "AAPL", AlertCondition.PRICE_ABOVE, Decimal("200"))
        fired, remarks = await svc.check_alerts(s, eng, NOW)
        assert fired == [] and alert.status is AlertStatus.ACTIVE and "stale" in remarks[0]


# ------------------------------------------------------------------ routes HTTP
@pytest.fixture
def api(monkeypatch, session_factory):
    from app import main
    from app.api import deps

    closes = calm_series() + [calm_series()[-1] * 1.05]

    def quote_route(request):
        syms = request.url.params["symbol"].split(",")
        return {s: td_quote(s, close="250") for s in syms} if len(syms) > 1 else td_quote(syms[0], close="250")

    monkeypatch.setattr(main, "build_engine", lambda s: engine_with(
        td={"/time_series": ts_body(closes), "/quote": quote_route},
        fh={"/calendar/earnings": EARNINGS, "/quote": fh_alert_quote(250.0)}))

    def db():
        with session_factory() as s, s.begin():
            yield s

    main.app.dependency_overrides[deps.get_db] = db
    with TestClient(main.app) as client:
        yield client
    main.app.dependency_overrides.clear()


def test_route_movements_default_and_explicit(api):
    r = api.get("/api/intelligence/movements", params={"symbols": "SPY,NVDA"})
    assert r.status_code == 200
    body = r.json()
    assert {m["symbol"] for m in body} == {"SPY", "NVDA"} and body[0]["signals"]
    assert api.get("/api/intelligence/movements").status_code == 200
    assert api.get("/api/intelligence/movements", params={"symbols": "A;B"}).status_code == 422


def test_route_earnings_scopes(api):
    followed = api.get("/api/intelligence/earnings").json()
    assert [e["symbol"] for e in followed] == ["NVDA", "AAPL"]  # ZZZ n'est pas suivi
    everything = api.get("/api/intelligence/earnings", params={"scope": "all"}).json()
    assert len(everything) == 3
    assert api.get("/api/intelligence/earnings", params={"days": 99}).status_code == 422


def test_route_alerts_crud_and_check(api):
    created = api.post("/api/alerts", json={"symbol": "aapl", "condition": "price_above", "threshold": 200})
    assert created.status_code == 201
    alert = created.json()
    assert alert["symbol"] == "AAPL" and alert["status"] == "active" and alert["description"] == "cours ≥ 200"
    assert api.post("/api/alerts", json={"symbol": "AAPL", "condition": "price_above", "threshold": -1}).status_code == 422
    assert api.post("/api/alerts", json={"symbol": "AAPL", "condition": "nope", "threshold": 1}).status_code == 422

    check = api.post("/api/alerts/check").json()
    assert [a["id"] for a in check["triggered"]] == [alert["id"]]
    assert check["triggered"][0]["triggered_value"] == 250.0

    listed = api.get("/api/alerts").json()
    assert listed[0]["status"] == "triggered"
    assert api.post(f"/api/alerts/{alert['id']}/rearm").json()["status"] == "active"
    assert api.delete(f"/api/alerts/{alert['id']}").status_code == 204
    assert api.get("/api/alerts").json() == []
    assert api.delete(f"/api/alerts/{alert['id']}").status_code == 404


def test_route_alerts_without_database_gives_503(monkeypatch):
    from app import main

    monkeypatch.setattr(main, "build_engine", lambda s: engine_with(td={}))
    monkeypatch.setattr("app.api.deps.get_settings", lambda: type("S", (), {"database_url": None})())
    with TestClient(main.app) as client:
        r = client.get("/api/alerts")
    assert r.status_code == 503 and "DATABASE_URL" in r.json()["detail"]


@pytest.mark.anyio
async def test_check_alerts_uses_no_twelve_data_credit(session_factory):
    """Corrigé après la vérification en production : la vérification des alertes ne concurrence plus l'affichage."""
    limiter = RateLimiter(7, 60)
    td = TwelveDataClient("k", transport=mock({}), rate_limiter=limiter)
    from app.services.market_data import FinnhubClient

    fh = FinnhubClient("k", transport=mock({"/quote": fh_alert_quote(250.0)}))
    eng = MarketDataEngine(td, fh, None, clock=lambda: NOW)
    with session_factory() as s:
        alert = svc.create_alert(s, "AAPL", AlertCondition.PRICE_ABOVE, Decimal("200"))
        fired, _ = await svc.check_alerts(s, eng, NOW)
        assert fired == [alert] and limiter.remaining() == 7


# ------------------------------------------------------------------ outils de l'agent
def test_agent_movements_tool_returns_computed_signals_compactly():
    import asyncio
    import json

    from app.services.ai.tools import ToolContext, execute_tool, serialize_result

    closes = calm_series() + [calm_series()[-1] * 1.05]
    eng = engine_with(td={"/time_series": ts_body(closes)})
    result = asyncio.run(execute_tool(ToolContext(eng, None), "get_market_movements", json.dumps({"symbols": ["nvda"]})))
    assert result["ok"] is True
    row = result["data"][0]
    assert row["symbol"] == "NVDA" and row["last_change_pct"] == 5.0 and row["signals"]
    assert len(serialize_result(result)) < 3500

    bad = asyncio.run(execute_tool(ToolContext(eng, None), "get_market_movements", json.dumps({"symbols": "NVDA"})))
    assert bad["ok"] is False


def test_agent_earnings_tool_filters_and_labels_estimates():
    import asyncio
    import json

    from app.services.ai.tools import ToolContext, execute_tool

    eng = engine_with(fh={"/calendar/earnings": EARNINGS})
    result = asyncio.run(execute_tool(ToolContext(eng, None), "get_earnings_calendar",
                                      json.dumps({"symbols": ["NVDA"], "days": 99})))
    assert result["ok"] is True and [e["symbol"] for e in result["data"]] == ["NVDA"]
    assert result["to"] == "2026-12-23"  # days ramené à 30
    assert "estimations" in result["note"]
