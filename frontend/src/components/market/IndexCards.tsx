"use client";

import { TrendingDown, TrendingUp } from "lucide-react";
import type { Quote } from "@/lib/api";
import { formatDate, formatPercent, formatPrice } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";
import { FreshnessBadge, SourceLine } from "./FreshnessBadge";
import { StatusMessage } from "./StatusMessage";

/** Grands indices via les ETF qui les répliquent (SPY, QQQ, DIA) — rafraîchis toutes les 60 s. */
export function IndexCards() {
  const { data, error, loading } = usePolling<Quote[]>("/api/market/overview", 60_000);

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold">Indices majeurs</h2>
        <p className="text-xs text-muted">via les ETF qui les répliquent</p>
      </div>

      {data && (
        <div className="grid gap-3 sm:grid-cols-3">
          {data.map((q) => {
            const up = (q.change_percent ?? 0) >= 0;
            const Icon = up ? TrendingUp : TrendingDown;
            return (
              <div key={q.symbol} className="flex flex-col gap-2 rounded-2xl bg-surface p-4" title={q.provenance.note ?? undefined}>
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold">{q.tracks_index ?? q.symbol}</p>
                    <p className="text-xs text-muted">ETF {q.symbol}</p>
                  </div>
                  <div className={`grid size-9 shrink-0 place-items-center rounded-xl bg-card ${up ? "text-positive" : "text-negative"}`}>
                    <Icon className="size-4" aria-hidden />
                  </div>
                </div>
                <div className="flex items-baseline justify-between gap-2">
                  <p className="text-xl font-bold tabular-nums">{formatPrice(q.price, q.currency)}</p>
                  <p className={`text-sm font-medium tabular-nums ${q.change_percent === null ? "text-muted" : up ? "text-positive" : "text-negative"}`}>
                    {formatPercent(q.change_percent)}
                  </p>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] text-muted">
                    {q.market_open === false ? "Clôture du " : "Séance du "}
                    {formatDate(q.trading_day)}
                  </span>
                  <FreshnessBadge freshness={q.provenance.freshness} />
                </div>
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
