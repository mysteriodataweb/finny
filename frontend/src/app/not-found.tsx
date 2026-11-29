import Link from "next/link";

/** Page introuvable (adresse inconnue, chapitre de cours inexistant…). */
export default function NotFound() {
  return (
    <div className="grid min-h-[50vh] place-items-center text-center">
      <div>
        <p className="text-5xl font-bold text-burgundy">404</p>
        <h1 className="mt-2 text-lg font-semibold">Page introuvable</h1>
        <p className="mt-1 text-sm text-muted">Cette adresse n&apos;existe pas (ou plus) dans Finny Guard.</p>
        <div className="mt-4 flex justify-center gap-3 text-sm">
          <Link href="/" className="rounded-xl bg-burgundy px-4 py-2 font-medium text-white hover:bg-deep-red">
            Retour à l&apos;accueil
          </Link>
          <Link href="/learning" className="rounded-xl px-4 py-2 text-accent hover:bg-accent-soft">
            Voir les cours
          </Link>
        </div>
      </div>
    </div>
  );
}
