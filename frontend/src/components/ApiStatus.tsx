"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/Card";

type Health = {
  status: string;
  environment: string;
  time_utc: string;
  providers_configured: Record<string, boolean>;
};

type State = { kind: "loading" } | { kind: "ok"; data: Health } | { kind: "error"; message: string };

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const LABELS: Record<string, string> = {
  twelvedata: "Twelve Data",
  finnhub: "Finnhub",
  fred: "FRED",
  database: "Base de données",
  groq: "Groq (IA)",
  gemini_tts: "Voix Gemini",
  telegram: "Telegram",
};

/** État réel du backend (appel à GET /health). */
export function ApiStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_URL}/health`, { signal: controller.signal })
      .then(async (r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        setState({ kind: "ok", data: (await r.json()) as Health });
      })
      .catch((e: unknown) => {
        if (controller.signal.aborted) return;
        setState({ kind: "error", message: e instanceof Error ? e.message : String(e) });
      });
    return () => controller.abort();
  }, []);

  return (
    <Card title="État des services" action={<StatusBadge state={state} />}>
      {state.kind === "loading" && (
        <p className="text-sm text-muted">
          Connexion à l&apos;API… Le serveur gratuit peut mettre environ une minute à se réveiller.
        </p>
      )}

      {state.kind === "error" && (
        <p className="text-sm text-negative">
          API injoignable ({state.message}) — <span className="font-mono text-xs">{API_URL}</span>
        </p>
      )}

      {state.kind === "ok" && (
        <ul className="grid grid-cols-2 gap-2 text-sm">
          {Object.entries(state.data.providers_configured).map(([name, ok]) => (
            <li key={name} className="flex items-center gap-2 rounded-xl bg-surface px-3 py-2">
              <span className={`size-2 shrink-0 rounded-full ${ok ? "bg-positive" : "bg-muted"}`} aria-hidden />
              <span className="truncate">{LABELS[name] ?? name}</span>
              <span className="sr-only">{ok ? "configuré" : "non configuré"}</span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function StatusBadge({ state }: { state: State }) {
  const map = {
    loading: { label: "Vérification…", cls: "bg-surface text-muted" },
    ok: { label: "API en ligne", cls: "bg-positive/10 text-positive" },
    error: { label: "API hors ligne", cls: "bg-negative/10 text-negative" },
  } as const;
  const { label, cls } = map[state.kind];
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}>{label}</span>;
}
