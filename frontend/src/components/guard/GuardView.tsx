"use client";

import { useState } from "react";
import { StatusMessage } from "@/components/market/StatusMessage";
import { ApiError, apiPost } from "@/lib/api";
import type { AllocationLine, GuardDecision, GuardPolicy } from "@/lib/guard";
import { formatBps } from "@/lib/guard";
import { usePolling } from "@/lib/usePolling";
import { ChainSubmit } from "./ChainSubmit";
import { DecisionCard } from "./DecisionCard";

const EXAMPLES: { label: string; values: Record<string, string> }[] = [
  { label: "Exemple accepté", values: { BTC: "2500", ETH: "2500", SP500_ETF: "3000", CASH: "2000" } },
  { label: "Exemple rejeté", values: { BTC: "4000", ETH: "2000", SP500_ETF: "4000" } },
];

/** Saisie d'une allocation en points de base. Aucune règle n'est recalculée ici : le backend décide. */
export function GuardView() {
  const { data: policy, error: policyError, loading } = usePolling<GuardPolicy>("/api/guard/policy");
  const [values, setValues] = useState<Record<string, string>>({});
  const [decision, setDecision] = useState<GuardDecision | null>(null);
  const [sent, setSent] = useState<AllocationLine[] | null>(null); // saisie évaluée, en points de base entiers
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  /** Toute modification efface l'ancienne décision : elle ne correspond plus à la saisie. */
  function change(next: Record<string, string>) {
    setValues(next);
    setDecision(null);
    setError(null);
  }

  async function submit() {
    if (!policy) return;
    setBusy(true);
    setError(null);
    setDecision(null);
    // Champ vide : actif absent. Saisie non entière : envoyée telle quelle, le moteur la rejette en l'expliquant.
    const allocations = policy.assets
      .map((asset) => ({ asset, text: (values[asset] ?? "").trim() }))
      .filter(({ text }) => text !== "")
      .map(({ asset, text }) => ({ asset, bps: /^-?\d{1,15}$/.test(text) ? Number(text) : text }));
    try {
      setDecision(await apiPost<GuardDecision>("/api/guard/evaluate", { allocations }));
      const lines = allocations.filter((l): l is AllocationLine => typeof l.bps === "number");
      setSent(lines.length > 0 && lines.length === allocations.length ? lines : null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  if (!policy) return <StatusMessage loading={loading} error={policyError} hasData={false} />;
  return (
    <form
      onSubmit={(ev) => {
        ev.preventDefault();
        submit();
      }}
    >
      <p className="text-sm text-muted">
        Capital virtuel de référence : {policy.initial_capital_usd.toLocaleString("fr-FR")} $. Le total doit faire {policy.total_bps}{" "}
        points de base ({formatBps(policy.total_bps)}), avec au plus {policy.max_asset_bps} par actif ({formatBps(policy.max_asset_bps)}
        ), sauf {policy.cash_asset}.
      </p>
      <fieldset disabled={busy} className="mt-4">
        <legend className="sr-only">Allocation en points de base</legend>
        <div className="mb-4 flex flex-wrap gap-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.label}
              type="button"
              onClick={() => change(ex.values)}
              className="rounded-full bg-surface px-3 py-1.5 text-xs transition-colors hover:bg-accent-soft"
            >
              {ex.label}
            </button>
          ))}
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          {policy.assets.map((asset) => (
            <label key={asset} className="text-sm">
              {asset} <span className="text-xs text-muted">(points de base)</span>
              <input
                type="text"
                inputMode="numeric"
                maxLength={20}
                value={values[asset] ?? ""}
                onChange={(ev) => change({ ...values, [asset]: ev.target.value })}
                className="mt-1 w-full rounded-xl bg-surface px-3 py-2 text-sm tabular-nums focus:outline-none focus:ring-2 focus:ring-burgundy/40"
              />
            </label>
          ))}
        </div>
        <button
          type="submit"
          className="mt-4 rounded-lg bg-burgundy px-4 py-2 text-sm font-medium text-white hover:bg-deep-red disabled:opacity-60"
        >
          {busy ? "Vérification…" : "Vérifier"}
        </button>
      </fieldset>
      <div aria-live="polite">
        {error && <p className="mt-3 text-sm text-negative">{error}</p>}
        {decision && <DecisionCard decision={decision} />}
        {decision && sent && <ChainSubmit allocations={sent} />}
      </div>
    </form>
  );
}
