"""Règles d'exécution du simulateur — fonctions PURES et déterministes (doc 3 : jamais de calcul par le LLM).

Hypothèses documentées (doc 12 §5 : « Market orders must use a clearly documented execution-price assumption ») :

- Prix observé P = dernier cours Twelve Data « différé », pendant que le marché est OUVERT.
  Aucun ordre n'est exécuté marché fermé, ni sur un cours périmé ou absent.
- Spread : on ne connaît pas l'offre et la demande réelles (plan gratuit). On suppose
  prix acheteur (ask) = P × (1 + spread/2) et prix vendeur (bid) = P × (1 − spread/2).
- Slippage : les ordres « au marché » (market, stop loss) s'exécutent un peu plus mal que prévu :
  achat à P × (1 + spread/2 + slippage) ; vente à P × (1 − spread/2 − slippage).
- Limit / take profit : exécutés au prix vendeur/acheteur supposé, sans slippage, seulement si ce prix
  respecte la limite (achat : ask ≤ limite ; vente : bid ≥ limite).
- Stop loss : déclenché quand P ≤ seuil, puis exécuté comme un ordre au marché (avec slippage) :
  le prix obtenu peut donc être INFÉRIEUR au seuil, comme en réalité.
- Frais : pourcentage du montant échangé.
- Quantités fractionnaires : 6 décimales maximum, arrondi vers le bas (jamais plus que ce qu'on peut payer).
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

from app.db.models import OrderSide, OrderType

QTY_STEP = Decimal("0.000001")
MONEY_STEP = Decimal("0.00000001")


def q_qty(x: Decimal) -> Decimal:
    return x.quantize(QTY_STEP, rounding=ROUND_DOWN)


def q_money(x: Decimal) -> Decimal:
    return x.quantize(MONEY_STEP, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Costs:
    fee_rate: Decimal = Decimal("0.001")       # 0,1 % du montant
    spread_rate: Decimal = Decimal("0.0005")   # 0,05 % d'écart total acheteur/vendeur
    slippage_rate: Decimal = Decimal("0.0005")  # 0,05 % sur les ordres au marché

    def as_dict(self) -> dict[str, float]:
        return {"fee_rate": float(self.fee_rate), "spread_rate": float(self.spread_rate),
                "slippage_rate": float(self.slippage_rate)}


@dataclass(frozen=True)
class Fill:
    quantity: Decimal
    observed_price: Decimal   # P
    price: Decimal            # prix effectif par action (spread et slippage inclus)
    gross: Decimal            # quantité × prix effectif
    fees: Decimal
    spread_cost: Decimal
    slippage_cost: Decimal

    @property
    def cash_delta_buy(self) -> Decimal:
        return -(self.gross + self.fees)

    @property
    def cash_delta_sell(self) -> Decimal:
        return self.gross - self.fees


def uses_slippage(order_type: OrderType) -> bool:
    return order_type in (OrderType.MARKET, OrderType.STOP_LOSS)


def effective_price(order_type: OrderType, side: OrderSide, observed: Decimal, costs: Costs) -> Decimal:
    adj = costs.spread_rate / 2 + (costs.slippage_rate if uses_slippage(order_type) else Decimal(0))
    factor = Decimal(1) + adj if side is OrderSide.BUY else Decimal(1) - adj
    return q_money(observed * factor)


def trigger_met(order_type: OrderType, side: OrderSide, trigger: Decimal | None, observed: Decimal,
                costs: Costs) -> bool:
    """La condition de l'ordre est-elle remplie par CE cours observé ?"""
    if order_type is OrderType.MARKET:
        return True
    if trigger is None:
        return False
    if order_type is OrderType.STOP_LOSS:
        return observed <= trigger
    price = effective_price(order_type, side, observed, costs)
    if order_type is OrderType.LIMIT:
        return price <= trigger if side is OrderSide.BUY else price >= trigger
    if order_type is OrderType.TAKE_PROFIT:
        return price >= trigger
    return False


def compute_fill(order_type: OrderType, side: OrderSide, quantity: Decimal, observed: Decimal, costs: Costs) -> Fill:
    price = effective_price(order_type, side, observed, costs)
    gross = q_money(quantity * price)
    spread = q_money(quantity * observed * costs.spread_rate / 2)
    slippage = q_money(quantity * observed * costs.slippage_rate) if uses_slippage(order_type) else Decimal(0)
    return Fill(quantity=quantity, observed_price=observed, price=price, gross=gross,
                fees=q_money(gross * costs.fee_rate), spread_cost=spread, slippage_cost=slippage)


def quantity_for_amount(amount: Decimal, price_per_share: Decimal, costs: Costs) -> Decimal:
    """Quantité achetable avec `amount` (frais compris) à un prix effectif donné, arrondie vers le bas."""
    if amount <= 0 or price_per_share <= 0:
        return Decimal(0)
    return q_qty(amount / (price_per_share * (Decimal(1) + costs.fee_rate)))


def new_average_cost(old_qty: Decimal, old_avg: Decimal, fill: Fill) -> Decimal:
    """Coût moyen par action, FRAIS INCLUS (convention de la table portfolio_positions)."""
    total_qty = old_qty + fill.quantity
    return q_money((old_qty * old_avg + fill.gross + fill.fees) / total_qty)


def realized_pnl(avg_cost: Decimal, fill: Fill) -> Decimal:
    """Gain/perte réalisé d'une vente : produit net (frais déduits) − coût moyen des actions vendues."""
    return q_money(fill.gross - fill.fees - fill.quantity * avg_cost)
