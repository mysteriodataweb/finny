"use client";

import { useState } from "react";
import { ApiError, apiPost, formatNumber, formatPrice } from "@/lib/api";
import type { Order, OrderSide, OrderType, Valuation } from "@/lib/portfolio";
import { ORDER_TYPE_LABELS } from "@/lib/portfolio";

const TYPES_BY_SIDE: Record<OrderSide, OrderType[]> = {
  buy: ["market", "limit"],
  sell: ["market", "limit", "stop_loss", "take_profit"],
};

const TRIGGER_LABELS: Partial<Record<OrderType, string>> = {
  limit: "Prix limite",
  stop_loss: "Seuil de déclenchement",
  take_profit: "Objectif de prix",
};

const HELP: Record<OrderType, string> = {
  market: "Exécuté au dernier cours différé observé si le marché est ouvert (sinon : à l'ouverture), avec spread et slippage simulés.",
  limit: "Reste en attente tant qu'un cours observé ne permet pas d'acheter au plus / vendre au moins à ce prix.",
  stop_loss: "Vend si le cours observé passe sous le seuil, au marché : le prix obtenu peut être inférieur au seuil.",
  take_profit: "Vend quand le cours observé permet d'obtenir au moins l'objectif.",
};

function parse(value: string): number | null {
  const n = Number(value.replace(",", ".").trim());
  return value.trim() && Number.isFinite(n) && n > 0 ? n : null;
}

/** Saisie d'un ordre virtuel. Toutes les vérifications définitives sont faites par le backend. */
export function OrderForm({ portfolioId, valuation, onPlaced }: { portfolioId: number; valuation: Valuation | null; onPlaced: () => void }) {
  const [symbol, setSymbol] = useState("");
  const [side, setSide] = useState<OrderSide>("buy");
  const [type, setType] = useState<OrderType>("market");
  const [mode, setMode] = useState<"amount" | "quantity">("amount");
  const [size, setSize] = useState("");
  const [trigger, setTrigger] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const effectiveMode = side === "sell" ? "quantity" : mode;
  const held = valuation?.positions.find((p) => p.symbol === symbol.trim().toUpperCase());

  function changeSide(next: OrderSide) {
    setSide(next);
    if (!TYPES_BY_SIDE[next].includes(type)) setType("market");
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const amount = parse(size);
    const triggerPrice = type === "market" ? null : parse(trigger);
    if (!symbol.trim() || amount === null || (type !== "market" && triggerPrice === null)) {
      setMessage({ ok: false, text: "Complétez le symbole, la taille de l'ordre et, si besoin, le prix." });
      return;
    }
    setBusy(true);
    setMessage(null);
    try {
      const order = await apiPost<Order>(`/api/portfolios/${portfolioId}/orders`, {
        symbol: symbol.trim().toUpperCase(),
        side,
        order_type: type,
        ...(effectiveMode === "amount" ? { amount } : { quantity: amount }),
        ...(triggerPrice !== null ? { trigger_price: triggerPrice } : {}),
      });
      setMessage(
        order.status === "executed"
          ? {
              ok: true,
              text: `Exécuté : ${formatNumber(order.quantity, 6)} ${order.symbol} à ${formatPrice(order.executed_price, "USD")} (cours observé ${formatPrice(order.observed_price, "USD")}, frais ${formatPrice(order.fees, "USD")}).`,
            }
          : { ok: order.status === "pending", text: `${order.status === "pending" ? "Ordre en attente" : "Ordre rejeté"} : ${order.status_reason ?? ""}` },
      );
      setSize("");
      setTrigger("");
      onPlaced();
    } catch (e) {
      setMessage({ ok: false, text: e instanceof ApiError ? e.message : String(e) });
    } finally {
      setBusy(false);
    }
  }

  const input = "w-full min-w-0 rounded-lg border border-border bg-card px-2.5 py-1.5 text-sm";
  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <div className="grid grid-cols-2 gap-1 rounded-xl bg-surface p-1 text-sm" role="group" aria-label="Sens de l'ordre">
        {(["buy", "sell"] as const).map((s) => (
          <button
            key={s}
            type="button"
            aria-pressed={side === s}
            onClick={() => changeSide(s)}
            className={`rounded-lg py-1.5 font-medium ${side === s ? "bg-card shadow-sm" : "text-muted hover:text-foreground"}`}
          >
            {s === "buy" ? "Acheter" : "Vendre"}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-2 gap-2">
        <label className="flex flex-col gap-1 text-xs text-muted">
          Symbole
          <input className={input} value={symbol} maxLength={15} placeholder="AAPL" onChange={(e) => setSymbol(e.target.value.toUpperCase())} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Type d&apos;ordre
          <select className={input} value={type} onChange={(e) => setType(e.target.value as OrderType)}>
            {TYPES_BY_SIDE[side].map((t) => (
              <option key={t} value={t}>
                {ORDER_TYPE_LABELS[t]}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          <span className="flex items-center justify-between gap-2">
            {effectiveMode === "amount" ? "Montant (USD)" : "Quantité"}
            {side === "buy" && (
              <button type="button" className="text-accent hover:underline" onClick={() => setMode(mode === "amount" ? "quantity" : "amount")}>
                {mode === "amount" ? "en quantité" : "en montant"}
              </button>
            )}
          </span>
          <input className={input} inputMode="decimal" value={size} onChange={(e) => setSize(e.target.value)} placeholder={effectiveMode === "amount" ? "20" : "0,1"} />
        </label>
        {type !== "market" && (
          <label className="flex flex-col gap-1 text-xs text-muted">
            {TRIGGER_LABELS[type]} (USD)
            <input className={input} inputMode="decimal" value={trigger} onChange={(e) => setTrigger(e.target.value)} />
          </label>
        )}
      </div>

      <p className="text-xs text-muted">{HELP[type]}</p>
      {side === "sell" && (
        <p className="text-xs text-muted">
          Détenu : {held ? `${formatNumber(held.quantity, 6)} ${held.symbol}` : "aucune position sur ce symbole"}
        </p>
      )}
      {side === "buy" && valuation && <p className="text-xs text-muted">Liquidités disponibles : {formatPrice(valuation.cash, "USD")}</p>}

      <button type="submit" disabled={busy} className="rounded-xl bg-burgundy px-4 py-2 text-sm font-medium text-white hover:bg-deep-red disabled:opacity-60">
        {busy ? "Envoi…" : side === "buy" ? "Passer l'ordre d'achat virtuel" : "Passer l'ordre de vente virtuel"}
      </button>
      {message && <p className={`text-xs ${message.ok ? "text-foreground" : "text-negative"}`}>{message.text}</p>}
      {valuation && (
        <p className="text-[11px] text-muted">
          Hypothèses : frais {formatNumber(valuation.costs.fee_rate * 100, 2)} % · spread {formatNumber(valuation.costs.spread_rate * 100, 2)} % · slippage{" "}
          {formatNumber(valuation.costs.slippage_rate * 100, 2)} % (ordres au marché et stop loss). Argent fictif, aucune transaction réelle.
        </p>
      )}
    </form>
  );
}
