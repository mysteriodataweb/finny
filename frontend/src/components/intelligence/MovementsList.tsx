"use client";

import { Activity, AlertTriangle, TrendingDown, TrendingUp } from "lucide-react";
import type { MovementReport, MovementSignal } from "@/lib/api";
import { formatDate, formatNumber, formatPercent, formatPrice } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";
import { SourceLine } from "../market/FreshnessBadge";
import { StatusMessage } from "../market/StatusMessage";

const KIND_LABELS: Record<MovementSignal["kind"], string> = {
  large_gain: "Large gain",
  large_loss: "Large loss",
  unusual_move: "Unusual",
  volatility_spike: "Volatility ↑",
  volatility_drop: "Volatility ↓",
};

function SignalChip({ signal }: { signal: MovementSignal }) {
  const negative = signal.kind === "large_loss";
  const positive = signal.kind === "large_gain";
  const cls = negative
    ? "bg-negative/10 text-negative"
    : positive
      ? "bg-positive/10 text-positive"
      : "bg-amber-500/15 text-amber-700 dark:text-amber-300";
  return (
    <span className={`whitespace-nowrap rounded-full px-2 py-0.5 text-[11px] font-medium ${cls}`} title={signal.message}>
      {signal.severity === "high" ? "‼ " : ""}
      {KIND_LABELS[signal.kind]}
    </span>
  );
}

/**
 * Mouvements détectés en Python (backend) sur les clôtures journalières Twelve Data.
 * Rafraîchi toutes les 15 min : l'historique est mis en cache 1 h côté backend (quota du plan gratuit).
 * `onlySignals` : n'affiche que les actifs qui ont au moins un signal (vue compacte de l'Overview).
 */
const REFRESH_MS = 900_000;
const RETRY_MS = 75_000; // analyses reportées par le backend (quota) : nouvel essai après ~1 min

function nextDelay(data: MovementReport[]): number {
  return data.some((r) => !r.available) ? RETRY_MS : REFRESH_MS;
}

export function MovementsList({ onlySignals = false }: { onlySignals?: boolean }) {
  const { data, error, loading } = usePolling<MovementReport[]>("/api/intelligence/movements", REFRESH_MS, nextDelay);
  const rows = data ? (onlySignals ? data.filter((r) => r.signals.length > 0) : data) : null;
  const firstAvailable = data?.find((r) => r.available);
  // « Aucun mouvement » ne vaut que pour les actifs RÉELLEMENT analysés (jamais pour ceux en attente).
  const analysed = data?.filter((r) => r.available) ?? [];
  const pending = data?.filter((r) => !r.available) ?? [];

  return (
    <div>
      {rows && rows.length === 0 && (
        <div className="flex flex-col items-center py-5 text-center">
          <Activity className="mb-2 size-5 text-muted" aria-hidden />
          {analysed.length > 0 ? (
            <>
              <p className="text-sm font-medium">No unusual movements</p>
              <p className="mt-1 max-w-xs text-xs text-muted">
                In the last session for: {analysed.map((r) => r.symbol).join(", ")}.
              </p>
            </>
          ) : (
            <p className="text-sm font-medium">Analysis pending</p>
          )}
        </div>
      )}
      {onlySignals && pending.length > 0 && (
        <p className="mt-2 text-center text-[11px] text-muted">
          Not analyzed yet: {pending.map((r) => r.symbol).join(", ")} (free plan quota) — automatic retry in ~1 min.
        </p>
      )}
      {rows && rows.length > 0 && (
        <ul className="divide-y divide-border">
          {rows.map((r) => {
            const up = (r.last_change_pct ?? 0) >= 0;
            const Icon = up ? TrendingUp : TrendingDown;
            return (
              <li key={r.symbol} className="py-3 first:pt-0">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="text-sm font-semibold">
                      {r.symbol}
                      {r.tracks_index && <span className="ml-1 font-normal text-muted">· ETF {r.tracks_index}</span>}
                    </p>
                    {r.available ? (
                      <p className="text-[11px] text-muted">
                        {r.last_bar_provisional ? "Last price (session in progress) on " : "Close on "}
                        {formatDate(r.last_date)} : {formatPrice(r.last_close, r.currency)}
                      </p>
                    ) : r.deferred ? (
                      <p className="text-[11px] text-muted" title={r.note ?? undefined}>
                        Pending: analysis postponed to protect the free quota, automatic retry.
                      </p>
                    ) : (
                      <p className="flex items-center gap-1 text-[11px] text-negative">
                        <AlertTriangle className="size-3" aria-hidden /> Unavailable: {r.note}
                      </p>
                    )}
                  </div>
                  {r.available && (
                    <p className={`flex items-center gap-1 text-sm font-medium tabular-nums ${up ? "text-positive" : "text-negative"}`}>
                      <Icon className="size-3.5" aria-hidden />
                      {formatPercent(r.last_change_pct)}
                    </p>
                  )}
                </div>
                {r.signals.length > 0 && (
                  <>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {r.signals.map((s) => (
                        <SignalChip key={s.kind} signal={s} />
                      ))}
                    </div>
                    {!onlySignals && (
                      <ul className="mt-2 space-y-1">
                        {r.signals.map((s) => (
                          <li key={s.kind} className="text-xs text-muted">
                            {s.message}
                          </li>
                        ))}
                      </ul>
                    )}
                  </>
                )}
                {!onlySignals && r.available && r.volatility_ratio !== null && (
                  <p className="mt-1 text-[11px] text-muted">
                    Z-score {formatNumber(r.zscore, 1)} · 5-day volatility / reference ×{formatNumber(r.volatility_ratio, 1)}
                  </p>
                )}
                {r.last_bar_provisional && r.signals.length > 0 && (
                  <p className="mt-1 text-[11px] text-amber-700 dark:text-amber-300">Session in progress: signal to be confirmed at the close.</p>
                )}
              </li>
            );
          })}
        </ul>
      )}
      <StatusMessage loading={loading} error={error} hasData={!!data} />
      {firstAvailable && (
        <>
          <SourceLine provenance={firstAvailable.provenance} className="mt-2" />
          <p className="mt-1 text-[11px] text-muted">
            Finny calculations (Python): change ≥ ±3%, z-score ≥ 2.5, 5-day volatility ×1.8 or ×0.5. Conventional thresholds, not
            forecasts.
          </p>
        </>
      )}
    </div>
  );
}
