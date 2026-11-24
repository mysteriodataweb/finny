"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, apiGet } from "@/lib/api";
import type { Valuation } from "@/lib/portfolio";

const REFRESH_MS = 120_000; // 2 min : cotations en cache 60 s côté backend, SPY partagé avec l'Overview

type State = { id: number | null; data: Valuation | null; error: ApiError | null };

/**
 * Valorisation d'un portefeuille. Chaque chargement fait aussi exécuter par le backend les ordres en attente
 * dont la condition est remplie par un cours observé. `reload()` après un nouvel ordre.
 */
export function useValuation(portfolioId: number | null) {
  const [state, setState] = useState<State>({ id: null, data: null, error: null });
  const idRef = useRef(portfolioId);

  const reload = useCallback(async () => {
    const id = idRef.current;
    if (id === null) return;
    try {
      const data = await apiGet<Valuation>(`/api/portfolios/${id}`);
      if (idRef.current === id) setState({ id, data, error: null });
    } catch (e) {
      const error = e instanceof ApiError ? e : new ApiError(String(e), 0);
      // En cas d'erreur, la dernière valorisation valide du même portefeuille reste affichée.
      if (idRef.current === id) setState((prev) => ({ id, data: prev.id === id ? prev.data : null, error }));
    }
  }, []);

  useEffect(() => {
    idRef.current = portfolioId;
    const run = async () => {
      if (document.visibilityState === "visible") await reload();
    };
    run();
    const timer = setInterval(run, REFRESH_MS);
    return () => clearInterval(timer);
  }, [portfolioId, reload]);

  const current = state.id === portfolioId;
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    loading: !current || (state.data === null && state.error === null),
    reload,
  };
}
