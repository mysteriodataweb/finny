"use client";

import { SECTOR_LABELS } from "@/lib/sectors";
import type { SectorQuote } from "@/lib/api";
import { formatDateTime, formatPercent } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";
import { StatusMessage } from "../market/StatusMessage";

/**
 * Variation du jour des secteurs du S&P 500, via les ETF « Select Sector SPDR ».
 * Barres divergentes autour de 0 (hausse / baisse), valeur toujours écrite à côté : la couleur n'est jamais seule.
 */
export function SectorsCard() {
  const { data, error, loading } = usePolling<SectorQuote[]>("/api/market/sectors", 300_000);
  const rows = data ? [...data].sort((a, b) => (b.quote.change_percent ?? -Infinity) - (a.quote.change_percent ?? -Infinity)) : null;
  const max = rows ? Math.max(0.5, ...rows.map((r) => Math.abs(r.quote.change_percent ?? 0))) : 1;

  return (
    <div>
      {rows && (
        <ul className="space-y-1.5" aria-label="Daily change by sector">
          {rows.map((r) => {
            const pct = r.quote.change_percent;
            const width = pct === null ? 0 : (Math.abs(pct) / max) * 50;
            return (
              <li key={r.quote.symbol} className="grid grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)_4.5rem] items-center gap-2 text-xs" title={r.quote.provenance.note ?? undefined}>
                <span className="truncate">
                  {SECTOR_LABELS[r.quote.symbol] ?? r.sector} <span className="text-muted">({r.quote.symbol})</span>
                </span>
                <span className="relative h-2 rounded-full bg-surface" aria-hidden>
                  <span className="absolute inset-y-0 left-1/2 w-px bg-border" />
                  {pct !== null && (
                    <span
                      className={`absolute inset-y-0 rounded-full ${pct >= 0 ? "left-1/2 bg-positive" : "right-1/2 bg-negative"}`}
                      style={{ width: `${width}%` }}
                    />
                  )}
                </span>
                <span className={`text-right tabular-nums ${pct === null ? "text-muted" : pct >= 0 ? "text-positive" : "text-negative"}`}>
                  {pct === null ? "n/a" : formatPercent(pct)}
                </span>
              </li>
            );
          })}
        </ul>
      )}
      <StatusMessage loading={loading} error={error} hasData={!!data} />
      {data?.[0] && (
        <p className="mt-3 text-[11px] text-muted">
          Sector ETFs (not the indices themselves) · Source: Finnhub · retrieved {formatDateTime(data[0].quote.provenance.retrieved_at)} · delayed prices
        </p>
      )}
    </div>
  );
}
