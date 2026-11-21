import { Archive, FileText } from "lucide-react";
import { ModulePage, type Section } from "@/components/ModulePage";

const SECTIONS: Section[] = [
  { title: "Rapport du jour", icon: FileText, empty: "Aucun rapport", text: "Chaque jour à 20 h (heure du Maroc) : marchés, indices, actualités, risques, portefeuille.", wide: true },
  { title: "Archives", icon: Archive, empty: "Aucune archive", text: "Rapports précédents, aussi envoyés sur Telegram.", wide: true },
];

export default function ReportsPage() {
  return <ModulePage href="/reports" sections={SECTIONS} />;
}
