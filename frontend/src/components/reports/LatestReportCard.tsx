"use client";

import Link from "next/link";
import { FileText } from "lucide-react";
import { formatDate, formatDateTime } from "@/lib/api";
import { usePolling } from "@/lib/usePolling";

type Latest = { report_date: string; generated_at: string | null; status: string; content: string } | null;

/** Carte de l'Overview : dernier rapport quotidien (synthèse en tête). */
export function LatestReportCard() {
  const { data, error, loading } = usePolling<Latest>("/api/reports/latest", 600_000);
  if (loading && !data) return <p className="py-5 text-center text-sm text-muted">Chargement…</p>;
  if (!data) {
    return (
      <div className="flex flex-col items-center py-5 text-center">
        <FileText className="mb-2 size-5 text-muted" aria-hidden />
        <p className="text-sm font-medium">Pas encore de rapport</p>
        <p className="mt-1 text-xs text-muted">{error ? error.message : "Rapport quotidien à 20 h (heure du Maroc)."}</p>
      </div>
    );
  }
  const synthesis = data.content.split("## Synthèse de Finny")[1]?.split("\n## ")[0]?.trim() ?? "";
  return (
    <div>
      <p className="text-sm font-medium">{formatDate(data.report_date)}</p>
      <p className="mt-1 line-clamp-5 text-xs text-muted">{synthesis.replace(/[_*]/g, "") || "Synthèse indisponible."}</p>
      <div className="mt-3 flex items-center justify-between text-[11px] text-muted">
        <span>Généré {formatDateTime(data.generated_at)}</span>
        <Link href="/reports" className="text-accent hover:underline">
          Lire le rapport
        </Link>
      </div>
    </div>
  );
}
