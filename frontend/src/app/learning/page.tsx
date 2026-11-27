import { ChatPanel } from "@/components/chat/ChatPanel";
import { LearningCatalog } from "@/components/learning/LearningCatalog";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

// Thèmes du doc 3 (Learning Assistant).
const SUGGESTIONS = [
  "C'est quoi une action, simplement ?",
  "Quelle différence entre une action et un ETF ?",
  "Comment fonctionnent les obligations et les taux d'intérêt ?",
  "C'est quoi un dividende ?",
  "Explique-moi l'analyse fondamentale et l'analyse technique.",
  "Comment gérer le risque quand on débute ?",
  "What is diversification and why does it matter?",
];

export default function LearningPage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/learning"), phase: "—" }} />
      <div className="flex flex-col gap-6">
        <Card title="Parcours de cours : du débutant à l'avancé">
          <LearningCatalog />
        </Card>
        <Card title="Posez votre question">
          <ChatPanel suggestions={SUGGESTIONS} placeholder="Bourse, ETF, obligations, dividendes, risques… (français ou anglais)" />
        </Card>
      </div>
    </>
  );
}
