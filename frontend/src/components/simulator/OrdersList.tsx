"use client";

import { X } from "lucide-react";
import { useState } from "react";
import { ApiError, SOURCE_LABELS, apiPost, formatDateTime, formatNumber, formatPrice } from "@/lib/api";
import type { Order } from "@/lib/portfolio";
import { ORDER_TYPE_LABELS, STATUS_LABELS } from "@/lib/portfolio";

const STATUS_CLS: Record<Order["status"], string> = {
  pending: "bg-amber-500/15 text-amber-700 dark:text-amber-300",
  executed: "bg-surface text-foreground",
  cancelled: "bg-surface text-muted",
  rejected: "bg-negative/10 text-negative",
};

/** Liste d'ordres virtuels. `cancellable` : bouton d'annulation sur les ordres en attente. */
export function OrdersList({ portfolioId, orders, cancellable = false, onChange, empty }: {
  portfolioId: number;
  orders: Order[];
  cancellable?: boolean;
  onChange?: () => void;
  empty: string;
}) {
  const [error, setError] = useState<string | null>(null);

  async function cancel(id: number) {
    try {
      await apiPost(`/api/portfolios/${portfolioId}/orders/${id}/cancel`, {});
      setError(null);
      onChange?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }

  if (orders.length === 0) return <p className="py-5 text-center text-sm text-muted">{empty}</p>;
  return (
    <div>
      <ul className="divide-y divide-border">
        {orders.map((o) => (
          <li key={o.id} className="flex items-start justify-between gap-3 py-2.5 first:pt-0">
            <div className="min-w-0 text-sm">
              <p>
                <span className={o.side === "buy" ? "font-semibold text-positive" : "font-semibold text-negative"}>{o.side === "buy" ? "Achat" : "Vente"}</span>{" "}
                <span className="font-semibold">{formatNumber(o.quantity, 6)} {o.symbol}</span> · {ORDER_TYPE_LABELS[o.order_type]}
                {o.trigger_price !== null && ` à ${formatPrice(o.trigger_price, "USD")}`}
                {o.decided_by === "ai" && <span className="ml-1 text-xs text-accent">(proposé par l&apos;IA)</span>}
              </p>
              {o.status === "executed" ? (
                <p className="text-[11px] text-muted">
                  {formatDateTime(o.executed_at)} · prix {formatPrice(o.executed_price, "USD")} (observé {formatPrice(o.observed_price, "USD")},{" "}
                  {SOURCE_LABELS[o.price_source ?? ""] ?? o.price_source}) · frais {formatPrice(o.fees, "USD")}
                  {o.realized_pnl !== null && (
                    <span className={o.realized_pnl >= 0 ? "text-positive" : "text-negative"}> · résultat {formatPrice(o.realized_pnl, "USD")}</span>
                  )}
                </p>
              ) : (
                <p className="text-[11px] text-muted">
                  {formatDateTime(o.created_at)}
                  {o.status_reason && ` · ${o.status_reason}`}
                </p>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ${STATUS_CLS[o.status]}`}>{STATUS_LABELS[o.status]}</span>
              {cancellable && o.status === "pending" && (
                <button type="button" onClick={() => cancel(o.id)} aria-label="Annuler l'ordre" title="Annuler" className="rounded-md p-1 text-muted hover:bg-surface hover:text-negative">
                  <X className="size-3.5" />
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {error && <p className="mt-2 text-xs text-negative">{error}</p>}
    </div>
  );
}
