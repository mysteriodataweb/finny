import Link from "next/link";

/** Page not found (adresse inconnue, chapitre de cours inexistant…). */
export default function NotFound() {
  return (
    <div className="grid min-h-[50vh] place-items-center text-center">
      <div>
        <p className="text-5xl font-bold text-burgundy">404</p>
        <h1 className="mt-2 text-lg font-semibold">Page not found</h1>
        <p className="mt-1 text-sm text-muted">This address does not exist (or no longer exists) in Finny Guard.</p>
        <div className="mt-4 flex justify-center gap-3 text-sm">
          <Link href="/" className="rounded-xl bg-burgundy px-4 py-2 font-medium text-white hover:bg-deep-red">
            Back to home
          </Link>
          <Link href="/learning" className="rounded-xl px-4 py-2 text-accent hover:bg-accent-soft">
            Browse lessons
          </Link>
        </div>
      </div>
    </div>
  );
}
