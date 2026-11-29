/** Accès à l'API Finny (backend FastAPI). Types alignés sur backend/app/services/market_engine/schemas.py. */

import type { AllocationResult } from "./guard";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// ------------------------------------------------------------------ authentification (Phase 9)
const TOKEN_KEY = "finny.token";
export const AUTH_EVENT = "finny:auth-required";
export const AUTH_CHANGED = "finny:auth-changed";

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    /* stockage indisponible : il faudra se reconnecter à chaque visite */
  }
  if (typeof window !== "undefined") window.dispatchEvent(new Event(AUTH_CHANGED));
}

/** fetch vers l'API avec le jeton de connexion ; un 401 efface le jeton et réaffiche l'écran de connexion. */
export async function authFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (response.status === 401 && typeof window !== "undefined") {
    setToken(null);
    window.dispatchEvent(new Event(AUTH_EVENT));
  }
  return response;
}

export type Freshness = "real_time" | "delayed" | "historical" | "stale" | "unavailable";

export type Provenance = {
  source: string;
  retrieved_at: string;
  market_time: string | null;
  freshness: Freshness;
  from_cache: boolean;
  note: string | null;
};

export type Quote = {
  symbol: string;
  name: string | null;
  exchange: string | null;
  currency: string | null;
  price: number | null;
  previous_close: number | null;
  change: number | null;
  change_percent: number | null;
  volume: number | null;
  trading_day: string | null;
  market_open: boolean | null;
  tracks_index: string | null;
  provenance: Provenance;
};

export type Bar = { time: string; open: number | null; high: number | null; low: number | null; close: number; volume: number | null };

export type History = {
  symbol: string;
  interval: string;
  currency: string | null;
  bars: Bar[];
  rejected_bars: number;
  provenance: Provenance;
};

export type NewsItem = {
  id: string;
  headline: string;
  summary: string | null;
  url: string | null;
  image_url: string | null;
  publisher: string | null;
  category: string | null;
  related_symbols: string[];
  published_at: string | null;
  provenance: Provenance;
};

export type IndicatorValue = {
  series_id: string;
  theme: string;
  label: string;
  value: number | null;
  observation_date: string | null;
  previous_value: number | null;
  previous_date: string | null;
  provenance: Provenance;
};

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
    public retryAfter?: number,
  ) {
    super(message);
  }
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await authFetch(path, { signal, cache: "no-store" });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError("API injoignable (le serveur gratuit peut mettre ~1 min à se réveiller)", 0);
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      /* corps non JSON */
    }
    const retry = Number(response.headers.get("Retry-After"));
    throw new ApiError(detail, response.status, Number.isFinite(retry) && retry > 0 ? retry : undefined);
  }
  return (await response.json()) as T;
}

export async function apiPost<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await authFetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError("API injoignable (le serveur gratuit peut mettre ~1 min à se réveiller)", 0);
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      /* corps non JSON */
    }
    const retry = Number(response.headers.get("Retry-After"));
    throw new ApiError(detail, response.status, Number.isFinite(retry) && retry > 0 ? retry : undefined);
  }
  return (await response.json()) as T;
}

export async function apiDelete(path: string): Promise<void> {
  let response: Response;
  try {
    response = await authFetch(path, { method: "DELETE" });
  } catch {
    throw new ApiError("API injoignable (le serveur gratuit peut mettre ~1 min à se réveiller)", 0);
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      /* corps non JSON */
    }
    throw new ApiError(detail, response.status);
  }
}

/** POST JSON renvoyant un fichier binaire (ex. audio WAV de la synthèse vocale). */
export async function apiPostBlob(path: string, body: unknown): Promise<Blob> {
  let response: Response;
  try {
    response = await authFetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("API injoignable (le serveur gratuit peut mettre ~1 min à se réveiller)", 0);
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      /* corps non JSON */
    }
    const retry = Number(response.headers.get("Retry-After"));
    throw new ApiError(detail, response.status, Number.isFinite(retry) && retry > 0 ? retry : undefined);
  }
  return response.blob();
}

/** Envoi d'un fichier (multipart/form-data). */
export async function apiUpload<T>(path: string, field: string, file: Blob, filename: string): Promise<T> {
  const form = new FormData();
  form.append(field, file, filename);
  let response: Response;
  try {
    response = await authFetch(path, { method: "POST", body: form });
  } catch {
    throw new ApiError("API injoignable (le serveur gratuit peut mettre ~1 min à se réveiller)", 0);
  }
  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") detail = data.detail;
    } catch {
      /* corps non JSON */
    }
    const retry = Number(response.headers.get("Retry-After"));
    throw new ApiError(detail, response.status, Number.isFinite(retry) && retry > 0 ? retry : undefined);
  }
  return (await response.json()) as T;
}

export type Transcript = { text: string; language: string | null; duration_s: number | null; model: string };

// ------------------------------------------------------------------ agent IA
export type ChatMessage = { role: "user" | "assistant"; content: string };
export type ToolUsed = { name: string; ok: boolean; source: string | null; error: string | null };
export type OrderProposal = {
  symbol: string;
  side: "buy" | "sell";
  order_type: "market" | "limit" | "stop_loss" | "take_profit";
  quantity: number | null;
  amount: number | null;
  trigger_price: number | null;
  rationale: string;
  portfolio_id: number | null;
};
export type ChatResponse = {
  answer: string;
  language: string | null;
  model: string;
  tools_used: ToolUsed[];
  proposals: OrderProposal[];
  /** Absent si le backend déployé est antérieur à Finny Guard. */
  allocations?: AllocationResult[];
  disclaimer: string;
};

// ------------------------------------------------------------------ intelligence (Phase 5c)
export type MovementSignal = {
  kind: "large_gain" | "large_loss" | "unusual_move" | "volatility_spike" | "volatility_drop";
  severity: "medium" | "high";
  message: string;
};

export type MovementReport = {
  symbol: string;
  tracks_index: string | null;
  currency: string | null;
  available: boolean;
  deferred: boolean;
  last_close: number | null;
  last_date: string | null;
  last_bar_provisional: boolean;
  last_change_pct: number | null;
  zscore: number | null;
  recent_volatility_pct: number | null;
  reference_volatility_pct: number | null;
  volatility_ratio: number | null;
  bars: number;
  signals: MovementSignal[];
  note: string | null;
  provenance: Provenance;
};

export type EarningsEvent = {
  symbol: string;
  date: string;
  hour: "bmo" | "amc" | "dmh" | null;
  year: number | null;
  quarter: number | null;
  eps_estimate: number | null;
  eps_actual: number | null;
  revenue_estimate: number | null;
  revenue_actual: number | null;
  provenance: Provenance;
};

export type AlertCondition = "price_above" | "price_below" | "change_pct_up" | "change_pct_down";

export type MarketAlert = {
  id: number;
  symbol: string;
  condition: AlertCondition;
  threshold: number;
  description: string;
  status: "active" | "triggered" | "disabled";
  note: string | null;
  created_at: string | null;
  last_checked_at: string | null;
  triggered_at: string | null;
  triggered_value: number | null;
  triggered_source: string | null;
  triggered_market_time: string | null;
};

export type AlertCheck = { checked_at: string; triggered: MarketAlert[]; remarks: string[] };

// ------------------------------------------------------------------ dashboard (Phase 7)
export type SearchResult = { symbol: string; description: string | null; type: string | null };
export type SectorQuote = { sector: string; quote: Quote };
export type WatchlistEntry = { symbol: string; name: string | null; quote: Quote };
export const WATCHLIST_EVENT = "finny:watchlist-changed";

// ------------------------------------------------------------------ formatage (fr-FR)
export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined) return "—";
  return value.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export function formatPrice(value: number | null | undefined, currency?: string | null): string {
  if (value === null || value === undefined) return "—";
  return value.toLocaleString("fr-FR", {
    style: currency ? "currency" : "decimal",
    currency: currency ?? undefined,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const sign = value > 0 ? "+" : "";
  return `${sign}${value.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} %`;
}

/** Affiché à l'heure du Maroc (doc 3), avec le fuseau explicite. */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("fr-FR", {
    timeZone: "Africa/Casablanca",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZoneName: "short",
  });
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return new Date(`${iso.slice(0, 10)}T12:00:00Z`).toLocaleDateString("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export const SOURCE_LABELS: Record<string, string> = {
  twelvedata: "Twelve Data",
  finnhub: "Finnhub",
  fred: "FRED",
  "finny-risk-engine": "Risk Engine",
};
