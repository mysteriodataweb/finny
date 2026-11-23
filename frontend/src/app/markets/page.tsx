import { Coins, PieChart, Star } from "lucide-react";
import { IndexCards } from "@/components/market/IndexCards";
import { PriceChart } from "@/components/market/PriceChart";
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
            <EmptyState icon={Star} title="Watchlist vide" text="Ajout d'actifs à suivre avec la recherche." phase="7" compact />
          </Card>
          <Card title="Secteurs">
            <EmptyState icon={PieChart} title="Pas encore de données sectorielles" text="Via des ETF sectoriels accessibles sur le plan gratuit." phase="7" compact />
          </Card>
          <Card title="Devises et matières premières">
            <EmptyState icon={Coins} title="À vérifier" text="Disponibilité à confirmer sur les plans gratuits avant affichage." phase="7" compact />
          </Card>
        </div>
      </div>
    </>
  );
}
