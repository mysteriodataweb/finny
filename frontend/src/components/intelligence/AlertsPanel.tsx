"use client";

import { BellRing, RotateCcw, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import type { AlertCheck, AlertCondition, MarketAlert } from "@/lib/api";
import { ApiError, SOURCE_LABELS, apiDelete, apiGet, apiPost, formatDateTime, formatNumber } from "@/lib/api";

const CONDITIONS: { value: AlertCondition; label: string; unit: string }[] = [
  { value: "price_above", label: "Price ≥", unit: "price" },
  { value: "price_below", label: "Price ≤", unit: "price" },
  { value: "change_pct_up", label: "Daily gain ≥", unit: "%" },
  { value: "change_pct_down", label: "Daily loss ≥", unit: "%" },
];
const CHECK_EVERY_MS = 300_000; // 5 min : cotations Finnhub (60 requêtes/min), aucun crédit Twelve Data
const RETRY_MS = 75_000; // vérification reportée par le backend (quota) : nouvel essai après ~1 min

function errorText(e: unknown): string {
  if (e instanceof ApiError) return e.status === 429 ? `Quota reached, try again in ${e.retryAfter ?? 60} s.` : e.message;
  return String(e);
}

/**
 * Alertes configurables (stockées en base Neon). Vérifiées par le backend sur les derniers cours observés,
 * toutes les 5 min tant que la page est ouverte. Pas de notification hors du site avant la Phase 8 (Telegram).
 */
export function AlertsPanel({ compact = false }: { compact?: boolean }) {
  const [alerts, setAlerts] = useState<MarketAlert[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastCheck, setLastCheck] = useState<AlertCheck | null>(null);
  const [form, setForm] = useState({ symbol: "", condition: "price_above" as AlertCondition, threshold: "" });
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setAlerts(await apiGet<MarketAlert[]>("/api/alerts"));
      setError(null);
    } catch (e) {
      setError(errorText(e));
    }
  }, []);

  /** Renvoie le délai avant la prochaine vérification. */
  const check = useCallback(async (): Promise<number> => {
    try {
      const result = await apiPost<AlertCheck>("/api/alerts/check", {});
      setLastCheck(result);
      await load();
      return result.remarks.some((r) => r.includes("reportée")) ? RETRY_MS : CHECK_EVERY_MS;
    } catch (e) {
      setError(`Check failed: ${errorText(e)}`);
      return e instanceof ApiError && e.retryAfter ? e.retryAfter * 1000 : CHECK_EVERY_MS;
    }
  }, [load]);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const run = async () => {
      const delay = document.visibilityState === "visible" ? await check() : CHECK_EVERY_MS;
      if (!cancelled) timer = setTimeout(run, delay);
    };
    run();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [check]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const threshold = Number(form.threshold.replace(",", "."));
    if (!form.symbol.trim() || !Number.isFinite(threshold) || threshold <= 0) {
      setError("Enter a symbol and a threshold above zero.");
      return;
    }
    setBusy(true);
    try {
      await apiPost<MarketAlert>("/api/alerts", { symbol: form.symbol.trim(), condition: form.condition, threshold });
      setForm({ ...form, symbol: "", threshold: "" });
      await check();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function act(action: () => Promise<unknown>) {
    try {
      await action();
      await load();
    } catch (e) {
      setError(errorText(e));
    }
  }

  const sorted = alerts ? [...alerts].sort((a, b) => Number(b.status === "triggered") - Number(a.status === "triggered")) : null;
  const shown = compact ? sorted?.slice(0, 4) : sorted;

  return (
    <div>
      {!compact && (
        <form onSubmit={submit} className="mb-4 grid grid-cols-2 gap-2">
          <input
            aria-label="Symbol"
            placeholder="Symbol (AAPL)"
            value={form.symbol}
            onChange={(e) => setForm({ ...form, symbol: e.target.value.toUpperCase() })}
            maxLength={15}
            className="w-full min-w-0 rounded-lg border border-border bg-card px-2.5 py-1.5 text-sm"
          />
          <select
            aria-label="Condition"
            value={form.condition}
            onChange={(e) => setForm({ ...form, condition: e.target.value as AlertCondition })}
            className="w-full min-w-0 rounded-lg border border-border bg-card px-2 py-1.5 text-sm"
          >
            {CONDITIONS.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label} ({c.unit})
              </option>
            ))}
          </select>
          <input
            aria-label="Threshold"
            placeholder="Threshold"
            inputMode="decimal"
            value={form.threshold}
            onChange={(e) => setForm({ ...form, threshold: e.target.value })}
            className="w-full min-w-0 rounded-lg border border-border bg-card px-2.5 py-1.5 text-sm"
          />
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-burgundy px-3 py-1.5 text-sm font-medium text-white hover:bg-deep-red disabled:opacity-60"
          >
            Create
          </button>
        </form>
      )}

      {shown && shown.length === 0 && (
        <p className="py-4 text-center text-sm text-muted">
          No alerts configured.{compact && " Create one in Market Intelligence."}
        </p>
      )}
      {shown && shown.length > 0 && (
        <ul className="divide-y divide-border">
          {shown.map((a) => (
            <li key={a.id} className="flex items-start justify-between gap-3 py-2.5 first:pt-0">
              <div className="min-w-0">
                <p className="text-sm">
                  <span className="font-semibold">{a.symbol}</span> · {a.description}
                </p>
                {a.status === "triggered" ? (
                  <p className="flex items-center gap-1 text-[11px] font-medium text-accent">
                    <BellRing className="size-3" aria-hidden />
                    Triggered {formatDateTime(a.triggered_at)}: {formatNumber(a.triggered_value)}
                    {a.condition.startsWith("change") ? " %" : ""} ({SOURCE_LABELS[a.triggered_source ?? ""] ?? a.triggered_source})
                  </p>
                ) : (
                  <p className="text-[11px] text-muted">
                    {a.status === "active" ? "Active" : "Disabled"}
                    {a.last_checked_at && ` · checked ${formatDateTime(a.last_checked_at)}`}
                  </p>
                )}
              </div>
              {!compact && (
                <div className="flex shrink-0 gap-1">
                  {a.status !== "active" && (
                    <button type="button" title="Re-arm" aria-label="Re-arm alert" onClick={() => act(() => apiPost(`/api/alerts/${a.id}/rearm`, {}))} className="rounded-md p-1 text-muted hover:bg-surface hover:text-foreground">
                      <RotateCcw className="size-3.5" />
                    </button>
                  )}
                  <button type="button" title="Delete" aria-label="Delete alert" onClick={() => act(() => apiDelete(`/api/alerts/${a.id}`))} className="rounded-md p-1 text-muted hover:bg-surface hover:text-negative">
                    <Trash2 className="size-3.5" />
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      {alerts === null && !error && <p className="py-4 text-center text-sm text-muted">Loading alerts…</p>}
      {error && <p className={`text-xs ${alerts ? "mt-3 text-muted" : "py-4 text-center text-negative"}`}>{error}</p>}
      {!compact && lastCheck && (
        <p className="mt-2 text-[11px] text-muted">
          Last check {formatDateTime(lastCheck.checked_at)} on delayed Finnhub prices
          {lastCheck.remarks.length > 0 && ` · ${lastCheck.remarks.map((r) => r.replace(/\.$/, "")).join(" ; ")}`}.
        </p>
      )}
    </div>
  );
}

/** Nombre d'alertes actives (tuile de l'Overview). Aucune valeur affichée si la base n'est pas joignable. */
export function ActiveAlertsCount() {
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => {
    apiGet<MarketAlert[]>("/api/alerts")
      .then((list) => setCount(list.filter((a) => a.status === "active").length))
      .catch(() => setCount(null));
  }, []);
  return <>{count === null ? "—" : count}</>;
}
