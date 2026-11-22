"""Client FRED (Federal Reserve Bank of St. Louis) — indicateurs macroéconomiques américains.

Documentation : https://fred.stlouisfed.org/docs/api/fred/
Gratuit (clé requise). Limite documentée : 120 requêtes/minute.
La fréquence et la dernière date d'observation de chaque série sont fournies par
l'endpoint /fred/series : on les lit plutôt que de les supposer.
"""
from __future__ import annotations

from typing import Any

from .base import BaseProviderClient, ProviderError, ProviderResult, RateLimiter

# Séries suivies par Finny. Signification documentée ici ; fréquence/dates lues via series_info().
SERIES: dict[str, dict[str, str]] = {
    "CPIAUCSL": {"theme": "Inflation", "label": "Indice des prix à la consommation (CPI, tous consommateurs urbains)"},
    "FEDFUNDS": {"theme": "Taux d'intérêt", "label": "Taux effectif des fonds fédéraux (Fed Funds)"},
    "UNRATE": {"theme": "Chômage", "label": "Taux de chômage aux États-Unis"},
    "GDP": {"theme": "PIB", "label": "Produit intérieur brut nominal des États-Unis"},
    "DGS10": {"theme": "Rendement obligataire", "label": "Rendement des bons du Trésor américain à 10 ans"},
    "DGS2": {"theme": "Rendement obligataire", "label": "Rendement des bons du Trésor américain à 2 ans"},
}


class FredClient(BaseProviderClient):
    name = "fred"
    base_url = "https://api.stlouisfed.org/fred"
    key_param = "api_key"

    def __init__(self, api_key: str, *, rate_limiter: RateLimiter | None = None, **kwargs: Any):
        super().__init__(api_key, rate_limiter=rate_limiter or RateLimiter(100, 60), **kwargs)

    def _check_payload(self, endpoint: str, payload: Any) -> None:
        if isinstance(payload, dict) and "error_message" in payload:
            raise ProviderError(self.name, str(payload["error_message"]), payload.get("error_code"))

    async def series_info(self, series_id: str) -> ProviderResult:
        """Métadonnées : titre, fréquence, unités, dernière observation, date de mise à jour."""
        return await self._get("/series", {"series_id": series_id, "file_type": "json"}, ttl=6 * 3600)

    async def observations(self, series_id: str, limit: int = 12) -> ProviderResult:
        """Dernières observations (la plus récente en premier). La valeur '.' de FRED devient None."""
        if not 1 <= limit <= 100000:
            raise ValueError("limit doit être entre 1 et 100000")
        result = await self._get(
            "/series/observations",
            {"series_id": series_id, "file_type": "json", "sort_order": "desc", "limit": limit},
            ttl=3600,
        )
        observations = [
            {"date": o["date"], "value": None if o.get("value") in (".", "", None) else float(o["value"])}
            for o in result.data.get("observations", [])
        ]
        return ProviderResult(result.provider, result.endpoint, {"series_id": series_id, "observations": observations},
                              result.fetched_at, result.from_cache)
