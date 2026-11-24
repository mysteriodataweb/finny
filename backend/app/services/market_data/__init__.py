"""Clients des fournisseurs de données financières et économiques."""
from .base import AccessDeniedError, ProviderError, ProviderResult, RateLimitError
from .finnhub import FinnhubClient
from .fred import SERIES as FRED_SERIES
from .fred import FredClient
from .twelvedata import INDEX_PROXIES, TwelveDataClient

# ETF sectoriels « Select Sector SPDR » : approximation d'un secteur du S&P 500, TOUJOURS affichés comme ETF
# (même principe que SPY pour le S&P 500). Cotations via Finnhub /quote (Phase 7).
SECTOR_ETFS: dict[str, str] = {
    "XLK": "Technologie",
    "XLC": "Services de communication",
    "XLY": "Consommation discrétionnaire",
    "XLP": "Consommation de base",
    "XLV": "Santé",
    "XLF": "Finance",
    "XLI": "Industrie",
    "XLE": "Énergie",
    "XLB": "Matériaux",
    "XLRE": "Immobilier",
    "XLU": "Services publics",
}

__all__ = [
    "AccessDeniedError",
    "FRED_SERIES",
    "FinnhubClient",
    "FredClient",
    "INDEX_PROXIES",
    "ProviderError",
    "ProviderResult",
    "RateLimitError",
    "SECTOR_ETFS",
    "TwelveDataClient",
]
