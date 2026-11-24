"""Tests de la Phase 9 : authentification et rapport quotidien (fournisseurs simulés, SQLite en mémoire)."""
import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.models import Base, DailyReport, MarketAlert, ReportStatus
from app.services.ai.llm import LLMReply
from app.services.auth import AuthNotConfigured, AuthPolicy
from app.services.reporting import daily
from app.services.telegram.bot import FinnyTelegram, TelegramDeps
from tests.test_agent import ScriptedLLM
from tests.test_engine import engine_with
from tests.test_intelligence import EARNINGS, calm_series, ts_body
from tests.test_simulator import TABLES, quote_route
from tests.test_telegram_voice import FakeBot

KEY = "k" * 40


def run(coro):
    return asyncio.run(coro)


# ------------------------------------------------------------------ authentification (règles pures)
def test_token_roundtrip_expiry_and_tampering():
    p = AuthPolicy(password="pw", secret_key=KEY, production=True)
    token, expires = p.issue(now=1_000_000)
    assert p.verify(token, now=1_000_001) and expires == 1_000_000 + 7 * 86_400
    assert not p.verify(token, now=expires + 1)                       # expiré
    assert not p.verify(token[:-2] + "xx", now=1_000_001)             # signature modifiée
    other = AuthPolicy(password="pw", secret_key="z" * 40, production=True)
    assert not other.verify(token, now=1_000_001)                     # autre clé : jeton invalide
    assert not p.verify(None) and not p.verify("abc")


def test_auth_is_optional_until_a_password_is_configured():
    # Décision du 2026-11-24 : authentification facultative tant que FINNY_ACCESS_PASSWORD n'est pas configuré.
    assert not AuthPolicy(None, None, production=True).required
    assert AuthPolicy(None, None, production=True).open_in_production      # signalé au démarrage
    assert not AuthPolicy(None, None, production=False).required
    assert AuthPolicy("pw", KEY, production=False).required                 # mot de passe configuré : exigée partout
    with pytest.raises(AuthNotConfigured):
        AuthPolicy("pw", "court", production=True).issue()                  # clé trop courte
    assert AuthPolicy("pw", KEY, production=False).check_password("pw")
    assert not AuthPolicy("pw", KEY, production=False).check_password("PW")


@pytest.fixture
def secured(monkeypatch):
    from app import config, main

    def start(password="secret-pw", env="production"):
        monkeypatch.setenv("APP_ENV", env)
        if password:
            monkeypatch.setenv("FINNY_ACCESS_PASSWORD", password)
        else:
            monkeypatch.delenv("FINNY_ACCESS_PASSWORD", raising=False)
        monkeypatch.setenv("FINNY_SECRET_KEY", KEY)
        config.get_settings.cache_clear()
        monkeypatch.setattr(main, "build_engine", lambda s: engine_with(td={"/quote": quote_route({})}))
        return TestClient(main.app)

    yield start
    config.get_settings.cache_clear()


def test_private_routes_require_token(secured):
    with secured() as c:
        assert c.get("/health").status_code == 200                                  # publique
        assert c.get("/api/market/overview").status_code == 401
        assert c.get("/api/auth/status").json() == {"auth_required": True, "configured": True, "authenticated": False}
        assert c.post("/api/auth/login", json={"password": "faux"}).status_code == 401
        token = c.post("/api/auth/login", json={"password": "secret-pw"}).json()["token"]
        h = {"Authorization": f"Bearer {token}"}
        assert c.get("/api/market/overview", headers=h).status_code == 200
        assert c.get("/api/auth/status", headers=h).json()["authenticated"] is True
        assert c.get("/api/market/overview", headers={"Authorization": "Bearer faux.jeton.de.test"}).status_code == 401


def test_production_without_password_stays_open(secured):
    with secured(password=None) as c:
        assert c.get("/api/market/overview").status_code == 200
        assert c.get("/api/auth/status").json() == {"auth_required": False, "configured": False, "authenticated": True}


def test_login_is_rate_limited(secured):
    with secured() as c:
        codes = [c.post("/api/auth/login", json={"password": "x"}).status_code for _ in range(6)]
        assert codes[:5] == [401] * 5 and codes[5] == 429


# ------------------------------------------------------------------ rapport quotidien
def test_report_time_uses_morocco_local_time():
    morocco = daily.MOROCCO
    assert not daily.is_report_time(datetime(2026, 11, 24, 19, 59, tzinfo=morocco))
    assert daily.is_report_time(datetime(2026, 11, 24, 20, 0, tzinfo=morocco))
    # 23 h 30 à Casablanca le 24 = date du rapport le 24, quelle que soit l'heure UTC
    assert daily.morocco_date(datetime(2026, 11, 24, 23, 30, tzinfo=morocco)).isoformat() == "2026-11-24"


@pytest.fixture
def state():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng, tables=TABLES + [DailyReport.__table__, MarketAlert.__table__])

    @contextmanager
    def scope():
        with Session(eng, expire_on_commit=False) as s, s.begin():
            yield s

    def series(request):
        closes = calm_series(66)
        if request.url.params["symbol"] == "NVDA":
            closes = closes[:-1] + [closes[-2] * 0.94]
        return ts_body(closes)

    engine = engine_with(
        td={"/quote": quote_route({"SPY": 500}), "/time_series": series},
        fh={"/news": [{"id": 1, "headline": "Titre de test", "source": "Éditeur", "datetime": 1795185000,
                       "url": "https://example.org/a", "related": "AAPL"}],
            "/calendar/earnings": EARNINGS},
        fred={"/series/observations": {"observations": [{"date": "2026-10-01", "value": "3.1"},
                                                        {"date": "2026-09-01", "value": "3.0"}]}})
    return SimpleNamespace(engine=engine, tools_ctx=SimpleNamespace(db=scope), telegram=None,
                           llm=ScriptedLLM([LLMReply("Synthèse de test : risques d'abord.", [])]))


def settings(chats=frozenset()):
    return SimpleNamespace(monitor_symbol_list=["SPY", "NVDA"], earnings_symbol_list=["NVDA", "AAPL"],
                           telegram_allowed_ids=set(chats))


async def no_sleep(_):
    return None


NOW = datetime(2026, 11, 23, 21, 0, tzinfo=timezone.utc)


def test_report_has_all_sections_and_real_data(state):
    report = run(daily.generate(state, settings(), NOW, sleep=no_sleep))
    c = report.content
    for heading in ("Synthèse de Finny", "1. État général des marchés", "2. Évolution des indices",
                    "3. Actualités importantes", "4. Événements économiques", "5. Opportunités détectées",
                    "6. Risques à surveiller", "7. État du portefeuille virtuel", "8. Perspectives pour la prochaine séance"):
        assert heading in c
    assert "Synthèse de test" in c and "Forte baisse" in c and "Titre de test" in c and "NVDA" in c
    assert report.status is ReportStatus.PUBLISHED and report.summary["indices"][0]["source"] == "twelvedata"


def test_report_is_idempotent_unless_forced(state):
    first = run(daily.generate(state, settings(), NOW, sleep=no_sleep))
    again = run(daily.generate(state, settings(), NOW + timedelta(minutes=30), sleep=no_sleep))
    assert again.id == first.id and again.generated_at == first.generated_at
    state.llm = ScriptedLLM([RuntimeError("IA indisponible")])
    forced = run(daily.generate(state, settings(), NOW + timedelta(hours=1), force=True, sleep=no_sleep))
    assert forced.id == first.id and "Synthèse rédigée indisponible" in forced.content  # rapport complet sans IA


def test_report_sent_to_allowed_telegram_chats(state):
    fake = FakeBot()
    state.telegram = FinnyTelegram(fake, TelegramDeps(engine=state.engine, agent=None), {42})
    report = run(daily.generate(state, settings({42}), NOW, sleep=no_sleep))
    assert report.status is ReportStatus.SENT and report.sent_at is not None
    assert fake.sent and fake.sent[0][0] == 42 and "**" not in fake.sent[0][1]


def test_report_sections_degrade_without_inventing(state):
    state.engine = engine_with(td={}, fh={}, fred={})  # tout renvoie 404 de test
    report = run(daily.generate(state, settings(), NOW, sleep=no_sleep))
    assert "indisponible" in report.content.lower() and "| SPY" not in report.content


def test_cron_route_requires_its_own_secret(monkeypatch):
    from app import config, main

    monkeypatch.setenv("REPORTS_CRON_SECRET", "cron-secret")
    config.get_settings.cache_clear()
    try:
        monkeypatch.setattr(main, "build_engine", lambda s: engine_with(td={}))
        with TestClient(main.app) as c:
            assert c.post("/api/reports/cron").status_code == 403
            monkeypatch.setattr(daily, "is_report_time", lambda now, hour=20: False)
            r = c.post("/api/reports/cron", headers={"X-Finny-Cron-Secret": "cron-secret"})
            assert r.status_code == 202 and r.json()["status"] == "skipped" and "20 h" in r.json()["reason"]
    finally:
        config.get_settings.cache_clear()
