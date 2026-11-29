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

/** 2500 -> « 25 % ». Affichage uniquement : le calcul reste en points de base entiers. */
export function formatBps(bps: number): string {
  return `${(bps / 100).toLocaleString("fr-FR", { maximumFractionDigits: 2 })} %`;
}
