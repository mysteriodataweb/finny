"use client";

import { X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { FreshnessBadge } from "@/components/market/FreshnessBadge";
import type { WatchlistEntry } from "@/lib/api";
import { ApiError, WATCHLIST_EVENT, apiDelete, apiGet, formatDateTime, formatPercent, formatPrice } from "@/lib/api";

const REFRESH_MS = 120_000;

/** Watchlist personnalisée : cotations Finnhub (aucun crédit Twelve Data), rafraîchies toutes les 2 min. */
export function WatchlistCard() {
  const [entries, setEntries] = useState<WatchlistEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setEntries(await apiGet<WatchlistEntry[]>("/api/watchlist"));
      setError(null);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }, []);

  useEffect(() => {
    const run = async () => {
      if (document.visibilityState === "visible") await load();
    };
    run();
    const timer = setInterval(run, REFRESH_MS);
    window.addEventListener(WATCHLIST_EVENT, run);
    return () => {
      clearInterval(timer);
      window.removeEventListener(WATCHLIST_EVENT, run);
    };
  }, [load]);

  async function remove(symbol: string) {
    try {
      await apiDelete(`/api/watchlist/${symbol}`);
      window.dispatchEvent(new Event(WATCHLIST_EVENT));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }

  return (
    <div>
      {entries && entries.length === 0 && (
        <p className="py-5 text-center text-sm text-muted">Watchlist vide : ajoutez des actifs avec la recherche en haut de page.</p>
      )}
      {entries && entries.length > 0 && (
        <ul className="divide-y divide-border">
          {entries.map((e) => {
            const pct = e.quote.change_percent;
            return (
              <li key={e.symbol} className="flex items-center justify-between gap-2 py-2 first:pt-0" title={e.quote.provenance.note ?? undefined}>
                <div className="min-w-0">
                  <p className="text-sm font-semibold">{e.symbol}</p>
                  <p className="truncate text-[11px] text-muted">{e.name ?? "—"}</p>
                </div>
                <div className="flex shrink-0 items-center gap-2 text-right">
                  <div>
                    <p className="text-sm tabular-nums">{formatPrice(e.quote.price, "USD")}</p>
                    <p className={`text-[11px] tabular-nums ${pct === null ? "text-muted" : pct >= 0 ? "text-positive" : "text-negative"}`}>{formatPercent(pct)}</p>
                  </div>
                  <FreshnessBadge freshness={e.quote.provenance.freshness} />
                  <button type="button" onClick={() => remove(e.symbol)} aria-label={`Retirer ${e.symbol}`} className="rounded-md p-1 text-muted hover:bg-surface hover:text-negative">
                    <X className="size-3.5" />
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {entries === null && !error && <p className="py-5 text-center text-sm text-muted">Chargement…</p>}
      {error && <p className="py-3 text-center text-xs text-negative">{error}</p>}
      {entries && entries.length > 0 && (
        <p className="mt-2 text-[11px] text-muted">Source : Finnhub · récupéré {formatDateTime(entries[0].quote.provenance.retrieved_at)}</p>
      )}
    </div>
  );
}
