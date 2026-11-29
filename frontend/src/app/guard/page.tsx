import { ChatPanel } from "@/components/chat/ChatPanel";
import { GuardView } from "@/components/guard/GuardView";
import { RecordedDecisions } from "@/components/guard/RecordedDecisions";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

const SUGGESTIONS = [
  "Propose a cautious Finny Guard allocation across BTC, ETH, SP500_ETF and CASH.",
  "Submit this allocation to Finny Guard without correcting it: BTC 40%, ETH 20%, SP500_ETF 40%.",
];

export default function GuardPage() {
  return (
    <>
      <PageHeader item={getNavItem("/guard")} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Verify an allocation" className="min-w-0">
          <GuardView />
        </Card>
        <Card title="Ask the AI for a proposal" className="min-w-0">
          <ChatPanel suggestions={SUGGESTIONS} placeholder="Ask for an allocation: the AI proposes, the Risk Engine decides." />
        </Card>
        <Card title="Decisions recorded on Solana Devnet" className="min-w-0 lg:col-span-2">
          <RecordedDecisions />
        </Card>
      </div>
    </>
  );
}
