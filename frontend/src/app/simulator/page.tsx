import { SimulatorView } from "@/components/simulator/SimulatorView";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

export default function SimulatorPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/simulator"), phase: "—" }} />
      <SimulatorView />
    </>
  );
}
