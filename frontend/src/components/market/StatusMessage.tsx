import type { ApiError } from "@/lib/api";

/** Chargement / erreur, sans jamais afficher de valeur de remplacement. */
export function StatusMessage({ loading, error, hasData }: { loading: boolean; error: ApiError | null; hasData: boolean }) {
  if (loading && !hasData) {
    return <p className="py-6 text-center text-sm text-muted">Loading real data…</p>;
  }
  if (error) {
    const text =
      error.status === 429
        ? `Provider quota reached: retrying in ${error.retryAfter ?? 60} s.`
        : error.message;
    return (
      <p className={`text-xs ${hasData ? "mt-3 text-muted" : "py-6 text-center text-negative"}`}>
        {hasData ? `Update failed (${text}). Showing the last valid data.` : text}
      </p>
    );
  }
  return null;
}
