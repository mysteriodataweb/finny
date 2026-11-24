import { BacktestView } from "@/components/backtest/BacktestView";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

export default function BacktestingPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/backtesting"), phase: "—" }} />
      <BacktestView />
    </>
  );
}
