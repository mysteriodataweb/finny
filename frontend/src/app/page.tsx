import Link from "next/link";
import { Bell, Brain, FileText, LineChart, Newspaper, TrendingUp } from "lucide-react";
import { ApiStatus } from "@/components/ApiStatus";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Tabs } from "@/components/ui/Tabs";

// Noms des indices suivis (doc 12). Aucune valeur n'est affichée tant que les données ne sont pas connectées.
const INDICES = ["S&P 500", "Nasdaq Composite", "Dow Jones"];
const RANGES = ["1J", "1S", "1M", "1A"];

export default function Overview() {
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      {/* Colonne principale */}
      <div className="flex min-w-0 flex-col gap-6">
        <section className="relative overflow-hidden rounded-2xl bg-surface p-6 sm:p-8">
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Bonjour !</h1>
          <p className="mt-2 max-w-md text-sm text-muted">
            Voici votre tableau de bord Finny. Les données de marché réelles s&apos;afficheront ici dès que les
            fournisseurs seront connectés.
          </p>
          <span
            aria-hidden
            className="pointer-events-none absolute -bottom-10 right-4 select-none text-[140px] font-bold leading-none text-burgundy/10"
          >
            F.
          </span>
        </section>

        <div>
          <h2 className="mb-3 text-lg font-semibold">Indices majeurs</h2>
          <div className="grid gap-3 sm:grid-cols-3">
            {INDICES.map((name) => (
              <div key={name} className="flex items-center gap-3 rounded-2xl bg-surface p-4">
                <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-card">
                  <TrendingUp className="size-5 text-muted" strokeWidth={1.8} aria-hidden />
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold">{name}</p>
                  <p className="text-xs text-muted">Données indisponibles</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <Card title="Mouvements du marché" action={<Tabs items={["Tendances", "Hausses", "Baisses", "Inhabituels"]} />}>
          <EmptyState
            icon={LineChart}
            title="Aucune donnée de marché pour l'instant"
            text="Les plus fortes hausses et baisses viendront de Twelve Data via le Market Data Engine."
            phase="3"
          />
        </Card>

        <Card title="Actualités importantes">
          <EmptyState
            icon={Newspaper}
            title="Aucune actualité chargée"
            text="Les actualités financières (Finnhub) seront affichées avec leur source et leur date."
            phase="3"
          />
        </Card>
      </div>

      {/* Colonne latérale */}
      <div className="flex min-w-0 flex-col gap-6">
        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-2xl bg-surface p-4">
            <p className="text-3xl font-bold">100&nbsp;$</p>
            <p className="mt-1 text-xs text-muted">Capital initial du portefeuille virtuel</p>
          </div>
          <div className="rounded-2xl bg-surface p-4">
            <p className="text-3xl font-bold">0</p>
            <p className="mt-1 text-xs text-muted">Alerte active</p>
          </div>
        </div>

        <Card
          title="Aperçu du marché"
          action={
            <div className="flex gap-1" aria-label="Période (bientôt disponible)">
              {RANGES.map((r, i) => (
                <span
                  key={r}
                  className={`rounded-full px-2.5 py-1 text-xs ${i === 2 ? "bg-burgundy text-white" : "text-muted"}`}
                >
                  {r}
                </span>
              ))}
            </div>
          }
        >
          <Tabs items={["S&P 500", "Nasdaq"]} />
          <EmptyState
            icon={LineChart}
            title="Graphique en attente de données"
            text="Le graphique affichera uniquement des cours réels, avec la date et la source de chaque point."
            phase="3"
            compact
          />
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

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-1 2xl:grid-cols-2">
          <Card title="Alertes récentes">
            <EmptyState icon={Bell} title="Aucune alerte" text="Alertes configurables sur les mouvements de prix." phase="5" compact />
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
