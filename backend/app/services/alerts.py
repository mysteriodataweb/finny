"""Alertes de marché configurables (doc 12 §4).

- `evaluate` : règle PURE et déterministe (testable sans réseau ni base).
- Une alerte ne se déclenche QUE sur un cours réellement observé et exploitable :
  fraîcheur « différé » (jamais « périmé » ni « indisponible »). Sinon : pas de décision.
- Notification : pour l'instant affichage sur le dashboard ; l'envoi Telegram viendra en Phase 8.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertCondition, AlertStatus, MarketAlert
from app.services.market_engine import Freshness, MarketDataEngine, Quote

MAX_ACTIVE_ALERTS = 20
# Toutes les alertes actives sont vérifiées en UNE requête de cotations (1 crédit par symbole).
# 3 symboles distincts maximum : 3 crédits + 4 réservés à l'affichage = 7, la limite par minute du limiteur.
MAX_ALERT_SYMBOLS = 3
USABLE = {Freshness.DELAYED, Freshness.REAL_TIME}

CONDITION_LABELS = {
    AlertCondition.PRICE_ABOVE: "cours ≥ {t}",
    AlertCondition.PRICE_BELOW: "cours ≤ {t}",
    AlertCondition.CHANGE_PCT_UP: "variation du jour ≥ +{t} %",
    AlertCondition.CHANGE_PCT_DOWN: "variation du jour ≤ −{t} %",
}


class AlertLimitError(ValueError):
    pass


@dataclass
class Evaluation:
    triggered: bool | None       # None : donnée inexploitable, aucune décision prise
    observed: float | None = None
    reason: str | None = None


def evaluate(condition: AlertCondition, threshold: float, quote: Quote) -> Evaluation:
    if quote.provenance.freshness not in USABLE:
        return Evaluation(None, reason=f"Cours {quote.provenance.freshness.value} : alerte non évaluée.")
    if condition in (AlertCondition.PRICE_ABOVE, AlertCondition.PRICE_BELOW):
        value = quote.price
        if value is None:
            return Evaluation(None, reason="Cours absent.")
        hit = value >= threshold if condition is AlertCondition.PRICE_ABOVE else value <= threshold
    else:
        value = quote.change_percent
        if value is None:
            return Evaluation(None, reason="Variation du jour absente.")
        hit = value >= threshold if condition is AlertCondition.CHANGE_PCT_UP else value <= -threshold
    return Evaluation(hit, observed=value)


def describe(alert: MarketAlert) -> str:
    return CONDITION_LABELS[alert.condition].format(t=f"{alert.threshold.normalize():f}")


# --------------------------------------------------------------------------- base de données
def list_alerts(session: Session) -> list[MarketAlert]:
    return list(session.scalars(select(MarketAlert).order_by(MarketAlert.created_at.desc(), MarketAlert.id.desc())))


def _active(session: Session) -> list[MarketAlert]:
    return list(session.scalars(select(MarketAlert).where(MarketAlert.status == AlertStatus.ACTIVE)))


def _check_limits(session: Session, symbol: str) -> None:
    active = _active(session)
    if len(active) >= MAX_ACTIVE_ALERTS:
        raise AlertLimitError(f"Au plus {MAX_ACTIVE_ALERTS} alertes actives.")
    symbols = {a.symbol for a in active} | {symbol}
    if len(symbols) > MAX_ALERT_SYMBOLS:
        raise AlertLimitError(f"Au plus {MAX_ALERT_SYMBOLS} symboles distincts surveillés par les alertes actives "
                              "(quota du plan gratuit Twelve Data).")


def create_alert(session: Session, symbol: str, condition: AlertCondition, threshold: Decimal,
                 note: str | None = None) -> MarketAlert:
    symbol = symbol.upper()
    if threshold <= 0:
        raise ValueError("Le seuil doit être strictement positif.")
    _check_limits(session, symbol)
    alert = MarketAlert(symbol=symbol, condition=condition, threshold=threshold, note=note or None,
                        status=AlertStatus.ACTIVE)
    session.add(alert)
    session.flush()
    return alert


def get_alert(session: Session, alert_id: int) -> MarketAlert | None:
    return session.get(MarketAlert, alert_id)


def delete_alert(session: Session, alert: MarketAlert) -> None:
    session.delete(alert)
    session.flush()


def rearm_alert(session: Session, alert: MarketAlert) -> MarketAlert:
    """Réactive une alerte déclenchée ou désactivée (efface l'observation précédente)."""
    if alert.status is not AlertStatus.ACTIVE:
        _check_limits(session, alert.symbol)
    alert.status = AlertStatus.ACTIVE
    alert.triggered_at = alert.triggered_value = alert.triggered_source = alert.triggered_market_time = None
    session.flush()
    return alert


async def check_alerts(session: Session, engine: MarketDataEngine, now: datetime) -> tuple[list[MarketAlert], list[str]]:
    """Vérifie toutes les alertes actives avec UNE requête de cotations.

    Retourne (alertes nouvellement déclenchées, remarques). Les erreurs fournisseur remontent à l'appelant.
    """
    active = _active(session)
    if not active:
        return [], []
    symbols = sorted({a.symbol for a in active})[:MAX_ALERT_SYMBOLS]
    wait = engine.background_quotes_wait(symbols)
    if wait:
        return [], [f"Vérification reportée pour préserver le quota Twelve Data : réessayer dans {wait:.0f} s."]
    quotes = {q.symbol: q for q in await engine.quotes(symbols)}
    fired: list[MarketAlert] = []
    remarks: list[str] = []
    for alert in active:
        quote = quotes.get(alert.symbol)
        if quote is None:
            remarks.append(f"{alert.symbol} : non vérifiée (limite de symboles).")
            continue
        alert.last_checked_at = now
        result = evaluate(alert.condition, float(alert.threshold), quote)
        if result.triggered is None:
            remarks.append(f"{alert.symbol} : {result.reason}")
        elif result.triggered:
            alert.status = AlertStatus.TRIGGERED
            alert.triggered_at = now
            alert.triggered_value = Decimal(str(round(result.observed, 8)))
            alert.triggered_source = quote.provenance.source
            alert.triggered_market_time = quote.provenance.market_time
            fired.append(alert)
    session.flush()
    return fired, remarks
