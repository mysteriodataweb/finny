"use client";

/** Simulateur et portefeuilles virtuels (Phase 6a). Types alignés sur backend/app/api/routes/portfolios.py. */
import { useCallback, useEffect, useState } from "react";
import type { Provenance } from "./api";
import { ApiError, apiGet } from "./api";

export type OrderSide = "buy" | "sell";
export type OrderType = "market" | "limit" | "stop_loss" | "take_profit";
export type OrderStatus = "pending" | "executed" | "cancelled" | "rejected";

export type PortfolioSummary = {
  id: number;
  name: string;
  base_currency: string;
  initial_capital: number;
  cash_balance: number;
  benchmark_symbol: string;
  created_at: string | null;
};

export type Order = {
  id: number;
  symbol: string;
  side: OrderSide;
  order_type: OrderType;
  status: OrderStatus;
  decided_by: "user" | "ai";
  quantity: number;
  trigger_price: number | null;
  observed_price: number | null;
  executed_price: number | null;
  fees: number;
  spread_cost: number;
  slippage_cost: number;
  realized_pnl: number | null;
  price_source: string | null;
  price_observed_at: string | null;
  reason: string | null;
  status_reason: string | null;
  created_at: string | null;
  executed_at: string | null;
};

export type PositionValue = {
  symbol: string;
  tracks_index: string | null;
  quantity: number;
  average_cost: number;
  cost_basis: number;
  price: number | null;
  market_value: number | null;
  unrealized_pnl: number | null;
  unrealized_pnl_pct: number | null;
  provenance: Provenance | null;
};

export type Valuation = {
  portfolio: PortfolioSummary;
  cash: number;
  positions: PositionValue[];
  positions_value: number | null;
  total_value: number | null;
  return_pct: number | null;
  realized_pnl: number;
  unrealized_pnl: number | null;
  total_fees: number;
  benchmark: {
    symbol: string;
    tracks_index: string | null;
    since: string;
    portfolio_return_pct: number | null;
    benchmark_return_pct: number | null;
    note: string;
  } | null;
  executed_now: Order[];
  pending_orders: Order[];
  notes: string[];
  priced_at: string | null;
  costs: { fee_rate: number; spread_rate: number; slippage_rate: number };
  disclaimer: string;
};

export type Snapshot = {
  taken_at: string;
  total_value: number;
  cash_balance: number;
  positions_value: number;
  benchmark_price: number | null;
};

export const ORDER_TYPE_LABELS: Record<OrderType, string> = {
  market: "Au marché",
  limit: "Limite",
  stop_loss: "Stop loss",
  take_profit: "Take profit",
};

export const STATUS_LABELS: Record<OrderStatus, string> = {
  pending: "En attente",
  executed: "Exécuté",
  cancelled: "Annulé",
  rejected: "Rejeté",
};

const STORAGE_KEY = "finny.portfolioId";

function readStored(): number | null {
  try {
    const v = Number(localStorage.getItem(STORAGE_KEY));
    return Number.isFinite(v) && v > 0 ? v : null;
  } catch {
    return null;
  }
}

/** Liste des portefeuilles + portefeuille sélectionné (mémorisé dans ce navigateur, simple confort). */
export function usePortfolios() {
  const [portfolios, setPortfolios] = useState<PortfolioSummary[] | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const reload = useCallback(async (select?: number) => {
    try {
      const list = await apiGet<PortfolioSummary[]>("/api/portfolios");
      setPortfolios(list);
      setError(null);
      setSelected((current) => {
        const wanted = select ?? current ?? readStored();
        return list.some((p) => p.id === wanted) ? wanted : (list[0]?.id ?? null);
      });
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError(String(e), 0));
    }
  }, []);

  useEffect(() => {
    const run = async () => {
      await reload();
    };
    run();
  }, [reload]);

  useEffect(() => {
    if (selected === null) return;
    try {
      localStorage.setItem(STORAGE_KEY, String(selected));
    } catch {
      /* stockage indisponible : sans conséquence */
    }
  }, [selected]);

  return { portfolios, selected, setSelected, reload, error };
}
