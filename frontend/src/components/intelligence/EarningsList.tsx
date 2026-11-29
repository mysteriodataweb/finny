"use client";

import { useState } from "react";
import type { EarningsEvent } from "@/lib/api";
import { formatDate, formatNumber } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";
import { SourceLine } from "../market/FreshnessBadge";
import { StatusMessage } from "../market/StatusMessage";

const HOURS: Record<string, string> = {
  bmo: "before the open",
  amc: "after the close",
  dmh: "during the session",
};

function compact(value: number | null): string {
  if (value === null) return "—";
  return value.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 1 });
}

/** Publications de résultats à venir (Finnhub). Rafraîchi toutes les heures (cache backend 1 h). */
export function EarningsList({ days = 14 }: { days?: number }) {
  const [scope, setScope] = useState<"followed" | "all">("followed");
  const { data, error, loading } = usePolling<EarningsEvent[]>(
    `/api/intelligence/earnings?days=${days}&scope=${scope}&limit=${scope === "all" ? 30 : 50}`,
    3_600_000,
  );

  return (
    <div>
      <div className="mb-3 flex gap-1 text-xs" role="group" aria-label="Companies shown">
        {(["followed", "all"] as const).map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setScope(s)}
            aria-pressed={scope === s}
            className={`rounded-full px-2.5 py-1 ${scope === s ? "bg-burgundy text-white" : "bg-surface text-muted hover:text-foreground"}`}
          >
            {s === "followed" ? "Followed large caps" : "All"}
          </button>
        ))}
      </div>
      {data && data.length === 0 && (
        <p className="py-5 text-center text-sm text-muted">No earnings releases announced in the next {days} days.</p>
      )}
      {data && data.length > 0 && (
        <ul className="divide-y divide-border">
          {data.map((e) => (
            <li key={`${e.symbol}-${e.date}`} className="flex items-start justify-between gap-3 py-2.5 first:pt-0">
              <div className="min-w-0">
                <p className="text-sm font-semibold">
                  {e.symbol}
                  {e.quarter && e.year && <span className="ml-1 text-xs font-normal text-muted">T{e.quarter} {e.year}</span>}
                </p>
                <p className="text-[11px] text-muted">
                  {formatDate(e.date)}
                  {e.hour && ` · ${HOURS[e.hour]}`}
                </p>
              </div>
              <div className="text-right text-[11px] text-muted">
                {e.eps_actual !== null ? (
                  <p>
                    Reported EPS <span className="font-medium text-foreground">{formatNumber(e.eps_actual)}</span>
                  </p>
                ) : (
                  <p>Estimated EPS {formatNumber(e.eps_estimate)}</p>
                )}
                <p>Estimated revenue {compact(e.revenue_estimate)}</p>
              </div>
            </li>
          ))}
        </ul>
      )}
      <StatusMessage loading={loading} error={error} hasData={!!data} />
      {data?.[0] && (
        <>
          <SourceLine provenance={data[0].provenance} className="mt-2" />
          <p className="mt-1 text-[11px] text-muted">EPS = earnings per share. Analyst estimates, not results; companies may change dates.</p>
        </>
      )}
    </div>
  );
}
