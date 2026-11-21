/** Onglets au style de la maquette (actif en gras, autres en gris). Interactifs quand les données arriveront. */
export function Tabs({ items, active = 0 }: { items: string[]; active?: number }) {
  return (
    <div role="tablist" className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
      {items.map((t, i) => (
        <span
          key={t}
          role="tab"
          aria-selected={i === active}
          className={i === active ? "font-semibold text-foreground" : "text-muted"}
        >
          {t}
        </span>
      ))}
    </div>
  );
}
