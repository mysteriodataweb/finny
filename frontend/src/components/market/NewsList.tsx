"use client";

import { ExternalLink } from "lucide-react";
import type { NewsItem } from "@/lib/api";
import { formatDateTime } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";
import { SourceLine } from "./FreshnessBadge";
import { StatusMessage } from "./StatusMessage";

/** Actualités Finnhub, avec éditeur et date de publication (heure du Maroc). Rafraîchies toutes les 5 min. */
export function NewsList({ limit = 6, category = "general", showSummary = false }: { limit?: number; category?: string; showSummary?: boolean }) {
  const { data, error, loading } = usePolling<NewsItem[]>(`/api/news?category=${category}&limit=${limit}`, 300_000);

  return (
    <div>
      {data && data.length === 0 && <p className="py-6 text-center text-sm text-muted">Aucune actualité renvoyée par le fournisseur pour le moment.</p>}
      {data && data.length > 0 && (
        <ul className="divide-y divide-border">
          {data.map((n) => (
            <li key={n.id} className="py-3 first:pt-0">
              <a
                href={n.url ?? undefined}
                target="_blank"
                rel="noopener noreferrer"
                className="group flex items-start justify-between gap-3"
              >
                <div className="min-w-0">
                  <p className="text-sm font-medium leading-snug group-hover:text-accent">{n.headline}</p>
                  {showSummary && n.summary && <p className="mt-1 line-clamp-2 text-xs text-muted">{n.summary}</p>}
                  <p className="mt-1 text-[11px] text-muted">
                    {n.publisher ?? "Éditeur inconnu"} · {formatDateTime(n.published_at)}
                    {n.related_symbols.length > 0 && ` · ${n.related_symbols.slice(0, 4).join(", ")}`}
                  </p>
                </div>
                {n.url && <ExternalLink className="mt-0.5 size-3.5 shrink-0 text-muted" aria-label="Ouvrir l'article" />}
              </a>
            </li>
          ))}
        </ul>
      )}
      <StatusMessage loading={loading} error={error} hasData={!!data} />
      {data?.[0] && <SourceLine provenance={data[0].provenance} className="mt-2" />}
    </div>
  );
}
