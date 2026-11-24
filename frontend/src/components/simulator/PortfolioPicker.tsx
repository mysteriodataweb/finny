"use client";

import { Plus } from "lucide-react";
import { useState } from "react";
import { ApiError, apiPost, formatPrice } from "@/lib/api";
import type { PortfolioSummary } from "@/lib/portfolio";

/** Sélection et création de portefeuilles virtuels (5 au maximum, capital initial fictif). */
export function PortfolioPicker({
  portfolios,
  selected,
  onSelect,
  onCreated,
}: {
  portfolios: PortfolioSummary[];
  selected: number | null;
  onSelect: (id: number) => void;
  onCreated: (id: number) => void;
}) {
  const [creating, setCreating] = useState(false);
  const [name, setName] = useState("");
  const [capital, setCapital] = useState("100");
  const [error, setError] = useState<string | null>(null);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    const amount = Number(capital.replace(",", "."));
    try {
      const p = await apiPost<PortfolioSummary>("/api/portfolios", { name: name.trim(), initial_capital: amount });
      setCreating(false);
      setName("");
      setError(null);
      onCreated(p.id);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  }

  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <div className="flex flex-wrap items-center gap-2">
        <label className="text-xs text-muted" htmlFor="portfolio-select">
          Portefeuille
        </label>
        <select
          id="portfolio-select"
          value={selected ?? ""}
          onChange={(e) => onSelect(Number(e.target.value))}
          className="max-w-[16rem] rounded-lg border border-border bg-card px-2.5 py-1.5 text-sm"
        >
          {portfolios.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name} ({formatPrice(p.initial_capital, p.base_currency)})
            </option>
          ))}
        </select>
        {portfolios.length < 5 && (
          <button
            type="button"
            onClick={() => setCreating((v) => !v)}
            aria-expanded={creating}
            className="flex items-center gap-1 rounded-lg border border-border px-2.5 py-1.5 text-sm text-muted hover:text-foreground"
          >
            <Plus className="size-3.5" aria-hidden /> Nouveau
          </button>
        )}
      </div>
      {creating && (
        <form onSubmit={create} className="flex flex-wrap items-center gap-2">
          <input
            aria-label="Nom du portefeuille"
            placeholder="Nom"
            value={name}
            maxLength={100}
            onChange={(e) => setName(e.target.value)}
            className="w-36 rounded-lg border border-border bg-card px-2.5 py-1.5 text-sm"
          />
          <input
            aria-label="Capital initial (USD fictifs)"
            inputMode="decimal"
            value={capital}
            onChange={(e) => setCapital(e.target.value)}
            className="w-24 rounded-lg border border-border bg-card px-2.5 py-1.5 text-sm"
          />
          <button type="submit" className="rounded-lg bg-burgundy px-3 py-1.5 text-sm font-medium text-white hover:bg-deep-red">
            Créer
          </button>
        </form>
      )}
      {error && <p className="text-xs text-negative">{error}</p>}
    </div>
  );
}
