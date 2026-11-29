"use client";

import { useEffect, useState } from "react";
import type { ChainStatus, RecordedDecision } from "@/lib/guard";
import { GUARD_RECORDED_EVENT, formatBps } from "@/lib/guard";
import { usePolling } from "@/lib/usePolling";
import { RecordedCard } from "./RecordedCard";

function ChainBanner() {
  const { data, error } = usePolling<ChainStatus>("/api/guard/chain");
  if (error) return <p className="text-xs text-negative">État de Solana inconnu : {error.message}</p>;
  if (!data) return <p className="text-xs text-muted">Vérification de Solana…</p>;
  return (
    <p className={`text-xs ${data.ready ? "text-positive" : "text-negative"}`}>
      {data.message}
      {data.ready && data.max_asset_bps !== null && ` Limite on-chain : ${formatBps(data.max_asset_bps)} par actif.`}{" "}
      {data.ready && data.program_url && (
        <a href={data.program_url} target="_blank" rel="noopener noreferrer" className="underline">
          Voir le programme
        </a>
      )}
    </p>
  );
}

function List({ limit }: { limit: number }) {
  const { data, error } = usePolling<RecordedDecision[]>(`/api/guard/decisions?limit=${limit}`);
  if (error) return <p className="mt-2 text-xs text-negative">{error.message}</p>;
  if (!data) return <p className="mt-2 text-xs text-muted">Chargement…</p>;
  if (data.length === 0) return <p className="mt-2 text-xs text-muted">Aucune décision pour l&apos;instant.</p>;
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
        Solana vérifie les règles codées sur l&apos;allocation envoyée. Il ne vérifie ni les prix ni l&apos;analyse de l&apos;IA.
      </p>
    </>
  );
}
