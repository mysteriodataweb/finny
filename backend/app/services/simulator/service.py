"""Simulateur d'investissement virtuel (doc 3 §E, doc 12 §5). AUCUNE transaction réelle.

Rôle : valider les ordres, les exécuter UNIQUEMENT sur des cours réellement observés (règles de `rules.py`),
tenir les soldes et positions, valoriser les portefeuilles et les comparer au S&P 500 (ETF SPY).

Choix (validés le 2026-11-24, conflits C3/C4) : plusieurs portefeuilles, un portefeuille par défaut de 100 USD ;
ordres market, limit, stop loss, take profit ; actions fractionnaires ; frais 0,1 %, spread 0,05 %, slippage 0,05 %.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    Asset,
    AssetType,
    DataSource,
    DecidedBy,
    OrderSide,
    OrderStatus,
    OrderType,
    Portfolio,
    PortfolioPosition,
    PortfolioSnapshot,
    PortfolioTransaction,
    User,
)
from app.services.market_data import INDEX_PROXIES, ProviderError
from app.services.market_engine import Freshness, MarketDataEngine, Quote

from . import rules
from .rules import Costs

# Pas d'authentification avant la Phase 9 : un utilisateur local unique (domaine réservé « .invalid »).
LOCAL_USER_EMAIL = "local@finny.invalid"
DEFAULT_PORTFOLIO_NAME = "Portefeuille principal"
DEFAULT_CAPITAL = Decimal("100")
MAX_PORTFOLIOS = 5
MIN_CAPITAL, MAX_CAPITAL = Decimal("10"), Decimal("1000000")
# Une valorisation = UNE requête de cotations (≤ 5 symboles) : 4 actifs + l'ETF de référence (SPY).
MAX_SYMBOLS_PER_PORTFOLIO = 4
SNAPSHOT_EVERY = timedelta(minutes=30)
USABLE = {Freshness.DELAYED, Freshness.REAL_TIME}


def costs_from_settings() -> Costs:
    """Hypothèses de coûts lues dans la configuration (SIM_FEE_RATE, SIM_SPREAD_RATE, SIM_SLIPPAGE_RATE)."""
    from app.config import get_settings

    s = get_settings()
    return Costs(fee_rate=s.sim_fee_rate, spread_rate=s.sim_spread_rate, slippage_rate=s.sim_slippage_rate)


class SimulatorError(ValueError):
    """Demande invalide (réponse 422) : rien n'est enregistré."""


class NotFound(LookupError):
    pass


# --------------------------------------------------------------------------- portefeuilles
def local_user(session: Session) -> User:
    user = session.scalar(select(User).where(User.email == LOCAL_USER_EMAIL))
    if user is None:
        user = User(email=LOCAL_USER_EMAIL, display_name="Utilisateur local")
        session.add(user)
        session.flush()
    return user


def list_portfolios(session: Session) -> list[Portfolio]:
    """Liste les portefeuilles ; crée le portefeuille par défaut (100 USD) au premier appel."""
    user = local_user(session)
    portfolios = list(session.scalars(select(Portfolio).where(Portfolio.user_id == user.id).order_by(Portfolio.id)))
    if not portfolios:
        portfolios = [create_portfolio(session, DEFAULT_PORTFOLIO_NAME, DEFAULT_CAPITAL)]
    return portfolios


def create_portfolio(session: Session, name: str, initial_capital: Decimal) -> Portfolio:
    user = local_user(session)
    name = name.strip()
    if not name:
        raise SimulatorError("Nom de portefeuille vide.")
    if not MIN_CAPITAL <= initial_capital <= MAX_CAPITAL:
        raise SimulatorError(f"Capital initial entre {MIN_CAPITAL} et {MAX_CAPITAL} USD.")
    count = session.scalar(select(func.count()).select_from(Portfolio).where(Portfolio.user_id == user.id))
    if count >= MAX_PORTFOLIOS:
        raise SimulatorError(f"Au plus {MAX_PORTFOLIOS} portefeuilles.")
    if session.scalar(select(Portfolio.id).where(Portfolio.user_id == user.id, Portfolio.name == name)):
        raise SimulatorError("Un portefeuille porte déjà ce nom.")
    capital = rules.q_money(initial_capital)
    portfolio = Portfolio(user_id=user.id, name=name, initial_capital=capital, cash_balance=capital,
                          base_currency="USD", benchmark_symbol="SPY")
    session.add(portfolio)
    session.flush()
    return portfolio


def get_portfolio(session: Session, portfolio_id: int, lock: bool = False) -> Portfolio:
    stmt = select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == local_user(session).id)
    if lock:  # verrou de ligne (PostgreSQL) : deux traitements simultanés n'exécutent pas deux fois un ordre
        stmt = stmt.with_for_update()
    portfolio = session.scalar(stmt)
    if portfolio is None:
        raise NotFound("Portefeuille introuvable.")
    return portfolio


def get_asset(session: Session, symbol: str, quote: Quote | None = None) -> Asset:
    """Actif par symbole. Le type n'est renseigné que s'il est CONNU (ETF de référence) : jamais deviné."""
    asset = session.scalar(select(Asset).where(Asset.symbol == symbol).order_by(Asset.id))
    if asset is None:
        asset = Asset(symbol=symbol, exchange=(quote.exchange if quote and quote.exchange else ""),
                      name=quote.name if quote else None, currency=quote.currency if quote else None,
                      asset_type=AssetType.ETF if symbol in INDEX_PROXIES else None,
                      tracks_index=INDEX_PROXIES.get(symbol, {}).get("index"))
        session.add(asset)
        session.flush()
    return asset


def positions(session: Session, portfolio: Portfolio) -> list[PortfolioPosition]:
    return list(session.scalars(select(PortfolioPosition).where(PortfolioPosition.portfolio_id == portfolio.id)))


def orders(session: Session, portfolio: Portfolio, status: OrderStatus | None = None,
           limit: int = 100) -> list[PortfolioTransaction]:
    stmt = select(PortfolioTransaction).where(PortfolioTransaction.portfolio_id == portfolio.id)
    if status is not None:
        stmt = stmt.where(PortfolioTransaction.status == status)
    stmt = stmt.order_by(PortfolioTransaction.created_at.desc(), PortfolioTransaction.id.desc()).limit(limit)
    return list(session.scalars(stmt))


def _position(session: Session, portfolio: Portfolio, asset: Asset) -> PortfolioPosition | None:
    return session.get(PortfolioPosition, (portfolio.id, asset.id))


def _watched_symbols(session: Session, portfolio: Portfolio) -> set[str]:
    held = {p.asset.symbol for p in positions(session, portfolio)}
    pending = {o.asset.symbol for o in orders(session, portfolio, OrderStatus.PENDING, limit=1000)}
    return held | pending


def _source_id(session: Session, code: str) -> int | None:
    return session.scalar(select(DataSource.id).where(DataSource.code == code))


# --------------------------------------------------------------------------- ordres
@dataclass
class OrderRequest:
    symbol: str
    side: OrderSide
    order_type: OrderType
    quantity: Decimal | None = None
    amount: Decimal | None = None          # achat en montant (USD), frais compris
    trigger_price: Decimal | None = None   # limite / seuil du stop / objectif du take profit
    decided_by: DecidedBy = DecidedBy.USER
    reason: str | None = None


def _validate(session: Session, portfolio: Portfolio, req: OrderRequest) -> None:
    if (req.quantity is None) == (req.amount is None):
        raise SimulatorError("Indiquez soit une quantité, soit un montant.")
    if req.quantity is not None and req.quantity <= 0:
        raise SimulatorError("La quantité doit être strictement positive.")
    if req.quantity is not None and rules.q_qty(req.quantity) != req.quantity:
        raise SimulatorError("Quantité : 6 décimales au maximum.")
    if req.amount is not None and (req.side is not OrderSide.BUY or req.amount <= 0):
        raise SimulatorError("Le montant n'est possible que pour un achat, et doit être positif.")
    if req.order_type in (OrderType.STOP_LOSS, OrderType.TAKE_PROFIT) and req.side is not OrderSide.SELL:
        raise SimulatorError("Stop loss et take profit sont des ordres de VENTE d'une position détenue.")
    if req.order_type is OrderType.MARKET and req.trigger_price is not None:
        raise SimulatorError("Un ordre au marché n'a pas de prix limite.")
    if req.order_type is not OrderType.MARKET and (req.trigger_price is None or req.trigger_price <= 0):
        raise SimulatorError("Prix limite / seuil obligatoire et strictement positif.")
    symbols = _watched_symbols(session, portfolio) | {req.symbol}
    if len(symbols) > MAX_SYMBOLS_PER_PORTFOLIO:
        raise SimulatorError(f"Au plus {MAX_SYMBOLS_PER_PORTFOLIO} actifs différents (positions et ordres en attente) "
                             "par portefeuille : quota de cotations du plan gratuit.")


async def place_order(session: Session, engine: MarketDataEngine, portfolio_id: int, req: OrderRequest,
                      costs: Costs, now: datetime) -> PortfolioTransaction:
    """Enregistre l'ordre. Un ordre au marché est exécuté tout de suite SI le marché est ouvert et le cours
    utilisable ; sinon il reste en attente du premier cours observé à l'ouverture."""
    req.symbol = req.symbol.strip().upper()
    portfolio = get_portfolio(session, portfolio_id, lock=True)
    _validate(session, portfolio, req)

    # Un symbole inconnu doit être refusé AVANT enregistrement : on interroge le fournisseur (1 crédit, cache 60 s).
    try:
        quote = (await engine.quotes([req.symbol]))[0]
    except ProviderError as exc:
        if exc.status_code in (400, 404):  # symbole inconnu du fournisseur : demande invalide
            raise SimulatorError(f"Cotation indisponible pour {req.symbol} : {exc.message}") from exc
        raise
    if quote.price is None:
        raise SimulatorError(f"Cotation indisponible pour {req.symbol} : {quote.provenance.note}")
    asset = get_asset(session, req.symbol, quote)

    if req.side is OrderSide.SELL:
        pos = _position(session, portfolio, asset)
        held = pos.quantity if pos else Decimal(0)
        if req.quantity > held:
            raise SimulatorError(f"Position insuffisante : {held.normalize():f} {req.symbol} détenu(s).")

    quantity = req.quantity
    if quantity is None:  # achat en montant
        reference = req.trigger_price if req.order_type is OrderType.LIMIT else None
        if reference is not None:
            quantity = rules.quantity_for_amount(req.amount, reference, costs)
        else:
            est = rules.effective_price(OrderType.MARKET, OrderSide.BUY, Decimal(str(quote.price)), costs)
            quantity = rules.quantity_for_amount(req.amount, est, costs)
        if not quantity:
            raise SimulatorError("Montant trop faible pour acheter une fraction d'action.")

    if req.side is OrderSide.BUY:
        # Contrôle À LA SAISIE (estimation) ; le vrai contrôle a lieu à l'exécution, au prix observé.
        ref = req.trigger_price if req.order_type is OrderType.LIMIT else rules.effective_price(
            OrderType.MARKET, OrderSide.BUY, Decimal(str(quote.price)), costs)
        estimate = quantity * ref * (1 + costs.fee_rate)
        if estimate > portfolio.cash_balance:
            raise SimulatorError(f"Liquidités insuffisantes : environ {estimate:.2f} USD nécessaires, "
                                 f"{portfolio.cash_balance:.2f} USD disponibles.")

    order = PortfolioTransaction(
        portfolio_id=portfolio.id, asset_id=asset.id, side=req.side, order_type=req.order_type,
        status=OrderStatus.PENDING, decided_by=req.decided_by, quantity=quantity,
        trigger_price=rules.q_money(req.trigger_price) if req.trigger_price else None,
        reason=(req.reason or "").strip()[:500] or None, created_at=now)
    session.add(order)
    session.flush()

    if req.order_type is OrderType.MARKET:
        if _usable(quote):
            _execute(session, portfolio, order, quote, costs, now)
        else:
            order.status_reason = _wait_reason(quote)
    else:
        order.status_reason = "En attente d'un cours observé qui remplit la condition."
    session.flush()
    return order


def cancel_order(session: Session, portfolio_id: int, order_id: int) -> PortfolioTransaction:
    portfolio = get_portfolio(session, portfolio_id, lock=True)
    order = session.get(PortfolioTransaction, order_id)
    if order is None or order.portfolio_id != portfolio.id:
        raise NotFound("Ordre introuvable.")
    if order.status is not OrderStatus.PENDING:
        raise SimulatorError("Seul un ordre en attente peut être annulé.")
    order.status = OrderStatus.CANCELLED
    order.status_reason = "Annulé par l'utilisateur."
    session.flush()
    return order


# --------------------------------------------------------------------------- exécution
def _usable(quote: Quote) -> bool:
    return quote.price is not None and quote.provenance.freshness in USABLE and quote.market_open is True


def _wait_reason(quote: Quote) -> str:
    if quote.market_open is False:
        return "Marché fermé : exécution au premier cours observé après l'ouverture."
    return f"Cours inutilisable ({quote.provenance.freshness.value}) : nouvelle tentative au prochain cours."


def _reject(order: PortfolioTransaction, reason: str) -> None:
    order.status = OrderStatus.REJECTED
    order.status_reason = reason


def _execute(session: Session, portfolio: Portfolio, order: PortfolioTransaction, quote: Quote, costs: Costs,
             now: datetime) -> None:
    observed = Decimal(str(quote.price))
    fill = rules.compute_fill(order.order_type, order.side, order.quantity, observed, costs)
    asset = order.asset if order.asset is not None else session.get(Asset, order.asset_id)
    pos = _position(session, portfolio, asset)

    if order.side is OrderSide.BUY:
        cost = fill.gross + fill.fees
        if cost > portfolio.cash_balance:
            return _reject(order, f"Liquidités insuffisantes au moment de l'exécution : il fallait {cost:.2f} USD, "
                                  f"disponible {portfolio.cash_balance:.2f} USD.")
        portfolio.cash_balance = rules.q_money(portfolio.cash_balance - cost)
        if pos is None:
            pos = PortfolioPosition(portfolio_id=portfolio.id, asset_id=asset.id, quantity=Decimal(0),
                                    average_cost=Decimal(0))
            session.add(pos)
        pos.average_cost = rules.new_average_cost(pos.quantity, pos.average_cost, fill)
        pos.quantity = pos.quantity + fill.quantity
    else:
        if pos is None or pos.quantity < order.quantity:
            held = pos.quantity if pos else Decimal(0)
            return _reject(order, f"Position insuffisante au moment de l'exécution ({held.normalize():f} détenu(s)) : "
                                  "probablement déjà vendue par un autre ordre.")
        order.realized_pnl = rules.realized_pnl(pos.average_cost, fill)
        portfolio.cash_balance = rules.q_money(portfolio.cash_balance + fill.cash_delta_sell)
        pos.quantity = pos.quantity - fill.quantity
        if pos.quantity == 0:
            session.delete(pos)

    source_id = _source_id(session, quote.provenance.source)  # requête AVANT les modifications (autoflush)
    order.status = OrderStatus.EXECUTED
    order.observed_price = fill.observed_price
    order.executed_price = fill.price
    order.fees, order.spread_cost, order.slippage_cost = fill.fees, fill.spread_cost, fill.slippage_cost
    order.price_source_id = source_id
    order.price_observed_at = quote.provenance.market_time or quote.provenance.retrieved_at
    order.executed_at = now
    order.status_reason = ("Exécuté au cours différé observé, spread et slippage simulés."
                           if rules.uses_slippage(order.order_type) else
                           "Exécuté au cours différé observé (spread simulé), condition remplie.")
    session.flush()


def process_pending(session: Session, portfolio: Portfolio, quotes: dict[str, Quote], costs: Costs,
                    now: datetime) -> list[PortfolioTransaction]:
    """Exécute les ordres en attente dont la condition est remplie par un cours observé APRÈS leur création
    (pas d'exécution avec un prix antérieur à l'ordre). Ordre chronologique de création."""
    executed: list[PortfolioTransaction] = []
    pending = sorted(orders(session, portfolio, OrderStatus.PENDING, limit=1000), key=lambda o: (o.created_at, o.id))
    for order in pending:
        quote = quotes.get(order.asset.symbol)
        if quote is None or not _usable(quote):
            continue
        if quote.provenance.retrieved_at <= _aware(order.created_at):
            continue
        observed = Decimal(str(quote.price))
        if not rules.trigger_met(order.order_type, order.side, order.trigger_price, observed, costs):
            continue
        _execute(session, portfolio, order, quote, costs, now)
        executed.append(order)
    return executed


def _aware(dt: datetime) -> datetime:
    """SQLite (tests) rend des dates sans fuseau : elles sont en UTC par convention du projet."""
    from datetime import timezone

    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------- valorisation
@dataclass
class PositionValue:
    symbol: str
    tracks_index: str | None
    quantity: Decimal
    average_cost: Decimal
    cost_basis: Decimal
    price: Decimal | None
    market_value: Decimal | None
    unrealized_pnl: Decimal | None
    unrealized_pnl_pct: float | None
    quote: Quote | None


@dataclass
class Valuation:
    portfolio: Portfolio
    cash: Decimal
    positions: list[PositionValue]
    positions_value: Decimal | None        # None si au moins un cours manque : pas de total inventé
    total_value: Decimal | None
    return_pct: float | None               # depuis la création (capital initial)
    realized_pnl: Decimal
    unrealized_pnl: Decimal | None
    total_fees: Decimal
    benchmark: dict | None
    executed_now: list[PortfolioTransaction] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    priced_at: datetime | None = None


def _pct(a: Decimal, b: Decimal) -> float | None:
    return float(round((a / b - 1) * 100, 4)) if b else None


async def valuate(session: Session, engine: MarketDataEngine, portfolio_id: int, costs: Costs,
                  now: datetime) -> Valuation:
    """Cotations (une requête), exécution des ordres en attente, puis valorisation et instantané."""
    portfolio = get_portfolio(session, portfolio_id, lock=True)
    symbols = sorted(_watched_symbols(session, portfolio) | {portfolio.benchmark_symbol})
    notes: list[str] = []
    quotes: dict[str, Quote] = {}
    try:
        quotes = {q.symbol: q for q in await engine.quotes(symbols)}
    except ProviderError as exc:
        notes.append(f"Cours indisponibles ({exc.message}) : valorisation partielle, aucun ordre exécuté.")

    executed = process_pending(session, portfolio, quotes, costs, now) if quotes else []

    values: list[PositionValue] = []
    complete = True
    for pos in positions(session, portfolio):
        q = quotes.get(pos.asset.symbol)
        price = Decimal(str(q.price)) if q and q.price is not None and q.provenance.freshness in USABLE else None
        cost_basis = rules.q_money(pos.quantity * pos.average_cost)
        mv = rules.q_money(pos.quantity * price) if price is not None else None
        complete = complete and mv is not None
        values.append(PositionValue(
            symbol=pos.asset.symbol, tracks_index=pos.asset.tracks_index, quantity=pos.quantity,
            average_cost=pos.average_cost, cost_basis=cost_basis, price=price, market_value=mv,
            unrealized_pnl=mv - cost_basis if mv is not None else None,
            unrealized_pnl_pct=_pct(mv, cost_basis) if mv is not None else None, quote=q))
    if not complete:
        notes.append("Au moins un cours manque ou est périmé : valeur totale non calculée (jamais estimée).")

    positions_value = sum((v.market_value for v in values), Decimal(0)) if complete else None
    total = portfolio.cash_balance + positions_value if positions_value is not None else None
    sums = session.execute(
        select(func.coalesce(func.sum(PortfolioTransaction.realized_pnl), 0),
               func.coalesce(func.sum(PortfolioTransaction.fees), 0))
        .where(PortfolioTransaction.portfolio_id == portfolio.id,
               PortfolioTransaction.status == OrderStatus.EXECUTED)).one()
    realized, fees = Decimal(str(sums[0])), Decimal(str(sums[1]))

    bench_quote = quotes.get(portfolio.benchmark_symbol)
    bench_price = (Decimal(str(bench_quote.price)) if bench_quote and bench_quote.price is not None
                   and bench_quote.provenance.freshness in USABLE else None)
    if total is not None:
        _maybe_snapshot(session, portfolio, values, positions_value, total, bench_price, now)
    benchmark = _benchmark(session, portfolio, total, bench_price)

    return Valuation(
        portfolio=portfolio, cash=portfolio.cash_balance, positions=values, positions_value=positions_value,
        total_value=total, return_pct=_pct(total, portfolio.initial_capital) if total is not None else None,
        realized_pnl=realized,
        unrealized_pnl=sum((v.unrealized_pnl for v in values), Decimal(0)) if complete else None,
        total_fees=fees, benchmark=benchmark, executed_now=executed, notes=notes,
        priced_at=max((q.provenance.retrieved_at for q in quotes.values()), default=None))


def _maybe_snapshot(session: Session, portfolio: Portfolio, values: list[PositionValue], positions_value: Decimal,
                    total: Decimal, bench_price: Decimal | None, now: datetime) -> None:
    last = session.scalar(select(func.max(PortfolioSnapshot.taken_at))
                          .where(PortfolioSnapshot.portfolio_id == portfolio.id))
    if last is not None and now - _aware(last) < SNAPSHOT_EVERY:
        return
    session.add(PortfolioSnapshot(
        portfolio_id=portfolio.id, taken_at=now, cash_balance=portfolio.cash_balance,
        positions_value=positions_value, total_value=total, benchmark_price=bench_price,
        positions={v.symbol: {"quantity": str(v.quantity), "price": str(v.price)} for v in values}))
    session.flush()


def _benchmark(session: Session, portfolio: Portfolio, total: Decimal | None, bench_price: Decimal | None) -> dict | None:
    """Comparaison au S&P 500 (via SPY) depuis le PREMIER instantané qui a un prix de référence :
    même date de départ pour le portefeuille et pour l'indice (sinon la comparaison serait trompeuse)."""
    first = session.scalar(select(PortfolioSnapshot)
                           .where(PortfolioSnapshot.portfolio_id == portfolio.id,
                                  PortfolioSnapshot.benchmark_price.is_not(None))
                           .order_by(PortfolioSnapshot.taken_at).limit(1))
    if first is None:
        return None
    return {
        "symbol": portfolio.benchmark_symbol,
        "tracks_index": INDEX_PROXIES.get(portfolio.benchmark_symbol, {}).get("index"),
        "since": _aware(first.taken_at),
        "portfolio_return_pct": _pct(total, first.total_value) if total is not None else None,
        "benchmark_return_pct": _pct(bench_price, first.benchmark_price) if bench_price is not None else None,
        "note": "Hypothèse : SPY, ETF qui réplique le S&P 500 ; dividendes non inclus.",
    }


def snapshots(session: Session, portfolio_id: int, limit: int = 500) -> list[PortfolioSnapshot]:
    portfolio = get_portfolio(session, portfolio_id)
    return list(session.scalars(select(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id == portfolio.id)
                                .order_by(PortfolioSnapshot.taken_at.desc()).limit(limit)))[::-1]
