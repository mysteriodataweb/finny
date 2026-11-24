"""Tests du simulateur (Phase 6a).

- Règles d'exécution : fonctions pures, valeurs vérifiables à la main.
- Service : base SQLite en mémoire (toujours) et PostgreSQL si FINNY_TEST_PG_URL est défini
  (transaction annulée à la fin). Cours = FIXTURES de test, pas des données réelles.
"""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.models import (
    Asset,
    Base,
    DataSource,
    OrderSide,
    OrderStatus,
    OrderType,
    Portfolio,
    PortfolioPosition,
    PortfolioSnapshot,
    PortfolioTransaction,
    User,
)
from app.services.market_engine import Freshness, Provenance, Quote
from app.services.simulator import rules
from app.services.simulator import service as svc
from app.services.simulator.rules import Costs
from tests.test_engine import NOW, engine_with, td_quote

COSTS = Costs()
BUY, SELL = OrderSide.BUY, OrderSide.SELL
MARKET, LIMIT, STOP, TP = OrderType.MARKET, OrderType.LIMIT, OrderType.STOP_LOSS, OrderType.TAKE_PROFIT


# ------------------------------------------------------------------ règles pures
def test_effective_prices_apply_half_spread_and_slippage_only_to_market_like_orders():
    assert rules.effective_price(MARKET, BUY, D("100"), COSTS) == D("100.07500000")   # +0,025 % +0,05 %
    assert rules.effective_price(MARKET, SELL, D("100"), COSTS) == D("99.92500000")
    assert rules.effective_price(STOP, SELL, D("100"), COSTS) == D("99.92500000")
    assert rules.effective_price(LIMIT, BUY, D("100"), COSTS) == D("100.02500000")    # pas de slippage
    assert rules.effective_price(TP, SELL, D("100"), COSTS) == D("99.97500000")


def test_market_buy_fill_costs():
    fill = rules.compute_fill(MARKET, BUY, D("0.5"), D("100"), COSTS)
    assert fill.gross == D("50.03750000")
    assert fill.fees == D("0.05003750")           # 0,1 % du montant
    assert fill.spread_cost == D("0.01250000")    # 0,5 × 100 × 0,025 %
    assert fill.slippage_cost == D("0.02500000")  # 0,5 × 100 × 0,05 %
    assert fill.cash_delta_buy == D("-50.08753750")


@pytest.mark.parametrize("order_type,side,trigger,observed,expected", [
    (LIMIT, BUY, D("100"), D("100"), False),      # ask = 100,025 > 100 : pas encore
    (LIMIT, BUY, D("100"), D("99.97"), True),     # ask = 99,995 ≤ 100
    (LIMIT, SELL, D("110"), D("110"), False),     # bid = 109,9725 < 110
    (LIMIT, SELL, D("110"), D("110.05"), True),
    (TP, SELL, D("120"), D("120.1"), True),
    (TP, SELL, D("120"), D("119"), False),
    (STOP, SELL, D("90"), D("90.01"), False),
    (STOP, SELL, D("90"), D("85"), True),         # décrochage sous le seuil : déclenché
    (MARKET, BUY, None, D("1"), True),
])
def test_trigger_conditions(order_type, side, trigger, observed, expected):
    assert rules.trigger_met(order_type, side, trigger, observed, COSTS) is expected


def test_stop_loss_gap_executes_below_the_stop_like_in_reality():
    fill = rules.compute_fill(STOP, SELL, D("1"), D("85"), COSTS)
    assert fill.price < D("90") and fill.price == D("84.93625000")


def test_quantity_for_amount_never_overspends():
    price = rules.effective_price(MARKET, BUY, D("187.33"), COSTS)
    qty = rules.quantity_for_amount(D("20"), price, COSTS)
    fill = rules.compute_fill(MARKET, BUY, qty, D("187.33"), COSTS)
    assert qty == rules.q_qty(qty) and fill.gross + fill.fees <= D("20")


def test_average_cost_includes_fees_and_realized_pnl_deducts_them():
    buy = rules.compute_fill(MARKET, BUY, D("1"), D("100"), COSTS)
    avg = rules.new_average_cost(D("0"), D("0"), buy)
    assert avg == buy.gross + buy.fees
    sell = rules.compute_fill(MARKET, SELL, D("1"), D("100"), COSTS)
    # aller-retour au même cours : la perte = frais + spread + slippage des deux côtés
    pnl = rules.realized_pnl(avg, sell)
    assert pnl == sell.gross - sell.fees - avg and pnl < 0


# ------------------------------------------------------------------ base de test
@compiles(BigInteger, "sqlite")
def _bigint_sqlite(type_, compiler, **kw):  # SQLite n'auto-incrémente que INTEGER (tests uniquement)
    return "INTEGER"


@compiles(JSONB, "sqlite")
def _jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


TABLES = [t.__table__ for t in (DataSource, User, Asset, Portfolio, PortfolioPosition, PortfolioTransaction,
                                PortfolioSnapshot)]
BACKENDS = ["sqlite"] + (["postgresql"] if os.environ.get("FINNY_TEST_PG_URL") else [])


@pytest.fixture(params=BACKENDS)
def db(request):
    if request.param == "sqlite":
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine, tables=TABLES)
        with Session(engine, expire_on_commit=False) as s:
            s.add(DataSource(code="twelvedata", name="Twelve Data"))
            s.flush()
            yield s
        return
    engine = create_engine(os.environ["FINNY_TEST_PG_URL"])  # base migrée (alembic upgrade head)
    conn = engine.connect()
    trans = conn.begin()
    with Session(bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False) as s:
        yield s
    trans.rollback()
    conn.close()


def quote(symbol="AAPL", price=100.0, open_=True, freshness=Freshness.DELAYED, retrieved=None, change=0.5):
    retrieved = retrieved or NOW + timedelta(minutes=1)
    return Quote(symbol=symbol, price=price, change_percent=change, market_open=open_, currency="USD",
                 provenance=Provenance(source="twelvedata", retrieved_at=retrieved, market_time=retrieved,
                                       freshness=freshness))


def quote_route(prices: dict, is_open=True):
    """Mock Twelve Data /quote avec des cours modifiables par le test."""
    ts = int((NOW - timedelta(minutes=2)).timestamp())

    def handler(request):
        syms = request.url.params["symbol"].split(",")
        body = {s: td_quote(s, close=str(prices.get(s, 100)), is_open=is_open, day="2026-11-23", ts=ts) for s in syms}
        return body if len(syms) > 1 else body[syms[0]]
    return handler


def run(coro):
    return asyncio.run(coro)


def order(sym, side, typ, qty=None, amount=None, trigger=None):
    return svc.OrderRequest(symbol=sym, side=side, order_type=typ, quantity=None if qty is None else D(qty),
                            amount=None if amount is None else D(amount), trigger_price=None if trigger is None else D(trigger))


# ------------------------------------------------------------------ portefeuilles
def test_default_portfolio_created_once_with_100_usd(db):
    first = svc.list_portfolios(db)
    again = svc.list_portfolios(db)
    assert len(first) == 1 and [p.id for p in again] == [first[0].id]
    assert first[0].initial_capital == D("100") and first[0].cash_balance == D("100")


def test_portfolio_creation_rules(db):
    svc.list_portfolios(db)
    p = svc.create_portfolio(db, "Prudent", D("500"))
    assert p.cash_balance == D("500")
    with pytest.raises(svc.SimulatorError):
        svc.create_portfolio(db, "Prudent", D("100"))   # nom déjà pris
    with pytest.raises(svc.SimulatorError):
        svc.create_portfolio(db, "Trop petit", D("5"))
    for i in range(3):
        svc.create_portfolio(db, f"P{i}", D("100"))
    with pytest.raises(svc.SimulatorError):
        svc.create_portfolio(db, "Sixième", D("100"))


# ------------------------------------------------------------------ ordres
def test_market_buy_executes_when_open_and_updates_cash_and_position(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100})})
    o = run(svc.place_order(db, eng, pid, order("aapl", BUY, MARKET, qty="0.5"), COSTS, NOW))
    assert o.status is OrderStatus.EXECUTED and o.observed_price == D("100") and o.executed_price == D("100.075")
    assert o.price_source_id is not None and o.price_observed_at is not None
    p = svc.get_portfolio(db, pid)
    assert p.cash_balance == D("49.91246250")
    pos = svc.positions(db, p)[0]
    assert pos.quantity == D("0.5") and pos.average_cost == D("100.17507500")


def test_market_order_waits_when_market_closed_then_fills_after_open(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100}, is_open=False)})
    o = run(svc.place_order(db, eng, pid, order("AAPL", BUY, MARKET, amount="20"), COSTS, NOW))
    assert o.status is OrderStatus.PENDING and "Marché fermé" in o.status_reason
    p = svc.get_portfolio(db, pid)
    assert svc.process_pending(db, p, {"AAPL": quote(open_=False)}, COSTS, NOW) == []
    done = svc.process_pending(db, p, {"AAPL": quote(price=101)}, COSTS, NOW)
    assert done == [o] and o.status is OrderStatus.EXECUTED and o.observed_price == D("101")


def test_pending_order_ignores_prices_observed_before_it_was_placed(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100})})
    o = run(svc.place_order(db, eng, pid, order("AAPL", BUY, LIMIT, qty="0.1", trigger="95"), COSTS, NOW))
    p = svc.get_portfolio(db, pid)
    stale_obs = quote(price=90, retrieved=NOW - timedelta(seconds=30))   # antérieur à l'ordre
    assert svc.process_pending(db, p, {"AAPL": stale_obs}, COSTS, NOW) == []
    assert svc.process_pending(db, p, {"AAPL": quote(price=96)}, COSTS, NOW) == []   # condition non remplie
    assert svc.process_pending(db, p, {"AAPL": quote(price=94)}, COSTS, NOW) == [o]
    assert o.executed_price == D("94.0235")  # ask = 94 × 1,00025, pas de slippage


@pytest.mark.parametrize("freshness", [Freshness.STALE, Freshness.UNAVAILABLE])
def test_no_execution_on_unusable_quote(db, freshness):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100})})
    run(svc.place_order(db, eng, pid, order("AAPL", BUY, LIMIT, qty="0.1", trigger="95"), COSTS, NOW))
    p = svc.get_portfolio(db, pid)
    assert svc.process_pending(db, p, {"AAPL": quote(price=50, freshness=freshness)}, COSTS, NOW) == []


def test_validation_errors_are_not_recorded(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100, "NVDA": 180})})
    bad = [
        order("AAPL", BUY, MARKET),                                  # ni quantité ni montant
        order("AAPL", BUY, MARKET, qty="1", amount="10"),            # les deux
        order("AAPL", BUY, STOP, qty="1", trigger="90"),             # stop loss à l'achat
        order("AAPL", BUY, LIMIT, qty="1"),                          # limite manquante
        order("AAPL", SELL, MARKET, qty="1"),                        # rien à vendre
        order("AAPL", SELL, MARKET, amount="10"),                    # montant à la vente
        order("NVDA", BUY, MARKET, qty="1"),                         # 180 $ > 100 $ de liquidités
        order("AAPL", BUY, MARKET, qty="0.0000001"),                 # 7 décimales
    ]
    for req in bad:
        with pytest.raises(svc.SimulatorError):
            run(svc.place_order(db, eng, pid, req, COSTS, NOW))
    assert svc.orders(db, svc.get_portfolio(db, pid)) == []


def test_symbol_limit_per_portfolio(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({})})
    for sym in ("A", "B", "C", "D"):
        run(svc.place_order(db, eng, pid, order(sym, BUY, LIMIT, qty="0.01", trigger="50"), COSTS, NOW))
    with pytest.raises(svc.SimulatorError):
        run(svc.place_order(db, eng, pid, order("E", BUY, LIMIT, qty="0.01", trigger="50"), COSTS, NOW))


def test_stop_loss_and_take_profit_on_same_shares_only_one_executes(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100})})
    run(svc.place_order(db, eng, pid, order("AAPL", BUY, MARKET, qty="0.5"), COSTS, NOW))
    sl = run(svc.place_order(db, eng, pid, order("AAPL", SELL, STOP, qty="0.5", trigger="90"), COSTS, NOW))
    tp = run(svc.place_order(db, eng, pid, order("AAPL", SELL, TP, qty="0.5", trigger="120"), COSTS, NOW))
    p = svc.get_portfolio(db, pid)
    assert svc.process_pending(db, p, {"AAPL": quote(price=85)}, COSTS, NOW) == [sl]
    assert sl.realized_pnl < 0 and svc.positions(db, p) == []
    svc.process_pending(db, p, {"AAPL": quote(price=130)}, COSTS, NOW)
    assert tp.status is OrderStatus.REJECTED and "Position insuffisante" in tp.status_reason


def test_buy_rejected_at_execution_if_cash_was_spent_meanwhile(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100})})
    first = run(svc.place_order(db, eng, pid, order("AAPL", BUY, LIMIT, qty="0.9", trigger="99"), COSTS, NOW))
    second = run(svc.place_order(db, eng, pid, order("AAPL", BUY, LIMIT, qty="0.9", trigger="99"), COSTS, NOW))
    p = svc.get_portfolio(db, pid)
    svc.process_pending(db, p, {"AAPL": quote(price=98)}, COSTS, NOW)
    assert first.status is OrderStatus.EXECUTED
    assert second.status is OrderStatus.REJECTED and "Liquidités insuffisantes" in second.status_reason
    assert p.cash_balance >= 0


def test_cancel_only_pending(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100})})
    o = run(svc.place_order(db, eng, pid, order("AAPL", BUY, LIMIT, qty="0.1", trigger="90"), COSTS, NOW))
    assert svc.cancel_order(db, pid, o.id).status is OrderStatus.CANCELLED
    with pytest.raises(svc.SimulatorError):
        svc.cancel_order(db, pid, o.id)


# ------------------------------------------------------------------ valorisation
def test_valuation_benchmark_and_snapshot(db):
    pid = svc.list_portfolios(db)[0].id
    prices = {"AAPL": 100, "SPY": 500}
    eng = engine_with(td={"/quote": quote_route(prices)})
    run(svc.place_order(db, eng, pid, order("AAPL", BUY, MARKET, qty="0.5"), COSTS, NOW))
    v = run(svc.valuate(db, eng, pid, COSTS, NOW))
    assert v.total_value == v.cash + D("50") and v.positions[0].unrealized_pnl < 0   # coûts d'entrée
    assert v.benchmark["benchmark_return_pct"] == 0.0 and v.total_fees == D("0.0500375")
    assert len(svc.snapshots(db, pid)) == 1

    prices.update(AAPL=110, SPY=505)
    eng.twelvedata._cache.clear()
    later = NOW + timedelta(hours=1)
    v2 = run(svc.valuate(db, eng, pid, COSTS, later))
    assert v2.positions[0].market_value == D("55.00000000")
    assert v2.benchmark["benchmark_return_pct"] == 1.0
    assert v2.benchmark["portfolio_return_pct"] == pytest.approx(5 / float(v.total_value) * 100, abs=1e-3)
    assert len(svc.snapshots(db, pid)) == 2


def test_valuation_never_invents_total_when_a_price_is_missing(db):
    pid = svc.list_portfolios(db)[0].id
    eng = engine_with(td={"/quote": quote_route({"AAPL": 100, "SPY": 500})})
    run(svc.place_order(db, eng, pid, order("AAPL", BUY, MARKET, qty="0.5"), COSTS, NOW))
    stale = engine_with(td={"/quote": lambda r: {s: td_quote(s, day="2026-11-01") for s in r.url.params["symbol"].split(",")}})
    v = run(svc.valuate(db, stale, pid, COSTS, NOW))
    assert v.total_value is None and v.positions[0].market_value is None and v.notes


# ------------------------------------------------------------------ routes HTTP
@pytest.fixture
def api(monkeypatch):
    from app import main
    from app.api import deps

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine, tables=TABLES)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as s, s.begin():
        s.add(DataSource(code="twelvedata", name="Twelve Data"))
    prices = {"AAPL": 100, "SPY": 500}

    def unknown_aware(request):
        if "ZZZZ" in request.url.params["symbol"]:
            return {"code": 404, "message": "**symbol** not found", "status": "error"}
        return quote_route(prices)(request)

    monkeypatch.setattr(main, "build_engine", lambda s: engine_with(td={"/quote": unknown_aware}))

    def db_dep():
        with factory() as s, s.begin():
            yield s

    main.app.dependency_overrides[deps.get_db] = db_dep
    with TestClient(main.app) as client:
        yield client
    main.app.dependency_overrides.clear()


def test_route_full_flow(api):
    portfolios = api.get("/api/portfolios").json()
    assert portfolios[0]["initial_capital"] == 100.0
    pid = portfolios[0]["id"]
    r = api.post(f"/api/portfolios/{pid}/orders", json={"symbol": "aapl", "side": "buy", "order_type": "market",
                                                          "amount": 20})
    assert r.status_code == 201 and r.json()["status"] == "executed" and r.json()["price_source"] == "twelvedata"
    r = api.post(f"/api/portfolios/{pid}/orders", json={"symbol": "AAPL", "side": "sell", "order_type": "stop_loss",
                                                          "quantity": 0.1, "trigger_price": 90})
    assert r.status_code == 201 and r.json()["status"] == "pending"
    v = api.get(f"/api/portfolios/{pid}").json()
    assert v["positions"][0]["symbol"] == "AAPL" and len(v["pending_orders"]) == 1
    assert v["costs"]["fee_rate"] == 0.001 and "aucune transaction réelle" in v["disclaimer"]
    cancelled = api.post(f"/api/portfolios/{pid}/orders/{r.json()['id']}/cancel").json()
    assert cancelled["status"] == "cancelled"
    assert len(api.get(f"/api/portfolios/{pid}/orders").json()) == 2
    assert len(api.get(f"/api/portfolios/{pid}/snapshots").json()) == 1


def test_route_errors(api):
    pid = api.get("/api/portfolios").json()[0]["id"]
    bad = api.post(f"/api/portfolios/{pid}/orders", json={"symbol": "AAPL", "side": "buy", "order_type": "limit",
                                                            "quantity": 1})
    assert bad.status_code == 422 and "limite" in bad.json()["detail"]
    unknown = api.post(f"/api/portfolios/{pid}/orders", json={"symbol": "ZZZZ", "side": "buy",
                                                                "order_type": "market", "quantity": 1})
    assert unknown.status_code == 422 and "indisponible" in unknown.json()["detail"]
    assert api.get("/api/portfolios/999").status_code == 404
    assert api.post("/api/portfolios", json={"name": "X", "initial_capital": 1}).status_code == 422


def test_quote_cache_is_per_symbol_so_spy_is_paid_once():
    seen = []

    def handler(request):
        syms = request.url.params["symbol"].split(",")
        seen.append(syms)
        return quote_route({})(request)

    eng = engine_with(td={"/quote": handler})
    run(eng.quotes(["SPY", "QQQ", "DIA"]))           # Overview : 3 crédits
    run(eng.quotes(["AAPL", "SPY"]))                 # Portefeuille : seul AAPL est demandé
    assert seen == [["DIA", "QQQ", "SPY"], ["AAPL"]]
    assert eng.twelvedata.remaining_credits() == 3
    quotes = run(eng.quotes(["AAPL", "SPY"]))
    assert all(q.provenance.from_cache for q in quotes) and len(seen) == 2
