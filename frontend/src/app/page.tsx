import { ApiStatus } from "@/components/ApiStatus";

export default function Home() {
  return (
    <div className="flex flex-1">
      <aside className="hidden w-60 flex-col bg-sidebar p-6 text-white md:flex">
        <span className="text-xl font-semibold tracking-tight">
          Finny<span className="text-deep-red">.</span>
        </span>
        <p className="mt-2 text-xs text-white/50">Phase 2a — squelette</p>
      </aside>

      <main className="flex-1 px-4 py-8 sm:px-10">
        <header className="mb-8">
          <h1 className="text-2xl font-semibold">Bienvenue sur Finny</h1>
          <p className="mt-1 text-sm text-muted">
            Assistant financier personnel. Les données de marché arrivent en Phase 2b.
          </p>
        </header>

        <div className="max-w-3xl space-y-6">
          <ApiStatus />
          <p className="text-xs text-muted">
            Portefeuille strictement virtuel — aucune transaction réelle n&apos;est exécutée.
          </p>
        </div>
      </main>
    </div>
  );
}
