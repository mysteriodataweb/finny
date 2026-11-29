"use client";

import { useEffect, useState } from "react";
import type { ChainStatus, RecordedDecision } from "@/lib/guard";
import { GUARD_RECORDED_EVENT, formatBps } from "@/lib/guard";
import { usePolling } from "@/lib/usePolling";
import { RecordedCard } from "./RecordedCard";

function ChainBanner() {
  const { data, error } = usePolling<ChainStatus>("/api/guard/chain");
  if (error) return <p className="text-xs text-negative">Solana status unknown: {error.message}</p>;
  if (!data) return <p className="text-xs text-muted">Checking Solana…</p>;
  return (
    <p className={`text-xs ${data.ready ? "text-positive" : "text-negative"}`}>
      {data.message}
      {data.ready && data.max_asset_bps !== null && ` On-chain limit: ${formatBps(data.max_asset_bps)} per asset.`}{" "}
      {data.ready && data.program_url && (
        <a href={data.program_url} target="_blank" rel="noopener noreferrer" className="underline">
          View program
        </a>
      )}
    </p>
  );
}

function List({ limit }: { limit: number }) {
  const { data, error } = usePolling<RecordedDecision[]>(`/api/guard/decisions?limit=${limit}`);
  if (error) return <p className="mt-2 text-xs text-negative">{error.message}</p>;
  if (!data) return <p className="mt-2 text-xs text-muted">Loading…</p>;
  if (data.length === 0) return <p className="mt-2 text-xs text-muted">No decisions yet.</p>;
  return data.map((d) => <RecordedCard key={d.id} initial={d} />);
}

/** Dernières décisions ; la liste est rechargée après chaque envoi. */
export function RecordedDecisions({ limit = 10 }: { limit?: number }) {
  const [version, setVersion] = useState(0);
  useEffect(() => {
    const reload = () => setVersion((v) => v + 1);
    window.addEventListener(GUARD_RECORDED_EVENT, reload);
    return () => window.removeEventListener(GUARD_RECORDED_EVENT, reload);
  }, []);
  return (
    <>
      <ChainBanner />
      <List key={version} limit={limit} />
      <p className="mt-3 text-[11px] text-muted">
        Solana verifies the encoded rules on the submitted allocation. It does not verify prices or the AI analysis.
      </p>
    </>
  );
}
