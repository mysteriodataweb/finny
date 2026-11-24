"use client";

import { BellRing, RotateCcw, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import type { AlertCheck, AlertCondition, MarketAlert } from "@/lib/api";
import { ApiError, SOURCE_LABELS, apiDelete, apiGet, apiPost, formatDateTime, formatNumber } from "@/lib/api";

const CONDITIONS: { value: AlertCondition; label: string; unit: string }[] = [
  { value: "price_above", label: "Cours ≥", unit: "prix" },
  { value: "price_below", label: "Cours ≤", unit: "prix" },
  { value: "change_pct_up", label: "Hausse du jour ≥", unit: "%" },
  { value: "change_pct_down", label: "Baisse du jour ≥", unit: "%" },
];
const CHECK_EVERY_MS = 600_000; // 10 min : une requête de cotations (≤ 3 crédits) ; ménage les 800 crédits/jour
const RETRY_MS = 75_000; // vérification reportée par le backend (quota) : nouvel essai après ~1 min

function errorText(e: unknown): string {
  if (e instanceof ApiError) return e.status === 429 ? `Quota atteint, réessayer dans ${e.retryAfter ?? 60} s.` : e.message;
  return String(e);
}

/**
 * Alertes configurables (stockées en base Neon). Vérifiées par le backend sur les derniers cours observés,
 * toutes les 10 min tant que la page est ouverte. Pas de notification hors du site avant la Phase 8 (Telegram).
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
      setError(`Vérification impossible : ${errorText(e)}`);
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
      setError("Indiquez un symbole et un seuil strictement positif.");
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
            aria-label="Symbole"
            placeholder="Symbole (AAPL)"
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
            aria-label="Seuil"
            placeholder="Seuil"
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
            Créer
          </button>
        </form>
      )}

      {shown && shown.length === 0 && (
        <p className="py-4 text-center text-sm text-muted">
          Aucune alerte configurée.{compact && " Créez-en une dans Market Intelligence."}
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
                    Déclenchée {formatDateTime(a.triggered_at)} : {formatNumber(a.triggered_value)}
                    {a.condition.startsWith("change") ? " %" : ""} ({SOURCE_LABELS[a.triggered_source ?? ""] ?? a.triggered_source})
                  </p>
                ) : (
                  <p className="text-[11px] text-muted">
                    {a.status === "active" ? "Active" : "Désactivée"}
                    {a.last_checked_at && ` · vérifiée ${formatDateTime(a.last_checked_at)}`}
                  </p>
                )}
              </div>
              {!compact && (
                <div className="flex shrink-0 gap-1">
                  {a.status !== "active" && (
                    <button type="button" title="Réarmer" aria-label="Réarmer l'alerte" onClick={() => act(() => apiPost(`/api/alerts/${a.id}/rearm`, {}))} className="rounded-md p-1 text-muted hover:bg-surface hover:text-foreground">
                      <RotateCcw className="size-3.5" />
                    </button>
                  )}
                  <button type="button" title="Supprimer" aria-label="Supprimer l'alerte" onClick={() => act(() => apiDelete(`/api/alerts/${a.id}`))} className="rounded-md p-1 text-muted hover:bg-surface hover:text-negative">
                    <Trash2 className="size-3.5" />
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      {alerts === null && !error && <p className="py-4 text-center text-sm text-muted">Chargement des alertes…</p>}
      {error && <p className={`text-xs ${alerts ? "mt-3 text-muted" : "py-4 text-center text-negative"}`}>{error}</p>}
      {!compact && lastCheck && (
        <p className="mt-2 text-[11px] text-muted">
          Dernière vérification {formatDateTime(lastCheck.checked_at)} sur les cours différés Twelve Data
          {lastCheck.remarks.length > 0 && ` · ${lastCheck.remarks.map((r) => r.replace(/\.$/, "")).join(" ; ")}`}. Notification Telegram : Phase 8.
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
