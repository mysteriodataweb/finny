"""Échange MCP réel : le serveur est lancé en sous-processus (stdio), comme le fera le backend.
Aucun appel réseau : on ne demande que des URL refusées par la politique.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent


async def _session_run(check):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "finny_scrapling.server"],
        cwd=str(ROOT),
        env={**os.environ, "ALLOWED_DOMAINS": "nvidia.com"},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            return await check(session)


def test_tools_exposed_are_only_the_safe_ones():
    async def check(session):
        tools = await session.list_tools()
        return {t.name: t.annotations.readOnlyHint for t in tools.tools}

    tools = asyncio.run(_session_run(check))
    assert set(tools) == {"list_allowed_domains", "fetch_page", "find_in_page"}
    assert all(tools.values())  # tous en lecture seule


def test_disallowed_url_refused_through_mcp():
    async def check(session):
        domains = await session.call_tool("list_allowed_domains", {})
        result = await session.call_tool("fetch_page", {"url": "https://evil.example.com/"})
        return domains, result

    domains, result = asyncio.run(_session_run(check))
    assert "nvidia.com" in domains.content[0].text
    payload = json.loads(result.content[0].text)
    assert "non autorisé" in payload["error"]
