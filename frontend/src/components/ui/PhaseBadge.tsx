export function PhaseBadge({ phase }: { phase: string }) {
  return (
    <span className="whitespace-nowrap rounded-full bg-accent-soft px-2.5 py-0.5 text-xs font-medium text-accent">
      Phase {phase}
    </span>
  );
}
