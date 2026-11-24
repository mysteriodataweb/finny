"use client";

import Link from "next/link";
import { useValuation } from "@/components/simulator/useValuation";
import { formatPercent, formatPrice } from "@/lib/api";
import { usePortfolios } from "@/lib/portfolio";

/** Tuile de l'Overview : valeur du portefeuille virtuel sélectionné (aucune valeur affichée sans cours réel). */
export function PortfolioValueTile() {
  const { portfolios, selected } = usePortfolios();
  const { data } = useValuation(selected);
  const name = portfolios?.find((p) => p.id === selected)?.name;
  return (
    <Link href="/portfolio" className="block rounded-2xl bg-surface p-4 hover:bg-accent-soft">
      <p className="text-3xl font-bold tabular-nums">{data ? formatPrice(data.total_value, "USD").replace(/\s?\$US/, " $") : "—"}</p>
      <p className="mt-1 text-xs text-muted">
        {name ?? "Portefeuille virtuel"}
        {data?.return_pct !== null && data?.return_pct !== undefined && ` · ${formatPercent(data.return_pct)}`}
      </p>
    </Link>
  );
}
