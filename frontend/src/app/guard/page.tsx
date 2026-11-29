import { ChatPanel } from "@/components/chat/ChatPanel";
import { GuardView } from "@/components/guard/GuardView";
import { RecordedDecisions } from "@/components/guard/RecordedDecisions";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

const SUGGESTIONS = [
  "Propose une allocation prudente Finny Guard entre BTC, ETH, SP500_ETF et CASH.",
  "Soumets cette allocation à Finny Guard sans la corriger : BTC 40 %, ETH 20 %, SP500_ETF 40 %.",
];

export default function GuardPage() {
  return (
    <>
      <PageHeader item={getNavItem("/guard")} />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Vérifier une allocation" className="min-w-0">
          <GuardView />
        </Card>
        <Card title="Demander une proposition à l'IA" className="min-w-0">
          <ChatPanel suggestions={SUGGESTIONS} placeholder="Demandez une allocation : l'IA propose, le Risk Engine décide." />
        </Card>
        <Card title="Décisions enregistrées sur Solana Devnet" className="min-w-0 lg:col-span-2">
          <RecordedDecisions />
        </Card>
      </div>
    </>
  );
}
