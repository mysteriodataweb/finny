"use client";

import { ExternalLink } from "lucide-react";
import { useState } from "react";
import { ApiError, apiPost, formatDateTime } from "@/lib/api";
import type { RecordedDecision } from "@/lib/guard";
import { formatBps } from "@/lib/guard";

const COLORS = { APPROVED: "text-positive", REJECTED: "text-negative" } as const;

function Status({ value }: { value: "APPROVED" | "REJECTED" }) {
  return <strong className={COLORS[value]}>{value}</strong>;
}

function Link({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-accent underline">
      {children} <ExternalLink className="size-3" aria-hidden />
    </a>
  );
}

/** Décision enregistrée : contrôle Python et décision Solana affichés séparément. */
export function RecordedCard({ initial }: { initial: RecordedDecision }) {
  const [d, setD] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    setBusy(true);
    setError(null);
    try {
      setD(await apiPost<RecordedDecision>(`/api/guard/decisions/${d.id}/refresh`, {}));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-2 rounded-xl border border-border bg-card p-3 text-xs text-foreground">
      <p className="text-muted">{formatDateTime(d.chain_time ?? d.created_at)}</p>
      <p className="mt-1">{d.allocations.map((l) => `${l.asset} ${formatBps(l.bps)}`).join(" · ")}</p>
      <p className="mt-1">
        Contrôle Python : <Status value={d.python_status} />
      </p>
      <p>
        Solana Devnet :{" "}
        {d.chain_status ? <Status value={d.chain_status} /> : d.state === "pending" ? "résultat pas encore connu" : "non enregistré"}
        {d.chain_max_asset_bps !== null && (
          <span className="text-muted">
            {" "}
            (limite {formatBps(d.chain_max_asset_bps)}, politique v{d.policy_version})
          </span>
        )}
      </p>
      {d.chain_reasons && d.chain_reasons.length > 0 && <p className="text-negative">Raisons : {d.chain_reasons.join(", ")}</p>}
      {d.signature && d.transaction_url && (
        <p className="mt-1">
          <span className="break-all font-mono text-[11px] text-muted">{d.signature}</span>
          <br />
          <Link href={d.transaction_url}>Transaction sur Solana Explorer</Link>
          {d.decision_url && (
            <>
              {" · "}
              <Link href={d.decision_url}>Compte de la décision</Link>
            </>
          )}
        </p>
      )}
      {d.error && <p className="mt-1 text-negative">{d.error}</p>}
      {d.state === "pending" && (
        <button type="button" onClick={refresh} disabled={busy} className="mt-1 text-accent underline disabled:opacity-60">
          {busy ? "Lecture…" : "Relire le résultat sur Solana"}
        </button>
      )}
      {error && (
        <p role="alert" className="mt-1 text-negative">
          {error}
        </p>
      )}
    </div>
  );
}
