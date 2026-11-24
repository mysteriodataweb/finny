"""Backtesting : récupération de l'historique réel (Twelve Data via le moteur) et assemblage du résultat."""
from __future__ import annotations

from dataclasses import dataclass

from app.services.market_data import INDEX_PROXIES
from app.services.market_engine import MarketDataEngine
from app.services.simulator.rules import Costs

from .engine import DayBar, metrics, run_strategy, suspicious_jumps

PERIODS = {"1y": 252, "3y": 756, "5y": 1260, "10y": 2520}   # séances de bourse (≈ 252 par an)
STRATEGIES = {"buy_and_hold", "sma_crossover", "dca"}
BENCHMARK = "SPY"
MAX_LONG_WINDOW = 200

LIMITATIONS = [
    "Données journalières Twelve Data : l'ajustement des dividendes et des fractionnements n'est pas vérifié pour le "
    "plan gratuit ; les dividendes ne sont pas comptés.",
    "Exécution simulée à l'ouverture du lendemain du signal (pas de biais d'anticipation), avec les coûts du "
    "simulateur (frais, spread, slippage). Les vrais prix d'exécution auraient pu être différents.",
    "Liquidités non investies rémunérées à 0 % ; ratio de Sharpe calculé avec un taux sans risque de 0 %.",
    "Les performances passées ne préjugent pas des performances futures. Exercice pédagogique, pas un conseil.",
]


@dataclass
class BacktestRequest:
    symbol: str
    period: str = "3y"
    strategy: str = "buy_and_hold"
    capital: float = 100.0
    short_window: int = 20
    long_window: int = 50
    months: int = 12


def _bars(history) -> list[DayBar]:
    bars = history.bars[:-1] if history.last_bar_provisional else history.bars  # séance en cours exclue
    return [DayBar(b.time.date(), b.open, b.close) for b in bars]


def validate(req: BacktestRequest) -> None:
    if req.period not in PERIODS:
        raise ValueError(f"Période inconnue (valeurs : {', '.join(PERIODS)}).")
    if req.strategy not in STRATEGIES:
        raise ValueError(f"Stratégie inconnue (valeurs : {', '.join(sorted(STRATEGIES))}).")
    if not 10 <= req.capital <= 1_000_000:
        raise ValueError("Capital entre 10 et 1 000 000 USD.")
    if req.strategy == "sma_crossover" and not 2 <= req.short_window < req.long_window <= MAX_LONG_WINDOW:
        raise ValueError(f"Moyennes mobiles : 2 ≤ courte < longue ≤ {MAX_LONG_WINDOW}.")
    if req.strategy == "dca" and not 2 <= req.months <= 120:
        raise ValueError("Versements : entre 2 et 120 mois.")


async def run_backtest(engine: MarketDataEngine, req: BacktestRequest, costs: Costs) -> dict:
    req.symbol = req.symbol.strip().upper()
    validate(req)
    days = PERIODS[req.period]
    warmup = req.long_window if req.strategy == "sma_crossover" else 0
    history = await engine.history(req.symbol, "1day", days + warmup + 1)
    bars = _bars(history)
    if len(bars) < 30:
        raise ValueError(f"Historique insuffisant pour {req.symbol} ({len(bars)} séances).")
    start = max(0, len(bars) - days)
    if req.strategy == "sma_crossover":
        start = max(start, req.long_window - 1)
    notes: list[str] = []
    if len(bars) - start < days * 0.95:
        notes.append(f"Historique disponible plus court que demandé : {len(bars) - start} séances au lieu de {days}.")
    notes += suspicious_jumps(bars[start:])

    params = {"short": req.short_window, "long": req.long_window, "months": req.months}
    result = run_strategy(req.strategy, bars, start, req.capital, costs, params)
    notes += result.notes

    # Référence : SPY acheté et conservé sur les MÊMES dates (jointure stricte, aucune date inventée).
    first_day = bars[start].day
    if req.symbol == BENCHMARK:
        bench_bars = bars[start:]
    else:
        bench_hist = await engine.history(BENCHMARK, "1day", days + warmup + 1)
        bench_bars = [b for b in _bars(bench_hist) if b.day >= first_day]
    bench = run_strategy("buy_and_hold", bench_bars, 0, req.capital, costs) if len(bench_bars) > 1 else None

    bench_by_day = dict(bench.equity) if bench else {}
    curve = [{"date": d.isoformat(), "strategy": round(v, 4),
              "benchmark": round(bench_by_day[d], 4) if d in bench_by_day else None} for d, v in result.equity]
    return {
        "symbol": req.symbol, "tracks_index": INDEX_PROXIES.get(req.symbol, {}).get("index"),
        "strategy": req.strategy, "period": req.period, "parameters": params, "capital": req.capital,
        "currency": history.currency, "metrics": metrics(result),
        "benchmark": {"symbol": BENCHMARK, "tracks_index": INDEX_PROXIES[BENCHMARK]["index"],
                      "metrics": metrics(bench) if bench else None},
        "curve": curve,
        "trades": [{"date": t.day.isoformat(), "side": t.side, "quantity": round(t.quantity, 6),
                    "price": round(t.price, 4), "observed_open": round(t.observed_open, 4), "fees": round(t.fees, 4),
                    "reason": t.reason} for t in result.trades][-200:],
        "notes": notes, "limitations": LIMITATIONS, "costs": costs.as_dict(),
        "source": {"provider": history.provenance.source, "retrieved_at": history.provenance.retrieved_at.isoformat(),
                   "from_cache": history.provenance.from_cache},
    }
