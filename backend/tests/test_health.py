from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app

client = TestClient(app)


def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert set(body["providers_configured"]) == {"twelvedata", "finnhub", "fred", "database", "groq", "gemini_tts", "telegram", "solana"}


def test_health_never_leaks_secrets(monkeypatch):
    monkeypatch.setenv("TWELVEDATA_API_KEY", "secret-value-123")
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        r = client.get("/health")
        assert "secret-value-123" not in r.text
    finally:
        get_settings.cache_clear()


def test_finnhub_accepts_legacy_misspelled_name(monkeypatch):
    monkeypatch.delenv("FINNHUB_API_KEY", raising=False)
    monkeypatch.setenv("FINHUB_API_KEY", "abc")
    s = Settings(_env_file=None)
    assert s.finnhub_api_key is not None
    assert s.finnhub_api_key.get_secret_value() == "abc"


def test_cors_origins_parsing():
    s = Settings(_env_file=None, frontend_origins="http://a.com, https://b.app ,")
    assert s.cors_origins == ["http://a.com", "https://b.app"]


def test_redaction_covers_every_secret_and_telegram_urls():
    """Phase 8/9 : tout nouveau secret est masqué automatiquement, ainsi que le jeton dans les URL Telegram."""
    from app.config import Settings
    from app.logging_utils import RedactSecretsFilter, _secret_values

    s = Settings(_env_file=None, telegram_bot_token="123456:ABCdef_ghi-JKL", gemini_api_key="gemini-secret-value",
                 telegram_webhook_secret="webhook-secret-xyz")
    values = _secret_values(s)
    assert {"123456:ABCdef_ghi-JKL", "gemini-secret-value", "webhook-secret-xyz"} <= set(values)
    f = RedactSecretsFilter([])
    assert f.redact("POST https://api.telegram.org/bot987:zzZ_-9/sendMessage") == \
        "POST https://api.telegram.org/bot***/sendMessage"
    assert "zz" not in f.redact("GET https://api.telegram.org/file/bot987:zzZ/voice/file_1.oga")


def test_database_schema_reports_current_and_expected_revision(monkeypatch):
    """/health indique si les migrations sont appliquées (diagnostic de production, sans secret)."""
    from sqlalchemy import create_engine, text

    from app.api.routes import health

    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        conn.execute(text("INSERT INTO alembic_version VALUES ('255331a57806')"))
    monkeypatch.setattr("app.db.session.get_engine", lambda: engine)
    health._schema_cache.update(at=0.0, value=None)
    old = health.database_schema()
    assert old["current"] == "255331a57806" and old["up_to_date"] is False and old["expected"] != old["current"]

    with engine.begin() as conn:
        conn.execute(text("UPDATE alembic_version SET version_num = :v"), {"v": old["expected"]})
    health._schema_cache.update(at=0.0, value=None)
    assert health.database_schema()["up_to_date"] is True
    health._schema_cache.update(at=0.0, value=None)
