import { ChatPanel } from "@/components/chat/ChatPanel";
import { AlertsPanel } from "@/components/intelligence/AlertsPanel";
import { EarningsList } from "@/components/intelligence/EarningsList";
import { MovementsList } from "@/components/intelligence/MovementsList";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

const SUGGESTIONS = [
  "Comment se porte NVIDIA sur le dernier mois ? Chiffres clés et risques.",
  "Résume l'état des marchés américains aujourd'hui.",
  "Quels indicateurs économiques surveiller en ce moment et pourquoi ?",
  "Y a-t-il des mouvements inhabituels sur les marchés ? Quelles causes possibles ?",
  "What happened to Apple stock over the last 3 months?",
  "Avec mon portefeuille virtuel, quel ordre prudent me proposerais-tu ? (simulation)",
];

export default function IntelligencePage() {
  return (
    <>
      <PageHeader item={{ ...getNavItem("/intelligence"), phase: "—" }} />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Card title="Analyste IA">
          <ChatPanel
            suggestions={SUGGESTIONS}
            placeholder="Demandez une analyse : une action, le marché, un indicateur… (français ou anglais)"
          />
        </Card>
        <div className="flex min-w-0 flex-col gap-6">
          <Card title="Mouvements détectés">
            <MovementsList />
          </Card>
          <Card title="Publications de résultats">
            <EarningsList />
          </Card>
          <Card title="Alertes">
            <AlertsPanel />
          </Card>
        </div>
      </div>
    </>
  );
}
