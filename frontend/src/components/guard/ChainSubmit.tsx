"use client";

import { useRef, useState } from "react";
import { ApiError, apiPost } from "@/lib/api";
import type { AllocationLine, RecordedDecision } from "@/lib/guard";
import { GUARD_RECORDED_EVENT } from "@/lib/guard";
import { RecordedCard } from "./RecordedCard";

/** Envoi vers Solana Devnet, en deux clics : rien ne part sans confirmation explicite. */
export function ChainSubmit({ allocations, rationale }: { allocations: AllocationLine[]; rationale?: string }) {
  const [step, setStep] = useState<"idle" | "confirm" | "busy">("idle");
  const [result, setResult] = useState<RecordedDecision | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Gardé après une coupure réseau : renvoyer la même demande ne crée pas de seconde transaction.
  const requestId = useRef<string | null>(null);

  async function submit() {
    setStep("busy");
    setError(null);
    requestId.current ??= crypto.randomUUID();
    try {
      const recorded = await apiPost<RecordedDecision>("/api/guard/decisions", {
        request_id: requestId.current,
        allocations,
        rationale: rationale ?? null,
        confirmed: true,
      });
      setResult(recorded);
      if (recorded.state === "failed") requestId.current = null; // nouvel essai possible, nouvelle demande
      window.dispatchEvent(new Event(GUARD_RECORDED_EVENT));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setStep("idle");
    }
  }

  if (result && result.state !== "failed") return <RecordedCard key={result.id} initial={result} />;
  return (
    <div className="mt-2 text-foreground">
      {result && <RecordedCard key={result.id} initial={result} />}
      {step === "idle" ? (
        <button
          type="button"
          onClick={() => setStep("confirm")}
          className="mt-1 rounded-lg bg-burgundy px-3 py-1.5 text-xs font-medium text-white hover:bg-deep-red"
        >
          {result || error ? "Réessayer sur Solana Devnet" : "Faire vérifier par Solana Devnet"}
        </button>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs">L&apos;allocation sera publique et définitive sur Devnet. Aucun argent réel.</span>
          <button
            type="button"
            onClick={submit}
            disabled={step === "busy"}
            className="rounded-lg bg-burgundy px-3 py-1.5 text-xs font-medium text-white hover:bg-deep-red disabled:opacity-60"
          >
            {step === "busy" ? "Envoi, jusqu'à 30 s…" : "Confirmer"}
          </button>
          <button
            type="button"
            onClick={() => setStep("idle")}
            disabled={step === "busy"}
            className="rounded-lg px-3 py-1.5 text-xs text-muted hover:bg-surface"
          >
            Annuler
          </button>
        </div>
      )}
      {error && (
        <p role="alert" className="mt-1 text-xs text-negative">
          {error}
        </p>
      )}
    </div>
  );
}
