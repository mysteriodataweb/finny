import { Coins } from "lucide-react";
import { IndexCards } from "@/components/market/IndexCards";
import { PriceChart } from "@/components/market/PriceChart";
import { MoversCard } from "@/components/markets/MoversCard";
import { SectorsCard } from "@/components/markets/SectorsCard";
import { WatchlistCard } from "@/components/markets/WatchlistCard";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

// Actions populaires du doc 12 (exemples : NVIDIA, Apple…) — données réelles via Twelve Data.
const CHART_SYMBOLS = [
  { symbol: "SPY", label: "SPY" },
  { symbol: "QQQ", label: "QQQ" },
  { symbol: "AAPL", label: "Apple" },
  { symbol: "NVDA", label: "NVIDIA" },
  { symbol: "MSFT", label: "Microsoft" },
];

export default function MarketsPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/markets"), phase: "—" }} />
      <div className="flex flex-col gap-6">
        <IndexCards />
        <Card title="Graphique (clôtures journalières)">
          <PriceChart symbols={CHART_SYMBOLS} />
        </Card>
        <div className="grid gap-6 lg:grid-cols-3">
          <Card title="Watchlist">
            <WatchlistCard />
          </Card>
          <Card title="Secteurs (variation du jour)">
            <SectorsCard />
          </Card>
          <div className="flex min-w-0 flex-col gap-6">
            <Card title="Plus fortes variations">
              <MoversCard />
            </Card>
            <Card title="Devises et matières premières">
              <EmptyState
                icon={Coins}
                title="Non affiché"
                text="Disponibilité sur les plans gratuits non vérifiée (documentation inaccessible depuis l'environnement de développement) : rien n'est affiché plutôt qu'une donnée incertaine."
                phase="—"
                compact
              />
            </Card>
          </div>
        </div>
      </div>
    </>
  );
}
