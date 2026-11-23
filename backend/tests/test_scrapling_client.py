"""Client MCP Scrapling du backend.

- Sans serveur configuré : 503 propre.
- Avec le vrai serveur (scrapling-mcp/.venv présent) : échange MCP réel en sous-processus,
  sur des URL REFUSÉES par la politique (aucun accès réseau). Ignoré si le serveur n'est pas installé.
"""
import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import ROOT_DIR, Settings
from app.services.scrapling_client import (
    ScraplingMCPClient,
    ScraplingToolError,
    ScraplingUnavailable,
    server_params,
)

SERVER_DIR = ROOT_DIR / "scrapling-mcp"
has_server = pytest.mark.skipif(server_params(Settings(_env_file=None)) is None,
                                reason="scrapling-mcp/.venv absent")


def test_not_configured_is_unavailable():
    client = ScraplingMCPClient(None)
    with pytest.raises(ScraplingUnavailable):
        asyncio.run(client.fetch_page("https://nvidia.com/"))


def test_only_whitelisted_tools_callable():
    client = ScraplingMCPClient(None)
    with pytest.raises(ValueError):
        asyncio.run(client.call("browser_evaluate", {"script": "alert(1)"}))


def test_missing_python_path_disables_feature(tmp_path: Path):
    s = Settings(_env_file=None, scrapling_mcp_python=str(tmp_path / "absent.exe"), scrapling_mcp_dir=str(SERVER_DIR))
    assert server_params(s) is None


def test_server_env_contains_no_api_keys(monkeypatch):
    monkeypatch.setenv("FINNHUB_API_KEY", "should-not-leak")
    params = server_params(Settings(_env_file=None))
    if params is None:
        pytest.skip("scrapling-mcp/.venv absent")
    assert "FINNHUB_API_KEY" not in params.env
    assert all("should-not-leak" not in v for v in params.env.values())


@has_server
def test_real_server_refuses_disallowed_domain_and_reuses_session(monkeypatch):
    monkeypatch.setenv("ALLOWED_DOMAINS", "nvidia.com")

    async def run():
        client = ScraplingMCPClient(server_params(Settings(_env_file=None)))
        try:
            domains = await client.allowed_domains()
            first_task = client._task
            with pytest.raises(ScraplingToolError, match="non autorisé"):
                await client.fetch_page("https://evil.example.com/")
            with pytest.raises(ScraplingToolError, match="https"):
                await client.find_in_page("http://nvidia.com/", ["x"])
            return domains, first_task is client._task  # une seule connexion réutilisée
        finally:
            await client.aclose()

    domains, same_session = asyncio.run(run())
    assert domains == ["nvidia.com"]
    assert same_session


def test_list_result_with_several_blocks_is_not_concatenated():
    """Régression : MCP renvoie une liste en un bloc de texte par élément."""
    from types import SimpleNamespace

    from app.services.scrapling_client import parse_tool_result

    blocks = [SimpleNamespace(text=t) for t in ("apple.com", "microsoft.com", "nvidia.com")]
    assert parse_tool_result(SimpleNamespace(content=blocks, isError=False)) == ["apple.com", "microsoft.com",
                                                                                 "nvidia.com"]
    one = [SimpleNamespace(text='{"error": "Domaine non autorisé : x"}')]
    with pytest.raises(ScraplingToolError):
        parse_tool_result(SimpleNamespace(content=one, isError=False))


@has_server
def test_route_web_refusal_is_422(monkeypatch):
    monkeypatch.setenv("ALLOWED_DOMAINS", "nvidia.com")
    from app.main import app

    with TestClient(app) as c:
        r = c.get("/api/web/page", params={"url": "https://evil.example.com/"})
    assert r.status_code == 422
    assert "non autorisé" in r.json()["detail"]
