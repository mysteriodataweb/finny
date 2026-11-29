import Link from "next/link";
import { BookOpen, Brain, ShieldCheck } from "lucide-react";
import { ApiStatus } from "@/components/ApiStatus";
import { RecordedDecisions } from "@/components/guard/RecordedDecisions";
import { ActiveAlertsCount, AlertsPanel } from "@/components/intelligence/AlertsPanel";
import { MovementsList } from "@/components/intelligence/MovementsList";
import { PortfolioValueTile } from "@/components/portfolio/PortfolioValueTile";
import { LatestReportCard } from "@/components/reports/LatestReportCard";
import { EconomyGrid } from "@/components/market/EconomyGrid";
import { IndexCards } from "@/components/market/IndexCards";
import { NewsList } from "@/components/market/NewsList";
import { PriceChart } from "@/components/market/PriceChart";
import { Card } from "@/components/ui/Card";

const STEPS = [
  { title: "L'IA propose", text: "Finny explique une allocation virtuelle, ses raisons et ses risques." },
  { title: "Python contrôle", text: "Des règles fixes, sans IA : 30 % au plus par actif hors cash, total de 100 %." },
  { title: "Vous décidez", text: "Rien n'est envoyé sans votre confirmation." },
  { title: "Solana vérifie", text: "Le programme recalcule tout et garde une trace publique, même d'un refus." },
];

export default function Overview() {
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      {/* Colonne principale */}
      <div className="flex min-w-0 flex-col gap-6">
        <section className="relative overflow-hidden rounded-2xl bg-surface p-6 sm:p-8">
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Finny Guard</h1>
          <p className="mt-1 text-lg font-medium text-accent">Apprendre la finance, vérifier avant de décider.</p>
          <p className="mt-2 max-w-md text-sm text-muted">
            Un copilote pour débuter : comprendre les marchés, tester une allocation avec de l&apos;argent fictif et la faire
            vérifier sur Solana Devnet. Aucun argent réel, aucune promesse de rendement.
          </p>
          <div className="relative z-10 mt-5 flex flex-wrap gap-3">
            <Link
              href="/guard"
              className="inline-flex items-center gap-2 rounded-xl bg-burgundy px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-deep-red"
            >
              <ShieldCheck className="size-4" aria-hidden /> Vérifier une allocation
            </Link>
            <Link
              href="/learning"
              className="inline-flex items-center gap-2 rounded-xl border border-border bg-card px-4 py-2 text-sm font-medium transition-colors hover:bg-accent-soft"
            >
              <BookOpen className="size-4" aria-hidden /> Apprendre les bases
            </Link>
          </div>
          <span
            aria-hidden
            className="pointer-events-none absolute -bottom-10 right-4 select-none text-[140px] font-bold leading-none text-burgundy/10"
          >
            F.
          </span>
        </section>

        <Card title="Comment une décision est vérifiée">
          <ol className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-4">
            {STEPS.map((step, i) => (
              <li key={step.title} className="rounded-xl bg-surface p-4">
                <p className="text-sm font-semibold">
                  <span className="text-accent">{i + 1}.</span> {step.title}
                </p>
                <p className="mt-1 text-xs text-muted">{step.text}</p>
              </li>
            ))}
          </ol>
        </Card>

        <p className="-mb-3 text-xs text-muted">
          Chaque donnée de marché indique sa source, son heure et sa fraîcheur : les cours sont{" "}
          <strong className="font-medium text-foreground">différés</strong>, jamais présentés comme du temps réel.
        </p>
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
          <PortfolioValueTile />
          <div className="rounded-2xl bg-surface p-4">
            <p className="text-3xl font-bold">
              <ActiveAlertsCount />
            </p>
            <p className="mt-1 text-xs text-muted">Alerte(s) active(s)</p>
          </div>
        </div>

        <Card title="Dernières décisions vérifiées" action={<Link href="/guard" className="text-xs text-accent hover:underline">Tout voir</Link>}>
          <RecordedDecisions limit={2} />
        </Card>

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
            <LatestReportCard />
          </Card>
        </div>

        <ApiStatus />
      </div>
    </div>
  );
}
