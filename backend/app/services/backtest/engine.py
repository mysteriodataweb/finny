"""Backtesting historique (doc 12 §6) — calculs PURS et déterministes, jamais confiés au LLM.

Anti-biais d'anticipation (look-ahead bias) :
- un signal est calculé avec les clôtures jusqu'au jour t INCLUS ;
- il est exécuté à l'OUVERTURE du jour t+1 (on ne peut pas trader au cours de clôture qui a servi au calcul) ;
- aucune donnée postérieure au jour t n'est utilisée pour décider au jour t.

Hypothèses d'exécution : celles du simulateur (rules.Costs) : demi-spread + slippage + frais, quantités
fractionnaires, pas de levier, pas de vente à découvert. Les liquidités non investies ne rapportent rien.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date

from app.services.simulator.rules import Costs

TRADING_DAYS = 252
SPLIT_UP, SPLIT_DOWN = 0.80, -0.45  # variation d'un jour au-delà : fractionnement non ajusté possible


@dataclass(frozen=True)
class DayBar:
    day: date
    open: float | None
    close: float


@dataclass
class Trade:
    day: date
    side: str          # buy | sell
    quantity: float
    price: float       # prix effectif (spread et slippage inclus)
    observed_open: float
    fees: float
    reason: str


@dataclass
class Result:
    strategy: str
    equity: list[tuple[date, float]]   # valeur du portefeuille à chaque clôture
    trades: list[Trade] = field(default_factory=list)
    invested_days: int = 0
    contributions: float = 0.0         # capital réellement apporté (versements périodiques)
    notes: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- outils
def sma(values: list[float], window: int, end: int) -> float | None:
    """Moyenne des `window` valeurs se terminant à l'indice `end` INCLUS (aucune valeur future)."""
    if end + 1 < window:
        return None
    chunk = values[end + 1 - window:end + 1]
    return sum(chunk) / window


def _buy(cash: float, observed: float, costs: Costs, budget: float | None = None) -> tuple[float, float, float]:
    """Achat au marché à l'ouverture : (quantité, prix effectif, frais) avec tout le budget (frais compris)."""
    budget = cash if budget is None else min(budget, cash)
    price = observed * (1 + float(costs.spread_rate) / 2 + float(costs.slippage_rate))
    qty = math.floor(budget / (price * (1 + float(costs.fee_rate))) * 1e6) / 1e6
    fees = qty * price * float(costs.fee_rate)
    return qty, price, fees


def _sell_price(observed: float, costs: Costs) -> float:
    return observed * (1 - float(costs.spread_rate) / 2 - float(costs.slippage_rate))


def suspicious_jumps(bars: list[DayBar]) -> list[str]:
    out = []
    for a, b in zip(bars, bars[1:]):
        change = b.close / a.close - 1
        if change >= SPLIT_UP or change <= SPLIT_DOWN:
            out.append(f"Variation de {change * 100:+.0f} % le {b.day.isoformat()} : possible fractionnement (split) "
                       "non ajusté dans les données ; résultat à interpréter avec prudence.")
    return out


# --------------------------------------------------------------------------- stratégies
def run_strategy(strategy: str, bars: list[DayBar], start_index: int, capital: float, costs: Costs,
                 params: dict | None = None) -> Result:
    """Simule la stratégie de `bars[start_index]` à la fin. Les barres avant `start_index` servent uniquement
    de PRÉCHAUFFAGE (calcul des moyennes mobiles), jamais à trader."""
    params = params or {}
    closes = [b.close for b in bars]
    cash, qty = (capital, 0.0) if strategy != "dca" else (0.0, 0.0)
    result = Result(strategy=strategy, equity=[])
    pending: str | None = None  # décision prise à la clôture précédente, exécutée à l'ouverture
    if strategy == "buy_and_hold":
        pending = "buy"
    months_seen: set[tuple[int, int]] = set()
    n_months = params.get("months", 12)
    monthly = capital / n_months if strategy == "dca" else 0.0

    for i in range(start_index, len(bars)):
        bar = bars[i]
        # 1) Exécution à l'OUVERTURE de la décision prise la veille (ou en début de période).
        if strategy == "dca":
            key = (bar.day.year, bar.day.month)
            if key not in months_seen and len(months_seen) < n_months:
                months_seen.add(key)
                cash += monthly
                result.contributions += monthly
                pending = "buy_contribution"
        if pending and bar.open is None:
            result.notes.append(f"Ouverture absente le {bar.day.isoformat()} : ordre reporté au jour suivant.")
        elif pending in ("buy", "buy_contribution") and cash > 0:
            q, price, fees = _buy(cash, bar.open, costs)
            if q > 0:
                cash -= q * price + fees
                qty += q
                result.trades.append(Trade(bar.day, "buy", q, price, bar.open, fees,
                                           "versement mensuel" if pending == "buy_contribution" else
                                           ("achat initial" if strategy == "buy_and_hold" else "signal d'achat")))
            pending = None
        elif pending == "sell" and qty > 0:
            price = _sell_price(bar.open, costs)
            fees = qty * price * float(costs.fee_rate)
            cash += qty * price - fees
            result.trades.append(Trade(bar.day, "sell", qty, price, bar.open, fees, "signal de vente"))
            qty = 0.0
            pending = None
        else:
            pending = None if bar.open is not None else pending

        # 2) Valorisation à la CLÔTURE.
        result.equity.append((bar.day, cash + qty * bar.close))
        if qty > 0:
            result.invested_days += 1

        # 3) Décision avec les données jusqu'à AUJOURD'HUI inclus, exécutée DEMAIN.
        if strategy == "sma_crossover":
            short, long = params.get("short", 20), params.get("long", 50)
            s, l_ = sma(closes, short, i), sma(closes, long, i)
            if s is not None and l_ is not None:
                if s > l_ and qty == 0:
                    pending = "buy"
                elif s < l_ and qty > 0:
                    pending = "sell"
    if strategy != "dca":
        result.contributions = capital
    return result


# --------------------------------------------------------------------------- métriques
def metrics(result: Result) -> dict:
    values = [v for _, v in result.equity]
    if len(values) < 2 or result.contributions <= 0:
        return {"days": len(values)}
    start_day, end_day = result.equity[0][0], result.equity[-1][0]
    final = values[-1]
    total_return = final / result.contributions - 1
    years = max((end_day - start_day).days / 365.25, 1 / 365.25)
    # Rendements journaliers de la valeur, hors effet des versements (DCA) : on neutralise les jours de versement.
    contrib_days = {t.day for t in result.trades if t.reason == "versement mensuel"}
    rets = []
    for (d0, v0), (d1, v1) in zip(result.equity, result.equity[1:]):
        if v0 > 0 and d1 not in contrib_days:
            rets.append(v1 / v0 - 1)
    mean = sum(rets) / len(rets) if rets else 0.0
    std = math.sqrt(sum((r - mean) ** 2 for r in rets) / (len(rets) - 1)) if len(rets) > 1 else 0.0
    peak, worst = values[0], 0.0
    for v in values:
        peak = max(peak, v)
        if peak > 0:
            worst = min(worst, v / peak - 1)
    sells = [t for t in result.trades if t.side == "sell"]
    return {
        "start": start_day.isoformat(), "end": end_day.isoformat(), "days": len(values),
        "invested_capital": round(result.contributions, 2), "final_value": round(final, 2),
        "total_return_pct": round(total_return * 100, 2),
        # CAGR non significatif pour des versements étalés (DCA) : non calculé dans ce cas.
        "cagr_pct": (round(((final / result.contributions) ** (1 / years) - 1) * 100, 2)
                     if result.strategy != "dca" and final > 0 else None),
        "max_drawdown_pct": round(worst * 100, 2),
        "volatility_annual_pct": round(std * math.sqrt(TRADING_DAYS) * 100, 2) if std else None,
        "sharpe_ratio_rf0": round(mean / std * math.sqrt(TRADING_DAYS), 2) if std else None,
        "trades": len(result.trades), "round_trips": len(sells),
        "total_fees": round(sum(t.fees for t in result.trades), 4),
        "exposure_pct": round(result.invested_days / len(values) * 100, 1),
    }
