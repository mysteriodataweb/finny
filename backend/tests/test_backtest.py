"""Tests du backtesting (Phase 6c) : séries de prix construites à la main (fixtures), résultats vérifiables."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.services.backtest.engine import DayBar, metrics, run_strategy, sma, suspicious_jumps
from app.services.simulator.rules import Costs
from tests.test_engine import engine_with
from tests.test_intelligence import ts_body

FREE = Costs(fee_rate=0, spread_rate=0, slippage_rate=0)
COSTS = Costs()


def bars_from(closes, opens=None, start=date(2025, 1, 1)):
    opens = opens or closes
    return [DayBar(start + timedelta(days=i), o, c) for i, (o, c) in enumerate(zip(opens, closes))]


def test_sma_uses_only_past_and_present_values():
    values = [1, 2, 3, 4, 100]
    assert sma(values, 3, 3) == 3            # 2, 3, 4 : la valeur future 100 n'est pas utilisée
    assert sma(values, 3, 1) is None         # pas assez d'historique


def test_buy_and_hold_without_costs_follows_the_price():
    r = run_strategy("buy_and_hold", bars_from([100, 110, 121]), 0, 100, FREE)
    assert [round(v, 6) for _, v in r.equity] == [100, 110, 121]
    assert len(r.trades) == 1 and r.trades[0].day == date(2025, 1, 1)


def test_buy_and_hold_costs_are_charged():
    r = run_strategy("buy_and_hold", bars_from([100, 100]), 0, 100, COSTS)
    t = r.trades[0]
    assert t.price == pytest.approx(100.075) and r.equity[-1][1] < 100
    assert r.equity[-1][1] == pytest.approx(100 - t.fees - t.quantity * 0.075, abs=1e-4)


def test_sma_crossover_trades_on_next_open_never_same_day():
    closes = [10] * 5 + [11, 12, 13, 14, 15] + [14, 13, 12, 11, 10, 9]
    opens = [c + 0.5 for c in closes]      # ouverture différente : on vérifie quel prix est utilisé
    bars = bars_from(closes, opens)
    r = run_strategy("sma_crossover", bars, 2, 100, FREE, {"short": 2, "long": 3})
    buys = [t for t in r.trades if t.side == "buy"]
    sells = [t for t in r.trades if t.side == "sell"]
    assert buys and sells
    # Le signal d'achat apparaît à la clôture du 6e jour (indice 5) : exécution à l'OUVERTURE du 7e jour.
    assert buys[0].day == bars[6].day and buys[0].observed_open == opens[6]
    assert sells[0].day > buys[0].day


def test_no_look_ahead_future_changes_do_not_change_past_decisions():
    base = [100 + (i % 7) - (i % 3) for i in range(60)]
    altered = base[:40] + [c * 3 for c in base[40:]]  # futur complètement différent à partir de l'indice 40
    a = run_strategy("sma_crossover", bars_from(base), 10, 100, COSTS, {"short": 3, "long": 8})
    b = run_strategy("sma_crossover", bars_from(altered), 10, 100, COSTS, {"short": 3, "long": 8})
    cutoff = date(2025, 1, 1) + timedelta(days=40)
    assert [t for t in a.trades if t.day < cutoff] == [t for t in b.trades if t.day < cutoff]
    assert a.equity[:30] == b.equity[:30]  # valeurs jusqu'à la veille du changement identiques


def test_dca_invests_once_per_month():
    start = date(2025, 1, 1)
    bars = [DayBar(start + timedelta(days=i), 100, 100) for i in range(120)]  # ≈ 4 mois
    r = run_strategy("dca", bars, 0, 120, FREE, {"months": 12})
    assert len(r.trades) == 4 and r.contributions == pytest.approx(40)
    assert all(t.reason == "versement mensuel" for t in r.trades)


def test_metrics_drawdown_and_return():
    r = run_strategy("buy_and_hold", bars_from([100, 120, 90, 110]), 0, 100, FREE)
    m = metrics(r)
    assert m["total_return_pct"] == 10.0 and m["max_drawdown_pct"] == -25.0 and m["trades"] == 1
    assert m["exposure_pct"] == 100.0


def test_split_like_jump_is_flagged():
    notes = suspicious_jumps(bars_from([100, 101, 25, 26]))
    assert len(notes) == 1 and "fractionnement" in notes[0]


# ------------------------------------------------------------------ route
@pytest.fixture
def api(monkeypatch):
    from app import main

    def series(request):
        n = int(request.url.params["outputsize"])
        sym = request.url.params["symbol"]
        closes = [100 * (1.001 if sym == "SPY" else 1.002) ** i for i in range(n)]
        return ts_body(closes, start=date(2018, 1, 1))

    monkeypatch.setattr(main, "build_engine", lambda s: engine_with(td={"/time_series": series}))
    with TestClient(main.app) as client:
        yield client


def test_route_backtest_with_benchmark(api):
    r = api.post("/api/backtest", json={"symbol": "aapl", "period": "1y", "strategy": "sma_crossover",
                                        "short_window": 10, "long_window": 30})
    assert r.status_code == 200
    body = r.json()
    assert body["symbol"] == "AAPL" and body["metrics"]["days"] > 200
    assert body["benchmark"]["symbol"] == "SPY" and body["benchmark"]["metrics"]["total_return_pct"] > 0
    assert body["curve"][-1]["benchmark"] is not None and body["limitations"]


def test_route_backtest_validation(api):
    assert api.post("/api/backtest", json={"symbol": "AAPL", "strategy": "sma_crossover", "short_window": 50,
                                           "long_window": 20}).status_code == 422
    assert api.post("/api/backtest", json={"symbol": "AAPL", "period": "2y"}).status_code == 422
