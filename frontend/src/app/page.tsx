import Link from "next/link";
import { Brain, FileText } from "lucide-react";
import { ApiStatus } from "@/components/ApiStatus";
import { ActiveAlertsCount, AlertsPanel } from "@/components/intelligence/AlertsPanel";
import { MovementsList } from "@/components/intelligence/MovementsList";
import { EconomyGrid } from "@/components/market/EconomyGrid";
import { IndexCards } from "@/components/market/IndexCards";
import { NewsList } from "@/components/market/NewsList";
import { PriceChart } from "@/components/market/PriceChart";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";

export default function Overview() {
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      {/* Colonne principale */}
      <div className="flex min-w-0 flex-col gap-6">
        <section className="relative overflow-hidden rounded-2xl bg-surface p-6 sm:p-8">
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Bonjour !</h1>
          <p className="mt-2 max-w-md text-sm text-muted">
            Voici l&apos;état des marchés. Chaque donnée indique sa source, son heure et sa fraîcheur :
            les cours sont <strong className="font-medium text-foreground">différés</strong>, jamais présentés comme du temps réel.
          </p>
          <span
            aria-hidden
            className="pointer-events-none absolute -bottom-10 right-4 select-none text-[140px] font-bold leading-none text-burgundy/10"
          >
            F.
          </span>
        </section>

        <IndexCards />

        <Card title="Aperçu du marché">
          <PriceChart
            symbols={[
              { symbol: "SPY", label: "S&P 500 (SPY)" },
              { symbol: "QQQ", label: "Nasdaq-100 (QQQ)" },
              { symbol: "DIA", label: "Dow Jones (DIA)" },
            ]}
          />
        </Card>

        <Card title="Actualités importantes" action={<Link href="/news" className="text-xs text-accent hover:underline">Tout voir</Link>}>
          <NewsList limit={5} />
        </Card>
      </div>

      {/* Colonne latérale */}
      <div className="flex min-w-0 flex-col gap-6">
        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-2xl bg-surface p-4">
            <p className="text-3xl font-bold">100&nbsp;$</p>
            <p className="mt-1 text-xs text-muted">Capital initial du portefeuille virtuel (Phase 6)</p>
          </div>
          <div className="rounded-2xl bg-surface p-4">
            <p className="text-3xl font-bold">
              <ActiveAlertsCount />
            </p>
            <p className="mt-1 text-xs text-muted">Alerte(s) active(s)</p>
          </div>
        </div>

        <Card title="Économie américaine" action={<Link href="/news" className="text-xs text-accent hover:underline">Détails</Link>}>
          <EconomyGrid compact />
        </Card>

        <section className="rounded-2xl bg-accent-soft p-5">
          <div className="flex items-start gap-4">
            <div className="grid size-11 shrink-0 place-items-center rounded-xl bg-burgundy text-white">
              <Brain className="size-5" aria-hidden />
            </div>
            <div>
              <h2 className="font-semibold">Analyse de Finny</h2>
              <p className="mt-1 text-sm text-muted">
                Les analyses de l&apos;IA distingueront faits, hypothèses et prévisions, en présentant toujours les
                risques d&apos;abord.
              </p>
            </div>
          </div>
          <Link
            href="/intelligence"
            className="mt-4 inline-flex rounded-xl bg-burgundy px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-deep-red"
          >
            Market Intelligence
          </Link>
        </section>

        <Card title="Mouvements du marché" action={<Link href="/intelligence" className="text-xs text-accent hover:underline">Détails</Link>}>
          <MovementsList onlySignals />
        </Card>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-1 2xl:grid-cols-2">
          <Card title="Alertes récentes" action={<Link href="/intelligence" className="text-xs text-accent hover:underline">Gérer</Link>}>
            <AlertsPanel compact />
          </Card>
          <Card title="Rapport du jour">
            <EmptyState icon={FileText} title="Pas encore de rapport" text="Rapport quotidien à 20 h (Maroc)." phase="9" compact />
          </Card>
        </div>

        <ApiStatus />
      </div>
    </div>
  );
}
