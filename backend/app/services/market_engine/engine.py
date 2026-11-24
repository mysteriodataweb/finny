"""Market Data Engine : point d'entrée UNIQUE vers les données de marché (doc 12 §3).

Rôles : collecter (clients Phase 2b, avec cache et limite de débit partagés),
valider, normaliser, qualifier la fraîcheur, et distribuer aux routes API.
Règle absolue : une donnée invalide ou absente devient `None` / `unavailable`,
elle n'est jamais remplacée par une valeur générée.
"""
from __future__ import annotations

import logging
import math
from datetime import date, datetime, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.services.market_data import (
    FRED_SERIES,
    INDEX_PROXIES,
    SECTOR_ETFS,
    FinnhubClient,
    FredClient,
    ProviderError,
    TwelveDataClient,
)
from app.services.market_data.base import ProviderResult

from app.services.analysis.movements import DEFAULT_THRESHOLDS, Thresholds, analyze_movements

from .schemas import (
    Bar,
    EarningsEvent,
    Freshness,
    History,
    IndicatorValue,
    MovementReport,
    MovementSignal,
    NewsItem,
    Provenance,
    Quote,
    SearchResult,
    SectorQuote,
)

logger = logging.getLogger("finny.engine")

# Au-delà, le « dernier cours » n'est plus présenté comme actuel (couvre week-end + jour férié).
STALE_AFTER_DAYS = 5
# Marché ouvert mais dernière cotation plus vieille que ce délai : donnée périmée.
STALE_INTRADAY = timedelta(minutes=30)
MAX_QUOTE_SYMBOLS = 5  # protège le quota Twelve Data (8 crédits/min sur le plan gratuit)
# Détection des mouvements : 66 séances (≈ 3 mois) — même taille que la période « 3m » de l'agent,
# donc même entrée de cache Twelve Data (1 h) : pas de crédit consommé deux fois.
MOVEMENT_BARS = 66
MAX_MOVEMENT_SYMBOLS = 8
# Crédits Twelve Data laissés libres par les tâches de fond (détection des mouvements) pour l'affichage des
# 3 indices (3 crédits par minute tant que l'Overview est ouverte). Était 4 : avec l'Overview ouverte, il restait
# exactement 4 crédits et la détection n'avançait jamais (constaté en production le 2026-11-24).
BACKGROUND_CREDIT_RESERVE = 3
HOUR_LABELS = {"bmo", "amc", "dmh"}
# Heure de clôture des marchés actions américains (heure locale de la place). Simplification documentée :
# ne tient pas compte des demi-séances (veilles de fêtes).
US_CLOSE_HOUR = 16


class EngineUnavailable(Exception):
    """Fournisseur non configuré (clé absente)."""


# --------------------------------------------------------------------------- conversions sûres
def to_float(value: Any) -> float | None:
    """Convertit une valeur fournisseur en nombre ; None si absente ou non numérique."""
    if value is None or value == "" or value == ".":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def from_unix(ts: Any) -> datetime | None:
    number = to_float(ts)
    return datetime.fromtimestamp(number, tz=timezone.utc) if number and number > 0 else None


def parse_day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def exchange_tz(name: str | None) -> tzinfo:
    try:
        return ZoneInfo(name) if name else timezone.utc
    except (ZoneInfoNotFoundError, ValueError):
        return timezone.utc


def parse_bar_time(value: str, tz: tzinfo = timezone.utc) -> datetime:
    """Twelve Data : 'YYYY-MM-DD' (journalier, date de séance) ou 'YYYY-MM-DD HH:MM:SS' exprimé dans
    le fuseau de la place (meta.exchange_timezone), converti ici en UTC."""
    text = value.strip()
    if " " not in text:  # barre journalière : on garde la date de séance, à minuit UTC
        return datetime.fromisoformat(f"{text}T00:00:00").replace(tzinfo=timezone.utc)
    parsed = datetime.fromisoformat(text)
    return (parsed if parsed.tzinfo else parsed.replace(tzinfo=tz)).astimezone(timezone.utc)


# --------------------------------------------------------------------------- fraîcheur
def quote_freshness(market_open: bool | None, market_time: datetime | None, trading_day: date | None,
                    now: datetime) -> tuple[Freshness, str]:
    """Qualifie une cotation. Le plan gratuit ne prouve pas le temps réel : au mieux « différé »."""
    if trading_day is None and market_time is None:
        return Freshness.UNAVAILABLE, "Horodatage absent : fraîcheur impossible à vérifier."
    reference_day = trading_day or market_time.date()
    if (now.date() - reference_day).days > STALE_AFTER_DAYS:
        return Freshness.STALE, f"Dernière cotation du {reference_day.isoformat()} : donnée périmée."
    if market_open:
        if market_time and now - market_time > STALE_INTRADAY:
            return Freshness.STALE, "Marché ouvert mais cotation de plus de 30 min."
        return Freshness.DELAYED, "Cours différé (le plan gratuit ne garantit pas le temps réel)."
    return Freshness.DELAYED, f"Marché fermé : dernier cours de clôture du {reference_day.isoformat()}."


def is_session_open_bar(bar_time: datetime, tz: tzinfo, now: datetime) -> bool:
    """Vrai si une barre journalière correspond à la séance du jour, pas encore clôturée.

    bar_time : date de séance (minuit UTC, cf. parse_bar_time). On compare avec la date et l'heure
    locales de la place : même jour et avant l'heure de clôture -> séance en cours.
    """
    local_now = now.astimezone(tz)
    return bar_time.date() >= local_now.date() and local_now.hour < US_CLOSE_HOUR


# --------------------------------------------------------------------------- normalisation
def normalize_td_quote(symbol: str, raw: dict | None, result: ProviderResult, now: datetime) -> Quote:
    proxy = INDEX_PROXIES.get(symbol, {})
    tracks = proxy.get("index")

    def unavailable(note: str) -> Quote:
        return Quote(symbol=symbol, tracks_index=tracks, provenance=Provenance(
            source=result.provider, retrieved_at=result.fetched_at, from_cache=result.from_cache,
            freshness=Freshness.UNAVAILABLE, note=note))

    if not isinstance(raw, dict):
        return unavailable("Réponse absente pour ce symbole.")
    if raw.get("status") == "error":
        return unavailable(str(raw.get("message", "Erreur du fournisseur.")))

    price = to_float(raw.get("close"))
    if price is None or price <= 0:
        return unavailable("Prix absent ou invalide dans la réponse du fournisseur.")

    market_time = from_unix(raw.get("last_quote_at")) or from_unix(raw.get("timestamp"))
    trading_day = parse_day(raw.get("datetime"))
    market_open = raw.get("is_market_open") if isinstance(raw.get("is_market_open"), bool) else None
    freshness, note = quote_freshness(market_open, market_time, trading_day, now)
    if proxy:
        note = f"{note} {proxy['note']}."

    return Quote(
        symbol=symbol,
        name=raw.get("name"),
        exchange=raw.get("exchange"),
        currency=raw.get("currency"),
        price=price,
        previous_close=to_float(raw.get("previous_close")),
        change=to_float(raw.get("change")),
        change_percent=to_float(raw.get("percent_change")),
        volume=to_float(raw.get("volume")),
        trading_day=trading_day,
        market_open=market_open,
        tracks_index=tracks,
        provenance=Provenance(source=result.provider, retrieved_at=result.fetched_at, market_time=market_time,
                              freshness=freshness, from_cache=result.from_cache, note=note),
    )


def validate_bar(raw: dict, tz: tzinfo = timezone.utc) -> Bar | None:
    """Écarte une barre incohérente plutôt que de l'afficher (prix ≤ 0, haut < bas, clôture hors bornes)."""
    try:
        time_ = parse_bar_time(str(raw["datetime"]), tz)
    except (KeyError, ValueError):
        return None
    o, h, l, c, v = (to_float(raw.get(k)) for k in ("open", "high", "low", "close", "volume"))
    if c is None or c <= 0:
        return None
    if any(x is not None and x <= 0 for x in (o, h, l)):
        return None
    if h is not None and l is not None and (h < l or not (l <= c <= h)):
        return None
    if v is not None and v < 0:
        return None
    return Bar(time=time_, open=o, high=h, low=l, close=c, volume=v)


def normalize_finnhub_quote(symbol: str, raw: dict | None, result: ProviderResult, now: datetime) -> Quote:
    """Cotation Finnhub (/quote : c cours, d variation, dp variation %, pc clôture veille, t horodatage).

    L'état d'ouverture du marché n'est pas fourni : la donnée est au mieux « différée », jamais « temps réel ».
    """
    def unavailable(note: str) -> Quote:
        return Quote(symbol=symbol, provenance=Provenance(source=result.provider, retrieved_at=result.fetched_at,
                                                          from_cache=result.from_cache,
                                                          freshness=Freshness.UNAVAILABLE, note=note))

    if not isinstance(raw, dict):
        return unavailable("Réponse absente.")
    price = to_float(raw.get("c"))
    market_time = from_unix(raw.get("t"))
    if price is None or price <= 0 or market_time is None:
        return unavailable("Prix ou horodatage absent dans la réponse Finnhub.")
    if (now.date() - market_time.date()).days > STALE_AFTER_DAYS:
        freshness, note = Freshness.STALE, f"Dernière cotation du {market_time.date().isoformat()} : périmée."
    else:
        freshness, note = Freshness.DELAYED, "Cours Finnhub : dernier cours connu, présenté comme différé."
    return Quote(
        symbol=symbol, price=price, previous_close=to_float(raw.get("pc")), change=to_float(raw.get("d")),
        change_percent=to_float(raw.get("dp")), trading_day=market_time.date(),
        tracks_index=INDEX_PROXIES.get(symbol, {}).get("index"),
        provenance=Provenance(source=result.provider, retrieved_at=result.fetched_at, market_time=market_time,
                              freshness=freshness, from_cache=result.from_cache, note=note))


# --------------------------------------------------------------------------- moteur
class MarketDataEngine:
    def __init__(self, twelvedata: TwelveDataClient | None, finnhub: FinnhubClient | None,
                 fred: FredClient | None, clock=lambda: datetime.now(timezone.utc)):
        self.twelvedata = twelvedata
        self.finnhub = finnhub
        self.fred = fred
        self._now = clock

    def now(self) -> datetime:
        """Horloge du moteur (UTC) ; remplaçable dans les tests."""
        return self._now()

    async def aclose(self) -> None:
        for client in (self.twelvedata, self.finnhub, self.fred):
            if client is not None:
                await client.aclose()

    @staticmethod
    def _require(client, name: str):
        if client is None:
            raise EngineUnavailable(f"{name} n'est pas configuré (clé API absente).")
        return client

    # ---------------------------------------------------------------- cotations
    async def quotes(self, symbols: list[str]) -> list[Quote]:
        td = self._require(self.twelvedata, "Twelve Data")
        wanted = sorted({s.upper() for s in symbols})
        if not wanted:
            raise ValueError("Aucun symbole demandé.")
        if len(wanted) > MAX_QUOTE_SYMBOLS:
            raise ValueError(f"Au plus {MAX_QUOTE_SYMBOLS} symboles par requête (quota du plan gratuit).")
        per_symbol = await td.quotes_by_symbol(wanted)
        now = self._now()
        return [normalize_td_quote(s, per_symbol[s].data, per_symbol[s], now) for s in wanted]

    async def overview(self) -> list[Quote]:
        """Grands indices via les ETF qui les répliquent (indices hors plan gratuit)."""
        return await self.quotes(list(INDEX_PROXIES))

    # ---------------------------------------------------------------- historique
    async def history(self, symbol: str, interval: str = "1day", outputsize: int = 30) -> History:
        td = self._require(self.twelvedata, "Twelve Data")
        result = await td.time_series(symbol, interval, outputsize)
        meta = result.data.get("meta", {}) if isinstance(result.data, dict) else {}
        raw_values = result.data.get("values", []) if isinstance(result.data, dict) else []
        tz = exchange_tz(meta.get("exchange_timezone"))
        bars = [b for b in (validate_bar(v, tz) for v in raw_values) if b is not None]
        bars.sort(key=lambda b: b.time)
        rejected = len(raw_values) - len(bars)
        notes = [f"{rejected} barre(s) incohérente(s) écartée(s)."] if rejected else []
        provisional = interval == "1day" and bool(bars) and is_session_open_bar(bars[-1].time, tz, self._now())
        if provisional:
            notes.append(f"La barre du {bars[-1].time.date().isoformat()} est la séance EN COURS : "
                         "sa valeur de « clôture » est provisoire (dernier cours connu).")
        note = " ".join(notes) or None
        return History(
            symbol=symbol.upper(), interval=interval, currency=meta.get("currency"), exchange=meta.get("exchange"),
            asset_type=meta.get("type"), bars=bars, rejected_bars=rejected, last_bar_provisional=provisional,
            provenance=Provenance(
                source=result.provider, retrieved_at=result.fetched_at, from_cache=result.from_cache,
                market_time=bars[-1].time if bars else None,
                freshness=Freshness.HISTORICAL if bars else Freshness.UNAVAILABLE, note=note),
        )

    # ---------------------------------------------------------------- actualités
    def _news(self, raw_items: list, result: ProviderResult, limit: int) -> list[NewsItem]:
        items: list[NewsItem] = []
        for raw in raw_items:
            headline = (raw.get("headline") or "").strip() if isinstance(raw, dict) else ""
            if not headline or raw.get("id") is None:
                continue  # sans titre ni identifiant : non affichable ni traçable
            published = from_unix(raw.get("datetime"))
            related = [s.strip().upper() for s in str(raw.get("related") or "").split(",") if s.strip()]
            items.append(NewsItem(
                id=str(raw["id"]), headline=headline, summary=(raw.get("summary") or None),
                url=raw.get("url") or None, image_url=raw.get("image") or None, publisher=raw.get("source"),
                category=raw.get("category"), related_symbols=related, published_at=published,
                provenance=Provenance(source=result.provider, retrieved_at=result.fetched_at,
                                      market_time=published, from_cache=result.from_cache,
                                      freshness=Freshness.DELAYED if published else Freshness.UNAVAILABLE),
            ))
        items.sort(key=lambda n: n.published_at or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
        return items[:limit]

    async def market_news(self, category: str = "general", limit: int = 20) -> list[NewsItem]:
        fh = self._require(self.finnhub, "Finnhub")
        result = await fh.market_news(category)
        return self._news(result.data if isinstance(result.data, list) else [], result, limit)

    async def company_news(self, symbol: str, days: int = 7, limit: int = 20) -> list[NewsItem]:
        fh = self._require(self.finnhub, "Finnhub")
        end = self._now().date()
        result = await fh.company_news(symbol, end - timedelta(days=days), end)
        return self._news(result.data if isinstance(result.data, list) else [], result, limit)

    # ---------------------------------------------------------------- macroéconomie
    async def indicator(self, series_id: str) -> IndicatorValue:
        fred = self._require(self.fred, "FRED")
        meta = FRED_SERIES.get(series_id)
        if meta is None:
            raise ValueError(f"Série non suivie : {series_id}")
        result = await fred.observations(series_id, limit=2)
        obs = [o for o in result.data["observations"] if o["value"] is not None]
        latest = obs[0] if obs else None
        previous = obs[1] if len(obs) > 1 else None
        return IndicatorValue(
            series_id=series_id, theme=meta["theme"], label=meta["label"],
            value=latest["value"] if latest else None,
            observation_date=parse_day(latest["date"]) if latest else None,
            previous_value=previous["value"] if previous else None,
            previous_date=parse_day(previous["date"]) if previous else None,
            provenance=Provenance(
                source=result.provider, retrieved_at=result.fetched_at, from_cache=result.from_cache,
                freshness=Freshness.HISTORICAL if latest else Freshness.UNAVAILABLE,
                note="Indicateur publié avec un décalage ; la date est celle de la période observée."),
        )

    async def indicators(self) -> list[IndicatorValue]:
        out: list[IndicatorValue] = []
        for series_id in FRED_SERIES:
            try:
                out.append(await self.indicator(series_id))
            except ProviderError as exc:  # une série en erreur n'empêche pas les autres
                logger.warning("FRED %s indisponible : %s", series_id, exc)
                meta = FRED_SERIES[series_id]
                out.append(IndicatorValue(
                    series_id=series_id, theme=meta["theme"], label=meta["label"], value=None, observation_date=None,
                    provenance=Provenance(source="fred", retrieved_at=self._now(),
                                          freshness=Freshness.UNAVAILABLE, note=exc.message)))
        return out

    # ---------------------------------------------------------------- intelligence (Phase 5c)
    async def movement(self, symbol: str, thresholds: Thresholds = DEFAULT_THRESHOLDS) -> MovementReport:
        """Détection pour UN symbole. Erreur fournisseur -> rapport « indisponible », jamais de signal inventé."""
        symbol = symbol.upper()
        tracks = INDEX_PROXIES.get(symbol, {}).get("index")
        try:
            history = await self.history(symbol, "1day", MOVEMENT_BARS)
        except ProviderError as exc:
            return MovementReport(symbol=symbol, tracks_index=tracks, available=False, note=exc.message,
                                  provenance=Provenance(source=exc.provider, retrieved_at=self._now(),
                                                        freshness=Freshness.UNAVAILABLE, note=exc.message))
        bars = history.bars
        analysis = analyze_movements([b.close for b in bars], thresholds)
        notes = [n for n in (analysis.note, history.provenance.note) if n]
        if history.last_bar_provisional and analysis.signals:
            notes.append("Signaux calculés sur un cours provisoire (séance en cours) : à confirmer à la clôture.")
        return MovementReport(
            symbol=symbol, tracks_index=tracks, currency=history.currency, available=bool(bars),
            last_close=bars[-1].close if bars else None, last_date=bars[-1].time.date() if bars else None,
            last_bar_provisional=history.last_bar_provisional, last_change_pct=analysis.last_change_pct,
            zscore=analysis.zscore, recent_volatility_pct=analysis.recent_volatility_pct,
            reference_volatility_pct=analysis.reference_volatility_pct, volatility_ratio=analysis.volatility_ratio,
            bars=analysis.bars,
            signals=[MovementSignal(kind=sig.kind.value, severity=sig.severity, message=sig.message)
                     for sig in analysis.signals],
            note=" ".join(notes) or None, provenance=history.provenance,
        )

    async def scan_movements(self, symbols: list[str], thresholds: Thresholds = DEFAULT_THRESHOLDS,
                             reserve: int = BACKGROUND_CREDIT_RESERVE) -> list[MovementReport]:
        """Analyse une courte liste de symboles (1 crédit Twelve Data par symbole hors cache).

        Séquentiel volontairement : si le quota est atteint, les symboles suivants sont marqués
        « indisponibles » (avec le délai d'attente) au lieu de faire échouer toute la réponse.
        Tri : symboles avec signaux d'abord, puis par ampleur de la dernière variation.
        """
        self._require(self.twelvedata, "Twelve Data")
        wanted = list(dict.fromkeys(s.upper() for s in symbols if s))
        if not wanted:
            raise ValueError("Aucun symbole demandé.")
        if len(wanted) > MAX_MOVEMENT_SYMBOLS:
            raise ValueError(f"Au plus {MAX_MOVEMENT_SYMBOLS} symboles surveillés (quota du plan gratuit).")
        td = self.twelvedata
        reports: list[MovementReport] = []
        for symbol in wanted:
            if (not td.time_series_cached(symbol, "1day", MOVEMENT_BARS)
                    and td.remaining_credits() <= reserve):
                wait = max(td.credits_retry_after(reserve + 1), 1)
                note = (f"Analyse reportée pour préserver le quota Twelve Data (crédits réservés à l'affichage) : "
                        f"réessayer dans {wait:.0f} s.")
                reports.append(MovementReport(
                    symbol=symbol, tracks_index=INDEX_PROXIES.get(symbol, {}).get("index"), available=False,
                    deferred=True, note=note, provenance=Provenance(source="twelvedata", retrieved_at=self._now(),
                                                     freshness=Freshness.UNAVAILABLE, note=note)))
                continue
            reports.append(await self.movement(symbol, thresholds))
        reports.sort(key=lambda r: (not r.signals, -abs(r.last_change_pct or 0)))
        return reports

    def background_quotes_wait(self, symbols: list[str]) -> float:
        """0 si une tâche de fond peut demander ces cotations sans entamer la réserve ; sinon délai conseillé (s)."""
        td = self._require(self.twelvedata, "Twelve Data")
        cost = len(td.uncached_quote_symbols(symbols))
        if cost == 0 or td.remaining_credits() - cost >= BACKGROUND_CREDIT_RESERVE:
            return 0.0
        return max(td.credits_retry_after(cost + BACKGROUND_CREDIT_RESERVE), 1.0)

    async def earnings(self, start: date, end: date, symbols: list[str] | None = None,
                       limit: int = 50) -> list[EarningsEvent]:
        """Calendrier des résultats (Finnhub). `symbols` : filtre facultatif (sinon toutes les sociétés)."""
        fh = self._require(self.finnhub, "Finnhub")
        result = await fh.earnings_calendar(start, end)
        raw_items = result.data.get("earningsCalendar", []) if isinstance(result.data, dict) else []
        wanted = {s.upper() for s in symbols} if symbols else None
        events: list[EarningsEvent] = []
        for raw in raw_items if isinstance(raw_items, list) else []:
            if not isinstance(raw, dict):
                continue
            symbol = str(raw.get("symbol") or "").strip().upper()
            day = parse_day(raw.get("date"))
            if not symbol or day is None:
                continue  # sans symbole ni date : événement inexploitable
            if wanted is not None and symbol not in wanted:
                continue
            hour = str(raw.get("hour") or "").strip().lower()
            year, quarter = to_float(raw.get("year")), to_float(raw.get("quarter"))
            events.append(EarningsEvent(
                symbol=symbol, date=day, hour=hour if hour in HOUR_LABELS else None,
                year=int(year) if year else None, quarter=int(quarter) if quarter else None,
                eps_estimate=to_float(raw.get("epsEstimate")), eps_actual=to_float(raw.get("epsActual")),
                revenue_estimate=to_float(raw.get("revenueEstimate")),
                revenue_actual=to_float(raw.get("revenueActual")),
                provenance=Provenance(
                    source=result.provider, retrieved_at=result.fetched_at, from_cache=result.from_cache,
                    freshness=Freshness.DELAYED,
                    note="Date annoncée par Finnhub ; elle peut être modifiée par l'entreprise."),
            ))
        events.sort(key=lambda e: (e.date, e.symbol))
        return events[:limit]

    # ---------------------------------------------------------------- dashboard (Phase 7)
    MAX_LIGHT_QUOTES = 15

    async def light_quotes(self, symbols: list[str]) -> list[Quote]:
        """Cotations Finnhub (60 req/min, aucun crédit Twelve Data) pour la watchlist et les secteurs.
        Un symbole en erreur devient « indisponible » sans faire échouer les autres."""
        fh = self._require(self.finnhub, "Finnhub")
        wanted = list(dict.fromkeys(s.upper() for s in symbols if s))
        if len(wanted) > self.MAX_LIGHT_QUOTES:
            raise ValueError(f"Au plus {self.MAX_LIGHT_QUOTES} symboles.")
        out: list[Quote] = []
        for symbol in wanted:
            try:
                result = await fh.quote(symbol)
                out.append(normalize_finnhub_quote(symbol, result.data, result, self._now()))
            except ProviderError as exc:
                out.append(Quote(symbol=symbol, provenance=Provenance(
                    source="finnhub", retrieved_at=self._now(), freshness=Freshness.UNAVAILABLE, note=exc.message)))
        return out

    async def sectors(self) -> list[SectorQuote]:
        quotes = await self.light_quotes(list(SECTOR_ETFS))
        return [SectorQuote(sector=SECTOR_ETFS[q.symbol], quote=q) for q in quotes]

    async def search(self, query: str, us_only: bool = True, limit: int = 10) -> list[SearchResult]:
        """Recherche par nom ou symbole (Finnhub). `us_only` : écarte les symboles de places étrangères
        (suffixe « .XX »), car les cotations du plan gratuit Twelve Data portent surtout sur les États-Unis."""
        fh = self._require(self.finnhub, "Finnhub")
        result = await fh.search(query)
        raw = result.data.get("result", []) if isinstance(result.data, dict) else []
        out: list[SearchResult] = []
        for item in raw if isinstance(raw, list) else []:
            if not isinstance(item, dict):
                continue
            symbol = str(item.get("symbol") or "").strip().upper()
            if not symbol or len(symbol) > 15 or (us_only and ("." in symbol or ":" in symbol)):
                continue
            out.append(SearchResult(symbol=symbol, description=(item.get("description") or None),
                                    type=(item.get("type") or None)))
        return out[:limit]
