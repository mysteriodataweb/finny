"""Watchlist personnalisée (doc 3 §A, doc 12 §2). Tables existantes : watchlists / watchlist_items."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Asset, Watchlist, WatchlistItem
from app.services.market_engine import MarketDataEngine
from app.services.simulator.service import SimulatorError, get_asset, local_user

DEFAULT_NAME = "Ma watchlist"
MAX_ITEMS = 15  # cotations via Finnhub (60 req/min) : 15 symboles = 15 appels, cache 60 s


def default_watchlist(session: Session) -> Watchlist:
    user = local_user(session)
    wl = session.scalar(select(Watchlist).where(Watchlist.user_id == user.id).order_by(Watchlist.id))
    if wl is None:
        wl = Watchlist(user_id=user.id, name=DEFAULT_NAME)
        session.add(wl)
        session.flush()
    return wl


def symbols(session: Session) -> list[str]:
    wl = default_watchlist(session)
    rows = session.execute(select(Asset.symbol).join(WatchlistItem, WatchlistItem.asset_id == Asset.id)
                           .where(WatchlistItem.watchlist_id == wl.id).order_by(WatchlistItem.added_at, Asset.symbol))
    return [r[0] for r in rows]


async def add(session: Session, engine: MarketDataEngine, symbol: str, name: str | None = None) -> list[str]:
    symbol = symbol.strip().upper()
    current = symbols(session)
    if symbol in current:
        return current
    if len(current) >= MAX_ITEMS:
        raise SimulatorError(f"Au plus {MAX_ITEMS} actifs dans la watchlist (quota de cotations gratuit).")
    quote = (await engine.light_quotes([symbol]))[0]
    if quote.price is None:  # symbole inconnu ou sans cotation : refusé plutôt qu'affiché vide en permanence
        raise SimulatorError(f"Aucune cotation trouvée pour {symbol} : {quote.provenance.note}")
    asset = get_asset(session, symbol)
    if name and not asset.name:
        asset.name = name[:255]
    session.add(WatchlistItem(watchlist_id=default_watchlist(session).id, asset_id=asset.id))
    session.flush()
    return symbols(session)


def remove(session: Session, symbol: str) -> list[str]:
    wl = default_watchlist(session)
    asset = session.scalar(select(Asset).where(Asset.symbol == symbol.strip().upper()))
    if asset is not None:
        item = session.get(WatchlistItem, (wl.id, asset.id))
        if item is not None:
            session.delete(item)
            session.flush()
    return symbols(session)


def names(session: Session, syms: list[str]) -> dict[str, str | None]:
    rows = session.execute(select(Asset.symbol, Asset.name).where(Asset.symbol.in_(syms)))
    return {s: n for s, n in rows}
