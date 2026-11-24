"use client";

import { useMemo } from "react";
import { ComparisonChart } from "@/components/charts/ComparisonChart";
import type { Snapshot } from "@/lib/portfolio";

/** Portefeuille et S&P 500 (ETF SPY) en base 100 depuis le premier instantané qui a un cours de SPY. */
export function PerformanceChart({ snapshots }: { snapshots: Snapshot[] }) {
  const points = useMemo(() => {
    const start = snapshots.findIndex((s) => s.benchmark_price !== null);
    if (start < 0) return [];
    const base = snapshots[start];
    return snapshots.slice(start).map((s) => ({
      iso: s.taken_at,
      a: (s.total_value / base.total_value) * 100,
      b: s.benchmark_price !== null ? (s.benchmark_price / (base.benchmark_price as number)) * 100 : null,
    }));
  }, [snapshots]);
  return (
    <ComparisonChart
      points={points}
      labels={{ a: "Portefeuille", b: "S&P 500 (SPY)" }}
      emptyText="La courbe apparaîtra après plusieurs valorisations (un point enregistré toutes les 30 min au plus, quand la page est ouverte)."
      footnote="Base 100 au premier instantané. SPY : ETF qui réplique le S&P 500, dividendes non inclus."
    />
  );
}
