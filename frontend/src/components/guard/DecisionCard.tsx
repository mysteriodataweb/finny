import { ShieldCheck, ShieldX } from "lucide-react";
import type { GuardDecision } from "@/lib/guard";
import { formatBps } from "@/lib/guard";

/** Décision du Risk Engine. `rationale` : texte de l'IA, affiché à part car il ne fait pas foi. */
export function DecisionCard({ decision, rationale }: { decision: GuardDecision; rationale?: string }) {
  const approved = decision.status === "APPROVED";
  const { details } = decision;
  const Icon = approved ? ShieldCheck : ShieldX;
  return (
    <div className="mt-3 rounded-xl border border-border bg-card p-3 text-foreground">
      <p className={`flex items-center gap-1.5 text-sm font-semibold ${approved ? "text-positive" : "text-negative"}`}>
        <Icon className="size-4" aria-hidden /> {decision.status} — décision du Risk Engine
      </p>
      {details.lines.length > 0 && (
        <ul className="mt-2 flex flex-col gap-1 text-sm">
          {details.lines.map((l, i) => (
            <li key={i} className="flex flex-wrap justify-between gap-2">
              <span>{l.asset}</span>
              <span className="tabular-nums">
                {formatBps(l.bps)}{" "}
                <span className="text-xs text-muted">{l.limit_bps === null ? "sans limite" : `max ${formatBps(l.limit_bps)}`}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 border-t border-border pt-2 text-xs text-muted">
        Total : {details.total_bps === null ? "inconnu" : formatBps(details.total_bps)} (attendu {formatBps(details.required_total_bps)})
      </p>
      {decision.reasons.length > 0 && (
        <ul className="mt-2 list-disc pl-5 text-xs text-negative">
          {decision.reasons.map((r, i) => (
            <li key={i}>{r.message}</li>
          ))}
        </ul>
      )}
      {rationale && <p className="mt-2 text-xs text-muted">Justification de l&apos;IA : {rationale}</p>}
      <p className="mt-2 text-[11px] text-muted">
        Vérifie uniquement les limites d&apos;allocation, ni les prix ni l&apos;analyse. Rien n&apos;est exécuté.
      </p>
    </div>
  );
}
