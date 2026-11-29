/** Types Finny Guard, alignés sur backend/app/api/routes/guard.py. */

export type AllocationLine = { asset: string; bps: number };

export type GuardPolicy = {
  assets: string[];
  cash_asset: string;
  total_bps: number;
  max_asset_bps: number;
  initial_capital_usd: number;
};

export type GuardDecision = {
  status: "APPROVED" | "REJECTED";
  reasons: { code: string; asset: string | null; message: string }[];
  details: {
    total_bps: number | null;
    required_total_bps: number;
    max_asset_bps_seen: number;
    max_asset_bps: number;
    lines: { asset: string; bps: number; limit_bps: number | null }[];
  };
};

/** Proposition de l'IA et décision du Risk Engine (seule la décision fait foi). */
export type AllocationResult = {
  proposal: { allocations: AllocationLine[]; rationale: string };
  decision: GuardDecision;
};

/** Décision envoyée à Solana Devnet. `python_status` : contrôle préliminaire ; `chain_status` : décision du programme. */
export type RecordedDecision = {
  id: number;
  created_at: string;
  allocations: AllocationLine[];
  rationale: string | null;
  python_status: "APPROVED" | "REJECTED";
  python_reasons: { code: string; asset: string | null; message: string }[];
  state: "pending" | "confirmed" | "failed";
  chain_status: "APPROVED" | "REJECTED" | null;
  chain_reasons: string[] | null;
  chain_max_asset_bps: number | null;
  policy_version: number | null;
  decision_hash: string | null;
  chain_time: string | null;
  signature: string | null;
  transaction_url: string | null;
  decision_url: string | null;
  error: string | null;
};

export type ChainStatus = {
  configured: boolean;
  ready: boolean;
  message: string;
  program_id: string | null;
  program_url: string | null;
  authority: string | null;
  policy_url: string | null;
  max_asset_bps: number | null;
  policy_version: number | null;
};

export const GUARD_RECORDED_EVENT = "finny:guard-recorded";

/** 2500 -> « 25 % ». Affichage uniquement : le calcul reste en points de base entiers. */
export function formatBps(bps: number): string {
  return `${(bps / 100).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} %`;
}
