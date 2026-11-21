import { PhaseBadge } from "./PhaseBadge";
import type { NavItem } from "@/lib/nav";

export function PageHeader({ item }: { item: NavItem }) {
  return (
    <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">{item.label}</h1>
        <p className="mt-1 text-sm text-muted">{item.description}</p>
      </div>
      {item.phase !== "—" && <PhaseBadge phase={item.phase} />}
    </div>
  );
}
