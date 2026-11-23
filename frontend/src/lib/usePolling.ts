"use client";

import { useEffect, useState } from "react";
import { ApiError, apiGet } from "./api";

export type PollState<T> = {
  data: T | null;
  error: ApiError | null;
  loading: boolean;
};

/**
 * Charge `path`, puis le recharge toutes les `intervalMs` (0 = une seule fois).
 * Rafraîchissement contrôlé (doc 12) : uniquement onglet visible, et pause si l'API signale un quota atteint.
 * En cas d'erreur, la dernière donnée valide reste affichée avec son horodatage d'origine.
 */
export function usePolling<T>(path: string, intervalMs = 0): PollState<T> {
  const [state, setState] = useState<PollState<T>>({ data: null, error: null, loading: true });

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let controller: AbortController | undefined;

    const schedule = (delay: number) => {
      if (intervalMs > 0 && !cancelled) timer = setTimeout(tick, delay);
    };

    async function tick() {
      if (document.visibilityState === "hidden") return schedule(intervalMs);
      controller = new AbortController();
      try {
        const data = await apiGet<T>(path, controller.signal);
        if (!cancelled) setState({ data, error: null, loading: false });
        schedule(intervalMs);
      } catch (e) {
        if (cancelled || (e instanceof DOMException && e.name === "AbortError")) return;
        const error = e instanceof ApiError ? e : new ApiError(String(e), 0);
        setState((prev) => ({ data: prev.data, error, loading: false }));
        schedule(error.retryAfter ? error.retryAfter * 1000 : intervalMs);
      }
    }

    tick();
    return () => {
      cancelled = true;
      clearTimeout(timer);
      controller?.abort();
    };
  }, [path, intervalMs]);

  return state;
}
