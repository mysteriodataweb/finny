"use client";

import { useEffect, useState } from "react";

type Health = {
  status: string;
  environment: string;
  time_utc: string;
  providers_configured: Record<string, boolean>;
};

type State =
  | { kind: "loading" }
  | { kind: "ok"; data: Health }
  | { kind: "error"; message: string };

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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
    <section className="rounded-xl border border-border bg-card p-6">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-medium text-muted">Statut de l&apos;API</h2>
        <StatusBadge state={state} />
      </div>

      {state.kind === "loading" && (
        <p className="mt-4 text-sm text-muted">
          Connexion à l&apos;API… (le serveur gratuit Render peut mettre ~1 min à se réveiller)
        </p>
      )}

      {state.kind === "error" && (
        <p className="mt-4 text-sm text-negative">
          API injoignable ({state.message}) — <span className="font-mono">{API_URL}</span>
        </p>
      )}

      {state.kind === "ok" && (
        <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
          {Object.entries(state.data.providers_configured).map(([name, ok]) => (
            <div key={name} className="rounded-lg bg-surface px-3 py-2">
              <dt className="capitalize text-muted">{name}</dt>
              <dd className={ok ? "text-positive" : "text-negative"}>
                {ok ? "configuré" : "non configuré"}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

function StatusBadge({ state }: { state: State }) {
  const map = {
    loading: { label: "…", cls: "bg-surface text-muted" },
    ok: { label: "En ligne", cls: "bg-positive/10 text-positive" },
    error: { label: "Hors ligne", cls: "bg-negative/10 text-negative" },
  } as const;
  const { label, cls } = map[state.kind];
  return <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${cls}`}>{label}</span>;
}
