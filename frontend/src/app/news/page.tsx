import { CalendarDays } from "lucide-react";
import { EconomyGrid } from "@/components/market/EconomyGrid";
import { NewsList } from "@/components/market/NewsList";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

export default function NewsPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/news"), phase: "—" }} />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
        <Card title="Actualités financières">
          <NewsList limit={20} showSummary />
        </Card>
        <div className="flex min-w-0 flex-col gap-6">
          <Card title="Indicateurs économiques (FRED)">
            <EconomyGrid />
          </Card>
          <Card title="Calendrier économique">
            <EmptyState
              icon={CalendarDays}
              title="Calendrier à venir"
              text="Publications de résultats (Finnhub) et événements économiques."
              phase="5"
              compact
            />
          </Card>
        </div>
      </div>
    </>
  );
}
