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
  { title: "AI proposes", text: "Finny explains a virtual allocation, its reasoning and its risks." },
  { title: "Python checks", text: "Fixed rules, no AI: at most 30% per non-cash asset, 100% in total." },
  { title: "You decide", text: "Nothing is sent without your confirmation." },
  { title: "Solana verifies", text: "The program recalculates everything and keeps a public record, even of a rejection." },
];

export default function Overview() {
  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      {/* Colonne principale */}
      <div className="flex min-w-0 flex-col gap-6">
        <section className="relative overflow-hidden rounded-2xl bg-surface p-6 sm:p-8">
          <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">Finny Guard</h1>
          <p className="mt-1 text-lg font-medium text-accent">Learn finance. Verify before you decide.</p>
          <p className="mt-2 max-w-md text-sm text-muted">
            A copilot for beginners: understand the markets, test an allocation with virtual money and have it
            verified on Solana Devnet. No real money, no promised returns.
          </p>
          <div className="relative z-10 mt-5 flex flex-wrap gap-3">
            <Link
              href="/guard"
              className="inline-flex items-center gap-2 rounded-xl bg-burgundy px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-deep-red"
            >
              <ShieldCheck className="size-4" aria-hidden /> Verify an allocation
            </Link>
            <Link
              href="/learning"
              className="inline-flex items-center gap-2 rounded-xl border border-border bg-card px-4 py-2 text-sm font-medium transition-colors hover:bg-accent-soft"
            >
              <BookOpen className="size-4" aria-hidden /> Learn the basics
            </Link>
          </div>
          <span
            aria-hidden
            className="pointer-events-none absolute -bottom-10 right-4 select-none text-[140px] font-bold leading-none text-burgundy/10"
          >
            F.
          </span>
        </section>

        <Card title="How a decision is verified">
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
          Every market data point shows its source, time and freshness: prices are{" "}
          <strong className="font-medium text-foreground">delayed</strong>, never presented as real time.
        </p>
        <IndexCards />

        <Card title="Market overview">
          <PriceChart
            symbols={[
              { symbol: "SPY", label: "S&P 500 (SPY)" },
              { symbol: "QQQ", label: "Nasdaq-100 (QQQ)" },
              { symbol: "DIA", label: "Dow Jones (DIA)" },
            ]}
          />
        </Card>

        <Card title="Top news" action={<Link href="/news" className="text-xs text-accent hover:underline">View all</Link>}>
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
            <p className="mt-1 text-xs text-muted">Active alert(s)</p>
          </div>
        </div>

        <Card title="Latest verified decisions" action={<Link href="/guard" className="text-xs text-accent hover:underline">View all</Link>}>
          <RecordedDecisions limit={2} />
        </Card>

        <Card title="US economy" action={<Link href="/news" className="text-xs text-accent hover:underline">Details</Link>}>
          <EconomyGrid compact />
        </Card>

        <section className="rounded-2xl bg-accent-soft p-5">
          <div className="flex items-start gap-4">
            <div className="grid size-11 shrink-0 place-items-center rounded-xl bg-burgundy text-white">
              <Brain className="size-5" aria-hidden />
            </div>
            <div>
              <h2 className="font-semibold">Finny&apos;s analysis</h2>
              <p className="mt-1 text-sm text-muted">
                AI analyses separate facts, assumptions and forecasts, and always present the
                risks first.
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

        <Card title="Market movements" action={<Link href="/intelligence" className="text-xs text-accent hover:underline">Details</Link>}>
          <MovementsList onlySignals />
        </Card>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-1 2xl:grid-cols-2">
          <Card title="Recent alerts" action={<Link href="/intelligence" className="text-xs text-accent hover:underline">Manage</Link>}>
            <AlertsPanel compact />
          </Card>
          <Card title="Today's report">
            <LatestReportCard />
          </Card>
        </div>

        <ApiStatus />
      </div>
    </div>
  );
}
