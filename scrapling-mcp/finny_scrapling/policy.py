"""Politique d'accès du serveur MCP Scrapling de Finny (doc 5).

- Seules les URL https de domaines AUTORISÉS (et leurs sous-domaines) sont acceptées.
- robots.txt est respecté pour notre agent déclaré.
- Un délai minimal sépare deux requêtes vers un même domaine (politesse).
- Les pages déjà récupérées sont servies depuis un cache ; un contenu identique sous une autre URL est signalé.
Aucun de ces contrôles ne dépend du LLM : il ne peut ni les contourner ni exécuter de code.
"""
from __future__ import annotations

import hashlib
import ipaddress
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

USER_AGENT = "FinnyBot/0.1 (assistant financier educatif; lecture ponctuelle de pages publiques)"
ROBOTS_AGENT = "FinnyBot"


class PolicyError(Exception):
    """Requête refusée par la politique (message lisible, renvoyé tel quel à l'appelant)."""


def normalize_url(url: str) -> str:
    """Forme canonique pour le cache : schéma/hôte en minuscules, sans fragment ni port par défaut."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower().rstrip(".")
    port = f":{parts.port}" if parts.port and parts.port != 443 else ""
    path = parts.path or "/"
    return urlunsplit((parts.scheme.lower(), f"{host}{port}", path, parts.query, ""))


def host_allowed(host: str, allowed_domains: frozenset[str]) -> bool:
    host = host.lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in allowed_domains)


def validate_url(url: str, allowed_domains: frozenset[str]) -> str:
    """Retourne l'URL normalisée ou lève PolicyError."""
    if not isinstance(url, str) or len(url) > 2048:
        raise PolicyError("URL invalide ou trop longue.")
    parts = urlsplit(url.strip())
    if parts.scheme != "https":
        raise PolicyError("Seules les URL https sont acceptées.")
    if parts.username or parts.password:
        raise PolicyError("Les identifiants dans l'URL sont interdits.")
    host = (parts.hostname or "").lower()
    if not host:
        raise PolicyError("URL sans nom d'hôte.")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise PolicyError("Les adresses IP directes sont interdites : utilisez un nom de domaine autorisé.")
    if not host_allowed(host, allowed_domains):
        raise PolicyError(f"Domaine non autorisé : {host}. Domaines autorisés : {', '.join(sorted(allowed_domains))}.")
    try:
        port = parts.port
    except ValueError as exc:
        raise PolicyError("Port invalide.") from exc
    if port not in (None, 443):
        raise PolicyError("Port non standard interdit.")
    return normalize_url(url)


def content_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()


@dataclass
class CachedPage:
    payload: dict
    expires: float


@dataclass
class Policy:
    allowed_domains: frozenset[str]
    min_interval: float = 5.0          # secondes entre deux requêtes vers un même domaine
    cache_ttl: float = 3600.0
    robots_ttl: float = 24 * 3600.0
    clock: Callable[[], float] = time.monotonic
    _last_hit: dict[str, float] = field(default_factory=dict)
    _cache: dict[str, CachedPage] = field(default_factory=dict)
    _hashes: dict[str, str] = field(default_factory=dict)       # hash de contenu -> première URL
    _robots: dict[str, tuple[float, RobotFileParser | None]] = field(default_factory=dict)

    # ------------------------------------------------------------ politesse
    def wait_time(self, host: str) -> float:
        last = self._last_hit.get(host)
        return 0.0 if last is None else max(0.0, self.min_interval - (self.clock() - last))

    def mark_hit(self, host: str) -> None:
        self._last_hit[host] = self.clock()

    # ------------------------------------------------------------ cache et doublons
    def cached(self, url: str) -> dict | None:
        item = self._cache.get(url)
        if item and item.expires > self.clock():
            return item.payload
        self._cache.pop(url, None)
        return None

    def remember(self, url: str, payload: dict) -> dict:
        """Enregistre la page ; signale si un contenu identique a déjà été vu sous une autre URL."""
        first = self._hashes.setdefault(payload["content_sha256"], url)
        payload = {**payload, "duplicate_of": first if first != url else None}
        self._cache[url] = CachedPage(payload, self.clock() + self.cache_ttl)
        return payload

    # ------------------------------------------------------------ robots.txt
    def robots_known(self, host: str) -> bool:
        entry = self._robots.get(host)
        return entry is not None and entry[0] > self.clock()

    def set_robots(self, host: str, robots_txt: str | None, status: int | None) -> None:
        """robots.txt absent (4xx) = tout autorisé ; erreur serveur (5xx/réseau) = tout interdit par prudence."""
        if status is not None and 400 <= status < 500:
            parser: RobotFileParser | None = RobotFileParser()
            parser.parse([])
        elif status is None or status >= 500 or robots_txt is None:
            parser = None
        else:
            parser = RobotFileParser()
            parser.parse(robots_txt.splitlines())
        self._robots[host] = (self.clock() + self.robots_ttl, parser)

    def robots_allows(self, host: str, url: str) -> bool:
        entry = self._robots.get(host)
        if entry is None or entry[1] is None:
            return False
        return entry[1].can_fetch(ROBOTS_AGENT, url)
