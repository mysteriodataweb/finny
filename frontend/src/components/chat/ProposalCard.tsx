"use client";

import { FlaskConical } from "lucide-react";
import { useState } from "react";
import type { OrderProposal } from "@/lib/api";
import { ApiError, apiPost, formatNumber, formatPrice } from "@/lib/api";
import type { Order } from "@/lib/portfolio";
import { ORDER_TYPE_LABELS, usePortfolios } from "@/lib/portfolio";

/**
 * Ordre virtuel PROPOSÉ par l'IA (doc 12 : simulation assistée avec confirmation explicite).
 * Rien n'est exécuté avant le clic « Confirmer » ; le backend refait toutes les vérifications.
 */
export function ProposalCard({ proposal }: { proposal: OrderProposal }) {
  const { portfolios, selected } = usePortfolios();
  const [state, setState] = useState<"idle" | "busy" | "done" | "ignored">("idle");
  const [message, setMessage] = useState<string | null>(null);
  const portfolioId = proposal.portfolio_id ?? selected;
  const portfolioName = portfolios?.find((p) => p.id === portfolioId)?.name;

  async function confirm() {
    if (portfolioId === null) return;
    setState("busy");
    try {
      const order = await apiPost<Order>(`/api/portfolios/${portfolioId}/orders`, {
        symbol: proposal.symbol,
        side: proposal.side,
        order_type: proposal.order_type,
        ...(proposal.amount !== null ? { amount: proposal.amount } : { quantity: proposal.quantity }),
        ...(proposal.trigger_price !== null ? { trigger_price: proposal.trigger_price } : {}),
        decided_by: "ai",
        reason: proposal.rationale,
      });
      setState("done");
      setMessage(
        order.status === "executed"
          ? `Exécuté (virtuel) à ${formatPrice(order.executed_price, "USD")}.`
          : order.status === "pending"
            ? `Ordre virtuel en attente : ${order.status_reason ?? ""}`
            : `Rejeté : ${order.status_reason ?? ""}`,
      );
    } catch (e) {
      setState("idle");
      setMessage(e instanceof ApiError ? e.message : String(e));
    }
  }

  const size = proposal.amount !== null ? formatPrice(proposal.amount, "USD") : `${formatNumber(proposal.quantity, 6)} action(s)`;
  return (
    <div className="mt-3 rounded-xl border border-border bg-card p-3">
      <p className="flex items-center gap-1.5 text-xs font-medium text-accent">
        <FlaskConical className="size-3.5" aria-hidden /> Proposition d&apos;ordre VIRTUEL — à confirmer
      </p>
      <p className="mt-1 text-sm">
        <strong>{proposal.side === "buy" ? "Acheter" : "Vendre"}</strong> {size} de <strong>{proposal.symbol}</strong> ·{" "}
        {ORDER_TYPE_LABELS[proposal.order_type]}
        {proposal.trigger_price !== null && ` à ${formatPrice(proposal.trigger_price, "USD")}`}
      </p>
      <p className="mt-1 text-xs text-muted">{proposal.rationale}</p>
      {state === "idle" || state === "busy" ? (
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={confirm}
            disabled={state === "busy" || portfolioId === null}
            className="rounded-lg bg-burgundy px-3 py-1.5 text-xs font-medium text-white hover:bg-deep-red disabled:opacity-60"
          >
            Confirmer dans « {portfolioName ?? "portefeuille"} »
          </button>
          <button type="button" onClick={() => setState("ignored")} className="rounded-lg px-3 py-1.5 text-xs text-muted hover:bg-surface">
            Ignorer
          </button>
        </div>
      ) : (
        <p className="mt-2 text-xs text-muted">{state === "ignored" ? "Proposition ignorée : aucun ordre passé." : message}</p>
      )}
      {message && state === "idle" && <p className="mt-1 text-xs text-negative">{message}</p>}
      <p className="mt-2 text-[11px] text-muted">Argent fictif. Les liquidités, la position et l&apos;ouverture du marché sont revérifiées à la confirmation.</p>
    </div>
  );
}
