import type { LucideIcon } from "lucide-react";
import { PhaseBadge } from "./PhaseBadge";

/**
 * Emplacement réservé pour un module pas encore connecté.
 * Règle du projet : ne jamais afficher de données inventées.
 */
export function EmptyState({
  icon: Icon,
  title,
  text,
  phase,
  compact = false,
}: {
  icon: LucideIcon;
  title: string;
  text: string;
  phase: string;
  compact?: boolean;
}) {
  return (
    <div className={`flex flex-col items-center justify-center text-center ${compact ? "py-5" : "py-10"}`}>
      <div className="mb-3 grid size-11 place-items-center rounded-full bg-surface text-muted">
        <Icon className="size-5" strokeWidth={1.8} aria-hidden />
      </div>
      <p className="text-sm font-medium">{title}</p>
      <p className="mt-1 max-w-xs text-xs text-muted">{text}</p>
      {phase !== "—" && (
        <div className="mt-3">
          <PhaseBadge phase={phase} />
        </div>
      )}
    </div>
  );
}
