"use client";

import { SECTOR_LABELS } from "@/lib/sectors";
import type { Quote, SectorQuote, WatchlistEntry } from "@/lib/api";
import { formatPercent, formatPrice } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";

type Row = { symbol: string; label: string; quote: Quote };

/**
 * Plus fortes hausses et baisses du jour PARMI LES ACTIFS SUIVIS (watchlist + ETF sectoriels).
 * Ce n'est pas un classement de tout le marché : aucune source gratuite fiable ne le fournit ici.
 */
export function MoversCard() {
  const sectors = usePolling<SectorQuote[]>("/api/market/sectors", 300_000);
  const watch = usePolling<WatchlistEntry[]>("/api/watchlist", 120_000);
  const rows: Row[] = [
    ...(watch.data ?? []).map((w) => ({ symbol: w.symbol, label: w.name ?? w.symbol, quote: w.quote })),
    ...(sectors.data ?? []).map((s) => ({ symbol: s.quote.symbol, label: `${SECTOR_LABELS[s.quote.symbol] ?? s.sector} ETF`, quote: s.quote })),
  ].filter((r) => r.quote.change_percent !== null && r.quote.provenance.freshness === "delayed");
  const sorted = [...rows].sort((a, b) => (b.quote.change_percent as number) - (a.quote.change_percent as number));
  const gainers = sorted.filter((r) => (r.quote.change_percent as number) > 0).slice(0, 3);
  const losers = sorted.filter((r) => (r.quote.change_percent as number) < 0).reverse().slice(0, 3);

  const list = (title: string, items: Row[], tone: string) => (
    <div>
      <p className="mb-1 text-xs font-medium text-muted">{title}</p>
      {items.length === 0 ? (
        <p className="text-xs text-muted">—</p>
      ) : (
        <ul className="space-y-1">
          {items.map((r) => (
            <li key={r.symbol} className="flex items-center justify-between gap-2 text-sm">
              <span className="min-w-0 truncate">
                <span className="font-semibold">{r.symbol}</span> <span className="text-xs text-muted">{r.label}</span>
              </span>
              <span className="shrink-0 text-right tabular-nums">
                <span className="mr-2 text-xs text-muted">{formatPrice(r.quote.price, "USD")}</span>
                <span className={tone}>{formatPercent(r.quote.change_percent)}</span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );

  if (!sectors.data && !watch.data) return <p className="py-5 text-center text-sm text-muted">{sectors.error?.message ?? "Loading…"}</p>;
  return (
    <div className="flex flex-col gap-4">
      {list("Top gainers", gainers, "text-positive")}
      {list("Top losers", losers, "text-negative")}
      <p className="text-[11px] text-muted">Among the {rows.length} followed assets (watchlist and sector ETFs), not the whole market.</p>
    </div>
  );
}
