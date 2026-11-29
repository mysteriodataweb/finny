"use client";

import type { IndicatorValue } from "@/lib/api";
import { formatDate, formatNumber } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";
import { FreshnessBadge, SourceLine } from "./FreshnessBadge";
import { StatusMessage } from "./StatusMessage";

// Unités connues des séries suivies (cf. backend fred.py / docs/SOURCES_DONNEES.md).
const UNITS: Record<string, string> = {
  CPIAUCSL: "index",
  FEDFUNDS: "%",
  UNRATE: "%",
  GDP: "$ bn",
  DGS10: "%",
  DGS2: "%",
};

// Libellés anglais des séries suivies (le backend garde les siens pour le rapport en français).
const LABELS: Record<string, { theme: string; label: string }> = {
  CPIAUCSL: { theme: "Inflation", label: "Consumer Price Index (CPI, all urban consumers)" },
  FEDFUNDS: { theme: "Interest rates", label: "Effective federal funds rate" },
  UNRATE: { theme: "Unemployment", label: "US unemployment rate" },
  GDP: { theme: "GDP", label: "US nominal gross domestic product" },
  DGS10: { theme: "Bond yield", label: "10-year US Treasury yield" },
  DGS2: { theme: "Bond yield", label: "2-year US Treasury yield" },
};

/** Indicateurs macroéconomiques FRED : dernière valeur, précédente, date de la période observée. */
export function EconomyGrid({ compact = false }: { compact?: boolean }) {
  const { data, error, loading } = usePolling<IndicatorValue[]>("/api/economy/indicators", 3_600_000);

  return (
    <div>
      {data && (
        <div className={`grid gap-3 ${compact ? "grid-cols-2" : "sm:grid-cols-2 xl:grid-cols-3"}`}>
          {data.map((iv) => {
            const delta = iv.value !== null && iv.previous_value !== null ? iv.value - iv.previous_value : null;
            return (
              <div key={iv.series_id} className="rounded-2xl bg-surface p-4" title={iv.provenance.note ?? undefined}>
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-medium text-muted">{LABELS[iv.series_id]?.theme ?? iv.theme}</p>
                  <FreshnessBadge freshness={iv.provenance.freshness} />
                </div>
                <p className="mt-1 text-xl font-bold tabular-nums">
                  {formatNumber(iv.value, iv.series_id === "CPIAUCSL" || iv.series_id === "GDP" ? 1 : 2)}
                  <span className="ml-1 text-xs font-normal text-muted">{UNITS[iv.series_id]}</span>
                </p>
                {!compact && <p className="mt-1 text-xs leading-snug">{LABELS[iv.series_id]?.label ?? iv.label}</p>}
                <p className="mt-1 text-[11px] text-muted">
                  {iv.series_id} · period of {formatDate(iv.observation_date)}
                  {delta !== null && ` · ${delta >= 0 ? "+" : ""}${formatNumber(delta, 2)} vs previous`}
                </p>
              </div>
            );
          })}
        </div>
      )}
      <StatusMessage loading={loading} error={error} hasData={!!data} />
      {data?.[0] && <SourceLine provenance={data[0].provenance} className="mt-2" />}
    </div>
  );
}
