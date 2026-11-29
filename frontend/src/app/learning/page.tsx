import { ChatPanel } from "@/components/chat/ChatPanel";
import { LearningCatalog } from "@/components/learning/LearningCatalog";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

// Thèmes du doc 3 (Learning Assistant).
const SUGGESTIONS = [
  "What is a stock, in simple terms?",
  "What is the difference between a stock and an ETF?",
  "How do bonds and interest rates work?",
  "What is a dividend?",
  "Explain fundamental and technical analysis.",
  "How should a beginner manage risk?",
  "What is diversification and why does it matter?",
];

export default function LearningPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/learning"), phase: "—" }} />
      <div className="flex flex-col gap-6">
        <Card title="Learning path: from beginner to advanced">
          <LearningCatalog />
        </Card>
        <Card title="Ask your question">
          <ChatPanel suggestions={SUGGESTIONS} placeholder="Stocks, ETFs, bonds, dividends, risk… (English or French)" />
        </Card>
      </div>
    </>
  );
}
