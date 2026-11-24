from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app

client = TestClient(app)


def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert set(body["providers_configured"]) == {"twelvedata", "finnhub", "fred", "database", "groq", "gemini_tts", "telegram"}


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
