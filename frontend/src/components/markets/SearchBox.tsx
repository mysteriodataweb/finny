"use client";

import { Plus, Search } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { SearchResult } from "@/lib/api";
import { ApiError, WATCHLIST_EVENT, apiGet, apiPost } from "@/lib/api";

/** Recherche d'une entreprise par nom ou symbole (Finnhub), avec ajout direct à la watchlist. */
export function SearchBox() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  // Requête après 400 ms sans frappe (économise le quota) ; résultats mis en cache 24 h côté backend.
  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const list = await apiGet<SearchResult[]>(`/api/market/search?q=${encodeURIComponent(q)}`, controller.signal);
        setResults(list);
        setStatus(list.length === 0 ? "Aucun résultat (places américaines)." : null);
        setOpen(true);
      } catch (e) {
        if (e instanceof DOMException && e.name === "AbortError") return;
        setResults(null);
        setStatus(e instanceof ApiError ? e.message : String(e));
        setOpen(true);
      }
    }, 400);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  useEffect(() => {
    function onClick(e: MouseEvent) {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  async function add(r: SearchResult) {
    try {
      await apiPost("/api/watchlist", { symbol: r.symbol, name: r.description });
      setStatus(`${r.symbol} ajouté à la watchlist.`);
      window.dispatchEvent(new Event(WATCHLIST_EVENT));
    } catch (e) {
      setStatus(e instanceof ApiError ? e.message : String(e));
    }
  }

  return (
    <div ref={box} className="relative min-w-0 flex-1 sm:max-w-sm">
      <label>
        <span className="sr-only">Rechercher une entreprise ou un symbole</span>
        <Search className="pointer-events-none absolute left-4 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onFocus={() => (results || status) && setOpen(true)}
          onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
          maxLength={50}
          placeholder="Rechercher une entreprise ou un symbole"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={open}
          aria-controls="finny-search-results"
          className="h-10 w-full rounded-full bg-surface pl-11 pr-4 text-sm placeholder:text-muted"
        />
      </label>
      {open && query.trim().length >= 2 && (
        <div id="finny-search-results" className="absolute left-0 right-0 top-12 z-30 max-h-80 overflow-auto rounded-2xl border border-border bg-card p-2 shadow-lg">
          {results?.map((r) => (
            <div key={r.symbol} className="flex items-center justify-between gap-2 rounded-lg px-2 py-1.5 hover:bg-surface">
              <div className="min-w-0">
                <p className="text-sm font-semibold">{r.symbol}</p>
                <p className="truncate text-[11px] text-muted">
                  {r.description ?? "—"}
                  {r.type && ` · ${r.type}`}
                </p>
              </div>
              <button
                type="button"
                onClick={() => add(r)}
                className="flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-xs text-accent hover:bg-accent-soft"
                aria-label={`Ajouter ${r.symbol} à la watchlist`}
              >
                <Plus className="size-3.5" aria-hidden /> Watchlist
              </button>
            </div>
          ))}
          {status && <p className="px-2 py-1.5 text-xs text-muted">{status}</p>}
          <p className="px-2 pt-1 text-[10px] text-muted">Source : Finnhub</p>
        </div>
      )}
    </div>
  );
}
