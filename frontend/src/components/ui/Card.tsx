import type { ReactNode } from "react";

export function Card({
  title,
  action,
  children,
  className = "",
  tone = "card",
}: {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  /** "card" = blanc bordé ; "surface" = gris clair, comme les tuiles de la maquette. */
  tone?: "card" | "surface";
}) {
  const bg = tone === "surface" ? "bg-surface" : "border border-border bg-card";
  return (
    <section className={`rounded-2xl p-5 ${bg} ${className}`}>
      {(title || action) && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          {title && <h2 className="text-base font-semibold">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}
