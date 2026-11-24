"""Formats normalisés distribués par le Market Data Engine.

Chaque donnée porte sa provenance (doc 12 §3) : fournisseur, heure de récupération,
horodatage de marché quand il existe, instrument et statut de fraîcheur.
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, Field


class Freshness(str, Enum):
    REAL_TIME = "real_time"      # réservé : jamais utilisé sans preuve que le flux est en temps réel
    DELAYED = "delayed"          # dernier cours connu (différé, ou dernière clôture si marché fermé)
    HISTORICAL = "historical"    # séries passées, indicateurs publiés
    STALE = "stale"              # trop ancien pour être présenté comme actuel
    UNAVAILABLE = "unavailable"  # pas de donnée (erreur, hors plan, symbole inconnu)


class Provenance(BaseModel):
    source: str
    retrieved_at: datetime
    market_time: datetime | None = None
    freshness: Freshness
    from_cache: bool = False
    note: str | None = None


class Quote(BaseModel):
    symbol: str
    name: str | None = None
    exchange: str | None = None
    currency: str | None = None
    price: float | None = None           # None si indisponible : jamais de valeur inventée
    previous_close: float | None = None
    change: float | None = None
    change_percent: float | None = None
    volume: float | None = None
    trading_day: date | None = None
    market_open: bool | None = None
    tracks_index: str | None = None      # ex. « S&P 500 » pour SPY (c'est un ETF, pas l'indice)
    provenance: Provenance


class Bar(BaseModel):
    time: datetime
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float
    volume: float | None = None


class History(BaseModel):
    symbol: str
    interval: str
    currency: str | None = None
    exchange: str | None = None
    asset_type: str | None = None
    bars: list[Bar]                      # du plus ancien au plus récent
    rejected_bars: int = 0               # barres écartées par la validation
    # Dernière barre journalière = séance EN COURS (non clôturée) : sa « clôture » est provisoire.
    last_bar_provisional: bool = False
    provenance: Provenance


class NewsItem(BaseModel):
    id: str
    headline: str
    summary: str | None = None
    url: str | None = None
    image_url: str | None = None
    publisher: str | None = None
    category: str | None = None
    related_symbols: list[str] = Field(default_factory=list)
    published_at: datetime | None = None
    provenance: Provenance


class IndicatorValue(BaseModel):
    series_id: str
    theme: str
    label: str
    value: float | None
    observation_date: date | None
    previous_value: float | None = None
    previous_date: date | None = None
    provenance: Provenance


# --------------------------------------------------------------------------- intelligence (Phase 5c)
class MovementSignal(BaseModel):
    kind: str          # large_gain, large_loss, unusual_move, volatility_spike, volatility_drop
    severity: str      # medium | high
    message: str       # description factuelle, chiffres calculés en Python


class MovementReport(BaseModel):
    """Résultat de la détection pour un symbole. Aucun signal n'est inventé si les données manquent."""
    symbol: str
    tracks_index: str | None = None
    currency: str | None = None
    available: bool                        # False : historique indisponible (quota, symbole inconnu…)
    deferred: bool = False                 # True : analyse volontairement reportée (réserve de quota), réessayer
    last_close: float | None = None
    last_date: date | None = None
    last_bar_provisional: bool = False     # séance en cours : signaux à confirmer à la clôture
    last_change_pct: float | None = None
    zscore: float | None = None
    recent_volatility_pct: float | None = None
    reference_volatility_pct: float | None = None
    volatility_ratio: float | None = None
    bars: int = 0
    signals: list[MovementSignal] = Field(default_factory=list)
    note: str | None = None
    provenance: Provenance


class EarningsEvent(BaseModel):
    """Publication de résultats (Finnhub /calendar/earnings). Estimations ≠ résultats publiés."""
    symbol: str
    date: date
    hour: str | None = None                # bmo (avant ouverture), amc (après clôture), dmh (pendant la séance)
    year: int | None = None
    quarter: int | None = None
    eps_estimate: float | None = None
    eps_actual: float | None = None        # None tant que les résultats ne sont pas publiés
    revenue_estimate: float | None = None
    revenue_actual: float | None = None
    provenance: Provenance


# --------------------------------------------------------------------------- dashboard (Phase 7)
class SearchResult(BaseModel):
    symbol: str
    description: str | None = None
    type: str | None = None              # type annoncé par le fournisseur (ex. « Common Stock »), non deviné


class SectorQuote(BaseModel):
    sector: str
    quote: Quote
