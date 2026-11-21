import { Activity, Bell, Brain, Building2, ShieldAlert } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Mouvements inhabituels", icon: Activity, empty: "Aucun mouvement détecté", text: "Hausses et baisses significatives, changements de volatilité.", phase: "3" },
  { title: "Événements d'entreprises", icon: Building2, empty: "Aucun événement", text: "Annonces importantes et calendrier des résultats (Finnhub).", phase: "3" },
  { title: "Analyste IA", icon: Brain, empty: "Aucune analyse", text: "Explications fondées sur des données vérifiables : faits, interprétations, hypothèses et prévisions clairement séparés.", wide: true },
  { title: "Risques et opportunités", icon: ShieldAlert, empty: "Rien à signaler", text: "Les risques sont toujours présentés avant les opportunités.", tabs: ["Risques", "Opportunités"] },
  { title: "Alertes", icon: Bell, empty: "Aucune alerte configurée", text: "Alertes et notifications configurables." },
];

export default function IntelligencePage() {
  return <ModulePage href="/intelligence" sections={SECTIONS} />;
}
