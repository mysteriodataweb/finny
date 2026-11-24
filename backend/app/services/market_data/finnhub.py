"""Client Finnhub — actualités, profils d'entreprises, calendrier des résultats.

Documentation : https://finnhub.io/docs/api
Plan gratuit vérifié le 2026-11-22 : 60 requêtes/minute (en-tête x-ratelimit-limit).
Accessibles : /quote, /news, /company-news, /stock/profile2, /calendar/earnings.
/search (recherche de symboles, paramètre q) : chemin et paramètre lus dans le SDK officiel finnhub-python 2.4.30
(`symbol_lookup` -> `/search`, params {"q": query}) ; champs de réponse contrôlés par scripts/check_providers.py.
NON accessible : /stock/candle (historique) → HTTP 403 ; l'historique vient de Twelve Data.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from .base import AccessDeniedError, BaseProviderClient, ProviderError, ProviderResult, RateLimiter

NEWS_CATEGORIES = {"general", "forex", "crypto", "merger"}


class FinnhubClient(BaseProviderClient):
    name = "finnhub"
    base_url = "https://finnhub.io/api/v1"
    key_param = "token"

    def __init__(self, api_key: str, *, rate_limiter: RateLimiter | None = None, **kwargs: Any):
        super().__init__(api_key, rate_limiter=rate_limiter or RateLimiter(55, 60), **kwargs)

    def _check_payload(self, endpoint: str, payload: Any) -> None:
        if isinstance(payload, dict) and "error" in payload:
            message = str(payload["error"])
            if "access" in message.lower():
                raise AccessDeniedError(self.name, message, 403)
            raise ProviderError(self.name, message)

    async def quote(self, symbol: str) -> ProviderResult:
        """Cotation : c=cours, d=variation, dp=variation %, h/l/o=haut/bas/ouverture, pc=clôture veille, t=horodatage."""
        result = await self._get("/quote", {"symbol": symbol.upper()}, ttl=60)
        # Pour un symbole inconnu, Finnhub renvoie des zéros : ce n'est PAS un prix réel.
        data = result.data or {}
        if not data.get("c") and not data.get("t"):
            raise ProviderError(self.name, f"aucune cotation pour le symbole {symbol.upper()}", 404)
        return result

    async def company_profile(self, symbol: str) -> ProviderResult:
        result = await self._get("/stock/profile2", {"symbol": symbol.upper()}, ttl=24 * 3600)
        if not result.data:
            raise ProviderError(self.name, f"profil introuvable pour {symbol.upper()}", 404)
        return result

    async def market_news(self, category: str = "general") -> ProviderResult:
        if category not in NEWS_CATEGORIES:
            raise ValueError(f"Catégorie inconnue : {category}")
        return await self._get("/news", {"category": category}, ttl=300, cache_empty=False)

    async def company_news(self, symbol: str, start: date, end: date) -> ProviderResult:
        if start > end:
            raise ValueError("start doit précéder end")
        return await self._get(
            "/company-news", {"symbol": symbol.upper(), "from": start.isoformat(), "to": end.isoformat()}, ttl=600,
            cache_empty=False,
        )

    async def earnings_calendar(self, start: date, end: date) -> ProviderResult:
        if start > end:
            raise ValueError("start doit précéder end")
        return await self._get("/calendar/earnings", {"from": start.isoformat(), "to": end.isoformat()}, ttl=3600)

    async def search(self, query: str) -> ProviderResult:
        """Recherche d'un symbole ou d'une entreprise par nom (Phase 7)."""
        q = query.strip()
        if not 1 <= len(q) <= 50:
            raise ValueError("Recherche : 1 à 50 caractères.")
        return await self._get("/search", {"q": q}, ttl=24 * 3600, cache_empty=False)
