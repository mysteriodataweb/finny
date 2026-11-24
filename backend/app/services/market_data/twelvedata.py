"""Client Twelve Data — cours des actions/ETF et séries historiques.

Documentation : https://twelvedata.com/docs
Plan gratuit vérifié le 2026-11-22 (endpoint /api_usage) : catégorie « basic »,
8 crédits/minute et 800 crédits/jour. Les indices (SPX…) ne sont PAS inclus :
on suit alors des ETF qui répliquent ces indices (SPY, QQQ, DIA), en le signalant.
"""
from __future__ import annotations

from typing import Any

from .base import AccessDeniedError, BaseProviderClient, ProviderError, ProviderResult, RateLimiter, RateLimitError

# ETF utilisés comme approximation des grands indices (accessibles sur le plan gratuit).
INDEX_PROXIES: dict[str, dict[str, str]] = {
    "SPY": {"index": "S&P 500", "note": "ETF qui réplique le S&P 500 (pas l'indice lui-même)"},
    "QQQ": {"index": "Nasdaq-100", "note": "ETF qui réplique le Nasdaq-100 (pas le Nasdaq Composite)"},
    "DIA": {"index": "Dow Jones Industrial Average", "note": "ETF qui réplique le Dow Jones"},
}

VALID_INTERVALS = {"1min", "5min", "15min", "30min", "45min", "1h", "2h", "4h", "1day", "1week", "1month"}


class TwelveDataClient(BaseProviderClient):
    name = "twelvedata"
    base_url = "https://api.twelvedata.com"
    key_param = "apikey"

    def __init__(self, api_key: str, *, rate_limiter: RateLimiter | None = None, **kwargs: Any):
        # 8 crédits/minute sur le plan gratuit ; on garde une marge d'un appel.
        super().__init__(api_key, rate_limiter=rate_limiter or RateLimiter(7, 60), **kwargs)

    def _check_payload(self, endpoint: str, payload: Any) -> None:
        # Twelve Data renvoie parfois les erreurs dans le corps : {"status": "error", "code": ..., "message": ...}
        if isinstance(payload, dict) and payload.get("status") == "error":
            code = payload.get("code")
            message = str(payload.get("message", "erreur inconnue"))
            if code == 429:
                raise RateLimitError(self.name, retry_after=60)
            if code in (401, 403) or "plan" in message.lower():
                raise AccessDeniedError(self.name, message, code)
            raise ProviderError(self.name, message, code)

    async def quote(self, symbol: str) -> ProviderResult:
        """Dernière cotation (cours de clôture, variation, volume, statut du marché)."""
        return await self._get("/quote", {"symbol": symbol.upper()}, ttl=60)

    @staticmethod
    def _clean(symbols: list[str]) -> list[str]:
        return sorted({s.strip().upper() for s in symbols if s and s.strip()})

    def _quote_key(self, symbol: str) -> str:
        return self._cache_key("/quote", {"symbol": symbol})

    async def quotes_by_symbol(self, symbols: list[str]) -> dict[str, ProviderResult]:
        """Cotations de plusieurs symboles ; seuls les symboles ABSENTS du cache sont demandés, en une requête
        (1 crédit par symbole demandé). Chaque cotation garde sa propre provenance (heure, cache ou non).

        Réponse vérifiée le 2026-11-23 : dictionnaire {symbole: cotation}, chaque cotation pouvant être
        elle-même une erreur {"status": "error", ...}. Avec un seul symbole, Twelve Data renvoie directement
        la cotation. Le cache est partagé avec `quote()` (même clé) : SPY demandé par l'Overview puis par le
        portefeuille ne coûte qu'une fois par minute.
        """
        cleaned = self._clean(symbols)
        if not cleaned:
            raise ValueError("Aucun symbole")
        out: dict[str, ProviderResult] = {}
        missing: list[str] = []
        for sym in cleaned:
            cached = self._cache.get(self._quote_key(sym))
            if cached is None:
                missing.append(sym)
            else:
                out[sym] = ProviderResult(cached.provider, cached.endpoint, cached.data, cached.fetched_at, True)
        if missing:
            result = await self._get("/quote", {"symbol": ",".join(missing)}, ttl=60, cost=len(missing))
            data = result.data if len(missing) > 1 else {missing[0]: result.data}
            for sym in missing:
                raw = data.get(sym) if isinstance(data, dict) else None
                item = ProviderResult(result.provider, result.endpoint, raw, result.fetched_at, result.from_cache)
                out[sym] = item
                if isinstance(raw, dict) and raw.get("status") != "error":  # on ne garde pas une erreur en cache
                    self._cache.set(self._quote_key(sym), item, 60)
        return out

    async def quotes(self, symbols: list[str]) -> ProviderResult:
        """Compatibilité : même chose que `quotes_by_symbol`, regroupé en un seul résultat {symbole: cotation}."""
        per = await self.quotes_by_symbol(symbols)
        first = next(iter(per.values()))
        return ProviderResult(first.provider, "/quote", {s: r.data for s, r in per.items()},
                              min(r.fetched_at for r in per.values()), all(r.from_cache for r in per.values()))

    def uncached_quote_symbols(self, symbols: list[str]) -> list[str]:
        """Symboles dont la cotation coûterait un crédit maintenant."""
        return [s for s in self._clean(symbols) if not self.is_cached("/quote", {"symbol": s})]

    async def time_series(self, symbol: str, interval: str = "1day", outputsize: int = 30) -> ProviderResult:
        """Série historique OHLCV, de la plus récente à la plus ancienne."""
        if interval not in VALID_INTERVALS:
            raise ValueError(f"Intervalle non supporté : {interval}")
        if not 1 <= outputsize <= 5000:
            raise ValueError("outputsize doit être entre 1 et 5000")
        ttl = 60 if interval.endswith("min") else 3600
        return await self._get("/time_series", self._ts_params(symbol, interval, outputsize), ttl=ttl)

    @staticmethod
    def _ts_params(symbol: str, interval: str, outputsize: int) -> dict[str, Any]:
        return {"symbol": symbol.upper(), "interval": interval, "outputsize": outputsize}

    def time_series_cached(self, symbol: str, interval: str = "1day", outputsize: int = 30) -> bool:
        return self.is_cached("/time_series", self._ts_params(symbol, interval, outputsize))

    async def api_usage(self) -> ProviderResult:
        """Consommation du quota (coûte lui-même 1 crédit)."""
        return await self._get("/api_usage", {}, ttl=30)
