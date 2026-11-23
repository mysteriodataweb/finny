import { Activity, Bell, Building2 } from "lucide-react";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { PageHeader } from "@/components/ui/PageHeader";
import { getNavItem } from "@/lib/nav";

const SUGGESTIONS = [
  "Comment se porte NVIDIA sur le dernier mois ? Chiffres clés et risques.",
  "Résume l'état des marchés américains aujourd'hui.",
  "Quels indicateurs économiques surveiller en ce moment et pourquoi ?",
  "What happened to Apple stock over the last 3 months?",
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
          <Card title="Mouvements inhabituels">
            <EmptyState icon={Activity} title="Détection à venir" text="Hausses, baisses et volatilité inhabituelles calculées en Python." phase="5" compact />
          </Card>
          <Card title="Événements d'entreprises">
            <EmptyState icon={Building2} title="Calendrier à venir" text="Publications de résultats (Finnhub)." phase="5" compact />
          </Card>
          <Card title="Alertes">
            <EmptyState icon={Bell} title="Aucune alerte configurée" text="Alertes et notifications configurables." phase="5" compact />
          </Card>
        </div>
      </div>
    </>
  );
}
