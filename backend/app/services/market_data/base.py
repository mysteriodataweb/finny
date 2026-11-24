"""Briques communes aux clients des fournisseurs (Twelve Data, Finnhub, FRED).

Chaque réponse est enveloppée dans `ProviderResult` pour conserver sa provenance
(fournisseur, endpoint, heure de récupération) et savoir si elle vient du cache.
Les clés API ne sont jamais journalisées ni renvoyées.
"""
from __future__ import annotations

import logging
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx

logger = logging.getLogger("finny.providers")


# --------------------------------------------------------------------------- erreurs
class ProviderError(Exception):
    """Erreur renvoyée par un fournisseur (ou réseau)."""

    def __init__(self, provider: str, message: str, status_code: int | None = None):
        super().__init__(f"[{provider}] {message}")
        self.provider = provider
        self.message = message
        self.status_code = status_code


class RateLimitError(ProviderError):
    """Quota atteint : on refuse l'appel plutôt que de dépasser le quota du plan gratuit."""

    def __init__(self, provider: str, retry_after: float):
        super().__init__(provider, f"limite de requêtes atteinte, réessayer dans {retry_after:.0f} s", 429)
        self.retry_after = retry_after


class AccessDeniedError(ProviderError):
    """Donnée non incluse dans le plan d'abonnement (ex. indice SPX sur Twelve Data gratuit)."""


# --------------------------------------------------------------------------- provenance
@dataclass(frozen=True)
class ProviderResult:
    provider: str
    endpoint: str
    data: Any
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    from_cache: bool = False

    def as_dict(self) -> dict:
        return {
            "source": self.provider,
            "endpoint": self.endpoint,
            "fetched_at": self.fetched_at.isoformat(),
            "from_cache": self.from_cache,
            "data": self.data,
        }


# --------------------------------------------------------------------------- limite de débit
class RateLimiter:
    """Fenêtre glissante : au plus `max_calls` CRÉDITS sur `period` secondes.

    Un appel coûte 1 crédit par défaut ; une requête groupée peut en coûter plusieurs
    (Twelve Data : /quote avec 3 symboles = 3 crédits).
    """

    def __init__(self, max_calls: int, period: float = 60.0, clock=time.monotonic):
        self.max_calls = max_calls
        self.period = period
        self._clock = clock
        self._calls: deque[float] = deque()

    def _purge(self, now: float) -> None:
        while self._calls and now - self._calls[0] >= self.period:
            self._calls.popleft()

    def remaining(self) -> int:
        """Crédits encore disponibles dans la fenêtre courante."""
        self._purge(self._clock())
        return max(0, self.max_calls - len(self._calls))

    def retry_after(self, needed: int = 1) -> float:
        """Secondes avant que `needed` crédits soient de nouveau disponibles (0 si déjà le cas)."""
        now = self._clock()
        self._purge(now)
        excess = len(self._calls) + needed - self.max_calls
        if excess <= 0:
            return 0.0
        return max(0.0, self.period - (now - self._calls[min(excess, len(self._calls)) - 1]))

    def acquire(self, provider: str, cost: int = 1) -> None:
        if cost > self.max_calls:
            raise ValueError(f"Requête trop coûteuse ({cost} crédits, maximum {self.max_calls} par fenêtre).")
        now = self._clock()
        self._purge(now)
        if len(self._calls) + cost > self.max_calls:
            raise RateLimitError(provider, self.retry_after(cost))
        self._calls.extend([now] * cost)


# --------------------------------------------------------------------------- cache
class TTLCache:
    """Cache mémoire simple avec durée de vie par entrée (suffisant pour une instance unique)."""

    def __init__(self, max_entries: int = 512, clock=time.monotonic):
        self._store: dict[str, tuple[float, ProviderResult]] = {}
        self._max = max_entries
        self._clock = clock

    def get(self, key: str) -> ProviderResult | None:
        item = self._store.get(key)
        if item is None:
            return None
        expires, value = item
        if self._clock() >= expires:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: ProviderResult, ttl: float) -> None:
        if len(self._store) >= self._max:
            self._store.pop(next(iter(self._store)))  # supprime l'entrée la plus ancienne
        self._store[key] = (self._clock() + ttl, value)

    def clear(self) -> None:
        self._store.clear()


# --------------------------------------------------------------------------- client de base
class BaseProviderClient:
    """Client HTTP asynchrone avec cache, limite de débit et gestion d'erreurs."""

    name: str = "provider"
    base_url: str = ""
    #: nom du paramètre de requête qui porte la clé API
    key_param: str = "apikey"

    def __init__(
        self,
        api_key: str,
        *,
        rate_limiter: RateLimiter,
        cache: TTLCache | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 15.0,
    ):
        if not api_key or not api_key.strip():
            raise ValueError(f"Clé API manquante pour {self.name}")
        self._api_key = api_key.strip()
        self._limiter = rate_limiter
        self._cache = cache or TTLCache()
        self._http = httpx.AsyncClient(base_url=self.base_url, timeout=timeout, transport=transport)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.aclose()

    def _check_payload(self, endpoint: str, payload: Any) -> None:
        """À surcharger : certains fournisseurs renvoient une erreur avec un HTTP 200."""

    @staticmethod
    def _cache_key(endpoint: str, params: dict[str, Any]) -> str:
        clean = {k: v for k, v in params.items() if v is not None}
        return f"{endpoint}?{sorted(clean.items())}"

    def is_cached(self, endpoint: str, params: dict[str, Any]) -> bool:
        """Vrai si la requête serait servie par le cache (donc sans consommer de crédit)."""
        return self._cache.get(self._cache_key(endpoint, params)) is not None

    def remaining_credits(self) -> int:
        return self._limiter.remaining()

    def credits_retry_after(self, needed: int = 1) -> float:
        return self._limiter.retry_after(needed)

    async def _get(self, endpoint: str, params: dict[str, Any], ttl: float,
                   cache_empty: bool = True, cost: int = 1) -> ProviderResult:
        clean = {k: v for k, v in params.items() if v is not None}
        cache_key = self._cache_key(endpoint, clean)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return ProviderResult(cached.provider, cached.endpoint, cached.data, cached.fetched_at, from_cache=True)

        self._limiter.acquire(self.name, cost)
        try:
            response = await self._http.get(endpoint, params={**clean, self.key_param: self._api_key})
        except httpx.HTTPError as exc:
            logger.warning("%s %s : erreur réseau %s", self.name, endpoint, type(exc).__name__)
            raise ProviderError(self.name, f"erreur réseau ({type(exc).__name__})") from exc

        if response.status_code == 429:
            raise RateLimitError(self.name, retry_after=60)
        if response.status_code in (401, 403):
            raise AccessDeniedError(self.name, "accès refusé (clé invalide ou donnée hors plan)", response.status_code)
        if response.status_code >= 400:
            logger.warning("%s %s : HTTP %s", self.name, endpoint, response.status_code)
            raise ProviderError(self.name, f"HTTP {response.status_code}", response.status_code)

        try:
            payload = response.json()
        except ValueError as exc:
            raise ProviderError(self.name, "réponse non JSON") from exc

        self._check_payload(endpoint, payload)
        result = ProviderResult(self.name, endpoint, payload)
        # Une réponse vide peut être ponctuelle : on ne la garde pas en cache si demandé.
        if cache_empty or payload:
            self._cache.set(cache_key, result, ttl)
        return result
