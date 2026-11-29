import { ChatPanel } from "@/components/chat/ChatPanel";
import { AlertsPanel } from "@/components/intelligence/AlertsPanel";
import { EarningsList } from "@/components/intelligence/EarningsList";
import { MovementsList } from "@/components/intelligence/MovementsList";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

const SUGGESTIONS = [
  "How has NVIDIA done over the last month? Key figures and risks.",
  "Summarize the state of US markets today.",
  "Which economic indicators matter right now, and why?",
  "Are there any unusual market movements? What are the possible causes?",
  "What happened to Apple stock over the last 3 months?",
  "Avec mon portefeuille virtuel, quel ordre prudent me proposerais-tu ? (simulation)",
];

export default function IntelligencePage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/intelligence"), phase: "—" }} />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Card title="AI analyst">
          <ChatPanel
            suggestions={SUGGESTIONS}
            placeholder="Ask for an analysis: a stock, the market, an indicator… (English or French)"
          />
        </Card>
        <div className="flex min-w-0 flex-col gap-6">
          <Card title="Detected movements">
            <MovementsList />
          </Card>
          <Card title="Earnings releases">
            <EarningsList />
          </Card>
          <Card title="Alerts">
            <AlertsPanel />
          </Card>
        </div>
      </div>
    </>
  );
}
