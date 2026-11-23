import type { ApiError } from "@/lib/api";

/** Chargement / erreur, sans jamais afficher de valeur de remplacement. */
export function StatusMessage({ loading, error, hasData }: { loading: boolean; error: ApiError | null; hasData: boolean }) {
  if (loading && !hasData) {
    return <p className="py-6 text-center text-sm text-muted">Chargement des données réelles…</p>;
  }
  if (error) {
    const text =
      error.status === 429
        ? `Quota du fournisseur atteint : nouvel essai dans ${error.retryAfter ?? 60} s.`
        : error.message;
    return (
      <p className={`text-xs ${hasData ? "mt-3 text-muted" : "py-6 text-center text-negative"}`}>
        {hasData ? `Mise à jour impossible (${text}). Dernières données valides affichées.` : text}
      </p>
    );
  }
  return null;
}
