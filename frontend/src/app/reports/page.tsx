import { ReportsView } from "@/components/reports/ReportsView";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

export default function ReportsPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/reports"), phase: "—" }} />
      <ReportsView />
    </>
  );
}
