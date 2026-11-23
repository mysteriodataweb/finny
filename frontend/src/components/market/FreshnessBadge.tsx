import type { Freshness, Provenance } from "@/lib/api";
import { SOURCE_LABELS, formatDateTime } from "@/lib/api";

const LABELS: Record<Freshness, { label: string; cls: string }> = {
  real_time: { label: "Temps réel", cls: "bg-positive/10 text-positive" },
  delayed: { label: "Différé", cls: "bg-amber-500/15 text-amber-700 dark:text-amber-300" },
  historical: { label: "Historique", cls: "bg-card text-muted" },
  stale: { label: "Périmé", cls: "bg-negative/10 text-negative" },
  unavailable: { label: "Indisponible", cls: "bg-negative/10 text-negative" },
};

/** Statut de fraîcheur (doc 12 : ne jamais présenter un cours différé comme du temps réel). */
export function FreshnessBadge({ freshness }: { freshness: Freshness }) {
  const { label, cls } = LABELS[freshness];
  return <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ${cls}`}>{label}</span>;
}

/** Ligne de provenance : source + heure de récupération (heure du Maroc) + note éventuelle. */
export function SourceLine({ provenance, className = "" }: { provenance: Provenance; className?: string }) {
  return (
    <p className={`text-[11px] leading-snug text-muted ${className}`} title={provenance.note ?? undefined}>
      Source : {SOURCE_LABELS[provenance.source] ?? provenance.source} · récupéré {formatDateTime(provenance.retrieved_at)}
      {provenance.from_cache ? " (cache)" : ""}
    </p>
  );
}
