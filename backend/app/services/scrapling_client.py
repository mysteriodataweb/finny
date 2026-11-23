"""Client MCP du backend vers le serveur Scrapling de Finny (processus séparé, transport stdio).

Une seule connexion durable est gardée ouverte : le cache, l'anti-doublons et le délai par
domaine du serveur sont ainsi partagés entre les appels. La connexion est possédée par une
tâche dédiée (exigence d'anyio : ouverture et fermeture dans la même tâche) ; si le serveur
s'arrête, il est relancé au prochain appel.

Le backend n'expose au LLM (Phase 5) que les outils listés ici : pas d'accès arbitraire au serveur.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import Settings

logger = logging.getLogger("finny.scrapling")

ALLOWED_TOOLS = {"list_allowed_domains", "fetch_page", "find_in_page"}


class ScraplingUnavailable(Exception):
    """Serveur MCP non configuré ou injoignable."""


class ScraplingToolError(Exception):
    """L'outil a refusé la demande (domaine non autorisé, robots.txt, délai…)."""


def default_python(server_dir: Path) -> Path | None:
    for candidate in (server_dir / ".venv" / "Scripts" / "python.exe", server_dir / ".venv" / "bin" / "python"):
        if candidate.exists():
            return candidate
    return None


def server_params(settings: Settings) -> StdioServerParameters | None:
    server_dir = Path(settings.scrapling_mcp_dir)
    python = Path(settings.scrapling_mcp_python) if settings.scrapling_mcp_python else default_python(server_dir)
    if python is None or not python.exists() or not server_dir.exists():
        return None
    # Environnement minimal : le serveur n'a besoin d'AUCUNE clé API du backend.
    keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA",
            "ALLOWED_DOMAINS", "ALLOWED_DOMAINS_FILE")
    env = {k: os.environ[k] for k in keep if k in os.environ}
    env["PYTHONIOENCODING"] = "utf-8"
    return StdioServerParameters(command=str(python), args=["-m", "finny_scrapling.server"], cwd=str(server_dir),
                                 env=env)


def _parse_text(text: str) -> Any:
    try:
        return json.loads(text)
    except ValueError:
        return text


def parse_tool_result(result: Any) -> Any:
    """Résultat MCP -> données Python. Une liste arrive en PLUSIEURS blocs de texte (un par élément)."""
    texts = [c.text for c in result.content if getattr(c, "text", None) is not None]
    if result.isError:
        raise ScraplingToolError(" ".join(texts) or "Erreur de l'outil.")
    data = _parse_text(texts[0]) if len(texts) == 1 else [_parse_text(t) for t in texts]
    if isinstance(data, dict) and data.get("error"):
        raise ScraplingToolError(str(data["error"]))
    return data


class ScraplingMCPClient:
    def __init__(self, params: StdioServerParameters | None, *, call_timeout: float = 60.0,
                 start_timeout: float = 30.0):
        self._params = params
        self._call_timeout = call_timeout
        self._start_timeout = start_timeout
        self._session: ClientSession | None = None
        self._task: asyncio.Task | None = None
        self._ready = asyncio.Event()
        self._stop = asyncio.Event()
        self._start_lock = asyncio.Lock()

    @property
    def configured(self) -> bool:
        return self._params is not None

    async def _runner(self) -> None:
        try:
            async with stdio_client(self._params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    self._session = session
                    self._ready.set()
                    await self._stop.wait()
        except Exception as exc:  # noqa: BLE001 — journalisé, l'appel suivant relancera le serveur
            logger.warning("Serveur MCP Scrapling arrêté : %s", type(exc).__name__)
        finally:
            self._session = None
            self._ready.set()

    async def _ensure_session(self) -> ClientSession:
        if not self.configured:
            raise ScraplingUnavailable("Serveur MCP Scrapling non configuré sur cette instance.")
        async with self._start_lock:
            if self._session is None or self._task is None or self._task.done():
                self._ready = asyncio.Event()
                self._stop = asyncio.Event()
                self._task = asyncio.create_task(self._runner(), name="scrapling-mcp")
                try:
                    await asyncio.wait_for(self._ready.wait(), self._start_timeout)
                except TimeoutError as exc:
                    self._stop.set()
                    raise ScraplingUnavailable("Le serveur MCP Scrapling n'a pas démarré à temps.") from exc
            if self._session is None:
                raise ScraplingUnavailable("Le serveur MCP Scrapling n'a pas pu démarrer.")
            return self._session

    async def call(self, tool: str, arguments: dict[str, Any]) -> Any:
        if tool not in ALLOWED_TOOLS:
            raise ValueError(f"Outil non autorisé : {tool}")
        session = await self._ensure_session()
        try:
            result = await session.call_tool(tool, arguments,
                                             read_timeout_seconds=timedelta(seconds=self._call_timeout))
        except Exception as exc:
            raise ScraplingUnavailable(f"Appel MCP impossible ({type(exc).__name__}).") from exc
        return parse_tool_result(result)

    async def allowed_domains(self) -> list[str]:
        result = await self.call("list_allowed_domains", {})
        return result if isinstance(result, list) else [result]

    async def fetch_page(self, url: str, *, extraction: str = "markdown", css_selector: str | None = None,
                         max_chars: int = 20_000) -> dict:
        args: dict[str, Any] = {"url": url, "extraction": extraction, "max_chars": max_chars}
        if css_selector:
            args["css_selector"] = css_selector
        return await self.call("fetch_page", args)

    async def find_in_page(self, url: str, keywords: list[str], max_passages: int = 5) -> dict:
        return await self.call("find_in_page", {"url": url, "keywords": keywords, "max_passages": max_passages})

    async def aclose(self) -> None:
        if self._task is not None and not self._task.done():
            self._stop.set()
            try:
                await asyncio.wait_for(self._task, 10)
            except (TimeoutError, asyncio.CancelledError):
                self._task.cancel()


def build_scrapling_client(settings: Settings) -> ScraplingMCPClient:
    params = server_params(settings)
    if params is None:
        logger.info("Serveur MCP Scrapling non configuré (fonctionnalité désactivée).")
    return ScraplingMCPClient(params)
