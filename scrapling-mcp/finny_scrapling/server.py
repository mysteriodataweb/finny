"""Serveur MCP Scrapling de Finny — serveur séparé du backend (doc 5).

Outils exposés (lecture seule, HTTP uniquement, aucun navigateur, aucune exécution de code) :
- list_allowed_domains : domaines que Finny a le droit de consulter.
- fetch_page           : extrait le contenu principal d'une page autorisée (Markdown/texte), avec source et métadonnées.
- find_in_page         : recherche des mots-clés dans une page autorisée et renvoie les passages correspondants.

Bibliothèque utilisée : Scrapling 0.5.1 (FetcherSession + Convertor._extract_content, la même
fonction d'extraction que le serveur MCP officiel de Scrapling, cf. scrapling/core/ai/server.py).

Lancement :  python -m finny_scrapling.server            (transport stdio, utilisé par le backend)
"""
from __future__ import annotations

import asyncio
import logging
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from .certs import install_windows_ca_bundle

install_windows_ca_bundle()  # avant l'import de scrapling/curl_cffi

from mcp.server.fastmcp import FastMCP  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402
from pydantic import Field  # noqa: E402
from scrapling.core.shell import Convertor  # noqa: E402
from scrapling.fetchers import FetcherSession  # noqa: E402

from .policy import USER_AGENT, Policy, PolicyError, content_hash, host_allowed, validate_url  # noqa: E402

# stdout est réservé au protocole MCP (stdio) : les journaux vont sur stderr.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("finny.scrapling")

DEFAULT_DOMAINS_FILE = Path(__file__).resolve().parent.parent / "allowed_domains.txt"
MAX_CHARS_LIMIT = 50_000
TIMEOUT_S = 20
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏⁠﻿]")


def load_allowed_domains() -> frozenset[str]:
    """ALLOWED_DOMAINS (séparés par des virgules) ou fichier allowed_domains.txt (un domaine par ligne)."""
    raw = os.environ.get("ALLOWED_DOMAINS")
    if raw is None:
        path = Path(os.environ.get("ALLOWED_DOMAINS_FILE", DEFAULT_DOMAINS_FILE))
        raw = path.read_text(encoding="utf-8") if path.exists() else ""
    domains = set()
    for line in re.split(r"[,\n]", raw):
        d = line.split("#", 1)[0].strip().lower().lstrip(".")
        if d:
            domains.add(d)
    return frozenset(domains)


policy = Policy(allowed_domains=load_allowed_domains())
_locks: dict[str, asyncio.Lock] = {}

mcp = FastMCP(
    "finny-scrapling",
    instructions=(
        "Lecture de pages web publiques de domaines autorisés uniquement (sites officiels d'entreprises). "
        "Complète Twelve Data, Finnhub et FRED, ne les remplace pas. Chaque résultat indique sa source."
    ),
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)


async def _http_get(session: FetcherSession, url: str):
    return await session.get(
        url,
        headers={"User-Agent": USER_AGENT},
        stealthy_headers=False,   # on s'identifie honnêtement (pas d'imitation de navigateur)
        impersonate=None,
        timeout=TIMEOUT_S,
        retries=2,
        retry_delay=2,
        follow_redirects="safe",  # Scrapling refuse les redirections vers des IP internes/privées
        max_redirects=5,
    )


async def _ensure_robots(session: FetcherSession, host: str) -> None:
    if policy.robots_known(host):
        return
    try:
        page = await _http_get(session, f"https://{host}/robots.txt")
        body = page.body.decode("utf-8", "replace") if isinstance(page.body, bytes) else str(page.body)
        policy.set_robots(host, body, page.status)
    except Exception as exc:  # noqa: BLE001 — robots.txt illisible : on s'abstient par prudence
        logger.warning("robots.txt illisible pour %s : %s", host, type(exc).__name__)
        policy.set_robots(host, None, None)


async def _fetch(url: str, extraction: str, css_selector: str | None) -> dict:
    normalized = validate_url(url, policy.allowed_domains)
    cache_key = f"{normalized}|{extraction}|{css_selector or ''}"
    if (hit := policy.cached(cache_key)) is not None:
        return {**hit, "from_cache": True}

    host = urlsplit(normalized).hostname or ""
    async with _locks.setdefault(host, asyncio.Lock()):
        async with FetcherSession() as session:
            await _ensure_robots(session, host)
            if not policy.robots_allows(host, normalized):
                raise PolicyError(f"robots.txt de {host} n'autorise pas la lecture de cette page.")
            if (delay := policy.wait_time(host)) > 0:
                await asyncio.sleep(delay)
            policy.mark_hit(host)
            page = await _http_get(session, normalized)

    final_url = str(page.url)
    final_host = urlsplit(final_url).hostname or ""
    if not host_allowed(final_host, policy.allowed_domains):
        raise PolicyError(f"La page a redirigé vers un domaine non autorisé ({final_host}) : contenu ignoré.")
    if page.status >= 400:
        raise PolicyError(f"Le site a répondu HTTP {page.status}.")

    chunks = Convertor._extract_content(page, extraction_type=extraction, css_selector=css_selector,
                                        main_content_only=True)  # retire le contenu caché (anti-injection)
    text = CONTROL_CHARS.sub("", "\n\n".join(c for c in chunks if c and c.strip())).strip()
    title = page.css("title::text").get()
    payload = {
        "source": "scrapling",
        "url": normalized,
        "final_url": final_url,
        "domain": final_host,
        "status": page.status,
        "title": title.strip() if isinstance(title, str) else None,
        "content": text,
        "content_sha256": content_hash(text),
        "characters": len(text),
        "extraction": extraction,
        "css_selector": css_selector,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "from_cache": False,
    }
    return policy.remember(cache_key, payload)


def _truncate(payload: dict, max_chars: int) -> dict:
    content = payload["content"]
    truncated = len(content) > max_chars
    return {**payload, "content": content[:max_chars], "truncated": truncated}


@mcp.tool(annotations=READ_ONLY)
def list_allowed_domains() -> list[str]:
    """Domaines (et sous-domaines) que Finny est autorisé à consulter."""
    return sorted(policy.allowed_domains)


@mcp.tool(annotations=READ_ONLY)
async def fetch_page(
    url: Annotated[str, Field(description="URL https d'un domaine autorisé.")],
    extraction: Annotated[Literal["markdown", "text"], Field(description="Format du contenu.")] = "markdown",
    css_selector: Annotated[str | None, Field(description="Sélecteur CSS optionnel pour cibler une partie de la page.",
                                              max_length=200)] = None,
    max_chars: Annotated[int, Field(ge=500, le=MAX_CHARS_LIMIT, description="Longueur maximale renvoyée.")] = 20_000,
) -> dict:
    """Extrait le contenu principal d'une page publique autorisée, avec sa source et ses métadonnées."""
    try:
        return _truncate(await _fetch(url, extraction, css_selector), max_chars)
    except PolicyError as exc:
        return {"error": str(exc), "url": url, "source": "scrapling"}
    except Exception as exc:  # noqa: BLE001 — erreur réseau/délai : message sobre, pas de trace interne
        logger.warning("Échec fetch_page %s : %s", url, type(exc).__name__)
        return {"error": f"Récupération impossible ({type(exc).__name__}).", "url": url, "source": "scrapling"}


@mcp.tool(annotations=READ_ONLY)
async def find_in_page(
    url: Annotated[str, Field(description="URL https d'un domaine autorisé.")],
    keywords: Annotated[list[str], Field(min_length=1, max_length=10, description="Mots-clés (insensibles à la casse).")],
    max_passages: Annotated[int, Field(ge=1, le=20)] = 5,
) -> dict:
    """Recherche des mots-clés dans une page autorisée et renvoie les passages qui les contiennent."""
    try:
        page = await _fetch(url, "text", None)
    except PolicyError as exc:
        return {"error": str(exc), "url": url, "source": "scrapling"}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Échec find_in_page %s : %s", url, type(exc).__name__)
        return {"error": f"Récupération impossible ({type(exc).__name__}).", "url": url, "source": "scrapling"}

    terms = [k.strip().lower() for k in keywords if k and k.strip()]
    passages = []
    for paragraph in re.split(r"\n\s*\n|\n", page["content"]):
        p = " ".join(paragraph.split())
        if len(p) >= 30 and any(t in p.lower() for t in terms):
            passages.append(p[:600])
            if len(passages) >= max_passages:
                break
    meta = {k: page[k] for k in ("source", "url", "final_url", "domain", "title", "fetched_at", "from_cache",
                                 "content_sha256")}
    return {**meta, "keywords": terms, "passages": passages, "matches": len(passages)}


def main() -> None:
    logger.info("Domaines autorisés : %s", ", ".join(sorted(policy.allowed_domains)) or "(aucun)")
    mcp.run("stdio")


if __name__ == "__main__":
    main()

