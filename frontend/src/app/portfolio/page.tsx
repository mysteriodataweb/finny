import { PortfolioView } from "@/components/portfolio/PortfolioView";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

export default function PortfolioPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/portfolio"), phase: "—" }} />
      <PortfolioView />
    </>
  );
}
